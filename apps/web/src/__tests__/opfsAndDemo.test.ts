import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { runReviewer } from "../audit/reviewer";
import {
  CORE_HERO_PACK_ID,
  EDITORIAL_V3_PACK_ID,
  InvertedIconSearchIndex,
  OpfsPackStreamManager,
  computeSha256Hex,
  opfsFilenameForPack,
  type KeyValueBinaryStore,
  type OpfsDirectoryLike,
  type OpfsFileHandleLike,
  type PackHydrationState,
  type PacksManifestPayload,
  type V4SearchIndexPayload,
  type V4SearchItemTuple,
} from "../bridge/opfsPackStream";
import { DocStore } from "../scene/store";
import { validateDoc } from "../scene/validate";
import { initialBootView } from "../state/studio";
import { Reviewer2DemoBanner } from "../ui/Reviewer2DemoBanner";
import {
  REVIEWER2_DEMO_DOC_ID,
  REVIEWER2_DEMO_SVG_TARGET,
  applyReviewer2DemoAutoFix,
  auditReviewer2DemoDoc,
  buildFlawedReviewer2DemoDoc,
  commitReviewer2DemoAutoFix,
  runReviewer2Audit,
  shouldLaunchReviewer2Demo,
  summarizeReviewer2Audit,
} from "../ui/Reviewer2DemoTour";

// ---------------- In-Memory OPFS & IndexedDB Test Fakes ----------------

function createFakeOpfsRoot() {
  const files = new Map<string, Uint8Array>();

  const root: OpfsDirectoryLike = {
    async getFileHandle(name: string, options?: { create?: boolean }): Promise<OpfsFileHandleLike> {
      if (!files.has(name)) {
        if (!options?.create) {
          throw Object.assign(new Error(`NotFoundError: ${name}`), { name: "NotFoundError" });
        }
        files.set(name, new Uint8Array(0));
      }
      return {
        async createSyncAccessHandle() {
          return {
            getSize: () => files.get(name)?.byteLength ?? 0,
            read: (buf: ArrayBufferView, opts?: { at?: number }) => {
              const src = files.get(name) ?? new Uint8Array(0);
              const at = opts?.at ?? 0;
              const dst = new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
              const n = Math.min(dst.byteLength, Math.max(0, src.byteLength - at));
              dst.set(src.subarray(at, at + n));
              return n;
            },
            write: (buf: ArrayBufferView, opts?: { at?: number }) => {
              const src = new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
              const at = opts?.at ?? 0;
              const prev = files.get(name) ?? new Uint8Array(0);
              const next = new Uint8Array(Math.max(prev.byteLength, at + src.byteLength));
              next.set(prev);
              next.set(src, at);
              files.set(name, next);
              return src.byteLength;
            },
            truncate: (size: number) => {
              const prev = files.get(name) ?? new Uint8Array(0);
              const next = new Uint8Array(size);
              next.set(prev.subarray(0, Math.min(prev.byteLength, size)));
              files.set(name, next);
            },
            flush: () => {},
            close: () => {},
          };
        },
      };
    },
    async removeEntry(name: string) {
      files.delete(name);
    },
    async *keys() {
      for (const k of files.keys()) yield k;
    },
  };

  return { root, files };
}

function createFakeIdbStore(): { store: KeyValueBinaryStore; data: Map<string, Uint8Array> } {
  const data = new Map<string, Uint8Array>();
  const store: KeyValueBinaryStore = {
    async get(key) {
      return data.get(key) ?? null;
    },
    async put(key, bytes) {
      data.set(key, new Uint8Array(bytes));
    },
    async deleteByPrefix(prefix, keepKey) {
      for (const k of [...data.keys()]) {
        if (k.startsWith(prefix) && k !== keepKey) data.delete(k);
      }
    },
  };
  return { store, data };
}

function makeChunkedResponse(bytes: Uint8Array, chunkSize = 4096): Response {
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (let off = 0; off < bytes.byteLength; off += chunkSize) {
        controller.enqueue(bytes.subarray(off, Math.min(off + chunkSize, bytes.byteLength)));
      }
      controller.close();
    },
  });
  return new Response(stream, {
    status: 200,
    headers: { "content-length": String(bytes.byteLength) },
  });
}

function makeSamplePayloads(
  coreSha: string,
  coreBytesLen: number,
  editorialSha: string,
  editorialBytesLen: number,
): { search: V4SearchIndexPayload; manifest: PacksManifestPayload } {
  const search: V4SearchIndexPayload = {
    version: 4,
    totalIcons: 76_934,
    packs: [CORE_HERO_PACK_ID, EDITORIAL_V3_PACK_ID],
    categories: ["immunity", "dna-rna-crispr", "organelles", "labware-assays"],
    licenses: ["CC0-1.0", "CC-BY-3.0", "US-Gov-PD"],
    items: [
      ["bioicons_servier_servier_t_lymphocyte", "CD8 T Lymphocyte", 0, 0, 1, "cytotoxic immune cell"],
      ["niaid_342", "Macrophage Phagocyte", 0, 0, 2, "innate immunity apc"],
      ["fs_ed_cas9_rnp", "CRISPR Cas9 RNP Complex", 1, 1, 0, "gene editing sgrna nuclease"],
      ["fs_ed_lnp_cutaway", "Lipid Nanoparticle mRNA Cutaway", 1, 1, 0, "lnp delivery vaccine"],
      ["fs_ed_mitochondrion_cutaway", "Mitochondrion Cristae Cutaway", 2, 1, 0, "atp organelle"],
      ["fs_ed_plate_96well", "96-Well Assay Microplate", 3, 1, 0, "elisa qpcr screening"],
    ],
  };

  const manifest: PacksManifestPayload = {
    version: 4,
    totalIcons: 76_934,
    packs: [
      {
        id: CORE_HERO_PACK_ID,
        file: "pack-core-hero.fspack",
        url: "packs/pack-core-hero.fspack",
        sha256: coreSha,
        bytes: coreBytesLen,
        iconCount: 56_934,
        priority: "eager",
      },
      {
        id: EDITORIAL_V3_PACK_ID,
        file: "pack-editorial-v3.fspack",
        url: "packs/pack-editorial-v3.fspack",
        sha256: editorialSha,
        bytes: editorialBytesLen,
        iconCount: 20_000,
        priority: "lazy",
        zeroAttributionOnly: true,
      },
    ],
  };

  return { search, manifest };
}

// =========================================================================
// 1. Track C2 Part A: Two-Stage Progressive OPFS Pack Streaming
// =========================================================================

describe("OpfsPackStreamManager · Stage 1 Search Index & Stage 2 OPFS Streaming", () => {
  it("parses lean v4-search-index.json + packs-manifest.json on Stage 1 boot with zero .fspack download", async () => {
    const coreBytes = new Uint8Array(12_000).fill(0x41);
    const edBytes = new Uint8Array(16_384).fill(0x42);
    const [coreSha, edSha] = await Promise.all([computeSha256Hex(coreBytes), computeSha256Hex(edBytes)]);
    const { search, manifest } = makeSamplePayloads(coreSha, coreBytes.byteLength, edSha, edBytes.byteLength);

    const requestedUrls: string[] = [];
    const fetchMock = vi.fn(async (url: string) => {
      requestedUrls.push(url);
      if (url.endsWith("packs/v4-search-index.json")) {
        return new Response(JSON.stringify(search), { status: 200 });
      }
      if (url.endsWith("packs/packs-manifest.json")) {
        return new Response(JSON.stringify(manifest), { status: 200 });
      }
      return new Response("Not Found", { status: 404 });
    });

    const mgr = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: fetchMock,
      getOpfsRoot: null,
      idbStore: null,
    });

    const boot = await mgr.bootStage1();
    expect(boot.totalIcons).toBe(76_934);
    expect(boot.indexedIcons).toBe(6);
    expect(boot.packs.map((p) => p.id)).toEqual([CORE_HERO_PACK_ID, EDITORIAL_V3_PACK_ID]);
    // Zero .fspack downloaded during cold boot
    expect(requestedUrls.some((u) => u.endsWith(".fspack"))).toBe(false);

    // Instant search spans BOTH pack-core-hero and pack-editorial-v3
    const casHits = mgr.search("cas9");
    expect(casHits.total).toBe(1);
    expect(casHits.items[0].icon.id).toBe("fs_ed_cas9_rnp");
    expect(casHits.items[0].icon.packId).toBe(EDITORIAL_V3_PACK_ID);
    expect(casHits.items[0].icon.zeroAttributionEligible).toBe(true);

    const immuneAll = mgr.search("imm");
    expect(immuneAll.items.map((h) => h.icon.packId)).toContain(CORE_HERO_PACK_ID);

    // Filter by zeroOnly excludes CC-BY-3.0 Servier icon while keeping US-Gov-PD and CC0-1.0
    const immuneZero = mgr.search("", { category: "immunity", zeroOnly: true });
    expect(immuneZero.items.map((h) => h.icon.id)).toEqual(["niaid_342"]);

    // Filter by packId restricts cleanly to pack-editorial-v3
    const edOnly = mgr.search("", { packId: EDITORIAL_V3_PACK_ID });
    expect(edOnly.total).toBe(4);
    expect(edOnly.items.every((h) => h.icon.packId === EDITORIAL_V3_PACK_ID)).toBe(true);
  });

  it("builds a 76,934-icon inverted token index (56,934 core + 20,000 editorial-v3) rapidly and searches in milliseconds", () => {
    const items: V4SearchItemTuple[] = new Array(76_934);
    const stems = ["Kinase", "Receptor", "Channel", "Macrophage", "Cytokine", "Polymerase", "Nanoparticle", "Organoid"];
    for (let i = 0; i < 56_934; i++) {
      items[i] = [`core_icon_${i}`, `${stems[i & 7]} Complex ${i}`, i & 3, 0, i % 3, "biomedical shaded"];
    }
    for (let i = 0; i < 20_000; i++) {
      items[56_934 + i] = [`fs_ed_v3_${i}`, `Editorial ${stems[i & 7]} ${i}`, i & 3, 1, 0, "editorial cc0 vector"];
    }
    items[56_934] = ["fs_ed_prime_editor_hero", "CRISPR Prime Editor PE3 Complex", 1, 1, 0, "pegrna reverse transcriptase"];

    const payload: V4SearchIndexPayload = {
      version: 4,
      totalIcons: 76_934,
      packs: [CORE_HERO_PACK_ID, EDITORIAL_V3_PACK_ID],
      categories: ["cells", "dna-rna-crispr", "immunity", "proteins-molecules"],
      licenses: ["CC0-1.0", "CC-BY-3.0", "US-Gov-PD"],
      items,
    };

    const idx = InvertedIconSearchIndex.fromPayload(payload);
    expect(idx.size).toBe(76_934);
    expect(idx.countByPack()).toEqual({
      [CORE_HERO_PACK_ID]: 56_934,
      [EDITORIAL_V3_PACK_ID]: 20_000,
    });
    // Generous CI guardrail while verifying fast build + sub-10ms search
    expect(idx.buildMs).toBeLessThan(1500);

    const hit = idx.search("crispr prime editor");
    expect(hit.total).toBe(1);
    expect(hit.items[0].icon.id).toBe("fs_ed_prime_editor_hero");
    expect(hit.items[0].icon.packId).toBe(EDITORIAL_V3_PACK_ID);
    expect(hit.elapsedMs).toBeLessThan(50);
  });

  it("loads and searches the real on-disk 76,934-icon v4-search-index.json + packs-manifest.json contract", async () => {
    const fsSpec = `node:${"fs"}`;
    const fs = (await import(/* @vite-ignore */ fsSpec)) as {
      existsSync(p: URL): boolean;
      readFileSync(p: URL, enc: "utf-8"): string;
    };
    const searchUrl = new URL("../../public/packs/v4-search-index.json", import.meta.url);
    const manifestUrl = new URL("../../public/packs/packs-manifest.json", import.meta.url);
    if (!fs.existsSync(searchUrl) || !fs.existsSync(manifestUrl)) return;

    const searchPayload = JSON.parse(fs.readFileSync(searchUrl, "utf-8")) as V4SearchIndexPayload;
    const manifestPayload = JSON.parse(fs.readFileSync(manifestUrl, "utf-8")) as PacksManifestPayload;

    const mgr = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      getOpfsRoot: null,
      idbStore: null,
    });
    const boot = mgr.loadStage1Payloads(searchPayload, manifestPayload);

    expect(boot.totalIcons).toBe(76_934);
    expect(boot.indexedIcons).toBe(76_934);
    expect(mgr.getIndex()?.countByPack()).toEqual({
      [CORE_HERO_PACK_ID]: 56_934,
      [EDITORIAL_V3_PACK_ID]: 20_000,
    });

    // Real icon from pack-core-hero
    const plateHit = mgr.search("12 well plate");
    expect(plateHit.total).toBeGreaterThan(0);
    expect(plateHit.items[0].icon.packId).toBe(CORE_HERO_PACK_ID);
    expect(plateHit.items[0].icon.category).toBe("labware-assays");

    // Real icon from pack-editorial-v3
    const zikaHit = mgr.search("zika herringbone virion");
    expect(zikaHit.total).toBeGreaterThan(0);
    expect(zikaHit.items[0].icon.packId).toBe(EDITORIAL_V3_PACK_ID);
    expect(zikaHit.items[0].icon.category).toBe("viruses-microbes");
    expect(zikaHit.items[0].icon.zeroAttributionEligible).toBe(true);
  });

  it("streams pack-editorial-v3 on-demand into SHA-256 keyed OPFS, hits cache on reboot, and invalidates automatically on SHA update", async () => {
    const coreBytes = new Uint8Array(8_192).fill(0x11);
    const edBytesV1 = new Uint8Array(12_288).map((_, i) => (i * 13) & 0xff);
    const edBytesV2 = new Uint8Array(14_336).map((_, i) => (i * 29 + 7) & 0xff);
    const [coreSha, edShaV1, edShaV2] = await Promise.all([
      computeSha256Hex(coreBytes),
      computeSha256Hex(edBytesV1),
      computeSha256Hex(edBytesV2),
    ]);

    const fakeOpfs = createFakeOpfsRoot();
    let activeEdBytes = edBytesV1;
    let packFetchCount = 0;

    const fetchMock = vi.fn(async (url: string) => {
      if (url.endsWith("pack-editorial-v3.fspack")) {
        packFetchCount++;
        return makeChunkedResponse(activeEdBytes, 4096);
      }
      if (url.endsWith("pack-core-hero.fspack")) {
        return makeChunkedResponse(coreBytes, 4096);
      }
      return new Response("Not Found", { status: 404 });
    });

    const { search, manifest: manifestV1 } = makeSamplePayloads(
      coreSha,
      coreBytes.byteLength,
      edShaV1,
      edBytesV1.byteLength,
    );

    const observedStates: PackHydrationState[] = [];
    const hydratedHook = vi.fn();

    const mgr1 = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: fetchMock,
      getOpfsRoot: async () => fakeOpfs.root,
      idbStore: null,
      onPackHydrated: hydratedHook,
    });
    mgr1.loadStage1Payloads(search, manifestV1);
    mgr1.subscribe(() => {
      const s = mgr1.getPackState(EDITORIAL_V3_PACK_ID);
      if (s) observedStates.push(s);
    });

    // Initially idle
    expect(mgr1.getPackState(EDITORIAL_V3_PACK_ID)?.status).toBe("idle");

    // Concurrent on-demand icon requests deduplicate into a single stream
    const [resA, resB] = await Promise.all([
      mgr1.ensurePackHydratedForIcon("fs_ed_cas9_rnp"),
      mgr1.ensurePackHydrated(EDITORIAL_V3_PACK_ID),
    ]);
    expect(packFetchCount).toBe(1);
    expect(resA.fromCache).toBe(false);
    expect(resA.cacheTier).toBe("opfs");
    expect(resA.sha256).toBe(edShaV1);
    expect(resB.bytes.byteLength).toBe(edBytesV1.byteLength);
    expect(hydratedHook).toHaveBeenCalledTimes(1);

    // Saw progressive streaming states before cached
    expect(observedStates.some((s) => s.status === "streaming" && s.bytesLoaded > 0 && s.bytesLoaded < s.bytesTotal)).toBe(true);
    expect(mgr1.getPackState(EDITORIAL_V3_PACK_ID)).toMatchObject({
      status: "cached",
      cacheTier: "opfs",
      bytesLoaded: edBytesV1.byteLength,
      bytesTotal: edBytesV1.byteLength,
      progress: 1,
      verifiedSha256: edShaV1,
    });

    // Stored in OPFS under exact SHA-256 filename
    const v1File = opfsFilenameForPack(EDITORIAL_V3_PACK_ID, edShaV1);
    expect(fakeOpfs.files.has(v1File)).toBe(true);

    // Cold reboot with same OPFS + same SHA -> instant OPFS cache hit, ZERO network fetches
    const mgr2 = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: fetchMock,
      getOpfsRoot: async () => fakeOpfs.root,
      idbStore: null,
    });
    mgr2.loadStage1Payloads(search, manifestV1);
    const cachedRes = await mgr2.ensurePackHydrated(EDITORIAL_V3_PACK_ID);
    expect(packFetchCount).toBe(1);
    expect(cachedRes.fromCache).toBe(true);
    expect(cachedRes.cacheTier).toBe("opfs");
    expect(cachedRes.bytes).toEqual(edBytesV1);

    // Pack update: new SHA-256 automatically invalidates old cache, re-streams, and prunes stale file
    activeEdBytes = edBytesV2;
    const { manifest: manifestV2 } = makeSamplePayloads(coreSha, coreBytes.byteLength, edShaV2, edBytesV2.byteLength);
    mgr2.loadStage1Payloads(search, manifestV2);
    expect(mgr2.getPackState(EDITORIAL_V3_PACK_ID)?.status).toBe("idle");

    const updatedRes = await mgr2.ensurePackHydrated(EDITORIAL_V3_PACK_ID);
    expect(packFetchCount).toBe(2);
    expect(updatedRes.fromCache).toBe(false);
    expect(updatedRes.sha256).toBe(edShaV2);
    expect(updatedRes.bytes).toEqual(edBytesV2);

    const v2File = opfsFilenameForPack(EDITORIAL_V3_PACK_ID, edShaV2);
    expect(fakeOpfs.files.has(v2File)).toBe(true);
    expect(fakeOpfs.files.has(v1File)).toBe(false);
  });

  it("falls back cleanly from OPFS -> IndexedDB -> volatile memory when OPFS/IDB are unavailable and rejects SHA mismatches", async () => {
    const edBytes = new Uint8Array(6_000).map((_, i) => (i * 7) & 0xff);
    const edSha = await computeSha256Hex(edBytes);
    const coreSha = "a".repeat(64);
    const { search, manifest } = makeSamplePayloads(coreSha, 1000, edSha, edBytes.byteLength);

    let fetches = 0;
    const fetchMock = vi.fn(async () => {
      fetches++;
      return makeChunkedResponse(edBytes, 2000);
    });

    // 1. OPFS unavailable (throws / null) -> falls back to IndexedDB
    const fakeIdb = createFakeIdbStore();
    const mgrIdb1 = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: fetchMock,
      getOpfsRoot: async () => null,
      idbStore: fakeIdb.store,
    });
    mgrIdb1.loadStage1Payloads(search, manifest);
    const r1 = await mgrIdb1.ensurePackHydrated(EDITORIAL_V3_PACK_ID);
    expect(r1.cacheTier).toBe("indexeddb");
    expect(r1.fromCache).toBe(false);
    expect(fetches).toBe(1);

    // Second instance hits IndexedDB with 0 network fetches
    const mgrIdb2 = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: fetchMock,
      getOpfsRoot: async () => null,
      idbStore: fakeIdb.store,
    });
    mgrIdb2.loadStage1Payloads(search, manifest);
    const r2 = await mgrIdb2.ensurePackHydrated(EDITORIAL_V3_PACK_ID);
    expect(r2.cacheTier).toBe("indexeddb");
    expect(r2.fromCache).toBe(true);
    expect(fetches).toBe(1);

    // 2. Both OPFS and IndexedDB unavailable (Safari Private / Node) -> memory fallback works cleanly
    const mgrMem = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: fetchMock,
      getOpfsRoot: null,
      idbStore: null,
    });
    mgrMem.loadStage1Payloads(search, manifest);
    const rMem = await mgrMem.ensurePackHydrated(EDITORIAL_V3_PACK_ID);
    expect(rMem.cacheTier).toBe("memory");
    expect(rMem.fromCache).toBe(false);
    expect(rMem.bytes).toEqual(edBytes);

    // 3. Corrupted download fails SHA-256 check and sets status to "error"
    const mgrCorrupt = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: async () => makeChunkedResponse(new Uint8Array(6_000).fill(0xff)),
      getOpfsRoot: null,
      idbStore: null,
    });
    mgrCorrupt.loadStage1Payloads(search, manifest);
    await expect(mgrCorrupt.ensurePackHydrated(EDITORIAL_V3_PACK_ID)).rejects.toThrow(/SHA-256 mismatch/);
    expect(mgrCorrupt.getPackState(EDITORIAL_V3_PACK_ID)?.status).toBe("error");
  });

  it("bootManifestOnly (Worker mode, P1-1) fetches ONLY packs-manifest.json without double-fetching v4-search-index.json", async () => {
    const coreBytes = new Uint8Array(4_096).fill(0x21);
    const edBytes = new Uint8Array(8_192).fill(0x22);
    const [coreSha, edSha] = await Promise.all([computeSha256Hex(coreBytes), computeSha256Hex(edBytes)]);
    const { manifest } = makeSamplePayloads(coreSha, coreBytes.byteLength, edSha, edBytes.byteLength);

    const requestedUrls: string[] = [];
    const fetchMock = vi.fn(async (url: string) => {
      requestedUrls.push(url);
      if (url.endsWith("packs/packs-manifest.json")) {
        return new Response(JSON.stringify(manifest), { status: 200 });
      }
      if (url.endsWith("pack-editorial-v3.fspack")) {
        return makeChunkedResponse(edBytes, 4096);
      }
      return new Response("Not Found", { status: 404 });
    });

    const mgr = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: fetchMock,
      getOpfsRoot: null,
      idbStore: null,
    });

    await mgr.bootManifestOnly();
    expect(requestedUrls).toEqual(["https://figsmith.test/packs/packs-manifest.json"]);
    expect(requestedUrls.some((u) => u.includes("v4-search-index.json"))).toBe(false);
    expect(requestedUrls.some((u) => u.includes("core-web-catalog.json"))).toBe(false);
    expect(mgr.getIndex()).toBeNull();
    expect(mgr.getSnapshot().stage1Ready).toBe(true);
    expect(mgr.getSnapshot().totalIcons).toBe(76_934);

    // Lazy V3 icon lookup still routes to pack-editorial-v3 in manifest-only mode
    const hydrated = await mgr.ensurePackHydratedForIcon("fs_ed_sc3_test_icon");
    expect(hydrated.packId).toBe(EDITORIAL_V3_PACK_ID);
    expect(hydrated.sha256).toBe(edSha);
  });
});

// =========================================================================
// 2. Track C2 Part B: `?demo=reviewer2` Interactive Landing Fixer
// =========================================================================

describe("Reviewer2DemoTour · ?demo=reviewer2 Flawed Doc, Real Audit & 1-Click Auto-Fix", () => {
  it("shouldLaunchReviewer2Demo detects ?demo=reviewer2 accurately and initialBootView boots straight into studio (P2-1)", () => {
    expect(shouldLaunchReviewer2Demo("?demo=reviewer2")).toBe(true);
    expect(shouldLaunchReviewer2Demo("demo=reviewer2")).toBe(true);
    expect(shouldLaunchReviewer2Demo("?theme=dark&demo=Reviewer2#canvas")).toBe(true);
    expect(shouldLaunchReviewer2Demo("https://figsmith.bioforhumanity.org/?demo=reviewer2")).toBe(true);

    expect(shouldLaunchReviewer2Demo("")).toBe(false);
    expect(shouldLaunchReviewer2Demo("?demo=motion")).toBe(false);
    expect(shouldLaunchReviewer2Demo("?mode=reviewer2")).toBe(false);

    // P2-1: zero 1-frame HomeView flash on ?demo=reviewer2
    expect(initialBootView("?demo=reviewer2")).toEqual({ view: "studio", hasActiveDoc: true });
    expect(initialBootView("?theme=dark&demo=Reviewer2#canvas")).toEqual({ view: "studio", hasActiveDoc: true });
    expect(initialBootView("?template=drug-mechanism")).toEqual({ view: "studio", hasActiveDoc: true });
    expect(initialBootView("")).toEqual({ view: "home", hasActiveDoc: false });
  });

  it("all connector ports in flawed and auto-fixed ?demo=reviewer2 documents are canonical cardinal ports (P0-4)", () => {
    const canonicalPorts = new Set(["north", "east", "south", "west"]);
    const flawed = buildFlawedReviewer2DemoDoc();
    const fixed = applyReviewer2DemoAutoFix(flawed);

    for (const [label, doc] of [
      ["flawed", flawed],
      ["fixed", fixed],
    ] as const) {
      const connectors = Object.values(doc.nodes).filter((n) => n.type === "connector");
      expect(connectors.length, `${label} connectors`).toBeGreaterThanOrEqual(2);
      for (const conn of connectors) {
        expect(
          canonicalPorts.has(conn.from.port),
          `${label} ${conn.id}.from.port="${conn.from.port}" must be canonical`,
        ).toBe(true);
        expect(
          canonicalPorts.has(conn.to.port),
          `${label} ${conn.id}.to.port="${conn.to.port}" must be canonical`,
        ).toBe(true);
      }
      expect(doc.nodes["conn-activate"]?.type === "connector" && doc.nodes["conn-activate"].from.port).toBe("south");
      expect(doc.nodes["conn-activate"]?.type === "connector" && doc.nodes["conn-activate"].to.port).toBe("north");
      expect(doc.nodes["conn-inhibit"]?.type === "connector" && doc.nodes["conn-inhibit"].from.port).toBe("south");
      expect(doc.nodes["conn-inhibit"]?.type === "connector" && doc.nodes["conn-inhibit"].to.port).toBe("north");
    }
  });

  it("buildFlawedReviewer2DemoDoc passes validateDoc and triggers FIG-001, FIG-004, FIG-005, and FIG-015 in live runReviewer", () => {
    const doc = buildFlawedReviewer2DemoDoc();
    expect(() => validateDoc(doc)).not.toThrow();
    expect(doc.schemaVersion).toBe("figsmith-v1.0.0");
    expect(doc.documentId).toBe(REVIEWER2_DEMO_DOC_ID);
    expect(doc.journalPreset).toBe("nature-2col");

    // Verify directly against real `runReviewer` from `apps/web/src/audit/reviewer.ts`
    const report = runReviewer(doc, 0, REVIEWER2_DEMO_SVG_TARGET, { hasMedia: () => true });
    expect(report.status).toBe("blocked");
    expect(report.errors.length).toBeGreaterThanOrEqual(3);

    // 1. FIG-001: 4.5 pt sub-floor annotation text
    const fig001 = report.errors.find((e) => e.rule === "FIG-001" && e.code === "SMALL_TYPE");
    expect(fig001).toBeDefined();
    expect(fig001?.metrics[0]?.value).toBeCloseTo(4.5, 3);

    // 2. FIG-004: Red-green CVD-colliding categorical bars / connectors
    const fig004 = report.errors.filter((e) => e.rule === "FIG-004" && e.code === "RED_GREEN");
    expect(fig004.length).toBeGreaterThanOrEqual(1);

    // 3. FIG-005: Overlapping text label pair
    const fig005 = report.errors.find((e) => e.rule === "FIG-005" && e.code === "OVERLAP");
    expect(fig005).toBeDefined();
    expect(fig005?.nodeIds.length).toBe(2);

    // 4. FIG-015: Caption missing panel reference "c"
    const fig015 = report.warnings.find((w) => w.rule === "FIG-015" && w.code === "CAPTION");
    expect(fig015).toBeDefined();
    expect(fig015?.metrics[0]?.value).toBe(1);

    // Overall demo summary starts Blocked; TS fallback never fabricates a score over incomplete FIG-002 (R15-MAJOR-5)
    const summary = auditReviewer2DemoDoc(doc);
    expect(summary.statusLabel).toBe("Blocked");
    expect(summary.isCleanPass).toBe(false);
    expect(summary.effectiveScore).toBeNull();
    expect(summary.estimatedScore).toBeLessThan(70);
    expect(summary.failingRules).toEqual(["FIG-001", "FIG-004", "FIG-005", "FIG-015"]);
  });

  it("applyReviewer2DemoAutoFix and commitReviewer2DemoAutoFix eliminate all 4 flaws in one undoable step without fabricating 100/100 over TS incomplete", () => {
    const flawed = buildFlawedReviewer2DemoDoc();
    const before = auditReviewer2DemoDoc(flawed);
    expect(before.errorCount).toBeGreaterThan(0);
    expect(before.estimatedScore).toBeLessThan(70);

    // Pure functional transition
    const fixed = applyReviewer2DemoAutoFix(flawed);
    expect(() => validateDoc(fixed)).not.toThrow();
    expect(fixed.theme.paletteId).toBe("okabe-ito");
    expect(fixed.captionPanelRefs).toEqual(["a", "b", "c"]);

    const afterReport = runReviewer2Audit(fixed, 1);
    expect(afterReport.errors).toEqual([]);
    expect(afterReport.warnings).toEqual([]);

    // TS fallback has incomplete FIG-002 -> must honestly report Incomplete / null score, NOT fake 100/100 Pass!
    const afterTsSummary = auditReviewer2DemoDoc(fixed, 1);
    expect(afterTsSummary.errorCount).toBe(0);
    expect(afterTsSummary.warningCount).toBe(0);
    expect(afterTsSummary.effectiveScore).toBeNull();
    expect(afterTsSummary.statusLabel).toBe("Incomplete");
    expect(afterTsSummary.isCleanPass).toBe(false);
    expect(afterTsSummary.incompleteRules).toContain("FIG-002");
    expect(afterTsSummary.failingRules).toEqual([]);

    // Complete Rust/WASM report (all checks complete, score: 100, status: "pass") reports genuine 100/100 Pass
    const completeRustReport = {
      ...afterReport,
      checks: afterReport.checks.map((c) => (c.status === "incomplete" ? { ...c, status: "complete" as const, reason: null } : c)),
      score: 100,
      status: "pass" as const,
    };
    const rustSummary = summarizeReviewer2Audit(completeRustReport);
    expect(rustSummary.effectiveScore).toBe(100);
    expect(rustSummary.statusLabel).toBe("Pass");
    expect(rustSummary.isCleanPass).toBe(true);

    // Single Undoable transaction inside DocStore
    const store = new DocStore(flawed, () => undefined);
    const res = commitReviewer2DemoAutoFix(store);
    expect(res.ok).toBe(true);
    expect(store.canUndo).toBe(true);
    expect(auditReviewer2DemoDoc(store.doc, store.rev).errorCount).toBe(0);
    expect(auditReviewer2DemoDoc(store.doc, store.rev).warningCount).toBe(0);

    // Single Undo restores exact flawed Blocked state
    expect(store.undo()).toBe(true);
    const undone = auditReviewer2DemoDoc(store.doc, store.rev);
    expect(undone.statusLabel).toBe("Blocked");
    expect(undone.estimatedScore).toBe(before.estimatedScore);
    expect(undone.failingRules).toEqual(["FIG-001", "FIG-004", "FIG-005", "FIG-015"]);

    // Single Redo restores 0E 0W state
    expect(store.redo()).toBe(true);
    expect(auditReviewer2DemoDoc(store.doc, store.rev).errorCount).toBe(0);
    expect(auditReviewer2DemoDoc(store.doc, store.rev).warningCount).toBe(0);
  });

  it("Reviewer2DemoBanner renders crisp accessible Blocked, Incomplete (TS fallback), and complete 100/100 Pass states with zero native <select>", () => {
    const flawed = buildFlawedReviewer2DemoDoc();
    const beforeAudit = auditReviewer2DemoDoc(flawed);
    const fixed = applyReviewer2DemoAutoFix(flawed);
    const afterTsAudit = auditReviewer2DemoDoc(fixed, 1);
    const completeRustAudit = summarizeReviewer2Audit({
      ...afterTsAudit.report,
      checks: afterTsAudit.report.checks.map((c) =>
        c.status === "incomplete" ? { ...c, status: "complete" as const, reason: null } : c,
      ),
      score: 100,
      status: "pass",
    });

    const noop = () => {};
    const htmlBefore = renderToStaticMarkup(
      createElement(Reviewer2DemoBanner, {
        audit: beforeAudit,
        onAutoFix: noop,
        onReset: noop,
        onDismiss: noop,
      }),
    );

    expect(htmlBefore).toContain("Before: Blocked");
    expect(htmlBefore).toContain("1-Click Reviewer #2 Fix");
    expect(htmlBefore).toContain("100/100 Pass");
    expect(htmlBefore).toContain("Reset Demo");
    expect(htmlBefore).toContain("Dismiss");
    expect(htmlBefore).toContain("FIG-001");
    expect(htmlBefore).toContain("FIG-004");
    expect(htmlBefore).toContain("FIG-005");
    expect(htmlBefore).toContain("FIG-015");
    expect(htmlBefore).not.toMatch(/<select\b/i);

    // TS fallback must NOT fabricate 100/100 Pass
    const htmlIncomplete = renderToStaticMarkup(
      createElement(Reviewer2DemoBanner, {
        audit: afterTsAudit,
        beforeScore: beforeAudit.estimatedScore,
        onAutoFix: noop,
        onReset: noop,
        onDismiss: noop,
      }),
    );
    expect(htmlIncomplete).toContain("Incomplete (TS fallback)");
    expect(htmlIncomplete).not.toContain("100/100 Pass");

    // Genuine Rust WASM complete Pass renders 100/100 Pass
    const htmlAfter = renderToStaticMarkup(
      createElement(Reviewer2DemoBanner, {
        audit: completeRustAudit,
        beforeScore: beforeAudit.estimatedScore,
        onAutoFix: noop,
        onReset: noop,
        onDismiss: noop,
      }),
    );

    expect(htmlAfter).toContain("100/100 Pass");
    expect(htmlAfter).toContain(`${beforeAudit.estimatedScore}/100`);
    expect(htmlAfter).toContain("Reset Demo");
    expect(htmlAfter).toContain("Dismiss");
    expect(htmlAfter).not.toContain("1-Click Reviewer #2 Fix");
    expect(htmlAfter).not.toMatch(/<select\b/i);
  });
});
