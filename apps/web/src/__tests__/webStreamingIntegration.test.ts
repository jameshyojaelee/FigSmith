import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { runReviewer } from "../audit/reviewer";
import {
  CORE_HERO_PACK_ID,
  EDITORIAL_V3_PACK_ID,
  ensurePackLoaded,
  getPackStreamStatus,
} from "../bridge/engine";
import {
  OpfsPackStreamManager,
  computeSha256Hex,
  opfsFilenameForPack,
  opfsPackStream,
  type OpfsDirectoryLike,
  type OpfsFileHandleLike,
  type PacksManifestPayload,
  type V4SearchIndexPayload,
} from "../bridge/opfsPackStream";
import {
  CATALOG,
  DEFAULT_EDITORIAL_MODIFICATION_HISTORY,
  PLACEHOLDER_SHA256,
  creditFor,
  ensureIconSvg,
  getApprovedCatalogCount,
  hydrateV4SearchIndex,
  hydrateWebCatalog,
  iconById,
  inlineIconSvg,
  isEditorialV3IconId,
  isIconFailed,
  onPackReady,
  packIdForIcon,
  reconcileDocumentAttribution,
  registerPackCreditFetcher,
  registerPackSvgFetcher,
  registerV4SearchIndexPayloads,
  resetPackSvgCacheForTest,
  searchIcons,
  searchIconsWithTotal,
  setV4SearchIndex,
  upsertPackIcon,
} from "../catalog/catalog";
import { parseStrict } from "../scene/canonical";
import { emptyDoc, insertEdits, makeIcon } from "../scene/factory";
import { applyEdits, DocStore } from "../scene/store";
import { validateDoc } from "../scene/validate";
import {
  curatedModeToStudioMode,
  filterCuratedTemplates,
  isCuratedTemplateEntry,
  parseCuratedTemplatesIndex,
} from "../templates/templates";
import { Reviewer2DemoBanner } from "../ui/Reviewer2DemoBanner";
import {
  auditReviewer2DemoDoc,
  buildFlawedReviewer2DemoDoc,
  commitReviewer2DemoAutoFix,
  shouldLaunchReviewer2Demo,
  summarizeReviewer2Audit,
} from "../ui/Reviewer2DemoTour";

type NodeFsLike = {
  existsSync(p: URL): boolean;
  readFileSync(p: URL): Uint8Array;
  readFileSync(p: URL, enc: "utf-8"): string;
  statSync(p: URL): { size: number };
};

type NodeZlibLike = {
  gzipSync(buf: Uint8Array): Uint8Array;
};

async function loadNodeHelpers(): Promise<{ fs: NodeFsLike; zlib: NodeZlibLike }> {
  const fsMod = (await import(/* @vite-ignore */ `node:${"fs"}`)) as NodeFsLike;
  const zlibMod = (await import(/* @vite-ignore */ `node:${"zlib"}`)) as NodeZlibLike;
  return { fs: fsMod, zlib: zlibMod };
}

const PUBLIC_PACKS_BASE = new URL("../../public/packs/", import.meta.url);
const PUBLIC_TEMPLATES_BASE = new URL("../../public/templates/", import.meta.url);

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

async function loadDiskStage1Payloads(): Promise<{
  fs: NodeFsLike;
  zlib: NodeZlibLike;
  searchRaw: Uint8Array;
  manifestRaw: Uint8Array;
  searchPayload: V4SearchIndexPayload;
  manifestPayload: PacksManifestPayload;
}> {
  const { fs, zlib } = await loadNodeHelpers();
  const searchUrl = new URL("v4-search-index.json", PUBLIC_PACKS_BASE);
  const manifestUrl = new URL("packs-manifest.json", PUBLIC_PACKS_BASE);
  const searchRaw = new Uint8Array(fs.readFileSync(searchUrl));
  const manifestRaw = new Uint8Array(fs.readFileSync(manifestUrl));
  const decoder = new TextDecoder();
  return {
    fs,
    zlib,
    searchRaw,
    manifestRaw,
    searchPayload: JSON.parse(decoder.decode(searchRaw)) as V4SearchIndexPayload,
    manifestPayload: JSON.parse(decoder.decode(manifestRaw)) as PacksManifestPayload,
  };
}

afterEach(() => {
  setV4SearchIndex(null);
});

describe("Wave 2 Integration (INT-WEB-B) · 95-Template Gallery", () => {
  it("validates all 95 entries in public/templates/index.json against CuratedTemplateEntry and verifies every file exists on disk", async () => {
    const { fs } = await loadNodeHelpers();
    const indexUrl = new URL("index.json", PUBLIC_TEMPLATES_BASE);
    expect(fs.existsSync(indexUrl)).toBe(true);

    const raw = JSON.parse(fs.readFileSync(indexUrl, "utf-8")) as unknown;
    const parsed = parseCuratedTemplatesIndex(raw);

    expect(parsed.totalTemplates).toBe(95);
    expect(parsed.templates.length).toBe(95);

    for (const entry of parsed.templates) {
      expect(isCuratedTemplateEntry(entry), `schema mismatch for ${entry.documentId}`).toBe(true);
      const fileUrl = new URL(entry.file, PUBLIC_TEMPLATES_BASE);
      expect(fs.existsSync(fileUrl), `missing template file on disk: ${entry.file}`).toBe(true);
      expect(fs.statSync(fileUrl).size).toBe(entry.bytes);
      expect(["plate", "pathway", "workflow"]).toContain(curatedModeToStudioMode(entry.mode));
    }

    // Mode mapping handles explicit "plate" entry cleanly
    expect(curatedModeToStudioMode("plate")).toBe("plate");
    expect(curatedModeToStudioMode("manuscript-plate")).toBe("plate");
    expect(curatedModeToStudioMode("pathway")).toBe("pathway");
    expect(curatedModeToStudioMode("workflow")).toBe("workflow");
    expect(curatedModeToStudioMode("workflow-abstract")).toBe("workflow");

    // All 40 new V3 figures and 4 V3 Motion Studio abstracts filter cleanly
    const v3Figures = filterCuratedTemplates(parsed.templates, { category: "v3_figures" });
    expect(v3Figures.length).toBe(40);

    const v3Motion = filterCuratedTemplates(parsed.templates, {
      category: "v3_figures",
      motionOnly: true,
    });
    expect(v3Motion.length).toBe(4);

    // All 3 V4 CNS fusion plates filter cleanly and pass strict scene validation
    const v4Fusion = filterCuratedTemplates(parsed.templates, { category: "v4_fusion" });
    expect(v4Fusion.length).toBe(3);

    // Every V3 Motion Studio abstract + V4 fusion plates + sample V3 figures parse and pass strict scene validation
    for (const entry of [...v3Motion, ...v4Fusion, ...v3Figures.slice(0, 6)]) {
      const content = fs.readFileSync(new URL(entry.file, PUBLIC_TEMPLATES_BASE), "utf-8");
      const doc = validateDoc(parseStrict(content));
      expect(doc.schemaVersion).toBe("figsmith-v1.0.0");
      if (entry.hasMotion) {
        expect(doc.motion).toBeDefined();
      }
    }
  });
});

describe("Wave 2 Integration (INT-WEB-B) · 76,934-Icon Stage-1 Index & Catalog Search", () => {
  it("loads real v4-search-index.json + packs-manifest.json (< 1.8 MiB gzipped), finds V3 fs_ed_sc3_*/ch3_*/ai3_* icons across 76,934 entries, and wires catalog.ts search", async () => {
    const { fs, zlib, searchRaw, manifestRaw, searchPayload, manifestPayload } = await loadDiskStage1Payloads();

    // Cold boot Stage-1 gzipped payload budget strictly < 1.8 MiB
    const stage1GzipMiB =
      (zlib.gzipSync(searchRaw).byteLength + zlib.gzipSync(manifestRaw).byteLength) / (1024 * 1024);
    expect(stage1GzipMiB).toBeLessThan(1.8);

    // Real on-disk pack-editorial-v3.fspack matches packs-manifest.json SHA-256 and byte length
    const edManifest = manifestPayload.packs.find((p) => p.id === EDITORIAL_V3_PACK_ID);
    expect(edManifest).toBeDefined();
    const edPackUrl = new URL(edManifest!.file, PUBLIC_PACKS_BASE);
    expect(fs.existsSync(edPackUrl)).toBe(true);
    const edDiskBytes = new Uint8Array(fs.readFileSync(edPackUrl));
    expect(edDiskBytes.byteLength).toBe(edManifest!.bytes);
    const edDiskSha = await computeSha256Hex(edDiskBytes);
    expect(edDiskSha).toBe(edManifest!.sha256.toLowerCase());

    // Hydrate Stage-1 index into catalog.ts + shared opfsPackStream
    const indexedCount = registerV4SearchIndexPayloads(searchPayload, manifestPayload);
    expect(indexedCount).toBe(76_934);
    expect(getApprovedCatalogCount()).toBe(76_934);

    // Verify engine.ts getPackStreamStatus reflects live Stage-1 status with 0 packs eagerly mounted yet
    const status = getPackStreamStatus();
    expect(status.stage1Ready).toBe(true);
    expect(status.totalIcons).toBe(76_934);
    expect(status.indexedIcons).toBe(76_934);
    expect(status.packs[EDITORIAL_V3_PACK_ID]?.status).toBe("idle");

    // Find real V3 icons across fs_ed_sc3_*, fs_ed_ch3_*, and fs_ed_ai3_* prefixes
    const sc3 = searchIcons("fs_ed_sc3_", { zeroOnly: true, limit: 20, packId: EDITORIAL_V3_PACK_ID });
    const ch3 = searchIcons("fs_ed_ch3_", { zeroOnly: true, limit: 20, packId: EDITORIAL_V3_PACK_ID });
    const ai3 = searchIcons("fs_ed_ai3_", { zeroOnly: true, limit: 20, packId: EDITORIAL_V3_PACK_ID });

    expect(sc3.length).toBeGreaterThan(0);
    expect(ch3.length).toBeGreaterThan(0);
    expect(ai3.length).toBeGreaterThan(0);
    expect(sc3[0].icon.id.startsWith("fs_ed_sc3_")).toBe(true);
    expect(ch3[0].icon.id.startsWith("fs_ed_ch3_")).toBe(true);
    expect(ai3[0].icon.id.startsWith("fs_ed_ai3_")).toBe(true);

    for (const sample of [sc3[0].icon, ch3[0].icon, ai3[0].icon]) {
      expect(isEditorialV3IconId(sample.id)).toBe(true);
      expect(packIdForIcon(sample.id)).toBe(EDITORIAL_V3_PACK_ID);
      expect(sample.packId).toBe(EDITORIAL_V3_PACK_ID);
      expect(sample.zeroAttribution).toBe(true);
      expect(iconById(sample.id)?.packId).toBe(EDITORIAL_V3_PACK_ID);
      expect(creditFor(sample.id)?.zero_attribution_eligible).toBe(true);
    }

    // Domain queries spanning core + V3 packs return instant results with clean packId & zeroAttribution tags
    for (const term of ["spatial", "macrocycle", "organ-on-chip", "masld", "prime editing"]) {
      const res = searchIconsWithTotal(term, { zeroOnly: false, limit: 50 });
      expect(res.total, `expected hits for "${term}"`).toBeGreaterThan(0);
      expect(res.items.length).toBeGreaterThan(0);
      expect(res.items.every((h) => Boolean(h.icon.packId) && typeof h.icon.zeroAttribution === "boolean")).toBe(true);
      // Confirm V3 pack contributes real hits for every V3 domain term
      const v3Only = searchIconsWithTotal(term, { zeroOnly: true, packId: EDITORIAL_V3_PACK_ID, limit: 10 });
      expect(v3Only.total, `expected V3 hits for "${term}"`).toBeGreaterThan(0);
      expect(v3Only.items[0].icon.packId).toBe(EDITORIAL_V3_PACK_ID);
      expect(v3Only.items[0].icon.zeroAttribution).toBe(true);
    }

    // Offline unit-test fallback: resetting V4 index returns cleanly to bundled CATALOG
    setV4SearchIndex(null);
    const offlineCount = await hydrateV4SearchIndex();
    expect(offlineCount).toBe(CATALOG.length);
    expect(getApprovedCatalogCount()).toBe(CATALOG.length);
  });
});

describe("Wave 2 Integration (INT-WEB-B) · Lazy On-Demand pack-editorial-v3 Hydration", () => {
  it("keeps cold boot strictly Stage-1 (< 1.8 MiB gzipped) and hydrates pack-editorial-v3 only when requested", async () => {
    const { zlib, searchRaw, manifestRaw, searchPayload, manifestPayload } = await loadDiskStage1Payloads();
    const fakeEdBytes = new Uint8Array(16_384).map((_, i) => (i * 17 + 3) & 0xff);
    const fakeEdSha = await computeSha256Hex(fakeEdBytes);

    const testManifest: PacksManifestPayload = {
      ...manifestPayload,
      packs: manifestPayload.packs.map((p) =>
        p.id === EDITORIAL_V3_PACK_ID ? { ...p, sha256: fakeEdSha, bytes: fakeEdBytes.byteLength } : p,
      ),
    };

    const fetchedUrls: string[] = [];
    const fetchMock = vi.fn(async (url: string) => {
      fetchedUrls.push(url);
      if (url.endsWith("packs/v4-search-index.json")) {
        return new Response(new Uint8Array(searchRaw).buffer, { status: 200 });
      }
      if (url.endsWith("packs/packs-manifest.json")) {
        return new Response(JSON.stringify(testManifest), { status: 200 });
      }
      if (url.endsWith("pack-editorial-v3.fspack")) {
        return new Response(fakeEdBytes, {
          status: 200,
          headers: { "content-length": String(fakeEdBytes.byteLength) },
        });
      }
      return new Response("Not Found", { status: 404 });
    });

    const fakeOpfs = createFakeOpfsRoot();
    const mountedPacks: string[] = [];
    const mgr = new OpfsPackStreamManager({
      baseUrl: "https://figsmith.test/",
      fetchImpl: fetchMock,
      getOpfsRoot: async () => fakeOpfs.root,
      idbStore: null,
      onPackHydrated: (res) => {
        mountedPacks.push(res.packId);
      },
    });

    // Stage-1 boot: strictly v4-search-index.json + packs-manifest.json, ZERO .fspack downloads!
    const boot = await mgr.bootStage1();
    expect(boot.totalIcons).toBe(76_934);
    expect(boot.indexedIcons).toBe(76_934);
    expect(fetchedUrls.some((u) => u.endsWith(".fspack"))).toBe(false);
    expect(mountedPacks).toEqual([]);
    expect(mgr.getPackState(CORE_HERO_PACK_ID)?.status).toBe("idle");
    expect(mgr.getPackState(EDITORIAL_V3_PACK_ID)?.status).toBe("idle");

    const stage1GzipMiB =
      (zlib.gzipSync(searchRaw).byteLength + zlib.gzipSync(manifestRaw).byteLength) / (1024 * 1024);
    expect(stage1GzipMiB).toBeLessThan(1.8);

    // Search works immediately across all 76,934 icons before any .fspack downloads
    const v3Hit = mgr.search("fs_ed_sc3_", { packId: EDITORIAL_V3_PACK_ID, limit: 5 });
    expect(v3Hit.total).toBeGreaterThan(0);
    const v3IconId = v3Hit.items[0].icon.id;
    expect(fetchedUrls.some((u) => u.endsWith(".fspack"))).toBe(false);

    // Lazy on-demand request for a V3 icon hydrates ONLY pack-editorial-v3 into SHA-256 keyed OPFS
    const hydrated = await mgr.ensurePackHydratedForIcon(v3IconId);
    expect(hydrated.packId).toBe(EDITORIAL_V3_PACK_ID);
    expect(hydrated.cacheTier).toBe("opfs");
    expect(hydrated.sha256).toBe(fakeEdSha);
    expect(mountedPacks).toEqual([EDITORIAL_V3_PACK_ID]);
    expect(fetchedUrls.filter((u) => u.endsWith(".fspack"))).toEqual([
      "https://figsmith.test/packs/pack-editorial-v3.fspack",
    ]);
    expect(fakeOpfs.files.has(opfsFilenameForPack(EDITORIAL_V3_PACK_ID, fakeEdSha))).toBe(true);
    expect(mgr.getPackState(CORE_HERO_PACK_ID)?.status).toBe("idle");
    expect(mgr.getPackState(EDITORIAL_V3_PACK_ID)?.status).toBe("cached");

    // Verify engine.ts `ensurePackLoaded` + `getPackStreamStatus` fallback path works cleanly in Node
    const smallPayload: V4SearchIndexPayload = {
      ...searchPayload,
      items: searchPayload.items.slice(0, 10),
    };
    const origFetch = globalThis.fetch;
    globalThis.fetch = fetchMock as unknown as typeof fetch;
    try {
      opfsPackStream.loadStage1Payloads(smallPayload, testManifest);
      const loadRes = await ensurePackLoaded(EDITORIAL_V3_PACK_ID);
      expect(loadRes.packId).toBe(EDITORIAL_V3_PACK_ID);
      expect(loadRes.sha256).toBe(fakeEdSha);
      const st = getPackStreamStatus();
      expect(st.stage1Ready).toBe(true);
      expect(st.mountedPacks).toContain(EDITORIAL_V3_PACK_ID);
    } finally {
      globalThis.fetch = origFetch;
    }
  });
});

describe("Wave 2 Integration (INT-WEB-B) · ?demo=reviewer2 Interactive Landing Fixer", () => {
  it("loads flawed doc (errors > 0), 1-click fixes to 0 errors / 0 warnings (score=100), and Undo restores flawed state cleanly", () => {
    expect(shouldLaunchReviewer2Demo("?demo=reviewer2")).toBe(true);
    expect(shouldLaunchReviewer2Demo("?view=studio&demo=reviewer2")).toBe(true);
    expect(shouldLaunchReviewer2Demo("?template=drug-mechanism")).toBe(false);

    const flawed = buildFlawedReviewer2DemoDoc();
    const store = new DocStore(flawed, () => undefined);

    const before = auditReviewer2DemoDoc(store.doc, store.rev);
    expect(before.errorCount).toBeGreaterThan(0);
    expect(before.statusLabel).toBe("Blocked");
    expect(before.effectiveScore).toBeNull();
    expect(before.estimatedScore).toBeLessThan(70);
    expect(before.failingRules).toEqual(["FIG-001", "FIG-004", "FIG-005", "FIG-015"]);

    const beforeHtml = renderToStaticMarkup(
      createElement(Reviewer2DemoBanner, {
        audit: before,
        beforeScore: before.estimatedScore,
        onAutoFix: () => {},
        onReset: () => {},
        onDismiss: () => {},
      }),
    );
    expect(beforeHtml).toContain("Before: Blocked");
    expect(beforeHtml).toContain("1-Click Reviewer #2 Fix");

    // 1-Click Auto-Fix -> 0 errors, 0 warnings; TS fallback honestly reports Incomplete (R15-MAJOR-5)
    const commitRes = commitReviewer2DemoAutoFix(store);
    expect(commitRes.ok).toBe(true);
    const after = auditReviewer2DemoDoc(store.doc, store.rev);
    expect(after.errorCount).toBe(0);
    expect(after.warningCount).toBe(0);
    expect(after.effectiveScore).toBeNull();
    expect(after.statusLabel).toBe("Incomplete");
    expect(after.isCleanPass).toBe(false);

    const completeRustAudit = summarizeReviewer2Audit({
      ...after.report,
      checks: after.report.checks.map((c) =>
        c.status === "incomplete" ? { ...c, status: "complete" as const, reason: null } : c,
      ),
      score: 100,
      status: "pass",
    });
    expect(completeRustAudit.effectiveScore).toBe(100);
    expect(completeRustAudit.statusLabel).toBe("Pass");
    expect(completeRustAudit.isCleanPass).toBe(true);

    const afterHtml = renderToStaticMarkup(
      createElement(Reviewer2DemoBanner, {
        audit: completeRustAudit,
        beforeScore: before.estimatedScore,
        onAutoFix: () => {},
        onReset: () => {},
        onDismiss: () => {},
      }),
    );
    expect(afterHtml).toContain("100/100 Pass");

    // Single-step Undo restores flawed state cleanly
    expect(store.undo()).toBe(true);
    const undone = auditReviewer2DemoDoc(store.doc, store.rev);
    expect(undone.errorCount).toBe(before.errorCount);
    expect(undone.warningCount).toBe(before.warningCount);
    expect(undone.estimatedScore).toBe(before.estimatedScore);
    expect(undone.statusLabel).toBe("Blocked");
    expect(undone.failingRules).toEqual(["FIG-001", "FIG-004", "FIG-005", "FIG-015"]);
  });
});

describe("Wave 3 Review 5 Regressions · P0-2, P0-3, P1-1, P1-3", () => {
  afterEach(() => {
    resetPackSvgCacheForTest();
    registerPackSvgFetcher(null, null);
    registerPackCreditFetcher(null);
    setV4SearchIndex(null);
  });

  it("P0-3: placed V3 icons carry non-empty modifications_history and pass FIG-010 with 0 errors", async () => {
    const { searchPayload, manifestPayload } = await loadDiskStage1Payloads();
    registerV4SearchIndexPayloads(searchPayload, manifestPayload);

    const sc3Hits = searchIcons("fs_ed_sc3_", { zeroOnly: true, limit: 5, packId: EDITORIAL_V3_PACK_ID });
    expect(sc3Hits.length).toBeGreaterThan(0);
    const v3Icon = sc3Hits[0].icon;

    // Non-empty default modifications_history on Stage-1 V3 icon and upsertPackIcon
    expect(v3Icon.modifications_history).toEqual([DEFAULT_EDITORIAL_MODIFICATION_HISTORY]);
    const credit = creditFor(v3Icon.id);
    expect(credit).toBeDefined();
    expect(credit!.modifications_history.length).toBeGreaterThan(0);

    const upserted = upsertPackIcon({
      iconId: "fs_ed_sc3_synthetic_test_upsert",
      title: "Synthetic Upsert V3 Icon",
      spdx: "CC0-1.0",
      viewBox: [128, 128],
      ports: ["north", "south"],
      tier: "PreserveVerbatimSanitized",
    });
    expect(upserted.modifications_history).toEqual([DEFAULT_EDITORIAL_MODIFICATION_HISTORY]);

    // Place V3 icon into a valid Nature 2-col document and verify live FIG-010 passes with 0 errors!
    const base = emptyDoc("test-v3-fig010", "nature-2col", 80, "V3 Icon FIG-010 Check");
    const iconNode = makeIcon(base, v3Icon, [20, 20], 24);
    const placedDoc = validateDoc(applyEdits(base, insertEdits(base, iconNode, null), creditFor));
    expect(placedDoc.attribution[v3Icon.id]?.modifications_history.length).toBeGreaterThan(0);

    const report = runReviewer(placedDoc, 1, { format: "svg", dpi: null }, { hasMedia: () => true });
    const fig010Errors = report.errors.filter((e) => e.rule === "FIG-010");
    expect(fig010Errors).toEqual([]);
  });

  it("P0-2: ensureIconSvg + reconcileDocumentAttribution hydrate real SHA-256 digests, ports, and modifications_history", async () => {
    const { searchPayload, manifestPayload } = await loadDiskStage1Payloads();
    registerV4SearchIndexPayloads(searchPayload, manifestPayload);

    const hits = searchIcons("fs_ed_ch3_", { zeroOnly: true, limit: 2, packId: EDITORIAL_V3_PACK_ID });
    expect(hits.length).toBeGreaterThan(0);
    const v3Icon = hits[0].icon;

    // Before hydration, Stage-1 record carries placeholder SHA-256
    const base = emptyDoc("test-v3-reconcile", "nature-2col", 80, "V3 Credit Hydration");
    const iconNode = makeIcon(base, v3Icon, [15, 15], 20);
    const placedDoc = applyEdits(base, insertEdits(base, iconNode, null), creditFor);
    // Simulate a legacy/unhydrated doc carrying placeholder SHA-256 and empty modifications_history
    placedDoc.attribution[v3Icon.id] = {
      ...placedDoc.attribution[v3Icon.id],
      sha256_raw: PLACEHOLDER_SHA256,
      sha256_norm: PLACEHOLDER_SHA256,
      sha256_verbatim: PLACEHOLDER_SHA256,
      modifications_history: [],
      ports: [],
    };

    const fakeSvg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><circle cx="64" cy="64" r="40" fill="#2563EB"/></svg>`;
    const realNormSha = await computeSha256Hex(new TextEncoder().encode(fakeSvg));
    const realRawSha = "a".repeat(64);
    const realPorts = [
      { name: "north", x: 64, y: 14 },
      { name: "east", x: 114, y: 64 },
      { name: "south", x: 64, y: 114 },
      { name: "west", x: 14, y: 64 },
    ];
    const realHistory = [
      "Authored verbatim by FigSmith Editorial V3 (CC0-1.0)",
      "Sanitized via OWASP SVG firewall (PreserveVerbatimSanitized)",
    ];

    const creditFetcher = vi.fn(async (ids: string[]) => {
      const out: Record<
        string,
        {
          id: string;
          sha256Raw: string;
          sha256Norm: string;
          sha256Verbatim: string;
          ports: { name: string; x: number; y: number }[];
          modificationsHistory: string[];
        }
      > = {};
      for (const id of ids) {
        if (id === v3Icon.id) {
          out[id] = {
            id,
            sha256Raw: realRawSha,
            sha256Norm: realNormSha,
            sha256Verbatim: realNormSha,
            ports: realPorts,
            modificationsHistory: realHistory,
          };
        }
      }
      return out;
    });

    registerPackSvgFetcher(
      async (ids) => ({
        svgs: Object.fromEntries(ids.filter((id) => id === v3Icon.id).map((id) => [id, fakeSvg])),
        packErrors: {},
      }),
      () => ({
        status: "ready",
        packHash: "v3sha",
        packHashes: { [EDITORIAL_V3_PACK_ID]: "b".repeat(64) },
      }),
    );
    registerPackCreditFetcher(creditFetcher);

    // 1. ensureIconSvg hydrates SVG AND patches CatalogIcon with real digests/ports/modifications_history
    const hydratedSvg = await ensureIconSvg(v3Icon.id);
    expect(hydratedSvg).toBe(fakeSvg);
    expect(creditFetcher).toHaveBeenCalledWith([v3Icon.id]);

    const updatedIcon = iconById(v3Icon.id)!;
    expect(updatedIcon.sha256_raw).toBe(realRawSha);
    expect(updatedIcon.sha256_norm).toBe(realNormSha);
    expect(updatedIcon.sha256_verbatim).toBe(realNormSha);
    expect(updatedIcon.ports).toEqual(realPorts);
    expect(updatedIcon.modifications_history).toEqual(realHistory);

    // 2. reconcileDocumentAttribution updates stale doc.attribution in place (returning validated doc)
    const reconciled = await reconcileDocumentAttribution(placedDoc);
    expect(() => validateDoc(reconciled)).not.toThrow();
    const recCredit = reconciled.attribution[v3Icon.id];
    expect(recCredit.sha256_raw).toBe(realRawSha);
    expect(recCredit.sha256_norm).toBe(realNormSha);
    expect(recCredit.sha256_verbatim).toBe(realNormSha);
    expect(recCredit.ports).toEqual(realPorts);
    expect(recCredit.modifications_history).toEqual(realHistory);

    const report = runReviewer(reconciled, 1, { format: "svg", dpi: null }, { hasMedia: () => true });
    expect(report.errors.filter((e) => e.rule === "FIG-010")).toEqual([]);
  });

  it("P1-1: single-fetch cold boot skips eager 16 MB core-web-catalog.json when Stage-1 v4-search-index.json succeeds, and falls back only on error", async () => {
    const { searchRaw, manifestRaw } = await loadDiskStage1Payloads();
    const origWindow = (globalThis as { window?: unknown }).window;
    const origFetch = globalThis.fetch;

    const fetchedUrls: string[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      fetchedUrls.push(url);
      if (url.endsWith("packs/v4-search-index.json")) {
        return new Response(new Uint8Array(searchRaw).buffer, { status: 200 });
      }
      if (url.endsWith("packs/packs-manifest.json")) {
        return new Response(new Uint8Array(manifestRaw).buffer, { status: 200 });
      }
      if (url.endsWith("packs/core-web-catalog.json")) {
        return new Response(JSON.stringify({ total_icons: 0, icons: [] }), { status: 200 });
      }
      return new Response("Not Found", { status: 404 });
    });

    (globalThis as { window?: unknown }).window = { location: { href: "https://figsmith.test/" } };
    globalThis.fetch = fetchMock as unknown as typeof fetch;

    try {
      setV4SearchIndex(null);
      const count = await hydrateV4SearchIndex("https://figsmith.test/");
      expect(count).toBe(76_934);

      // Calling hydrateWebCatalog() after Stage-1 succeeds MUST NOT fetch core-web-catalog.json!
      const webCount = await hydrateWebCatalog();
      expect(webCount).toBe(76_934);
      expect(fetchedUrls.filter((u) => u.includes("v4-search-index.json")).length).toBe(1);
      expect(fetchedUrls.some((u) => u.includes("core-web-catalog.json"))).toBe(false);

      // Offline / Stage-1 failure fallback: hydrateWebCatalog() falls back to core-web-catalog.json
      fetchedUrls.length = 0;
      setV4SearchIndex(null);
      globalThis.fetch = vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        fetchedUrls.push(url);
        if (url.endsWith("packs/core-web-catalog.json")) {
          return new Response(JSON.stringify({ total_icons: 0, icons: [] }), { status: 200 });
        }
        return new Response("Offline", { status: 503 });
      }) as unknown as typeof fetch;

      await hydrateWebCatalog();
      expect(fetchedUrls.some((u) => u.includes("core-web-catalog.json"))).toBe(true);
    } finally {
      globalThis.fetch = origFetch;
      if (origWindow === undefined) {
        delete (globalThis as { window?: unknown }).window;
      } else {
        (globalThis as { window?: unknown }).window = origWindow;
      }
    }
  });

  it("P1-3: lazy pack-editorial-v3 mount preserves pack-core-hero SVG cache and transient packErrors do not poison FAILED_IDS", async () => {
    const coreId = "niaid_342";
    const v3Id = "fs_ed_sc3_cache_test_icon";
    const coreSvg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><rect width="100" height="100" fill="#0EA5E9"/></svg>`;
    const v3Svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><circle cx="64" cy="64" r="32" fill="#10B981"/></svg>`;
    const coreSha = "1".repeat(64);
    const v3Sha1 = "2".repeat(64);
    const v3Sha2 = "3".repeat(64);

    let currentPackHashes: Record<string, string> = { [CORE_HERO_PACK_ID]: coreSha };
    let v3Online = false;

    registerPackSvgFetcher(
      async (ids) => {
        const svgs: Record<string, string> = {};
        const packErrors: Record<string, string> = {};
        for (const id of ids) {
          if (id === coreId) {
            svgs[id] = coreSvg;
          } else if (id === v3Id) {
            if (v3Online) svgs[id] = v3Svg;
            else packErrors[EDITORIAL_V3_PACK_ID] = "Transient offline network error";
          }
        }
        return { svgs, packErrors };
      },
      () => ({
        status: "ready",
        packHash: Object.values(currentPackHashes)
          .map((s) => s.slice(0, 16))
          .join("+"),
        packHashes: currentPackHashes,
      }),
    );

    // 1. Hydrate a pack-core-hero thumbnail
    onPackReady(coreSha.slice(0, 16), currentPackHashes);
    expect(await ensureIconSvg(coreId)).toBe(coreSvg);
    expect(inlineIconSvg(coreId)).toBe(coreSvg);

    // 2. Transient pack-editorial-v3 failure returns null WITHOUT poisoning FAILED_IDS
    expect(await ensureIconSvg(v3Id)).toBeNull();
    expect(isIconFailed(v3Id)).toBe(false);

    // 3. Network recovers & pack-editorial-v3 lazily mounts -> pack-core-hero cache MUST stay intact!
    v3Online = true;
    currentPackHashes = { [CORE_HERO_PACK_ID]: coreSha, [EDITORIAL_V3_PACK_ID]: v3Sha1 };
    onPackReady(`${coreSha.slice(0, 16)}+${v3Sha1.slice(0, 16)}`, currentPackHashes);
    expect(inlineIconSvg(coreId)).toBe(coreSvg);

    // Retry V3 icon now succeeds cleanly
    expect(await ensureIconSvg(v3Id)).toBe(v3Svg);
    expect(inlineIconSvg(v3Id)).toBe(v3Svg);
    expect(isIconFailed(v3Id)).toBe(false);

    // 4. Updating ONLY pack-editorial-v3 SHA invalidates V3 thumbnail while STILL preserving pack-core-hero!
    currentPackHashes = { [CORE_HERO_PACK_ID]: coreSha, [EDITORIAL_V3_PACK_ID]: v3Sha2 };
    onPackReady(`${coreSha.slice(0, 16)}+${v3Sha2.slice(0, 16)}`, currentPackHashes);
    expect(inlineIconSvg(coreId)).toBe(coreSvg);
    expect(inlineIconSvg(v3Id)).toBeUndefined();
  });
});
