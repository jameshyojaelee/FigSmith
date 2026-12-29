// One-Click "Upgrade My Draft" PDF/SVG Deconstructor with DataCoordinateLock.
//
// Upgrades raw messy ggplot2 / matplotlib / Prism / Illustrator SVG drafts or existing
// FigSmithDocV1 documents to publication-grade journal standards while enforcing a
// zero-scientific-distortion invariant (`DataCoordinateLock`) on all data-bearing nodes.
//
// Pure TypeScript, zero runtime dependencies: runs identically in Browser and Node/Vitest.

import { deltaE2000, hexToLab, hexToRgb, isGreen, isRed, simulateHex } from "../color/color";
import { panelLetter } from "../audit/reviewer";
import { mm3 } from "../scene/canonical";
import { makeText, uniqueId } from "../scene/factory";
import {
  IDENTITY,
  apply,
  hasPose,
  localBox,
  localFlipMatrix,
  minScale,
  mul,
  parentMap,
  poseMatrix,
  worldBounds,
  worldMatrix,
  type Mat,
  type ParentMap,
} from "../scene/geometry";
import { JOURNAL_SPECS, PT_TO_MM, artboardFor, themeFor } from "../scene/registry";
import type {
  ArtboardBackground,
  Box,
  FigSmithDocV1,
  FillGradient,
  GroupNode,
  Hex,
  Id,
  Layer,
  Paint,
  PathAnchor,
  Point,
  Preset,
  Run,
  SceneNode,
  ShapeNode,
  SpeciesMode,
  TextNode,
  VectorPathNode,
} from "../scene/types";
import { validateDoc } from "../scene/validate";
import { createProposalBranch, type ProposalBranch } from "../state/ghostDiff";
import {
  parseIllustratorSvgToNodes,
  type ImportedBrushNode,
  type ImportedSceneNode,
  type VectorPathNodeSpec,
} from "./illustratorBridge";

export type JournalPreset = Preset;

export interface DraftUpgradeOptions {
  preset?: JournalPreset; // default "nature-2col"
  speciesMode?: "human_hgnc" | "mouse_mgi" | "bacterial" | "auto";
  applyOkabeIto?: boolean; // default true
  stripChartjunk?: boolean; // default true
  minFontPt?: number; // default 7.5
}

export interface DataCoordinateLockReport {
  lockedNodeIds: string[];
  verifiedZeroDrift: boolean;
  maxDriftMm: number;
  unverifiedReason?: string;
  clippedNodeIds?: string[];
  droppedSourceElements?: number;
}

export interface DraftUpgradeResult {
  upgradedDoc: FigSmithDocV1;
  proposal: ProposalBranch; // built via createProposalBranch from ../state/ghostDiff
  lockReport: DataCoordinateLockReport;
  changesSummary: string[];
  chartjunkRemovedCount: number;
  colorsRemappedCount: number;
  labelsUpgradedCount: number;
}

// ============================================================================
// Constants: Okabe-Ito Palette, Chartjunk Palettes, and Bio Nomenclature
// ============================================================================

const OKABE_ITO_PALETTE: readonly Hex[] = [
  "#0072B2", // Blue
  "#D55E00", // Vermillion
  "#009E73", // Bluish Green
  "#CC79A7", // Reddish Purple
  "#E69F00", // Orange
  "#56B4E9", // Sky Blue
] as const;

/** Extended 12-color CVD-safe qualitative palette (Okabe-Ito 6 + Tol Muted 6) so >6 series never merge. */
const EXTENDED_CVD_PALETTE: readonly Hex[] = [
  ...OKABE_ITO_PALETTE,
  "#332288", // Indigo
  "#882255", // Wine
  "#44AA99", // Teal
  "#88CCEE", // Cyan
  "#AA4499", // Purple
  "#117733", // Dark Green (distinct lightness)
] as const;

const OKABE_ITO_SET = new Set<string>(OKABE_ITO_PALETTE);
const EXTENDED_CVD_SET = new Set<string>(EXTENDED_CVD_PALETTE);

/** Neutral inks, slates, and papers that must never be recolored by Okabe-Ito remapping. */
const PROTECTED_NEUTRALS = new Set<string>([
  "#000000",
  "#0F172A",
  "#0D1017",
  "#111827",
  "#172033",
  "#1A1917",
  "#1E293B",
  "#233044",
  "#333333",
  "#334155",
  "#475569",
  "#64748B",
  "#94A3B8",
  "#CBD5E1",
  "#E2E8F0",
  "#F1F5F9",
  "#F8FAFC",
  "#FFFFFF",
]);

/** Explicit problematic red hues (matplotlib, ggplot2, ColorBrewer Set1, R base, Excel/Prism). */
const PROBLEMATIC_REDS = new Set<string>([
  "#FF0000",
  "#EE0000",
  "#DD0000",
  "#CC0000",
  "#C00000",
  "#B22222",
  "#E41A1C",
  "#E31A1C",
  "#D62728", // matplotlib tab:red
  "#F8766D", // ggplot2 hue_pal red/salmon
  "#FF3333",
  "#FF2222",
  "#FF4444",
  "#DC2626",
  "#EF4444",
  "#CB181D",
  "#EF3B2C",
  "#FB6A4A",
  "#D73027",
  "#A50026",
  "#E60000",
  "#FF1A1A",
]);

/** Explicit problematic green hues (matplotlib, ggplot2, ColorBrewer Set1, R base, Excel/Prism). */
const PROBLEMATIC_GREENS = new Set<string>([
  "#00FF00",
  "#00EE00",
  "#00DD00",
  "#00CC00",
  "#00BB00",
  "#00AA00",
  "#009900",
  "#008800",
  "#008000",
  "#00C000",
  "#00B050",
  "#4DAF4A", // ColorBrewer Set1 green
  "#2CA02C", // matplotlib tab:green
  "#00BA38", // ggplot2 hue_pal green
  "#33A02C",
  "#22C55E",
  "#16A34A",
  "#10B981",
  "#32CD32",
  "#7CFC00",
  "#00A651",
  "#1A9850",
  "#66BD63",
]);

/** Known chartjunk plot background fills (ggplot2 theme_gray, seaborn, white backdrops). */
const CHARTJUNK_BG_FILLS = new Set<string>([
  "#FFFFFF",
  "#EBEBEB",
  "#E5E5E5",
  "#F0F0F0",
  "#F2F2F2",
  "#F5F5F5",
  "#FAFAFA",
  "#EEEEEE",
  "#EDEDED",
  "#E8E8E8",
  "#EAEAF2", // seaborn darkgrid
  "#E0E0E0",
  "#D9D9D9",
]);

/** Known pale-gray / white interior gridline strokes. */
const CHARTJUNK_GRID_STROKES = new Set<string>([
  "#FFFFFF",
  "#F5F5F5",
  "#F2F2F2",
  "#F0F0F0",
  "#EEEEEE",
  "#EBEBEB",
  "#E5E5E5",
  "#E2E8F0",
  "#E0E0E0",
  "#DDDDDD",
  "#D9D9D9",
  "#D3D3D3",
  "#CCCCCC",
  "#C0C0C0",
  "#BEBEBE",
  "#B0B0B0",
  "#CBD5E1",
]);

const KNOWN_HUMAN_GENES = new Set<string>([
  "TP53", "BRCA1", "BRCA2", "KRAS", "NRAS", "HRAS", "BRAF", "EGFR", "ERBB2", "PIK3CA",
  "PTEN", "AKT1", "MYC", "RB1", "APC", "SMAD4", "CDKN2A", "CDK4", "CDK6", "MDM2", "ATM",
  "ATR", "CHEK2", "PALB2", "VHL", "IDH1", "IDH2", "TERT", "ALK", "ROS1", "MET", "RET",
  "FGFR1", "FGFR2", "FGFR3", "JAK2", "STAT3", "NOTCH1", "CTNNB1", "ARID1A", "NF1", "NF2",
  "CD274", "PDCD1", "CTLA4", "GAPDH", "ACTB", "VEGFA", "HIF1A", "MTOR", "ESR1", "AR",
  "BCL2", "BAX", "CASP3", "NFKB1", "STAT1", "TGFB1", "IFNG", "SOX2", "FOXP3", "CD8A",
]);

const KNOWN_MOUSE_GENES = new Set<string>([
  "Trp53", "Brca1", "Brca2", "Kras", "Nras", "Hras", "Braf", "Egfr", "Erbb2", "Pik3ca",
  "Pten", "Akt1", "Myc", "Rb1", "Apc", "Smad4", "Cdkn2a", "Mdm2", "Atm", "Vhl", "Idh1",
  "Rosa26", "Lgr5", "Sox2", "Oct4", "Pou5f1", "Nanog", "Pax6", "Foxp3", "Cd274", "Pdcd1",
  "Gapdh", "Actb", "Vegfa", "Hif1a", "Mtor",
]);

const KNOWN_SPECIES_PHRASES: readonly { pattern: RegExp; mode: "human_hgnc" | "mouse_mgi" | "bacterial" | "auto" }[] = [
  { pattern: /\b(?:E\.\s*coli|Escherichia\s+coli|B\.\s*subtilis|Bacillus\s+subtilis|P\.\s*aeruginosa|Pseudomonas\s+aeruginosa|S\.\s*aureus|Staphylococcus\s+aureus|M\.\s*tuberculosis)\b/i, mode: "bacterial" },
  { pattern: /\b(?:M\.\s*musculus|Mus\s+musculus)\b/i, mode: "mouse_mgi" },
  { pattern: /\b(?:H\.\s*sapiens|Homo\s+sapiens)\b/i, mode: "human_hgnc" },
  { pattern: /\b(?:S\.\s*cerevisiae|Saccharomyces\s+cerevisiae|D\.\s*melanogaster|Drosophila\s+melanogaster|C\.\s*elegans|Caenorhabditis\s+elegans|D\.\s*rerio|Danio\s+rerio|A\.\s*thaliana|Arabidopsis\s+thaliana)\b/i, mode: "auto" },
  { pattern: /\b(?:in\s+vivo|in\s+vitro|ex\s+vivo|in\s+situ|in\s+silico|de\s+novo|et\s+al\.|ad\s+libitum|per\s+se)\b/i, mode: "auto" },
];

const BACTERIAL_GENE_RE = /\b(?:recA|lacZ|lacI|gyrA|gyrB|rpoB|dnaA|ftsZ|ampR|kanR|tetR|araC|trpR|galK|hisD|leuB|metA|proA|uvrA|lexA|[a-z]{3}[A-Z][+-]?)\b/;
const BIO_EXTRA_TOKEN_RE = /\b(?:IC50|EC50|LD50|ED50|Kd|KD|Ki|Km|pKa|Vmax|EcoRI|EcoRV|BamHI|HindIII|XhoI|NotI|CreERT2|Ca2\+|Mg2\+|CO2|H2O|R\^2)\b/;
const DATA_NODE_NAME_RE = /(?:^|[\s_\-.])(data|point|marker|scatter|dot|series|curve|trace|plot|bar|violin|boxplot|box_plot|whisker|error|errorbar|errbar|signal|peak|kde|density|histogram|roc|km|kaplan|ribbon|ci)(?:$|[\s_\-.0-9])/i;
const REF_LINE_NAME_RE = /(?:^|[\s_\-.])(ref|thresh|threshold|fdr|cutoff|alpha|baseline|zero|y0|x0|limit|bound|sig|p05|ic50|ec50)(?:$|[\s_\-.0-9])/i;
const DUAL_AXIS_NAME_RE = /(?:twinx|secondary|right[\s_\-.]?axis|y2|dual[\s_\-.]?y)/i;
const BACKDROP_NAME_RE = /(?:^|[\s_\-.])(bg|backdrop|background|panel[\s_\-.]?bg|artboard[\s_\-.]?bg|canvas[\s_\-.]?bg|frame)(?:$|[\s_\-.0-9])/i;

const HEX6_RE = /^#[0-9A-F]{6}$/;
const PAINT_RE = /^(#[0-9A-F]{6}|slot[1-6]|stroke)$/;
const OUTER_MARGIN_MM = 4;
const ZERO_DRIFT_EPSILON_MM = 1e-6;

// ============================================================================
// Color Utilities
// ============================================================================

function normalizeHexOrNull(raw: string | null | undefined): Hex | null {
  if (!raw) return null;
  const s = raw.trim().toUpperCase();
  if (HEX6_RE.test(s)) return s;
  return null;
}

function sanitizePaint(raw: string | null | undefined, fallback: Paint | null): Paint | null {
  if (raw === null || raw === undefined) return fallback;
  const trimmed = raw.trim();
  if (trimmed === "stroke" || /^slot[1-6]$/.test(trimmed)) return trimmed as Paint;
  const upper = trimmed.toUpperCase();
  if (HEX6_RE.test(upper)) return upper;
  return fallback;
}

function isAchromaticNeutral(hex: Hex): boolean {
  const up = hex.toUpperCase();
  if (PROTECTED_NEUTRALS.has(up)) return true;
  const [r, g, b] = hexToRgb(up);
  const spread = Math.max(r, g, b) - Math.min(r, g, b);
  return spread <= 0.075; // ~19/255 chroma tolerance keeps grays/blacks/whites untouched
}

function isLightGrayOrWhite(hex: Hex): boolean {
  const up = hex.toUpperCase();
  if (CHARTJUNK_BG_FILLS.has(up)) return true;
  const [r, g, b] = hexToRgb(up);
  const maxC = Math.max(r, g, b);
  const minC = Math.min(r, g, b);
  return minC >= 0.78 && maxC - minC <= 0.08;
}

function isPaleGridStroke(hex: Hex): boolean {
  const up = hex.toUpperCase();
  if (CHARTJUNK_GRID_STROKES.has(up)) return true;
  const [r, g, b] = hexToRgb(up);
  const maxC = Math.max(r, g, b);
  const minC = Math.min(r, g, b);
  return minC >= 0.68 && maxC - minC <= 0.08;
}

function rgbToHueSatVal(hex: Hex): { h: number; s: number; v: number } {
  const [r, g, b] = hexToRgb(hex);
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const d = max - min;
  let h = 0;
  if (d > 1e-6) {
    if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) * 60;
    else if (max === g) h = ((b - r) / d + 2) * 60;
    else h = ((r - g) / d + 4) * 60;
  }
  const s = max === 0 ? 0 : d / max;
  return { h, s, v: max };
}

function classifyProblematicHue(hex: Hex): "red" | "green" | null {
  const up = hex.toUpperCase();
  if (OKABE_ITO_SET.has(up) || isAchromaticNeutral(up)) return null;
  if (PROBLEMATIC_REDS.has(up) || isRed(up)) return "red";
  if (PROBLEMATIC_GREENS.has(up) || isGreen(up)) return "green";
  const { h, s, v } = rgbToHueSatVal(up);
  if (s >= 0.45 && v >= 0.35) {
    if (h <= 18 || h >= 342) return "red";
    if (h >= 85 && h <= 155) return "green";
  }
  return null;
}

function minCvdDeltaE(a: Hex, b: Hex): number {
  const modes = ["protanopia", "deuteranopia"] as const;
  let minDe = Infinity;
  for (const mode of modes) {
    const de = deltaE2000(hexToLab(simulateHex(mode, a)), hexToLab(simulateHex(mode, b)));
    if (de < minDe) minDe = de;
  }
  return minDe;
}

// ============================================================================
// Geometry & Plot-Element Classification Helpers
// ============================================================================

function boxArea(b: Box | null): number {
  if (!b || b.w <= 0 || b.h <= 0) return 0;
  return b.w * b.h;
}

function boxContainsPoint(b: Box, x: number, y: number, padMm = 1.5): boolean {
  return x >= b.x - padMm && x <= b.x + b.w + padMm && y >= b.y - padMm && y <= b.y + b.h + padMm;
}

function boxCenter(b: Box): Point {
  return [b.x + b.w / 2, b.y + b.h / 2];
}

function isRectLikeVectorPath(n: VectorPathNode): boolean {
  if (!n.closed || (n.subpaths && n.subpaths.length > 0)) return false;
  // 4 or 5 (duplicate closing vertex) straight anchors forming an axis-aligned rectangle
  const pts = [...n.anchors];
  if (pts.length === 5) {
    const first = pts[0];
    const last = pts[pts.length - 1];
    if (Math.hypot(first.x - last.x, first.y - last.y) < 0.05) {
      pts.pop();
    }
  }
  if (pts.length !== 4) return false;
  for (const a of pts) {
    if (a.inX !== undefined || a.inY !== undefined || a.outX !== undefined || a.outY !== undefined) {
      return false;
    }
  }
  const xs = Array.from(new Set(pts.map((p) => Math.round(p.x * 10)))).sort((a, b) => a - b);
  const ys = Array.from(new Set(pts.map((p) => Math.round(p.y * 10)))).sort((a, b) => a - b);
  return xs.length === 2 && ys.length === 2;
}

type StraightSegmentInfo = {
  id: Id;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  horizontal: boolean;
  vertical: boolean;
  lengthMm: number;
  strokeHex: Hex | null;
  strokePt: number;
};

function extractStraightSegment(doc: FigSmithDocV1, n: SceneNode, pm: ParentMap): StraightSegmentInfo | null {
  const resolveStroke = (p: Paint | null): Hex | null => {
    if (!p) return null;
    if (p === "stroke") return doc.theme.stroke.toUpperCase();
    if (/^slot[1-6]$/.test(p)) return doc.theme.slots[Number(p.slice(4)) - 1].toUpperCase();
    return normalizeHexOrNull(p);
  };

  if (n.type === "shape" && n.kind === "line") {
    const b = worldBounds(doc, n.id, pm);
    if (!b) return null;
    const dx = b.w;
    const dy = b.h;
    const horizontal = dy <= 0.35 && dx >= 6;
    const vertical = dx <= 0.35 && dy >= 6;
    if (!horizontal && !vertical) return null;
    return {
      id: n.id,
      x1: b.x,
      y1: b.y,
      x2: b.x + b.w,
      y2: b.y + b.h,
      horizontal,
      vertical,
      lengthMm: Math.hypot(dx, dy),
      strokeHex: resolveStroke(n.stroke),
      strokePt: n.strokePt,
    };
  }

  if (
    n.type === "vector_path" &&
    !n.closed &&
    n.fill === null &&
    (!n.subpaths || n.subpaths.length === 0) &&
    n.anchors.length === 2 &&
    n.anchors[0].outX === undefined &&
    n.anchors[1].inX === undefined
  ) {
    const b = worldBounds(doc, n.id, pm);
    if (!b) return null;
    const dx = b.w;
    const dy = b.h;
    const horizontal = dy <= 0.35 && dx >= 6;
    const vertical = dx <= 0.35 && dy >= 6;
    if (!horizontal && !vertical) return null;
    return {
      id: n.id,
      x1: b.x,
      y1: b.y,
      x2: b.x + b.w,
      y2: b.y + b.h,
      horizontal,
      vertical,
      lengthMm: Math.hypot(dx, dy),
      strokeHex: resolveStroke(n.stroke),
      strokePt: n.strokePt,
    };
  }

  return null;
}

function collectProtectedReferenceTargets(doc: FigSmithDocV1): Set<Id> {
  const refs = new Set<Id>();
  for (const n of Object.values(doc.nodes)) {
    if (n.type === "connector") {
      refs.add(n.from.nodeId);
      refs.add(n.to.nodeId);
    } else if (n.type === "scale_bar") {
      refs.add(n.panelId);
    } else if (n.type === "text" && n.pathId) {
      refs.add(n.pathId);
    } else if (n.type === "linked_panel" && n.zoomSource) {
      refs.add(n.zoomSource.panelId);
    } else if (n.type === "parametric_membrane") {
      for (const d of n.docks) refs.add(d.iconId);
    } else if (n.type === "group") {
      if (n.clipChildId) refs.add(n.clipChildId);
      if (n.repeat?.kind === "path") refs.add(n.repeat.pathId);
    }
  }
  if (doc.motion) {
    for (const tr of doc.motion.tracks) refs.add(tr.nodeId);
    for (const b of doc.motion.beats) {
      if (b.spotlight) for (const nid of b.spotlight.nodeIds) refs.add(nid);
    }
  }
  if (doc.motionHooks) {
    for (const nid of Object.keys(doc.motionHooks)) refs.add(nid);
  }
  return refs;
}

function resolveNodeFillHex(doc: FigSmithDocV1, p: Paint | null): Hex | null {
  if (!p) return null;
  if (p === "stroke") return doc.theme.stroke.toUpperCase();
  if (/^slot[1-6]$/.test(p)) return doc.theme.slots[Number(p.slice(4)) - 1].toUpperCase();
  return normalizeHexOrNull(p);
}

// ============================================================================
// Plot Region Inference, DataCoordinateLock Detection & Chartjunk Stripping
// ============================================================================

interface ChartjunkAnalysis {
  chartjunkIds: Set<Id>;
  plotRegions: Box[];
  bgRemoved: number;
  gridlinesRemoved: number;
  spinesRemoved: number;
}

function isRectEnclosingOtherContent(
  doc: FigSmithDocV1,
  pm: ParentMap,
  rectId: Id,
  rectBox: Box,
): boolean {
  let enclosedCount = 0;
  for (const [otherId, other] of Object.entries(doc.nodes)) {
    if (otherId === rectId || other.type === "group") continue;
    const ob = worldBounds(doc, otherId, pm);
    if (!ob) continue;
    // Skip rects that are roughly the same box or larger
    if (boxArea(ob) >= boxArea(rectBox) * 0.85) continue;
    const [cx, cy] = boxCenter(ob);
    if (boxContainsPoint(rectBox, cx, cy, 0.5)) {
      enclosedCount += 1;
      if (enclosedCount >= 2) return true;
    }
  }
  return false;
}

function inferPlotRegionsAndSpineBoxes(doc: FigSmithDocV1, pm: ParentMap): {
  plotRegions: Box[];
  spineBoxes: Box[];
  spineIds: Set<Id>;
} {
  const plotRegions: Box[] = [];
  const spineBoxes: Box[] = [];
  const spineIds = new Set<Id>();
  const artboardArea = Math.max(1, doc.artboard.widthMm * doc.artboard.heightMm);
  const sortedIds = Object.keys(doc.nodes).sort();

  // Collect axis spine pairs first
  const segments: StraightSegmentInfo[] = [];
  for (const id of sortedIds) {
    const n = doc.nodes[id];
    if (!n) continue;
    const seg = extractStraightSegment(doc, n, pm);
    if (seg) segments.push(seg);
  }
  const darkHoriz = segments.filter((s) => s.horizontal && s.lengthMm >= 15 && s.strokeHex && !isPaleGridStroke(s.strokeHex));
  const darkVert = segments.filter((s) => s.vertical && s.lengthMm >= 15 && s.strokeHex && !isPaleGridStroke(s.strokeHex));

  for (const h of darkHoriz) {
    for (const v of darkVert) {
      const meetsLeftBottom = Math.abs(v.x1 - h.x1) <= 3 && Math.abs(v.y2 - h.y1) <= 3;
      if (meetsLeftBottom) {
        const candidate: Box = {
          x: Math.min(h.x1, v.x1),
          y: Math.min(v.y1, h.y1),
          w: Math.max(h.x2, v.x2) - Math.min(h.x1, v.x1),
          h: Math.max(h.y2, v.y2) - Math.min(v.y1, h.y1),
        };
        if (candidate.w >= 15 && candidate.h >= 12) {
          plotRegions.push(candidate);
          spineBoxes.push(candidate);
          spineIds.add(h.id);
          spineIds.add(v.id);
        }
      }
    }
  }

  // Also record ggplot2/seaborn backdrop rects that actually enclose plot content
  for (const id of sortedIds) {
    const n = doc.nodes[id];
    if (!n || n.locked || n.visualRole === "focal") continue;
    if (DATA_NODE_NAME_RE.test(n.name) || DATA_NODE_NAME_RE.test(n.id)) continue;
    const isRectShape = n.type === "shape" && n.kind === "rect";
    const isRectPath = n.type === "vector_path" && isRectLikeVectorPath(n);
    if (!isRectShape && !isRectPath) continue;
    const fillHex = resolveNodeFillHex(doc, n.fill);
    if (!fillHex || !isLightGrayOrWhite(fillHex)) continue;
    const b = worldBounds(doc, id, pm);
    if (!b) continue;
    const areaFrac = boxArea(b) / artboardArea;
    const isGgplotGray = fillHex !== "#FFFFFF" && CHARTJUNK_BG_FILLS.has(fillHex);
    if (isGgplotGray && areaFrac >= 0.22 && areaFrac <= 0.92 && isRectEnclosingOtherContent(doc, pm, id, b)) {
      plotRegions.push(b);
    }
  }

  return { plotRegions, spineBoxes, spineIds };
}

function hasAdjacentRightAxisTicksOrLabels(
  doc: FigSmithDocV1,
  pm: ParentMap,
  rightSpine: StraightSegmentInfo,
  allSegments: readonly StraightSegmentInfo[],
): boolean {
  // Check for short horizontal tick marks touching rightSpine.x1 along its vertical span
  for (const seg of allSegments) {
    if (seg.id === rightSpine.id) continue;
    if (seg.horizontal && seg.lengthMm <= 5) {
      const touchesX = Math.abs(seg.x1 - rightSpine.x1) <= 1.5 || Math.abs(seg.x2 - rightSpine.x1) <= 1.5;
      const inYSpan = seg.y1 >= rightSpine.y1 - 1.5 && seg.y1 <= rightSpine.y2 + 1.5;
      if (touchesX && inYSpan) return true;
    }
  }
  // Check for short line shapes (< 6 mm, excluded from StraightSegmentInfo) touching rightSpine.x1
  for (const n of Object.values(doc.nodes)) {
    if (n.id === rightSpine.id) continue;
    if (n.type === "shape" && n.kind === "line") {
      const b = worldBounds(doc, n.id, pm);
      if (b && b.h <= 0.5 && b.w > 0 && b.w <= 5) {
        const touchesX = Math.abs(b.x - rightSpine.x1) <= 1.5 || Math.abs(b.x + b.w - rightSpine.x1) <= 1.5;
        const inYSpan = b.y >= rightSpine.y1 - 1.5 && b.y <= rightSpine.y2 + 1.5;
        if (touchesX && inYSpan) return true;
      }
    } else if (n.type === "text") {
      const b = worldBounds(doc, n.id, pm);
      if (b) {
        const rightOfSpine = b.x >= rightSpine.x1 - 1.5 && b.x <= rightSpine.x1 + 25;
        const inYSpan = b.y + b.h >= rightSpine.y1 - 3 && b.y <= rightSpine.y2 + 3;
        if (rightOfSpine && inYSpan) return true;
      }
    }
  }
  return false;
}

function isDashedNode(n: SceneNode): boolean {
  if (n.type === "shape") {
    return Boolean((n.strokeDash && n.strokeDash !== "solid") || (n.dash && n.dash.length > 0));
  }
  if (n.type === "vector_path") {
    return Boolean(n.dash && n.dash.length > 0);
  }
  return false;
}

function detectChartjunk(
  doc: FigSmithDocV1,
  pm: ParentMap,
  lockedSet: ReadonlySet<Id>,
  plotRegions: Box[],
  spineBoxes: readonly Box[],
): ChartjunkAnalysis {
  const protectedRefs = collectProtectedReferenceTargets(doc);
  const artboardArea = Math.max(1, doc.artboard.widthMm * doc.artboard.heightMm);
  const chartjunkIds = new Set<Id>();
  let bgRemoved = 0;
  let gridlinesRemoved = 0;
  let spinesRemoved = 0;

  const sortedIds = Object.keys(doc.nodes).sort();

  // Pass 1: Full-bleed white/gray backdrops (> 60% of artboard) & ggplot2/seaborn panel gray backgrounds
  // NEVER delete locked data marks or bars (e.g. #D9D9D9 vehicle control bars)!
  for (const id of sortedIds) {
    if (lockedSet.has(id)) continue;
    const n = doc.nodes[id];
    if (!n || n.locked || n.visualRole === "focal" || protectedRefs.has(id)) continue;
    if ((n as { type: string }).type === "data_plot") continue;
    if (DATA_NODE_NAME_RE.test(n.name) || DATA_NODE_NAME_RE.test(n.id)) continue;

    const isRectShape = n.type === "shape" && n.kind === "rect";
    const isRectPath = n.type === "vector_path" && isRectLikeVectorPath(n);
    if (!isRectShape && !isRectPath) continue;

    const fillHex = resolveNodeFillHex(doc, n.fill);
    if (!fillHex || !isLightGrayOrWhite(fillHex)) continue;

    const b = worldBounds(doc, id, pm);
    if (!b) continue;
    const areaFrac = boxArea(b) / artboardArea;
    const isGgplotGray = fillHex !== "#FFFFFF" && CHARTJUNK_BG_FILLS.has(fillHex);
    const strokeHex = resolveNodeFillHex(doc, n.stroke);
    const hasLightOrNoStroke = !strokeHex || n.strokePt <= 0.8 || isPaleGridStroke(strokeHex);

    const enclosesContent = isRectEnclosingOtherContent(doc, pm, id, b);
    const matchesSpineBox = spineBoxes.some(
      (sb) => Math.abs(sb.x - b.x) <= 2.5 && Math.abs(sb.y - b.y) <= 2.5 && Math.abs(sb.w - b.w) <= 3 && Math.abs(sb.h - b.h) <= 3,
    );
    const nameHintsBackdrop = BACKDROP_NAME_RE.test(n.name) || BACKDROP_NAME_RE.test(n.id);

    const isFullBackdrop = areaFrac > 0.6 && (enclosesContent || nameHintsBackdrop || fillHex === "#FFFFFF");
    const isPanelBackdrop =
      isGgplotGray &&
      areaFrac >= 0.22 &&
      hasLightOrNoStroke &&
      (enclosesContent || matchesSpineBox || nameHintsBackdrop);

    if (isFullBackdrop || isPanelBackdrop) {
      chartjunkIds.add(id);
      bgRemoved++;
      if (areaFrac <= 0.92 || isGgplotGray) {
        plotRegions.push(b);
      }
    }
  }

  // Pass 2: Collect straight horizontal/vertical line segments (for spines + gridlines)
  const segments: StraightSegmentInfo[] = [];
  for (const id of sortedIds) {
    if (chartjunkIds.has(id)) continue;
    const n = doc.nodes[id];
    if (!n || n.locked || n.visualRole === "focal" || protectedRefs.has(id)) continue;
    const seg = extractStraightSegment(doc, n, pm);
    if (seg) segments.push(seg);
  }

  const darkHoriz = segments.filter((s) => s.horizontal && s.lengthMm >= 15 && s.strokeHex && !isPaleGridStroke(s.strokeHex));
  const darkVert = segments.filter((s) => s.vertical && s.lengthMm >= 15 && s.strokeHex && !isPaleGridStroke(s.strokeHex));

  // Pass 3: Detect noisy light-gray / white interior gridlines
  // Never delete locked data/reference lines or isolated threshold lines (e.g. lone #CCCCCC FDR cutoff)!
  const paleCandidates = segments.filter((seg) => {
    if (chartjunkIds.has(seg.id) || lockedSet.has(seg.id)) return false;
    if (!seg.strokeHex || !isPaleGridStroke(seg.strokeHex)) return false;
    const node = doc.nodes[seg.id];
    if (REF_LINE_NAME_RE.test(node.name) || REF_LINE_NAME_RE.test(seg.id)) return false;
    return true;
  });

  const paleHorizCount = paleCandidates.filter((s) => s.horizontal).length;
  const paleVertCount = paleCandidates.filter((s) => s.vertical).length;

  for (const seg of paleCandidates) {
    const node = doc.nodes[seg.id];
    const nameHintsGrid = /\b(grid|gridline|major|minor|guide)\b/i.test(node.name) || /grid/i.test(seg.id);
    // Require either an explicit grid name OR a parallel grid family (>=2 lines of same orientation)
    const isParallelFamily = seg.horizontal ? paleHorizCount >= 2 : paleVertCount >= 2;
    if (!nameHintsGrid && !isParallelFamily) continue;
    if (!nameHintsGrid && isDashedNode(node)) continue;

    const insidePlotRegion = plotRegions.some((r) => {
      const [cx, cy] = [(seg.x1 + seg.x2) / 2, (seg.y1 + seg.y2) / 2];
      if (!boxContainsPoint(r, cx, cy, 2)) return false;
      return seg.horizontal ? seg.lengthMm >= r.w * 0.45 : seg.lengthMm >= r.h * 0.45;
    });
    const spansArtboardPlot =
      plotRegions.length === 0 &&
      ((seg.horizontal && seg.lengthMm >= doc.artboard.widthMm * 0.3) ||
        (seg.vertical && seg.lengthMm >= doc.artboard.heightMm * 0.3));

    if (nameHintsGrid || insidePlotRegion || spansArtboardPlot) {
      chartjunkIds.add(seg.id);
      gridlinesRemoved++;
    }
  }

  // Pass 4: Detect redundant top and right bounding frame borders where left/bottom spines already exist
  const remainingHoriz = darkHoriz.filter((s) => !chartjunkIds.has(s.id));
  const remainingVert = darkVert.filter((s) => !chartjunkIds.has(s.id));

  for (const topCand of remainingHoriz) {
    if (lockedSet.has(topCand.id)) continue;
    const node = doc.nodes[topCand.id];
    if (REF_LINE_NAME_RE.test(node.name) || REF_LINE_NAME_RE.test(topCand.id) || isDashedNode(node)) continue;
    const hasMatchingBottom = remainingHoriz.some(
      (bot) =>
        bot.id !== topCand.id &&
        bot.y1 - topCand.y1 >= 12 &&
        Math.abs(bot.x1 - topCand.x1) <= 2.5 &&
        Math.abs(bot.x2 - topCand.x2) <= 2.5,
    );
    // Must sit at the TOP of the left spine (within ±2.5 mm of v.y1), NOT across the interior like y=0!
    const hasLeftSpine = remainingVert.some(
      (v) =>
        Math.abs(v.x1 - topCand.x1) <= 2.5 &&
        Math.abs(v.y1 - topCand.y1) <= 2.5 &&
        v.y2 >= topCand.y1 + 12,
    );
    if (hasMatchingBottom && hasLeftSpine) {
      chartjunkIds.add(topCand.id);
      spinesRemoved++;
    }
  }

  for (const rightCand of remainingVert) {
    if (lockedSet.has(rightCand.id)) continue;
    const node = doc.nodes[rightCand.id];
    if (
      DUAL_AXIS_NAME_RE.test(node.name) ||
      DUAL_AXIS_NAME_RE.test(rightCand.id) ||
      REF_LINE_NAME_RE.test(node.name) ||
      REF_LINE_NAME_RE.test(rightCand.id) ||
      isDashedNode(node)
    ) {
      continue;
    }
    // Never delete dual-Y (twinx) right axes that have adjacent tick marks or right-side axis labels!
    if (hasAdjacentRightAxisTicksOrLabels(doc, pm, rightCand, segments)) {
      continue;
    }
    const hasMatchingLeft = remainingVert.some(
      (left) =>
        left.id !== rightCand.id &&
        rightCand.x1 - left.x1 >= 12 &&
        Math.abs(left.y1 - rightCand.y1) <= 2.5 &&
        Math.abs(left.y2 - rightCand.y2) <= 2.5,
    );
    const hasBottomSpine = remainingHoriz.some(
      (h) =>
        !chartjunkIds.has(h.id) &&
        Math.abs(h.y1 - rightCand.y2) <= 2.5 &&
        h.x1 <= rightCand.x1 - 12 &&
        h.x2 >= rightCand.x1 - 2.5,
    );
    if (hasMatchingLeft && hasBottomSpine) {
      chartjunkIds.add(rightCand.id);
      spinesRemoved++;
    }
  }

  // Also strip a redundant unfilled 4-sided frame rectangle if left & bottom spines already exist around it
  for (const id of sortedIds) {
    if (chartjunkIds.has(id) || lockedSet.has(id)) continue;
    const n = doc.nodes[id];
    if (!n || n.locked || n.visualRole === "focal" || protectedRefs.has(id)) continue;
    if (DATA_NODE_NAME_RE.test(n.name) || DATA_NODE_NAME_RE.test(n.id)) continue;
    const isStrokedBox =
      ((n.type === "shape" && n.kind === "rect") || (n.type === "vector_path" && isRectLikeVectorPath(n))) &&
      n.fill === null &&
      n.stroke !== null;
    if (!isStrokedBox) continue;
    const b = worldBounds(doc, id, pm);
    if (!b || b.w < 20 || b.h < 15) continue;
    const hasLeft = remainingVert.some(
      (v) => !chartjunkIds.has(v.id) && Math.abs(v.x1 - b.x) <= 2 && Math.abs(v.y1 - b.y) <= 2 && Math.abs(v.y2 - (b.y + b.h)) <= 2,
    );
    const hasBottom = remainingHoriz.some(
      (h) => !chartjunkIds.has(h.id) && Math.abs(h.y1 - (b.y + b.h)) <= 2 && Math.abs(h.x1 - b.x) <= 2 && Math.abs(h.x2 - (b.x + b.w)) <= 2,
    );
    if (hasLeft && hasBottom) {
      chartjunkIds.add(id);
      spinesRemoved++;
    }
  }

  return {
    chartjunkIds,
    plotRegions,
    bgRemoved,
    gridlinesRemoved,
    spinesRemoved,
  };
}

function removeNodesFromDoc(doc: FigSmithDocV1, removeIds: ReadonlySet<Id>): void {
  if (removeIds.size === 0) return;
  for (const id of removeIds) {
    delete doc.nodes[id];
    if (doc.motionHooks && Object.hasOwn(doc.motionHooks, id)) {
      delete doc.motionHooks[id];
    }
  }
  for (const n of Object.values(doc.nodes)) {
    if (n.type === "group") {
      n.children = n.children.filter((cid) => !removeIds.has(cid));
      if (n.clipChildId && removeIds.has(n.clipChildId)) {
        delete n.clipChildId;
      }
    }
  }
  doc.layers = doc.layers.map((layer) => ({
    ...layer,
    roots: layer.roots.filter((rid) => !removeIds.has(rid)),
  }));
}

// ============================================================================
// DataCoordinateLock Detection & Strict Zero-Drift Verification
// ============================================================================

function detectDataBearingNodeIds(
  doc: FigSmithDocV1,
  pm: ParentMap,
  plotRegions: readonly Box[],
  spineBoxes: readonly Box[],
  spineIds: ReadonlySet<Id>,
): string[] {
  const locked: string[] = [];
  const artboardArea = Math.max(1, doc.artboard.widthMm * doc.artboard.heightMm);
  const sortedIds = Object.keys(doc.nodes).sort();

  // Pre-collect straight segments to distinguish gridlines & outer frame spines from real data/reference lines
  const allSegments = new Map<Id, StraightSegmentInfo>();
  for (const id of sortedIds) {
    const n = doc.nodes[id];
    if (!n) continue;
    const seg = extractStraightSegment(doc, n, pm);
    if (seg) allSegments.set(id, seg);
  }

  const paleHorizCount = Array.from(allSegments.values()).filter(
    (s) => s.horizontal && s.strokeHex && isPaleGridStroke(s.strokeHex) && !REF_LINE_NAME_RE.test(doc.nodes[s.id].name),
  ).length;
  const paleVertCount = Array.from(allSegments.values()).filter(
    (s) => s.vertical && s.strokeHex && isPaleGridStroke(s.strokeHex) && !REF_LINE_NAME_RE.test(doc.nodes[s.id].name),
  ).length;

  const isOuterFrameBorderSegment = (seg: StraightSegmentInfo): boolean => {
    if (spineIds.has(seg.id)) return true;
    const n = doc.nodes[seg.id];
    if (DUAL_AXIS_NAME_RE.test(n.name) || DUAL_AXIS_NAME_RE.test(seg.id)) return false;
    if (REF_LINE_NAME_RE.test(n.name) || REF_LINE_NAME_RE.test(seg.id) || isDashedNode(n)) return false;
    // Matches top or right edge of an inferred spine box (exact border, not plot interior)
    for (const sb of spineBoxes) {
      if (
        seg.horizontal &&
        Math.abs(seg.y1 - sb.y) <= 2.5 &&
        Math.abs(seg.x1 - sb.x) <= 2.5 &&
        Math.abs(seg.x2 - (sb.x + sb.w)) <= 2.5
      ) {
        return true;
      }
      if (
        seg.vertical &&
        Math.abs(seg.x1 - (sb.x + sb.w)) <= 2.5 &&
        Math.abs(seg.y1 - sb.y) <= 2.5 &&
        Math.abs(seg.y2 - (sb.y + sb.h)) <= 2.5 &&
        !hasAdjacentRightAxisTicksOrLabels(doc, pm, seg, Array.from(allSegments.values()))
      ) {
        return true;
      }
    }
    return false;
  };

  const isLikelyChartjunkGridSegment = (seg: StraightSegmentInfo): boolean => {
    const n = doc.nodes[seg.id];
    if (REF_LINE_NAME_RE.test(n.name) || REF_LINE_NAME_RE.test(seg.id)) return false;
    if (!seg.strokeHex || !isPaleGridStroke(seg.strokeHex)) return false;
    const nameHintsGrid = /\b(grid|gridline|major|minor|guide)\b/i.test(n.name) || /grid/i.test(seg.id);
    const isParallel = seg.horizontal ? paleHorizCount >= 2 : paleVertCount >= 2;
    return nameHintsGrid || (isParallel && !isDashedNode(n));
  };

  for (const id of sortedIds) {
    const n = doc.nodes[id];
    if (!n) continue;

    // 1. Explicit data_plot, parametric_protein, microplate, linked_panel, or focal role
    if (
      n.type === "data_plot" ||
      n.type === "parametric_protein" ||
      n.type === "microplate" ||
      n.type === "linked_panel" ||
      n.visualRole === "focal"
    ) {
      locked.push(id);
      continue;
    }

    // 2. Plotted vector_path curves / polylines / distributions / markers / error bars / reference lines
    if (n.type === "vector_path") {
      const b = worldBounds(doc, id, pm);
      const isBackdropRect =
        isRectLikeVectorPath(n) &&
        !DATA_NODE_NAME_RE.test(n.name) &&
        !DATA_NODE_NAME_RE.test(n.id) &&
        b !== null &&
        (() => {
          const fillHex = resolveNodeFillHex(doc, n.fill);
          const areaFrac = boxArea(b) / artboardArea;
          if (n.fill === null && n.stroke !== null && b.w >= 20 && b.h >= 15) return true;
          if (!fillHex || !isLightGrayOrWhite(fillHex)) return false;
          return areaFrac > 0.6 || (areaFrac >= 0.22 && (isRectEnclosingOtherContent(doc, pm, id, b) || BACKDROP_NAME_RE.test(n.name)));
        })();
      if (isBackdropRect) continue;

      const seg = allSegments.get(id);
      if (seg && (isOuterFrameBorderSegment(seg) || isLikelyChartjunkGridSegment(seg))) {
        continue;
      }

      const isSmallMarker = b !== null && b.w <= 6 && b.h <= 6 && (b.w > 0 || b.h > 0);
      const hasCurves = n.anchors.some(
        (a) => a.inX !== undefined || a.inY !== undefined || a.outX !== undefined || a.outY !== undefined,
      );
      const isPolylineOrPolygon = n.anchors.length >= 3 || (n.subpaths !== undefined && n.subpaths.length > 0);
      const fillHex = resolveNodeFillHex(doc, n.fill);
      const strokeHex = resolveNodeFillHex(doc, n.stroke);
      const isChromatic =
        (fillHex !== null && !isAchromaticNeutral(fillHex)) ||
        (strokeHex !== null && !isAchromaticNeutral(strokeHex));
      const nameIsData =
        DATA_NODE_NAME_RE.test(n.name) ||
        DATA_NODE_NAME_RE.test(n.id) ||
        REF_LINE_NAME_RE.test(n.name) ||
        REF_LINE_NAME_RE.test(n.id);
      const isShortErrorOrWhisker = b !== null && Math.hypot(b.w, b.h) > 0 && Math.hypot(b.w, b.h) < 15;
      const isInteriorRefLine =
        seg !== undefined &&
        !isOuterFrameBorderSegment(seg) &&
        !isLikelyChartjunkGridSegment(seg) &&
        (isDashedNode(n) || plotRegions.some((r) => boxContainsPoint(r, (seg.x1 + seg.x2) / 2, (seg.y1 + seg.y2) / 2, 1)));

      if (isPolylineOrPolygon || hasCurves || isSmallMarker || isChromatic || nameIsData || isShortErrorOrWhisker || isInteriorRefLine) {
        locked.push(id);
        continue;
      }
    }

    // 3. Data-point markers, data bars (including achromatic Vehicle bars!), and <line> error bars / reference lines
    if (n.type === "shape") {
      const b = worldBounds(doc, id, pm);
      const fillHex = resolveNodeFillHex(doc, n.fill);
      const strokeHex = resolveNodeFillHex(doc, n.stroke);
      const isChromatic =
        (fillHex !== null && !isAchromaticNeutral(fillHex)) ||
        (strokeHex !== null && !isAchromaticNeutral(strokeHex));
      const nameIsData =
        DATA_NODE_NAME_RE.test(n.name) ||
        DATA_NODE_NAME_RE.test(n.id) ||
        REF_LINE_NAME_RE.test(n.name) ||
        REF_LINE_NAME_RE.test(n.id);

      if (n.kind === "line") {
        const seg = allSegments.get(id);
        if (seg && (isOuterFrameBorderSegment(seg) || isLikelyChartjunkGridSegment(seg))) {
          continue;
        }
        const lenMm = Math.hypot(n.widthMm, n.heightMm);
        const isErrorBarOrWhisker =
          lenMm > 0 &&
          (nameIsData ||
            isChromatic ||
            isDashedNode(n) ||
            DUAL_AXIS_NAME_RE.test(n.name) ||
            DUAL_AXIS_NAME_RE.test(n.id) ||
            seg === undefined || // diagonal or short < 6 mm line (error bars, whiskers, regression lines)
            (plotRegions.length > 0 &&
              b !== null &&
              plotRegions.some((r) => boxContainsPoint(r, ...boxCenter(b), 1)) &&
              !isOuterFrameBorderSegment(seg)));
        if (isErrorBarOrWhisker) {
          locked.push(id);
        }
        continue;
      }

      // Skip backdrop rects (full-bleed or ggplot2 backdrops that enclose data marks)
      if (n.kind === "rect" && !nameIsData && b !== null) {
        const areaFrac = boxArea(b) / artboardArea;
        if (n.fill === null && n.stroke !== null && b.w >= 20 && b.h >= 15) continue;
        if (
          fillHex &&
          isLightGrayOrWhite(fillHex) &&
          (areaFrac > 0.6 ||
            BACKDROP_NAME_RE.test(n.name) ||
            BACKDROP_NAME_RE.test(n.id) ||
            (areaFrac >= 0.22 &&
              (isRectEnclosingOtherContent(doc, pm, id, b) ||
                spineBoxes.some(
                  (sb) => Math.abs(sb.x - b.x) <= 2.5 && Math.abs(sb.y - b.y) <= 2.5 && Math.abs(sb.w - b.w) <= 3 && Math.abs(sb.h - b.h) <= 3,
                ))))
        ) {
          continue;
        }
      }

      // Lock small markers everywhere (not just inside plotRegions — fixes multi-panel UMAP/t-SNE trap!)
      const isSmallMarker =
        n.kind !== "bracket" &&
        n.widthMm <= 6 &&
        n.heightMm <= 6 &&
        (n.widthMm > 0 || n.heightMm > 0);

      // Lock chromatic bars anywhere, and achromatic vehicle/control bars (e.g. #D9D9D9) that don't enclose plot backdrops
      const isDataBar =
        n.kind === "rect" &&
        b !== null &&
        boxArea(b) < artboardArea * 0.45 &&
        (isChromatic ||
          nameIsData ||
          (fillHex !== null &&
            fillHex !== "#FFFFFF" &&
            !isRectEnclosingOtherContent(doc, pm, id, b) &&
            plotRegions.some((r) => boxContainsPoint(r, ...boxCenter(b), 2))));

      if (isSmallMarker || isDataBar || nameIsData) {
        locked.push(id);
        continue;
      }
    }
  }

  return locked;
}

/**
 * Full world affine transform for node `id` including EVERY ancestor's poseMatrix AND localFlipMatrix
 * (catching parent group flipX/flipY mirrors that leave bounding boxes symmetric).
 */
function fullWorldTransform(doc: FigSmithDocV1, id: Id, pm: ParentMap): Mat {
  const chain: SceneNode[] = [];
  let cur: Id | null = id;
  while (cur) {
    const n: SceneNode | undefined = Object.hasOwn(doc.nodes, cur) ? doc.nodes[cur] : undefined;
    if (!n) break;
    chain.unshift(n);
    cur = pm.get(cur)?.parent ?? null;
  }
  let m: Mat = IDENTITY;
  for (const n of chain) {
    if (hasPose(n)) {
      m = mul(m, poseMatrix(n));
      if (n.flipX || n.flipY) {
        m = mul(m, localFlipMatrix(localBox(doc, n), n.flipX, n.flipY));
      }
    }
  }
  return m;
}

function compareTransformedAnchorsMaxDrift(
  a: readonly PathAnchor[],
  b: readonly PathAnchor[],
  matA: Mat,
  matB: Mat,
): number {
  if (a.length !== b.length) return Infinity;
  let maxD = 0;
  for (let i = 0; i < a.length; i++) {
    const p = a[i];
    const q = b[i];
    const [pax, pay] = apply(matA, [p.x, p.y]);
    const [qbx, qby] = apply(matB, [q.x, q.y]);
    maxD = Math.max(maxD, Math.hypot(qbx - pax, qby - pay));

    const pIn = p.inX !== undefined && p.inY !== undefined;
    const qIn = q.inX !== undefined && q.inY !== undefined;
    if (pIn !== qIn) return Infinity;
    if (pIn && qIn) {
      const [pix, piy] = apply(matA, [p.inX!, p.inY!]);
      const [qix, qiy] = apply(matB, [q.inX!, q.inY!]);
      maxD = Math.max(maxD, Math.hypot(qix - pix, qiy - piy));
    }
    const pOut = p.outX !== undefined && p.outY !== undefined;
    const qOut = q.outX !== undefined && q.outY !== undefined;
    if (pOut !== qOut) return Infinity;
    if (pOut && qOut) {
      const [pox, poy] = apply(matA, [p.outX!, p.outY!]);
      const [qox, qoy] = apply(matB, [q.outX!, q.outY!]);
      maxD = Math.max(maxD, Math.hypot(qox - pox, qoy - poy));
    }
  }
  return maxD;
}

function compareDataPlotPayloadDrift(
  bn: Extract<SceneNode, { type: "data_plot" }>,
  un: Extract<SceneNode, { type: "data_plot" }>,
): { failed: boolean; delta: number } {
  if (bn.plotKind !== un.plotKind) return { failed: true, delta: Infinity };
  if (bn.series.length !== un.series.length) return { failed: true, delta: Infinity };

  const eqRange = (r1?: [number, number], r2?: [number, number]): boolean => {
    if (r1 === undefined && r2 === undefined) return true;
    if (!r1 || !r2) return false;
    return Math.abs(r1[0] - r2[0]) <= ZERO_DRIFT_EPSILON_MM && Math.abs(r1[1] - r2[1]) <= ZERO_DRIFT_EPSILON_MM;
  };
  if (!eqRange(bn.xRange, un.xRange) || !eqRange(bn.yRange, un.yRange)) {
    return { failed: true, delta: Infinity };
  }

  let maxDelta = 0;
  let failed = false;
  for (let s = 0; s < bn.series.length; s++) {
    const bs = bn.series[s];
    const us = un.series[s];
    if (bs.points.length !== us.points.length) return { failed: true, delta: Infinity };
    for (let i = 0; i < bs.points.length; i++) {
      const bp = bs.points[i];
      const up = us.points[i];
      const dx = Math.abs(up.x - bp.x);
      const dy = Math.abs(up.y - bp.y);
      maxDelta = Math.max(maxDelta, dx, dy);
      if (dx > ZERO_DRIFT_EPSILON_MM || dy > ZERO_DRIFT_EPSILON_MM) failed = true;
      if ((bp.yLow === undefined) !== (up.yLow === undefined)) {
        failed = true;
        maxDelta = Infinity;
      } else if (bp.yLow !== undefined && up.yLow !== undefined) {
        const d = Math.abs(up.yLow - bp.yLow);
        maxDelta = Math.max(maxDelta, d);
        if (d > ZERO_DRIFT_EPSILON_MM) failed = true;
      }
      if ((bp.yHigh === undefined) !== (up.yHigh === undefined)) {
        failed = true;
        maxDelta = Infinity;
      } else if (bp.yHigh !== undefined && up.yHigh !== undefined) {
        const d = Math.abs(up.yHigh - bp.yHigh);
        maxDelta = Math.max(maxDelta, d);
        if (d > ZERO_DRIFT_EPSILON_MM) failed = true;
      }
      if ((bp.size === undefined) !== (up.size === undefined)) {
        failed = true;
        maxDelta = Infinity;
      } else if (bp.size !== undefined && up.size !== undefined) {
        const d = Math.abs(up.size - bp.size);
        maxDelta = Math.max(maxDelta, d);
        if (d > ZERO_DRIFT_EPSILON_MM) failed = true;
      }
      if (Boolean(bp.highlight) !== Boolean(up.highlight) || (bp.label ?? "") !== (up.label ?? "")) {
        failed = true;
        maxDelta = Math.max(maxDelta, 1);
      }
    }
  }

  const bRefs = bn.referenceLines ?? [];
  const uRefs = un.referenceLines ?? [];
  if (bRefs.length !== uRefs.length) return { failed: true, delta: Infinity };
  for (let i = 0; i < bRefs.length; i++) {
    const d = Math.abs(uRefs[i].value - bRefs[i].value);
    if (bRefs[i].axis !== uRefs[i].axis || d > ZERO_DRIFT_EPSILON_MM) {
      failed = true;
      maxDelta = Math.max(maxDelta, d || 1);
    }
  }

  return { failed, delta: maxDelta };
}

/**
 * Strictly verify that every locked data-bearing node maintained identical world-transformed
 * coordinates, dimensions, pose transforms (including ancestor group flips), path anchors,
 * DataBoundPlotNode numeric arrays, and remained unclipped inside the upgraded artboard.
 */
export function verifyDataCoordinateLock(
  baseDoc: FigSmithDocV1,
  upgradedDoc: FigSmithDocV1,
  lockedIds: readonly string[],
): DataCoordinateLockReport {
  const uniqueIds = Array.from(new Set(lockedIds));
  // Never vacuously certify zero drift when zero data nodes were locked!
  if (uniqueIds.length === 0) {
    return {
      lockedNodeIds: [],
      verifiedZeroDrift: false,
      maxDriftMm: 0,
      unverifiedReason: "No data-bearing nodes were detected to lock.",
    };
  }

  const basePM = parentMap(baseDoc);
  const upgPM = parentMap(upgradedDoc);
  let maxDrift = 0;
  let integrityFailed = false;
  const clippedNodeIds: string[] = [];

  for (const id of uniqueIds) {
    const bn = Object.hasOwn(baseDoc.nodes, id) ? baseDoc.nodes[id] : undefined;
    const un = Object.hasOwn(upgradedDoc.nodes, id) ? upgradedDoc.nodes[id] : undefined;
    if (!bn || !un || bn.type !== un.type) {
      integrityFailed = true;
      maxDrift = Infinity;
      break;
    }

    // Check world bounding box corners and dimensions
    const bb = worldBounds(baseDoc, id, basePM);
    const ub = worldBounds(upgradedDoc, id, upgPM);
    if ((bb === null) !== (ub === null)) {
      integrityFailed = true;
      maxDrift = Infinity;
      break;
    }
    if (bb && ub) {
      const topLeftDrift = Math.hypot(ub.x - bb.x, ub.y - bb.y);
      const botRightDrift = Math.hypot(ub.x + ub.w - (bb.x + bb.w), ub.y + ub.h - (bb.y + bb.h));
      const sizeDrift = Math.hypot(ub.w - bb.w, ub.h - bb.h);
      maxDrift = Math.max(maxDrift, topLeftDrift, botRightDrift, sizeDrift);

      // Check artboard clipping (do not certify zero drift when artboard shrinkage clips locked data off-page!)
      const overflowLeft = ub.x < -0.01 ? -ub.x : 0;
      const overflowTop = ub.y < -0.01 ? -ub.y : 0;
      const overflowRight = ub.x + ub.w > upgradedDoc.artboard.widthMm + 0.01 ? ub.x + ub.w - upgradedDoc.artboard.widthMm : 0;
      const overflowBottom = ub.y + ub.h > upgradedDoc.artboard.heightMm + 0.01 ? ub.y + ub.h - upgradedDoc.artboard.heightMm : 0;
      const clipOverflow = Math.max(overflowLeft, overflowTop, overflowRight, overflowBottom);
      if (clipOverflow > 0.01) {
        clippedNodeIds.push(id);
        integrityFailed = true;
        maxDrift = Math.max(maxDrift, clipOverflow);
      }
    }

    // Check full 6-element world transform including ancestor localFlipMatrix (catches parent group flipX/flipY!)
    const bFull = fullWorldTransform(baseDoc, id, basePM);
    const uFull = fullWorldTransform(upgradedDoc, id, upgPM);
    if (hasPose(bn) && hasPose(un)) {
      const bl = localBox(baseDoc, bn);
      const ul = localBox(upgradedDoc, un);
      const baseCorners: Point[] = [
        [bl.x, bl.y],
        [bl.x + bl.w, bl.y],
        [bl.x + bl.w, bl.y + bl.h],
        [bl.x, bl.y + bl.h],
      ];
      const upgCorners: Point[] = [
        [ul.x, ul.y],
        [ul.x + ul.w, ul.y],
        [ul.x + ul.w, ul.y + ul.h],
        [ul.x, ul.y + ul.h],
      ];
      for (let c = 0; c < 4; c++) {
        const bp = apply(bFull, baseCorners[c]);
        const up = apply(uFull, upgCorners[c]);
        const d = Math.hypot(up[0] - bp[0], up[1] - bp[1]);
        maxDrift = Math.max(maxDrift, d);
        if (d > ZERO_DRIFT_EPSILON_MM) integrityFailed = true;
      }
      for (let k = 0; k < 6; k++) {
        if (Math.abs(uFull[k] - bFull[k]) > ZERO_DRIFT_EPSILON_MM) {
          integrityFailed = true;
          maxDrift = Math.max(maxDrift, Math.abs(uFull[k] - bFull[k]));
        }
      }
    }

    // Check shape explicit dimensions
    if (bn.type === "shape" && un.type === "shape") {
      maxDrift = Math.max(maxDrift, Math.abs(un.widthMm - bn.widthMm), Math.abs(un.heightMm - bn.heightMm));
    }

    // Check exact world-transformed vector_path anchors & subpaths
    if (bn.type === "vector_path" && un.type === "vector_path") {
      maxDrift = Math.max(maxDrift, compareTransformedAnchorsMaxDrift(bn.anchors, un.anchors, bFull, uFull));
      const bSubs = bn.subpaths ?? [];
      const uSubs = un.subpaths ?? [];
      if (bSubs.length !== uSubs.length) {
        integrityFailed = true;
        maxDrift = Infinity;
        break;
      }
      for (let s = 0; s < bSubs.length; s++) {
        maxDrift = Math.max(maxDrift, compareTransformedAnchorsMaxDrift(bSubs[s].anchors, uSubs[s].anchors, bFull, uFull));
      }
    }

    // Check DataBoundPlotNode numeric series/point arrays (x/y/yLow/yHigh/size/referenceLines)
    if (bn.type === "data_plot" && un.type === "data_plot") {
      const dpCheck = compareDataPlotPayloadDrift(bn, un);
      if (dpCheck.failed) {
        integrityFailed = true;
        maxDrift = Math.max(maxDrift, dpCheck.delta);
      }
    }

    // Check linked_panel / microplate / labware / icon / data_plot explicit sizes
    if ("widthMm" in bn && "widthMm" in un && typeof bn.widthMm === "number" && typeof un.widthMm === "number") {
      maxDrift = Math.max(maxDrift, Math.abs(un.widthMm - bn.widthMm));
    }
    if ("heightMm" in bn && "heightMm" in un && typeof bn.heightMm === "number" && typeof un.heightMm === "number") {
      maxDrift = Math.max(maxDrift, Math.abs(un.heightMm - bn.heightMm));
    }
  }

  const normalizedDrift = !Number.isFinite(maxDrift)
    ? Number.POSITIVE_INFINITY
    : maxDrift <= ZERO_DRIFT_EPSILON_MM
      ? 0
      : Number(maxDrift.toFixed(6));

  const report: DataCoordinateLockReport = {
    lockedNodeIds: uniqueIds,
    verifiedZeroDrift: !integrityFailed && normalizedDrift === 0,
    maxDriftMm: normalizedDrift,
  };
  if (clippedNodeIds.length > 0) {
    report.clippedNodeIds = clippedNodeIds;
    report.unverifiedReason = `${clippedNodeIds.length} locked data node(s) clipped outside upgraded artboard bounds.`;
  } else if (integrityFailed || normalizedDrift > 0) {
    report.unverifiedReason = "One or more locked data nodes experienced coordinate, transform, or data-array drift.";
  }
  return report;
}

// ============================================================================
// Okabe-Ito CVD-Safe Deterministic Color Remapping
// ============================================================================

function collectDocumentHexColors(doc: FigSmithDocV1): Hex[] {
  const seen = new Set<Hex>();
  const addPaint = (p: Paint | null | undefined) => {
    if (!p) return;
    const h = normalizeHexOrNull(p);
    if (h) seen.add(h);
  };

  for (const id of Object.keys(doc.nodes).sort()) {
    const n = doc.nodes[id];
    if (n.type === "shape" || n.type === "vector_path") {
      addPaint(n.fill);
      addPaint(n.stroke);
      if (n.fillGradient) for (const s of n.fillGradient.stops) addPaint(s.color);
      if (n.fillPattern) {
        addPaint(n.fillPattern.color);
        addPaint(n.fillPattern.background);
      }
      if (n.extraStrokes) for (const es of n.extraStrokes) addPaint(es.stroke);
    } else if (n.type === "text") {
      for (const r of n.runs) addPaint(r.ink);
    } else if (n.type === "connector") {
      addPaint(n.stroke);
    } else if (n.type === "labware") {
      addPaint(n.liquid);
    } else if (n.type === "microplate") {
      for (const w of n.wells) addPaint(w.fill);
    } else if (n.type === "data_plot") {
      for (const s of n.series) addPaint(s.color);
      if (n.referenceLines) for (const rl of n.referenceLines) addPaint(rl.color);
    }
  }

  return Array.from(seen).sort();
}

function buildOkabeItoRemapTable(doc: FigSmithDocV1): Map<Hex, Hex> {
  const allColors = collectDocumentHexColors(doc);
  const remap = new Map<Hex, Hex>();
  const usedTargets = new Set<Hex>();

  // Reserve Okabe-Ito / extended CVD colors already present cleanly in the document
  for (const c of allColors) {
    if (EXTENDED_CVD_SET.has(c)) {
      usedTargets.add(c);
    }
  }

  // Pick an UNUSED CVD-safe target; never collapse two distinct series onto the same hex!
  const pickUniqueTarget = (preferredOrder: readonly Hex[]): Hex | null => {
    for (const cand of preferredOrder) {
      if (!usedTargets.has(cand)) {
        usedTargets.add(cand);
        return cand;
      }
    }
    for (const cand of EXTENDED_CVD_PALETTE) {
      if (!usedTargets.has(cand)) {
        usedTargets.add(cand);
        return cand;
      }
    }
    return null; // All 12 distinct CVD targets exhausted -> preserve original hex rather than merging classes
  };

  // First pass: deterministically remap all problematic red & green hues
  const reds: Hex[] = [];
  const greens: Hex[] = [];
  const otherChromatics: Hex[] = [];

  for (const hex of allColors) {
    if (isAchromaticNeutral(hex) || OKABE_ITO_SET.has(hex)) continue;
    const cls = classifyProblematicHue(hex);
    if (cls === "red") reds.push(hex);
    else if (cls === "green") greens.push(hex);
    else otherChromatics.push(hex);
  }

  // Pair red -> Vermillion (#D55E00) and green -> Blue (#0072B2) / Bluish Green (#009E73)
  // so red/green clashes become maximal-contrast CVD-safe pairs (ΔE2000 >> 40 under protan/deutan)
  for (const r of reds) {
    const t = pickUniqueTarget(["#D55E00", "#CC79A7", "#E69F00", "#0072B2", "#009E73", "#56B4E9"]);
    if (t) remap.set(r, t);
  }
  for (const g of greens) {
    const t = pickUniqueTarget(["#0072B2", "#009E73", "#56B4E9", "#E69F00", "#CC79A7", "#D55E00"]);
    if (t) remap.set(g, t);
  }

  // Second pass: catch any remaining pair of non-neutral chromatic colors that collide under CVD (ΔE2000 < 10)
  // Skip remapping if >12 distinct chromatic hues (e.g. continuous heatmap gradient) so distinct classes never merge
  const totalChromaticCount = reds.length + greens.length + otherChromatics.length + Array.from(allColors).filter((c) => OKABE_ITO_SET.has(c)).length;
  if (totalChromaticCount <= EXTENDED_CVD_PALETTE.length) {
    const resolvedPalette: Hex[] = [
      ...Array.from(usedTargets),
      ...otherChromatics.filter((c) => !remap.has(c)),
    ];
    for (let i = 0; i < otherChromatics.length; i++) {
      const c = otherChromatics[i];
      if (remap.has(c)) continue;
      const collides = resolvedPalette.some((other) => other !== c && minCvdDeltaE(c, other) < 10);
      if (collides) {
        const t = pickUniqueTarget(EXTENDED_CVD_PALETTE);
        if (t) {
          remap.set(c, t);
          resolvedPalette.push(t);
        }
      }
    }
  }

  return remap;
}

function applyOkabeItoRemap(doc: FigSmithDocV1): { count: number; mappingEntries: Array<[Hex, Hex]> } {
  const remap = buildOkabeItoRemapTable(doc);
  let count = 0;

  const mapPaint = (p: Paint | null): Paint | null => {
    if (!p) return p;
    const h = normalizeHexOrNull(p);
    if (!h) return p;
    const next = remap.get(h);
    if (next && next !== h) {
      count++;
      return next;
    }
    return p;
  };

  for (const id of Object.keys(doc.nodes).sort()) {
    const n = doc.nodes[id];
    if (n.type === "shape" || n.type === "vector_path") {
      n.fill = mapPaint(n.fill);
      n.stroke = mapPaint(n.stroke);
      if (n.fillGradient) {
        n.fillGradient.stops = n.fillGradient.stops.map((s) => ({
          ...s,
          color: (mapPaint(s.color) ?? s.color) as Paint,
        }));
      }
      if (n.fillPattern) {
        n.fillPattern.color = (mapPaint(n.fillPattern.color) ?? n.fillPattern.color) as Paint;
        if (n.fillPattern.background) {
          n.fillPattern.background = mapPaint(n.fillPattern.background);
        }
      }
      if (n.extraStrokes) {
        n.extraStrokes = n.extraStrokes.map((es) => ({
          ...es,
          stroke: (mapPaint(es.stroke) ?? es.stroke) as Paint,
        }));
      }
    } else if (n.type === "text") {
      n.runs = n.runs.map((r) => ({
        ...r,
        ink: (mapPaint(r.ink) ?? r.ink) as Paint,
      }));
    } else if (n.type === "connector") {
      n.stroke = (mapPaint(n.stroke) ?? n.stroke) as Paint;
    } else if (n.type === "labware") {
      n.liquid = (mapPaint(n.liquid) ?? n.liquid) as Paint;
    } else if (n.type === "microplate") {
      n.wells = n.wells.map((w) => ({
        ...w,
        fill: mapPaint(w.fill),
      }));
    } else if (n.type === "data_plot") {
      n.series = n.series.map((s) => ({
        ...s,
        color: (mapPaint(s.color) ?? s.color) as Paint,
      }));
      if (n.referenceLines) {
        n.referenceLines = n.referenceLines.map((rl) => ({
          ...rl,
          color: rl.color ? ((mapPaint(rl.color) ?? rl.color) as Paint) : rl.color,
        }));
      }
    }
  }

  // Upgrade theme to okabe-ito when palette remapping is active
  if (doc.theme.paletteId !== "okabe-ito") {
    doc.theme = themeFor("okabe-ito");
  }

  return {
    count,
    mappingEntries: Array.from(remap.entries()),
  };
}

// ============================================================================
// Typography, Biological Nomenclature & Panel Badges
// ============================================================================

function detectBioNomenclature(
  text: string,
  requestedMode?: DraftUpgradeOptions["speciesMode"],
): { detected: boolean; speciesMode: SpeciesMode } {
  const trimmed = text.trim();
  if (!trimmed) return { detected: false, speciesMode: requestedMode ?? "auto" };

  let genericBioMatch = false;

  // 1. Species-specific organism phrases take precedence over generic Latin phrases ("in vivo")
  for (const entry of KNOWN_SPECIES_PHRASES) {
    if (entry.pattern.test(trimmed)) {
      if (entry.mode !== "auto") {
        const inferred = requestedMode && requestedMode !== "auto" ? requestedMode : entry.mode;
        return { detected: true, speciesMode: inferred };
      }
      genericBioMatch = true;
    }
  }

  // 2. Token-level HGNC / MGI / bacterial gene detection
  const rawTokens = trimmed.split(/[^A-Za-z0-9_+\-^]+/).filter(Boolean);
  for (const tok of rawTokens) {
    // Strip allele suffixes (e.g. TP53-/-, Trp53fl/fl, KrasG12D)
    const stem = tok.replace(/(?:-\/-|\+\/-|\+\/\+|fl\/fl|flox\/flox|fl\/\+|LSL-[A-Z0-9]+|[A-Z]\d+[A-Z]|\^.+)$/i, "");
    if (KNOWN_HUMAN_GENES.has(tok) || KNOWN_HUMAN_GENES.has(stem)) {
      const mode = requestedMode && requestedMode !== "auto" ? requestedMode : "human_hgnc";
      return { detected: true, speciesMode: mode };
    }
    if (KNOWN_MOUSE_GENES.has(tok) || KNOWN_MOUSE_GENES.has(stem)) {
      const mode = requestedMode && requestedMode !== "auto" ? requestedMode : "mouse_mgi";
      return { detected: true, speciesMode: mode };
    }
  }

  if (BACTERIAL_GENE_RE.test(trimmed)) {
    const mode = requestedMode && requestedMode !== "auto" ? requestedMode : "bacterial";
    return { detected: true, speciesMode: mode };
  }

  if (genericBioMatch || BIO_EXTRA_TOKEN_RE.test(trimmed)) {
    return { detected: true, speciesMode: requestedMode ?? "auto" };
  }

  return { detected: false, speciesMode: requestedMode ?? "auto" };
}

function isStandalonePanelBadgeText(
  t: TextNode,
  originalFontPt: number,
  plotRegions: readonly Box[],
  doc: FigSmithDocV1,
  pm: ParentMap,
): boolean {
  const raw = t.runs.map((r) => r.text).join("").trim();
  if (!/^[a-lA-L]$/.test(raw)) return false;
  // Never overwrite Tukey post-hoc compact significance letters ("a", "b") sitting inside plot interiors!
  const b = worldBounds(doc, t.id, pm);
  const [cx, cy] = b ? boxCenter(b) : t.originMm;
  const insidePlotInterior = plotRegions.some(
    (r) => cx >= r.x + 1 && cx <= r.x + r.w - 1 && cy >= r.y - 1 && cy <= r.y + r.h + 1,
  );
  if (insidePlotInterior) return false;
  if (/\b(tukey|post.?hoc|sig|cld|stat|letter)\b/i.test(t.name) || /tukey/i.test(t.id)) return false;
  return t.originMm[1] <= 35 && (t.runs.every((r) => r.bold) || originalFontPt >= 8 || t.originMm[0] <= 18);
}

function upgradeTypographyAndLabels(
  doc: FigSmithDocV1,
  preset: JournalPreset,
  minFontPtOpt: number,
  speciesModeOpt: DraftUpgradeOptions["speciesMode"],
  lockedSet: ReadonlySet<Id>,
  plotRegions: readonly Box[],
): {
  labelsUpgradedCount: number;
  bioTypesetCount: number;
  panelBadgesUpdated: number;
} {
  const spec = JOURNAL_SPECS[preset];
  const effectiveMinFontPt = mm3(Math.max(minFontPtOpt, spec.minFontPt));
  const pm = parentMap(doc);

  let labelsUpgradedCount = 0;
  let bioTypesetCount = 0;
  let panelBadgesUpdated = 0;
  let hasAnyPanelBadge = false;

  // 1. Upgrade existing panel groups (a/b/c for Nature, A/B/C for Science/Cell)
  const panelGroups = Object.values(doc.nodes)
    .filter((n): n is GroupNode => n.type === "group" && n.panel !== null)
    .sort((a, b) => {
      const ba = worldBounds(doc, a.id, pm);
      const bb = worldBounds(doc, b.id, pm);
      if (!ba || !bb) return a.id.localeCompare(b.id);
      return Math.abs(ba.y - bb.y) > 3.5 ? ba.y - bb.y : ba.x - bb.x;
    });

  panelGroups.forEach((g, idx) => {
    if (!g.panel) return;
    hasAnyPanelBadge = true;
    const expectedLetter = panelLetter(idx, spec.labelCase);
    const targetLabelPt = mm3(Math.max(g.panel.labelPt, spec.labelPt));
    let changed = false;
    if (g.panel.letter !== expectedLetter) {
      g.panel.letter = expectedLetter;
      changed = true;
    }
    if (g.panel.labelPt < targetLabelPt) {
      g.panel.labelPt = targetLabelPt;
      changed = true;
    }
    if (changed) {
      panelBadgesUpdated++;
      labelsUpgradedCount++;
    }
  });

  // 2. Upgrade every TextNode (font floor, Arimo family, bioTypeset, margin clamping for unlocked labels)
  const textNodes = Object.values(doc.nodes)
    .filter((n): n is TextNode => n.type === "text")
    .sort((a, b) => a.id.localeCompare(b.id));

  let standaloneBadgeIndex = 0;
  for (const t of textNodes) {
    let changed = false;
    const originalFontPt = t.fontPt;

    const effScale = Math.max(0.01, minScale(worldMatrix(doc, t.id, pm)));
    const requiredFontPt = mm3(effectiveMinFontPt / effScale);
    if (t.fontPt < requiredFontPt) {
      t.fontPt = requiredFontPt;
      changed = true;
    }

    if (t.fontFamily !== "Arimo") {
      t.fontFamily = "Arimo";
      changed = true;
    }

    // Standalone single-letter panel badges (when no explicit GroupNode panels exist)
    if (panelGroups.length === 0 && isStandalonePanelBadgeText(t, originalFontPt, plotRegions, doc, pm)) {
      hasAnyPanelBadge = true;
      const expectedLetter = panelLetter(standaloneBadgeIndex, spec.labelCase);
      standaloneBadgeIndex++;
      const badgePt = mm3(Math.max(t.fontPt, spec.labelPt, effectiveMinFontPt));
      const curText = t.runs.map((r) => r.text).join("").trim();
      if (curText !== expectedLetter || !t.runs.every((r) => r.bold) || t.fontPt < badgePt) {
        t.runs = [{ text: expectedLetter, bold: true, italic: false, baseline: "normal", ink: t.runs[0]?.ink ?? "#000000" }];
        t.fontPt = badgePt;
        changed = true;
        panelBadgesUpdated++;
      }
    } else {
      // Biological nomenclature auto-detection
      const fullText = t.runs.map((r) => r.text).join("");
      const bio = detectBioNomenclature(fullText, speciesModeOpt);
      if (bio.detected) {
        if (!t.bioTypeset || t.speciesMode !== bio.speciesMode) {
          t.bioTypeset = true;
          t.speciesMode = bio.speciesMode;
          changed = true;
          bioTypesetCount++;
        }
      }
    }

    // Keep unlocked text labels inside >= 4mm outer margins (never move locked nodes)
    if (!lockedSet.has(t.id)) {
      const b = worldBounds(doc, t.id, pm);
      if (b && (b.x < OUTER_MARGIN_MM || b.y < OUTER_MARGIN_MM)) {
        const dx = b.x < OUTER_MARGIN_MM ? mm3(OUTER_MARGIN_MM - b.x) : 0;
        const dy = b.y < OUTER_MARGIN_MM ? mm3(OUTER_MARGIN_MM - b.y) : 0;
        if (dx !== 0 || dy !== 0) {
          t.originMm = [mm3(t.originMm[0] + dx), mm3(t.originMm[1] + dy)];
          changed = true;
        }
      }
    }

    if (changed) {
      labelsUpgradedCount++;
    }
  }

  // 3. Ensure crisp bold panel badge exists if document has content but no panel badge yet
  if (!hasAnyPanelBadge && Object.keys(doc.nodes).length > 0) {
    const badgeLetter = panelLetter(0, spec.labelCase);
    const badgePt = mm3(Math.max(spec.labelPt, effectiveMinFontPt));
    const ink: Hex = doc.artboard.backgroundHex === "#0F172A" || doc.artboard.backgroundHex === "#0D1017" ? "#F8FAFC" : "#000000";
    const badgeY = mm3(OUTER_MARGIN_MM + badgePt * PT_TO_MM);
    const badgeNode = makeText(
      doc,
      [OUTER_MARGIN_MM, badgeY],
      [{ text: badgeLetter, bold: true, italic: false, baseline: "normal", ink }],
      badgePt,
      "left",
      { fontFamily: "Arimo" },
    );
    badgeNode.id = uniqueId(doc, "panel-badge");
    badgeNode.name = `Panel ${badgeLetter}`;
    doc.nodes[badgeNode.id] = badgeNode;
    const targetLayer = doc.layers.find((l) => !l.locked) ?? doc.layers[0];
    targetLayer.roots = [...targetLayer.roots, badgeNode.id];
    panelBadgesUpdated++;
    labelsUpgradedCount++;
  }

  return { labelsUpgradedCount, bioTypesetCount, panelBadgesUpdated };
}

// ============================================================================
// Journal Geometry & Printable Hairline Normalization
// ============================================================================

function upgradeArtboardAndSpines(
  doc: FigSmithDocV1,
  preset: JournalPreset,
  lockedSet: ReadonlySet<Id>,
): { artboardUpdated: boolean; spinesHardened: number } {
  const spec = JOURNAL_SPECS[preset];
  const pm = parentMap(doc);

  let maxContentBottom = 0;
  for (const id of Object.keys(doc.nodes)) {
    const b = worldBounds(doc, id, pm);
    if (b) {
      maxContentBottom = Math.max(maxContentBottom, b.y + b.h);
    }
  }

  const fixedPreset =
    spec.targetPx !== null || preset === "poster-48x36" || preset === "card-16x10" || preset === "card-4x5";
  const desiredHeight = fixedPreset
    ? spec.maxHeightMm
    : mm3(
        Math.min(
          spec.maxHeightMm,
          Math.max(40, doc.artboard.heightMm, maxContentBottom > 0 ? maxContentBottom + OUTER_MARGIN_MM : 0),
        ),
      );
  const bg: ArtboardBackground =
    doc.artboard.backgroundHex === "#0F172A" || doc.artboard.backgroundHex === "#0D1017"
      ? doc.artboard.backgroundHex
      : "#FFFFFF";
  const nextArtboard = artboardFor(preset, desiredHeight, bg);

  const artboardUpdated =
    doc.journalPreset !== preset ||
    doc.artboard.widthMm !== nextArtboard.widthMm ||
    doc.artboard.heightMm !== nextArtboard.heightMm ||
    doc.artboard.backgroundHex !== nextArtboard.backgroundHex;

  doc.journalPreset = preset;
  doc.artboard = nextArtboard;

  // Enforce >= 0.5 pt minimum printable line weight on remaining axis/chrome lines (never altering coordinates)
  let spinesHardened = 0;
  for (const id of Object.keys(doc.nodes).sort()) {
    if (lockedSet.has(id)) continue;
    const n = doc.nodes[id];
    if ((n.type === "shape" && n.kind === "line") || (n.type === "vector_path" && !n.closed && n.fill === null)) {
      if (n.stroke !== null && n.strokePt > 0 && n.strokePt < 0.5) {
        n.strokePt = 0.5;
        spinesHardened++;
      }
    }
  }

  return { artboardUpdated, spinesHardened };
}

// ============================================================================
// Main Public API: upgradeDraftDocument
// ============================================================================

export function upgradeDraftDocument(
  doc: FigSmithDocV1,
  opts?: DraftUpgradeOptions,
): DraftUpgradeResult {
  const preset: JournalPreset = opts?.preset ?? "nature-2col";
  const applyOkabeIto = opts?.applyOkabeIto ?? true;
  const stripChartjunk = opts?.stripChartjunk ?? true;
  const minFontPt = opts?.minFontPt ?? 7.5;
  const speciesMode = opts?.speciesMode;

  // Validate input document so Ghost Visual Diff has a clean base snapshot
  const baseDoc = validateDoc(structuredClone(doc));
  const upgradedDoc = structuredClone(baseDoc);
  const changesSummary: string[] = [];

  const basePM = parentMap(upgradedDoc);

  // 1. Infer plot regions and lock ALL data-bearing nodes BEFORE running chartjunk detection!
  const { plotRegions: initialPlotRegions, spineBoxes, spineIds } = inferPlotRegionsAndSpineBoxes(upgradedDoc, basePM);
  const lockedNodeIds = detectDataBearingNodeIds(upgradedDoc, basePM, initialPlotRegions, spineBoxes, spineIds);
  const lockedSet = new Set<Id>(lockedNodeIds);

  // 2. Identify chartjunk (guaranteed disjoint from lockedSet — never deletes a locked data mark!)
  const junk = detectChartjunk(upgradedDoc, basePM, lockedSet, [...initialPlotRegions], spineBoxes);
  const removedIds = stripChartjunk
    ? new Set<Id>(Array.from(junk.chartjunkIds).filter((id) => !lockedSet.has(id)))
    : new Set<Id>();

  // 3. Strip chartjunk nodes (guaranteed disjoint from lockedNodeIds)
  let chartjunkRemovedCount = 0;
  if (stripChartjunk && removedIds.size > 0) {
    removeNodesFromDoc(upgradedDoc, removedIds);
    chartjunkRemovedCount = removedIds.size;
    const parts: string[] = [];
    if (junk.bgRemoved > 0) parts.push(`${junk.bgRemoved} background rect${junk.bgRemoved > 1 ? "s" : ""}`);
    if (junk.gridlinesRemoved > 0) parts.push(`${junk.gridlinesRemoved} interior gridline${junk.gridlinesRemoved > 1 ? "s" : ""}`);
    if (junk.spinesRemoved > 0) parts.push(`${junk.spinesRemoved} redundant frame border${junk.spinesRemoved > 1 ? "s" : ""}`);
    changesSummary.push(`Stripped ${chartjunkRemovedCount} chartjunk element${chartjunkRemovedCount > 1 ? "s" : ""} (${parts.join(", ")})`);
  }

  // 4. Apply CVD-safe Okabe-Ito color remapping (preserves neutral inks/paper and all coordinates)
  let colorsRemappedCount = 0;
  if (applyOkabeIto) {
    const remapResult = applyOkabeItoRemap(upgradedDoc);
    colorsRemappedCount = remapResult.count;
    if (colorsRemappedCount > 0) {
      const pairs = remapResult.mappingEntries.map(([src, dst]) => `${src}→${dst}`).join(", ");
      changesSummary.push(`Remapped ${colorsRemappedCount} non-CVD paint${colorsRemappedCount > 1 ? "s" : ""} to Okabe-Ito (${pairs})`);
    }
  }

  // 5. Enforce journal preset geometry, >= 4mm outer margins, and printable stroke floor
  const { artboardUpdated, spinesHardened } = upgradeArtboardAndSpines(upgradedDoc, preset, lockedSet);
  if (artboardUpdated) {
    changesSummary.push(
      `Formatted artboard for ${preset} (${upgradedDoc.artboard.widthMm}×${upgradedDoc.artboard.heightMm} mm, ≥${OUTER_MARGIN_MM} mm margins)`,
    );
  }
  if (spinesHardened > 0) {
    changesSummary.push(`Hardened ${spinesHardened} hairline axis spine${spinesHardened > 1 ? "s" : ""} to ≥0.5 pt`);
  }

  // 6. Upgrade typography (font floor, Arimo family), bioTypeset gene/species nomenclature, and panel badges
  const { labelsUpgradedCount, bioTypesetCount, panelBadgesUpdated } = upgradeTypographyAndLabels(
    upgradedDoc,
    preset,
    minFontPt,
    speciesMode,
    lockedSet,
    junk.plotRegions,
  );
  if (labelsUpgradedCount > 0) {
    const details: string[] = [`Arimo ≥${mm3(Math.max(minFontPt, JOURNAL_SPECS[preset].minFontPt))} pt`];
    if (bioTypesetCount > 0) details.push(`${bioTypesetCount} bioTypeset gene/species label${bioTypesetCount > 1 ? "s" : ""}`);
    if (panelBadgesUpdated > 0) details.push(`${panelBadgesUpdated} ${JOURNAL_SPECS[preset].labelCase === "lower" ? "lowercase" : "uppercase"} bold panel badge${panelBadgesUpdated > 1 ? "s" : ""}`);
    changesSummary.push(`Upgraded ${labelsUpgradedCount} label${labelsUpgradedCount > 1 ? "s" : ""} (${details.join(", ")})`);
  }

  // 7. Strict schema validation on upgradedDoc
  const validatedUpgraded = validateDoc(upgradedDoc);

  // 8. Verify DataCoordinateLock zero-drift invariant
  const lockReport = verifyDataCoordinateLock(baseDoc, validatedUpgraded, lockedNodeIds);
  if (lockReport.lockedNodeIds.length > 0) {
    changesSummary.push(
      `DataCoordinateLock verified ${lockReport.lockedNodeIds.length} data node${lockReport.lockedNodeIds.length > 1 ? "s" : ""} (${lockReport.maxDriftMm.toFixed(3)} mm drift)`,
    );
  }

  // 9. Build Ghost Visual Diff ProposalBranch for hunk-by-hunk scientist review
  const proposal = createProposalBranch(baseDoc, validatedUpgraded, {
    id: `draft-upgrade-${baseDoc.documentId}`,
    label: `Upgrade Draft → ${preset}`,
  });

  return {
    upgradedDoc: validatedUpgraded,
    proposal,
    lockReport,
    changesSummary,
    chartjunkRemovedCount,
    colorsRemappedCount,
    labelsUpgradedCount,
  };
}

// ============================================================================
// Raw SVG Import -> Validated FigSmithDocV1 -> upgradeDraftDocument
// ============================================================================

function sanitizeDocId(filename?: string): Id {
  const stem = (filename ?? "imported-draft")
    .replace(/\.[^/.]+$/, "")
    .replace(/[^A-Za-z0-9_.:-]+/g, "-")
    .replace(/^[^A-Za-z0-9]+/, "")
    .slice(0, 96);
  return stem ? `draft-${stem}` : "draft-imported";
}

function normalizeDeg(deg: number): number {
  if (!Number.isFinite(deg)) return 0;
  let d = deg % 360;
  if (d >= 180) d -= 360;
  if (d < -180) d += 360;
  const r = mm3(d);
  return r >= 180 ? -180 : r;
}

function clampOpacity(op: number): number {
  if (!Number.isFinite(op)) return 1;
  return mm3(Math.max(0, Math.min(1, op)));
}

function sanitizeDashArray(dash?: number[]): number[] | undefined {
  if (!dash || dash.length === 0) return undefined;
  const out = dash
    .map((v) => mm3(Math.max(0.001, Math.min(1000, Number.isFinite(v) ? v : 1))))
    .slice(0, 32);
  return out.length > 0 ? out : undefined;
}

function sanitizeAnchors(anchors: readonly PathAnchor[]): PathAnchor[] {
  return anchors.slice(0, 4096).map((a) => {
    const out: PathAnchor = { x: mm3(a.x), y: mm3(a.y) };
    if (a.inX !== undefined && a.inY !== undefined && Number.isFinite(a.inX) && Number.isFinite(a.inY)) {
      out.inX = mm3(a.inX);
      out.inY = mm3(a.inY);
    }
    if (a.outX !== undefined && a.outY !== undefined && Number.isFinite(a.outX) && Number.isFinite(a.outY)) {
      out.outX = mm3(a.outX);
      out.outY = mm3(a.outY);
    }
    if (a.smooth !== undefined) out.smooth = Boolean(a.smooth);
    return out;
  });
}

function parseRootSvgScaleMm(svgText: string): number | null {
  const svgTagMatch = /<svg\b([^>]*)>/i.exec(svgText);
  if (!svgTagMatch) return null;
  const attrs = svgTagMatch[1];
  const getAttr = (name: string): string | undefined => {
    const m = new RegExp(`\\b${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)')`, "i").exec(attrs);
    return m ? (m[1] ?? m[2]) : undefined;
  };
  const vbRaw = getAttr("viewBox");
  if (!vbRaw) return null;
  const vb = vbRaw.trim().split(/[\s,]+/).map(Number);
  if (vb.length !== 4 || !vb.every(Number.isFinite) || vb[2] <= 0 || vb[3] <= 0) return null;

  const parseDimMm = (raw: string | undefined): number | null => {
    if (!raw) return null;
    const m = /^\s*([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|in|pt|pc|px)?\s*$/i.exec(raw);
    if (!m) return null;
    const v = Number(m[1]);
    if (!Number.isFinite(v) || v <= 0) return null;
    switch ((m[2] ?? "px").toLowerCase()) {
      case "mm": return v;
      case "cm": return v * 10;
      case "in": return v * 25.4;
      case "pt": return v * PT_TO_MM;
      case "pc": return v * 12 * PT_TO_MM;
      default: return (v * 25.4) / 96;
    }
  };

  const wMm = parseDimMm(getAttr("width"));
  const hMm = parseDimMm(getAttr("height"));
  if (wMm === null || hMm === null) return null;
  return (wMm / vb[2] + hMm / vb[3]) / 2;
}

/**
 * Normalize explicit physical CSS `font-size` units (`pt`, `mm`, `cm`, `in`) into the SVG's own
 * viewBox user units so `parseIllustratorSvgToNodes` recovers exact physical `fontPt` regardless
 * of whether the SVG viewBox is authored in `mm`, `pt`, or `px`.
 */
function normalizeSvgPhysicalFontSizes(svgText: string): string {
  const scaleMm = parseRootSvgScaleMm(svgText);
  if (!scaleMm || !Number.isFinite(scaleMm) || scaleMm <= 0) return svgText;
  // illustratorBridge's parseFontLengthUserUnits already matches 96 dpi (25.4/96 mm/userUnit)
  const cssPxMm = 25.4 / 96;
  if (Math.abs(scaleMm - cssPxMm) < 1e-4) return svgText;

  const toUserUnits = (val: number, unit: string): string => {
    let mmVal = val;
    switch (unit.toLowerCase()) {
      case "pt": mmVal = val * PT_TO_MM; break;
      case "mm": mmVal = val; break;
      case "cm": mmVal = val * 10; break;
      case "in": mmVal = val * 25.4; break;
      default: return `${val}${unit}`;
    }
    return String(Number((mmVal / scaleMm).toFixed(4)));
  };

  // Rewrite attribute form: font-size="5pt" -> font-size="1.7639"
  let out = svgText.replace(
    /(\bfont-size\s*=\s*["']\s*)([0-9]+(?:\.[0-9]+)?)\s*(pt|mm|cm|in)(\s*["'])/gi,
    (_m, pre: string, num: string, unit: string, post: string) => `${pre}${toUserUnits(Number(num), unit)}${post}`,
  );
  // Rewrite CSS style form: font-size: 5pt -> font-size: 1.7639px
  out = out.replace(
    /(\bfont-size\s*:\s*)([0-9]+(?:\.[0-9]+)?)\s*(pt|mm|cm|in)\b/gi,
    (_m, pre: string, num: string, unit: string) => `${pre}${toUserUnits(Number(num), unit)}`,
  );
  return out;
}

function sanitizeFillGradient(raw: FillGradient | undefined): FillGradient | undefined {
  if (!raw || !Array.isArray(raw.stops) || raw.stops.length < 2) return undefined;
  const stops = raw.stops.slice(0, 16).map((s) => {
    const color = sanitizePaint(s.color, "#000000") ?? "#000000";
    const stop: FillGradient["stops"][number] = {
      offset: mm3(Math.max(0, Math.min(1, Number.isFinite(s.offset) ? s.offset : 0))),
      color,
    };
    if (s.opacity !== undefined && Number.isFinite(s.opacity)) {
      stop.opacity = clampOpacity(s.opacity);
    }
    return stop;
  });
  stops.sort((a, b) => a.offset - b.offset);
  if (raw.kind === "radial") {
    const out: FillGradient = {
      kind: "radial",
      stops,
      cx: raw.cx !== undefined ? clampOpacity(raw.cx) : 0.5,
      cy: raw.cy !== undefined ? clampOpacity(raw.cy) : 0.5,
      r: raw.r !== undefined ? mm3(Math.max(0.01, Math.min(1, raw.r))) : 0.5,
    };
    if (raw.fx !== undefined) out.fx = clampOpacity(raw.fx);
    if (raw.fy !== undefined) out.fy = clampOpacity(raw.fy);
    return out;
  }
  return {
    kind: "linear",
    angleDeg: mm3(Math.max(-180, Math.min(360, Number.isFinite(raw.angleDeg) ? raw.angleDeg : 0))),
    stops,
  };
}

function sanitizeImportedNode(raw: ImportedSceneNode): SceneNode | null {
  if (raw.type === "group") {
    const g: GroupNode = {
      id: raw.id,
      name: raw.name || raw.id,
      visible: Boolean(raw.visible),
      locked: Boolean(raw.locked),
      opacity: clampOpacity(raw.opacity),
      creditIds: [],
      originMm: [mm3(raw.originMm[0]), mm3(raw.originMm[1])],
      rotationDeg: normalizeDeg(raw.rotationDeg),
      scale: mm3(Math.max(0.001, raw.scale || 1)),
      type: "group",
      children: [...raw.children],
      panel: raw.panel ?? null,
    };
    if (raw.clipChildId) g.clipChildId = raw.clipChildId;
    return g;
  }

  if (raw.type === "text") {
    const runs: Run[] = raw.runs
      .filter((r) => typeof r.text === "string" && r.text.length > 0)
      .slice(0, 256)
      .map((r) => ({
        text: r.text,
        bold: Boolean(r.bold),
        italic: Boolean(r.italic),
        baseline: r.baseline === "sub" || r.baseline === "super" ? r.baseline : "normal",
        ink: (sanitizePaint(r.ink, "#000000") ?? "#000000") as Paint,
      }));
    if (runs.length === 0) return null;

    const t: TextNode = {
      id: raw.id,
      name: raw.name || raw.id,
      visible: Boolean(raw.visible),
      locked: Boolean(raw.locked),
      opacity: clampOpacity(raw.opacity),
      creditIds: [],
      originMm: [mm3(raw.originMm[0]), mm3(raw.originMm[1])],
      rotationDeg: normalizeDeg(raw.rotationDeg),
      scale: mm3(Math.max(0.001, raw.scale || 1)),
      type: "text",
      runs,
      fontPt: mm3(Math.max(0.5, Math.min(1000, Number.isFinite(raw.fontPt) ? raw.fontPt : 8))),
      align: raw.align === "center" || raw.align === "right" ? raw.align : "left",
    };
    if (raw.fontFamily && /^[A-Za-z0-9 _.\-+]{1,64}$/.test(raw.fontFamily)) {
      t.fontFamily = raw.fontFamily;
    }
    return t;
  }

  if (raw.type === "shape") {
    const s = raw as ImportedBrushNode;
    const fill = sanitizePaint(s.fill, null);
    const stroke = sanitizePaint(s.stroke, null);
    const strokePt = mm3(Math.max(0, Math.min(1000, Number.isFinite(s.strokePt) ? s.strokePt : 0)));
    const dash = sanitizeDashArray(s.dash);

    // Handle lines with negative deltas (e.g. right-to-left or bottom-to-top SVG <line>)
    if (s.kind === "line" && (s.widthMm < 0 || s.heightMm < 0)) {
      if (Math.abs(s.heightMm) <= 1e-6 && s.widthMm < 0) {
        const line: ShapeNode = {
          id: s.id,
          name: s.name || s.id,
          visible: Boolean(s.visible),
          locked: Boolean(s.locked),
          opacity: clampOpacity(s.opacity),
          creditIds: [],
          originMm: [mm3(s.originMm[0] + s.widthMm), mm3(s.originMm[1])],
          rotationDeg: normalizeDeg(s.rotationDeg),
          scale: mm3(Math.max(0.001, s.scale || 1)),
          type: "shape",
          kind: "line",
          widthMm: mm3(-s.widthMm),
          heightMm: 0,
          radiusMm: 0,
          fill: null,
          stroke: stroke ?? "#000000",
          strokePt: strokePt > 0 ? strokePt : 0.75,
        };
        if (s.strokeDash) line.strokeDash = s.strokeDash;
        if (dash) line.dash = dash;
        return line;
      }
      if (Math.abs(s.widthMm) <= 1e-6 && s.heightMm < 0) {
        const line: ShapeNode = {
          id: s.id,
          name: s.name || s.id,
          visible: Boolean(s.visible),
          locked: Boolean(s.locked),
          opacity: clampOpacity(s.opacity),
          creditIds: [],
          originMm: [mm3(s.originMm[0]), mm3(s.originMm[1] + s.heightMm)],
          rotationDeg: normalizeDeg(s.rotationDeg),
          scale: mm3(Math.max(0.001, s.scale || 1)),
          type: "shape",
          kind: "line",
          widthMm: 0,
          heightMm: mm3(-s.heightMm),
          radiusMm: 0,
          fill: null,
          stroke: stroke ?? "#000000",
          strokePt: strokePt > 0 ? strokePt : 0.75,
        };
        if (s.strokeDash) line.strokeDash = s.strokeDash;
        if (dash) line.dash = dash;
        return line;
      }
      // Diagonal line with negative delta -> lossless 2-anchor VectorPathNode
      const vp: VectorPathNode = {
        id: s.id,
        name: s.name || s.id,
        visible: Boolean(s.visible),
        locked: Boolean(s.locked),
        opacity: clampOpacity(s.opacity),
        creditIds: [],
        originMm: [mm3(s.originMm[0]), mm3(s.originMm[1])],
        rotationDeg: normalizeDeg(s.rotationDeg),
        scale: mm3(Math.max(0.001, s.scale || 1)),
        type: "vector_path",
        anchors: [
          { x: 0, y: 0 },
          { x: mm3(s.widthMm), y: mm3(s.heightMm) },
        ],
        closed: false,
        fill: null,
        stroke: stroke ?? "#000000",
        strokePt: strokePt > 0 ? strokePt : 0.75,
      };
      if (dash) vp.dash = dash;
      return vp;
    }

    const shape: ShapeNode = {
      id: s.id,
      name: s.name || s.id,
      visible: Boolean(s.visible),
      locked: Boolean(s.locked),
      opacity: clampOpacity(s.opacity),
      creditIds: [],
      originMm: [mm3(s.originMm[0]), mm3(s.originMm[1])],
      rotationDeg: normalizeDeg(s.rotationDeg),
      scale: mm3(Math.max(0.001, s.scale || 1)),
      type: "shape",
      kind: s.kind,
      widthMm: mm3(Math.max(0, s.widthMm)),
      heightMm: mm3(Math.max(0, s.heightMm)),
      radiusMm: mm3(Math.max(0, s.radiusMm ?? 0)),
      fill,
      stroke,
      strokePt,
    };
    const fillGradient = sanitizeFillGradient(s.fillGradient);
    if (fillGradient) shape.fillGradient = fillGradient;
    if (s.cornerRadiusMm !== undefined && s.cornerRadiusMm > 0) shape.cornerRadiusMm = mm3(s.cornerRadiusMm);
    if (s.strokeDash) shape.strokeDash = s.strokeDash;
    if (dash) shape.dash = dash;
    if (s.sides !== undefined && (s.kind === "polygon" || s.kind === "star")) {
      shape.sides = Math.max(3, Math.min(64, Math.round(s.sides)));
    }
    if (s.innerRadiusRatio !== undefined && s.kind === "star") {
      shape.innerRadiusRatio = mm3(Math.max(0.05, Math.min(0.99, s.innerRadiusRatio)));
    }
    return shape;
  }

  if (raw.type === "vector_path") {
    const vpRaw = raw as VectorPathNodeSpec;
    const anchors = sanitizeAnchors(vpRaw.anchors);
    if (anchors.length < 2) return null;
    const fill = sanitizePaint(vpRaw.fill, null);
    const stroke = sanitizePaint(vpRaw.stroke, null);
    const strokePt = mm3(Math.max(0, Math.min(1000, Number.isFinite(vpRaw.strokePt) ? vpRaw.strokePt : 0)));
    const dash = sanitizeDashArray(vpRaw.dash);

    const vp: VectorPathNode = {
      id: vpRaw.id,
      name: vpRaw.name || vpRaw.id,
      visible: Boolean(vpRaw.visible),
      locked: Boolean(vpRaw.locked),
      opacity: clampOpacity(vpRaw.opacity),
      creditIds: [],
      originMm: [mm3(vpRaw.originMm[0]), mm3(vpRaw.originMm[1])],
      rotationDeg: normalizeDeg(vpRaw.rotationDeg),
      scale: mm3(Math.max(0.001, vpRaw.scale || 1)),
      type: "vector_path",
      anchors,
      closed: Boolean(vpRaw.closed),
      fill: fill && PAINT_RE.test(fill) ? fill : null,
      stroke: stroke && PAINT_RE.test(stroke) ? stroke : null,
      strokePt,
    };
    const fillGradient = sanitizeFillGradient(vpRaw.fillGradient);
    if (fillGradient) vp.fillGradient = fillGradient;
    if (dash) vp.dash = dash;
    if (vpRaw.lineCap) vp.lineCap = vpRaw.lineCap;
    if (vpRaw.lineJoin) vp.lineJoin = vpRaw.lineJoin;
    if (vpRaw.markerStart) vp.markerStart = vpRaw.markerStart;
    if (vpRaw.markerEnd) vp.markerEnd = vpRaw.markerEnd;
    if (vpRaw.flipX) vp.flipX = true;
    if (vpRaw.flipY) vp.flipY = true;
    return vp;
  }

  return null;
}

function importDraftSvgToDoc(svgText: string, filename?: string, fallbackPreset: JournalPreset = "nature-2col"): {
  doc: FigSmithDocV1;
  droppedElements: number;
} {
  const normalizedSvg = normalizeSvgPhysicalFontSizes(svgText);
  const parsed = parseIllustratorSvgToNodes(normalizedSvg);

  const cleanNodes: Record<Id, SceneNode> = {};
  for (const [id, rawNode] of Object.entries(parsed.nodes)) {
    const sanitized = sanitizeImportedNode(rawNode);
    if (sanitized) cleanNodes[id] = sanitized;
  }

  // Prune any dangling child IDs / clipChildId inside groups
  for (const n of Object.values(cleanNodes)) {
    if (n.type === "group") {
      n.children = n.children.filter((cid) => Object.hasOwn(cleanNodes, cid));
      if (n.clipChildId && (!n.children.includes(n.clipChildId) || !Object.hasOwn(cleanNodes, n.clipChildId))) {
        delete n.clipChildId;
      }
    }
  }

  // Build validated layers containing every top-level root exactly once
  const claimedInGroup = new Set<Id>();
  for (const n of Object.values(cleanNodes)) {
    if (n.type === "group") {
      for (const cid of n.children) claimedInGroup.add(cid);
    }
  }

  const assignedRoots = new Set<Id>();
  const cleanLayers: Layer[] = [];
  for (let i = 0; i < parsed.layers.length; i++) {
    const src = parsed.layers[i];
    const roots = src.roots.filter((rid) => {
      if (!Object.hasOwn(cleanNodes, rid) || claimedInGroup.has(rid) || assignedRoots.has(rid)) return false;
      assignedRoots.add(rid);
      return true;
    });
    cleanLayers.push({
      id: src.id || `layer-${i + 1}`,
      name: src.name || `Layer ${i + 1}`,
      visible: src.visible,
      locked: src.locked,
      roots,
    });
  }

  if (cleanLayers.length === 0) {
    cleanLayers.push({ id: "layer-1", name: "Imported Draft", visible: true, locked: false, roots: [] });
  }

  // Attach any remaining unparented nodes cleanly to the first layer
  for (const id of Object.keys(cleanNodes)) {
    if (!claimedInGroup.has(id) && !assignedRoots.has(id)) {
      cleanLayers[0].roots.push(id);
      assignedRoots.add(id);
    }
  }

  const widthMm = mm3(Math.max(10, Math.min(10000, parsed.sourceDimensionsMm.widthMm || 150)));
  const heightMm = mm3(Math.max(10, Math.min(10000, parsed.sourceDimensionsMm.heightMm || 100)));

  const metaPreset = parsed.roundtripMetadata?.journalPreset;
  const initialPreset: JournalPreset =
    metaPreset && Object.hasOwn(JOURNAL_SPECS, metaPreset)
      ? (metaPreset as JournalPreset)
      : fallbackPreset;

  const doc: FigSmithDocV1 = {
    schemaVersion: "figsmith-v1.0.0",
    documentId: sanitizeDocId(filename),
    title: filename ? filename.replace(/\.[^/.]+$/, "") : parsed.roundtripMetadata?.title ?? "Imported Draft",
    journalPreset: initialPreset,
    artboard: {
      unit: "mm",
      widthMm,
      heightMm,
      bleedMm: 0,
      backgroundHex: "#FFFFFF",
    },
    theme: themeFor("editorial"),
    layers: cleanLayers,
    nodes: cleanNodes,
    attribution: {},
    provenance: {},
    captionPanelRefs: null,
  };

  return { doc: validateDoc(doc), droppedElements: parsed.droppedElements ?? 0 };
}

/**
 * Parse a raw SVG string (e.g., messy ggplot2 / matplotlib / Prism / Illustrator export)
 * into a validated `FigSmithDocV1` and upgrade it to publication-grade journal quality
 * with `DataCoordinateLock` zero-drift verification and a `ProposalBranch` Ghost Visual Diff.
 */
export function upgradeDraftSvgString(
  svgText: string,
  filename?: string,
  opts?: DraftUpgradeOptions,
): DraftUpgradeResult {
  const targetPreset = opts?.preset ?? "nature-2col";
  const { doc: baseDoc, droppedElements } = importDraftSvgToDoc(svgText, filename, targetPreset);
  const res = upgradeDraftDocument(baseDoc, opts);
  if (droppedElements > 0) {
    res.lockReport = {
      ...res.lockReport,
      verifiedZeroDrift: false,
      droppedSourceElements: droppedElements,
      unverifiedReason: `${droppedElements} source SVG graphical element(s) could not be imported losslessly.`,
    };
  }
  return res;
}
