// Node factories and insertion edits. New nodes: name = id, visible, unlocked,
// opacity and scale 1, angle 0, empty creditIds except required assets (§7).
import { spineFrame } from "../bio/primitives";
import { mm3, roundAway } from "./canonical";
import { iconHeight, parentMap } from "./geometry";
import { JOURNAL_SPECS, artboardFor, themeFor } from "./registry";
import type {
  ColorEncoding, ColorRamp, ConnectorKind, ConnectorNode, Edit, FigSmithDocV1, GroupNode, IconNode, Id, LabwareKind, LabwareNode, MicroplateNode,
  Paint, ParametricDnaNode, ParametricMembraneNode, PlateFormat, Point, Preset, Run, SceneNode, ShapeNode, Spine, TextNode, Well,
} from "./types";
import type { CatalogIcon } from "../catalog/catalog";

export function uniqueId(doc: FigSmithDocV1, prefix: string): Id {
  let i = 1;
  while (`${prefix}-${i}` in doc.nodes) i++;
  return `${prefix}-${i}`;
}

const pose = (originMm: Point) => ({ originMm: [mm3(originMm[0]), mm3(originMm[1])] as Point, rotationDeg: 0, scale: 1 });
const base = (id: Id, creditIds: Id[] = []) => ({ id, name: id, visible: true, locked: false, opacity: 1, creditIds });

export function emptyDoc(documentId: Id, preset: Preset = "nature-2col", heightMm = 135, title = "Figure 1"): FigSmithDocV1 {
  return {
    schemaVersion: "figsmith-v1.0.0",
    documentId,
    title,
    journalPreset: preset,
    artboard: artboardFor(preset, heightMm),
    theme: themeFor("editorial"),
    layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: [] }],
    nodes: {},
    attribution: {},
    provenance: {},
    captionPanelRefs: null,
  };
}

/** Edits that insert `node` into a parent group (or the first unlocked layer). */
export function insertEdits(doc: FigSmithDocV1, node: SceneNode, parentId: Id | null = null, layerId?: Id): Edit[] {
  if (parentId) {
    const g = doc.nodes[parentId];
    if (g?.type === "group") return [{ op: "put", node }, { op: "put", node: { ...g, children: [...g.children, node.id] } }];
  }
  const target = layerId ?? doc.layers.find((l) => !l.locked)?.id ?? doc.layers[0].id;
  return [{ op: "put", node }, { op: "layers", layers: doc.layers.map((l) => (l.id === target ? { ...l, roots: [...l.roots, node.id] } : l)) }];
}

export function makeIcon(doc: FigSmithDocV1, icon: CatalogIcon, origin: Point, widthMm = 18): IconNode {
  const id = uniqueId(doc, "icon");
  return { ...base(id, [icon.id]), ...pose(origin), type: "icon", iconId: icon.id, widthMm, style: "original", overrides: {} };
}
export function iconSize(icon: CatalogIcon, widthMm: number): [number, number] {
  return [widthMm, iconHeight(widthMm, icon)];
}

export function arcSpine(width: number, sag: number): Spine {
  return { start: [0, mm3(sag)], segments: [{ c1: [mm3(width / 3), mm3(-sag / 3)], c2: [mm3((2 * width) / 3), mm3(-sag / 3)], end: [mm3(width), mm3(sag)] }], closed: false };
}
export function lineSpine(width: number): Spine {
  return { start: [0, 0], segments: [{ c1: [mm3(width / 3), 0], c2: [mm3((2 * width) / 3), 0], end: [mm3(width), 0] }], closed: false };
}

export function makeMembrane(doc: FigSmithDocV1, origin: Point, widthMm = 80, sagMm = 8): ParametricMembraneNode {
  const id = uniqueId(doc, "membrane");
  return { ...base(id), ...pose(origin), type: "parametric_membrane", spine: arcSpine(widthMm, sagMm), thicknessMm: 5, headRadiusMm: 0.55, spacingMm: 1.3, head: "slot1", tail: "#CBD5E1", docks: [] };
}
export function makeDna(doc: FigSmithDocV1, origin: Point, lengthMm = 50): ParametricDnaNode {
  const id = uniqueId(doc, "dna");
  return { ...base(id), ...pose(origin), type: "parametric_dna", spine: lineSpine(lengthMm), pitchMm: 16, amplitudeMm: 3.2, phaseDeg: 130, bpPerTurn: 10.5, rungs: true, strands: ["slot2", "slot3"] };
}
export function makePlate(
  doc: FigSmithDocV1,
  origin: Point,
  format: PlateFormat = 96,
  widthMm = 42,
  wells?: Well[],
  opts?: { colorEncoding?: ColorEncoding; colorRamp?: ColorRamp; showColorbar?: boolean; units?: string },
): MicroplateNode {
  const id = uniqueId(doc, "plate");
  const node: MicroplateNode = {
    ...base(id),
    ...pose(origin),
    type: "microplate",
    format,
    widthMm,
    wells: wells ?? Array.from({ length: format }, () => ({ value: null, status: "missing" as const, fill: null })),
    sourceId: null,
  };
  if (opts?.colorEncoding && opts.colorEncoding !== "categorical") node.colorEncoding = opts.colorEncoding;
  if (opts?.colorRamp) node.colorRamp = opts.colorRamp;
  if (opts?.showColorbar !== undefined) node.showColorbar = opts.showColorbar;
  if (opts?.units !== undefined) node.units = opts.units;
  return node;
}
export function makeLabware(doc: FigSmithDocV1, origin: Point, kind: LabwareKind = "tube"): LabwareNode {
  const id = uniqueId(doc, kind);
  const [w, h] = kind === "dish" ? [22, 8] : kind === "flask" ? [14, 18] : kind === "beaker" ? [12, 14] : kind === "syringe" ? [5, 22] : [7, 20];
  return { ...base(id), ...pose(origin), type: "labware", kind, widthMm: w, heightMm: h, fraction: 0.55, liquid: "slot1" };
}
export function makeText(doc: FigSmithDocV1, origin: Point, runs: Run[] | string, fontPt?: number, align: TextNode["align"] = "left"): TextNode {
  const id = uniqueId(doc, "text");
  const r: Run[] = typeof runs === "string" ? [{ text: runs, bold: false, italic: false, baseline: "normal", ink: "#000000" }] : runs;
  return { ...base(id), ...pose(origin), type: "text", runs: r, fontPt: fontPt ?? JOURNAL_SPECS[doc.journalPreset].bodyPt, align };
}
export function makeShape(doc: FigSmithDocV1, origin: Point, kind: ShapeNode["kind"], w: number, h: number): ShapeNode {
  const id = uniqueId(doc, kind);
  return { ...base(id), ...pose(origin), type: "shape", kind, widthMm: w, heightMm: h, radiusMm: kind === "rect" ? Math.min(1.5, w / 2, h / 2) : 0, fill: kind === "line" ? null : "#F1F5F9", stroke: "stroke", strokePt: 0.75 };
}
export function makeConnector(
  doc: FigSmithDocV1,
  from: { nodeId: Id; port: Id },
  to: { nodeId: Id; port: Id },
  kind: ConnectorKind = "activation",
  route: ConnectorNode["route"] = "straight",
  opts?: { bendMm?: number; badge?: string; strokePt?: number; stroke?: Paint },
): ConnectorNode {
  const id = uniqueId(doc, "connector");
  const node: ConnectorNode = {
    ...base(id),
    type: "connector",
    from,
    to,
    kind,
    route,
    stroke: opts?.stroke ?? "stroke",
    strokePt: opts?.strokePt ?? 0.65,
  };
  if (opts?.bendMm !== undefined) node.bendMm = opts.bendMm;
  if (opts?.badge !== undefined && opts.badge.length > 0) node.badge = opts.badge;
  return node;
}
export function makePanel(doc: FigSmithDocV1, origin: Point, w: number, h: number, letter: string): GroupNode {
  const id = uniqueId(doc, "panel");
  return { ...base(id), ...pose(origin), type: "group", children: [], panel: { frame: { x: 0, y: 0, w: mm3(w), h: mm3(h) }, letter, labelPt: JOURNAL_SPECS[doc.journalPreset].labelPt, offsetMm: [1.5, 4] } };
}

/** Row-major multi-panel plate (create_journal_plate semantics). */
export function plateGrid(doc: FigSmithDocV1, rows: number, cols: number, marginMm: number, gapMm: number): GroupNode[] {
  const spec = JOURNAL_SPECS[doc.journalPreset];
  const W = doc.artboard.widthMm, H = doc.artboard.heightMm;
  const cw = (W - 2 * marginMm - (cols - 1) * gapMm) / cols;
  const ch = (H - 2 * marginMm - (rows - 1) * gapMm) / rows;
  const out: GroupNode[] = [];
  let k = 0;
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const x = marginMm + c * (cw + gapMm), y = marginMm + r * (ch + gapMm);
      const letter = spec.labelCase === "upper" ? String.fromCharCode(65 + k) : String.fromCharCode(97 + k);
      const id = `panel-${k + 1}`;
      out.push({ ...base(id), ...pose([x, y]), type: "group", children: [], panel: { frame: { x: 0, y: 0, w: mm3(cw), h: mm3(ch) }, letter, labelPt: spec.labelPt, offsetMm: [1.5, 4] } });
      k++;
    }
  }
  return out;
}

/**
 * Re-derive every docked receptor pose from its membrane (§3): membrane_mid on the
 * curve at t × length, extracellular (icon up) along the chosen normal.
 */
export function reseatDockEdits(doc: FigSmithDocV1, membraneId: Id, membraneOverride?: ParametricMembraneNode): Edit[] {
  const m = membraneOverride ?? doc.nodes[membraneId];
  if (!m || m.type !== "parametric_membrane") return [];
  const out: Edit[] = [];
  const pm = parentMap(doc);
  const mr = (m.rotationDeg * Math.PI) / 180;
  const mc = Math.cos(mr) * m.scale, ms = Math.sin(mr) * m.scale;
  const toParent = (p: Point): Point => [mc * p[0] - ms * p[1] + m.originMm[0], ms * p[0] + mc * p[1] + m.originMm[1]];
  const rotVec = (v: Point): Point => [Math.cos(mr) * v[0] - Math.sin(mr) * v[1], Math.sin(mr) * v[0] + Math.cos(mr) * v[1]];
  for (const d of m.docks) {
    const icon = doc.nodes[d.iconId];
    if (!icon || icon.type !== "icon" || icon.locked) continue;
    if (pm.get(icon.id)?.parent !== pm.get(membraneId)?.parent) continue;
    const credit = doc.attribution[icon.iconId];
    const port = credit?.ports.find((p) => p.name === "membrane_mid") ?? { x: (credit?.viewBox[0] ?? 128) / 2, y: (credit?.viewBox[1] ?? 128) / 2 };
    const k = (icon.widthMm / (credit?.viewBox[0] ?? 128)) * icon.scale;
    const f = spineFrame(m.spine, d.t);
    const p = toParent(f.p);
    let n = rotVec(f.normal);
    if (d.side === "right") n = [-n[0], -n[1]];
    // Icon "up" (0,−1) rotated by θ (clockwise, y-down) becomes (sinθ, −cosθ) = n.
    let theta = (Math.atan2(n[0], -n[1]) * 180) / Math.PI;
    theta = roundAway(theta, 3);
    if (theta >= 180) theta -= 360;
    const t = (theta * Math.PI) / 180;
    const px = port.x * k, py = port.y * k;
    const origin: Point = [mm3(p[0] - (Math.cos(t) * px - Math.sin(t) * py)), mm3(p[1] - (Math.sin(t) * px + Math.cos(t) * py))];
    if (origin[0] !== icon.originMm[0] || origin[1] !== icon.originMm[1] || theta !== icon.rotationDeg) out.push({ op: "put", node: { ...icon, originMm: origin, rotationDeg: theta } });
  }
  return out;
}
