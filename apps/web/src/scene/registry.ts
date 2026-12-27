// Immutable V1 journal and palette registries (docs/SCENE_SCHEMA_V1.md §2).
// Product defaults derived from the Phase-0 matrix, not assertions of current journal acceptance.
import type { Artboard, Hex, JournalSpec, Palette, Preset, Theme } from "./types";

type Row = Partial<JournalSpec> & Pick<JournalSpec, "id" | "widthMm" | "maxHeightMm" | "safeHeightMm" | "minFontPt" | "bodyPt" | "labelPt" | "labelCase">;

const BASE = { targetPx: null, minDpi: 300, targetDpi: 600, maxDpi: null, maxBytes: null } as const;
const row = (r: Row): JournalSpec => ({ ...BASE, ...r });

const nature = (id: Preset, w: number) => row({ id, widthMm: w, maxHeightMm: 247, safeHeightMm: 170, minFontPt: 5, bodyPt: 7, labelPt: 8, labelCase: "lower" });
const science = (id: Preset, w: number) => row({ id, widthMm: w, maxHeightMm: 225, safeHeightMm: 220, minFontPt: 5, bodyPt: 7, labelPt: 9, labelCase: "upper" });
const cell = (id: Preset, w: number) => row({ id, widthMm: w, maxHeightMm: 234, safeHeightMm: 200, minFontPt: 6, bodyPt: 7, labelPt: 12, labelCase: "upper" });

export const JOURNAL_SPECS: Record<Preset, JournalSpec> = {
  "nature-1col": nature("nature-1col", 89),
  "nature-2col": nature("nature-2col", 183),
  "science-1col": science("science-1col", 57),
  "science-compact-1col": science("science-compact-1col", 55),
  "science-2col": science("science-2col", 121),
  "science-3col": science("science-3col", 184),
  "cell-1col": cell("cell-1col", 85),
  "cell-2col": cell("cell-2col", 174),
  "cell-graphical-abstract": row({ id: "cell-graphical-abstract", widthMm: 101.6, maxHeightMm: 101.6, safeHeightMm: 101.6, minFontPt: 6, bodyPt: 7, labelPt: 12, labelCase: "upper", targetPx: [1200, 1200], targetDpi: 300 }),
  "elsevier-graphical-abstract": row({ id: "elsevier-graphical-abstract", widthMm: 112.437, maxHeightMm: 44.958, safeHeightMm: 44.958, minFontPt: 6, bodyPt: 7, labelPt: 10, labelCase: "upper", targetPx: [1328, 531], targetDpi: 300 }),
  pnas: row({ id: "pnas", widthMm: 178, maxHeightMm: 225, safeHeightMm: 225, minFontPt: 6, bodyPt: 8, labelPt: 10, labelCase: "upper" }),
  elife: row({ id: "elife", widthMm: 180, maxHeightMm: 200, safeHeightMm: 200, minFontPt: 6, bodyPt: 7, labelPt: 10, labelCase: "upper" }),
  "plos-pace": row({ id: "plos-pace", widthMm: 132.1, maxHeightMm: 222.3, safeHeightMm: 222.3, minFontPt: 8, bodyPt: 10, labelPt: 10, labelCase: "upper", minDpi: 300, targetDpi: 600, maxDpi: 600, maxBytes: 10000000 }),
  "nih-r01": row({ id: "nih-r01", widthMm: 190.5, maxHeightMm: 254, safeHeightMm: 254, minFontPt: 6, bodyPt: 9, labelPt: 10, labelCase: "upper", targetDpi: 300 }),
  biorxiv: row({ id: "biorxiv", widthMm: 180, maxHeightMm: 230, safeHeightMm: 230, minFontPt: 6, bodyPt: 7, labelPt: 9, labelCase: "lower" }),
  "poster-48x36": row({ id: "poster-48x36", widthMm: 1219.2, maxHeightMm: 914.4, safeHeightMm: 914.4, minFontPt: 18, bodyPt: 30, labelPt: 36, labelCase: "upper", minDpi: 150, targetDpi: 300, maxDpi: 300 }),
  "card-16x10": row({ id: "card-16x10", widthMm: 180, maxHeightMm: 112.5, safeHeightMm: 112.5, minFontPt: 8, bodyPt: 12, labelPt: 18, labelCase: "upper", minDpi: 150, targetDpi: 254 }),
  "card-4x5": row({ id: "card-4x5", widthMm: 120, maxHeightMm: 150, safeHeightMm: 150, minFontPt: 8, bodyPt: 12, labelPt: 18, labelCase: "upper", minDpi: 150, targetDpi: 254 }),
};

/** Byte-order list of preset IDs (list_journal_presets). */
export const PRESET_IDS = (Object.keys(JOURNAL_SPECS) as Preset[]).slice().sort();

export const PRESET_LABEL: Record<Preset, string> = {
  "nature-1col": "Nature · 1 column (89 mm)",
  "nature-2col": "Nature · 2 column (183 mm)",
  "science-1col": "Science · 1 column (57 mm)",
  "science-compact-1col": "Science · compact (55 mm)",
  "science-2col": "Science · 2 column (121 mm)",
  "science-3col": "Science · 3 column (184 mm)",
  "cell-1col": "Cell · 1 column (85 mm)",
  "cell-2col": "Cell · 2 column (174 mm)",
  "cell-graphical-abstract": "Cell · graphical abstract (1200×1200 px)",
  "elsevier-graphical-abstract": "Elsevier · graphical abstract (1328×531 px)",
  pnas: "PNAS · 2 column (178 mm)",
  elife: "eLife · 2 column (180 mm)",
  "plos-pace": "PLOS · PACE text column (132.1 mm)",
  "nih-r01": "NIH R01 · full width (190.5 mm)",
  biorxiv: "bioRxiv · 2 column (180 mm)",
  "poster-48x36": "Poster · 48×36 in",
  "card-16x10": "Card · 16:10 (180×112.5 mm)",
  "card-4x5": "Card · 4:5 (120×150 mm)",
};

/** Presets exposed in the Plate mode millimeter grid picker (task: Nature/Science/Cell/PNAS/eLife/PLOS/NIH/bioRxiv). */
export const PLATE_PRESETS: Preset[] = [
  "nature-2col", "nature-1col", "science-3col", "science-2col", "science-1col", "science-compact-1col",
  "cell-2col", "cell-1col", "pnas", "elife", "plos-pace", "nih-r01", "biorxiv",
];

export const PALETTES: Record<Palette, { slots: [Hex, Hex, Hex, Hex, Hex, Hex]; stroke: Hex }> = {
  editorial: { slots: ["#47A3B8", "#5B8CD6", "#E06A65", "#E89C52", "#5EB386", "#8B7ACC"], stroke: "#233044" },
  classic: { slots: ["#67B7D1", "#87CFA4", "#E98B89", "#F2BE68", "#A694D6", "#D778A1"], stroke: "#233044" },
  "nature-pastel": { slots: ["#6BA3BE", "#E58E73", "#88B992", "#9A8CC4", "#E6C27A", "#D48CA4"], stroke: "#233044" },
  "cell-vibrant": { slots: ["#0077BB", "#EE7733", "#009988", "#CC3311", "#663399", "#33BBEE"], stroke: "#172033" },
  "okabe-ito": { slots: ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00"], stroke: "#111827" },
  monochrome: { slots: ["#475569", "#64748B", "#94A3B8", "#CBD5E1", "#334155", "#E2E8F0"], stroke: "#111827" },
  "dark-presentation": { slots: ["#60C1D6", "#78AAF0", "#F0827D", "#F4B06A", "#73CB9D", "#A899E6"], stroke: "#E2E8F0" },
};

export const PALETTE_LABEL: Record<Palette, string> = {
  editorial: "FigSmith Editorial",
  classic: "Classic",
  "nature-pastel": "Nature Pastel",
  "cell-vibrant": "Cell Vibrant",
  "okabe-ito": "Okabe-Ito CVD",
  monochrome: "Monochrome Slate",
  "dark-presentation": "Dark Presentation",
};

export function themeFor(id: Palette): Theme {
  const p = PALETTES[id];
  return { paletteId: id, slots: [...p.slots] as Theme["slots"], stroke: p.stroke };
}

export function artboardFor(preset: Preset, heightMm?: number, background: Artboard["backgroundHex"] = "#FFFFFF"): Artboard {
  const spec = JOURNAL_SPECS[preset];
  const fixed = spec.targetPx !== null || preset === "poster-48x36" || preset === "card-16x10" || preset === "card-4x5";
  const h = fixed ? spec.maxHeightMm : Math.min(heightMm ?? Math.round(spec.widthMm * 0.74), spec.maxHeightMm);
  return { unit: "mm", widthMm: spec.widthMm, heightMm: h, bleedMm: 0, backgroundHex: background };
}

export const PT_TO_MM = 25.4 / 72;
export const CSS_PX_PER_MM = 96 / 25.4;
