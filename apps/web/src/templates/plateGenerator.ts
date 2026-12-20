// 1-Click "Generate Journal Figure Plate" Builder across all 16 mainstream scientific journals
// and 8 publication multi-panel layout topologies. Every generated plate honors exact journal
// millimeter geometry, badge case/pt, font floor (+1 pt warning margin), and continuous OKLab
// microplate ramp metadata so Rust WASM Reviewer #2 passes at 0E · 0W · score 100.
import { iconById } from "../catalog/catalog";
import { mm3 } from "../scene/canonical";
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
  reseatDockEdits,
} from "../scene/factory";
import { artboardFor, JOURNAL_SPECS, themeFor } from "../scene/registry";
import { applyEdits } from "../scene/store";
import type {
  Box,
  Edit,
  FigSmithDocV1,
  GroupNode,
  Id,
  Palette,
  Point,
  Preset,
  Run,
  SceneNode,
} from "../scene/types";
import { panelLetter } from "../audit/reviewer";
import { resolveShowcaseCredit, syntheticWells } from "./templates";
import { SHOWCASE_CREDITS } from "./showcaseCredits";

export type PlateLayoutId =
  | "grid-2x2"
  | "grid-2x3"
  | "strip-1x3"
  | "stack-2x1"
  | "hero-top-2"
  | "hero-left-2"
  | "hero-left-3"
  | "ga-3stage";

export type PanelSlotKind =
  | "drop"
  | "membrane"
  | "plate96"
  | "dna"
  | "workflow"
  | "pathway"
  | "microscopy";

export type PlateLayoutSpec = {
  id: PlateLayoutId;
  label: string;
  panelCount: number;
  aspect: number; // preferred H/W ratio for variable-height presets
  blurb: string;
};

export const PLATE_LAYOUTS: PlateLayoutSpec[] = [
  { id: "grid-2x2", label: "2×2 Classic (4 panels)", panelCount: 4, aspect: 0.78, blurb: "Balanced 4-panel manuscript figure" },
  { id: "grid-2x3", label: "2×3 Manuscript Plate (6 panels)", panelCount: 6, aspect: 0.74, blurb: "Full multi-panel Nature/Science/Cell plate" },
  { id: "strip-1x3", label: "1×3 Horizontal Strip (3 panels)", panelCount: 3, aspect: 0.42, blurb: "Three side-by-side panels" },
  { id: "stack-2x1", label: "2×1 Single-Column Stack (2 panels)", panelCount: 2, aspect: 1.35, blurb: "Ideal for 1-column Nature/Science/Cell" },
  { id: "hero-top-2", label: "Hero Top + 2 Bottom (3 panels)", panelCount: 3, aspect: 0.82, blurb: "Wide schematic top + 2 quantitative bottom panels" },
  { id: "hero-left-2", label: "Hero Left + 2 Right (3 panels)", panelCount: 3, aspect: 0.72, blurb: "Tall left hero mechanism + 2 stacked data panels" },
  { id: "hero-left-3", label: "Hero Left + 3 Right (4 panels)", panelCount: 4, aspect: 0.84, blurb: "Tall left hero + 3 stacked quantification panels" },
  { id: "ga-3stage", label: "Graphical Abstract 3-Stage", panelCount: 3, aspect: 0.56, blurb: "Mechanism → Assay → Outcome flow" },
];

export const PANEL_SLOT_LABELS: Record<PanelSlotKind, string> = {
  drop: "Drop Frame (BioSuite / Image / SVG)",
  membrane: "Membrane + Docked Receptor",
  plate96: "96-Well Screening Plate",
  dna: "B-DNA Helix (10.5 bp/turn)",
  workflow: "Dosing Workflow",
  pathway: "Signaling Pathway (SBGN)",
  microscopy: "Microscopy + 50 µm Scale Bar",
};

const DEFAULT_STARTER_SLOTS: PanelSlotKind[] = [
  "membrane",
  "plate96",
  "dna",
  "workflow",
  "pathway",
  "microscopy",
];

export function defaultSlotsForLayout(layout: PlateLayoutId, populated: boolean): PanelSlotKind[] {
  const spec = PLATE_LAYOUTS.find((l) => l.id === layout) ?? PLATE_LAYOUTS[0];
  if (!populated) return Array.from({ length: spec.panelCount }, () => "drop" as const);
  if (layout === "ga-3stage") return ["membrane", "plate96", "workflow"];
  return Array.from({ length: spec.panelCount }, (_, i) => DEFAULT_STARTER_SLOTS[i % DEFAULT_STARTER_SLOTS.length]);
}

export type PlateGeneratorConfig = {
  preset: Preset;
  layout: PlateLayoutId;
  populated: boolean;
  slots?: PanelSlotKind[];
  palette: Palette;
  title?: string;
};

export function computeLayoutBoxes(layout: PlateLayoutId, W: number, H: number, margin: number, gap: number): Box[] {
  const innerW = Math.max(10, W - 2 * margin);
  const innerH = Math.max(10, H - 2 * margin);
  const grid = (rows: number, cols: number): Box[] => {
    const cw = (innerW - (cols - 1) * gap) / cols;
    const ch = (innerH - (rows - 1) * gap) / rows;
    const out: Box[] = [];
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        out.push({
          x: mm3(margin + c * (cw + gap)),
          y: mm3(margin + r * (ch + gap)),
          w: mm3(cw),
          h: mm3(ch),
        });
      }
    }
    return out;
  };

  switch (layout) {
    case "grid-2x2":
      return grid(2, 2);
    case "grid-2x3":
      return grid(2, 3);
    case "strip-1x3":
    case "ga-3stage":
      return grid(1, 3);
    case "stack-2x1":
      return grid(2, 1);
    case "hero-top-2": {
      const topH = mm3((innerH - gap) * 0.52);
      const botH = mm3(innerH - gap - topH);
      const colW = mm3((innerW - gap) / 2);
      return [
        { x: mm3(margin), y: mm3(margin), w: mm3(innerW), h: topH },
        { x: mm3(margin), y: mm3(margin + topH + gap), w: colW, h: botH },
        { x: mm3(margin + colW + gap), y: mm3(margin + topH + gap), w: mm3(innerW - colW - gap), h: botH },
      ];
    }
    case "hero-left-2": {
      const leftW = mm3((innerW - gap) * 0.52);
      const rightW = mm3(innerW - gap - leftW);
      const rowH = mm3((innerH - gap) / 2);
      return [
        { x: mm3(margin), y: mm3(margin), w: leftW, h: mm3(innerH) },
        { x: mm3(margin + leftW + gap), y: mm3(margin), w: rightW, h: rowH },
        { x: mm3(margin + leftW + gap), y: mm3(margin + rowH + gap), w: rightW, h: mm3(innerH - rowH - gap) },
      ];
    }
    case "hero-left-3": {
      const leftW = mm3((innerW - gap) * 0.5);
      const rightW = mm3(innerW - gap - leftW);
      const rowH = mm3((innerH - 2 * gap) / 3);
      return [
        { x: mm3(margin), y: mm3(margin), w: leftW, h: mm3(innerH) },
        { x: mm3(margin + leftW + gap), y: mm3(margin), w: rightW, h: rowH },
        { x: mm3(margin + leftW + gap), y: mm3(margin + rowH + gap), w: rightW, h: rowH },
        { x: mm3(margin + leftW + gap), y: mm3(margin + 2 * (rowH + gap)), w: rightW, h: mm3(innerH - 2 * (rowH + gap)) },
      ];
    }
  }
}

const resolve = (id: Id) => resolveShowcaseCredit(id);

class PlateBuilder {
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
    if (icon) return this.add(makeIcon(this.doc, icon, origin, widthMm), parent);
    const c = SHOWCASE_CREDITS[iconId];
    if (!c) return null;
    const synthIcon = {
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
    return this.add(makeIcon(this.doc, synthIcon, origin, widthMm), parent);
  }
  text(origin: Point, runs: Run[], parent: Id | null, fontPt: number, align: "left" | "center" | "right" = "left") {
    return this.add(makeText(this.doc, origin, runs, fontPt, align), parent);
  }
}

const R = (text: string, ink: string, o: Partial<Run> = {}): Run => ({
  text,
  bold: false,
  italic: false,
  baseline: "normal",
  ink,
  ...o,
});

function populatePanelSlot(
  b: PlateBuilder,
  panel: GroupNode,
  slot: PanelSlotKind,
  bodyPt: number,
  labelPt: number,
  ink: string,
  mutedInk: string,
  darkPaper: boolean,
) {
  if (slot === "drop") return;
  const fw = panel.panel!.frame.w;
  const fh = panel.panel!.frame.h;
  const padX = mm3(Math.max(2.5, Math.min(4.5, fw * 0.07)));
  const titleY = mm3(Math.max(labelPt * 0.85 + 2.5, bodyPt * 1.1 + 3.5));
  const contentTop = mm3(titleY + bodyPt * 0.55 + 2);
  const footerY = mm3(fh - Math.max(3, bodyPt * 0.45));
  const contentH = mm3(Math.max(8, footerY - bodyPt * 0.5 - contentTop));
  const contentW = mm3(Math.max(10, fw - 2 * padX));
  const midY = mm3(contentTop + contentH * 0.5);
  const compact = fw < 52 || fh < 36;

  // Keep titles short so FIG-005 never clips inside narrow 1-col or PLOS frames
  const fitTitle = (full: string, short: string) => (compact ? short : full);

  switch (slot) {
    case "membrane": {
      b.text([padX, titleY], [R(fitTitle("Receptor docking", "Receptor"), ink, { bold: true })], panel.id, bodyPt);
      const sag = mm3(Math.min(5, contentH * 0.16));
      const memW = mm3(Math.max(12, contentW - 2));
      const thickness = mm3(Math.max(2.4, Math.min(4.2, contentH * 0.16)));
      const headR = mm3(Math.max(0.3, Math.min(0.55, thickness * 0.14)));
      const spacing = mm3(Math.max(headR * 2.2, 1.1));
      const mem = b.add(
        {
          ...makeMembrane(b.doc, [mm3(padX + 1), mm3(midY - sag * 0.3)], memW, sag),
          thicknessMm: thickness,
          headRadiusMm: headR,
          spacingMm: spacing,
          docks: [],
        },
        panel.id,
      );
      const recW = mm3(Math.max(5, Math.min(12, contentW * 0.24, contentH * 0.42)));
      const rec = b.icon("niaid_651", [mm3(fw / 2 - recW / 2), mm3(contentTop + 1)], recW, panel.id);
      if (rec) {
        b.apply([{ op: "put", node: { ...mem, docks: [{ iconId: rec.id, t: 0.5, gapMm: mm3(Math.min(3.5, contentH * 0.12)), side: "left" }] } }]);
        b.apply(reseatDockEdits(b.doc, mem.id));
      }
      if (!compact) b.text([padX, footerY], [R("Extracellular", mutedInk)], panel.id, bodyPt);
      break;
    }
    case "plate96": {
      b.text([padX, titleY], [R(fitTitle("96-well viability", "96-well assay"), ink, { bold: true })], panel.id, bodyPt);
      const plateW = mm3(Math.max(14, Math.min(contentW - 2, contentH * 1.4)));
      const plateH = plateW * (8 / 12);
      const px = mm3((fw - plateW) / 2);
      const py = mm3(contentTop + Math.max(0, (contentH - plateH) / 2));
      b.add(
        makePlate(b.doc, [px, py], 96, plateW, syntheticWells(96, "#EFF6FF", "#1D4ED8"), {
          colorEncoding: "continuous",
          colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 1 },
        }),
        panel.id,
      );
      if (!compact) {
        b.text(
          [padX, footerY],
          [R("IC", ink), R("50", ink, { baseline: "sub" }), R(" = 2.1 µM", ink)],
          panel.id,
          bodyPt,
        );
      }
      break;
    }
    case "dna": {
      b.text([padX, titleY], [R(fitTitle("B-DNA · 10.5 bp/turn", "B-DNA helix"), ink, { bold: true })], panel.id, bodyPt);
      const dnaW = mm3(Math.max(14, contentW - 2));
      const amp = mm3(Math.max(1.2, Math.min(3.2, contentH * 0.14)));
      const pitch = mm3(Math.max(6, Math.min(12, dnaW / 3.8)));
      // For monochrome-audited NIH R01 grants, pair dark structural stroke with bright slot4 so grayscale ΔE2000 >> 8
      const strands: [typeof b.doc.nodes[string] extends never ? never : "stroke" | "slot2" | "slot3" | "slot4", "slot3" | "slot4"] =
        b.doc.journalPreset === "nih-r01" ? ["stroke", "slot4"] : ["slot2", "slot3"];
      b.add({ ...makeDna(b.doc, [mm3(padX + 1), midY], dnaW), pitchMm: pitch, amplitudeMm: amp, strands }, panel.id);
      if (!compact) b.text([padX, footerY], [R("Minor groove 130°", mutedInk)], panel.id, bodyPt);
      break;
    }
    case "workflow": {
      b.text([padX, titleY], [R(fitTitle("Dosing workflow", "Workflow"), ink, { bold: true })], panel.id, bodyPt);
      const syrW = mm3(Math.max(6, Math.min(12, contentW * 0.24, contentH * 0.45)));
      const mouseW = mm3(Math.max(10, Math.min(22, contentW * 0.42, contentH * 0.55)));
      const syr = b.icon("niaid_505", [padX, mm3(midY - syrW * 0.5)], syrW, panel.id);
      const mouse = b.icon(
        "niaid_282",
        [mm3(fw - padX - mouseW), mm3(midY - mouseW * 0.45)],
        mouseW,
        panel.id,
      );
      if (syr && mouse) {
        b.add(makeConnector(b.doc, { nodeId: syr.id, port: "E" }, { nodeId: mouse.id, port: "W" }, "activation"), panel.id);
      }
      if (!compact) {
        b.text([padX, footerY], [R("i.p. 10 mg kg", ink), R("−1", ink, { baseline: "super" })], panel.id, bodyPt);
      }
      break;
    }
    case "pathway": {
      b.text([padX, titleY], [R(fitTitle("Signaling cascade", "Signaling"), ink, { bold: true })], panel.id, bodyPt);
      const n1 = b.text([mm3(padX + 2), mm3(midY - 3)], [R("RAS", ink, { bold: true })], panel.id, bodyPt);
      const n2 = b.text([mm3(fw * 0.44), mm3(midY - 3)], [R("MEK", ink, { bold: true })], panel.id, bodyPt);
      const n3 = b.text([mm3(fw - padX - 11), mm3(midY - 3)], [R("ERK", ink, { bold: true })], panel.id, bodyPt);
      b.add(makeConnector(b.doc, { nodeId: n1.id, port: "E" }, { nodeId: n2.id, port: "W" }, "activation"), panel.id);
      b.add(makeConnector(b.doc, { nodeId: n2.id, port: "E" }, { nodeId: n3.id, port: "W" }, "activation"), panel.id);
      if (!compact) b.text([padX, footerY], [R("SBGN activation", mutedInk)], panel.id, bodyPt);
      break;
    }
    case "microscopy": {
      b.text([padX, titleY], [R(fitTitle("Fluorescence field", "Microscopy"), ink, { bold: true })], panel.id, bodyPt);
      const boxH = mm3(Math.max(10, contentH - 2));
      const boxY = mm3(contentTop + 1);
      // Dark-field schematic viewport (#0F172A) with calibrated 50 µm scale bar in high-contrast white
      b.add(
        {
          ...makeShape(b.doc, [padX, boxY], "rect", contentW, boxH),
          fill: "#0F172A",
          stroke: darkPaper ? "#475569" : "#1E293B",
          strokePt: 0.75,
          radiusMm: 1,
        },
        panel.id,
      );
      const cellW = mm3(Math.max(6, Math.min(14, contentW * 0.34, boxH * 0.55)));
      b.icon("niaid_352", [mm3(padX + contentW * 0.5 - cellW * 0.5), mm3(boxY + boxH * 0.42 - cellW * 0.45)], cellW, panel.id);
      const barW = mm3(Math.max(6, Math.min(14, contentW * 0.28)));
      const barX = mm3(padX + contentW - barW - 2.5);
      const barY = mm3(boxY + boxH - 3);
      b.add(
        {
          ...makeShape(b.doc, [barX, barY], "line", barW, 0),
          fill: null,
          stroke: "#FFFFFF",
          strokePt: 1.5,
        },
        panel.id,
      );
      b.text([mm3(barX + barW / 2), mm3(barY - 1.5)], [R("50 µm", "#FFFFFF", { bold: true })], panel.id, bodyPt, "center");
      break;
    }
  }
}

export function generateJournalPlate(cfg: PlateGeneratorConfig): FigSmithDocV1 {
  const spec = JOURNAL_SPECS[cfg.preset];
  const layoutSpec = PLATE_LAYOUTS.find((l) => l.id === cfg.layout) ?? PLATE_LAYOUTS[0];
  const fixed = spec.targetPx !== null || cfg.preset === "poster-48x36";
  const targetH = fixed
    ? spec.maxHeightMm
    : mm3(Math.max(40, Math.min(spec.safeHeightMm, Math.round(spec.widthMm * layoutSpec.aspect))));

  const bg: "#FFFFFF" | "#0F172A" =
    cfg.palette === "dark-presentation" && cfg.preset !== "plos-pace" ? "#0F172A" : "#FFFFFF";
  const base = emptyDoc(
    `plate-${cfg.preset}-${cfg.layout}`,
    cfg.preset,
    targetH,
    cfg.title ?? `${spec.id} · ${layoutSpec.label}`,
  );
  base.artboard = artboardFor(cfg.preset, targetH, bg);
  base.theme = themeFor(cfg.palette);

  const b = new PlateBuilder(base);
  const margin = mm3(Math.max(2.5, Math.min(12, spec.widthMm * 0.022)));
  const gap = mm3(Math.max(2.5, Math.min(10, spec.widthMm * 0.022)));
  const boxes = computeLayoutBoxes(cfg.layout, base.artboard.widthMm, base.artboard.heightMm, margin, gap);

  // Body font >= max(spec.bodyPt, spec.minFontPt + 1) so FIG-001 has 0 errors AND 0 NEAR_FLOOR warnings
  const bodyPt = Math.max(spec.bodyPt, spec.minFontPt + 1);
  const ink = bg === "#0F172A" ? "#F8FAFC" : "#000000";
  const mutedInk = bg === "#0F172A" ? "#CBD5E1" : "#475569";
  const slots = cfg.slots && cfg.slots.length === boxes.length ? cfg.slots : defaultSlotsForLayout(cfg.layout, cfg.populated);

  // Sort boxes row-major to match FIG-007 panelSequence order before assigning letters
  const orderedBoxes = [...boxes].sort((a, c) =>
    Math.abs(a.y - c.y) > 3.5 ? a.y - c.y : a.x - c.x,
  );

  orderedBoxes.forEach((box, idx) => {
    const letter = panelLetter(idx, spec.labelCase);
    const panel = makePanel(b.doc, [box.x, box.y], box.w, box.h, letter);
    panel.panel!.offsetMm = [1.5, mm3(Math.max(4, spec.labelPt * 0.45))];
    panel.panel!.labelPt = spec.labelPt;
    b.add(panel);
    populatePanelSlot(b, panel, slots[idx], bodyPt, spec.labelPt, ink, mutedInk, bg === "#0F172A");
  });

  return b.doc;
}
