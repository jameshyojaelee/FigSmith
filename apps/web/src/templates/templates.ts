// Six museum-grade, live-editable publication showcase figures (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §4)
// + 95 curated starter `.figsmith` templates (including 40 V3 editorial figures, 4 Motion Studio abstracts & 3 V4 CNS fusion plates)
// loaded from `public/templates/index.json`.
// Every showcase uses ONLY verified shaded Servier Medical Art & NIH NIAID BioArt (`style: "original"`),
// upgraded 3D parametric primitives, crisp vector data plots, explicit "Synthetic" tags, and 0 Reviewer #2 errors.
import { hexToOklab, oklabToHex } from "../color/color";
import { creditFor, iconById, type CatalogIcon } from "../catalog/catalog";
import { mm3, parseStrict } from "../scene/canonical";
import {
  emptyDoc,
  insertEdits,
  makeConnector,
  makeDna,
  makeIcon,
  makeMembrane,
  makePanel,
  makePlate,
  makeShape,
  makeText,
} from "../scene/factory";
import { JOURNAL_SPECS } from "../scene/registry";
import { applyEdits } from "../scene/store";
import type {
  ConnectorKind,
  ConnectorNode,
  Credit,
  Edit,
  FigSmithDocV1,
  Hex,
  Id,
  PlateFormat,
  Point,
  Preset,
  Run,
  SceneNode,
  ShapeNode,
  Spine,
  StrokeDash,
  Well,
} from "../scene/types";
import { validateDoc } from "../scene/validate";
import { SHOWCASE_CREDITS } from "./showcaseCredits";

export type StudioMode = "plate" | "pathway" | "workflow";

export type TemplateInfo = {
  id: string;
  title: string;
  mode: StudioMode;
  preset: Preset;
  blurb: string;
  build: () => FigSmithDocV1;
};

export type ShowcaseStarter = {
  id: string;
  title: string;
  subtitle: string;
  preset: Preset;
  presetLabel: string;
  sizeLabel: string;
  mode: StudioMode;
  build: () => FigSmithDocV1;
};

export type CuratedTemplateEntry = {
  id?: string;
  documentId: string;
  file: string;
  title: string;
  mode: "manuscript-plate" | "pathway" | "plate" | "workflow" | "workflow-abstract";
  journalPreset: string;
  preset?: string;
  category?: string;
  featured?: boolean;
  style?: "studio" | "editorial";
  hasMotion?: boolean;
  nodeCount: number;
  iconCount: number;
  uniqueCredits: number;
  linkedApps: string[];
  hasCcBy3Warning: boolean;
  zeroAttributionEligible: boolean;
  bytes: number;
  sha256: string;
};

export type CuratedTemplatesIndex = {
  schemaVersion: string;
  totalTemplates: number;
  zeroAttributionTemplateCount: number;
  byMode: Record<string, number>;
  templates: CuratedTemplateEntry[];
};

export const CURATED_TEMPLATE_MODES = [
  "manuscript-plate",
  "pathway",
  "plate",
  "workflow",
  "workflow-abstract",
] as const;

const CURATED_TEMPLATE_MODE_SET = new Set<string>(CURATED_TEMPLATE_MODES);

export type CuratedTemplateFilter = {
  query?: string;
  mode?: StudioMode | CuratedTemplateEntry["mode"] | "all";
  category?: string | "all";
  style?: "all" | "studio" | "editorial";
  motionOnly?: boolean;
  zeroAttributionOnly?: boolean;
  featuredOnly?: boolean;
};

export function curatedModeToStudioMode(m: CuratedTemplateEntry["mode"]): StudioMode {
  if (m === "manuscript-plate" || m === "plate") return "plate";
  if (m === "pathway") return "pathway";
  return "workflow";
}

export function isCuratedTemplateEntry(value: unknown): value is CuratedTemplateEntry {
  if (!value || typeof value !== "object") return false;
  const v = value as Record<string, unknown>;
  if (typeof v.documentId !== "string" || !v.documentId.trim()) return false;
  if (typeof v.file !== "string" || !v.file.trim()) return false;
  if (typeof v.title !== "string" || !v.title.trim()) return false;
  if (typeof v.mode !== "string" || !CURATED_TEMPLATE_MODE_SET.has(v.mode)) return false;
  if (typeof v.journalPreset !== "string" || !v.journalPreset.trim()) return false;
  if (typeof v.nodeCount !== "number" || !Number.isFinite(v.nodeCount) || v.nodeCount < 0) return false;
  if (typeof v.iconCount !== "number" || !Number.isFinite(v.iconCount) || v.iconCount < 0) return false;
  if (typeof v.uniqueCredits !== "number" || !Number.isFinite(v.uniqueCredits) || v.uniqueCredits < 0) return false;
  if (!Array.isArray(v.linkedApps) || !v.linkedApps.every((a) => typeof a === "string")) return false;
  if (typeof v.hasCcBy3Warning !== "boolean") return false;
  if (typeof v.zeroAttributionEligible !== "boolean") return false;
  if (typeof v.bytes !== "number" || !Number.isFinite(v.bytes) || v.bytes <= 0) return false;
  if (typeof v.sha256 !== "string" || !/^[0-9a-f]{64}$/i.test(v.sha256)) return false;
  if (v.id !== undefined && typeof v.id !== "string") return false;
  if (v.preset !== undefined && typeof v.preset !== "string") return false;
  if (v.category !== undefined && typeof v.category !== "string") return false;
  if (v.featured !== undefined && typeof v.featured !== "boolean") return false;
  if (v.style !== undefined && v.style !== "studio" && v.style !== "editorial") return false;
  if (v.hasMotion !== undefined && typeof v.hasMotion !== "boolean") return false;
  return true;
}

/** Strictly parse and validate a `public/templates/index.json` payload (95 curated templates). */
export function parseCuratedTemplatesIndex(raw: unknown): CuratedTemplatesIndex {
  if (!raw || typeof raw !== "object") {
    throw new Error("Invalid curated templates index: expected JSON object");
  }
  const obj = raw as Record<string, unknown>;
  if (typeof obj.schemaVersion !== "string" || !obj.schemaVersion.trim()) {
    throw new Error("Invalid curated templates index: missing schemaVersion");
  }
  if (!Array.isArray(obj.templates)) {
    throw new Error("Invalid curated templates index: templates must be an array");
  }
  const templates: CuratedTemplateEntry[] = [];
  for (let i = 0; i < obj.templates.length; i++) {
    const entry = obj.templates[i];
    if (!isCuratedTemplateEntry(entry)) {
      const docId =
        entry && typeof entry === "object" && "documentId" in entry
          ? String((entry as { documentId?: unknown }).documentId)
          : `index#${i}`;
      throw new Error(`Invalid CuratedTemplateEntry at index ${i} (${docId})`);
    }
    templates.push(entry);
  }
  const totalTemplates =
    typeof obj.totalTemplates === "number" && Number.isFinite(obj.totalTemplates)
      ? obj.totalTemplates
      : templates.length;
  if (totalTemplates !== templates.length) {
    throw new Error(
      `Curated templates index totalTemplates (${totalTemplates}) does not match templates.length (${templates.length})`,
    );
  }
  const zeroAttributionTemplateCount =
    typeof obj.zeroAttributionTemplateCount === "number" && Number.isFinite(obj.zeroAttributionTemplateCount)
      ? obj.zeroAttributionTemplateCount
      : templates.filter((t) => t.zeroAttributionEligible).length;
  const byMode: Record<string, number> =
    obj.byMode && typeof obj.byMode === "object" ? { ...(obj.byMode as Record<string, number>) } : {};

  return {
    schemaVersion: obj.schemaVersion,
    totalTemplates,
    zeroAttributionTemplateCount,
    byMode,
    templates,
  };
}

/** Filter curated templates cleanly by search text, mode, category (`v3_figures`, etc.), style, motion, or zero-attribution. */
export function filterCuratedTemplates(
  templates: readonly CuratedTemplateEntry[],
  filter: CuratedTemplateFilter = {},
): CuratedTemplateEntry[] {
  const q = (filter.query ?? "").trim().toLowerCase();
  const mode = filter.mode && filter.mode !== "all" ? filter.mode : null;
  const category = filter.category && filter.category !== "all" ? filter.category : null;
  const style = filter.style && filter.style !== "all" ? filter.style : null;

  return templates.filter((t) => {
    if (filter.motionOnly && !t.hasMotion) return false;
    if (filter.zeroAttributionOnly && !t.zeroAttributionEligible) return false;
    if (filter.featuredOnly && !t.featured) return false;
    if (category !== null && (t.category ?? "") !== category) return false;
    if (style !== null) {
      const effectiveStyle = t.style ?? (t.file.includes("editorial_v2") || t.category === "v3_figures" ? "editorial" : "studio");
      if (effectiveStyle !== style) return false;
    }
    if (mode !== null) {
      if (t.mode !== mode && curatedModeToStudioMode(t.mode) !== mode) return false;
    }
    if (q) {
      const hay = `${t.title} ${t.documentId} ${t.journalPreset} ${t.category ?? ""} ${t.mode}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

let curatedIndexPromise: Promise<CuratedTemplatesIndex | null> | null = null;
export function loadCuratedTemplatesIndex(): Promise<CuratedTemplatesIndex | null> {
  if (curatedIndexPromise) return curatedIndexPromise;
  if (typeof window === "undefined" || typeof fetch === "undefined") {
    curatedIndexPromise = Promise.resolve(null);
    return curatedIndexPromise;
  }
  curatedIndexPromise = (async () => {
    try {
      const base = import.meta.env?.BASE_URL ?? "./";
      const resp = await fetch(`${base}templates/index.json`);
      if (!resp.ok) return null;
      return parseCuratedTemplatesIndex(await resp.json());
    } catch {
      return null;
    }
  })();
  return curatedIndexPromise;
}

export async function fetchCuratedTemplateDoc(entry: CuratedTemplateEntry): Promise<FigSmithDocV1> {
  const base = import.meta.env?.BASE_URL ?? "./";
  const resp = await fetch(`${base}templates/${entry.file}`);
  if (!resp.ok) throw new Error(`Failed to fetch template ${entry.file}: HTTP ${resp.status}`);
  const text = await resp.text();
  return validateDoc(parseStrict(text));
}

/** Resolve credit from live catalog first, falling back to verified bundled showcase metadata. */
export function resolveShowcaseCredit(id: Id): Credit | undefined {
  const live = creditFor(id);
  if (live && live.modifications_history.length > 0 && !/^0+$/.test(live.sha256_norm)) return live;
  return SHOWCASE_CREDITS[id] ?? live;
}

function resolveShowcaseCatalogIcon(iconId: string): CatalogIcon | null {
  const live = iconById(iconId);
  const c = SHOWCASE_CREDITS[iconId];
  if (live) {
    if (c && /^0+$/.test(live.sha256_norm)) {
      return { ...live, sha256_norm: c.sha256_norm };
    }
    return live;
  }
  if (!c) return null;
  return {
    id: c.id,
    title: c.title,
    source: c.source,
    sourceKey: c.id.startsWith("niaid_") ? "niaid_bioart" : "bioicons_servier",
    source_url: c.source_url,
    author: c.author,
    spdx: c.spdx,
    zero_attribution_eligible: c.zero_attribution_eligible,
    normalization_tier: c.normalization_tier,
    sha256_norm: c.sha256_norm,
    bytes: 0,
    viewBox: c.viewBox,
    ports: c.ports,
    category: null,
    ontology: c.tags,
    aliases: [],
    publicTags: [],
    modifications_history: c.modifications_history,
    notice: c.notice,
  };
}

const INK = "#233044";
const MUTED = "#475569";

const R = (text: string, o: Partial<Run> = {}): Run => ({
  text,
  bold: false,
  italic: false,
  baseline: "normal",
  ink: INK,
  ...o,
});

class Builder {
  doc: FigSmithDocV1;
  constructor(doc: FigSmithDocV1) {
    this.doc = doc;
  }
  apply(edits: Edit[]) {
    this.doc = applyEdits(this.doc, edits, resolveShowcaseCredit);
  }
  add<T extends SceneNode>(node: T, parent: Id | null = null): T {
    this.apply(insertEdits(this.doc, node, parent));
    return node;
  }
  icon(
    iconId: string,
    origin: Point,
    widthMm: number,
    parent: Id | null = null,
    opts?: { rotationDeg?: number; flipX?: boolean; flipY?: boolean; shadow?: boolean; name?: string },
  ) {
    const icon = resolveShowcaseCatalogIcon(iconId);
    if (!icon) return null;
    const node = makeIcon(this.doc, icon, origin, widthMm);
    node.style = "original";
    if (opts?.rotationDeg) node.rotationDeg = mm3(opts.rotationDeg);
    if (opts?.flipX) node.flipX = true;
    if (opts?.flipY) node.flipY = true;
    if (opts?.shadow) node.shadow = true;
    if (opts?.name) node.name = opts.name;
    return this.add(node, parent);
  }
  text(
    origin: Point,
    runs: Run[] | string,
    parent: Id | null = null,
    fontPt?: number,
    align: "left" | "center" | "right" = "left",
    opts?: { rotationDeg?: number; name?: string },
  ) {
    const node = makeText(this.doc, [mm3(origin[0]), mm3(origin[1])], typeof runs === "string" ? [R(runs)] : runs, fontPt, align);
    if (opts?.rotationDeg) node.rotationDeg = mm3(opts.rotationDeg);
    if (opts?.name) node.name = opts.name;
    return this.add(node, parent);
  }
  rect(
    x: number,
    y: number,
    w: number,
    h: number,
    opts: {
      fill?: Hex | null;
      stroke?: Hex | null;
      strokePt?: number;
      strokeDash?: StrokeDash;
      radiusMm?: number;
      opacity?: number;
      shadow?: boolean;
      name?: string;
    },
    parent: Id | null = null,
  ): ShapeNode {
    const s = makeShape(this.doc, [mm3(x), mm3(y)], "rect", mm3(w), mm3(h));
    s.fill = opts.fill === undefined ? null : opts.fill;
    s.stroke = opts.stroke === undefined ? null : opts.stroke;
    s.strokePt = opts.strokePt ?? (s.stroke ? 0.6 : 0);
    s.radiusMm = mm3(Math.min(opts.radiusMm ?? 0, w / 2, h / 2));
    if (opts.strokeDash) s.strokeDash = opts.strokeDash;
    if (opts.opacity !== undefined) s.opacity = opts.opacity;
    if (opts.shadow) s.shadow = true;
    if (opts.name) s.name = opts.name;
    return this.add(s, parent);
  }
  ellipse(
    cx: number,
    cy: number,
    rx: number,
    ry: number,
    opts: {
      fill?: Hex | null;
      stroke?: Hex | null;
      strokePt?: number;
      strokeDash?: StrokeDash;
      opacity?: number;
      shadow?: boolean;
      name?: string;
    },
    parent: Id | null = null,
  ): ShapeNode {
    const s = makeShape(this.doc, [mm3(cx - rx), mm3(cy - ry)], "ellipse", mm3(rx * 2), mm3(ry * 2));
    s.fill = opts.fill === undefined ? null : opts.fill;
    s.stroke = opts.stroke === undefined ? null : opts.stroke;
    s.strokePt = opts.strokePt ?? (s.stroke ? 0.6 : 0);
    if (opts.strokeDash) s.strokeDash = opts.strokeDash;
    if (opts.opacity !== undefined) s.opacity = opts.opacity;
    if (opts.shadow) s.shadow = true;
    if (opts.name) s.name = opts.name;
    return this.add(s, parent);
  }
  line(
    x1: number,
    y1: number,
    x2: number,
    y2: number,
    opts: { stroke?: Hex; strokePt?: number; strokeDash?: StrokeDash; opacity?: number; name?: string } = {},
    parent: Id | null = null,
  ): ShapeNode {
    const dx = x2 - x1;
    const dy = y2 - y1;
    let s: ShapeNode;
    if (dx >= 0 && dy >= 0) {
      s = makeShape(this.doc, [mm3(x1), mm3(y1)], "line", mm3(dx), mm3(dy));
    } else {
      const len = Math.max(0.01, Math.hypot(dx, dy));
      let deg = mm3((Math.atan2(dy, dx) * 180) / Math.PI);
      if (deg >= 180) deg -= 360;
      s = makeShape(this.doc, [mm3(x1), mm3(y1)], "line", mm3(len), 0);
      s.rotationDeg = deg;
    }
    s.fill = null;
    s.stroke = opts.stroke ?? INK;
    s.strokePt = opts.strokePt ?? 0.65;
    if (opts.strokeDash) s.strokeDash = opts.strokeDash;
    if (opts.opacity !== undefined) s.opacity = opts.opacity;
    if (opts.name) s.name = opts.name;
    return this.add(s, parent);
  }
  connect(
    fromId: Id,
    fromPort: string,
    toId: Id,
    toPort: string,
    kind: ConnectorKind = "activation",
    route: ConnectorNode["route"] = "curve",
    opts?: { bendMm?: number; badge?: string; strokePt?: number; stroke?: Hex },
    parent: Id | null = null,
  ): ConnectorNode {
    return this.add(
      makeConnector(this.doc, { nodeId: fromId, port: fromPort }, { nodeId: toId, port: toPort }, kind, route, {
        stroke: opts?.stroke ?? INK,
        strokePt: opts?.strokePt ?? 0.7,
        bendMm: opts?.bendMm,
        badge: opts?.badge,
      }),
      parent,
    );
  }
}

/** Deterministic synthetic dose-response plate with explicit missing/overflow wells. */
export function syntheticWells(format: PlateFormat, lowHex: Hex, highHex: Hex): Well[] {
  const cols = format === 96 ? 12 : format === 384 ? 24 : format === 48 ? 8 : format === 24 ? 6 : format === 12 ? 4 : 3;
  const lo = hexToOklab(lowHex), hi = hexToOklab(highHex);
  let seed = 0x5eedb10;
  const rnd = () => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff);
  return Array.from({ length: format }, (_, i) => {
    if (i === 29 && format === 96) return { value: null, status: "missing" as const, fill: null };
    if (i === 70 && format === 96) return { value: null, status: "overflow" as const, fill: null };
    const col = i % cols;
    const v = Math.round(((1 / (1 + Math.exp(-(col - cols / 2) * 0.9))) * 0.9 + rnd() * 0.1) * 1000) / 1000;
    const mix = (a: number, b: number) => a + (b - a) * v;
    return { value: v, status: "ok" as const, fill: oklabToHex([mix(lo[0], hi[0]), mix(lo[1], hi[1]), mix(lo[2], hi[2])]) };
  });
}

/** Shared deterministic 96-well viability table (0..100%) driving both plate maps and dose-response plots. */
type AssayTable = {
  logDoses: (number | null)[]; // cols 0..1 = null (Vehicle 0 µM), cols 2..11 = log10(µM)
  wells: Well[];
  rowValues: (number | null)[][]; // [col][row]
  colMeans: number[];
  ic50Log: number;
  highlightWellIdx: number; // e.g. D7 -> row 3, col 6 -> index 42
};

function buildSyntheticAssayTable(ic50Log: number, lowHex: Hex, highHex: Hex, includeUndetermined: boolean): AssayTable {
  // Cols 1-2: Vehicle (0 µM, off log axis); Cols 3-12: -2.5 to +1.5 log10 µM (0.003..31.6 µM)
  const logDoses: (number | null)[] = [null, null, -2.5, -2.05, -1.6, -1.15, -0.7, -0.25, 0.2, 0.65, 1.1, 1.5];
  const lo = hexToOklab(lowHex), hi = hexToOklab(highHex);
  const colorFor = (pct: number): Hex => {
    const t = Math.max(0, Math.min(1, pct / 100));
    return oklabToHex([lo[0] + (hi[0] - lo[0]) * t, lo[1] + (hi[1] - lo[1]) * t, lo[2] + (hi[2] - lo[2]) * t]);
  };
  let seed = 0x2026f19;
  const rnd = () => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff);

  const rowValues: (number | null)[][] = Array.from({ length: 12 }, () => []);
  const wells: Well[] = [];
  const hill = 1.25;

  for (let r = 0; r < 8; r++) {
    for (let c = 0; c < 12; c++) {
      const idx = r * 12 + c;
      // Explicit missing well (B7 = idx 18) and overflow/undetermined well (G10 = idx 81)
      if (idx === 18) {
        wells.push({ value: null, status: "missing", fill: null });
        rowValues[c].push(null);
        continue;
      }
      if (idx === 81) {
        wells.push({ value: null, status: includeUndetermined ? "undetermined" : "overflow", fill: null });
        rowValues[c].push(null);
        continue;
      }
      const ld = logDoses[c];
      const base = ld === null ? 96.5 : 8 + 89 / (1 + Math.pow(10, (ld - ic50Log) * hill));
      const jitter = (rnd() - 0.5) * 9.5;
      const val = Math.round(Math.max(2, Math.min(100, base + jitter)) * 10) / 10;
      wells.push({ value: val, status: "ok", fill: colorFor(val) });
      rowValues[c].push(val);
    }
  }
  const colMeans = rowValues.map((col) => {
    const ok = col.filter((v): v is number => v !== null);
    return ok.length ? ok.reduce((a, b) => a + b, 0) / ok.length : 0;
  });
  return { logDoses, wells, rowValues, colMeans, ic50Log, highlightWellIdx: 3 * 12 + 6 }; // D7 (row 3, col 6)
}

/** Helper: draw a crisp editable Hill 4PL curve as smoothly connected vector segments. */
function drawHillCurve(
  b: Builder,
  xOfLog: (ld: number) => number,
  yOfPct: (pct: number) => number,
  logMin: number,
  logMax: number,
  ic50Log: number,
  hill: number,
  stroke: Hex,
  strokePt: number,
  parent: Id | null,
) {
  const N = 22;
  let prev: Point | null = null;
  for (let i = 0; i <= N; i++) {
    const ld = logMin + ((logMax - logMin) * i) / N;
    const pct = 8 + 89 / (1 + Math.pow(10, (ld - ic50Log) * hill));
    const cur: Point = [mm3(xOfLog(ld)), mm3(yOfPct(pct))];
    if (prev) b.line(prev[0], prev[1], cur[0], cur[1], { stroke, strokePt }, parent);
    prev = cur;
  }
}

// =========================================================================================
// SHOWCASE 1: CAR-T immune synapse & TCR signaling (Nature 2-col · 183 × 100 mm)
// =========================================================================================
function buildCartSynapse(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("showcase-cart-synapse", "nature-2col", 100, "CAR-T immune synapse & TCR signaling"));

  // Title & synthetic badge
  b.text([5, 8.5], [R("CAR-T immune synapse & TCR signaling", { bold: true })], null, 8.5);
  b.text([178, 8.5], [R("Synthetic schematic", { ink: MUTED })], null, 6, "right");

  // Left 38% (x = 5..69): Cell-cell engagement overview (labels cleanly clear of leader lines!)
  b.rect(5, 13, 63, 82, { fill: "#D3EAF4", opacity: 0.28, radiusMm: 2, name: "Extracellular backdrop" });
  b.text([8, 18], [R("Cell–cell synapse", { bold: true, ink: "#1E5B8A" })], null, 6.5);

  // Upper cell: Tumor cell (S/cancerous_cell_1) — shifted right slightly so labels sit cleanly on left!
  b.icon("bioicons_servier_servier_cancerous_cell_1", [29, 21], 29, null, { shadow: true, name: "Tumor cell" });
  b.text([8, 31], [R("Tumor cell", { bold: true })], null, 7);
  b.text([8, 36], [R("Ag / pMHC", { ink: MUTED })], null, 6);

  // Lower cell: T lymphocyte (S/t_lymphocyte) — touching tumor cell right inside the synapse box!
  b.icon("bioicons_servier_servier_t_lymphocyte", [30, 51.5], 27, null, { shadow: true, name: "CAR-T cell" });
  b.text([8, 66], [R("CAR-T cell", { bold: true })], null, 7);
  b.text([8, 71], [R("Effector", { ink: MUTED })], null, 6);

  // Magnifying contact callout rectangle + two fine dashed leader lines through wide open space
  b.rect(34.5, 46.5, 18, 9, { fill: null, stroke: "#1E5B8A", strokePt: 0.7, strokeDash: "dashed", radiusMm: 1.5, name: "Synapse zoom box" });
  b.line(52.5, 46.5, 74, 15, { stroke: "#64748B", strokePt: 0.55, strokeDash: "dashed", name: "Magnify leader top" });
  b.line(52.5, 55.5, 74, 93, { stroke: "#64748B", strokePt: 0.55, strokeDash: "dashed", name: "Magnify leader bottom" });

  // Right 60% (x = 74..178): Magnified immunological synapse inset
  b.rect(74, 13, 104, 82, { fill: null, stroke: "#94A3B8", strokePt: 0.6, radiusMm: 2, name: "Synapse inset frame" });
  // Soft intracellular T-cell cytoplasm zone below lower bilayer
  b.rect(75, 62, 102, 32, { fill: "#EFE2CA", opacity: 0.42, radiusMm: 1.5, name: "T-cell cytoplasm" });

  // Subtle vertical divider separating CAR-antigen lane vs TCR-pMHC lane
  b.line(126, 15, 126, 61, { stroke: "#CBD5E1", strokePt: 0.55, strokeDash: "dashed", name: "Lane divider" });
  b.text([100, 18], [R("CAR–antigen lane", { bold: true, ink: "#1E5B8A" })], null, 6.5, "center");
  b.text([152, 18], [R("TCR–pMHC lane", { bold: true })], null, 6.5, "center");

  // Upper bowed 3D lipid bilayer (Tumor membrane curving gently downward)
  const upperSpine: Spine = {
    start: [0, 0],
    segments: [{ c1: [31, 4.5], c2: [65, 4.5], end: [96, 0] }],
    closed: false,
  };
  const upperMem = b.add({
    ...makeMembrane(b.doc, [78, 22], 96, 4),
    name: "Tumor bilayer",
    spine: upperSpine,
    thicknessMm: 4.5,
    headRadiusMm: 0.5,
    spacingMm: 1.25,
    head: "#4B93B2",
    docks: [],
  });
  // Lower bowed 3D lipid bilayer (CAR-T membrane curving gently upward)
  const lowerSpine: Spine = {
    start: [0, 4],
    segments: [{ c1: [31, -0.5], c2: [65, -0.5], end: [96, 4] }],
    closed: false,
  };
  const lowerMem = b.add({
    ...makeMembrane(b.doc, [78, 57], 96, 4),
    name: "CAR-T bilayer",
    spine: lowerSpine,
    thicknessMm: 4.5,
    headRadiusMm: 0.5,
    spacingMm: 1.25,
    head: "#4B93B2",
    docks: [],
  });

  // Left lane: Tumor target antigen (S/protein_1) embedded in upper bilayer
  const targetAg = b.icon("bioicons_servier_servier_protein_1", [97.5, 22], 6.4, null, { shadow: true, name: "Target antigen" });
  b.text([82, 31], [R("Tumor Ag", { bold: true })], null, 6);

  // Left lane: Engineered CAR construct (scFv + Hinge/TM + 4-1BB + CD3ζ) — clearly distinct from TCR
  const scfv = b.icon("bioicons_servier_servier_antibody_1", [94, 37], 13.5, null, { flipY: false, shadow: true, name: "CAR scFv" });
  const carTm = b.rect(99.0, 48.2, 3.4, 13.8, { fill: "#1E5B8A", stroke: INK, strokePt: 0.5, radiusMm: 1.0, name: "CAR hinge/TM" });
  const carCostim = b.rect(97.7, 62.5, 6.0, 4.6, { fill: "#D97706", stroke: INK, strokePt: 0.5, radiusMm: 1.2, name: "4-1BB domain" });
  const carCd3z = b.rect(97.7, 67.8, 6.0, 4.6, { fill: "#1E5B8A", stroke: INK, strokePt: 0.5, radiusMm: 1.2, name: "CD3z ITAM" });
  b.text([81, 44], [R("CAR scFv", { bold: true, ink: "#1E5B8A" })], null, 6);
  b.text([81, 66], [R("4-1BB", { bold: true })], null, 6);
  b.text([81, 71.5], [R("CD3ζ", { bold: true })], null, 6);

  // Right lane: NIH BioArt MHC Class I – CD8 – TCR Complex (N/342) bridging both opposing bilayers!
  const tcrComplex = b.icon("niaid_342", [143.5, 22.5], 18.5, null, { shadow: true, name: "TCR-pMHC-CD8 complex" });
  const tcrCd3 = b.rect(149.8, 63.2, 6.0, 5.2, { fill: "#233044", stroke: INK, strokePt: 0.5, radiusMm: 1.2, name: "CD3 complex" });
  b.text([162.5, 31], [R("pMHC I", { bold: true })], null, 6);
  b.text([162.5, 45], [R("TCR αβ", { bold: true })], null, 6);
  b.text([130, 48], [R("CD8", { ink: MUTED })], null, 6);
  b.text([162.5, 67], [R("CD3", { bold: true })], null, 6);

  // Reserve membrane dock openings for Target Ag / pMHC on upper bilayer and CAR / TCR on lower bilayer
  if (targetAg && tcrComplex) {
    b.apply([
      {
        op: "put",
        node: {
          ...upperMem,
          docks: [
            { iconId: targetAg.id, t: 0.24, gapMm: 5.5, side: "left" },
            { iconId: tcrComplex.id, t: 0.77, gapMm: 7.5, side: "left" },
          ],
        },
      },
    ]);
  }
  if (scfv && tcrComplex) {
    b.apply([
      {
        op: "put",
        node: {
          ...lowerMem,
          docks: [
            { iconId: scfv.id, t: 0.24, gapMm: 5.5, side: "left" },
            { iconId: tcrComplex.id, t: 0.77, gapMm: 8.5, side: "left" },
          ],
        },
      },
    ]);
  }

  // Shared intracellular +P signaling cascade below lower bilayer (clean non-overlapping spacing!)
  const zap70 = b.text([128, 79], [R("ZAP70", { bold: true })], null, 7, "center");
  const latPlc = b.text([160, 79], [R("LAT · PLCγ1", { bold: true })], null, 6.5, "center");
  const effOut = b.text([160, 91], [R("Cytolysis & IL-2", { bold: true, ink: "#1E5B8A" })], null, 6.5, "center");
  const survOut = b.text([111, 91], [R("NF-κB survival", { bold: true })], null, 6.5, "center");

  // Converging +P curved activation arrows from CAR CD3ζ & TCR CD3 into ZAP70
  b.connect(carCd3z.id, "east", zap70.id, "west", "activation", "curve", { bendMm: 2.5, badge: "+P" });
  b.connect(tcrCd3.id, "west", zap70.id, "north", "activation", "curve", { bendMm: 2.2, badge: "+P" });
  b.connect(zap70.id, "east", latPlc.id, "west", "activation", "straight");
  b.connect(latPlc.id, "south", effOut.id, "north", "stimulation", "straight");
  b.connect(carCostim.id, "south", survOut.id, "west", "activation", "curve", { bendMm: 6 });
  void carTm;

  b.text([77, 92], [R("Cytoplasm", { ink: MUTED })], null, 6);

  return validateDoc(b.doc);
}

// =========================================================================================
// SHOWCASE 2: Drug mechanism & viability (Nature 2-col · 183 × 132 mm)
// =========================================================================================
function buildDrugMechanism(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("showcase-drug-mechanism", "nature-2col", 132, "Drug mechanism & viability"));
  const spec = JOURNAL_SPECS["nature-2col"];

  // Three lettered panels: a (top 48%, 173×61 mm), b (bottom-left 85×57 mm), c (bottom-right 84×57 mm)
  const pa = makePanel(b.doc, [5, 5], 173, 61, "a");
  pa.panel!.labelPt = spec.labelPt;
  pa.panel!.offsetMm = [1.5, 4.5];
  b.add(pa);

  const pb = makePanel(b.doc, [5, 70], 85, 57, "b");
  pb.panel!.labelPt = spec.labelPt;
  pb.panel!.offsetMm = [1.5, 4.5];
  b.add(pb);

  const pc = makePanel(b.doc, [94, 70], 84, 57, "c");
  pc.panel!.labelPt = spec.labelPt;
  pc.panel!.offsetMm = [1.5, 4.5];
  b.add(pc);

  // ---- Panel a: Mechanism at membrane + kinase inhibitor + tumor cell ----
  b.text([6.5, 4.5], [R("Targeted kinase inhibition & tumor arrest", { bold: true })], pa.id, 7.5);
  b.text([170, 4.5], [R("Synthetic schematic", { ink: MUTED })], pa.id, 6, "right");

  // Subtle extracellular & cytoplasm zones
  b.rect(2, 7.5, 169, 15.5, { fill: "#D3EAF4", opacity: 0.34, radiusMm: 1.5, name: "Extracellular zone" }, pa.id);
  b.rect(2, 24, 169, 35, { fill: "#EFE2CA", opacity: 0.36, radiusMm: 1.5, name: "Cytoplasm zone" }, pa.id);
  b.text([4.5, 13], [R("Extracellular", { ink: MUTED })], pa.id, 6);
  b.text([4.5, 56], [R("Cytoplasm", { ink: MUTED })], pa.id, 6);

  // Sweeping 3D phospholipid bilayer across left 2/3 of Panel a
  const memA = b.add(
    {
      ...makeMembrane(b.doc, [4, 21], 112, 4.5),
      name: "Plasma membrane",
      thicknessMm: 4.8,
      headRadiusMm: 0.54,
      spacingMm: 1.28,
      head: "#4B93B2",
      docks: [],
    },
    pa.id,
  );

  // Docked S/protein_1 (RTK) & S/protein_8 (downstream effector kinase)
  const rtk = b.icon("bioicons_servier_servier_protein_1", [28, 12.5], 8.8, pa.id, { shadow: true, name: "RTK receptor" });
  const kinase = b.icon("bioicons_servier_servier_protein_8", [74, 30], 12, pa.id, { shadow: true, name: "Effector kinase" });
  if (rtk) {
    b.apply([
      {
        op: "put",
        node: {
          ...memA,
          docks: [{ iconId: rtk.id, t: 0.26, gapMm: 6.8, side: "left" }],
        },
      },
    ]);
  }
  b.text([40, 14.5], [R("RTK", { bold: true })], pa.id, 7);
  b.text([89.5, 42.5], [R("Kinase", { bold: true })], pa.id, 7);

  // Small-molecule inhibitor (Compound X) with crisp SBGN T-bar inhibition onto kinase
  const drug = b.icon("bioicons_servier_servier_drug_capsule_1", [51, 46.5], 13, pa.id, { shadow: true, name: "Compound X" });
  b.text([57.5, 57], [R("Compound X", { bold: true, ink: "#991B1B" })], pa.id, 6.5, "center");

  // Downstream tumor cell (S/cancerous_cell_1) on right
  const tumor = b.icon("bioicons_servier_servier_cancerous_cell_1", [131, 16], 30, pa.id, { shadow: true, name: "Tumor cell" });
  b.text([146, 51], [R("Tumor viability", { bold: true })], pa.id, 7, "center");
  b.text([146, 56], [R("Growth arrest", { ink: "#1E5B8A", bold: true })], pa.id, 6.5, "center");

  // Signaling arrows: RTK intracellular tail --(+P)--> Kinase --| Compound X; Kinase --> Tumor cell
  if (rtk && kinase) {
    b.connect(rtk.id, "south", kinase.id, "west", "activation", "curve", { bendMm: 5.5, badge: "+P" }, pa.id);
  }
  if (drug && kinase) {
    b.connect(drug.id, "east", kinase.id, "south", "inhibition", "curve", { bendMm: 2.5, stroke: "#B91C1C", strokePt: 0.85 }, pa.id);
  }
  if (kinase && tumor) {
    b.connect(kinase.id, "east", tumor.id, "west", "necessary_stimulation", "curve", { bendMm: -3 }, pa.id);
  }

  // ---- Shared synthetic 96-well viability dataset for Panels b & c ----
  const assay = buildSyntheticAssayTable(-0.38, "#EFF6FF", "#1D4ED8", false);

  // ---- Panel b: Beveled 96-well viability map with OKLab colorbar ----
  b.text([6.5, 4.5], [R("96-well viability map", { bold: true }), R(" (Synthetic)", { ink: MUTED })], pb.id, 7);
  b.add(
    makePlate(b.doc, [3, 8], 96, 79, assay.wells, {
      colorEncoding: "continuous",
      colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 100 },
      showColorbar: true,
      units: "Viab. (%)",
    }),
    pb.id,
  );

  // ---- Panel c: Matched dose-response curve (concentration vs viability %) ----
  b.text([6.5, 4.5], [R("Dose–response", { bold: true }), R(" (Synthetic)", { ink: MUTED })], pc.id, 7);

  const px0 = 15, px1 = 79, py0 = 11, py1 = 44;
  const logMin = -2.7, logMax = 1.7;
  const xOf = (ld: number) => px0 + ((ld - logMin) / (logMax - logMin)) * (px1 - px0);
  const yOf = (pct: number) => py1 - (pct / 100) * (py1 - py0);

  // Subtle horizontal gridlines at 50% and 100%
  for (const pct of [50, 100]) {
    const gy = yOf(pct);
    b.line(px0, gy, px1, gy, { stroke: "#E2E8F0", strokePt: 0.5, strokeDash: "dotted" }, pc.id);
  }
  // Axes (L-frame)
  b.line(px0, py0, px0, py1, { stroke: INK, strokePt: 0.75 }, pc.id);
  b.line(px0, py1, px1, py1, { stroke: INK, strokePt: 0.75 }, pc.id);

  // Y ticks & labels (0, 50, 100)
  for (const pct of [0, 50, 100]) {
    const ty = yOf(pct);
    b.line(px0 - 1.3, ty, px0, ty, { stroke: INK, strokePt: 0.65 }, pc.id);
    b.text([px0 - 2.1, ty + 1.1], [R(String(pct))], pc.id, 6, "right");
  }
  b.text([4.2, (py0 + py1) / 2], [R("Viability (%)", { bold: true })], pc.id, 6.5, "center", { rotationDeg: -90 });

  // X ticks & labels (-2, -1, 0, 1)
  for (const ld of [-2, -1, 0, 1]) {
    const tx = xOf(ld);
    b.line(tx, py1, tx, py1 + 1.3, { stroke: INK, strokePt: 0.65 }, pc.id);
    b.text([tx, py1 + 4.3], [R(String(ld))], pc.id, 6, "center");
  }
  b.text([(px0 + px1) / 2, 53.5], [R("log", { bold: true }), R("10", { bold: true, baseline: "sub" }), R(" [Compound X] (µM)", { bold: true })], pc.id, 6.5, "center");

  // Dashed IC50 guide lines
  const icX = xOf(assay.ic50Log), icY = yOf(50);
  b.line(px0, icY, icX, icY, { stroke: "#D97706", strokePt: 0.55, strokeDash: "dashed" }, pc.id);
  b.line(icX, icY, icX, py1, { stroke: "#D97706", strokePt: 0.55, strokeDash: "dashed" }, pc.id);

  // Fitted 4PL Hill curve
  drawHillCurve(b, xOf, yOf, -2.5, 1.5, assay.ic50Log, 1.25, "#1E5B8A", 1.15, pc.id);

  // Mean points across cols 3..12 (matching Panel b columns!)
  for (let c = 2; c < 12; c++) {
    const ld = assay.logDoses[c]!;
    const m = assay.colMeans[c];
    b.ellipse(xOf(ld), yOf(m), 1.15, 1.15, { fill: "#1E5B8A", stroke: "#FFFFFF", strokePt: 0.5 }, pc.id);
  }
  // Vehicle reference mean marker on top-left
  const vehMean = (assay.colMeans[0] + assay.colMeans[1]) * 0.5;
  b.ellipse(px0 + 2.8, yOf(vehMean), 1.2, 1.2, { fill: "#D97706", stroke: INK, strokePt: 0.5 }, pc.id);

  // Key & IC50 callout inside clean upper-right plot space
  b.text([54, 15.5], [R("IC", { bold: true, ink: "#1E5B8A" }), R("50", { bold: true, baseline: "sub", ink: "#1E5B8A" }), R(" = 0.42 µM", { bold: true, ink: "#1E5B8A" })], pc.id, 6.5);
  b.ellipse(55.5, 20.5, 1.0, 1.0, { fill: "#D97706", stroke: null, strokePt: 0 }, pc.id);
  b.text([58, 21.6], [R("Vehicle", { ink: MUTED })], pc.id, 6);
  b.ellipse(55.5, 25, 1.0, 1.0, { fill: "#1E5B8A", stroke: null, strokePt: 0 }, pc.id);
  b.text([58, 26.1], [R("Compound X", { ink: MUTED })], pc.id, 6);

  return validateDoc(b.doc);
}

// =========================================================================================
// SHOWCASE 3: Mouse dosing & organ biodistribution (Cell 2-col · 174 × 88 mm)
// =========================================================================================
function buildMouseBiodistribution(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("showcase-mouse-biodistribution", "cell-2col", 88, "Mouse dosing & organ biodistribution"));

  // Header (Cell preset: ALL TextNodes >= 7 pt so 0 FIG-001 warnings!)
  b.text([5, 8.5], [R("In vivo dosing & organ biodistribution", { bold: true })], null, 9);
  b.text([169, 8.5], [R("Synthetic data", { ink: MUTED })], null, 7, "right");

  // ---- Left 36% (x = 5..64): One shaded NIH Lab Mouse (N/282) + clean dosing timeline ----
  b.rect(5, 13, 58, 70, { fill: "#F8FAFC", stroke: "#CBD5E1", strokePt: 0.55, radiusMm: 2, name: "Study cohort panel" });
  b.icon("niaid_282", [15, 16], 36, null, { shadow: true, name: "Lab mouse (C57BL/6)" });
  b.text([34, 54.5], [R("C57BL/6 cohort (n = 5)", { bold: true })], null, 7, "center");
  b.text([34, 59.5], [R("i.v. 5 mg kg", { ink: MUTED }), R("−1", { baseline: "super", ink: MUTED }), R(" single bolus", { ink: MUTED })], null, 7, "center");

  // Thin dose-to-collection timeline (no syringe montage!)
  const ty = 71;
  b.line(12, ty, 56, ty, { stroke: INK, strokePt: 0.85, name: "Timeline axis" });
  const stops: [number, string, string][] = [
    [12, "0 h", "Dose"],
    [34, "4 h", "Dist."],
    [56, "24 h", "Harvest"],
  ];
  for (const [tx, hr, tag] of stops) {
    b.ellipse(tx, ty, 1.35, 1.35, { fill: INK, stroke: null, strokePt: 0 });
    b.text([tx, ty - 3.2], [R(tag, { ink: MUTED })], null, 7, "center");
    b.text([tx, ty + 5.8], [R(hr, { bold: true })], null, 7, "center");
  }

  // ---- Center 34% (x = 67..110): Stacked 3D Servier organs at 14 mm optical width ----
  const organs: {
    id: string;
    label: string;
    yCenter: number;
    color: Hex;
    values: number[];
    mean: number;
    sd: number;
  }[] = [
    { id: "bioicons_servier_servier_liver_3d", label: "Liver", yCenter: 26, color: "#8C3B4A", values: [435, 468, 492, 515, 540], mean: 490, sd: 39 },
    { id: "bioicons_servier_servier_kidney_2", label: "Kidney", yCenter: 47, color: "#C47A2C", values: [248, 272, 294, 308, 326], mean: 290, sd: 30 },
    { id: "bioicons_servier_servier_spleen_1", label: "Spleen", yCenter: 68, color: "#3B6FA8", values: [132, 152, 168, 181, 196], mean: 166, sd: 24 },
  ];

  // ---- Right 30% (x = 113..169): Aligned horizontal synthetic tissue concentration dot plot (ng/g) ----
  const plotX0 = 115, plotX1 = 167, plotTop = 16, plotBot = 75;
  const maxVal = 600;
  const xOf = (v: number) => plotX0 + (v / maxVal) * (plotX1 - plotX0);

  // Subtle vertical gridlines at 200, 400, 600
  for (const tick of [200, 400, 600]) {
    const gx = xOf(tick);
    b.line(gx, plotTop, gx, plotBot, { stroke: "#E2E8F0", strokePt: 0.5, strokeDash: "dotted" });
  }
  // Y and X axes
  b.line(plotX0, plotTop, plotX0, plotBot, { stroke: INK, strokePt: 0.8 });
  b.line(plotX0, plotBot, plotX1, plotBot, { stroke: INK, strokePt: 0.8 });

  // X ticks & axis title
  for (const tick of [0, 200, 400, 600]) {
    const tx = xOf(tick);
    b.line(tx, plotBot, tx, plotBot + 1.5, { stroke: INK, strokePt: 0.7 });
    b.text([tx, plotBot + 5.2], [R(String(tick))], null, 7, "center");
  }
  b.text([(plotX0 + plotX1) / 2, 85.5], [R("Tissue concentration (ng g", { bold: true }), R("−1", { bold: true, baseline: "super" }), R(")", { bold: true })], null, 7, "center");

  // Organ rows + aligned individual replicate dots (organic beeswarm jitter) + mean bar & SD whiskers
  const rowOffsets = [-2.2, 1.9, -0.4, 2.3, -1.5];
  for (const org of organs) {
    // 14 mm optical width icon
    b.icon(org.id, [70, org.yCenter - 7], 14, null, { shadow: true, name: org.label });
    b.text([87, org.yCenter + 1.2], [R(org.label, { bold: true })], null, 7.5);
    // Subtle alignment guide from organ label to plot axis
    b.line(103, org.yCenter, plotX0 - 1.2, org.yCenter, { stroke: "#CBD5E1", strokePt: 0.55, strokeDash: "dotted" });
    // Mean ± SD whisker
    const mx = xOf(org.mean);
    const xLo = xOf(org.mean - org.sd);
    const xHi = xOf(org.mean + org.sd);
    b.line(xLo, org.yCenter, xHi, org.yCenter, { stroke: INK, strokePt: 0.75 });
    b.line(xLo, org.yCenter - 1.5, xLo, org.yCenter + 1.5, { stroke: INK, strokePt: 0.65 });
    b.line(xHi, org.yCenter - 1.5, xHi, org.yCenter + 1.5, { stroke: INK, strokePt: 0.65 });
    // Replicate dots
    org.values.forEach((v, idx) => {
      b.ellipse(xOf(v), org.yCenter + rowOffsets[idx], 1.25, 1.25, { fill: org.color, stroke: null, strokePt: 0 });
    });
    // Mean vertical marker
    b.line(mx, org.yCenter - 3.2, mx, org.yCenter + 3.2, { stroke: INK, strokePt: 1.5 });
  }

  // Subtle top plot note
  b.text([plotX1, 14.5], [R("Mean ± SD (n = 5)", { ink: MUTED })], null, 7, "right");

  return validateDoc(b.doc);
}

// =========================================================================================
// SHOWCASE 4: Intracellular signaling & gene expression (Cell GA · 101.6 × 101.6 mm)
// =========================================================================================
function buildIntracellularSignaling(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("showcase-intracellular-signaling", "cell-graphical-abstract", 101.6, "Intracellular signaling & gene expression"));

  // Cell GA preset: ALL TextNodes >= 7 pt so 0 FIG-001 warnings!
  // Soft compartment backgrounds (CVD-safe pair #D3EAF4 / #EFE2CA / #B8A5DF, min dE = 15.21!)
  b.rect(4, 4, 93.6, 19, { fill: "#D3EAF4", opacity: 0.34, radiusMm: 2, name: "Extracellular zone" });
  b.rect(4, 23, 93.6, 74.6, { fill: "#EFE2CA", opacity: 0.36, radiusMm: 2, name: "Cytoplasm zone" });

  // Header top-left & clear ligand label top-right
  b.text([6.5, 9.5], [R("Intracellular signaling", { bold: true })], null, 8);
  const ligandLbl = b.text([77, 13.5], [R("Ligand", { bold: true, ink: "#1E5B8A" })], null, 7.5, "center");

  // Upper quarter: sweeping curved 3D phospholipid bilayer with docked S/protein_2
  const memSpine: Spine = {
    start: [0, 2],
    segments: [{ c1: [30, 7.5], c2: [62, 7.5], end: [91.6, 1.5] }],
    closed: false,
  };
  const mem = b.add({
    ...makeMembrane(b.doc, [5, 19], 91.6, 5.5),
    name: "Plasma membrane",
    spine: memSpine,
    thicknessMm: 4.8,
    headRadiusMm: 0.52,
    spacingMm: 1.25,
    head: "#4B93B2",
    docks: [],
  });

  const receptor = b.icon("bioicons_servier_servier_protein_2", [21, 13.5], 8.6, null, { shadow: true, name: "Surface receptor" });
  if (receptor) {
    b.apply([
      {
        op: "put",
        node: {
          ...mem,
          docks: [{ iconId: receptor.id, t: 0.22, gapMm: 6.8, side: "left" }],
        },
      },
    ]);
  }
  b.text([7, 17], [R("Receptor", { bold: true })], null, 7);

  // Diagonal kinase -> TF cascade (S/protein_11 -> S/protein_22)
  const kinase = b.icon("bioicons_servier_servier_protein_11", [19, 39], 13, null, { shadow: true, name: "Kinase" });
  const tf = b.icon("bioicons_servier_servier_protein_22", [42, 47], 13, null, { shadow: true, name: "Transcription factor" });
  b.text([8, 46.5], [R("Kinase", { bold: true })], null, 7);
  b.text([48.5, 44.8], [R("TF", { bold: true })], null, 7, "center");

  // Lavender nuclear arc at lower-left with 2 full B-DNA turns inside
  const nuc = b.rect(6, 66.5, 58, 29, {
    fill: "#B8A5DF",
    opacity: 0.34,
    stroke: "#6D28D9",
    strokePt: 0.95,
    strokeDash: "dashed",
    radiusMm: 13.5,
    name: "Nuclear envelope",
  });
  b.text([11.5, 92.2], [R("Nucleus", { bold: true, ink: "#4C1D95" })], null, 7);

  // Two full turns of glossy woven 3D B-DNA (CVD-safe cobalt #265E9E & rose-plum #C96A88, dE = 18.13!)
  const dna = b.add({
    ...makeDna(b.doc, [18, 80.5], 33),
    name: "Genomic B-DNA",
    pitchMm: 16,
    amplitudeMm: 2.9,
    strands: ["#265E9E", "#C96A88"],
  });

  // Shaded NIH Ribosome (N/449) in right cytoplasm — labels cleanly ABOVE ribosome clear of mRNA arc!
  const ribo = b.icon("niaid_449", [73, 50], 19, null, { shadow: true, name: "Ribosome" });
  b.text([82.5, 42.5], [R("Ribosome", { bold: true })], null, 7, "center");
  b.text([82.5, 47.2], [R("Translation", { ink: MUTED })], null, 7, "center");

  // Curved signaling & transport connectors
  if (receptor) {
    b.connect(ligandLbl.id, "west", receptor.id, "north", "binding", "curve", { bendMm: -4, stroke: "#1E5B8A" });
  }
  if (receptor && kinase) {
    b.connect(receptor.id, "south", kinase.id, "north", "activation", "curve", { bendMm: 2.5, badge: "+P" });
  }
  if (kinase && tf) {
    b.connect(kinase.id, "east", tf.id, "west", "activation", "curve", { bendMm: 3, badge: "+P" });
  }
  if (tf) {
    b.connect(tf.id, "south", dna.id, "north", "transport", "curve", { bendMm: -3, stroke: "#4C1D95" });
  }
  if (ribo) {
    b.connect(dna.id, "east", ribo.id, "south", "transport", "curve", { bendMm: 8.5, badge: "mRNA", stroke: "#B45309", strokePt: 0.8 });
  }
  void nuc;

  b.text([95.5, 95], [R("Synthetic", { ink: MUTED })], null, 7, "right");

  return validateDoc(b.doc);
}

// =========================================================================================
// SHOWCASE 5: Viral entry & innate sensing (Nature 2-col · 183 × 96 mm)
// =========================================================================================
function buildViralInnate(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("showcase-viral-innate", "nature-2col", 96, "Viral entry & innate sensing"));

  // Header
  b.text([5, 8.5], [R("Viral entry & innate DNA sensing", { bold: true })], null, 8.5);
  b.text([178, 8.5], [R("Synthetic schematic", { ink: MUTED })], null, 6, "right");

  // Compartment backdrop zones (labeled once at left)
  b.rect(5, 13, 122, 13, { fill: "#D3EAF4", opacity: 0.36, radiusMm: 1.5, name: "Extracellular zone" });
  b.rect(5, 27, 122, 64, { fill: "#EFE2CA", opacity: 0.36, radiusMm: 1.5, name: "Cytoplasm zone" });
  b.text([7.5, 18.5], [R("Extracellular", { ink: MUTED })], null, 6.5);
  b.text([7.5, 88], [R("Cytoplasm", { ink: MUTED })], null, 6.5);

  // ---- Left third: Membrane invagination around enlarged N/647 Adenovirus in vesicle ----
  // 3-segment smooth cubic spine: flat left -> deep endocytic cup cradling vesicle -> flat right
  const invagSpine: Spine = {
    start: [0, 0],
    segments: [
      { c1: [7, 0], c2: [12, 1], end: [15, 13] },
      { c1: [18, 30], c2: [44, 30], end: [47, 13] },
      { c1: [50, 1], c2: [59, 0], end: [118, 0] },
    ],
    closed: false,
  };
  b.add({
    ...makeMembrane(b.doc, [7, 25], 118, 4),
    name: "Invaginating plasma membrane",
    spine: invagSpine,
    thicknessMm: 4.4,
    headRadiusMm: 0.48,
    spacingMm: 1.2,
    head: "#4B93B2",
    docks: [],
  });

  // Enlarged N/647 Adenovirus in Vesicle nestled cleanly inside the invaginated cup
  const virus = b.icon("niaid_647", [24.5, 25.5], 27, null, { shadow: true, name: "Adenovirus in vesicle" });
  b.text([38, 60.5], [R("Adenovirus in vesicle", { bold: true })], null, 7, "center");
  b.text([38, 65.5], [R("Endocytic entry", { ink: MUTED })], null, 6, "center");

  // ---- Center third: Exposed viral DNA + distinct innate sensing branch (S/protein_8) ----
  const viralDna = b.add({
    ...makeDna(b.doc, [72, 41], 29),
    name: "Exposed viral DNA",
    pitchMm: 14,
    amplitudeMm: 2.5,
    strands: ["#1E5B8A", "#D97706"],
  });
  b.text([86.5, 35.5], [R("Uncoated viral DNA", { bold: true })], null, 6.5, "center");

  const sensor = b.icon("bioicons_servier_servier_protein_8", [80, 58], 13, null, { shadow: true, name: "DNA sensor (cGAS-STING)" });
  b.text([86.5, 75.5], [R("DNA sensor", { bold: true })], null, 6.5, "center");
  b.text([86.5, 80.2], [R("(cGAS–STING)", { ink: MUTED })], null, 6, "center");

  // ---- Right third: Nuclear cutaway with interferon transcription ----
  const nuc = b.rect(129, 15, 49, 76, {
    fill: "#B8A5DF",
    opacity: 0.34,
    stroke: "#6D28D9",
    strokePt: 1.0,
    strokeDash: "dashed",
    radiusMm: 14,
    name: "Nuclear cutaway",
  });
  b.text([134.5, 23], [R("Nucleus", { bold: true, ink: "#4C1D95" })], null, 7);

  // Nuclear viral genome arrival target
  const nucGenome = b.text([153.5, 39.5], [R("Nuclear import", { bold: true, ink: "#1E5B8A" })], null, 6.5, "center");

  // Host B-DNA helix & interferon transcription inside nuclear cutaway (CVD-safe cobalt + rose-plum!)
  const hostDna = b.add({
    ...makeDna(b.doc, [136.5, 62.5], 34),
    name: "Host B-DNA",
    pitchMm: 16,
    amplitudeMm: 2.7,
    strands: ["#265E9E", "#C96A88"],
  });
  const ifnLbl = b.text([153.5, 76.5], [R("IFNB1", { bold: true, italic: true }), R(" transcription", { bold: true })], null, 6.5, "center");
  b.text([153.5, 83], [R("Type I IFN response", { bold: true, ink: "#1E5B8A" })], null, 6.5, "center");

  // Separate TRANSPORT arrows (dashed #1E5B8A) from SIGNALING arrows (solid #233044)
  if (virus) {
    b.connect(virus.id, "east", viralDna.id, "west", "transport", "curve", { bendMm: -2.5, stroke: "#1E5B8A", strokePt: 0.8 });
  }
  b.connect(viralDna.id, "east", nucGenome.id, "west", "transport", "curve", { bendMm: -2, stroke: "#1E5B8A", strokePt: 0.8 });
  if (sensor) {
    b.connect(viralDna.id, "south", sensor.id, "north", "binding", "straight", { stroke: INK, strokePt: 0.75 });
    b.connect(sensor.id, "east", hostDna.id, "west", "activation", "curve", { bendMm: 4, badge: "+P", stroke: INK, strokePt: 0.75 });
  }
  b.connect(hostDna.id, "south", ifnLbl.id, "north", "stimulation", "straight", { stroke: INK, strokePt: 0.7 });
  void nuc;

  // Compact arrow legend at bottom center distinguishing Transport vs Signaling
  b.line(63, 87.5, 71, 87.5, { stroke: "#1E5B8A", strokePt: 0.85, strokeDash: "dashed" });
  b.text([72.5, 88.8], [R("Transport", { ink: "#1E5B8A" })], null, 6);
  b.line(93, 87.5, 101, 87.5, { stroke: INK, strokePt: 0.85 });
  b.text([102.5, 88.8], [R("Signaling", { ink: INK })], null, 6);

  return validateDoc(b.doc);
}

// =========================================================================================
// SHOWCASE 6: 96-well assay & dose response (Cell 2-col · 174 × 98 mm)
// =========================================================================================
function buildAssayDoseResponse(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("showcase-assay-dose-response", "cell-2col", 98, "96-well assay & dose response"));

  // Header (Cell preset: ALL TextNodes >= 7 pt so 0 FIG-001 warnings!)
  b.text([5, 8.5], [R("96-well viability assay & dose response", { bold: true })], null, 9);
  b.text([169, 8.5], [R("Synthetic dataset", { ink: MUTED })], null, 7, "right");

  // ONE single synthetic table drives BOTH the 96-well plate AND the right-hand scatter/curve plot!
  const assay = buildSyntheticAssayTable(-0.52, "#EFF6FF", "#1D4ED8", true);

  // ---- Left 18% (x = 5..34): Stacked N/408 pipette + N/161 plate reader (clean open arrow space!) ----
  b.rect(5, 13, 29, 79, { fill: "#F8FAFC", stroke: "#CBD5E1", strokePt: 0.55, radiusMm: 2, name: "Workflow column" });
  b.text([19.5, 18.2], [R("Serial dilution", { bold: true })], null, 7, "center");
  const pip = b.icon("niaid_408", [10, 20.5], 19, null, { shadow: true, name: "Pipette" });

  const reader = b.icon("niaid_161", [8.5, 50], 22, null, { shadow: true, name: "Fluorescence plate reader" });
  b.text([19.5, 76.2], [R("Plate reader", { bold: true })], null, 7, "center");
  b.text([19.5, 81.8], [R("560/590 nm", { ink: MUTED })], null, 7, "center");

  if (pip && reader) {
    b.connect(pip.id, "south", reader.id, "north", "activation", "straight", { stroke: "#475569", strokePt: 0.7 });
  }

  // ---- Center 47% (x = 37..113): Beveled 96-well SBS plate + OKLab colorbar ----
  b.text([38, 17], [R("96-well viability map", { bold: true })], null, 7.5);
  const plateX = 37, plateY = 20, plateW = 75;
  const plate = b.add(
    makePlate(b.doc, [plateX, plateY], 96, plateW, assay.wells, {
      colorEncoding: "continuous",
      colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 100 },
      showColorbar: true,
      units: "Viab. (%)",
    }),
  );

  // Highlighted well D7 (row 3, col 6) ring on plate matching highlighted point D7 on the curve!
  const bodyW = plateW * 0.805;
  const bodyH = bodyW * (85.48 / 127.76);
  const leftG = bodyW * 0.115, rightM = bodyW * 0.055, topG = bodyH * 0.155, botM = bodyH * 0.065;
  const pitch = Math.min((bodyW - leftG - rightM) / 12, (bodyH - topG - botM) / 8);
  const wx0 = plateX + leftG + (bodyW - leftG - rightM - pitch * 12) * 0.5 + pitch * 0.5;
  const wy0 = plateY + topG + (bodyH - topG - botM - pitch * 8) * 0.5 + pitch * 0.5;
  const d7x = wx0 + 6 * pitch;
  const d7y = wy0 + 3 * pitch;
  const d7Val = assay.rowValues[6][3] ?? 51;
  b.ellipse(d7x, d7y, pitch * 0.48, pitch * 0.48, { fill: null, stroke: "#D97706", strokePt: 1.15, name: "Highlighted well D7" });

  b.text([38, 78.5], [R("Cols 1–2: Vehicle (0 µM) · Cols 3–12: 0.003–30 µM", { ink: MUTED })], null, 7);
  b.text([38, 85.5], [R("Highlighted well D7: ", { bold: true, ink: "#B45309" }), R(`0.2 µM · ${d7Val.toFixed(0)}% viability`, { ink: INK })], null, 7);

  if (reader) {
    b.connect(reader.id, "east", plate.id, "west", "activation", "straight", { stroke: "#475569", strokePt: 0.65 });
  }

  // ---- Right 35% (x = 116..169): Individual wells & row summaries vs log concentration ----
  // Zero-dose controls kept cleanly OFF the log axis in a separated Veh band!
  b.text([117, 17], [R("Dose–response curve", { bold: true })], null, 7.5);

  const px0 = 123, pxVeh = 126.5, pxBreak = 131.5, pxLog0 = 134, px1 = 167;
  const py0 = 22, py1 = 74;
  const logMin = -2.65, logMax = 1.65;
  const xOfLog = (ld: number) => pxLog0 + ((ld - logMin) / (logMax - logMin)) * (px1 - pxLog0);
  const yOfPct = (pct: number) => py1 - (pct / 100) * (py1 - py0);

  // Subtle horizontal gridlines
  for (const pct of [50, 100]) {
    b.line(px0, yOfPct(pct), px1, yOfPct(pct), { stroke: "#E2E8F0", strokePt: 0.5, strokeDash: "dotted" });
  }
  // Axes with explicit break between zero-dose Vehicle and log10 dose axis
  b.line(px0, py0, px0, py1, { stroke: INK, strokePt: 0.8 });
  b.line(px0, py1, pxBreak - 1.2, py1, { stroke: INK, strokePt: 0.8 });
  b.line(pxBreak + 1.2, py1, px1, py1, { stroke: INK, strokePt: 0.8 });
  // Axis-break double diagonal slash (//)
  b.line(pxBreak - 1.6, py1 + 1.6, pxBreak - 0.3, py1 - 1.6, { stroke: INK, strokePt: 0.65 });
  b.line(pxBreak + 0.3, py1 + 1.6, pxBreak + 1.6, py1 - 1.6, { stroke: INK, strokePt: 0.65 });

  // Y ticks (0, 50, 100)
  for (const pct of [0, 50, 100]) {
    const ty = yOfPct(pct);
    b.line(px0 - 1.4, ty, px0, ty, { stroke: INK, strokePt: 0.65 });
    b.text([px0 - 2.2, ty + 1.1], [R(String(pct))], null, 7, "right");
  }

  // X ticks: Veh (zero dose off log axis) + log10 ticks (-2, 0, 1)
  b.line(pxVeh, py1, pxVeh, py1 + 1.4, { stroke: INK, strokePt: 0.65 });
  b.text([pxVeh, py1 + 5.2], [R("Veh")], null, 7, "center");
  for (const ld of [-2, 0, 1]) {
    const tx = xOfLog(ld);
    b.line(tx, py1, tx, py1 + 1.4, { stroke: INK, strokePt: 0.65 });
    b.text([tx, py1 + 5.2], [R(String(ld))], null, 7, "center");
  }
  b.text([(pxLog0 + px1) / 2, 86], [R("log", { bold: true }), R("10", { bold: true, baseline: "sub" }), R(" [Drug] (µM)", { bold: true })], null, 7, "center");

  // Individual well scatter points from the EXACT shared table!
  for (let c = 0; c < 12; c++) {
    const ld = assay.logDoses[c];
    const baseX = ld === null ? pxVeh + (c === 0 ? -1.1 : 1.1) : xOfLog(ld);
    for (let r = 0; r < 8; r++) {
      const val = assay.rowValues[c][r];
      if (val === null) continue;
      const isD7 = r === 3 && c === 6;
      if (isD7) continue; // draw D7 prominently on top
      const jx = ((r - 3.5) / 7) * 1.4;
      b.ellipse(baseX + jx, yOfPct(val), 0.65, 0.65, { fill: "#94A3B8", opacity: 0.55, stroke: null, strokePt: 0 });
    }
  }

  // Fitted 4PL Hill curve across log doses
  drawHillCurve(b, xOfLog, yOfPct, -2.5, 1.5, assay.ic50Log, 1.25, "#1E5B8A", 1.15, null);

  // Column/dose summary means
  const vehMean = (assay.colMeans[0] + assay.colMeans[1]) * 0.5;
  b.ellipse(pxVeh, yOfPct(vehMean), 1.35, 1.35, { fill: "#1E5B8A", stroke: "#FFFFFF", strokePt: 0.5 });
  for (let c = 2; c < 12; c++) {
    const ld = assay.logDoses[c]!;
    b.ellipse(xOfLog(ld), yOfPct(assay.colMeans[c]), 1.2, 1.2, { fill: "#1E5B8A", stroke: "#FFFFFF", strokePt: 0.5 });
  }

  // Highlighted well D7 point + label identifying its plate coordinate
  const d7PlotX = xOfLog(assay.logDoses[6]!);
  const d7PlotY = yOfPct(d7Val);
  b.ellipse(d7PlotX, d7PlotY, 1.85, 1.85, { fill: "#D97706", stroke: INK, strokePt: 0.6, name: "Point D7" });
  b.text([d7PlotX + 2.8, d7PlotY - 1.6], [R("D7", { bold: true, ink: "#B45309" })], null, 7);

  // IC50 readout inside clean upper-right space
  b.text([166.5, 27.5], [R("IC", { bold: true, ink: "#1E5B8A" }), R("50", { bold: true, baseline: "sub", ink: "#1E5B8A" }), R(" = 0.30 µM", { bold: true, ink: "#1E5B8A" })], null, 7, "right");

  return validateDoc(b.doc);
}

// =========================================================================================
// Exported Showcase Registry & Backward-Compatible Template Exports
// =========================================================================================
export const SHOWCASE_STARTERS: ShowcaseStarter[] = [
  {
    id: "cart-synapse",
    title: "CAR-T immune synapse & TCR signaling",
    subtitle: "Cell–cell contact magnified into opposing 3D bilayers with CAR & TCR lanes",
    preset: "nature-2col",
    presetLabel: "Nature 2-col",
    sizeLabel: "183 × 100 mm",
    mode: "pathway",
    build: buildCartSynapse,
  },
  {
    id: "drug-mechanism",
    title: "Drug mechanism & viability",
    subtitle: "Membrane kinase inhibition paired with a 96-well map & IC₅₀ curve",
    preset: "nature-2col",
    presetLabel: "Nature 2-col",
    sizeLabel: "183 × 132 mm",
    mode: "plate",
    build: buildDrugMechanism,
  },
  {
    id: "mouse-biodistribution",
    title: "Mouse dosing & organ biodistribution",
    subtitle: "In vivo cohort timeline & 3D organs aligned to tissue concentration dots",
    preset: "cell-2col",
    presetLabel: "Cell 2-col",
    sizeLabel: "174 × 88 mm",
    mode: "workflow",
    build: buildMouseBiodistribution,
  },
  {
    id: "intracellular-signaling",
    title: "Intracellular signaling & gene expression",
    subtitle: "Membrane receptor cascade into a lavender nuclear arc, B-DNA & ribosome",
    preset: "cell-graphical-abstract",
    presetLabel: "Cell Graphical Abstract",
    sizeLabel: "101.6 × 101.6 mm",
    mode: "pathway",
    build: buildIntracellularSignaling,
  },
  {
    id: "viral-innate",
    title: "Viral entry & innate sensing",
    subtitle: "Endocytic adenovirus uptake, uncoated DNA sensing & IFN transcription",
    preset: "nature-2col",
    presetLabel: "Nature 2-col",
    sizeLabel: "183 × 96 mm",
    mode: "pathway",
    build: buildViralInnate,
  },
  {
    id: "assay-dose-response",
    title: "96-well assay & dose response",
    subtitle: "Instrumentation, beveled 96-well plate & linked individual-well IC₅₀ plot",
    preset: "cell-2col",
    presetLabel: "Cell 2-col",
    sizeLabel: "174 × 98 mm",
    mode: "plate",
    build: buildAssayDoseResponse,
  },
];

/** Default studio templates: starts on `drug-mechanism` (3-panel Nature plate) followed by all 5 other showcases. */
export const TEMPLATES: TemplateInfo[] = [
  SHOWCASE_STARTERS[1],
  SHOWCASE_STARTERS[0],
  SHOWCASE_STARTERS[2],
  SHOWCASE_STARTERS[3],
  SHOWCASE_STARTERS[4],
  SHOWCASE_STARTERS[5],
].map((s) => ({
  id: s.id,
  title: s.title,
  mode: s.mode,
  preset: s.preset,
  blurb: s.subtitle,
  build: s.build,
}));

/** Legacy template ID aliases kept mapped cleanly so existing callers/deep links never fail. */
export const LEGACY_TEMPLATE_MAP: Record<string, string> = {
  "nature-plate": "drug-mechanism",
  "nature-multipanel": "drug-mechanism",
  "cart-tcr": "cart-synapse",
  "crispr-timeline": "intracellular-signaling",
};

export function resolveTemplateById(id: string): TemplateInfo | undefined {
  const canonicalId = LEGACY_TEMPLATE_MAP[id] ?? id;
  return TEMPLATES.find((t) => t.id === canonicalId);
}
