// Starter templates: 3 instant synthetic examples + all 30 curated V1.0 starter
// `.figsmith` templates loaded from `public/templates/index.json` (10 Manuscript Plates,
// 10 Pathways & Mechanisms, 10 Workflows & Graphical Abstracts).
import { oklabToHex, hexToOklab } from "../color/color";
import { creditFor, iconById } from "../catalog/catalog";
import { mm3, parseStrict } from "../scene/canonical";
import { applyEdits } from "../scene/store";
import {
  emptyDoc,
  insertEdits,
  makeConnector,
  makeDna,
  makeIcon,
  makeLabware,
  makeMembrane,
  makePlate,
  makeShape,
  makeText,
  plateGrid,
  reseatDockEdits,
} from "../scene/factory";
import { validateDoc } from "../scene/validate";
import type { Edit, FigSmithDocV1, Hex, Id, PlateFormat, Point, Run, SceneNode, Well } from "../scene/types";

export type StudioMode = "plate" | "pathway" | "workflow";
export type TemplateInfo = { id: string; title: string; mode: StudioMode; preset: string; blurb: string; build: () => FigSmithDocV1 };

export type CuratedTemplateEntry = {
  documentId: string;
  file: string;
  title: string;
  mode: "manuscript-plate" | "pathway" | "workflow-abstract";
  journalPreset: string;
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

export function curatedModeToStudioMode(m: CuratedTemplateEntry["mode"]): StudioMode {
  if (m === "manuscript-plate") return "plate";
  if (m === "pathway") return "pathway";
  return "workflow";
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
      return (await resp.json()) as CuratedTemplatesIndex;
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

const resolve = (id: Id) => creditFor(id);

class Builder {
  doc: FigSmithDocV1;
  constructor(doc: FigSmithDocV1) {
    this.doc = doc;
  }
  apply(edits: Edit[]) {
    this.doc = applyEdits(this.doc, edits, resolve);
  }
  add<T extends SceneNode>(node: T, parent: Id | null = null): T {
    this.apply(insertEdits(this.doc, node, parent));
    return node;
  }
  icon(iconId: string, origin: Point, widthMm: number, parent: Id | null = null) {
    const icon = iconById(iconId);
    if (!icon) return null;
    return this.add(makeIcon(this.doc, icon, origin, widthMm), parent);
  }
  text(origin: Point, runs: Run[] | string, parent: Id | null = null, fontPt?: number, align: "left" | "center" | "right" = "left") {
    return this.add(makeText(this.doc, origin, runs, fontPt, align), parent);
  }
}

const R = (text: string, o: Partial<Run> = {}): Run => ({ text, bold: false, italic: false, baseline: "normal", ink: "#000000", ...o });

/** Deterministic synthetic dose-response-like plate with an explicit missing well. */
export function syntheticWells(format: PlateFormat, lowHex: Hex, highHex: Hex): Well[] {
  const cols = format === 96 ? 12 : format === 384 ? 24 : format === 48 ? 8 : format === 24 ? 6 : format === 12 ? 4 : 3;
  const lo = hexToOklab(lowHex), hi = hexToOklab(highHex);
  let seed = 0x5eedb10;
  const rnd = () => ((seed = (seed * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff);
  return Array.from({ length: format }, (_, i) => {
    if (i === 29 && format === 96) return { value: null, status: "missing" as const, fill: null };
    if (i === 70 && format === 96) return { value: null, status: "overflow" as const, fill: null };
    const col = i % cols;
    const v = Math.round((1 / (1 + Math.exp(-(col - cols / 2) * 0.9)) * 0.9 + rnd() * 0.1) * 1000) / 1000;
    const mix = (a: number, b: number) => a + (b - a) * v;
    return { value: v, status: "ok" as const, fill: oklabToHex([mix(lo[0], hi[0]), mix(lo[1], hi[1]), mix(lo[2], hi[2])]) };
  });
}

function natureMultiPanel(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("nature-plate-example", "nature-2col", 135, "Synthetic example · Nature 2-column multi-panel plate"));
  const panels = plateGrid(b.doc, 2, 3, 4, 4);
  panels.forEach((p) => b.add(p));
  const [pa, pb, pc, pd] = panels.map((p) => p.id);
  const fw = panels[0].panel!.frame.w;
  b.text([4, 9.5], [R("Receptor docking", { bold: true })], pa);
  const mem = b.add({ ...makeMembrane(b.doc, [3, 30], fw - 6, 5), docks: [] }, pa);
  const rec = b.icon("niaid_651", [fw / 2 - 6, 16], 12, pa);
  if (rec) {
    const m2 = { ...mem, docks: [{ iconId: rec.id, t: 0.5, gapMm: 3.5, side: "left" as const }] };
    b.apply([{ op: "put", node: m2 }]);
    b.apply(reseatDockEdits(b.doc, mem.id));
  }
  b.text([4, 52], [R("Extracellular", { ink: "#475569" })], pa);
  b.text([4, 9.5], [R("96-well viability", { bold: true }), R(" (synthetic)", { ink: "#475569" })], pb);
  b.add(
    makePlate(b.doc, [4, 15], 96, fw - 8, syntheticWells(96, "#EFF6FF", "#1D4ED8"), {
      colorEncoding: "continuous",
      colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 1 },
    }),
    pb,
  );
  b.text([4, 55], [R("IC"), R("50", { baseline: "sub" }), R(" = 2.1 µM")], pb);
  b.text([4, 9.5], [R("B-DNA · 10.5 bp/turn", { bold: true })], pc);
  b.add({ ...makeDna(b.doc, [4, 32], fw - 8), pitchMm: 12, amplitudeMm: 3 }, pc);
  b.text([4, 52], [R("Minor groove phase 130°", { ink: "#475569" })], pc);
  b.text([4, 9.5], [R("Dosing workflow", { bold: true })], pd);
  const syr = b.icon("healthicons_devices_syringe", [5, 22], 12, pd);
  const mouse = b.icon("bioicons_community_ben_murrell_mouse", [fw - 27, 22], 22, pd);
  if (syr && mouse) b.add(makeConnector(b.doc, { nodeId: syr.id, port: "E" }, { nodeId: mouse.id, port: "W" }, "activation"), pd);
  b.text([4, 52], [R("i.p. 10 mg kg"), R("−1", { baseline: "super" })], pd);
  return b.doc;
}

function cartPathway(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("cart-tcr-pathway", "nature-2col", 120, "Synthetic example · CAR-T / TCR signaling pathway"));
  const W = b.doc.artboard.widthMm;
  b.text([6, 10], [R("CAR-T / TCR signaling", { bold: true })], null, 9);
  const apc = b.icon("reactome_r_ico_012426", [10, 14], 20);
  const ag = b.icon("reactome_r_ico_012427", [50, 22], 9);
  const ab = b.icon("bioicons_servier_servier_antibody_1", [128, 16], 13);
  b.text([142, 30], [R("anti-PD-1", { italic: false })]);
  const mem = b.add(makeMembrane(b.doc, [4, 40], W - 8, 6));
  const tcr = b.icon("niaid_651", [60, 34], 14);
  const pd1 = b.icon("reactome_r_ico_012594", [120, 34], 8);
  if (tcr && pd1) {
    b.apply([
      {
        op: "put",
        node: {
          ...(b.doc.nodes[mem.id] as typeof mem),
          docks: [
            { iconId: tcr.id, t: 0.36, gapMm: 4, side: "left" as const },
            { iconId: pd1.id, t: 0.66, gapMm: 3, side: "left" as const },
          ].sort((a, c) => a.t - c.t),
        },
      },
    ]);
    b.apply(reseatDockEdits(b.doc, mem.id));
  }
  const lck = b.text([44, 62], [R("LCK")]);
  const zap = b.text([74, 62], [R("ZAP70")]);
  b.text([84, 57], [R("+P", { bold: true, ink: "#B91C1C" })], null, 7);
  const lat = b.text([104, 62], [R("LAT")]);
  const plc = b.text([74, 76], [R("PLCγ1")]);
  const ca = b.text([104, 76], [R("Ca"), R("2+", { baseline: "super" })]);
  const nfat = b.text([128, 76], [R("NFAT")]);
  const shp = b.text([142, 62], [R("SHP2")]);
  const conn = (a: Id, ap: string, c: Id, cp: string, kind: Parameters<typeof makeConnector>[3] = "activation") =>
    b.add(makeConnector(b.doc, { nodeId: a, port: ap }, { nodeId: c, port: cp }, kind));
  conn(lck.id, "E", zap.id, "W");
  conn(zap.id, "E", lat.id, "W");
  conn(lat.id, "S", plc.id, "N", "activation");
  conn(plc.id, "E", ca.id, "W");
  conn(ca.id, "E", nfat.id, "W");
  conn(shp.id, "W", lat.id, "E", "inhibition");
  if (apc && ag) conn(apc.id, "E", ag.id, "W", "binding");
  void ab;
  const nuc = b.add({ ...makeShape(b.doc, [110, 86], "ellipse", 60, 28), fill: "#F8FAFC", stroke: "slot2", strokePt: 1 });
  b.add({ ...makeDna(b.doc, [120, 100], 40), pitchMm: 8, amplitudeMm: 1.8 });
  b.text([140, 94], [R("IL2", { italic: true }), R(" transcription")], null, 7, "center");
  conn(nfat.id, "S", nuc.id, "N", "transport");
  b.text([6, 116], [R("Synthetic schematic for illustration; not a curated pathway model.", { ink: "#475569" })], null, 6);
  return b.doc;
}

function crisprTimeline(): FigSmithDocV1 {
  const b = new Builder(emptyDoc("crispr-timeline", "cell-graphical-abstract", 101.6, "Synthetic example · CRISPR experimental timeline & 96-well assay"));
  b.text([4, 8], [R("CRISPR knockout screen", { bold: true })], null, 9);
  const axisY = 44;
  b.add({ ...makeShape(b.doc, [6, axisY], "line", 89.6, 0), strokePt: 1 });
  const steps: { x: number; day: string; label: string; icon: string | null; lab?: "tube" | "flask" }[] = [
    { x: 6, day: "Day 0", label: "gRNA design", icon: "bioicons_community_marcel_tisch_crispr_plasmid" },
    { x: 30, day: "Day 2", label: "Cas9 RNP", icon: "bioicons_community_marcel_tisch_crispr_cas9" },
    { x: 54, day: "Day 4", label: "Transfect", icon: null, lab: "tube" },
    { x: 78, day: "Day 7", label: "Expand", icon: null, lab: "flask" },
  ];
  const ids: Id[] = [];
  for (const s of steps) {
    b.add({ ...makeShape(b.doc, [mm3(s.x + 7.5), axisY - 1.5], "line", 0, 3), strokePt: 1 });
    b.text([s.x + 8, axisY + 6], [R(s.day, { bold: true })], null, 7, "center");
    b.text([s.x + 8, axisY + 11], [R(s.label)], null, 7, "center");
    if (s.icon) {
      const n = b.icon(s.icon, [s.x + 1, 18], 14);
      if (n) ids.push(n.id);
    } else if (s.lab) {
      const lw = makeLabware(b.doc, [s.x + 4, 18], s.lab);
      ids.push(b.add(lw).id);
    }
  }
  for (let i = 0; i + 1 < ids.length; i++) b.add(makeConnector(b.doc, { nodeId: ids[i], port: "E" }, { nodeId: ids[i + 1], port: "W" }, "activation"));
  b.text([6, 62], [R("Day 14 · viability readout", { bold: true }), R(" (synthetic values)", { ink: "#475569" })], null, 7);
  b.add(
    makePlate(b.doc, [6, 66], 96, 46, syntheticWells(96, "#ECFDF5", "#047857"), {
      colorEncoding: "continuous",
      colorRamp: { low: "#ECFDF5", high: "#047857", min: 0, max: 1 },
    }),
  );
  const tube = b.add({ ...makeLabware(b.doc, [64, 70], "syringe") });
  b.text([72, 74], [R("Puromycin")], null, 7);
  b.text([72, 80], [R("2 µg mL"), R("−1", { baseline: "super" })], null, 7);
  void tube;
  return b.doc;
}

export const TEMPLATES: TemplateInfo[] = [
  { id: "nature-multipanel", title: "Nature 2-col multi-panel manuscript plate", mode: "plate", preset: "nature-2col", blurb: "Lettered 2×3 plate: docked receptor, 96-well heatmap, B-DNA, dosing workflow, two empty BioSuite drop frames.", build: natureMultiPanel },
  { id: "cart-tcr", title: "CAR-T / TCR signaling pathway", mode: "pathway", preset: "nature-2col", blurb: "Curved bilayer with docked receptors, SBGN activation/inhibition/transport arrows, +P, Ca²⁺, italic IL2.", build: cartPathway },
  { id: "crispr-timeline", title: "CRISPR experimental timeline & 96-well assay", mode: "workflow", preset: "cell-graphical-abstract", blurb: "Cell 1200×1200 px graphical abstract: timeline, labware, connected steps and a synthetic plate readout.", build: crisprTimeline },
];
