// Bundled Day-1 core icon catalog (280 instant icons) + automatic hydration of all
// 900 hero icons from `public/packs/core-web-catalog.json` (backed by `pack-core-hero.fspack`
// in the pure-Rust WASM worker). Same ranking as `search_icons` MCP tool (§7).
import { useSyncExternalStore } from "react";
import raw from "./catalog.json";
import type { Credit, Hit, License, Tier } from "../scene/types";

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
  modifications_history: string[];
  notice: string;
  hasLocalSvgFile?: boolean;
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
  svgs: Record<string, string>;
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

const BASE_ITEMS: CatalogIcon[] = (raw as unknown as { items: CatalogIcon[] }).items.map((item) => ({
  ...item,
  hasLocalSvgFile: true,
}));

export const CATALOG: CatalogIcon[] = [...BASE_ITEMS];
const BY_ID = new Map<string, CatalogIcon>(CATALOG.map((i) => [i.id, i]));
const INLINE_SVGS = new Map<string, string>();
const DATA_URL_CACHE = new Map<string, string>();

let catalogVersion = 0;
let hydratedWebCatalog = false;
const listeners = new Set<() => void>();

function notifyCatalog() {
  catalogVersion++;
  INDEX = null;
  listeners.forEach((l) => l());
}

export function useCatalogVersion(): number {
  return useSyncExternalStore(
    (fn) => {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    () => catalogVersion,
  );
}

export function isFullCatalogHydrated(): boolean {
  return hydratedWebCatalog;
}

export function inlineIconSvg(id: string): string | undefined {
  return INLINE_SVGS.get(id);
}

export function registerInlineIconSvg(id: string, svg: string): void {
  INLINE_SVGS.set(id, svg);
  DATA_URL_CACHE.delete(id);
  notifyCatalog();
}

/** Register an imported user SVG (Illustrator/Artcraft/Inkscape) for lookup, rendering, credits, and export. */
export function registerCustomSvgIcon(icon: CatalogIcon, sanitizedSvg: string): void {
  BY_ID.set(icon.id, icon);
  INLINE_SVGS.set(icon.id, sanitizedSvg);
  DATA_URL_CACHE.delete(icon.id);
  notifyCatalog();
}

export const ZERO_ATTRIBUTION = new Set<License>(["CC0-1.0", "PDM-1.0", "US-Gov-PD"]);

export function iconById(id: string): CatalogIcon | undefined {
  return BY_ID.get(id);
}

export function iconUrl(id: string): string {
  const inline = INLINE_SVGS.get(id);
  if (inline) {
    let url = DATA_URL_CACHE.get(id);
    if (!url) {
      url = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(inline)}`;
      DATA_URL_CACHE.set(id, url);
    }
    return url;
  }
  const icon = BY_ID.get(id);
  if (icon && icon.hasLocalSvgFile === false) {
    // Clean minimal vector placeholder until on-demand WASM decode populates INLINE_SVGS
    return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"><rect x="14" y="14" width="100" height="100" rx="18" fill="#E2E8F0" stroke="#64748B" stroke-width="4"/><text x="64" y="72" text-anchor="middle" font-family="sans-serif" font-size="24" font-weight="700" fill="#334155">${(icon.title || icon.id).slice(0, 3).toUpperCase().replace(/[<>&]/g, "")}</text></svg>`,
    )}`;
  }
  return `${import.meta.env?.BASE_URL ?? "./"}icons/${id}.svg`;
}

/** Merge all 900 hero icons from `public/packs/core-web-catalog.json` once in browser. */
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
        const mergedAliases = [
          ...new Set([
            ...(existing?.aliases ?? []),
            ...(entry.tags ?? []),
            ...(entry.hidden_search_aliases ?? []),
          ]),
        ];
        if (existing) {
          existing.aliases = mergedAliases;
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
          modifications_history: entry.modifications_history ?? [],
          notice: licUrl ? `${entry.spdx} (${licUrl})` : entry.spdx,
          hasLocalSvgFile: false,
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

const PINNED_EMPTY_QUERY_TITLES: readonly string[] = [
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

export function hasRealSvg(icon: CatalogIcon): boolean {
  return Boolean(icon.hasLocalSvgFile || INLINE_SVGS.has(icon.id));
}

function isChemOrCodeEntry(icon: CatalogIcon): boolean {
  if (icon.category && CHEM_OR_CODE_CATEGORIES.has(icon.category)) return true;
  const t = icon.title.trim();
  if (/\b(chem|noh|backbone)\b/i.test(t)) return true;
  if (/^[0-9']+-/.test(t)) return true;
  return false;
}

const cmpById = (a: CatalogIcon, b: CatalogIcon) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);

export function searchIconsWithTotal(
  query: string,
  opts: { zeroOnly: boolean; limit: number },
): { items: ScoredIcon[]; total: number } {
  const q = normalizeQuery(query);
  const pool = index().filter(
    (x) => !opts.zeroOnly || (x.icon.zero_attribution_eligible && ZERO_ATTRIBUTION.has(x.icon.spdx)),
  );
  if (!q) {
    const realIcons = pool.map((x) => x.icon).filter(hasRealSvg).sort(cmpById);
    const placeholders = pool.map((x) => x.icon).filter((icon) => !hasRealSvg(icon)).sort(cmpById);

    const pinned: CatalogIcon[] = [];
    const pinnedIds = new Set<string>();
    for (const pinnedTitle of PINNED_EMPTY_QUERY_TITLES) {
      const target = pinnedTitle.trim().toLowerCase();
      const match = realIcons.find((icon) => !pinnedIds.has(icon.id) && icon.title.trim().toLowerCase() === target);
      if (match) {
        pinned.push(match);
        pinnedIds.add(match.id);
      }
    }

    const remainingReal = realIcons.filter((icon) => !pinnedIds.has(icon.id));
    const illustrations = remainingReal.filter((icon) => !isChemOrCodeEntry(icon));
    const chemOrCode = remainingReal.filter((icon) => isChemOrCodeEntry(icon));

    const ordered = [...pinned, ...illustrations, ...chemOrCode, ...placeholders];
    return {
      total: ordered.length,
      items: ordered.slice(0, opts.limit).map((icon) => ({ icon, tier: 9, score: 0 })),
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
  return { total: out.length, items: out.slice(0, opts.limit) };
}

export function searchIcons(query: string, opts: { zeroOnly: boolean; limit: number }): ScoredIcon[] {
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
