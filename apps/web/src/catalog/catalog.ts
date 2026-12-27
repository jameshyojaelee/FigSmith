// V2 Curated Shaded Biomedical Illustration Catalog (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §5).
// Single Admission Gate: admits ONLY reviewed shaded biomedical art from
// {niaid_bioart, bioicons_servier, figsmith_studio}. ZERO Health Icons, SciDraw,
// Reactome, bioicons_community, or flat black silhouettes in gallery/search/ranking!
// Legacy document icon lookups (`iconById`, `creditFor`, `ensureIconSvg`) and user-imported
// SVGs stay independently resolvable so old .figsmith files never break.
import { useSyncExternalStore } from "react";
import {
  CORE_HERO_PACK_ID,
  EDITORIAL_V3_PACK_ID,
  opfsPackStream,
  type InvertedIconSearchIndex,
  type PacksManifestPayload,
  type V4IndexedIcon,
  type V4SearchIndexPayload,
} from "../bridge/opfsPackStream";
import raw from "./catalog.json";
import type { Credit, FigSmithDocV1, Hit, License, Tier } from "../scene/types";

export const PLACEHOLDER_SHA256 = "0".repeat(64);
export const DEFAULT_EDITORIAL_MODIFICATION_HISTORY =
  "Canonicalized to 128x128 Editorial Flat-Scientific vector pack";
const SHA256_HEX_RE = /^[0-9a-f]{64}$/i;

export function isPlaceholderSha256(digest: string | null | undefined): boolean {
  return !digest || digest === PLACEHOLDER_SHA256 || !SHA256_HEX_RE.test(digest);
}

export type HydratedIconCredit = {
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

export const APPROVED_SOURCES = new Set<string>([
  "niaid_bioart",
  "bioicons_servier",
  "figsmith_studio",
  "figsmith_editorial",
]);

export type IconStyleMode = "all" | "editorial" | "studio";

export type IconCategoryId =
  | "all"
  | "cells"
  | "immunity"
  | "receptors-membranes"
  | "dna-rna-crispr"
  | "organelles"
  | "viruses-microbes"
  | "animals-anatomy"
  | "labware-assays"
  | "proteins-molecules"
  | "clinical-medical";

export type IconCategoryMeta = {
  id: IconCategoryId;
  label: string;
  shortLabel: string;
  row: 1 | 2;
};

export const ICON_CATEGORIES: readonly IconCategoryMeta[] = [
  { id: "all", label: "All", shortLabel: "All", row: 1 },
  { id: "cells", label: "Cells", shortLabel: "Cells", row: 1 },
  { id: "immunity", label: "Immunity", shortLabel: "Immunity", row: 1 },
  { id: "receptors-membranes", label: "Receptors", shortLabel: "Receptors", row: 1 },
  { id: "dna-rna-crispr", label: "DNA & RNA", shortLabel: "DNA & RNA", row: 1 },
  { id: "organelles", label: "Organelles", shortLabel: "Organelles", row: 1 },
  { id: "viruses-microbes", label: "Microbes", shortLabel: "Microbes", row: 2 },
  { id: "animals-anatomy", label: "Animals & Organs", shortLabel: "Animals & Organs", row: 2 },
  { id: "labware-assays", label: "Labware", shortLabel: "Labware", row: 2 },
  { id: "proteins-molecules", label: "Molecules", shortLabel: "Molecules", row: 2 },
  { id: "clinical-medical", label: "Clinical", shortLabel: "Clinical", row: 2 },
] as const;

export type CatalogIcon = {
  id: string;
  title: string;
  source: string;
  sourceKey: string;
  source_url: string;
  author: string;
  spdx: License;
  zero_attribution_eligible: boolean;
  normalization_tier: Tier;
  sha256_raw?: string;
  sha256_norm: string;
  sha256_verbatim?: string;
  bytes: number;
  viewBox: [number, number];
  ports: { name: string; x: number; y: number }[];
  category: string | null;
  ontology: string[];
  aliases: string[];
  /** Public user-facing tags ONLY — never includes hidden search aliases. */
  publicTags: string[];
  modifications_history: string[];
  notice: string;
  hasLocalSvgFile?: boolean;
  featuredHero?: boolean;
  reviewedShaded?: boolean;
  /** Owning `.fspack` archive identifier (e.g. `pack-core-hero` or lazy `pack-editorial-v3`). */
  packId?: string;
  /** Shorthand zero-attribution flag (`CC0-1.0` / `PDM-1.0` / `US-Gov-PD`). */
  zeroAttribution?: boolean;
};

type WebCatalogEntry = {
  id: string;
  title: string;
  source: string;
  source_url?: string;
  author?: string;
  spdx?: License;
  zero_attribution_eligible?: boolean;
  cc_by_3_strict_warning?: boolean;
  category: string | null;
  tier?: Tier;
  viewbox?: [number, number];
  tags: string[];
  anchor_ports?: { name: string; x: number; y: number }[];
  modifications_history?: string[];
  has_inline_svg?: boolean;
  hidden_search_aliases?: string[];
};

type WebCatalogPayload = {
  total_icons: number;
  editorial_defaults?: Partial<WebCatalogEntry>;
  icons: WebCatalogEntry[];
  svgs?: Record<string, string>;
};

const SOURCE_LABELS: Record<string, string> = {
  niaid_bioart: "NIH NIAID BioArt",
  bioicons_servier: "Servier Medical Art",
  figsmith_studio: "FigSmith Studio",
  figsmith_editorial: "FigSmith Editorial",
  reactome: "Reactome v99",
  healthicons: "Health Icons",
  scidraw: "SciDraw",
  bioicons_community: "Bioicons Community",
};

const SOURCE_FALLBACK_URLS: Record<string, string> = {
  niaid_bioart: "https://bioart.niaid.nih.gov/",
  bioicons_servier: "https://smart.servier.com/",
  figsmith_studio: "https://github.com/jameshyojaelee/FigSmith",
  figsmith_editorial: "https://github.com/jameshyojaelee/FigSmith",
};

const LICENSE_URLS: Partial<Record<License, string>> = {
  "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
  "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
  "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
};

/** 13 legacy V1 icon IDs absent from `pack-core-hero.fspack` — excluded from initial gallery so all icons hydrate from the WASM pack cleanly with zero disk SVGs. */
const NON_PACK_LEGACY_IDS = new Set<string>([
  "bioicons_servier_servier_arrow_3d_forward",
  "niaid_622",
  "niaid_743",
  "niaid_744",
  "niaid_745",
  "niaid_746",
  "niaid_747",
  "niaid_748",
  "niaid_749",
  "niaid_750",
  "niaid_751",
  "niaid_752",
  "niaid_753",
]);

function cleanPublicTags(tags: string[] | undefined, category?: string | null): string[] {
  const out: string[] = [];
  const seen = new Set<string>();
  const add = (rawTag: string) => {
    const t = rawTag.trim();
    if (!t || t.includes(":")) return;
    const key = t.toLowerCase();
    if (seen.has(key)) return;
    seen.add(key);
    out.push(t.replace(/_/g, " "));
  };
  if (category) add(category);
  for (const t of tags ?? []) add(t);
  return out;
}

const EXCLUDED_SILHOUETTE_RE = /\b(silhouette|female symbol|male symbol|banana|bell pepper)\b/i;

let hydratedWebCatalog = false;

/**
 * Single V2 Admission Gate (§5):
 * Requires approved shaded biomedical source (`niaid_bioart`, `bioicons_servier`, `figsmith_studio`),
 * complete credit fields, non-silhouette title, and (once `core-web-catalog.json` is hydrated)
 * verified inclusion in the reviewed shaded pack.
 */
export function isAdmittedCatalogIcon(icon: CatalogIcon): boolean {
  if (!APPROVED_SOURCES.has(icon.sourceKey)) return false;
  if (!icon.title?.trim() || !icon.author?.trim() || !icon.spdx || !icon.source?.trim()) return false;
  if (icon.sourceKey !== "figsmith_editorial" && EXCLUDED_SILHOUETTE_RE.test(icon.title)) return false;
  if (
    hydratedWebCatalog &&
    icon.sourceKey !== "figsmith_studio" &&
    icon.sourceKey !== "figsmith_editorial" &&
    !icon.reviewedShaded
  ) {
    return false;
  }
  return true;
}

const EDITORIAL_V3_ICON_RE = /^fs_ed_[a-z]+3_/i;

export function isEditorialV3IconId(id: string): boolean {
  return EDITORIAL_V3_ICON_RE.test(id);
}

const BASE_ITEMS: CatalogIcon[] = (raw as unknown as { items: (CatalogIcon & { publicTags?: string[] })[] }).items
  .filter((item) => !NON_PACK_LEGACY_IDS.has(item.id))
  .map((item) => {
    const zeroAttr = item.spdx === "CC0-1.0" || item.spdx === "PDM-1.0" || item.spdx === "US-Gov-PD";
    const packId = item.packId ?? (isEditorialV3IconId(item.id) ? EDITORIAL_V3_PACK_ID : CORE_HERO_PACK_ID);
    return {
      ...item,
      source: SOURCE_LABELS[item.sourceKey] ?? item.source,
      zero_attribution_eligible: zeroAttr,
      zeroAttribution: zeroAttr,
      packId,
      publicTags:
        item.publicTags ??
        cleanPublicTags(
          item.aliases?.filter((a) => a.length <= 28 && !/\b(biorender|brand)\b/i.test(a)).slice(0, 6),
          item.category,
        ),
      hasLocalSvgFile: false,
    };
  });

/** All resolvable icons (including legacy IDs for old documents & custom imported SVGs). */
const BY_ID = new Map<string, CatalogIcon>(BASE_ITEMS.map((i) => [i.id, i]));

/** Admitted pure-shaded medical illustration catalog exposed to gallery, search, and suggestions. */
export const CATALOG: CatalogIcon[] = BASE_ITEMS.filter(isAdmittedCatalogIcon);

function rebuildCatalogList() {
  CATALOG.length = 0;
  for (const icon of BY_ID.values()) {
    if (isAdmittedCatalogIcon(icon)) CATALOG.push(icon);
  }
}

const INLINE_SVGS = new Map<string, string>();
/** Placed icon SVGs retained independently of thumbnail cache eviction. */
const PLACED_SVGS = new Map<string, string>();
const DATA_URL_CACHE = new Map<string, string>();
const DARK_ART_CACHE = new Map<string, boolean>();
const FACET_CACHE = new Map<string, IconCategoryId[]>();
const V4_ICON_CACHE = new Map<string, CatalogIcon>();

let activeV4Index: InvertedIconSearchIndex | null = null;
let v4HydratePromise: Promise<number> | null = null;
let categoryCountsCacheKey = "";
let categoryCountsCacheVal: Record<IconCategoryId, number> | null = null;

let catalogVersion = 0;
let svgHydrationVersion = 0;
let failedVersion = 0;
const catalogListeners = new Set<() => void>();
const svgListeners = new Set<() => void>();
const failedListeners = new Set<() => void>();

function notifyCatalog() {
  catalogVersion++;
  INDEX = null;
  FACET_CACHE.clear();
  categoryCountsCacheKey = "";
  categoryCountsCacheVal = null;
  catalogListeners.forEach((l) => l());
}

function notifySvgHydration() {
  svgHydrationVersion++;
  svgListeners.forEach((l) => l());
}

function notifyFailedChange() {
  failedVersion++;
  categoryCountsCacheKey = "";
  categoryCountsCacheVal = null;
  failedListeners.forEach((l) => l());
}

export function useFailedIconVersion(): number {
  return useSyncExternalStore(
    (fn) => {
      failedListeners.add(fn);
      return () => failedListeners.delete(fn);
    },
    () => failedVersion,
  );
}

export function useCatalogVersion(): number {
  return useSyncExternalStore(
    (fn) => {
      catalogListeners.add(fn);
      return () => catalogListeners.delete(fn);
    },
    () => catalogVersion,
  );
}

/** Separate lightweight tick for thumbnail SVG decode completion (never triggers re-ranking). */
export function useSvgHydrationVersion(): number {
  return useSyncExternalStore(
    (fn) => {
      svgListeners.add(fn);
      return () => svgListeners.delete(fn);
    },
    () => svgHydrationVersion,
  );
}

export function isFullCatalogHydrated(): boolean {
  return hydratedWebCatalog || activeV4Index !== null;
}

export function getV4SearchIndex(): InvertedIconSearchIndex | null {
  return activeV4Index;
}

/** Convert a Stage-1 `V4IndexedIcon` record into a full `CatalogIcon` with `packId` & `zeroAttribution` tags. */
function v4RecordToCatalogIcon(rec: V4IndexedIcon): CatalogIcon {
  const existing = BY_ID.get(rec.id);
  if (existing) {
    existing.packId = rec.packId;
    existing.zeroAttribution = rec.zeroAttributionEligible;
    existing.zero_attribution_eligible = rec.zeroAttributionEligible;
    if (!existing.reviewedShaded && APPROVED_SOURCES.has(existing.sourceKey)) {
      existing.reviewedShaded = true;
    }
    return existing;
  }
  const cached = V4_ICON_CACHE.get(rec.id);
  if (cached) return cached;

  const spdx = (rec.license as License) || "CC0-1.0";
  const licUrl = LICENSE_URLS[spdx] ?? "";
  const sourceKey = APPROVED_SOURCES.has(rec.sourceKey)
    ? rec.sourceKey
    : rec.packId === EDITORIAL_V3_PACK_ID || rec.id.startsWith("fs_ed_")
      ? "figsmith_editorial"
      : rec.id.startsWith("niaid_")
        ? "niaid_bioart"
        : rec.id.startsWith("bioicons_servier_")
          ? "bioicons_servier"
          : "figsmith_studio";
  const sourceLabel = SOURCE_LABELS[sourceKey] ?? "FigSmith Editorial";
  const zeroAttr = rec.zeroAttributionEligible && ZERO_ATTRIBUTION.has(spdx);
  const category = rec.category && rec.category !== "all" ? rec.category : null;
  const pubTags = cleanPublicTags([...rec.tags], category);

  const icon: CatalogIcon = {
    id: rec.id,
    title: rec.title,
    source: sourceLabel,
    sourceKey,
    source_url: SOURCE_FALLBACK_URLS[sourceKey] ?? "",
    author: sourceLabel,
    spdx,
    zero_attribution_eligible: zeroAttr,
    zeroAttribution: zeroAttr,
    packId: rec.packId,
    normalization_tier: "PreserveVerbatimSanitized",
    sha256_raw: PLACEHOLDER_SHA256,
    sha256_norm: PLACEHOLDER_SHA256,
    sha256_verbatim: PLACEHOLDER_SHA256,
    bytes: INLINE_SVGS.get(rec.id)?.length ?? 0,
    viewBox: [128, 128],
    ports: [],
    category,
    ontology: rec.tags.filter((t) => t.includes(":")),
    aliases: [...rec.tags],
    publicTags: pubTags,
    modifications_history: [DEFAULT_EDITORIAL_MODIFICATION_HISTORY],
    notice: licUrl ? `${spdx} (${licUrl})` : spdx,
    hasLocalSvgFile: false,
    reviewedShaded: APPROVED_SOURCES.has(sourceKey),
  };
  V4_ICON_CACHE.set(rec.id, icon);
  return icon;
}

/** Resolve the owning `.fspack` archive ID for any icon (`pack-editorial-v3` for V3 icons, else `pack-core-hero`). */
export function packIdForIcon(id: string): string {
  const fromV4 = activeV4Index?.packIdForIcon(id);
  if (fromV4) return fromV4;
  const fromLocal = BY_ID.get(id)?.packId;
  if (fromLocal) return fromLocal;
  return isEditorialV3IconId(id) ? EDITORIAL_V3_PACK_ID : CORE_HERO_PACK_ID;
}

/** Directly install a pre-built Stage-1 `InvertedIconSearchIndex` (or `null` to reset in tests). */
export function setV4SearchIndex(index: InvertedIconSearchIndex | null): void {
  activeV4Index = index;
  v4HydratePromise = null;
  hydratePromise = null;
  V4_ICON_CACHE.clear();
  notifyCatalog();
}

/** Load Stage-1 `v4-search-index.json` + `packs-manifest.json` payloads directly into `opfsPackStream` + catalog search. */
export function registerV4SearchIndexPayloads(
  searchPayload: V4SearchIndexPayload,
  manifestPayload: PacksManifestPayload,
): number {
  opfsPackStream.loadStage1Payloads(searchPayload, manifestPayload);
  activeV4Index = opfsPackStream.getIndex();
  V4_ICON_CACHE.clear();
  notifyCatalog();
  return activeV4Index?.size ?? 0;
}

/**
 * Hydrate the Stage-1 77,020-icon inverted search index (`v4-search-index.json` + `packs-manifest.json`)
 * via `opfsPackStream`. Falls back gracefully to the existing bundled catalog when running offline or
 * in unit tests where `fetch` is absent.
 */
export function hydrateV4SearchIndex(baseUrl?: string): Promise<number> {
  if (activeV4Index) return Promise.resolve(activeV4Index.size);
  if (v4HydratePromise) return v4HydratePromise;
  if (typeof window === "undefined" || typeof fetch === "undefined") {
    return Promise.resolve(CATALOG.length);
  }
  v4HydratePromise = (async () => {
    try {
      const resolvedBase = baseUrl ?? (import.meta.env?.BASE_URL ?? "./");
      await opfsPackStream.bootStage1(resolvedBase);
      const idx = opfsPackStream.getIndex();
      if (idx && idx.size > 0) {
        activeV4Index = idx;
        V4_ICON_CACHE.clear();
        notifyCatalog();
        return idx.size;
      }
      return CATALOG.length;
    } catch {
      v4HydratePromise = null;
      return CATALOG.length;
    }
  })();
  return v4HydratePromise;
}

/** Actual count of distinct approved, available medical illustrations (never exaggerated). */
export function getApprovedCatalogCount(): number {
  if (activeV4Index) {
    let failedInV4 = 0;
    for (const id of FAILED_IDS) {
      if (activeV4Index.getById(id)) failedInV4++;
    }
    return Math.max(0, activeV4Index.size - failedInV4);
  }
  let count = 0;
  for (const icon of CATALOG) {
    if (!FAILED_IDS.has(icon.id)) count++;
  }
  return count;
}

export function inlineIconSvg(id: string): string | undefined {
  return PLACED_SVGS.get(id) ?? INLINE_SVGS.get(id);
}

export function registerInlineIconSvg(id: string, svg: string): void {
  INLINE_SVGS.set(id, svg);
  DATA_URL_CACHE.delete(id);
  DARK_ART_CACHE.delete(id);
  FAILED_IDS.delete(id);
  notifySvgHydration();
}

/** Retain placed artwork independently of thumbnail cache eviction. */
export function retainPlacedIconSvg(id: string, svg?: string): void {
  const src = svg ?? INLINE_SVGS.get(id);
  if (src) PLACED_SVGS.set(id, src);
}

/** Register an imported user SVG (Illustrator/Artcraft/Inkscape) for lookup, rendering, credits, and export. */
export function registerCustomSvgIcon(icon: CatalogIcon, sanitizedSvg: string): void {
  BY_ID.set(icon.id, icon);
  INLINE_SVGS.set(icon.id, sanitizedSvg);
  PLACED_SVGS.set(icon.id, sanitizedSvg);
  DATA_URL_CACHE.delete(icon.id);
  DARK_ART_CACHE.delete(icon.id);
  FAILED_IDS.delete(icon.id);
  notifyCatalog();
  notifySvgHydration();
}

export const ZERO_ATTRIBUTION = new Set<License>(["CC0-1.0", "PDM-1.0", "US-Gov-PD"]);

export function iconById(id: string): CatalogIcon | undefined {
  const local = BY_ID.get(id);
  if (local) return local;
  const v4 = activeV4Index?.getById(id);
  if (v4) {
    const converted = v4RecordToCatalogIcon(v4);
    BY_ID.set(id, converted);
    return converted;
  }
  return undefined;
}

/** Register an icon discovered via WASM search if not yet in the local lookup map. */
export function upsertPackIcon(hit: Hit): CatalogIcon {
  const existing = BY_ID.get(hit.iconId);
  if (existing) return existing;
  const v4 = activeV4Index?.getById(hit.iconId);
  if (v4) {
    const converted = v4RecordToCatalogIcon(v4);
    BY_ID.set(converted.id, converted);
    return converted;
  }
  const inferredSourceKey = hit.iconId.startsWith("niaid_")
    ? "niaid_bioart"
    : hit.iconId.startsWith("bioicons_servier_")
      ? "bioicons_servier"
      : hit.iconId.startsWith("fs_ed_")
        ? "figsmith_editorial"
        : hit.iconId.startsWith("fs_studio_") || hit.iconId.startsWith("figsmith_")
          ? "figsmith_studio"
          : "unknown";
  const licUrl = LICENSE_URLS[hit.spdx] ?? "";
  const fallbackSourceUrl = SOURCE_FALLBACK_URLS[inferredSourceKey] ?? "";
  const zeroAttr = ZERO_ATTRIBUTION.has(hit.spdx);
  const icon: CatalogIcon = {
    id: hit.iconId,
    title: hit.title,
    source: SOURCE_LABELS[inferredSourceKey] ?? "FigSmith Core Pack",
    sourceKey: inferredSourceKey,
    source_url: fallbackSourceUrl,
    author: SOURCE_LABELS[inferredSourceKey] ?? "FigSmith Core Pack",
    spdx: hit.spdx,
    zero_attribution_eligible: zeroAttr,
    zeroAttribution: zeroAttr,
    packId: isEditorialV3IconId(hit.iconId) ? EDITORIAL_V3_PACK_ID : CORE_HERO_PACK_ID,
    normalization_tier: hit.tier,
    sha256_raw: PLACEHOLDER_SHA256,
    sha256_norm: PLACEHOLDER_SHA256,
    sha256_verbatim: PLACEHOLDER_SHA256,
    bytes: 0,
    viewBox: hit.viewBox,
    ports: hit.ports.map((name) => ({ name, x: hit.viewBox[0] / 2, y: hit.viewBox[1] / 2 })),
    category: null,
    ontology: [],
    aliases: [],
    publicTags: [],
    modifications_history: [DEFAULT_EDITORIAL_MODIFICATION_HISTORY],
    notice: licUrl ? `${hit.spdx} (${licUrl})` : hit.spdx,
    hasLocalSvgFile: false,
    reviewedShaded: APPROVED_SOURCES.has(inferredSourceKey),
  };
  BY_ID.set(icon.id, icon);
  return icon;
}

/** Patch `CatalogIcon` metadata (real SHA-256 digests, ports, modifications_history) from WASM `.fspack` credits. */
export function applyIconCredits(credits: Record<string, HydratedIconCredit>): number {
  let applied = 0;
  for (const [key, cr] of Object.entries(credits)) {
    if (!cr) continue;
    const id = cr.id || key;
    const target = iconById(id);
    if (!target) continue;

    if (!isPlaceholderSha256(cr.sha256Norm)) {
      target.sha256_norm = cr.sha256Norm.toLowerCase();
      target.sha256_raw = !isPlaceholderSha256(cr.sha256Raw) ? cr.sha256Raw.toLowerCase() : target.sha256_norm;
      target.sha256_verbatim = !isPlaceholderSha256(cr.sha256Verbatim)
        ? cr.sha256Verbatim.toLowerCase()
        : target.sha256_norm;
    }
    if (Array.isArray(cr.ports) && cr.ports.length > 0) {
      target.ports = cr.ports.map((p) => ({ name: p.name, x: p.x, y: p.y }));
    }
    if (Array.isArray(cr.modificationsHistory) && cr.modificationsHistory.length > 0) {
      target.modifications_history = [...cr.modificationsHistory];
    } else if (target.modifications_history.length === 0) {
      target.modifications_history = [DEFAULT_EDITORIAL_MODIFICATION_HISTORY];
    }
    if (cr.title?.trim()) target.title = cr.title.trim();
    if (cr.source?.trim()) {
      const rawSrc = cr.source.trim();
      if (APPROVED_SOURCES.has(rawSrc)) {
        target.sourceKey = rawSrc;
      }
      target.source = SOURCE_LABELS[rawSrc] ?? rawSrc;
    }
    if (cr.author?.trim()) target.author = cr.author.trim();
    if (cr.sourceUrl?.trim()) target.source_url = cr.sourceUrl.trim();
    if (cr.spdx) {
      target.spdx = cr.spdx;
      const zeroAttr = ZERO_ATTRIBUTION.has(cr.spdx);
      target.zero_attribution_eligible = zeroAttr;
      target.zeroAttribution = zeroAttr;
      const licUrl = LICENSE_URLS[cr.spdx] ?? "";
      target.notice = licUrl ? `${cr.spdx} (${licUrl})` : cr.spdx;
    }
    BY_ID.set(id, target);
    if (V4_ICON_CACHE.has(id)) V4_ICON_CACHE.set(id, target);
    applied++;
  }
  return applied;
}

// ---------------- On-Demand Batched WASM SVG & Credit Hydration ----------------
const BATCH_SIZE = 24;
export type PackSvgFetchResult =
  | Record<string, string>
  | { svgs: Record<string, string>; packErrors?: Record<string, string> };
type PackSvgFetcher = (ids: string[]) => Promise<PackSvgFetchResult>;
type PackCreditFetcher = (ids: string[]) => Promise<Record<string, HydratedIconCredit>>;
type PackMetaGetter = () => {
  status: "idle" | "loading" | "ready" | "fallback";
  packHash: string | null;
  packHashes?: Record<string, string>;
};

let packFetcher: PackSvgFetcher | null = null;
let packCreditFetcher: PackCreditFetcher | null = null;
let packMetaGetter: PackMetaGetter | null = null;
let activePackHash: string | null = null;
const activePackHashes = new Map<string, string>();
/** Cache keyed per `${packId}:${packSha}:${iconId}` so mounting pack-editorial-v3 NEVER evicts pack-core-hero. */
const PACK_CACHE = new Map<string, string>();
const IN_FLIGHT = new Set<string>();
const FAILED_IDS = new Set<string>();
const QUEUE = new Set<string>();
const PENDING_WAITERS = new Map<string, ((svg: string | null) => void)[]>();
let flushScheduled = false;

export function registerPackSvgFetcher(fetcher: PackSvgFetcher | null, metaGetter: PackMetaGetter | null): void {
  packFetcher = fetcher;
  packMetaGetter = metaGetter;
}

export function registerPackCreditFetcher(fetcher: PackCreditFetcher | null): void {
  packCreditFetcher = fetcher;
}

function evictCachedPackSvgs(packId: string): void {
  const prefix = `${packId}:`;
  for (const key of [...PACK_CACHE.keys()]) {
    if (!key.startsWith(prefix)) continue;
    const secondColon = key.indexOf(":", prefix.length);
    const id = secondColon >= 0 ? key.slice(secondColon + 1) : "";
    PACK_CACHE.delete(key);
    if (id && !PLACED_SVGS.has(id)) {
      INLINE_SVGS.delete(id);
      DATA_URL_CACHE.delete(id);
      DARK_ART_CACHE.delete(id);
    }
  }
}

export function onPackReady(
  packHash: string | null,
  packHashes?: Record<string, string>,
): void {
  let clearedAnyFailed = false;
  if (packHashes && Object.keys(packHashes).length > 0) {
    // Track invalidation strictly per (packId, sha256): mounting an additional pack
    // (e.g. `pack-editorial-v3`) NEVER wipes cached thumbnails from `pack-core-hero`!
    const updatedPacks = new Set<string>();
    for (const [packId, rawSha] of Object.entries(packHashes)) {
      const sha = rawSha.toLowerCase();
      const prevSha = activePackHashes.get(packId);
      if (prevSha && prevSha !== sha) {
        evictCachedPackSvgs(packId);
        updatedPacks.add(packId);
      } else if (!prevSha) {
        updatedPacks.add(packId);
      }
      activePackHashes.set(packId, sha);
    }
    if (updatedPacks.size > 0) {
      for (const id of [...FAILED_IDS]) {
        if (updatedPacks.has(packIdForIcon(id))) {
          FAILED_IDS.delete(id);
          clearedAnyFailed = true;
        }
      }
    }
    activePackHash = packHash ?? activePackHash ?? "pack-v3";
  } else {
    // Legacy single-hash caller: avoid clearing cache when hash merely grew additively (`a` -> `a+b`)
    const prevParts = new Set((activePackHash ?? "").split("+").filter(Boolean));
    const nextParts = new Set((packHash ?? "").split("+").filter(Boolean));
    const isAdditiveOnly =
      prevParts.size > 0 && [...prevParts].every((part) => nextParts.has(part));
    if (activePackHash && packHash && activePackHash !== packHash && !isAdditiveOnly) {
      for (const key of [...PACK_CACHE.keys()]) {
        const lastColon = key.lastIndexOf(":");
        const id = lastColon >= 0 ? key.slice(lastColon + 1) : key;
        if (!PLACED_SVGS.has(id)) {
          INLINE_SVGS.delete(id);
          DATA_URL_CACHE.delete(id);
          DARK_ART_CACHE.delete(id);
        }
      }
      PACK_CACHE.clear();
    }
    activePackHash = packHash ?? "pack-v3";
    if (FAILED_IDS.size > 0) {
      FAILED_IDS.clear();
      clearedAnyFailed = true;
    }
  }
  if (clearedAnyFailed) notifyFailedChange();
  if (QUEUE.size > 0) scheduleFlush();
  notifySvgHydration();
}

/** Test-only helper to reset per-pack SVG caches cleanly between unit tests. */
export function resetPackSvgCacheForTest(): void {
  PACK_CACHE.clear();
  INLINE_SVGS.clear();
  PLACED_SVGS.clear();
  DATA_URL_CACHE.clear();
  DARK_ART_CACHE.clear();
  IN_FLIGHT.clear();
  FAILED_IDS.clear();
  QUEUE.clear();
  PENDING_WAITERS.clear();
  activePackHash = null;
  activePackHashes.clear();
}

function needsCreditHydration(id: string): boolean {
  const icon = BY_ID.get(id) ?? V4_ICON_CACHE.get(id);
  if (!icon) return Boolean(activeV4Index?.getById(id) || isEditorialV3IconId(id));
  return (
    isPlaceholderSha256(icon.sha256_norm) ||
    isPlaceholderSha256(icon.sha256_raw ?? icon.sha256_norm) ||
    isPlaceholderSha256(icon.sha256_verbatim ?? icon.sha256_norm) ||
    icon.modifications_history.length === 0
  );
}

/** Hydrate real SHA-256 digests, anchor ports, and modifications_history for catalog icons via WASM packs. */
export async function ensureIconCredits(ids: readonly string[]): Promise<Record<string, HydratedIconCredit>> {
  const targets = [...new Set(ids.filter((id) => Boolean(id) && needsCreditHydration(id)))];
  if (targets.length === 0 || !packCreditFetcher) return {};
  try {
    const credits = await packCreditFetcher(targets);
    if (credits && Object.keys(credits).length > 0) {
      applyIconCredits(credits);
    }
    return credits ?? {};
  } catch {
    return {};
  }
}

/**
 * Reconcile all placeholder SHA-256 digests, anchor ports, and `modifications_history` inside
 * `doc.attribution` before WASM audit, PDF/TIFF export, or `.figsmithz` portable save (P0-2).
 */
export async function reconcileDocumentAttribution(doc: FigSmithDocV1): Promise<FigSmithDocV1> {
  const entries = Object.entries(doc.attribution);
  if (entries.length === 0) return doc;

  const staleEntries: [string, Credit][] = [];
  for (const [key, credit] of entries) {
    const needsDigest =
      isPlaceholderSha256(credit.sha256_raw) ||
      isPlaceholderSha256(credit.sha256_norm) ||
      isPlaceholderSha256(credit.sha256_verbatim);
    const needsHistory = credit.modifications_history.length === 0;
    if (needsDigest || needsHistory) {
      staleEntries.push([key, credit]);
    }
  }
  if (staleEntries.length === 0) return doc;

  const idsToFetch: string[] = [];
  for (const [, credit] of staleEntries) {
    const local = iconById(credit.id);
    if (!local || needsCreditHydration(credit.id)) {
      idsToFetch.push(credit.id);
    }
  }
  if (idsToFetch.length > 0 && packCreditFetcher) {
    await ensureIconCredits(idsToFetch);
  }

  let changed = false;
  const nextAttribution: Record<string, Credit> = { ...doc.attribution };
  for (const [key, credit] of staleEntries) {
    const hydrated = iconById(credit.id);
    let next = credit;

    if (hydrated && !isPlaceholderSha256(hydrated.sha256_norm)) {
      const nextRaw = !isPlaceholderSha256(hydrated.sha256_raw) ? hydrated.sha256_raw! : hydrated.sha256_norm;
      const nextVerb = !isPlaceholderSha256(hydrated.sha256_verbatim)
        ? hydrated.sha256_verbatim!
        : hydrated.sha256_norm;
      next = {
        ...next,
        title: hydrated.title || next.title,
        source: hydrated.source || next.source,
        source_url: hydrated.source_url || next.source_url,
        author: hydrated.author || next.author,
        spdx: hydrated.spdx || next.spdx,
        zero_attribution_eligible: hydrated.zero_attribution_eligible,
        sha256_raw: nextRaw,
        sha256_norm: hydrated.sha256_norm,
        sha256_verbatim: nextVerb,
        ports:
          hydrated.ports.length > 0
            ? hydrated.ports.map((p) => ({ name: p.name, x: p.x, y: p.y }))
            : next.ports,
        modifications_history:
          hydrated.modifications_history.length > 0
            ? [...hydrated.modifications_history]
            : next.modifications_history.length > 0
              ? next.modifications_history
              : [DEFAULT_EDITORIAL_MODIFICATION_HISTORY],
        notice: hydrated.notice || next.notice,
      };
      changed = true;
    } else if (next.modifications_history.length === 0) {
      next = {
        ...next,
        modifications_history: [DEFAULT_EDITORIAL_MODIFICATION_HISTORY],
      };
      changed = true;
    }

    if (next !== credit) {
      nextAttribution[key] = next;
    }
  }

  return changed ? { ...doc, attribution: nextAttribution } : doc;
}

export function hasRealSvg(icon: CatalogIcon): boolean {
  return Boolean(icon.hasLocalSvgFile || PLACED_SVGS.has(icon.id) || INLINE_SVGS.has(icon.id));
}

export function iconSvgUrl(id: string): string | null {
  const inline = PLACED_SVGS.get(id) ?? INLINE_SVGS.get(id);
  if (inline) {
    let url = DATA_URL_CACHE.get(id);
    if (!url) {
      url = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(inline)}`;
      DATA_URL_CACHE.set(id, url);
    }
    return url;
  }
  const icon = BY_ID.get(id);
  if (icon?.hasLocalSvgFile) {
    return `${import.meta.env?.BASE_URL ?? "./"}icons/${id}.svg`;
  }
  return null;
}

export function iconUrl(id: string): string {
  return iconSvgUrl(id) ?? "";
}

export function isIconFailed(id: string): boolean {
  return FAILED_IDS.has(id);
}

export function isIconLoading(id: string): boolean {
  if (iconSvgUrl(id) !== null) return false;
  if (FAILED_IDS.has(id)) return false;
  return IN_FLIGHT.has(id) || QUEUE.has(id);
}

export function getPendingDecodeCount(): number {
  return IN_FLIGHT.size + QUEUE.size;
}

export function getFailedIconIds(): string[] {
  return [...FAILED_IDS];
}

function resolveWaiters(id: string, svg: string | null) {
  const waiters = PENDING_WAITERS.get(id);
  if (!waiters) return;
  PENDING_WAITERS.delete(id);
  for (const fn of waiters) fn(svg);
}

function scheduleFlush() {
  if (flushScheduled) return;
  flushScheduled = true;
  queueMicrotask(() => {
    flushScheduled = false;
    void flushQueue();
  });
}

function packCacheKeyForIcon(id: string, meta?: { packHash: string | null; packHashes?: Record<string, string> }): string {
  const packId = packIdForIcon(id);
  const sha =
    meta?.packHashes?.[packId]?.toLowerCase() ??
    activePackHashes.get(packId) ??
    meta?.packHash ??
    activePackHash ??
    "pack-v3";
  return `${packId}:${sha}:${id}`;
}

function normalizeSvgFetchResult(raw: PackSvgFetchResult | null | undefined): {
  svgs: Record<string, string>;
  packErrors: Record<string, string>;
} {
  if (!raw || typeof raw !== "object") return { svgs: {}, packErrors: {} };
  if ("svgs" in raw && raw.svgs && typeof raw.svgs === "object") {
    return {
      svgs: raw.svgs as Record<string, string>,
      packErrors:
        "packErrors" in raw && raw.packErrors && typeof raw.packErrors === "object"
          ? (raw.packErrors as Record<string, string>)
          : {},
    };
  }
  return { svgs: raw as Record<string, string>, packErrors: {} };
}

async function flushQueue(): Promise<void> {
  if (!packFetcher || !packMetaGetter) return;
  const meta = packMetaGetter();
  if (meta.status === "idle" || meta.status === "loading") return;
  if (QUEUE.size === 0) return;

  if (meta.packHashes) {
    for (const [p, sha] of Object.entries(meta.packHashes)) {
      if (!activePackHashes.has(p)) activePackHashes.set(p, sha.toLowerCase());
    }
  }
  activePackHash = meta.packHash ?? activePackHash ?? "pack-v3";

  const batch: string[] = [];
  for (const id of QUEUE) {
    QUEUE.delete(id);
    if (PLACED_SVGS.has(id) || INLINE_SVGS.has(id) || BY_ID.get(id)?.hasLocalSvgFile) {
      resolveWaiters(id, PLACED_SVGS.get(id) ?? INLINE_SVGS.get(id) ?? null);
      continue;
    }
    const cached = PACK_CACHE.get(packCacheKeyForIcon(id, meta));
    if (cached) {
      INLINE_SVGS.set(id, cached);
      DATA_URL_CACHE.delete(id);
      resolveWaiters(id, cached);
      continue;
    }
    if (IN_FLIGHT.has(id)) continue;
    IN_FLIGHT.add(id);
    batch.push(id);
    if (batch.length >= BATCH_SIZE) break;
  }

  if (QUEUE.size > 0) scheduleFlush();
  if (batch.length === 0) {
    notifySvgHydration();
    return;
  }

  notifySvgHydration();

  if (meta.status === "fallback") {
    let changedFailed = false;
    for (const id of batch) {
      IN_FLIGHT.delete(id);
      if (!FAILED_IDS.has(id)) {
        FAILED_IDS.add(id);
        changedFailed = true;
      }
      resolveWaiters(id, null);
    }
    if (changedFailed) notifyFailedChange();
    notifySvgHydration();
    return;
  }

  let changedFailed = false;
  try {
    const { svgs, packErrors } = normalizeSvgFetchResult(await packFetcher(batch));
    const latestMeta = packMetaGetter ? packMetaGetter() : meta;
    const hasGlobalError = Boolean(packErrors._transport || packErrors["*"]);
    for (const id of batch) {
      IN_FLIGHT.delete(id);
      const markup = svgs[id];
      if (markup && /<svg\b/i.test(markup)) {
        PACK_CACHE.set(packCacheKeyForIcon(id, latestMeta), markup);
        INLINE_SVGS.set(id, markup);
        DATA_URL_CACHE.delete(id);
        DARK_ART_CACHE.delete(id);
        if (FAILED_IDS.delete(id)) changedFailed = true;
        resolveWaiters(id, markup);
      } else {
        const ownerPack = packIdForIcon(id);
        const transientPackError = hasGlobalError || Boolean(packErrors[ownerPack]);
        // Only permanently mark an icon failed when its owning pack mounted cleanly without
        // transient network/hydration errors (P1-3).
        if (!transientPackError && !FAILED_IDS.has(id)) {
          FAILED_IDS.add(id);
          changedFailed = true;
        }
        resolveWaiters(id, null);
      }
    }
  } catch {
    // Transient transport/network failure: release in-flight slots without poisoning FAILED_IDS (P1-3).
    for (const id of batch) {
      IN_FLIGHT.delete(id);
      resolveWaiters(id, null);
    }
  }
  if (changedFailed) notifyFailedChange();
  notifySvgHydration();
  if (QUEUE.size > 0) scheduleFlush();
}

export function requestIconSvgs(ids: readonly string[]): void {
  let added = false;
  for (const id of ids) {
    if (!id) continue;
    if (PLACED_SVGS.has(id) || INLINE_SVGS.has(id)) continue;
    const icon = BY_ID.get(id);
    if (icon?.hasLocalSvgFile) continue;
    if (IN_FLIGHT.has(id) || FAILED_IDS.has(id) || QUEUE.has(id)) continue;
    QUEUE.add(id);
    added = true;
  }
  if (added) scheduleFlush();
}

export function retryFailedIconSvgs(ids?: readonly string[]): void {
  const targets = ids ? [...ids] : [...FAILED_IDS];
  let changed = false;
  for (const id of targets) {
    if (FAILED_IDS.delete(id)) changed = true;
    QUEUE.add(id);
  }
  if (changed) notifyFailedChange();
  if (targets.length > 0) {
    scheduleFlush();
    notifySvgHydration();
  }
}

export async function ensureIconSvg(id: string): Promise<string | null> {
  const existing = PLACED_SVGS.get(id) ?? INLINE_SVGS.get(id);
  if (existing) {
    if (needsCreditHydration(id) && packCreditFetcher) {
      await ensureIconCredits([id]);
    }
    return existing;
  }

  const icon = BY_ID.get(id);
  if (icon?.hasLocalSvgFile && typeof fetch !== "undefined") {
    try {
      const resp = await fetch(`${import.meta.env?.BASE_URL ?? "./"}icons/${id}.svg`);
      if (resp.ok) {
        const text = await resp.text();
        if (/<svg\b/i.test(text)) {
          INLINE_SVGS.set(id, text);
          DATA_URL_CACHE.delete(id);
          DARK_ART_CACHE.delete(id);
          return text;
        }
      }
    } catch {
      // Fall through to WASM pack lookup
    }
  }

  if (!packFetcher) return null;

  const svgPromise = new Promise<string | null>((resolve) => {
    const existingWaiters = PENDING_WAITERS.get(id) ?? [];
    existingWaiters.push(resolve);
    PENDING_WAITERS.set(id, existingWaiters);
    FAILED_IDS.delete(id);
    QUEUE.add(id);
    scheduleFlush();
  });

  const [svg] = await Promise.all([
    svgPromise,
    needsCreditHydration(id) && packCreditFetcher ? ensureIconCredits([id]) : Promise.resolve({}),
  ]);
  return svg;
}

// ---------------- Neutral Tile Stage Policy (§5: NO white sticker backplates for shaded art!) ----------------
function hexLuminance(hex: string): number | null {
  const h = hex.replace("#", "").trim();
  let r: number, g: number, b: number;
  if (h.length === 3) {
    r = parseInt(h[0] + h[0], 16) / 255;
    g = parseInt(h[1] + h[1], 16) / 255;
    b = parseInt(h[2] + h[2], 16) / 255;
  } else if (h.length === 6 || h.length === 8) {
    r = parseInt(h.slice(0, 2), 16) / 255;
    g = parseInt(h.slice(2, 4), 16) / 255;
    b = parseInt(h.slice(4, 6), 16) / 255;
  } else {
    return null;
  }
  const lin = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
  return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
}

/**
 * Approved shaded biomedical illustrations always sit directly on the clean neutral stage
 * (#1C1E24 dark / #F4F5F7 light) without white sticker backplates (§5).
 * Only legacy/custom pure-black monochrome line art returns true.
 */
export function needsLightWell(icon: CatalogIcon): boolean {
  if (APPROVED_SOURCES.has(icon.sourceKey)) return false;
  const cached = DARK_ART_CACHE.get(icon.id);
  if (cached !== undefined) return cached;

  const svg = PLACED_SVGS.get(icon.id) ?? INLINE_SVGS.get(icon.id);
  if (svg) {
    const colorMatches = [...svg.matchAll(/(?:fill|stroke)\s*[:=]\s*["']?\s*(#[0-9a-fA-F]{3,8}|black|currentColor|rgb\([^)]+\))/gi)];
    if (colorMatches.length === 0) {
      DARK_ART_CACHE.set(icon.id, true);
      return true;
    }
    let hasBrightOrColor = false;
    let darkCount = 0;
    for (const m of colorMatches) {
      const token = m[1].toLowerCase().trim();
      if (token === "black" || token === "currentcolor") {
        darkCount++;
        continue;
      }
      if (token.startsWith("#")) {
        const lum = hexLuminance(token);
        if (lum !== null && lum >= 0.24) {
          hasBrightOrColor = true;
          break;
        }
        darkCount++;
      } else if (token.startsWith("rgb(")) {
        const nums = token.match(/\d+/g)?.map(Number) ?? [];
        if (nums.length >= 3) {
          const lum = (0.2126 * nums[0] + 0.7152 * nums[1] + 0.0722 * nums[2]) / 255;
          if (lum >= 0.28) {
            hasBrightOrColor = true;
            break;
          }
          darkCount++;
        }
      }
    }
    const isDark = !hasBrightOrColor && darkCount > 0;
    DARK_ART_CACHE.set(icon.id, isDark);
    return isDark;
  }

  return false;
}

// ---------------- 11 V2 Biology Category Facets (split Cells vs Immunity) ----------------
const IMMUNITY_RE =
  /\b(t[\s-]?cell|t[\s-]?lymphocyte|b[\s-]?cell|b[\s-]?lymphocyte|nk[\s-]?cell|natural killer|macrophage|dendritic|neutrophil|monocyte|lymphocyte|granulocyte|eosinophil|basophil|mast cell|leukocyte|antigen|immune|immunology|plasma cell|antibody|igg|igm|iga|ige|fab|cytokine|mhc|tcr|bcr|car-t|treg|thymocyte|complement|phagocyte|apc|interleukin|interferon|chemokine|helper t|cytotoxic)\b/i;

const CELLS_RE =
  /\b(cell|adipocyte|cardiomyocyte|erythroblast|erythrocyte|platelet|thrombocyte|neuron|astrocyte|microglia|oligodendrocyte|fibroblast|stem cell|epithelial|endothelial|hepatocyte|cancerous|tumor|carcinoma|muscle cell|osteoblast|osteoclast|chondrocyte|oocyte|sperm|progenitor|myoblast|keratinocyte|melanocyte|schwann|megakaryocyte|reticulocyte|angiogenesis|mitosis|apoptosis)\b/i;

const DIRECT_CATEGORY_MAP: Record<string, IconCategoryId[]> = {
  cells: ["cells"],
  immunity: ["immunity"],
  "receptors-membranes": ["receptors-membranes"],
  "dna-rna-crispr": ["dna-rna-crispr"],
  organelles: ["organelles"],
  "viruses-microbes": ["viruses-microbes"],
  "animals-anatomy": ["animals-anatomy"],
  "labware-assays": ["labware-assays"],
  "proteins-molecules": ["proteins-molecules"],
  "signaling-arrows": ["proteins-molecules", "receptors-membranes"],
  "clinical-medical": ["clinical-medical"],
  // Legacy / raw source categories
  cell: ["cells"],
  cell_type: ["cells"],
  cell_types: ["cells"],
  immunology: ["immunity"],
  neuroscience: ["cells", "animals-anatomy"],
  receptor: ["receptors-membranes"],
  transporter: ["receptors-membranes"],
  membranes: ["receptors-membranes"],
  cell_element: ["organelles"],
  intracellular_components: ["organelles"],
  nucleic_acids: ["dna-rna-crispr"],
  genetics: ["dna-rna-crispr"],
  microbiology: ["viruses-microbes"],
  viruses: ["viruses-microbes"],
  parasites: ["viruses-microbes"],
  human_tissue: ["animals-anatomy"],
  body: ["animals-anatomy"],
  human_physiology: ["animals-anatomy"],
  anatomy: ["animals-anatomy"],
  animals: ["animals-anatomy"],
  fish: ["animals-anatomy"],
  bird: ["animals-anatomy"],
  mammals: ["animals-anatomy"],
  insects: ["animals-anatomy"],
  devices: ["labware-assays"],
  lab_apparatus: ["labware-assays"],
  diagnostics: ["labware-assays", "clinical-medical"],
  ppe: ["labware-assays", "clinical-medical"],
  protein: ["proteins-molecules"],
  chemistry: ["proteins-molecules"],
  lipids: ["proteins-molecules", "receptors-membranes"],
  specialties: ["clinical-medical"],
  conditions: ["clinical-medical"],
  people: ["clinical-medical"],
  medications: ["clinical-medical", "proteins-molecules"],
};

const FACET_PATTERNS: { facet: IconCategoryId; re: RegExp }[] = [
  { facet: "immunity", re: IMMUNITY_RE },
  { facet: "cells", re: CELLS_RE },
  {
    facet: "receptors-membranes",
    re: /\b(receptor|gpcr|channel|transporter|pump|integrin|cadherin|membrane|bilayer|phospholipid|vesicle|liposome|lnp|nanoparticle|exosome|synapse|pore|porin|mhc|tcr|bcr|toll-like|tlr|rtk|kinase receptor|ion channel|junction|proteoglycan|exchanger)\b/i,
  },
  {
    facet: "dna-rna-crispr",
    re: /\b(dna|rna|mrna|trna|sirna|mirna|crispr|cas9|cas12|cas13|plasmid|chromosome|chromatin|histone|nucleosome|genome|gene|helix|codon|exon|intron|primer|pcr|atac|tn5|transposon|methylation|polymerase|ribosome|helicase|ligase|splicing|nucleotide|double strand|oligo)\b/i,
  },
  {
    facet: "organelles",
    re: /\b(mitochondri|golgi|endoplasmic reticulum|endoplasmatic reticulum|nucleus|nucleolus|lysosome|peroxisome|chloroplast|vacuole|centrosome|centriole|cytoskeleton|actin|microtubule|endosome|autophagosome|proteasome|organelle|cytoplasm|sarcomere|filament)\b/i,
  },
  {
    facet: "viruses-microbes",
    re: /\b(virus|viral|virion|bacteri|phage|aav|lentivirus|adenovirus|coronavirus|sars|hiv|influenza|ebola|zika|fungi|fungus|yeast|parasite|protozoa|amoeba|plasmodium|microbe|pathogen|biofilm|spore|flagell|capsid|spike protein)\b/i,
  },
  {
    facet: "animals-anatomy",
    re: /\b(mouse|mice|rat|zebrafish|drosophila|fly|worm|elegans|monkey|macaque|alpaca|rabbit|pig|dog|cat|frog|xenopus|chicken|bird|fish|brain|heart|lung|liver|kidney|spleen|stomach|intestine|colon|pancreas|thyroid|bone|skull|muscle|eye|ear|skin|blood vessel|artery|vein|organ|embryo|fetus|human body|torso|skeleton|uterus|ovary|testis|bladder|thymus|lymph node)\b/i,
  },
  {
    facet: "labware-assays",
    re: /\b(flask|beaker|tube|pipette|microscope|syringe|petri|dish|plate|well plate|96-well|384-well|centrifuge|cytometer|sorter|chromatograph|spectrometer|incubator|gel|electrophoresis|western blot|elisa|assay|sequencer|bioreactor|vial|bottle|funnel|burette|dropper|culture|microfluid|slide|coverslip|cryo|autoclave|balance|scale|thermometer|timer|hood|biosafety|gloves|goggles|lab coat|bead|reader)\b/i,
  },
  {
    facet: "proteins-molecules",
    re: /\b(protein|enzyme|kinase|protease|peptide|amino acid|ligand|molecule|compound|drug|small molecule|inhibitor|substrate|atp|adp|gtp|nad|calcium|glucose|lipid|steroid|hormone|neurotransmitter|chemical|dimer|trimer|complex|domain|fold|alpha helix|beta sheet|signaling|pathway|cascade|arrow|network)\b/i,
  },
  {
    facet: "clinical-medical",
    re: /\b(clinic|hospital|patient|doctor|nurse|medical|medicine|vaccine|injection|iv bag|infusion|stethoscope|xray|mri|ct scan|ultrasound|ecg|ekg|ambulance|pharmacy|pill|tablet|capsule|surgery|surgical|ventilator|monitor|wheelchair|mask|respirator|diagnostic|blood test|biopsy|therapy|oncology|cardiology|neurology|pediatric|syrup|symptom|disease|fever|infection)\b/i,
  },
];

export function facetsForIcon(icon: CatalogIcon): IconCategoryId[] {
  const cached = FACET_CACHE.get(icon.id);
  if (cached) return cached;

  const set = new Set<IconCategoryId>();
  const rawCat = (icon.category ?? "").trim().toLowerCase();
  const hay = `${icon.title} ${icon.category ?? ""} ${icon.publicTags.join(" ")}`;

  if (rawCat === "cells-immune") {
    const isImm = IMMUNITY_RE.test(hay);
    const isCell = CELLS_RE.test(hay);
    if (isImm) set.add("immunity");
    if (isCell || !isImm) set.add("cells");
  } else if (rawCat && DIRECT_CATEGORY_MAP[rawCat]) {
    for (const f of DIRECT_CATEGORY_MAP[rawCat]) set.add(f);
  }

  for (const tag of icon.publicTags) {
    const slug = tag.trim().toLowerCase().replace(/\s+/g, "-");
    if (slug === "cells-immune") continue;
    if (DIRECT_CATEGORY_MAP[slug]) {
      for (const f of DIRECT_CATEGORY_MAP[slug]) set.add(f);
    }
  }

  for (const { facet, re } of FACET_PATTERNS) {
    if (re.test(hay)) set.add(facet);
  }

  const out = [...set];
  FACET_CACHE.set(icon.id, out);
  return out;
}

/**
 * Offline/error fallback catalog hydration from `public/packs/core-web-catalog.json` (16.17 MiB).
 * Strictly skipped on cold boot whenever Stage-1 `v4-search-index.json` succeeds (P1-1).
 */
let hydratePromise: Promise<number> | null = null;
export function hydrateWebCatalog(opts?: { force?: boolean }): Promise<number> {
  if (!opts?.force && activeV4Index) {
    return Promise.resolve(activeV4Index.size);
  }
  if (hydratePromise) return hydratePromise;
  if (typeof window === "undefined" || typeof fetch === "undefined") {
    hydratePromise = Promise.resolve(CATALOG.length);
    return hydratePromise;
  }
  hydratePromise = (async () => {
    if (!opts?.force) {
      await hydrateV4SearchIndex();
      if (activeV4Index) {
        return activeV4Index.size;
      }
    }
    try {
      const base = import.meta.env?.BASE_URL ?? "./";
      const resp = await fetch(`${base}packs/core-web-catalog.json`);
      if (!resp.ok) return CATALOG.length;
      const payload = (await resp.json()) as WebCatalogPayload;
      if (payload.svgs) {
        for (const [id, svg] of Object.entries(payload.svgs)) {
          INLINE_SVGS.set(id, svg);
        }
      }
      const edDefaults = payload.editorial_defaults ?? {};
      for (const rawEntry of payload.icons ?? []) {
        if (!APPROVED_SOURCES.has(rawEntry.source)) continue;
        const entry: WebCatalogEntry =
          rawEntry.source === "figsmith_editorial"
            ? { ...edDefaults, ...rawEntry }
            : rawEntry;
        const resolvedSpdx: License = entry.spdx ?? "CC0-1.0";
        const resolvedTier: Tier = entry.tier ?? "PreserveVerbatimSanitized";
        const existing = BY_ID.get(entry.id);
        const pubTags = cleanPublicTags(entry.tags, entry.category);
        const mergedAliases = [
          ...new Set([
            ...(existing?.aliases ?? []),
            ...(entry.tags ?? []),
            ...(entry.hidden_search_aliases ?? []),
          ]),
        ];
        if (existing) {
          existing.aliases = mergedAliases;
          existing.reviewedShaded = true;
          existing.source = SOURCE_LABELS[entry.source] ?? existing.source;
          existing.sourceKey = entry.source;
          if (entry.source_url) existing.source_url = entry.source_url;
          if (entry.modifications_history?.length && entry.modifications_history.length >= existing.modifications_history.length) {
            existing.modifications_history = [...entry.modifications_history];
          }
          existing.zero_attribution_eligible = ZERO_ATTRIBUTION.has(resolvedSpdx);
          existing.zeroAttribution = existing.zero_attribution_eligible;
          existing.packId = existing.packId ?? (isEditorialV3IconId(entry.id) ? EDITORIAL_V3_PACK_ID : CORE_HERO_PACK_ID);
          if (entry.category) existing.category = entry.category;
          if (entry.has_inline_svg) existing.featuredHero = true;
          if (pubTags.length > 0) existing.publicTags = pubTags;
          if (!existing.ontology.length && entry.tags?.length) {
            existing.ontology = entry.tags.filter((t) => t.includes(":"));
          }
          continue;
        }
        const licUrl = LICENSE_URLS[resolvedSpdx] ?? "";
        const sourceUrl = entry.source_url?.trim() || SOURCE_FALLBACK_URLS[entry.source] || "";
        const zeroAttr = ZERO_ATTRIBUTION.has(resolvedSpdx);
        const icon: CatalogIcon = {
          id: entry.id,
          title: entry.title,
          source: SOURCE_LABELS[entry.source] ?? entry.source,
          sourceKey: entry.source,
          source_url: sourceUrl,
          author: entry.author || SOURCE_LABELS[entry.source] || entry.source,
          spdx: resolvedSpdx,
          zero_attribution_eligible: zeroAttr,
          zeroAttribution: zeroAttr,
          packId: isEditorialV3IconId(entry.id) ? EDITORIAL_V3_PACK_ID : CORE_HERO_PACK_ID,
          normalization_tier: resolvedTier,
          sha256_raw: PLACEHOLDER_SHA256,
          sha256_norm: PLACEHOLDER_SHA256,
          sha256_verbatim: PLACEHOLDER_SHA256,
          bytes: INLINE_SVGS.get(entry.id)?.length ?? 0,
          viewBox: entry.viewbox ?? [128, 128],
          ports: entry.anchor_ports ?? [],
          category: entry.category ?? null,
          ontology: (entry.tags ?? []).filter((t) => t.includes(":")),
          aliases: mergedAliases,
          publicTags: pubTags,
          modifications_history: entry.modifications_history?.length
            ? [...entry.modifications_history]
            : [DEFAULT_EDITORIAL_MODIFICATION_HISTORY],
          notice: licUrl ? `${resolvedSpdx} (${licUrl})` : resolvedSpdx,
          hasLocalSvgFile: false,
          featuredHero: Boolean(entry.has_inline_svg),
          reviewedShaded: true,
        };
        BY_ID.set(icon.id, icon);
      }
      hydratedWebCatalog = true;
      rebuildCatalogList();
      notifyCatalog();
      return CATALOG.length;
    } catch {
      return CATALOG.length;
    }
  })();
  return hydratePromise;
}

export function normalizeQuery(s: string): string {
  return s
    .normalize("NFC")
    .replace(/[A-Z]/g, (c) => c.toLowerCase())
    .replace(/[\s\p{P}\p{S}]+/gu, " ")
    .trim();
}
function trigrams(s: string): Set<string> {
  const cps = [...s];
  const out = new Set<string>();
  for (let i = 0; i + 3 <= cps.length; i++) out.add(cps.slice(i, i + 3).join(""));
  return out;
}
export function jaccard(a: string, b: string): number {
  const A = trigrams(a), B = trigrams(b);
  let inter = 0;
  for (const t of A) if (B.has(t)) inter++;
  const uni = A.size + B.size - inter;
  return uni === 0 ? 0 : inter / uni;
}

type Indexed = { icon: CatalogIcon; title: string; aliases: Set<string> };
let INDEX: Indexed[] | null = null;
function index(): Indexed[] {
  if (!INDEX) {
    INDEX = CATALOG.filter(isAdmittedCatalogIcon).map((icon) => ({
      icon,
      title: normalizeQuery(icon.title),
      aliases: new Set(
        [...icon.aliases, ...icon.ontology, icon.category ?? ""].filter(Boolean).map(normalizeQuery),
      ),
    }));
  }
  return INDEX;
}

export type ScoredIcon = { icon: CatalogIcon; tier: number; score: number };

/** Curated flagship Editorial Flat-Scientific & Studio 3D biomedical illustrations shown first on empty query. */
export const PINNED_EDITORIAL_IDS: readonly string[] = [
  "fs_ed_cas9_rnp",
  "fs_ed_lnp_cutaway",
  "fs_ed_car_receptor",
  "fs_ed_igg_antibody",
  "fs_ed_cd8_t_cell",
  "fs_ed_blood_brain_barrier",
  "fs_ed_mitochondrion_cutaway",
  "fs_ed_protac_complex",
  "fs_ed_pyramidal_neuron",
  "fs_ed_intestinal_organoid",
  "fs_ed_mouse_c57bl6",
  "fs_ed_plate_96well",
  "fs_ed_aav_capsid",
  "fs_ed_pd1_pdl1",
  "fs_ed_tcr_pmhc",
  "fs_ed_droplet_microfluidic",
];

export const PINNED_SHADED_IDS: readonly string[] = [
  "fs_ed_cas9_rnp",
  "fs_ed_lnp_cutaway",
  "bioicons_servier_servier_t_lymphocyte",
  "bioicons_servier_servier_antibody_1",
  "fs_ed_car_receptor",
  "fs_ed_blood_brain_barrier",
  "fs_studio_spcas9_r_loop",
  "fs_studio_lipid_nanoparticle_cutaway",
  "fs_ed_cd8_t_cell",
  "fs_ed_igg_antibody",
  "fs_ed_mitochondrion_cutaway",
  "fs_ed_protac_complex",
  "fs_studio_second_generation_car",
  "fs_studio_aav9_capsid_cutaway",
  "fs_studio_mitochondrion_cutaway",
  "fs_studio_antibody_drug_conjugate",
  "bioicons_servier_servier_cancerous_cell_1",
  "niaid_342",
  "fs_studio_intestinal_organoid",
  "fs_studio_pyramidal_neuron",
  "niaid_282",
  "niaid_449",
  "niaid_647",
  "fs_studio_nlrp3_inflammasome",
  "fs_studio_prime_editor_with_pegrna",
  "fs_studio_protac_ternary_complex",
  "bioicons_servier_servier_liver_3d",
  "bioicons_servier_servier_kidney_2",
  "bioicons_servier_servier_macrophage",
  "niaid_408",
  "niaid_631",
  "niaid_161",
];

const PINNED_ORDER = new Map<string, number>(PINNED_SHADED_IDS.map((id, i) => [id, i]));
const PINNED_EDITORIAL_ORDER = new Map<string, number>(PINNED_EDITORIAL_IDS.map((id, i) => [id, i]));

const cmpById = (a: CatalogIcon, b: CatalogIcon) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

function matchesCategory(icon: CatalogIcon, category: IconCategoryId): boolean {
  if (category === "all") return true;
  return facetsForIcon(icon).includes(category);
}

export function matchesStyle(icon: CatalogIcon, style?: IconStyleMode): boolean {
  if (!style || style === "all") return true;
  if (style === "editorial") return icon.sourceKey === "figsmith_editorial";
  return icon.sourceKey !== "figsmith_editorial";
}

export function searchIconsWithTotal(
  query: string,
  opts: {
    zeroOnly: boolean;
    limit?: number;
    category?: IconCategoryId;
    style?: IconStyleMode;
    packId?: string;
    excludeFailed?: boolean;
  },
): { items: ScoredIcon[]; total: number } {
  const q = normalizeQuery(query);
  const effectiveCategory: IconCategoryId = opts.category ?? "all";
  const effectiveStyle: IconStyleMode = opts.style ?? "all";
  const effectivePack = opts.packId && opts.packId !== "all" ? opts.packId : null;
  const limit = opts.limit ?? Number.POSITIVE_INFINITY;

  const passesIconFilters = (icon: CatalogIcon): boolean => {
    if (!isAdmittedCatalogIcon(icon)) return false;
    if (opts.zeroOnly && !(icon.zero_attribution_eligible && ZERO_ATTRIBUTION.has(icon.spdx))) return false;
    if (opts.excludeFailed && FAILED_IDS.has(icon.id)) return false;
    if (effectivePack !== null && (icon.packId ?? packIdForIcon(icon.id)) !== effectivePack) return false;
    if (!matchesStyle(icon, effectiveStyle)) return false;
    if (!matchesCategory(icon, effectiveCategory)) return false;
    return true;
  };

  // Stage-1 77,020-icon Inverted Search Index path (`pack-core-hero` + `pack-editorial-v3`)
  if (activeV4Index) {
    if (q) {
      const v4Res = activeV4Index.search(query, {
        zeroOnly: opts.zeroOnly,
        packId: effectivePack ?? undefined,
        limit: Number.MAX_SAFE_INTEGER,
      });
      const seen = new Set<string>();
      const out: ScoredIcon[] = [];

      for (const hit of v4Res.items) {
        const icon = v4RecordToCatalogIcon(hit.icon);
        if (!passesIconFilters(icon)) continue;
        seen.add(icon.id);
        const tier = icon.id === query ? 0 : hit.score >= 40 ? 1 : hit.score >= 18 ? 2 : 3;
        out.push({ icon, tier, score: hit.score });
      }

      // Also include any local-only matches (e.g. custom imported SVGs or local aliases) not present in V4
      for (const x of index()) {
        if (seen.has(x.icon.id) || !passesIconFilters(x.icon)) continue;
        let tier = -1;
        let score = 0;
        if (x.icon.id === query) tier = 0;
        else if (x.title === q) tier = 1;
        else if (x.aliases.has(q)) tier = 2;
        else if (x.title.startsWith(q) || x.title.split(" ").some((w) => w.startsWith(q))) tier = 3;
        else {
          score = jaccard(q, x.title);
          if (score > 0) tier = 4;
          else {
            for (const a of x.aliases)
              if (a.startsWith(q) && q.length >= 2) {
                tier = 5;
                break;
              }
          }
        }
        if (tier >= 0) {
          seen.add(x.icon.id);
          out.push({ icon: x.icon, tier, score });
        }
      }

      return {
        total: out.length,
        items: Number.isFinite(limit) ? out.slice(0, limit) : out,
      };
    }

    // Empty query with Stage-1 active: show pinned flagship art first, then stream Stage-1 hits cleanly
    const orderMap = effectiveStyle === "editorial" ? PINNED_EDITORIAL_ORDER : PINNED_ORDER;
    const localOrdered = CATALOG.filter(passesIconFilters).sort((a, b) => {
      const pa = orderMap.get(a.id);
      const pb = orderMap.get(b.id);
      if (pa !== undefined && pb !== undefined) return pa - pb;
      if (pa !== undefined) return -1;
      if (pb !== undefined) return 1;
      const ha = a.featuredHero ? 0 : 1;
      const hb = b.featuredHero ? 0 : 1;
      if (ha !== hb) return ha - hb;
      return cmpById(a, b);
    });

    const maxBrowseItems = Number.isFinite(limit) ? limit : Math.max(2000, localOrdered.length);
    const seen = new Set<string>();
    const items: ScoredIcon[] = [];
    for (const icon of localOrdered) {
      seen.add(icon.id);
      if (items.length < maxBrowseItems) items.push({ icon, tier: 9, score: 0 });
    }

    let extraTotal = 0;
    const v4Scan = activeV4Index.search("", {
      zeroOnly: opts.zeroOnly,
      packId: effectivePack ?? undefined,
      limit: Number.MAX_SAFE_INTEGER,
    });
    for (const hit of v4Scan.items) {
      if (seen.has(hit.icon.id)) continue;
      if (opts.excludeFailed && FAILED_IDS.has(hit.icon.id)) continue;
      const sourceKey = hit.icon.sourceKey;
      if (!APPROVED_SOURCES.has(sourceKey)) continue;
      if (effectiveStyle === "editorial" && sourceKey !== "figsmith_editorial") continue;
      if (effectiveStyle === "studio" && sourceKey === "figsmith_editorial") continue;
      if (effectiveCategory !== "all") {
        const icon = v4RecordToCatalogIcon(hit.icon);
        if (!matchesCategory(icon, effectiveCategory)) continue;
        extraTotal++;
        if (items.length < maxBrowseItems) items.push({ icon, tier: 9, score: 0 });
      } else {
        extraTotal++;
        if (items.length < maxBrowseItems) {
          items.push({ icon: v4RecordToCatalogIcon(hit.icon), tier: 9, score: 0 });
        }
      }
    }

    return {
      total: localOrdered.length + extraTotal,
      items,
    };
  }

  const pool = index().filter((x) => passesIconFilters(x.icon));

  if (!q) {
    const orderMap = effectiveStyle === "editorial" ? PINNED_EDITORIAL_ORDER : PINNED_ORDER;
    const ordered = pool
      .map((x) => x.icon)
      .sort((a, b) => {
        const pa = orderMap.get(a.id);
        const pb = orderMap.get(b.id);
        if (pa !== undefined && pb !== undefined) return pa - pb;
        if (pa !== undefined) return -1;
        if (pb !== undefined) return 1;
        const ha = a.featuredHero ? 0 : 1;
        const hb = b.featuredHero ? 0 : 1;
        if (ha !== hb) return ha - hb;
        return cmpById(a, b);
      });
    return {
      total: ordered.length,
      items: ordered.slice(0, limit).map((icon) => ({ icon, tier: 9, score: 0 })),
    };
  }

  const out: ScoredIcon[] = [];
  for (const x of pool) {
    let tier = -1,
      score = 0;
    if (x.icon.id === query) tier = 0;
    else if (x.title === q) tier = 1;
    else if (x.aliases.has(q)) tier = 2;
    else if (x.title.startsWith(q) || x.title.split(" ").some((w) => w.startsWith(q))) tier = 3;
    else {
      score = jaccard(q, x.title);
      if (score > 0) tier = 4;
      else {
        for (const a of x.aliases)
          if (a.startsWith(q) && q.length >= 2) {
            tier = 5;
            break;
          }
      }
    }
    if (tier >= 0) out.push({ icon: x.icon, tier, score });
  }
  out.sort(
    (a, b) =>
      a.tier - b.tier ||
      b.score - a.score ||
      (a.icon.id < b.icon.id ? -1 : a.icon.id > b.icon.id ? 1 : 0),
  );
  return { total: out.length, items: out.slice(0, limit) };
}

/**
 * Merge local-only and WASM pack hits by stable ID through the single admission gate.
 */
export function mergeLocalAndWasmHits(
  localItems: readonly CatalogIcon[],
  wasmHits: readonly Hit[] | null,
  opts: { zeroOnly: boolean; category: IconCategoryId; style?: IconStyleMode; query: string; excludeFailed?: boolean },
): CatalogIcon[] {
  const effectiveCategory: IconCategoryId = opts.category;
  const effectiveStyle: IconStyleMode = opts.style ?? "all";
  const eligible = (icon: CatalogIcon): boolean => {
    if (!isAdmittedCatalogIcon(icon)) return false;
    if (opts.zeroOnly && !(icon.zero_attribution_eligible && ZERO_ATTRIBUTION.has(icon.spdx))) return false;
    if (opts.excludeFailed && FAILED_IDS.has(icon.id)) return false;
    if (!matchesStyle(icon, effectiveStyle)) return false;
    if (!matchesCategory(icon, effectiveCategory)) return false;
    return true;
  };

  if (!wasmHits || wasmHits.length === 0) {
    return localItems.filter(eligible);
  }

  const seen = new Set<string>();
  const merged: CatalogIcon[] = [];

  for (const h of wasmHits) {
    if (seen.has(h.iconId)) continue;
    const icon = upsertPackIcon(h);
    if (!eligible(icon)) continue;
    seen.add(icon.id);
    merged.push(icon);
  }

  for (const icon of localItems) {
    if (seen.has(icon.id)) continue;
    if (!eligible(icon)) continue;
    seen.add(icon.id);
    merged.push(icon);
  }

  return merged;
}

/** Live item counts per V2 visual biology category (filtered by license & aesthetic style). */
export function computeCategoryCounts(
  zeroOnly: boolean,
  excludeFailed = false,
  style: IconStyleMode = "all",
): Record<IconCategoryId, number> {
  const cacheKey = `${catalogVersion}:${failedVersion}:${zeroOnly}:${excludeFailed}:${style}`;
  if (categoryCountsCacheVal && categoryCountsCacheKey === cacheKey) {
    return { ...categoryCountsCacheVal };
  }

  const counts = Object.fromEntries(ICON_CATEGORIES.map((c) => [c.id, 0])) as Record<IconCategoryId, number>;
  if (activeV4Index) {
    const scan = activeV4Index.search("", { zeroOnly, limit: Number.MAX_SAFE_INTEGER });
    for (const { icon: rec } of scan.items) {
      if (!APPROVED_SOURCES.has(rec.sourceKey)) continue;
      if (excludeFailed && FAILED_IDS.has(rec.id)) continue;
      if (style === "editorial" && rec.sourceKey !== "figsmith_editorial") continue;
      if (style === "studio" && rec.sourceKey === "figsmith_editorial") continue;
      counts.all++;
      const rawCat = (rec.category ?? "").trim().toLowerCase();
      if (rawCat === "cells-immune") {
        const hay = `${rec.title} ${rec.tags.join(" ")}`;
        const isImm = IMMUNITY_RE.test(hay);
        const isCell = CELLS_RE.test(hay);
        if (isImm) counts.immunity++;
        if (isCell || !isImm) counts.cells++;
      } else if (rawCat && DIRECT_CATEGORY_MAP[rawCat]) {
        for (const f of DIRECT_CATEGORY_MAP[rawCat]) counts[f]++;
      }
    }
    categoryCountsCacheKey = cacheKey;
    categoryCountsCacheVal = { ...counts };
    return counts;
  }

  for (const icon of CATALOG) {
    if (!isAdmittedCatalogIcon(icon)) continue;
    if (zeroOnly && !(icon.zero_attribution_eligible && ZERO_ATTRIBUTION.has(icon.spdx))) continue;
    if (excludeFailed && FAILED_IDS.has(icon.id)) continue;
    if (!matchesStyle(icon, style)) continue;
    counts.all++;
    for (const facet of facetsForIcon(icon)) {
      counts[facet]++;
    }
  }
  categoryCountsCacheKey = cacheKey;
  categoryCountsCacheVal = { ...counts };
  return counts;
}

export function searchIcons(
  query: string,
  opts: { zeroOnly: boolean; limit?: number; category?: IconCategoryId; style?: IconStyleMode; packId?: string },
): ScoredIcon[] {
  return searchIconsWithTotal(query, opts).items;
}

export function toHit(i: CatalogIcon): Hit {
  return {
    iconId: i.id,
    title: i.title,
    spdx: i.spdx,
    viewBox: i.viewBox,
    ports: i.ports.map((p) => p.name),
    tier: i.normalization_tier,
  };
}

/** Credit ledger record copied from vetted catalog fields (§4). Resolves legacy & V4 Stage-1 IDs too. */
export function creditFor(id: string): Credit | undefined {
  const i = iconById(id);
  if (!i) return undefined;
  return {
    id: i.id,
    title: i.title,
    source: i.source,
    source_url: i.source_url,
    author: i.author,
    spdx: i.spdx,
    zero_attribution_eligible: i.zero_attribution_eligible,
    normalization_tier: i.normalization_tier,
    sha256_raw: i.sha256_raw ?? i.sha256_norm,
    sha256_norm: i.sha256_norm,
    sha256_verbatim: i.sha256_verbatim ?? i.sha256_norm,
    modifications_history:
      i.modifications_history.length > 0
        ? [...i.modifications_history]
        : [DEFAULT_EDITORIAL_MODIFICATION_HISTORY],
    tags: [...new Set(i.ontology)].sort(),
    viewBox: i.viewBox,
    ports: i.ports.map((p) => ({ name: p.name, x: p.x, y: p.y })),
    notice: i.notice,
  };
}

export const LICENSE_LABEL: Record<License, string> = {
  "CC0-1.0": "CC0",
  "PDM-1.0": "PD",
  "US-Gov-PD": "US Gov PD",
  MIT: "MIT",
  "BSD-2-Clause": "BSD-2",
  "BSD-3-Clause": "BSD-3",
  "CC-BY-3.0": "CC BY 3.0",
  "CC-BY-4.0": "CC BY 4.0",
};

/** Find the first admitted shaded catalog icon whose title matches any pattern. */
export function findIcon(...patterns: RegExp[]): CatalogIcon | undefined {
  for (const re of patterns) {
    const hit = CATALOG.find((i) => isAdmittedCatalogIcon(i) && re.test(i.title));
    if (hit) return hit;
  }
  return undefined;
}

if (typeof window !== "undefined") {
  void hydrateV4SearchIndex().then(() => {
    if (!activeV4Index) {
      void hydrateWebCatalog();
    }
  });
}
