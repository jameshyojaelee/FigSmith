// Bundled Day-1 core icon catalog + automatic hydration of `public/packs/core-web-catalog.json`
// + batched on-demand real vector SVG decoding from `pack-core-hero.fspack` via Rust WASM.
// Zero fake initials placeholders; search ranks all installed IDs without viewport caps.
import { useSyncExternalStore } from "react";
import raw from "./catalog.json";
import type { Credit, Hit, License, Tier } from "../scene/types";

export type IconCategoryId =
  | "featured"
  | "all"
  | "cells-immune"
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
};

export const ICON_CATEGORIES: readonly IconCategoryMeta[] = [
  { id: "featured", label: "Featured", shortLabel: "Featured" },
  { id: "all", label: "All", shortLabel: "All" },
  { id: "cells-immune", label: "Cells & Immune", shortLabel: "Cells & Immune" },
  { id: "receptors-membranes", label: "Receptors", shortLabel: "Receptors" },
  { id: "dna-rna-crispr", label: "DNA & RNA", shortLabel: "DNA & RNA" },
  { id: "organelles", label: "Organelles", shortLabel: "Organelles" },
  { id: "viruses-microbes", label: "Microbes", shortLabel: "Microbes" },
  { id: "animals-anatomy", label: "Animals & Organs", shortLabel: "Animals & Organs" },
  { id: "labware-assays", label: "Labware", shortLabel: "Labware" },
  { id: "proteins-molecules", label: "Molecules", shortLabel: "Molecules" },
  { id: "clinical-medical", label: "Clinical", shortLabel: "Clinical" },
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
  sha256_norm: string;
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
};

type WebCatalogEntry = {
  id: string;
  title: string;
  source: string;
  author: string;
  spdx: License;
  zero_attribution_eligible: boolean;
  cc_by_3_strict_warning?: boolean;
  category: string | null;
  tier: Tier;
  viewbox: [number, number];
  tags: string[];
  anchor_ports: { name: string; x: number; y: number }[];
  modifications_history: string[];
  has_inline_svg?: boolean;
  hidden_search_aliases?: string[];
};

type WebCatalogPayload = {
  total_icons: number;
  icons: WebCatalogEntry[];
  svgs?: Record<string, string>;
};

const SOURCE_LABELS: Record<string, string> = {
  niaid_bioart: "NIH NIAID BioArt",
  reactome: "Reactome v99",
  healthicons: "Health Icons",
  scidraw: "SciDraw",
  bioicons_servier: "Servier Medical Art",
  bioicons_community: "Bioicons Community",
};

const LICENSE_URLS: Partial<Record<License, string>> = {
  "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
  "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
  "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
};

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

const BASE_ITEMS: CatalogIcon[] = (raw as unknown as { items: (CatalogIcon & { publicTags?: string[] })[] }).items.map((item) => ({
  ...item,
  publicTags: item.publicTags ?? cleanPublicTags(item.aliases?.filter((a) => a.length <= 28 && !/\b(biorender|brand)\b/i.test(a)).slice(0, 6), item.category),
  hasLocalSvgFile: true,
}));

export const CATALOG: CatalogIcon[] = [...BASE_ITEMS];
const BY_ID = new Map<string, CatalogIcon>(CATALOG.map((i) => [i.id, i]));
const INLINE_SVGS = new Map<string, string>();
/** Placed icon SVGs retained independently of thumbnail cache eviction. */
const PLACED_SVGS = new Map<string, string>();
const DATA_URL_CACHE = new Map<string, string>();
const DARK_ART_CACHE = new Map<string, boolean>();
const FACET_CACHE = new Map<string, IconCategoryId[]>();

let catalogVersion = 0;
let svgHydrationVersion = 0;
let failedVersion = 0;
let hydratedWebCatalog = false;
const catalogListeners = new Set<() => void>();
const svgListeners = new Set<() => void>();
const failedListeners = new Set<() => void>();

function notifyCatalog() {
  catalogVersion++;
  INDEX = null;
  FACET_CACHE.clear();
  catalogListeners.forEach((l) => l());
}

function notifySvgHydration() {
  svgHydrationVersion++;
  svgListeners.forEach((l) => l());
}

function notifyFailedChange() {
  failedVersion++;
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
  return hydratedWebCatalog;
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
  return BY_ID.get(id);
}

/** Register an icon discovered via WASM search if not yet in the local catalog map. */
export function upsertPackIcon(hit: Hit): CatalogIcon {
  const existing = BY_ID.get(hit.iconId);
  if (existing) return existing;
  const icon: CatalogIcon = {
    id: hit.iconId,
    title: hit.title,
    source: "FigSmith Core Pack",
    sourceKey: "pack-core-hero",
    source_url: "https://github.com/jameshyojaelee/FigSmith",
    author: "FigSmith Core Pack",
    spdx: hit.spdx,
    zero_attribution_eligible: ZERO_ATTRIBUTION.has(hit.spdx),
    normalization_tier: hit.tier,
    sha256_norm: "0".repeat(64),
    bytes: 0,
    viewBox: hit.viewBox,
    ports: hit.ports.map((name) => ({ name, x: hit.viewBox[0] / 2, y: hit.viewBox[1] / 2 })),
    category: null,
    ontology: [],
    aliases: [],
    publicTags: [],
    modifications_history: [],
    notice: hit.spdx,
    hasLocalSvgFile: false,
  };
  BY_ID.set(icon.id, icon);
  return icon;
}

// ---------------- On-Demand Batched WASM SVG Hydration ----------------
const BATCH_SIZE = 24;
type PackSvgFetcher = (ids: string[]) => Promise<Record<string, string>>;
type PackMetaGetter = () => { status: "idle" | "loading" | "ready" | "fallback"; packHash: string | null };

let packFetcher: PackSvgFetcher | null = null;
let packMetaGetter: PackMetaGetter | null = null;
let activePackHash: string | null = null;
const PACK_CACHE = new Map<string, string>(); // key: `${packHash}:${id}`
const IN_FLIGHT = new Set<string>();
const FAILED_IDS = new Set<string>();
const QUEUE = new Set<string>();
const PENDING_WAITERS = new Map<string, ((svg: string | null) => void)[]>();
let flushScheduled = false;

export function registerPackSvgFetcher(fetcher: PackSvgFetcher, metaGetter: PackMetaGetter): void {
  packFetcher = fetcher;
  packMetaGetter = metaGetter;
}

/** Called when the WASM worker reports a ready pack (invalidates stale pack cache if hash changed). */
export function onPackReady(packHash: string | null): void {
  if (activePackHash && packHash && activePackHash !== packHash) {
    // Evict stale pack thumbnails while keeping PLACED_SVGS intact
    for (const key of PACK_CACHE.keys()) {
      const id = key.slice(key.indexOf(":") + 1);
      if (!PLACED_SVGS.has(id)) {
        INLINE_SVGS.delete(id);
        DATA_URL_CACHE.delete(id);
      }
    }
    PACK_CACHE.clear();
  }
  activePackHash = packHash ?? "pack-v2";
  FAILED_IDS.clear();
  if (QUEUE.size > 0) scheduleFlush();
  notifySvgHydration();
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
  // Never synthesize a fake 3-letter gray initials placeholder!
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

async function flushQueue(): Promise<void> {
  if (!packFetcher || !packMetaGetter) return;
  const meta = packMetaGetter();
  if (meta.status === "idle" || meta.status === "loading") {
    // Wait for WASM pack boot to finish; onPackReady will re-trigger flushQueue
    return;
  }
  if (QUEUE.size === 0) return;

  const hash = meta.packHash ?? activePackHash ?? "pack-v2";
  activePackHash = hash;

  const batch: string[] = [];
  for (const id of QUEUE) {
    QUEUE.delete(id);
    if (PLACED_SVGS.has(id) || INLINE_SVGS.has(id) || BY_ID.get(id)?.hasLocalSvgFile) {
      resolveWaiters(id, PLACED_SVGS.get(id) ?? INLINE_SVGS.get(id) ?? null);
      continue;
    }
    const cached = PACK_CACHE.get(`${hash}:${id}`);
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
    const svgs = await packFetcher(batch);
    for (const id of batch) {
      IN_FLIGHT.delete(id);
      const markup = svgs[id];
      if (markup && /<svg\b/i.test(markup)) {
        PACK_CACHE.set(`${hash}:${id}`, markup);
        INLINE_SVGS.set(id, markup);
        DATA_URL_CACHE.delete(id);
        DARK_ART_CACHE.delete(id);
        if (FAILED_IDS.delete(id)) changedFailed = true;
        resolveWaiters(id, markup);
      } else {
        if (!FAILED_IDS.has(id)) {
          FAILED_IDS.add(id);
          changedFailed = true;
        }
        resolveWaiters(id, null);
      }
    }
  } catch {
    for (const id of batch) {
      IN_FLIGHT.delete(id);
      if (!FAILED_IDS.has(id)) {
        FAILED_IDS.add(id);
        changedFailed = true;
      }
      resolveWaiters(id, null);
    }
  }
  if (changedFailed) notifyFailedChange();
  notifySvgHydration();
  if (QUEUE.size > 0) scheduleFlush();
}

/** Queue visible icon IDs for deduplicated 24-item batched WASM SVG decoding. */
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

/** Retry previously failed icon decodes (e.g. user clicks Retry). */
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

/** Resolve real SVG markup for canvas rendering or vector export (local file, inline, or WASM pack). */
export async function ensureIconSvg(id: string): Promise<string | null> {
  const existing = PLACED_SVGS.get(id) ?? INLINE_SVGS.get(id);
  if (existing) return existing;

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

  return new Promise<string | null>((resolve) => {
    const existingWaiters = PENDING_WAITERS.get(id) ?? [];
    existingWaiters.push(resolve);
    PENDING_WAITERS.set(id, existingWaiters);
    FAILED_IDS.delete(id);
    QUEUE.add(id);
    scheduleFlush();
  });
}

// ---------------- Dark / Monochrome Line-Art Well Detection ----------------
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
 * Returns true when an icon is dark/monochrome line art that would lose contrast on Dark Studio's
 * `#181C24` lift surface and should sit on a soft `#DCE4EE` paper well instead.
 */
export function needsLightWell(icon: CatalogIcon): boolean {
  const cached = DARK_ART_CACHE.get(icon.id);
  if (cached !== undefined) return cached;

  const svg = PLACED_SVGS.get(icon.id) ?? INLINE_SVGS.get(icon.id);
  if (svg) {
    const colorMatches = [...svg.matchAll(/(?:fill|stroke)\s*[:=]\s*["']?\s*(#[0-9a-fA-F]{3,8}|black|currentColor|rgb\([^)]+\))/gi)];
    if (colorMatches.length === 0) {
      // Unstyled SVG paths default to black fill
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

  // Metadata heuristic before SVG arrives
  if (icon.sourceKey === "healthicons") {
    return true;
  }
  if (icon.category && /^(Amino-Acids|compound|symbols|Chemo-_and_Bioinformatics)$/i.test(icon.category)) {
    return true;
  }
  return false;
}

// ---------------- 11 Visual Biology Category Facets ----------------
const DIRECT_CATEGORY_MAP: Record<string, IconCategoryId[]> = {
  "cells-immune": ["cells-immune"],
  "receptors-membranes": ["receptors-membranes"],
  "dna-rna-crispr": ["dna-rna-crispr"],
  organelles: ["organelles"],
  "viruses-microbes": ["viruses-microbes"],
  "animals-anatomy": ["animals-anatomy"],
  "labware-assays": ["labware-assays"],
  "proteins-molecules": ["proteins-molecules"],
  "signaling-arrows": ["proteins-molecules", "receptors-membranes"],
  "clinical-medical": ["clinical-medical"],
  // Legacy / raw source categories mapped cleanly to visual biology facets
  cell: ["cells-immune"],
  cell_type: ["cells-immune"],
  cell_types: ["cells-immune"],
  immunology: ["cells-immune"],
  neuroscience: ["cells-immune", "animals-anatomy"],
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
  "amino-acids": ["proteins-molecules"],
  compound: ["proteins-molecules"],
  lipids: ["proteins-molecules", "receptors-membranes"],
  specialties: ["clinical-medical"],
  conditions: ["clinical-medical"],
  people: ["clinical-medical"],
  medications: ["clinical-medical", "proteins-molecules"],
};

const FACET_PATTERNS: { facet: IconCategoryId; re: RegExp }[] = [
  {
    facet: "cells-immune",
    re: /\b(t[\s-]?cell|b[\s-]?cell|nk[\s-]?cell|macrophage|dendritic|neutrophil|monocyte|lymphocyte|eosinophil|basophil|mast cell|leukocyte|erythrocyte|platelet|neuron|astrocyte|microglia|oligodendrocyte|fibroblast|stem cell|epithelial|endothelial|antigen presenting|immune|plasma cell|adipocyte|muscle cell|cardiomyocyte|hepatocyte|tumor cell|cancer cell|cell balance|cell imbalance|cytokine|antibody|igg|igm|fab|car-t|treg)\b/i,
  },
  {
    facet: "receptors-membranes",
    re: /\b(receptor|gpcr|channel|transporter|pump|integrin|cadherin|membrane|bilayer|phospholipid|vesicle|liposome|lnp|nanoparticle|exosome|synapse|pore|porin|mhc|tcr|bcr|toll-like|tlr|rtk|kinase receptor|ion channel|junction|proteoglycan)\b/i,
  },
  {
    facet: "dna-rna-crispr",
    re: /\b(dna|rna|mrna|trna|sirna|mirna|crispr|cas9|cas12|cas13|plasmid|chromosome|chromatin|histone|nucleosome|genome|gene|helix|codon|exon|intron|primer|pcr|atac|tn5|transposon|methylation|polymerase|ribosome|helicase|ligase|splicing|nucleotide|double strand|oligo)\b/i,
  },
  {
    facet: "organelles",
    re: /\b(mitochondri|golgi|endoplasmic reticulum|nucleus|nucleolus|lysosome|peroxisome|chloroplast|vacuole|centrosome|centriole|cytoskeleton|actin|microtubule|endosome|autophagosome|proteasome|organelle|cytoplasm|sarcomere)\b/i,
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
    re: /\b(flask|beaker|tube|pipette|microscope|syringe|petri|dish|plate|well plate|96-well|384-well|centrifuge|cytometer|sorter|chromatograph|spectrometer|incubator|gel|electrophoresis|western blot|elisa|assay|sequencer|bioreactor|vial|bottle|funnel|burette|dropper|culture|microfluid|slide|coverslip|cryo|autoclave|balance|scale|thermometer|timer|hood|biosafety|gloves|goggles|lab coat|bead)\b/i,
  },
  {
    facet: "proteins-molecules",
    re: /\b(protein|enzyme|kinase|protease|peptide|amino acid|alanine|glycine|cysteine|ligand|molecule|compound|drug|small molecule|inhibitor|substrate|atp|adp|gtp|nad|calcium|glucose|lipid|steroid|hormone|neurotransmitter|chemical|backbone|dimer|trimer|complex|domain|fold|alpha helix|beta sheet|signaling|pathway|cascade|arrow|network)\b/i,
  },
  {
    facet: "clinical-medical",
    re: /\b(clinic|hospital|patient|doctor|nurse|medical|medicine|vaccine|injection|iv bag|infusion|stethoscope|thermometer|xray|mri|ct scan|ultrasound|ecg|ekg|ambulance|pharmacy|pill|tablet|capsule|surgery|surgical|ventilator|monitor|wheelchair|mask|respirator|diagnostic|blood test|biopsy|therapy|oncology|cardiology|neurology|pediatric|acute|chronic|biohazard|symptom|disease|fever|infection)\b/i,
  },
];

/** Map an icon's normalized category, legacy category, public tags, and title into 0..N biology facets. */
export function facetsForIcon(icon: CatalogIcon): IconCategoryId[] {
  const cached = FACET_CACHE.get(icon.id);
  if (cached) return cached;

  const set = new Set<IconCategoryId>();
  const rawCat = (icon.category ?? "").trim().toLowerCase();
  if (rawCat && DIRECT_CATEGORY_MAP[rawCat]) {
    for (const f of DIRECT_CATEGORY_MAP[rawCat]) set.add(f);
  }

  // Also check any normalized category slugs inside publicTags
  for (const tag of icon.publicTags) {
    const slug = tag.trim().toLowerCase().replace(/\s+/g, "-");
    if (DIRECT_CATEGORY_MAP[slug]) {
      for (const f of DIRECT_CATEGORY_MAP[slug]) set.add(f);
    }
  }

  // Keyword matching over title + public tags (never hidden search aliases)
  const hay = `${icon.title} ${icon.category ?? ""} ${icon.publicTags.join(" ")}`;
  for (const { facet, re } of FACET_PATTERNS) {
    if (re.test(hay)) set.add(facet);
  }

  const out = [...set];
  FACET_CACHE.set(icon.id, out);
  return out;
}

/** Merge icons from `public/packs/core-web-catalog.json` once in browser. */
let hydratePromise: Promise<number> | null = null;
export function hydrateWebCatalog(): Promise<number> {
  if (hydratePromise) return hydratePromise;
  if (typeof window === "undefined" || typeof fetch === "undefined") {
    hydratePromise = Promise.resolve(CATALOG.length);
    return hydratePromise;
  }
  hydratePromise = (async () => {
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
      for (const entry of payload.icons ?? []) {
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
          if (entry.category) existing.category = entry.category;
          if (entry.has_inline_svg) existing.featuredHero = true;
          if (pubTags.length > 0) existing.publicTags = pubTags;
          if (!existing.ontology.length && entry.tags?.length) {
            existing.ontology = entry.tags.filter((t) => t.includes(":"));
          }
          continue;
        }
        const licUrl = LICENSE_URLS[entry.spdx] ?? "";
        const icon: CatalogIcon = {
          id: entry.id,
          title: entry.title,
          source: SOURCE_LABELS[entry.source] ?? entry.source,
          sourceKey: entry.source,
          source_url: "https://github.com/jameshyojaelee/FigSmith",
          author: entry.author || SOURCE_LABELS[entry.source] || entry.source,
          spdx: entry.spdx,
          zero_attribution_eligible: entry.zero_attribution_eligible,
          normalization_tier: entry.tier,
          sha256_norm: "0".repeat(64),
          bytes: INLINE_SVGS.get(entry.id)?.length ?? 0,
          viewBox: entry.viewbox ?? [128, 128],
          ports: entry.anchor_ports ?? [],
          category: entry.category ?? null,
          ontology: (entry.tags ?? []).filter((t) => t.includes(":")),
          aliases: mergedAliases,
          publicTags: pubTags,
          modifications_history: entry.modifications_history ?? [],
          notice: licUrl ? `${entry.spdx} (${licUrl})` : entry.spdx,
          hasLocalSvgFile: false,
          featuredHero: Boolean(entry.has_inline_svg),
        };
        CATALOG.push(icon);
        BY_ID.set(icon.id, icon);
      }
      hydratedWebCatalog = true;
      notifyCatalog();
      return CATALOG.length;
    } catch {
      return CATALOG.length;
    }
  })();
  return hydratePromise;
}

/** NFC, ASCII lowercase, punctuation/whitespace collapsed to one space, trimmed. */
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
    INDEX = CATALOG.map((icon) => ({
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

export const PINNED_EMPTY_QUERY_TITLES: readonly string[] = [
  "Mitochondria",
  "Antigen presenting cell",
  "antibody 1",
  "CRISPR Cas9",
  "DNA",
  "Neuron",
  "Virus",
  "Bacteria Swimming",
  "Mouse",
  "Receptor Protein",
  "plasmid 3",
  "histone complex",
  "B cell",
  "Dendritic cell",
  "Phospholipid",
  "Erlenmeyer Flask (Filled)",
  "6 well plate",
  "Microscope",
  "Syringe",
  "Test Tube",
  "flow cytometer cell sorter",
];

const CHEM_OR_CODE_CATEGORIES = new Set([
  "Amino-Acids",
  "compound",
  "Chemo-_and_Bioinformatics",
  "Bioinformatics",
  "Computer_hardware",
]);

function isChemOrCodeEntry(icon: CatalogIcon): boolean {
  if (icon.category && CHEM_OR_CODE_CATEGORIES.has(icon.category)) return true;
  const t = icon.title.trim();
  if (/\b(chem|noh|backbone)\b/i.test(t)) return true;
  if (/^[0-9']+-/.test(t)) return true;
  return false;
}

const cmpById = (a: CatalogIcon, b: CatalogIcon) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

function matchesCategory(icon: CatalogIcon, category: IconCategoryId): boolean {
  if (category === "all" || category === "featured") return true;
  return facetsForIcon(icon).includes(category);
}

function buildFeaturedList(pool: CatalogIcon[]): CatalogIcon[] {
  const sorted = [...pool].sort(cmpById);
  const pinned: CatalogIcon[] = [];
  const pinnedIds = new Set<string>();
  for (const pinnedTitle of PINNED_EMPTY_QUERY_TITLES) {
    const target = pinnedTitle.trim().toLowerCase();
    const match = sorted.find((icon) => !pinnedIds.has(icon.id) && icon.title.trim().toLowerCase() === target);
    if (match) {
      pinned.push(match);
      pinnedIds.add(match.id);
    }
  }
  // Include all curated featuredHero icons (e.g. 60 inline heroes in core-web-catalog.json), then diverse fill
  const TARGET_FEATURED = 60;
  const heroPool = sorted.filter((icon) => !pinnedIds.has(icon.id) && icon.featuredHero);
  for (const icon of heroPool) {
    if (pinned.length >= TARGET_FEATURED) break;
    pinned.push(icon);
    pinnedIds.add(icon.id);
  }
  const remaining = sorted.filter((icon) => !pinnedIds.has(icon.id) && !isChemOrCodeEntry(icon));
  const diverse: CatalogIcon[] = [];
  const perFacet = new Map<IconCategoryId, number>();
  for (const icon of remaining) {
    if (pinned.length + diverse.length >= TARGET_FEATURED) break;
    const facets = facetsForIcon(icon);
    const primary = facets[0];
    if (!primary) continue;
    const count = perFacet.get(primary) ?? 0;
    if (count < 6) {
      diverse.push(icon);
      perFacet.set(primary, count + 1);
    }
  }
  return [...pinned, ...diverse];
}

export function searchIconsWithTotal(
  query: string,
  opts: { zeroOnly: boolean; limit?: number; category?: IconCategoryId; excludeFailed?: boolean },
): { items: ScoredIcon[]; total: number } {
  const q = normalizeQuery(query);
  const rawCategory: IconCategoryId = opts.category ?? "all";
  // Typing from Featured searches All; preserve explicit biology filters.
  const effectiveCategory: IconCategoryId = q && rawCategory === "featured" ? "all" : rawCategory;
  const limit = opts.limit ?? Number.POSITIVE_INFINITY;

  const pool = index().filter((x) => {
    if (opts.zeroOnly && !(x.icon.zero_attribution_eligible && ZERO_ATTRIBUTION.has(x.icon.spdx))) return false;
    if (opts.excludeFailed && FAILED_IDS.has(x.icon.id)) return false;
    if (!matchesCategory(x.icon, effectiveCategory)) return false;
    return true;
  });

  if (!q) {
    if (effectiveCategory === "featured") {
      const featured = buildFeaturedList(pool.map((x) => x.icon));
      return {
        total: featured.length,
        items: featured.slice(0, limit).map((icon) => ({ icon, tier: 9, score: 0 })),
      };
    }

    // Deterministic ordering independent of SVG decode state ("Keep decode completion out of ranking").
    const allSorted = pool.map((x) => x.icon).sort(cmpById);
    const pinned: CatalogIcon[] = [];
    const pinnedIds = new Set<string>();
    for (const pinnedTitle of PINNED_EMPTY_QUERY_TITLES) {
      const target = pinnedTitle.trim().toLowerCase();
      const match = allSorted.find((icon) => !pinnedIds.has(icon.id) && icon.title.trim().toLowerCase() === target);
      if (match) {
        pinned.push(match);
        pinnedIds.add(match.id);
      }
    }
    const remaining = allSorted.filter((icon) => !pinnedIds.has(icon.id));
    const illustrations = remaining.filter((icon) => !isChemOrCodeEntry(icon));
    const chemOrCode = remaining.filter((icon) => isChemOrCodeEntry(icon));

    const ordered = [...pinned, ...illustrations, ...chemOrCode];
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
 * Merge local-only and WASM pack hits by stable ID:
 * - Prefer pack rank for IDs returned by the pack engine
 * - Append local-only matches in local rank order
 * - Break ties deterministically by ID
 * - Apply zeroOnly, category, and failed-ID filtering BEFORE counting
 */
export function mergeLocalAndWasmHits(
  localItems: readonly CatalogIcon[],
  wasmHits: readonly Hit[] | null,
  opts: { zeroOnly: boolean; category: IconCategoryId; query: string; excludeFailed?: boolean },
): CatalogIcon[] {
  const effectiveCategory: IconCategoryId = opts.query.trim() && opts.category === "featured" ? "all" : opts.category;
  const eligible = (icon: CatalogIcon): boolean => {
    if (opts.zeroOnly && !(icon.zero_attribution_eligible && ZERO_ATTRIBUTION.has(icon.spdx))) return false;
    if (opts.excludeFailed && FAILED_IDS.has(icon.id)) return false;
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

/** Live item counts per visual biology category (after zeroOnly & failed exclusion). */
export function computeCategoryCounts(zeroOnly: boolean, excludeFailed = false): Record<IconCategoryId, number> {
  const counts = Object.fromEntries(ICON_CATEGORIES.map((c) => [c.id, 0])) as Record<IconCategoryId, number>;
  const eligible: CatalogIcon[] = [];
  for (const icon of CATALOG) {
    if (zeroOnly && !(icon.zero_attribution_eligible && ZERO_ATTRIBUTION.has(icon.spdx))) continue;
    if (excludeFailed && FAILED_IDS.has(icon.id)) continue;
    eligible.push(icon);
    counts.all++;
    for (const facet of facetsForIcon(icon)) {
      counts[facet]++;
    }
  }
  counts.featured = buildFeaturedList(eligible).length;
  return counts;
}

export function searchIcons(query: string, opts: { zeroOnly: boolean; limit?: number; category?: IconCategoryId }): ScoredIcon[] {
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

/** Credit ledger record copied from vetted catalog fields (§4). */
export function creditFor(id: string): Credit | undefined {
  const i = BY_ID.get(id);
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
    sha256_raw: i.sha256_norm,
    sha256_norm: i.sha256_norm,
    sha256_verbatim: i.sha256_norm,
    modifications_history: [...i.modifications_history],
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

/** Find the first catalog icon whose title matches any pattern (templates). */
export function findIcon(...patterns: RegExp[]): CatalogIcon | undefined {
  for (const re of patterns) {
    const hit = CATALOG.find((i) => re.test(i.title));
    if (hit) return hit;
  }
  return undefined;
}

if (typeof window !== "undefined") {
  void hydrateWebCatalog();
}
