// Scene → ordered world-mm display list (TypeScript engine; mirrors §5 `frame`).
// Rich paints (linear/radial gradients, focal points, alpha, hatch patterns, clips,
// soft drop shadows, flips, subtle chroma tint, all 9 SBGN connectors + badges) are
// transformed once into world mm and lowered 1:1 by CanvasRenderer.ts and exportFigure.ts.
import {
  arrowHead,
  barHead,
  circle,
  diamondHead,
  dnaRenderOps,
  labwarePaths,
  membraneRenderOps,
  necessaryBarHead,
  openTriangleHead,
  plateRenderOps,
  polyline,
  rect,
  type LocalOp,
  type LocalPath,
  type RichPaint as BioRichPaint,
  type ShadowSpec,
} from "../bio/primitives";
import { hexToOklab, oklabToHex } from "../color/color";
import type { EvaluatedFrame, NodeMotionState } from "../motion/types";
import {
  anchorsToPathCmds,
  apply,
  connectorPath,
  DEFAULT_DATA_PLOT_HEIGHT_MM,
  DEFAULT_DATA_PLOT_WIDTH_MM,
  DEFAULT_PROTEIN_SIZE_MM,
  getProteinProjectionCache,
  hasPose,
  IDENTITY,
  intersects,
  localBox,
  localFlipMatrix,
  measureText,
  minScale,
  mul,
  parentMap,
  poseMatrix,
  routeConnectorAuto,
  routeConnectorBetween,
  sampleAtDistance,
  sampleCmdsArcLength,
  shapeOrPathLocalCmds,
  textLines,
  transformBox,
  transformCmds,
  union,
  worldBounds,
  worldMatrix,
  wrapTextLines,
  type Mat,
  type ParentMap,
} from "../scene/geometry";
import {
  booleanPathsMulti,
  buildCalloutPath,
  buildEllipsePath,
  buildPolygonPath,
  buildRectPath,
  buildRoundedRectPath,
  buildStarPath,
} from "../scene/vectorMath";
export { connectorPath, routeConnectorAuto };
import { PT_TO_MM } from "../scene/registry";
import { MAX_EXPANDED_NODES } from "../scene/validate";
import type {
  BlendMode,
  BooleanOp,
  Box,
  Cmd,
  ConnectorNode,
  DataBoundPlotNode,
  DataPlotSeries,
  DataPlotShape,
  ExtraStroke,
  FigSmithDocV1,
  FillGradient,
  FillPattern,
  FillRule,
  Hash,
  Hex,
  Id,
  NormRect,
  Paint,
  ParametricProteinNode,
  PatternKind,
  Point,
  PosedNode,
  SceneNode,
  ShapeNode,
  StrokeMarker,
  SymbolDef,
  Theme,
  VectorPathNode,
  Well,
  WidthStop,
} from "../scene/types";

export type { ShadowSpec } from "../bio/primitives";

function ownGet<T>(map: Record<string, T> | undefined, key: string): T | undefined {
  return map && Object.hasOwn(map, key) ? map[key] : undefined;
}

export type PatternPaintSpec = {
  kind: "pattern";
  patternKind: PatternKind;
  color: Hex;
  background?: Hex | null;
  spacingMm: number;
  strokePt: number;
  opacity?: number;
};

export type LinearGradientPaint = Extract<BioRichPaint, { kind: "linear" }> & { gradientTransform?: Mat };
export type RadialGradientPaint = Extract<BioRichPaint, { kind: "radial" }> & { gradientTransform?: Mat };
export type HatchPaint = Extract<BioRichPaint, { kind: "hatch" }>;
export type RichPaint = LinearGradientPaint | RadialGradientPaint | HatchPaint | PatternPaintSpec;

export type PathDraw = {
  op: "path";
  id: Id;
  path: Cmd[];
  fill: Hex | null;
  fillPaint?: RichPaint | null;
  fillOpacity?: number;
  fillRule?: FillRule;
  stroke: Hex | null;
  strokePt: number;
  strokeOpacity?: number;
  strokeCap?: "round" | "butt" | "square";
  strokeJoin?: "miter" | "round" | "bevel";
  dash?: number[];
  dashOffset?: number;
  shadow?: ShadowSpec | null;
  blendMode?: BlendMode;
  dataShader?: string;
  ui?: boolean;
};

export type SpriteDraw = {
  op: "sprite";
  id: Id;
  key: string;
  iconId: Id;
  box: { x: number; y: number; w: number; h: number };
  rotationDeg: number;
  matrix?: Mat;
  cropRect?: NormRect;
  flipX?: boolean;
  flipY?: boolean;
  recolor: RecolorSpec | null;
  tintHex?: Hex | null;
  tintAmount?: number;
  shadow?: ShadowSpec | null;
  media?: string;
};

export type TextRunDraw = { text: string; bold: boolean; italic: boolean; baseline: "normal" | "sub" | "super"; ink: Hex; math: boolean };
export type TextDraw = {
  op: "text";
  id: Id;
  at: Point;
  rotationDeg: number;
  scale: number;
  matrix?: Mat;
  fontPt: number;
  align: "left" | "center" | "right";
  lines: TextRunDraw[][];
  fontFamily?: string;
  lineHeight?: number;
  letterSpacingEm?: number;
  haloHex?: Hex;
  haloPt?: number;
  textPath?: { cmds: Cmd[]; offset: number };
  outlined?: boolean;
};
export type PushDraw = {
  op: "push";
  opacity: number;
  clip: Point[] | null;
  clipCmds?: Cmd[] | null;
  clipRule?: FillRule;
  clipRect?: Box | null;
  shadow?: ShadowSpec | null;
  blendMode?: BlendMode;
  groupId?: string;
  groupName?: string;
  isLayer?: boolean;
  booleanOp?: BooleanOp;
};
export type PopDraw = { op: "pop" };
export type LocalDraw = PathDraw | SpriteDraw | TextDraw | PushDraw | PopDraw;

/** How studio-harmonized icons map data-bio-token fills onto theme slots. */
export type RecolorSpec = { primary: Hex; secondary: Hex; accent: Hex; highlight: Hex; slot: Hex; neutral: Hex; stroke: Hex };

export function resolvePaint(theme: Theme, p: Paint): Hex {
  if (p.startsWith("#")) return p;
  if (p === "stroke") return theme.stroke;
  const i = Number(p.slice(4)) - 1;
  return theme.slots[i] ?? theme.stroke;
}

const MATH_RE = /[Ͱ-Ͽ←-⇿∀-⋿±×÷∞≤≥µ]/;

// ---- V4 Pure-Vector Editorial Shaders (zero <filter> / <feGaussianBlur>) ----

export const WARM_SLATE_SHADOW_HEX: Hex = "#2E3540";
export const AMBIENT_CONTACT_TIERS: readonly { tier: 0 | 1 | 2; expandFactor: number; dropFactor: number; opacity: number }[] = [
  { tier: 2, expandFactor: 0.85, dropFactor: 0.8, opacity: 0.035 },
  { tier: 1, expandFactor: 0.45, dropFactor: 0.5, opacity: 0.07 },
  { tier: 0, expandFactor: 0.15, dropFactor: 0.25, opacity: 0.12 },
];

/**
 * Pure-vector 3-step concentric AmbientContact shadow rings (outermost to innermost),
 * matching `crates/figsmith-core/src/editorial_shaders.rs` with zero SVG filters.
 */
export function buildAmbientContactShadowPaths(
  bounds: Box,
  radiusMm = 0,
  elevationMm = 1.0,
): Array<{ tier: 0 | 1 | 2; cmds: Cmd[]; fill: Hex; fillOpacity: number }> {
  const elev = Number.isFinite(elevationMm) && elevationMm > 0 ? elevationMm : 0.5;
  const baseR = Number.isFinite(radiusMm) ? Math.max(0, radiusMm) : 0;
  return AMBIENT_CONTACT_TIERS.map(({ tier, expandFactor, dropFactor, opacity }) => {
    const expand = expandFactor * elev;
    const dy = dropFactor * elev;
    const w = Math.max(0, bounds.w + 2 * expand);
    const h = Math.max(0, bounds.h + 2 * expand);
    const r = Math.max(0, Math.min(baseR > 0 ? baseR + expand : expand * 0.6, w / 2, h / 2));
    return {
      tier,
      cmds: rect(bounds.x - expand, bounds.y - expand + dy, w, h, r),
      fill: WARM_SLATE_SHADOW_HEX,
      fillOpacity: opacity,
    };
  });
}

function buildRimBevelPaths(
  bounds: Box,
  radiusMm = 0,
  lightAngleDeg = 135,
): { clipCmds: Cmd[]; highlightCmds: Cmd[]; shadowCmds: Cmd[] } {
  const r = Math.max(0, Math.min(radiusMm, bounds.w / 2, bounds.h / 2));
  const rad = (lightAngleDeg * Math.PI) / 180;
  const ux = Math.cos(rad);
  const uy = Math.sin(rad);
  const minSide = Math.max(0, Math.min(bounds.w, bounds.h));
  const hiOff = Math.min(minSide * 0.25, Math.max(0.18, Math.min(0.55, minSide * 0.045)));
  const shOff = Math.min(minSide * 0.3, Math.max(0.28, Math.min(0.85, minSide * 0.065)));
  const clipCmds = rect(bounds.x, bounds.y, bounds.w, bounds.h, r);
  const highlightCmds = [...clipCmds, ...rect(bounds.x + ux * hiOff, bounds.y + uy * hiOff, bounds.w, bounds.h, r)];
  const shadowCmds = [...clipCmds, ...rect(bounds.x - ux * shOff, bounds.y - uy * shOff, bounds.w, bounds.h, r)];
  return { clipCmds, highlightCmds, shadowCmds };
}

function buildStipplePathCmds(bounds: Box, seed = 1337): Cmd[] {
  if (bounds.w <= 0 || bounds.h <= 0) return [];
  const step = Math.max(1.2, Math.min(3.5, Math.min(bounds.w, bounds.h) * 0.14));
  const dotR = Math.max(0.12, Math.min(0.28, step * 0.16));
  const cmds: Cmd[] = [];
  let state = (seed >>> 0) || 1;
  const nextRand = () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 4294967296;
  };
  let count = 0;
  for (let y = bounds.y + step * 0.5; y < bounds.y + bounds.h && count < 400; y += step) {
    for (let x = bounds.x + step * 0.5; x < bounds.x + bounds.w && count < 400; x += step) {
      const jx = x + (nextRand() - 0.5) * step * 0.65;
      const jy = y + (nextRand() - 0.5) * step * 0.65;
      if (jx - dotR >= bounds.x && jx + dotR <= bounds.x + bounds.w && jy - dotR >= bounds.y && jy + dotR <= bounds.y + bounds.h) {
        cmds.push(...circle(jx, jy, dotR));
        count++;
      }
    }
  }
  return cmds;
}

// ---- V4 Variable-Width Stroke Expansion (`VectorPathNode.widthProfile`) ----

function evalWidthProfile(stops: readonly WidthStop[], t: number): { leftMm: number; rightMm: number } {
  if (stops.length === 0) return { leftMm: 0.25, rightMm: 0.25 };
  if (stops.length === 1 || t <= stops[0].t) return { leftMm: stops[0].leftMm, rightMm: stops[0].rightMm };
  const last = stops[stops.length - 1];
  if (t >= last.t) return { leftMm: last.leftMm, rightMm: last.rightMm };
  for (let i = 1; i < stops.length; i++) {
    if (t <= stops[i].t) {
      const a = stops[i - 1];
      const b = stops[i];
      const span = b.t - a.t;
      const u = span > 1e-9 ? (t - a.t) / span : 0;
      // Smooth Hermite interpolation for graceful botanical/anatomical taper
      const s = u * u * (3 - 2 * u);
      return {
        leftMm: a.leftMm + (b.leftMm - a.leftMm) * s,
        rightMm: a.rightMm + (b.rightMm - a.rightMm) * s,
      };
    }
  }
  return { leftMm: last.leftMm, rightMm: last.rightMm };
}

/** Expand a sampled vector path using its `widthProfile` and optional calligraphic `nibAngleDeg`. */
export function expandVariableWidthPath(
  cmds: readonly Cmd[],
  widthProfile: readonly WidthStop[],
  nibAngleDeg?: number,
): Cmd[] {
  const sample = sampleCmdsArcLength(cmds, 20);
  if (sample.pts.length < 2 || sample.length <= 1e-6) return [];
  const steps = Math.max(16, Math.min(96, Math.ceil(sample.length * 2.5)));
  const leftPts: Point[] = [];
  const rightPts: Point[] = [];
  const nibRad = nibAngleDeg !== undefined ? (nibAngleDeg * Math.PI) / 180 : null;

  for (let i = 0; i <= steps; i++) {
    const t = i / steps;
    const { point, tangent } = sampleAtDistance(sample, t * sample.length);
    const nx = -tangent[1];
    const ny = tangent[0];
    let { leftMm, rightMm } = evalWidthProfile(widthProfile, t);
    if (nibRad !== null) {
      const tangAngle = Math.atan2(tangent[1], tangent[0]);
      const callig = 0.25 + 0.75 * Math.abs(Math.sin(tangAngle - nibRad));
      leftMm *= callig;
      rightMm *= callig;
    }
    leftPts.push([point[0] + nx * leftMm, point[1] + ny * leftMm]);
    rightPts.push([point[0] - nx * rightMm, point[1] - ny * rightMm]);
  }
  const outline: Point[] = [...leftPts, ...rightPts.reverse()];
  return polyline(outline, true);
}

// ---- V4 SVG `d` Parser & Parametric Protein Schematic Projector ----

/** Parse an SVG path `d` string (M/L/H/V/C/Q/Z, absolute & relative) into FigSmith `Cmd[]`. */
export function parseSvgPathD(d: string): Cmd[] {
  const tokens = d.match(/[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/g);
  if (!tokens) return [];
  const cmds: Cmd[] = [];
  let i = 0;
  let cmd = "";
  let cx = 0;
  let cy = 0;
  let sx = 0;
  let sy = 0;
  const nextNum = () => Number(tokens[i++]);
  const isCmd = (tok: string | undefined) => tok !== undefined && /^[A-Za-z]$/.test(tok);

  while (i < tokens.length) {
    if (isCmd(tokens[i])) {
      cmd = tokens[i++];
      if (cmd === "Z" || cmd === "z") {
        cmds.push(["Z"]);
        cx = sx;
        cy = sy;
        continue;
      }
    }
    if (!cmd) break;
    const rel = cmd === cmd.toLowerCase();
    const u = cmd.toUpperCase();
    if (u === "M") {
      const x = nextNum() + (rel ? cx : 0);
      const y = nextNum() + (rel ? cy : 0);
      if (Number.isFinite(x) && Number.isFinite(y)) {
        cmds.push(["M", x, y]);
        cx = sx = x;
        cy = sy = y;
      }
      cmd = rel ? "l" : "L";
    } else if (u === "L") {
      const x = nextNum() + (rel ? cx : 0);
      const y = nextNum() + (rel ? cy : 0);
      if (Number.isFinite(x) && Number.isFinite(y)) {
        cmds.push(["L", x, y]);
        cx = x;
        cy = y;
      }
    } else if (u === "H") {
      const x = nextNum() + (rel ? cx : 0);
      if (Number.isFinite(x)) {
        cmds.push(["L", x, cy]);
        cx = x;
      }
    } else if (u === "V") {
      const y = nextNum() + (rel ? cy : 0);
      if (Number.isFinite(y)) {
        cmds.push(["L", cx, y]);
        cy = y;
      }
    } else if (u === "C") {
      const x1 = nextNum() + (rel ? cx : 0);
      const y1 = nextNum() + (rel ? cy : 0);
      const x2 = nextNum() + (rel ? cx : 0);
      const y2 = nextNum() + (rel ? cy : 0);
      const x = nextNum() + (rel ? cx : 0);
      const y = nextNum() + (rel ? cy : 0);
      if ([x1, y1, x2, y2, x, y].every(Number.isFinite)) {
        cmds.push(["C", x1, y1, x2, y2, x, y]);
        cx = x;
        cy = y;
      }
    } else if (u === "Q") {
      const qx = nextNum() + (rel ? cx : 0);
      const qy = nextNum() + (rel ? cy : 0);
      const x = nextNum() + (rel ? cx : 0);
      const y = nextNum() + (rel ? cy : 0);
      if ([qx, qy, x, y].every(Number.isFinite)) {
        cmds.push(["C", cx + (2 / 3) * (qx - cx), cy + (2 / 3) * (qy - cy), x + (2 / 3) * (qx - x), y + (2 / 3) * (qy - y), x, y]);
        cx = x;
        cy = y;
      }
    } else if (u === "A") {
      // Advance past rx, ry, rot, large, sweep and approximate endpoint line
      i += 5;
      const x = nextNum() + (rel ? cx : 0);
      const y = nextNum() + (rel ? cy : 0);
      if (Number.isFinite(x) && Number.isFinite(y)) {
        cmds.push(["L", x, y]);
        cx = x;
        cy = y;
      }
    } else {
      break;
    }
  }
  return cmds;
}

type SchematicResidue = {
  x: number;
  y: number;
  z: number;
  chain: string;
  resName: string;
  seq: number;
  bfactor: number;
  ss: "helix" | "strand" | "coil";
};

const CHAIN_PALETTE: Hex[] = ["#0072B2", "#C9265E", "#009E73", "#D55E00", "#E69F00", "#56B4E9", "#CC79A7"];
const KYTE_DOOLITTLE: Record<string, number> = {
  ILE: 4.5, VAL: 4.2, LEU: 3.8, PHE: 2.8, CYS: 2.5, MET: 1.9, ALA: 1.8, GLY: -0.4,
  THR: -0.7, SER: -0.8, TRP: -0.9, TYR: -1.3, PRO: -1.6, HIS: -3.2, GLU: -3.5,
  GLN: -3.5, ASP: -3.5, ASN: -3.5, LYS: -3.9, ARG: -4.5,
};

function parseSchematicCaAtoms(pdbOrCif: string): SchematicResidue[] {
  const atoms: SchematicResidue[] = [];
  const lines = pdbOrCif.split(/\r?\n/);
  const helixRanges: Array<{ chain: string; start: number; end: number }> = [];
  const sheetRanges: Array<{ chain: string; start: number; end: number }> = [];

  for (const line of lines) {
    if (line.startsWith("HELIX ") && line.length >= 38) {
      const chain = line.slice(19, 20).trim() || "A";
      const start = parseInt(line.slice(21, 25).trim(), 10);
      const end = parseInt(line.slice(33, 37).trim(), 10);
      if (Number.isFinite(start) && Number.isFinite(end)) helixRanges.push({ chain, start, end });
    } else if (line.startsWith("SHEET ") && line.length >= 38) {
      const chain = line.slice(21, 22).trim() || "A";
      const start = parseInt(line.slice(22, 26).trim(), 10);
      const end = parseInt(line.slice(33, 37).trim(), 10);
      if (Number.isFinite(start) && Number.isFinite(end)) sheetRanges.push({ chain, start, end });
    } else if (line.startsWith("ATOM  ") && line.length >= 54) {
      const atomName = line.slice(12, 16).trim();
      if (atomName !== "CA") continue;
      const resName = line.slice(17, 20).trim() || "ALA";
      const chain = line.slice(21, 22).trim() || "A";
      const seq = parseInt(line.slice(22, 26).trim(), 10) || atoms.length + 1;
      const x = parseFloat(line.slice(30, 38));
      const y = parseFloat(line.slice(38, 46));
      const z = parseFloat(line.slice(46, 54));
      const bf = line.length >= 66 ? parseFloat(line.slice(60, 66)) : 85;
      if (Number.isFinite(x) && Number.isFinite(y) && Number.isFinite(z)) {
        atoms.push({ x, y, z, chain, resName, seq, bfactor: Number.isFinite(bf) ? bf : 85, ss: "coil" });
      }
      if (atoms.length >= 600) break;
    } else if (line.startsWith("ATOM ") && line.includes(" CA ")) {
      // Lightweight mmCIF _atom_site fallback
      const cols = line.trim().split(/\s+/);
      const caIdx = cols.indexOf("CA");
      if (caIdx >= 0 && cols.length >= 15) {
        const resName = cols[5] ?? "ALA";
        const chain = cols[6] ?? "A";
        const seq = parseInt(cols[8] ?? "", 10) || atoms.length + 1;
        const x = parseFloat(cols[10]);
        const y = parseFloat(cols[11]);
        const z = parseFloat(cols[12]);
        const bf = parseFloat(cols[14]);
        if (Number.isFinite(x) && Number.isFinite(y) && Number.isFinite(z)) {
          atoms.push({ x, y, z, chain, resName, seq, bfactor: Number.isFinite(bf) ? bf : 85, ss: "coil" });
        }
        if (atoms.length >= 600) break;
      }
    }
  }

  if (atoms.length < 3) {
    // Canonical 28-residue 3D helix-turn-strand-coil fold fallback
    const synth: SchematicResidue[] = [];
    for (let i = 0; i < 28; i++) {
      const ss: "helix" | "strand" | "coil" = i < 11 ? "helix" : i >= 15 && i <= 23 ? "strand" : "coil";
      const t = i / 27;
      let x: number, y: number, z: number;
      if (ss === "helix") {
        const a = i * 1.75;
        x = -12 + i * 1.35;
        y = -5 + Math.cos(a) * 2.4;
        z = Math.sin(a) * 2.4;
      } else if (ss === "strand") {
        const u = i - 15;
        x = 6 - u * 1.9;
        y = 5.5 + (u % 2 === 0 ? 0.65 : -0.65);
        z = -1.5 + u * 0.25;
      } else {
        x = Math.cos(t * Math.PI * 2) * 9;
        y = Math.sin(t * Math.PI * 2) * 5;
        z = Math.sin(t * Math.PI) * 3;
      }
      synth.push({
        x,
        y,
        z,
        chain: "A",
        resName: ss === "helix" ? "ALA" : ss === "strand" ? "VAL" : "GLY",
        seq: i + 1,
        bfactor: ss === "helix" ? 94 : ss === "strand" ? 82 : 62,
        ss,
      });
    }
    return synth;
  }

  for (let i = 0; i < atoms.length; i++) {
    const a = atoms[i];
    if (helixRanges.some((r) => r.chain === a.chain && a.seq >= r.start && a.seq <= r.end)) {
      a.ss = "helix";
    } else if (sheetRanges.some((r) => r.chain === a.chain && a.seq >= r.start && a.seq <= r.end)) {
      a.ss = "strand";
    } else if (helixRanges.length === 0 && sheetRanges.length === 0 && i >= 2 && i < atoms.length - 2) {
      // Fast local Cα(i-2..i+2) span heuristic when header SS records are absent (e.g. AlphaFold)
      const p0 = atoms[i - 2];
      const p1 = atoms[i + 2];
      const d = Math.hypot(p1.x - p0.x, p1.y - p0.y, p1.z - p0.z);
      if (d < 7.2) a.ss = "helix";
      else if (d > 10.6) a.ss = "strand";
    }
  }
  return atoms;
}

function rotatePointQuat(p: [number, number, number], q: [number, number, number, number]): [number, number, number] {
  const len = Math.hypot(q[0], q[1], q[2], q[3]) || 1;
  const w = q[0] / len, x = q[1] / len, y = q[2] / len, z = q[3] / len;
  const tx = 2 * (y * p[2] - z * p[1]);
  const ty = 2 * (z * p[0] - x * p[2]);
  const tz = 2 * (x * p[1] - y * p[0]);
  return [
    p[0] + w * tx + (y * tz - z * ty),
    p[1] + w * ty + (z * tx - x * tz),
    p[2] + w * tz + (x * ty - y * tx),
  ];
}

function residueColorHex(
  r: SchematicResidue,
  colorMode: NonNullable<ParametricProteinNode["colorMode"]>,
  chainIndex: number,
): Hex {
  switch (colorMode) {
    case "alphafold_plddt":
      if (r.bfactor >= 90) return "#0053D6";
      if (r.bfactor >= 70) return "#65CBF3";
      if (r.bfactor >= 50) return "#FFDB13";
      return "#FF7D45";
    case "chain":
      return CHAIN_PALETTE[chainIndex % CHAIN_PALETTE.length];
    case "hydrophobicity": {
      const kd = KYTE_DOOLITTLE[r.resName.toUpperCase()] ?? 0;
      const u = Math.max(0, Math.min(1, (kd + 4.5) / 9.0));
      return u > 0.65 ? "#D55E00" : u > 0.45 ? "#E69F00" : u > 0.25 ? "#56B4E9" : "#0072B2";
    }
    case "monochrome":
      return "#475569";
    case "secondary_structure":
    default:
      if (r.ss === "helix") return "#C9265E";
      if (r.ss === "strand") return "#0072B2";
      return "#64748B";
  }
}

/** Build deterministic pure-vector schematic ops for a `ParametricProteinNode` when WASM projection is not cached. */
export function buildProteinSchematicOps(n: ParametricProteinNode, theme: Theme): LocalOp[] {
  const w = n.widthMm ?? DEFAULT_PROTEIN_SIZE_MM;
  const h = n.heightMm ?? w;
  const quat: [number, number, number, number] = n.cameraQuat ?? [1, 0, 0, 0];
  const zoom = n.zoom ?? 1.0;
  const style = n.renderStyle ?? "cartoon_ribbon";
  const colorMode = n.colorMode ?? "secondary_structure";
  const atoms = parseSchematicCaAtoms(n.pdbOrCif);

  let cx = 0, cy = 0, cz = 0;
  for (const a of atoms) {
    cx += a.x;
    cy += a.y;
    cz += a.z;
  }
  cx /= atoms.length;
  cy /= atoms.length;
  cz /= atoms.length;

  let maxRad = 1e-4;
  const rotated = atoms.map((a) => {
    const r = rotatePointQuat([a.x - cx, a.y - cy, a.z - cz], quat);
    const d = Math.hypot(r[0], r[1]);
    if (d > maxRad) maxRad = d;
    return { atom: a, rx: r[0], ry: r[1], rz: r[2] };
  });

  const margin = Math.min(w, h) * 0.1;
  const scale = ((Math.min(w, h) - 2 * margin) * 0.5 * zoom) / maxRad;
  const chainOrder = Array.from(new Set(atoms.map((a) => a.chain)));
  const proj = rotated.map((item) => ({
    ...item,
    px: w * 0.5 + item.rx * scale,
    py: h * 0.5 - item.ry * scale,
    color: residueColorHex(item.atom, colorMode, Math.max(0, chainOrder.indexOf(item.atom.chain))),
  }));

  const ops: LocalOp[] = [];
  const zMin = Math.min(...proj.map((p) => p.rz));
  const zMax = Math.max(...proj.map((p) => p.rz));
  const zSpan = Math.max(1e-4, zMax - zMin);

  if (style === "goodsell_silhouette") {
    const ordered = [...proj].sort((a, b) => a.rz - b.rz);
    const rad = Math.max(1.0, Math.min(w, h) * 0.068 * Math.min(1.5, zoom));
    for (const p of ordered) {
      const depth = (p.rz - zMin) / zSpan;
      const [L, a, b] = hexToOklab(p.color);
      const fog = (1 - depth) * 0.22;
      const fill = oklabToHex([Math.min(0.95, L + fog * 0.18), a * (1 - fog), b * (1 - fog)]);
      ops.push({
        kind: "path",
        path: {
          path: circle(p.px, p.py, rad),
          fill,
          stroke: "#1E293B",
          strokePt: 0.75,
        },
      });
    }
  } else if (style === "surface_dots") {
    const ordered = [...proj].sort((a, b) => a.rz - b.rz);
    const dotR = Math.max(0.28, Math.min(w, h) * 0.011);
    const shellR = Math.max(1.2, Math.min(w, h) * 0.055);
    for (const p of ordered) {
      const cmds: Cmd[] = [];
      for (let k = 0; k < 5; k++) {
        const ang = (k / 5) * Math.PI * 2 + (p.atom.seq % 7) * 0.4;
        cmds.push(...circle(p.px + Math.cos(ang) * shellR, p.py + Math.sin(ang) * shellR, dotR));
      }
      ops.push({
        kind: "path",
        path: { path: cmds, fill: p.color, fillOpacity: 0.85, stroke: null, strokePt: 0 },
      });
    }
  } else if (style === "backbone_tube") {
    const segs: Array<{ z: number; a: (typeof proj)[0]; b: (typeof proj)[0] }> = [];
    for (let i = 0; i < proj.length - 1; i++) {
      if (proj[i].atom.chain !== proj[i + 1].atom.chain) continue;
      segs.push({ z: (proj[i].rz + proj[i + 1].rz) * 0.5, a: proj[i], b: proj[i + 1] });
    }
    segs.sort((x, y) => x.z - y.z);
    const strokePt = Math.max(1.6, Math.min(4.2, Math.min(w, h) * 0.055));
    for (const seg of segs) {
      ops.push({
        kind: "path",
        path: {
          path: polyline([[seg.a.px, seg.a.py], [seg.b.px, seg.b.py]]),
          fill: null,
          stroke: seg.a.color,
          strokePt,
          strokeCap: "round",
        },
      });
    }
  } else {
    // Cartoon ribbon: depth-sorted ribbon quads (wider for helix/strand, sleek tube for coil)
    const segs: Array<{ z: number; a: (typeof proj)[0]; b: (typeof proj)[0] }> = [];
    for (let i = 0; i < proj.length - 1; i++) {
      if (proj[i].atom.chain !== proj[i + 1].atom.chain) continue;
      segs.push({ z: (proj[i].rz + proj[i + 1].rz) * 0.5, a: proj[i], b: proj[i + 1] });
    }
    segs.sort((x, y) => x.z - y.z);
    for (const seg of segs) {
      const dx = seg.b.px - seg.a.px;
      const dy = seg.b.py - seg.a.py;
      const len = Math.hypot(dx, dy) || 1;
      const nx = -dy / len;
      const ny = dx / len;
      const halfW =
        seg.a.atom.ss === "helix"
          ? Math.max(0.85, Math.min(w, h) * 0.042)
          : seg.a.atom.ss === "strand"
            ? Math.max(0.75, Math.min(w, h) * 0.036)
            : Math.max(0.35, Math.min(w, h) * 0.016);
      const quad = polyline(
        [
          [seg.a.px + nx * halfW, seg.a.py + ny * halfW],
          [seg.b.px + nx * halfW, seg.b.py + ny * halfW],
          [seg.b.px - nx * halfW, seg.b.py - ny * halfW],
          [seg.a.px - nx * halfW, seg.a.py - ny * halfW],
        ],
        true,
      );
      ops.push({
        kind: "path",
        path: {
          path: quad,
          fill: seg.a.color,
          stroke: theme.stroke,
          strokePt: 0.45,
        },
      });
    }
  }

  // Subtle pinned residue anchor rings when residue callout ports are configured
  if (n.pinnedResidues && n.pinnedResidues.length > 0) {
    const cxMm = w * 0.5;
    const cyMm = h * 0.5;
    const rx = w * 0.34;
    const ry = h * 0.34;
    n.pinnedResidues.forEach((_, idx) => {
      const ang = (idx / Math.max(1, n.pinnedResidues!.length)) * Math.PI * 2 - Math.PI / 4;
      ops.push({
        kind: "path",
        path: {
          path: circle(cxMm + Math.cos(ang) * rx, cyMm + Math.sin(ang) * ry, 0.9),
          fill: "#FFFFFF",
          stroke: "#C9265E",
          strokePt: 0.75,
        },
      });
    });
  }

  return ops;
}

// ---- V4 DataBoundPlotNode (Tufte-grade empirical plotting + CSV/TSV parser) ----

/** Colorblind-safe Okabe-Ito qualitative palette for empirical data series. */
export const OKABE_ITO_DATA_PALETTE: readonly Hex[] = [
  "#0072B2",
  "#D55E00",
  "#009E73",
  "#CC79A7",
  "#E69F00",
  "#56B4E9",
  "#000000",
];

const DATA_PLOT_SHAPES: readonly DataPlotShape[] = ["circle", "square", "triangle", "diamond"];

const PLOT_SHA256_K = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
  0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
  0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
  0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
  0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
  0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
  0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

/** Pure-TS synchronous SHA-256 returning lowercase 64-hex digest for data provenance. */
export function sha256HexString(input: string): Hash {
  const data = new TextEncoder().encode(input);
  let h0 = 0x6a09e667;
  let h1 = 0xbb67ae85;
  let h2 = 0x3c6ef372;
  let h3 = 0xa54ff53a;
  let h4 = 0x510e527f;
  let h5 = 0x9b05688c;
  let h6 = 0x1f83d9ab;
  let h7 = 0x5be0cd19;

  const bitLen = data.length * 8;
  const paddedLen = Math.ceil((data.length + 9) / 64) * 64;
  const padded = new Uint8Array(paddedLen);
  padded.set(data);
  padded[data.length] = 0x80;
  const dv = new DataView(padded.buffer);
  dv.setUint32(paddedLen - 8, Math.floor(bitLen / 0x100000000), false);
  dv.setUint32(paddedLen - 4, bitLen >>> 0, false);

  const w = new Uint32Array(64);
  for (let offset = 0; offset < paddedLen; offset += 64) {
    for (let i = 0; i < 16; i++) w[i] = dv.getUint32(offset + i * 4, false);
    for (let i = 16; i < 64; i++) {
      const s0 = ((w[i - 15] >>> 7) | (w[i - 15] << 25)) ^ ((w[i - 15] >>> 18) | (w[i - 15] << 14)) ^ (w[i - 15] >>> 3);
      const s1 = ((w[i - 2] >>> 17) | (w[i - 2] << 15)) ^ ((w[i - 2] >>> 19) | (w[i - 2] << 13)) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
    }
    let a = h0, b = h1, c = h2, d = h3, e = h4, f = h5, g = h6, h = h7;
    for (let i = 0; i < 64; i++) {
      const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
      const ch = (e & f) ^ (~e & g);
      const t1 = (h + S1 + ch + PLOT_SHA256_K[i] + w[i]) >>> 0;
      const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
      const maj = (a & b) ^ (a & c) ^ (b & c);
      const t2 = (S0 + maj) >>> 0;
      h = g; g = f; f = e; e = (d + t1) >>> 0;
      d = c; c = b; b = a; a = (t1 + t2) >>> 0;
    }
    h0 = (h0 + a) >>> 0; h1 = (h1 + b) >>> 0; h2 = (h2 + c) >>> 0; h3 = (h3 + d) >>> 0;
    h4 = (h4 + e) >>> 0; h5 = (h5 + f) >>> 0; h6 = (h6 + g) >>> 0; h7 = (h7 + h) >>> 0;
  }
  return [h0, h1, h2, h3, h4, h5, h6, h7].map((v) => v.toString(16).padStart(8, "0")).join("");
}

function splitDelimitedLine(line: string, sep: string): string[] {
  if (sep === "\t") return line.split("\t").map((c) => c.trim());
  const cols: string[] = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i++;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === sep && !inQuotes) {
      cols.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  cols.push(cur.trim());
  return cols;
}

function sanitizeSeriesId(raw: string, index: number, used: Set<string>): string {
  const cleaned = raw
    .trim()
    .replace(/[^A-Za-z0-9_.:-]+/g, "-")
    .replace(/^[^A-Za-z0-9]+/, "")
    .slice(0, 64);
  let base = cleaned || `series-${index + 1}`;
  if (!used.has(base)) {
    used.add(base);
    return base;
  }
  let suffix = 2;
  while (used.has(`${base}-${suffix}`)) suffix++;
  const unique = `${base}-${suffix}`;
  used.add(unique);
  return unique;
}

function cleanPlotNum(v: number): number {
  return Object.is(v, -0) ? 0 : v;
}

export interface ParsedDataPlotCsvTsv {
  series: DataPlotSeries[];
  sha256: Hash;
  rowCount: number;
  format: "csv" | "tsv";
  xLabel?: string;
  yLabel?: string;
}

/**
 * Parse pasted CSV or TSV tabular data (`x,y[,group[,label[,size[,yLow,yHigh]]]]`) into
 * schema-valid Okabe-Ito `DataPlotSeries[]` with SHA-256 provenance digest.
 */
export function parseDataPlotCsvTsv(rawText: string): ParsedDataPlotCsvTsv {
  const normalized = rawText.replace(/\r\n/g, "\n").trim();
  const sha256 = sha256HexString(rawText);
  if (!normalized) {
    return { series: [], sha256, rowCount: 0, format: "csv" };
  }
  const lines = normalized.split("\n").map((l) => l.trim()).filter((l) => l.length > 0 && !l.startsWith("#"));
  if (lines.length === 0) {
    return { series: [], sha256, rowCount: 0, format: "csv" };
  }
  const sep = lines[0].includes("\t") ? "\t" : ",";
  const format: "csv" | "tsv" = sep === "\t" ? "tsv" : "csv";
  const firstCols = splitDelimitedLine(lines[0], sep);
  const firstNumeric = firstCols.length >= 2 && Number.isFinite(Number(firstCols[0])) && Number.isFinite(Number(firstCols[1]));

  let xIdx = 0;
  let yIdx = 1;
  let groupIdx = 2;
  let labelIdx = 3;
  let sizeIdx = -1;
  let yLowIdx = -1;
  let yHighIdx = -1;
  let highlightIdx = -1;
  let xLabel: string | undefined;
  let yLabel: string | undefined;
  let startRow = 0;

  if (!firstNumeric) {
    startRow = 1;
    const lower = firstCols.map((h) => h.toLowerCase().replace(/[^a-z0-9_]/g, ""));
    const findIdx = (names: string[]) => lower.findIndex((h) => names.includes(h));
    const xi = findIdx(["x", "log2fc", "logfc", "dose", "time", "concentration", "conc"]);
    const yi = findIdx(["y", "neglog10p", "log10p", "survival", "response", "value", "expression"]);
    const gi = findIdx(["group", "series", "condition", "arm", "cohort", "cluster", "category"]);
    const li = findIdx(["label", "gene", "name", "id", "feature"]);
    const si = findIdx(["size", "pct", "fraction", "count", "radius"]);
    const ylo = findIdx(["ylow", "ci_low", "cilow", "low", "lower", "ymin"]);
    const yhi = findIdx(["yhigh", "ci_high", "cihigh", "high", "upper", "ymax"]);
    const hi = findIdx(["highlight", "sig", "significant", "hit"]);
    if (xi >= 0) xIdx = xi;
    if (yi >= 0) yIdx = yi;
    groupIdx = gi >= 0 ? gi : firstCols.length >= 3 && li !== 2 ? 2 : -1;
    labelIdx = li >= 0 ? li : firstCols.length >= 4 ? 3 : -1;
    sizeIdx = si;
    yLowIdx = ylo;
    yHighIdx = yhi;
    highlightIdx = hi;
    if (firstCols[xIdx]) xLabel = firstCols[xIdx].replace(/[\x00-\x1F\x7F-\x9F]/g, "").slice(0, 120);
    if (firstCols[yIdx]) yLabel = firstCols[yIdx].replace(/[\x00-\x1F\x7F-\x9F]/g, "").slice(0, 120);
  }

  const groups = new Map<string, DataPlotSeries["points"]>();
  let rowCount = 0;
  for (let r = startRow; r < lines.length && rowCount < 20_000; r++) {
    const cols = splitDelimitedLine(lines[r], sep);
    if (cols.length < 2) continue;
    const xRaw = Number(cols[xIdx]);
    const yRaw = Number(cols[yIdx]);
    if (!Number.isFinite(xRaw) || !Number.isFinite(yRaw)) continue;
    const groupName =
      groupIdx >= 0 && cols[groupIdx] && cols[groupIdx].length > 0
        ? cols[groupIdx].replace(/[\x00-\x1F\x7F-\x9F]/g, "").slice(0, 120)
        : "Series 1";
    const pt: DataPlotSeries["points"][number] = {
      x: cleanPlotNum(xRaw),
      y: cleanPlotNum(yRaw),
    };
    if (labelIdx >= 0 && cols[labelIdx]) {
      const lbl = cols[labelIdx].replace(/[\x00-\x1F\x7F-\x9F]/g, "").slice(0, 120);
      if (lbl) pt.label = lbl;
    }
    if (sizeIdx >= 0 && cols[sizeIdx]) {
      const sv = Number(cols[sizeIdx]);
      if (Number.isFinite(sv) && sv > 0) pt.size = cleanPlotNum(Math.min(100, Math.max(0.001, sv)));
    }
    if (yLowIdx >= 0 && cols[yLowIdx]) {
      const lv = Number(cols[yLowIdx]);
      if (Number.isFinite(lv)) pt.yLow = cleanPlotNum(lv);
    }
    if (yHighIdx >= 0 && cols[yHighIdx]) {
      const hv = Number(cols[yHighIdx]);
      if (Number.isFinite(hv)) pt.yHigh = cleanPlotNum(hv);
    }
    if (pt.yLow !== undefined && pt.yHigh !== undefined && pt.yLow > pt.yHigh) {
      const tmp = pt.yLow;
      pt.yLow = pt.yHigh;
      pt.yHigh = tmp;
    }
    if (highlightIdx >= 0 && cols[highlightIdx]) {
      const hv = cols[highlightIdx].toLowerCase();
      if (hv === "true" || hv === "1" || hv === "yes") pt.highlight = true;
    }
    let pts = groups.get(groupName);
    if (!pts) {
      pts = [];
      groups.set(groupName, pts);
    }
    pts.push(pt);
    rowCount++;
  }

  const usedIds = new Set<string>();
  const series: DataPlotSeries[] = [];
  let idx = 0;
  for (const [label, points] of groups.entries()) {
    if (idx >= 64) break;
    series.push({
      id: sanitizeSeriesId(label, idx, usedIds),
      label,
      color: OKABE_ITO_DATA_PALETTE[idx % OKABE_ITO_DATA_PALETTE.length],
      shape: DATA_PLOT_SHAPES[idx % DATA_PLOT_SHAPES.length],
      points,
    });
    idx++;
  }
  return { series, sha256, rowCount, format, xLabel, yLabel };
}

function nicePlotTicks(minVal: number, maxVal: number, targetCount = 4): number[] {
  if (!Number.isFinite(minVal) || !Number.isFinite(maxVal)) return [0, 1];
  if (Math.abs(maxVal - minVal) < 1e-12) return [minVal];
  const span = maxVal - minVal;
  const rawStep = span / Math.max(2, targetCount);
  const mag = Math.pow(10, Math.floor(Math.log10(rawStep)));
  const normStep = rawStep / mag;
  const niceMult = normStep <= 1.5 ? 1 : normStep <= 3.5 ? 2 : normStep <= 7.5 ? 5 : 10;
  const step = niceMult * mag;
  const start = Math.ceil((minVal - step * 1e-6) / step) * step;
  const ticks: number[] = [];
  for (let v = start; v <= maxVal + step * 1e-6 && ticks.length < 12; v += step) {
    const clean = Math.abs(v) < step * 1e-9 ? 0 : Number(v.toPrecision(10));
    ticks.push(clean);
  }
  return ticks.length >= 2 ? ticks : [minVal, maxVal];
}

function formatTickValue(v: number): string {
  if (Math.abs(v) < 1e-12) return "0";
  const abs = Math.abs(v);
  const sign = v < 0 ? "\u2212" : "";
  if (abs >= 1e4 || abs < 1e-2) {
    return `${sign}${abs.toExponential(1).replace(/\.0e/, "e")}`;
  }
  const rounded = Number(abs.toFixed(abs >= 10 ? 1 : 2));
  return `${sign}${rounded}`;
}

function plotMarkerCmds(shape: DataPlotShape, cx: number, cy: number, r: number): Cmd[] {
  switch (shape) {
    case "square":
      return rect(cx - r, cy - r, r * 2, r * 2);
    case "triangle":
      return polyline(
        [
          [cx, cy - r * 1.2],
          [cx + r * 1.05, cy + r * 0.85],
          [cx - r * 1.05, cy + r * 0.85],
        ],
        true,
      );
    case "diamond":
      return polyline(
        [
          [cx, cy - r * 1.25],
          [cx + r * 1.08, cy],
          [cx, cy + r * 1.25],
          [cx - r * 1.08, cy],
        ],
        true,
      );
    case "circle":
    default:
      return circle(cx, cy, r);
  }
}

function deterministicJitter(seriesIdx: number, ptIdx: number): number {
  let s = (Math.imul(seriesIdx + 1, 73856093) ^ Math.imul(ptIdx + 1, 19349663)) >>> 0;
  s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
  return (s / 4294967296 - 0.5) * 2; // [-1, 1]
}

function quantileSorted(sorted: readonly number[], q: number): number {
  if (sorted.length === 0) return 0;
  if (sorted.length === 1) return sorted[0];
  const pos = (sorted.length - 1) * q;
  const lo = Math.floor(pos);
  const hi = Math.ceil(pos);
  const frac = pos - lo;
  return sorted[lo] + (sorted[hi] - sorted[lo]) * frac;
}

interface DataPlotRotatedText {
  at: Point;
  text: string;
  fontPt: number;
  align: "left" | "center" | "right";
  ink: Hex;
  rotationDeg: number;
  bold?: boolean;
  italic?: boolean;
}

interface DataPlotBuildBundle {
  ops: LocalOp[];
  yLabelOp?: { at: Point; text: string; fontPt: number; ink: Hex };
  rotatedTexts?: DataPlotRotatedText[];
}

function studentT95(df: number): number {
  if (df <= 1) return 12.706;
  if (df === 2) return 4.303;
  if (df === 3) return 3.182;
  if (df === 4) return 2.776;
  if (df === 5) return 2.571;
  if (df <= 10) return 2.228 + (10 - df) * 0.055;
  return 1.96 + 2.37 / df + 3.2 / (df * df);
}

function buildDataPlotBundle(n: DataBoundPlotNode, theme: Theme): DataPlotBuildBundle {
  const w = n.widthMm ?? DEFAULT_DATA_PLOT_WIDTH_MM;
  const h = n.heightMm ?? DEFAULT_DATA_PLOT_HEIGHT_MM;
  const fontPt = Math.max(4.5, Math.min(18, n.fontSizePt ?? 7));
  const em = fontPt * PT_TO_MM;
  const tickFont = Math.max(4.5, fontPt * 0.85);
  const tickEm = tickFont * PT_TO_MM;
  const legFont = Math.max(4.5, fontPt * 0.78);
  const legEm = legFont * PT_TO_MM;
  const ink: Hex = theme.stroke || "#1E293B";
  const mutedInk: Hex = "#475569";
  const gridInk: Hex = "#CBD5E1";

  const categoricalKind = n.plotKind === "violin_box" || n.plotKind === "bar_points";
  const showLegend = n.showLegend !== false && n.series.length > 0;

  // Compute real category x positions for bar_points / violin_box (honoring 1-based pt.x when present)
  const catXs: number[] = [];
  if (categoricalKind && n.series.length > 0) {
    const rawMeans = n.series.map((s, si) => {
      const finiteXs = s.points.map((p) => p.x).filter((x) => Number.isFinite(x));
      if (finiteXs.length === 0) return si;
      return finiteXs.reduce((acc, v) => acc + v, 0) / finiteXs.length;
    });
    const uniqueCount = new Set(rawMeans.map((v) => Number(v.toFixed(4)))).size;
    for (let si = 0; si < n.series.length; si++) {
      catXs.push(uniqueCount === n.series.length ? rawMeans[si] : si);
    }
  }

  // Pre-compute horizontal top-strip legend rows so legends never clip off the right edge
  const padLeft = (n.yLabel ? em * 3.7 : em * 2.55) + 2.2;
  const padRight = 2.6;
  const approxPlotW = Math.max(12, w - padLeft - padRight);
  const swatchR = Math.max(0.55, Math.min(0.95, legEm * 0.34));
  const legendRows: Array<Array<{ label: string; color: Hex; shape: DataPlotShape; widthMm: number }>> = [];
  if (showLegend) {
    let curRow: Array<{ label: string; color: Hex; shape: DataPlotShape; widthMm: number }> = [];
    let curW = 0;
    const itemGap = 2.2;
    for (let si = 0; si < Math.min(12, n.series.length); si++) {
      const s = n.series[si];
      const lbl = (s.label || s.id).trim().slice(0, 28);
      const shape: DataPlotShape = s.shape ?? DATA_PLOT_SHAPES[si % DATA_PLOT_SHAPES.length];
      const itemW = swatchR * 2.4 + 0.6 + lbl.length * legEm * 0.54;
      if (curRow.length > 0 && curW + itemGap + itemW > approxPlotW + 0.5) {
        legendRows.push(curRow);
        curRow = [{ label: lbl, color: s.color.toUpperCase(), shape, widthMm: itemW }];
        curW = itemW;
      } else {
        curW = curRow.length > 0 ? curW + itemGap + itemW : itemW;
        curRow.push({ label: lbl, color: s.color.toUpperCase(), shape, widthMm: itemW });
      }
    }
    if (curRow.length > 0) legendRows.push(curRow);
  }
  const legendRowH = Math.max(2.3, legEm * 1.42);
  const legendBandH = legendRows.length > 0 ? legendRows.length * legendRowH + 1.2 : 0;

  // Detect whether categorical x-axis labels need -35 deg rotation to avoid overlapping
  let rotateCatTicks = false;
  let maxCatLabelLen = 0;
  if (categoricalKind && n.series.length > 1) {
    const slotW = approxPlotW / Math.max(1, n.series.length);
    for (const s of n.series) {
      const lblLen = Math.min(18, (s.label || s.id).length);
      if (lblLen > maxCatLabelLen) maxCatLabelLen = lblLen;
      if (lblLen * tickEm * 0.56 > slotW * 0.86) {
        rotateCatTicks = true;
      }
    }
  }
  const catTickExtraBottom = rotateCatTicks ? Math.min(7.5, maxCatLabelLen * tickEm * 0.32) : 0;

  const titleBandH = n.title ? em * 1.85 : em * 0.55;
  const padTop = Math.min(h * 0.42, titleBandH + legendBandH + 1.4);
  const padBottom = Math.min(h * 0.38, (n.xLabel ? em * 2.85 : em * 1.7) + catTickExtraBottom + 1.5);
  const plotX = Math.min(w - 8, padLeft);
  const plotY = Math.min(h - 8, padTop);
  const plotW = Math.max(8, w - plotX - padRight);
  const plotH = Math.max(8, h - plotY - padBottom);

  const ops: LocalOp[] = [];
  const rotatedTexts: DataPlotRotatedText[] = [];

  // Gather finite data bounds
  let rawXMin = Infinity;
  let rawXMax = -Infinity;
  let rawYMin = Infinity;
  let rawYMax = -Infinity;

  if (categoricalKind && catXs.length > 0) {
    const minCat = Math.min(...catXs);
    const maxCat = Math.max(...catXs);
    const minStep = catXs.length > 1 ? Math.max(0.5, (maxCat - minCat) / (catXs.length - 1)) : 1.0;
    rawXMin = minCat - minStep * 0.6;
    rawXMax = maxCat + minStep * 0.6;
  }

  for (const s of n.series) {
    for (const pt of s.points) {
      if (!categoricalKind) {
        if (pt.x < rawXMin) rawXMin = pt.x;
        if (pt.x > rawXMax) rawXMax = pt.x;
      }
      if (pt.y < rawYMin) rawYMin = pt.y;
      if (pt.y > rawYMax) rawYMax = pt.y;
      if (pt.yLow !== undefined && pt.yLow < rawYMin) rawYMin = pt.yLow;
      if (pt.yHigh !== undefined && pt.yHigh > rawYMax) rawYMax = pt.yHigh;
    }
  }
  if (n.referenceLines) {
    for (const rl of n.referenceLines) {
      if (rl.axis === "x" && !categoricalKind) {
        if (rl.value < rawXMin) rawXMin = rl.value;
        if (rl.value > rawXMax) rawXMax = rl.value;
      } else if (rl.axis === "y") {
        if (rl.value < rawYMin) rawYMin = rl.value;
        if (rl.value > rawYMax) rawYMax = rl.value;
      }
    }
  }
  if (!Number.isFinite(rawXMin) || !Number.isFinite(rawXMax)) {
    rawXMin = 0;
    rawXMax = 1;
  }
  if (!Number.isFinite(rawYMin) || !Number.isFinite(rawYMax)) {
    rawYMin = 0;
    rawYMax = 1;
  }
  if (n.plotKind === "bar_points" && rawYMin > 0) rawYMin = 0;
  if (n.plotKind === "kaplan_meier") {
    rawYMin = Math.min(0, rawYMin);
    rawYMax = Math.max(1, rawYMax);
  }
  if (Math.abs(rawXMax - rawXMin) < 1e-9) {
    rawXMin -= 1;
    rawXMax += 1;
  }
  if (Math.abs(rawYMax - rawYMin) < 1e-9) {
    rawYMin -= 1;
    rawYMax += 1;
  }

  const xPad = categoricalKind ? 0 : (rawXMax - rawXMin) * 0.06;
  const yPad = (rawYMax - rawYMin) * 0.08;
  const xMin = n.xRange ? n.xRange[0] : rawXMin - xPad;
  const xMax = n.xRange ? n.xRange[1] : rawXMax + xPad;
  const yMin = n.yRange ? n.yRange[0] : n.plotKind === "bar_points" && rawYMin === 0 ? 0 : rawYMin - yPad;
  const yMax = n.yRange ? n.yRange[1] : rawYMax + yPad;
  const xSpan = Math.max(1e-9, xMax - xMin);
  const ySpan = Math.max(1e-9, yMax - yMin);

  const sx = (x: number) => plotX + ((x - xMin) / xSpan) * plotW;
  const sy = (y: number) => plotY + plotH - ((y - yMin) / ySpan) * plotH;

  // 1. Tufte left & bottom axes + ticks (no top/right chartjunk box)
  ops.push({
    kind: "path",
    path: {
      path: polyline([[plotX, plotY + plotH], [plotX + plotW, plotY + plotH]]),
      fill: null,
      stroke: ink,
      strokePt: 0.65,
      strokeCap: "square",
      role: "axis_x",
    },
  });
  ops.push({
    kind: "path",
    path: {
      path: polyline([[plotX, plotY], [plotX, plotY + plotH]]),
      fill: null,
      stroke: ink,
      strokePt: 0.65,
      strokeCap: "square",
      role: "axis_y",
    },
  });

  const tickLen = 1.05;
  const yTicks = nicePlotTicks(yMin, yMax, 4);
  for (const tv of yTicks) {
    const py = sy(tv);
    if (py < plotY - 0.2 || py > plotY + plotH + 0.2) continue;
    ops.push({
      kind: "path",
      path: {
        path: polyline([[plotX - tickLen, py], [plotX, py]]),
        fill: null,
        stroke: ink,
        strokePt: 0.5,
        role: "tick_y",
      },
    });
    ops.push({
      kind: "text",
      text: {
        at: [plotX - tickLen - 0.8, py + tickEm * 0.34],
        text: formatTickValue(tv),
        fontPt: tickFont,
        align: "right",
        ink: mutedInk,
      },
    });
  }

  if (categoricalKind && n.series.length > 0) {
    n.series.forEach((s, si) => {
      const px = sx(catXs[si]);
      if (px < plotX - 0.5 || px > plotX + plotW + 0.5) return;
      ops.push({
        kind: "path",
        path: {
          path: polyline([[px, plotY + plotH], [px, plotY + plotH + tickLen]]),
          fill: null,
          stroke: ink,
          strokePt: 0.5,
          role: "tick_x",
        },
      });
      const lbl = (s.label || s.id).slice(0, 18);
      if (rotateCatTicks) {
        rotatedTexts.push({
          at: [px + 0.4, plotY + plotH + tickLen + tickEm * 0.85],
          text: lbl,
          fontPt: tickFont,
          align: "right",
          ink: mutedInk,
          rotationDeg: -35,
        });
      } else {
        ops.push({
          kind: "text",
          text: {
            at: [px, plotY + plotH + tickLen + tickEm * 1.1],
            text: lbl,
            fontPt: tickFont,
            align: "center",
            ink: mutedInk,
          },
        });
      }
    });
  } else {
    const xTicks = nicePlotTicks(xMin, xMax, 4);
    for (const tv of xTicks) {
      const px = sx(tv);
      if (px < plotX - 0.2 || px > plotX + plotW + 0.2) continue;
      ops.push({
        kind: "path",
        path: {
          path: polyline([[px, plotY + plotH], [px, plotY + plotH + tickLen]]),
          fill: null,
          stroke: ink,
          strokePt: 0.5,
          role: "tick_x",
        },
      });
      ops.push({
        kind: "text",
        text: {
          at: [px, plotY + plotH + tickLen + tickEm * 1.1],
          text: formatTickValue(tv),
          fontPt: tickFont,
          align: "center",
          ink: mutedInk,
        },
      });
    }
  }

  // 2. Reference lines (clipped cleanly to plot region; track label boxes for collision avoidance)
  const plotClipCmds = rect(plotX - 0.2, plotY - 0.2, plotW + 0.4, plotH + 0.4);
  const clippedPaths: LocalPath[] = [];
  const occupiedBoxes: Array<{ x0: number; y0: number; x1: number; y1: number }> = [];
  const refTextOps: LocalOp[] = [];
  const refFont = Math.max(4.5, tickFont * 0.88);
  const refEm = refFont * PT_TO_MM;

  if (n.referenceLines) {
    for (const rl of n.referenceLines) {
      const rColor = (rl.color ?? "#64748B").toUpperCase();
      const dash = rl.dashed !== false ? [2.0, 1.4] : undefined;
      if (rl.axis === "x") {
        const px = sx(rl.value);
        if (px >= plotX && px <= plotX + plotW) {
          clippedPaths.push({
            path: polyline([[px, plotY], [px, plotY + plotH]]),
            fill: null,
            stroke: rColor,
            strokePt: 0.5,
            dash,
            role: "ref_line",
          });
          if (rl.label) {
            const alignRight = rl.value < 0 || px > plotX + plotW * 0.65;
            const lx = alignRight ? px - 0.8 : px + 0.8;
            const ly = plotY + refEm * 1.05;
            const tw = rl.label.length * refEm * 0.54;
            const bx0 = alignRight ? lx - tw - 0.5 : lx - 0.5;
            const bx1 = bx0 + tw + 1.0;
            const by0 = ly - refEm * 0.92;
            const by1 = ly + refEm * 0.28;
            occupiedBoxes.push({ x0: bx0, y0: by0, x1: bx1, y1: by1 });
            refTextOps.push({
              kind: "path",
              path: { path: rect(bx0, by0, bx1 - bx0, by1 - by0), fill: "#FFFFFF", fillOpacity: 0.84, stroke: null, strokePt: 0, role: "ref_label_bg" },
            });
            refTextOps.push({
              kind: "text",
              text: {
                at: [lx, ly],
                text: rl.label,
                fontPt: refFont,
                align: alignRight ? "right" : "left",
                ink: rColor,
              },
            });
          }
        }
      } else {
        const py = sy(rl.value);
        if (py >= plotY && py <= plotY + plotH) {
          clippedPaths.push({
            path: polyline([[plotX, py], [plotX + plotW, py]]),
            fill: null,
            stroke: rColor,
            strokePt: 0.5,
            dash,
            role: "ref_line",
          });
          if (rl.label) {
            // Place horizontal reference label cleanly on the left below threshold for volcano FDR,
            // or neatly right-aligned above the line elsewhere with a white pill backing.
            const putLeftBelow = n.plotKind === "volcano" && py > plotY + plotH * 0.55;
            const lx = putLeftBelow ? plotX + 0.8 : plotX + plotW - 0.8;
            const ly = putLeftBelow
              ? Math.min(plotY + plotH - 0.6, py + refEm * 1.15)
              : Math.max(plotY + refEm * 1.05, py - 0.85);
            const tw = rl.label.length * refEm * 0.54;
            const bx0 = putLeftBelow ? lx - 0.4 : lx - tw - 0.6;
            const bx1 = bx0 + tw + 1.0;
            const by0 = ly - refEm * 0.92;
            const by1 = ly + refEm * 0.28;
            occupiedBoxes.push({ x0: bx0, y0: by0, x1: bx1, y1: by1 });
            refTextOps.push({
              kind: "path",
              path: { path: rect(bx0, by0, bx1 - bx0, by1 - by0), fill: "#FFFFFF", fillOpacity: 0.84, stroke: null, strokePt: 0, role: "ref_label_bg" },
            });
            refTextOps.push({
              kind: "text",
              text: {
                at: [lx, ly],
                text: rl.label,
                fontPt: refFont,
                align: putLeftBelow ? "left" : "right",
                ink: rColor,
              },
            });
          }
        }
      }
    }
  }

  // 3. Plot-kind geometry
  const directLabels: Array<{ px: number; py: number; r: number; text: string; color: Hex; bold: boolean; italic: boolean }> = [];

  if (n.plotKind === "dot_plot") {
    const uniqueYs = Array.from(new Set(n.series.flatMap((s) => s.points.map((p) => p.y)))).sort((a, b) => a - b);
    if (uniqueYs.length <= 12) {
      for (const yv of uniqueYs) {
        const py = sy(yv);
        clippedPaths.push({
          path: polyline([[plotX, py], [plotX + plotW, py]]),
          fill: null,
          stroke: gridInk,
          strokePt: 0.3,
          role: "dot_guide",
        });
      }
    }
  }

  n.series.forEach((s, si) => {
    const color = s.color.toUpperCase();
    const shape: DataPlotShape = s.shape ?? DATA_PLOT_SHAPES[si % DATA_PLOT_SHAPES.length];
    const pts = s.points;
    if (pts.length === 0) return;

    if (n.plotKind === "scatter" || n.plotKind === "volcano" || n.plotKind === "dot_plot") {
      // Optional OLS trend line + 95% pointwise confidence ribbon for scatter
      if (n.plotKind === "scatter" && n.showTrend && pts.length >= 2) {
        let sumX = 0, sumY = 0;
        let minPx = Infinity, maxPx = -Infinity;
        for (const pt of pts) {
          sumX += pt.x;
          sumY += pt.y;
          if (pt.x < minPx) minPx = pt.x;
          if (pt.x > maxPx) maxPx = pt.x;
        }
        const mX = sumX / pts.length;
        const mY = sumY / pts.length;
        let sxx = 0, sxy = 0;
        for (const pt of pts) {
          const dx = pt.x - mX;
          sxx += dx * dx;
          sxy += dx * (pt.y - mY);
        }
        if (sxx > 1e-12 && maxPx > minPx) {
          const slope = sxy / sxx;
          const intercept = mY - slope * mX;
          if (pts.length >= 3) {
            let sse = 0;
            for (const pt of pts) {
              const resid = pt.y - (intercept + slope * pt.x);
              sse += resid * resid;
            }
            const df = pts.length - 2;
            const s2 = sse / df;
            const tCrit = studentT95(df);
            const steps = 20;
            const upper: Point[] = [];
            const lower: Point[] = [];
            for (let k = 0; k <= steps; k++) {
              const xv = minPx + ((maxPx - minPx) * k) / steps;
              const yHat = intercept + slope * xv;
              const se = Math.sqrt(Math.max(0, s2 * (1 / pts.length + ((xv - mX) * (xv - mX)) / sxx)));
              const margin = tCrit * se;
              upper.push([sx(xv), sy(yHat + margin)]);
              lower.push([sx(xv), sy(yHat - margin)]);
            }
            clippedPaths.push({
              path: polyline([...upper, ...lower.reverse()], true),
              fill: color,
              fillOpacity: 0.16,
              stroke: null,
              strokePt: 0,
              role: "trend_ci_band",
            });
          }
          clippedPaths.push({
            path: polyline([[sx(minPx), sy(intercept + slope * minPx)], [sx(maxPx), sy(intercept + slope * maxPx)]]),
            fill: null,
            stroke: color,
            strokePt: 0.95,
            role: "trend_line",
          });
        }
      }

      for (const pt of pts) {
        const px = sx(pt.x);
        const py = sy(pt.y);
        const isVolcano = n.plotKind === "volcano";
        const isDot = n.plotKind === "dot_plot";
        const baseR = isDot
          ? Math.max(0.65, Math.min(2.8, Math.sqrt(Math.max(0.15, pt.size ?? 1.0)) * 1.1))
          : isVolcano
            ? pt.highlight ? 1.15 : 0.72
            : pt.highlight ? 1.2 : 0.92;
        const fillOpacity = isVolcano ? (pt.highlight ? 0.95 : 0.58) : isDot ? 0.88 : 0.86;
        clippedPaths.push({
          path: plotMarkerCmds(shape, px, py, baseR),
          fill: color,
          fillOpacity,
          stroke: "#FFFFFF",
          strokePt: pt.highlight || isDot ? 0.3 : 0.22,
          role: "data_point",
        });
        if (pt.label && (pt.highlight || !isVolcano || directLabels.length < 18)) {
          directLabels.push({
            px,
            py,
            r: baseR,
            text: pt.label,
            color: pt.highlight ? ink : mutedInk,
            bold: Boolean(pt.highlight),
            italic: isVolcano,
          });
        }
      }
    } else if (n.plotKind === "violin_box") {
      const ys = pts.map((p) => p.y).sort((a, b) => a - b);
      const cx = sx(catXs[si]);
      const slotW = Math.min(plotW / Math.max(1, n.series.length), 16);
      const halfViolin = slotW * 0.34;
      const q1 = quantileSorted(ys, 0.25);
      const med = quantileSorted(ys, 0.5);
      const q3 = quantileSorted(ys, 0.75);
      const iqr = q3 - q1;
      const wLow = Math.max(ys[0], q1 - 1.5 * iqr);
      const wHigh = Math.min(ys[ys.length - 1], q3 + 1.5 * iqr);
      const mean = ys.reduce((acc, v) => acc + v, 0) / ys.length;
      const variance = ys.reduce((acc, v) => acc + (v - mean) * (v - mean), 0) / Math.max(1, ys.length - 1);
      const sd = Math.sqrt(variance);
      const bw = Math.max((yMax - yMin) * 0.05, 1.06 * sd * Math.pow(ys.length, -0.2));

      // KDE silhouette polygon
      const steps = 18;
      const loV = Math.max(yMin, ys[0] - bw * 0.8);
      const hiV = Math.min(yMax, ys[ys.length - 1] + bw * 0.8);
      const densities: Array<{ yv: number; d: number }> = [];
      let maxD = 1e-9;
      for (let k = 0; k <= steps; k++) {
        const yv = loV + ((hiV - loV) * k) / steps;
        let d = 0;
        for (const v of ys) {
          const u = (yv - v) / bw;
          d += Math.exp(-0.5 * u * u);
        }
        if (d > maxD) maxD = d;
        densities.push({ yv, d });
      }
      const leftSide: Point[] = densities.map(({ yv, d }) => [cx - (d / maxD) * halfViolin, sy(yv)]);
      const rightSide: Point[] = [...densities].reverse().map(({ yv, d }) => [cx + (d / maxD) * halfViolin, sy(yv)]);
      clippedPaths.push({
        path: polyline([...leftSide, ...rightSide], true),
        fill: color,
        fillOpacity: 0.24,
        stroke: color,
        strokePt: 0.55,
        role: "violin_body",
      });
      // Whiskers
      clippedPaths.push({
        path: polyline([[cx, sy(wLow)], [cx, sy(wHigh)]]),
        fill: null,
        stroke: ink,
        strokePt: 0.55,
        role: "box_whisker",
      });
      // IQR Box
      const boxHalf = Math.max(1.1, halfViolin * 0.34);
      const boxTop = sy(q3);
      const boxBot = sy(q1);
      clippedPaths.push({
        path: rect(cx - boxHalf, boxTop, boxHalf * 2, Math.max(0.4, boxBot - boxTop)),
        fill: "#FFFFFF",
        fillOpacity: 0.88,
        stroke: ink,
        strokePt: 0.6,
        role: "iqr_box",
      });
      // Median line
      clippedPaths.push({
        path: polyline([[cx - boxHalf, sy(med)], [cx + boxHalf, sy(med)]]),
        fill: null,
        stroke: ink,
        strokePt: 1.15,
        role: "median_bar",
      });
      if (n.showIndividuals !== false) {
        pts.forEach((pt, pi) => {
          const jx = cx + deterministicJitter(si, pi) * boxHalf * 1.25;
          const py = sy(pt.y);
          clippedPaths.push({
            path: plotMarkerCmds(shape, jx, py, 0.72),
            fill: color,
            fillOpacity: 0.85,
            stroke: "#FFFFFF",
            strokePt: 0.25,
            role: "data_point",
          });
        });
      }
    } else if (n.plotKind === "kaplan_meier") {
      const sorted = [...pts].sort((a, b) => a.x - b.x);
      // Optional shaded step CI band
      const hasCi = sorted.some((p) => p.yLow !== undefined && p.yHigh !== undefined);
      if (hasCi && sorted.length >= 2) {
        const upper: Point[] = [];
        const lower: Point[] = [];
        for (let i = 0; i < sorted.length; i++) {
          const cur = sorted[i];
          const hi = cur.yHigh ?? cur.y;
          const lo = cur.yLow ?? cur.y;
          if (i > 0) {
            const prev = sorted[i - 1];
            upper.push([sx(cur.x), sy(prev.yHigh ?? prev.y)]);
            lower.push([sx(cur.x), sy(prev.yLow ?? prev.y)]);
          }
          upper.push([sx(cur.x), sy(hi)]);
          lower.push([sx(cur.x), sy(lo)]);
        }
        clippedPaths.push({
          path: polyline([...upper, ...lower.reverse()], true),
          fill: color,
          fillOpacity: 0.16,
          stroke: null,
          strokePt: 0,
          role: "km_ci_band",
        });
      }
      // Step-post survival curve
      const stepPts: Point[] = [];
      for (let i = 0; i < sorted.length; i++) {
        const cur = sorted[i];
        if (i > 0) {
          stepPts.push([sx(cur.x), sy(sorted[i - 1].y)]);
        }
        stepPts.push([sx(cur.x), sy(cur.y)]);
      }
      clippedPaths.push({
        path: polyline(stepPts),
        fill: null,
        stroke: color,
        strokePt: 1.2,
        strokeCap: "round",
        role: "km_curve",
      });
      // Censor ticks on highlighted points
      for (const pt of sorted) {
        if (pt.highlight || pt.label) {
          const px = sx(pt.x);
          const py = sy(pt.y);
          clippedPaths.push({
            path: polyline([[px, py - 1.1], [px, py + 1.1]]),
            fill: null,
            stroke: color,
            strokePt: 0.65,
            role: "km_censor",
          });
          if (pt.label) {
            directLabels.push({ px, py, r: 1.1, text: pt.label, color, bold: Boolean(pt.highlight), italic: false });
          }
        }
      }
    } else if (n.plotKind === "dose_response") {
      const sorted = [...pts].sort((a, b) => a.x - b.x);
      // Subtle shaded uncertainty band when yLow/yHigh are present
      const hasBand = sorted.length >= 2 && sorted.some((p) => p.yLow !== undefined && p.yHigh !== undefined);
      if (hasBand) {
        const upper: Point[] = sorted.map((p) => [sx(p.x), sy(p.yHigh ?? p.y)]);
        const lower: Point[] = [...sorted].reverse().map((p) => [sx(p.x), sy(p.yLow ?? p.y)]);
        clippedPaths.push({
          path: polyline([...upper, ...lower], true),
          fill: color,
          fillOpacity: 0.14,
          stroke: null,
          strokePt: 0,
          role: "dose_ci_band",
        });
      }
      // Connecting smooth dose-response curve
      if (sorted.length >= 2) {
        clippedPaths.push({
          path: polyline(sorted.map((p) => [sx(p.x), sy(p.y)] as Point)),
          fill: null,
          stroke: color,
          strokePt: 1.15,
          strokeCap: "round",
          role: "dose_curve",
        });
      }
      const capHalf = 0.75;
      for (const pt of sorted) {
        const px = sx(pt.x);
        const py = sy(pt.y);
        if (pt.yLow !== undefined && pt.yHigh !== undefined) {
          const yLo = sy(pt.yLow);
          const yHi = sy(pt.yHigh);
          clippedPaths.push({
            path: polyline([[px, yLo], [px, yHi]]),
            fill: null,
            stroke: color,
            strokePt: 0.55,
            role: "error_bar",
          });
          clippedPaths.push({
            path: polyline([[px - capHalf, yLo], [px + capHalf, yLo]]),
            fill: null,
            stroke: color,
            strokePt: 0.55,
            role: "error_cap",
          });
          clippedPaths.push({
            path: polyline([[px - capHalf, yHi], [px + capHalf, yHi]]),
            fill: null,
            stroke: color,
            strokePt: 0.55,
            role: "error_cap",
          });
        }
        const r = pt.highlight ? 1.25 : 0.9;
        clippedPaths.push({
          path: plotMarkerCmds(shape, px, py, r),
          fill: color,
          stroke: "#FFFFFF",
          strokePt: 0.35,
          role: "data_point",
        });
        if (pt.label) {
          directLabels.push({ px, py, r, text: pt.label, color: pt.highlight ? color : ink, bold: Boolean(pt.highlight), italic: false });
        }
      }
    } else if (n.plotKind === "bar_points") {
      const cx = sx(catXs[si]);
      const slotW = Math.min(plotW / Math.max(1, n.series.length), 16);
      const barW = slotW * 0.56;
      const ys = pts.map((p) => p.y);
      const mean = ys.reduce((acc, v) => acc + v, 0) / ys.length;
      const sd =
        ys.length > 1
          ? Math.sqrt(ys.reduce((acc, v) => acc + (v - mean) * (v - mean), 0) / (ys.length - 1))
          : 0;
      const errLow = pts.length === 1 && pts[0].yLow !== undefined ? pts[0].yLow : mean - sd;
      const errHigh = pts.length === 1 && pts[0].yHigh !== undefined ? pts[0].yHigh : mean + sd;
      const baseY = Math.max(yMin, Math.min(yMax, 0));
      const yTop = Math.min(sy(mean), sy(baseY));
      const yBot = Math.max(sy(mean), sy(baseY));
      clippedPaths.push({
        path: rect(cx - barW * 0.5, yTop, barW, Math.max(0.3, yBot - yTop)),
        fill: color,
        fillOpacity: 0.28,
        stroke: color,
        strokePt: 0.7,
        role: "bar",
      });
      if (errHigh > errLow) {
        const capHalf = Math.min(1.6, barW * 0.24);
        const pyLo = sy(errLow);
        const pyHi = sy(errHigh);
        clippedPaths.push({
          path: polyline([[cx, pyLo], [cx, pyHi]]),
          fill: null,
          stroke: ink,
          strokePt: 0.6,
          role: "error_bar",
        });
        clippedPaths.push({
          path: polyline([[cx - capHalf, pyLo], [cx + capHalf, pyLo]]),
          fill: null,
          stroke: ink,
          strokePt: 0.6,
          role: "error_cap",
        });
        clippedPaths.push({
          path: polyline([[cx - capHalf, pyHi], [cx + capHalf, pyHi]]),
          fill: null,
          stroke: ink,
          strokePt: 0.6,
          role: "error_cap",
        });
      }
      if (n.showIndividuals !== false) {
        pts.forEach((pt, pi) => {
          const jx = cx + deterministicJitter(si, pi) * barW * 0.28;
          const py = sy(pt.y);
          clippedPaths.push({
            path: plotMarkerCmds(shape, jx, py, 0.74),
            fill: color,
            stroke: "#FFFFFF",
            strokePt: 0.28,
            role: "data_point",
          });
        });
      }
    }
  });

  if (clippedPaths.length > 0) {
    ops.push({ kind: "clip", clipCmds: plotClipCmds, paths: clippedPaths });
  }
  for (const rOp of refTextOps) {
    ops.push(rOp);
  }

  // 4. Collision-avoiding direct point labels with crisp leader lines
  const dlFont = Math.max(4.5, fontPt * 0.78);
  const dlEm = dlFont * PT_TO_MM;
  const sortedLabels = [...directLabels].sort((a, b) => Number(b.bold) - Number(a.bold) || a.py - b.py);
  const boxesOverlap = (a: { x0: number; y0: number; x1: number; y1: number }, b: { x0: number; y0: number; x1: number; y1: number }) =>
    a.x0 < b.x1 + 0.5 && a.x1 + 0.5 > b.x0 && a.y0 < b.y1 + 0.4 && a.y1 + 0.4 > b.y0;

  for (const dl of sortedLabels.slice(0, 24)) {
    const tw = dl.text.length * dlEm * 0.56;
    const th = dlEm * 1.15;
    const preferLeft = dl.px > plotX + plotW * 0.56;
    const preferUp = dl.py > plotY + plotH * 0.42;
    const candidates: Array<{ align: "left" | "right"; lx: number; ly: number }> = [];
    const dirs = preferLeft ? [-1, 1] : [1, -1];
    const yShifts = preferUp ? [-2.4, -0.4, 2.2, -4.6, 4.4] : [-0.4, -2.4, 2.4, 4.4, -4.6];
    for (const dir of dirs) {
      for (const dy of yShifts) {
        candidates.push({
          align: dir < 0 ? "right" : "left",
          lx: dl.px + dir * (dl.r + 2.4),
          ly: dl.py + dy,
        });
      }
    }
    let chosen: { align: "left" | "right"; lx: number; ly: number; box: { x0: number; y0: number; x1: number; y1: number } } | null = null;
    for (const c of candidates) {
      const bx0 = c.align === "right" ? c.lx - tw - 0.4 : c.lx - 0.4;
      const bx1 = bx0 + tw + 0.8;
      const by0 = c.ly - th * 0.78;
      const by1 = c.ly + th * 0.28;
      if (bx0 < plotX + 0.4 || bx1 > plotX + plotW - 0.4 || by0 < plotY + 0.4 || by1 > plotY + plotH - 0.4) continue;
      const box = { x0: bx0, y0: by0, x1: bx1, y1: by1 };
      if (!occupiedBoxes.some((ob) => boxesOverlap(ob, box))) {
        chosen = { ...c, box };
        break;
      }
    }
    if (!chosen) continue;
    occupiedBoxes.push(chosen.box);
    const dir = chosen.align === "right" ? -1 : 1;
    ops.push({
      kind: "path",
      path: {
        path: polyline([[dl.px + dir * (dl.r + 0.35), dl.py], [chosen.lx - dir * 0.45, chosen.ly - th * 0.25]]),
        fill: null,
        stroke: "#94A3B8",
        strokePt: 0.4,
        role: "label_leader",
      },
    });
    ops.push({
      kind: "path",
      path: {
        path: rect(chosen.box.x0, chosen.box.y0, chosen.box.x1 - chosen.box.x0, chosen.box.y1 - chosen.box.y0),
        fill: "#FFFFFF",
        fillOpacity: 0.82,
        stroke: null,
        strokePt: 0,
        role: "label_bg",
      },
    });
    ops.push({
      kind: "text",
      text: {
        at: [chosen.lx, chosen.ly],
        text: dl.text,
        fontPt: dlFont,
        bold: dl.bold,
        italic: dl.italic,
        align: chosen.align,
        ink: dl.color,
      },
    });
  }

  // 5. Title & Axis labels
  const titleY = Math.max(em * 1.15, 2.2);
  if (n.title) {
    ops.push({
      kind: "text",
      text: {
        at: [plotX + plotW * 0.5, titleY],
        text: n.title,
        fontPt: fontPt * 1.05,
        bold: true,
        align: "center",
        ink,
      },
    });
  }
  if (n.xLabel) {
    ops.push({
      kind: "text",
      text: {
        at: [plotX + plotW * 0.5, h - Math.max(0.8, em * 0.35)],
        text: n.xLabel,
        fontPt,
        align: "center",
        ink,
      },
    });
  }
  const yLabelOp = n.yLabel
    ? {
        at: [Math.max(em * 0.95, 2.0), plotY + plotH * 0.5] as Point,
        text: n.yLabel,
        fontPt,
        ink,
      }
    : undefined;

  // 6. Wrapped horizontal top-strip legend directly below title (never clips at right edge)
  if (legendRows.length > 0) {
    const legStartY = n.title ? titleY + em * 1.3 : Math.max(legEm * 1.15, 2.0);
    const itemGap = 2.2;
    legendRows.forEach((row, ri) => {
      const rowTotalW = row.reduce((acc, it) => acc + it.widthMm, 0) + Math.max(0, row.length - 1) * itemGap;
      let cursorX = plotX + Math.max(0, (plotW - rowTotalW) * 0.5);
      const ly = legStartY + ri * legendRowH;
      for (const item of row) {
        ops.push({
          kind: "path",
          path: {
            path: plotMarkerCmds(item.shape, cursorX + swatchR, ly - legEm * 0.28, swatchR),
            fill: item.color,
            stroke: null,
            strokePt: 0,
            role: "legend_swatch",
          },
        });
        ops.push({
          kind: "text",
          text: {
            at: [cursorX + swatchR * 2.4 + 0.4, ly],
            text: item.label,
            fontPt: legFont,
            align: "left",
            ink,
          },
        });
        cursorX += item.widthMm + itemGap;
      }
    });
  }

  return { ops, yLabelOp, rotatedTexts };
}

/** Build deterministic pure-vector LocalOp[] for a `DataBoundPlotNode` (shared by displayList & breakApart). */
export function buildDataPlotOps(n: DataBoundPlotNode, theme: Theme): LocalOp[] {
  const { ops, yLabelOp, rotatedTexts } = buildDataPlotBundle(n, theme);
  if (yLabelOp) {
    ops.push({
      kind: "text",
      text: {
        at: [yLabelOp.at[0], yLabelOp.at[1]],
        text: yLabelOp.text,
        fontPt: yLabelOp.fontPt,
        align: "left",
        ink: yLabelOp.ink,
      },
    });
  }
  if (rotatedTexts) {
    for (const rt of rotatedTexts) {
      ops.push({
        kind: "text",
        text: {
          at: rt.at,
          text: rt.text,
          fontPt: rt.fontPt,
          align: rt.align,
          ink: rt.ink,
          bold: rt.bold,
          italic: rt.italic,
        },
      });
    }
  }
  return ops;
}

/**
 * Optional 0–25% chroma-only Oklab tint for original shaded artwork (§3).
 * Preserves original lightness, alpha, and gradient stop structure while gently shifting chroma.
 */
export function tintSvg(svg: string, tintHex: Hex, amount: number): string {
  const amt = Math.max(0, Math.min(0.25, amount));
  if (amt <= 1e-4) return svg;
  const [, at, bt] = hexToOklab(tintHex.toUpperCase());
  const blendHex = (raw: string): string => {
    let h = raw.toUpperCase();
    if (h.length === 4) h = `#${h[1]}${h[1]}${h[2]}${h[2]}${h[3]}${h[3]}`;
    if (h.length !== 7) return raw;
    const [L0, a0, b0] = hexToOklab(h);
    // Keep pure white highlights and dark ink outlines crisp
    if (L0 > 0.96 || L0 < 0.22) return raw;
    return oklabToHex([L0, a0 * (1 - amt) + at * amt, b0 * (1 - amt) + bt * amt]);
  };
  return svg.replace(/(fill|stop-color|stroke)\s*=\s*"(#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?)"/g, (_, attr: string, hex: string) => `${attr}="${blendHex(hex)}"`);
}

function txPath(m: Mat, cmds: Cmd[]): Cmd[] {
  return cmds.map((c) => {
    if (c[0] === "Z") return c;
    if (c[0] === "C") {
      const a = apply(m, [c[1], c[2]]), b = apply(m, [c[3], c[4]]), d = apply(m, [c[5], c[6]]);
      return ["C", a[0], a[1], b[0], b[1], d[0], d[1]];
    }
    const p = apply(m, [c[1], c[2]]);
    return [c[0], p[0], p[1]];
  });
}

function txPaint(m: Mat, p: RichPaint | null | undefined, scale: number, useAffine = false): RichPaint | null | undefined {
  if (!p) return p;
  if (p.kind === "linear") {
    if (useAffine && isNonUniformOrSkewed(m)) {
      return { ...p, gradientTransform: p.gradientTransform ? mul(m, p.gradientTransform) : m };
    }
    const a = apply(m, [p.x1, p.y1]);
    const b = apply(m, [p.x2, p.y2]);
    return { ...p, x1: a[0], y1: a[1], x2: b[0], y2: b[1] };
  }
  if (p.kind === "radial") {
    if (useAffine && isNonUniformOrSkewed(m)) {
      return { ...p, gradientTransform: p.gradientTransform ? mul(m, p.gradientTransform) : m };
    }
    const c = apply(m, [p.cx, p.cy]);
    const f = apply(m, [p.fx ?? p.cx, p.fy ?? p.cy]);
    return { ...p, cx: c[0], cy: c[1], r: p.r * scale, fx: f[0], fy: f[1] };
  }
  if (p.kind === "pattern") {
    return { ...p, spacingMm: p.spacingMm * scale, strokePt: p.strokePt * scale };
  }
  return { ...p, spacingMm: p.spacingMm * scale, strokePt: p.strokePt * scale };
}

function rotationOf(m: Mat): number {
  return (Math.atan2(m[1], m[0]) * 180) / Math.PI;
}
function scaleOf(m: Mat): number {
  return Math.hypot(m[0], m[1]);
}
function strokeScaleOf(m: Mat): number {
  if (Math.abs(m[0] - m[3]) <= 1e-5 && Math.abs(m[1] + m[2]) <= 1e-5) return scaleOf(m);
  const det = Math.abs(m[0] * m[3] - m[1] * m[2]);
  return det > 1e-9 ? Math.sqrt(det) : scaleOf(m);
}
function isNonUniformOrSkewed(m: Mat): boolean {
  return Math.abs(m[0] - m[3]) > 1e-5 || Math.abs(m[1] + m[2]) > 1e-5;
}
function hasNonUniformOrSkewPose(n: PosedNode): boolean {
  return (
    (n.scaleX !== undefined && Math.abs(n.scaleX - 1) > 1e-9) ||
    (n.scaleY !== undefined && Math.abs(n.scaleY - 1) > 1e-9) ||
    (n.skewXDeg !== undefined && Math.abs(n.skewXDeg) > 1e-9) ||
    (n.skewYDeg !== undefined && Math.abs(n.skewYDeg) > 1e-9)
  );
}

function lowerRichFill(
  fill: Paint | null,
  fillGradient: FillGradient | undefined,
  fillPattern: FillPattern | undefined,
  lb: Box,
  m: Mat,
  s: number,
  paint: (p: Paint) => Hex,
  useAffine = false,
): { fill: Hex | null; fillPaint?: RichPaint | null } {
  if (fillPattern) {
    return {
      fill: null,
      fillPaint: {
        kind: "pattern",
        patternKind: fillPattern.kind,
        color: paint(fillPattern.color),
        background: fillPattern.background ? paint(fillPattern.background) : null,
        spacingMm: fillPattern.spacingMm * s,
        strokePt: (fillPattern.strokePt ?? 0.5) * s,
      },
    };
  }
  if (fillGradient) {
    const keepLocalWithTransform = useAffine && isNonUniformOrSkewed(m);
    if (fillGradient.kind === "linear") {
      const cx = lb.x + lb.w * 0.5;
      const cy = lb.y + lb.h * 0.5;
      const rad = (fillGradient.angleDeg * Math.PI) / 180;
      const dx = Math.cos(rad);
      const dy = Math.sin(rad);
      const halfLen = (Math.abs(dx) * lb.w + Math.abs(dy) * lb.h) * 0.5;
      const x1Local = cx - dx * halfLen;
      const y1Local = cy - dy * halfLen;
      const x2Local = cx + dx * halfLen;
      const y2Local = cy + dy * halfLen;
      if (keepLocalWithTransform) {
        return {
          fill: null,
          fillPaint: {
            kind: "linear",
            x1: x1Local,
            y1: y1Local,
            x2: x2Local,
            y2: y2Local,
            gradientTransform: m,
            stops: fillGradient.stops.map((st) => ({
              offset: st.offset,
              color: paint(st.color),
              opacity: st.opacity,
            })),
          },
        };
      }
      const p1 = apply(m, [x1Local, y1Local]);
      const p2 = apply(m, [x2Local, y2Local]);
      return {
        fill: null,
        fillPaint: {
          kind: "linear",
          x1: p1[0],
          y1: p1[1],
          x2: p2[0],
          y2: p2[1],
          stops: fillGradient.stops.map((st) => ({
            offset: st.offset,
            color: paint(st.color),
            opacity: st.opacity,
          })),
        },
      };
    }
    const cxLocal = lb.x + (fillGradient.cx ?? 0.5) * lb.w;
    const cyLocal = lb.y + (fillGradient.cy ?? 0.5) * lb.h;
    const fxLocal = lb.x + (fillGradient.fx ?? fillGradient.cx ?? 0.5) * lb.w;
    const fyLocal = lb.y + (fillGradient.fy ?? fillGradient.cy ?? 0.5) * lb.h;
    const rLocal = (fillGradient.r ?? 0.5) * Math.max(lb.w, lb.h, 1e-4);
    if (keepLocalWithTransform) {
      return {
        fill: null,
        fillPaint: {
          kind: "radial",
          cx: cxLocal,
          cy: cyLocal,
          fx: fxLocal,
          fy: fyLocal,
          r: rLocal,
          gradientTransform: m,
          stops: fillGradient.stops.map((st) => ({
            offset: st.offset,
            color: paint(st.color),
            opacity: st.opacity,
          })),
        },
      };
    }
    const c = apply(m, [cxLocal, cyLocal]);
    const f = apply(m, [fxLocal, fyLocal]);
    return {
      fill: null,
      fillPaint: {
        kind: "radial",
        cx: c[0],
        cy: c[1],
        fx: f[0],
        fy: f[1],
        r: rLocal * s,
        stops: fillGradient.stops.map((st) => ({
          offset: st.offset,
          color: paint(st.color),
          opacity: st.opacity,
        })),
      },
    };
  }
  return { fill: fill ? paint(fill) : null };
}

function localBoxInScope(doc: FigSmithDocV1, n: PosedNode, nodeMap: Record<Id, SceneNode>): Box {
  if (nodeMap === doc.nodes || n.type !== "group") return localBox(doc, n);
  if (n.panel) return { ...n.panel.frame };
  if (n.clipChildId) {
    const clipChild = ownGet(nodeMap, n.clipChildId);
    if (clipChild && hasPose(clipChild)) {
      return transformBox(poseMatrix(clipChild), localBoxInScope(doc, clipChild, nodeMap));
    }
  }
  let acc: Box | null = null;
  const sym = n.symbolRef ? ownGet(doc.symbols, n.symbolRef) : undefined;
  if (sym) {
    acc = { x: 0, y: 0, w: sym.widthMm, h: sym.heightMm };
  }
  for (const c of n.children) {
    const child = ownGet(nodeMap, c);
    if (!child || !hasPose(child)) continue;
    const b = transformBox(poseMatrix(child), localBoxInScope(doc, child, nodeMap));
    acc = acc ? union(acc, b) : b;
  }
  return acc ?? { x: 0, y: 0, w: 0, h: 0 };
}

export type Recolorer = (theme: Theme, overrides: Partial<Record<string, Hex>>) => RecolorSpec;

export type DisplayOptions = {
  recolor: Recolorer;
  mediaFor: (sourceId: Id) => { sha256: string } | null;
  renderStyle?: "studio" | "editorial";
  motion?: EvaluatedFrame | null;
};

// WeakMap cache of static procedural LocalOp[] keyed on SceneNode (immutable per edit) so:
// - unrelated docStore.preview() / drag edits hit cache 100%
// - in-place doc.nodes[id] replacement misses immediately (zero stale geometry).
const proceduralOpsCache = new WeakMap<SceneNode, Map<string, LocalOp[]>>();

function getCachedProceduralOps(node: SceneNode, key: string, build: () => LocalOp[]): LocalOp[] {
  let map = proceduralOpsCache.get(node);
  if (!map) {
    map = new Map();
    proceduralOpsCache.set(node, map);
  }
  let ops = map.get(key);
  if (!ops) {
    ops = build();
    map.set(key, ops);
  }
  return ops;
}

function centerPivotAnimMatrix(lb: Box, nm: NodeMotionState): Mat {
  if (nm.scale === 1 && nm.rotationDeg === 0) return IDENTITY;
  const cx = lb.x + lb.w / 2;
  const cy = lb.y + lb.h / 2;
  const r = (nm.rotationDeg * Math.PI) / 180;
  const c = Math.cos(r) * nm.scale;
  const s = Math.sin(r) * nm.scale;
  return [c, s, -s, c, cx - (c * cx - s * cy), cy - (s * cx + c * cy)];
}

function worldTranslateMatrix(tx: number, ty: number): Mat {
  return tx === 0 && ty === 0 ? IDENTITY : [1, 0, 0, 1, tx, ty];
}

const PORT_ALIAS_ANIM: Record<string, string> = {
  N: "north", north: "N",
  E: "east", east: "E",
  S: "south", south: "S",
  W: "west", west: "W",
};

type RenderScope = {
  nodes: Record<Id, SceneNode>;
  parents: ParentMap;
  instanceMatrix: Mat;
  rootGroupId?: Id;
  parentScope?: RenderScope;
};

export function buildDisplayList(doc: FigSmithDocV1, opts: DisplayOptions): LocalDraw[] {
  const motion = opts.motion ?? null;
  const effectiveRenderStyle = motion?.renderStyleOverride ?? opts.renderStyle;
  const flatEditorial = effectiveRenderStyle === "editorial";
  const out: LocalDraw[] = [];
  const pm = parentMap(doc);
  const theme = doc.theme;
  const themeSig = `${theme.paletteId}:${theme.stroke}:${theme.slots.join(",")}`;
  const paint = (p: Paint) => resolvePaint(theme, p);
  const symParentMaps = new Map<Id, ParentMap>();
  const getSymbolParents = (sym: SymbolDef): ParentMap => {
    let spm = symParentMaps.get(sym.id);
    if (!spm) {
      spm = new Map();
      const walk = (id: Id, parent: Id | null) => {
        spm!.set(id, { parent, layer: sym.id });
        const node = ownGet(sym.nodes, id);
        if (node?.type === "group") node.children.forEach((c) => walk(c, id));
      };
      sym.rootIds.forEach((r) => walk(r, null));
      symParentMaps.set(sym.id, spm);
    }
    return spm;
  };
  const rootScope: RenderScope = { nodes: doc.nodes, parents: pm, instanceMatrix: IDENTITY };
  let expandedNodes = 0;

  const emitPath = (id: Id, m: Mat, p: LocalPath, scalePt: number, useAffine = false) => {
    out.push({
      op: "path",
      id,
      path: txPath(m, p.path),
      fill: p.fill,
      fillPaint: txPaint(m, p.fillPaint, scalePt, useAffine),
      fillOpacity: p.fillOpacity,
      stroke: p.stroke,
      strokePt: p.strokePt * scalePt,
      strokeOpacity: p.strokeOpacity,
      strokeCap: p.strokeCap,
      dash: p.dash?.map((d) => d * scalePt),
      shadow: p.shadow,
    });
  };

  const emitPaths = (id: Id, m: Mat, paths: LocalPath[], scalePt: number, useAffine = false) => {
    for (const p of paths) emitPath(id, m, p, scalePt, useAffine);
  };

  const emitOps = (id: Id, m: Mat, ops: LocalOp[], scalePt: number, useAffine = false) => {
    for (const op of ops) {
      if (op.kind === "path") {
        emitPath(id, m, op.path, scalePt, useAffine);
      } else if (op.kind === "clip") {
        out.push({ op: "push", opacity: 1, clip: null, clipCmds: txPath(m, op.clipCmds) });
        for (const p of op.paths) emitPath(id, m, p, scalePt, useAffine);
        out.push({ op: "pop" });
      } else if (op.kind === "text") {
        const t = op.text;
        out.push({
          op: "text",
          id,
          at: apply(m, t.at),
          rotationDeg: rotationOf(m),
          scale: scalePt,
          fontPt: t.fontPt,
          align: t.align ?? "left",
          lines: [[{ text: t.text, bold: Boolean(t.bold), italic: Boolean(t.italic), baseline: "normal", ink: t.ink, math: MATH_RE.test(t.text) }]],
        });
      }
    }
  };

  const resolveNodeWorldMatrix = (
    targetId: Id,
    scope: RenderScope,
  ): { node: SceneNode; matrix: Mat; nodeMap: Record<Id, SceneNode> } | null => {
    let curScope: RenderScope | undefined = scope;
    while (curScope) {
      const target = ownGet(curScope.nodes, targetId);
      if (target) {
        const chain: SceneNode[] = [];
        let cur: Id | null = targetId;
        let hitRoot = curScope.rootGroupId === undefined;
        while (cur) {
          if (curScope.rootGroupId !== undefined && cur === curScope.rootGroupId) {
            hitRoot = true;
            break;
          }
          const node = ownGet(curScope.nodes, cur);
          if (!node) break;
          chain.unshift(node);
          cur = curScope.parents.get(cur)?.parent ?? null;
        }
        if (hitRoot) {
          const isRootDocScope = curScope.nodes === doc.nodes && curScope.rootGroupId === undefined;
          let m = curScope.instanceMatrix;
          for (const node of chain) {
            if (!hasPose(node)) continue;
            const lb = localBoxInScope(doc, node, curScope.nodes);
            let nextM = mul(m, poseMatrix(node));
            if (isRootDocScope && motion) {
              const nm = motion.nodes.get(node.id);
              if (nm && (nm.translateMm[0] !== 0 || nm.translateMm[1] !== 0 || nm.scale !== 1 || nm.rotationDeg !== 0)) {
                nextM = mul(
                  worldTranslateMatrix(nm.translateMm[0], nm.translateMm[1]),
                  mul(nextM, centerPivotAnimMatrix(lb, nm)),
                );
              }
            }
            if (node.type === "group" && node.id !== targetId && (node.flipX || node.flipY)) {
              nextM = mul(nextM, localFlipMatrix(lb, node.flipX, node.flipY));
            }
            m = nextM;
          }
          return { node: target, matrix: m, nodeMap: curScope.nodes };
        }
      }
      curScope = curScope.parentScope;
    }
    return null;
  };

  const resolvePortPointInScope = (nodeId: Id, port: Id, scope: RenderScope): Point | null => {
    const resolved = resolveNodeWorldMatrix(nodeId, scope);
    if (!resolved || !hasPose(resolved.node)) return null;
    const n = resolved.node;
    const b = localBoxInScope(doc, n, resolved.nodeMap);
    const m = mul(resolved.matrix, localFlipMatrix(b, n.flipX, n.flipY));
    let ports: { name: Id; point: Point }[];
    if (n.type === "icon") {
      const c = ownGet(doc.attribution, n.iconId);
      const vb = c?.viewBox ?? [128, 128];
      const k = n.widthMm / vb[0];
      const pList = c?.ports?.length
        ? c.ports
        : [
            { name: "north", x: vb[0] / 2, y: 0 },
            { name: "east", x: vb[0], y: vb[1] / 2 },
            { name: "south", x: vb[0] / 2, y: vb[1] },
            { name: "west", x: 0, y: vb[1] / 2 },
          ];
      ports = pList.map((p) => ({ name: p.name, point: apply(m, [p.x * k, p.y * k]) }));
    } else if (n.type === "parametric_protein") {
      ports = [
        { name: "north", point: apply(m, [b.x + b.w / 2, b.y]) },
        { name: "east", point: apply(m, [b.x + b.w, b.y + b.h / 2]) },
        { name: "south", point: apply(m, [b.x + b.w / 2, b.y + b.h]) },
        { name: "west", point: apply(m, [b.x, b.y + b.h / 2]) },
      ];
      const cachedPorts = getProteinProjectionCache(n)?.ports;
      if (cachedPorts && cachedPorts.length > 0) {
        for (const pp of cachedPorts) {
          ports.push({ name: pp.id, point: apply(m, [pp.xMm, pp.yMm]) });
        }
      } else if (n.pinnedResidues && n.pinnedResidues.length > 0) {
        const cx = b.x + b.w * 0.5;
        const cy = b.y + b.h * 0.5;
        const rx = b.w * 0.34;
        const ry = b.h * 0.34;
        n.pinnedResidues.forEach((resId, idx) => {
          const ang = (idx / Math.max(1, n.pinnedResidues!.length)) * Math.PI * 2 - Math.PI / 4;
          ports.push({ name: resId, point: apply(m, [cx + Math.cos(ang) * rx, cy + Math.sin(ang) * ry]) });
        });
      }
    } else {
      ports = [
        { name: "north", point: apply(m, [b.x + b.w / 2, b.y]) },
        { name: "east", point: apply(m, [b.x + b.w, b.y + b.h / 2]) },
        { name: "south", point: apply(m, [b.x + b.w / 2, b.y + b.h]) },
        { name: "west", point: apply(m, [b.x, b.y + b.h / 2]) },
      ];
    }
    const exact = ports.find((p) => p.name === port);
    if (exact) return exact.point;
    const alt = ownGet(PORT_ALIAS_ANIM, port);
    return alt ? ports.find((p) => p.name === alt)?.point ?? null : null;
  };

  const resolvePathWorldCmds = (
    pathId: Id,
    scope: RenderScope,
  ): { cmds: Cmd[]; closed: boolean } | null => {
    const resolved = resolveNodeWorldMatrix(pathId, scope);
    if (!resolved) return null;
    const target = resolved.node;
    if (target.type !== "vector_path" && target.type !== "shape") return null;
    const tlb = localBoxInScope(doc, target, resolved.nodeMap);
    const tm = mul(resolved.matrix, localFlipMatrix(tlb, target.flipX, target.flipY));
    const localCmds = shapeOrPathLocalCmds(target);
    const closed = target.type === "vector_path" ? target.closed : target.kind !== "line" && target.kind !== "bracket";
    return { cmds: transformCmds(tm, localCmds), closed };
  };

  const emitExtraStrokes = (
    id: Id,
    worldCmds: Cmd[],
    strokes: ExtraStroke[] | undefined,
    underFill: boolean,
    s: number,
    cap?: "round" | "butt" | "square",
    join?: "miter" | "round" | "bevel",
  ) => {
    if (!strokes || strokes.length === 0) return;
    for (const es of strokes) {
      if (Boolean(es.underFill) !== underFill) continue;
      if (es.strokePt <= 0) continue;
      out.push({
        op: "path",
        id,
        path: worldCmds,
        fill: null,
        stroke: paint(es.stroke),
        strokePt: es.strokePt * s,
        strokeOpacity: es.opacity,
        strokeCap: cap,
        strokeJoin: join,
        dash: es.dash && es.dash.length > 0 ? es.dash.map((v) => (v / PT_TO_MM) * s) : undefined,
      });
    }
  };

  const emitClipNodeStrokeOnly = (clipNode: ShapeNode | VectorPathNode, parent: Mat, nodeMap: Record<Id, SceneNode>) => {
    if (!clipNode.visible) return;
    const hasMainStroke = Boolean(clipNode.stroke && clipNode.strokePt > 0);
    const hasExtra = Boolean(clipNode.extraStrokes?.some((es) => es.strokePt > 0));
    if (!hasMainStroke && !hasExtra) return;
    const clb = localBoxInScope(doc, clipNode, nodeMap);
    const cPoseM = mul(parent, poseMatrix(clipNode));
    const cFlipM = clipNode.flipX || clipNode.flipY ? localFlipMatrix(clb, clipNode.flipX, clipNode.flipY) : IDENTITY;
    const cm = mul(cPoseM, cFlipM);
    const cs = strokeScaleOf(cPoseM);
    const worldCmds = txPath(cm, shapeOrPathLocalCmds(clipNode));
    const cap = clipNode.type === "vector_path" ? (clipNode.lineCap ?? "round") : undefined;
    const join = clipNode.type === "vector_path" ? (clipNode.lineJoin ?? "round") : undefined;
    const clipBlend = clipNode.blendMode && clipNode.blendMode !== "normal" ? clipNode.blendMode : undefined;
    const needsClipPush = clipNode.opacity < 1 || Boolean(clipBlend);
    if (needsClipPush) {
      out.push({ op: "push", opacity: clipNode.opacity, clip: null, blendMode: clipBlend });
    }
    emitExtraStrokes(clipNode.id, worldCmds, clipNode.extraStrokes, true, cs, cap, join);
    if (hasMainStroke && clipNode.stroke) {
      const dash =
        clipNode.dash && clipNode.dash.length > 0
          ? clipNode.dash.map((v) => v * cs)
          : clipNode.type === "shape" && clipNode.strokeDash === "dashed"
            ? [Math.max(3, clipNode.strokePt * 4.5) * cs, Math.max(2, clipNode.strokePt * 2.8) * cs]
            : clipNode.type === "shape" && clipNode.strokeDash === "dotted"
              ? [Math.max(0.4, clipNode.strokePt * 0.7) * cs, Math.max(2, clipNode.strokePt * 2.8) * cs]
              : undefined;
      out.push({
        op: "path",
        id: clipNode.id,
        path: worldCmds,
        fill: null,
        stroke: paint(clipNode.stroke),
        strokePt: clipNode.strokePt * cs,
        strokeCap: cap,
        strokeJoin: join,
        dash,
      });
    }
    emitExtraStrokes(clipNode.id, worldCmds, clipNode.extraStrokes, false, cs, cap, join);
    if (needsClipPush) {
      out.push({ op: "pop" });
    }
  };

  const EMPTY_SYM_STACK = new Set<Id>();

  const drawNode = (
    id: Id,
    parent: Mat,
    inheritedVisible: boolean,
    scope: RenderScope = rootScope,
    symbolStack: ReadonlySet<Id> = EMPTY_SYM_STACK,
    ancestorAffine = false,
  ) => {
    const nodeMap = scope.nodes;
    const n = ownGet(nodeMap, id);
    if (!n) return;
    if (expandedNodes >= MAX_EXPANDED_NODES) return;
    expandedNodes++;
    const visible = inheritedVisible && n.visible;
    if (!visible) return;
    const isRootDocScope = nodeMap === doc.nodes && scope.rootGroupId === undefined;
    const nm = isRootDocScope ? (motion?.nodes.get(id) ?? null) : null;
    if (nm && !nm.visible) return;

    const lb = hasPose(n) ? localBoxInScope(doc, n, nodeMap) : null;
    let poseM = hasPose(n) ? mul(parent, poseMatrix(n)) : parent;
    if (nm && hasPose(n) && lb) {
      if (nm.scale !== 1 || nm.rotationDeg !== 0) {
        poseM = mul(poseM, centerPivotAnimMatrix(lb, nm));
      }
      if (nm.translateMm[0] !== 0 || nm.translateMm[1] !== 0) {
        poseM = mul(worldTranslateMatrix(nm.translateMm[0], nm.translateMm[1]), poseM);
      }
    }
    const nodeHasAffine = ancestorAffine || (hasPose(n) && hasNonUniformOrSkewPose(n));
    const flipM = hasPose(n) && lb && (n.flipX || n.flipY) ? localFlipMatrix(lb, n.flipX, n.flipY) : IDENTITY;
    const m = hasPose(n) && n.type !== "icon" && n.type !== "text" && n.type !== "group" ? mul(poseM, flipM) : poseM;
    const s = strokeScaleOf(poseM);
    // Pure-vector 3-step AmbientContact shadow replaces SVG <filter> drop shadows cleanly.
    const useAmbientContactShadow =
      hasPose(n) && Boolean(lb && lb.w > 0 && lb.h > 0) && (n.shadow === true || n.editorialShader === "ambient_contact");
    const nodeShadow = null;
    const nodeBlend = n.blendMode && n.blendMode !== "normal" ? n.blendMode : undefined;
    const effOpacity = n.opacity * (nm ? nm.opacity : 1);
    const hasClipBox = Boolean(hasPose(n) && lb && (lb.w > 0 || lb.h > 0));
    const activeClipRect = nm?.clipRect && nm.clipRect.progress < 0.999 && hasClipBox ? nm.clipRect : null;
    const needsRevealClip = !activeClipRect && Boolean(nm && nm.revealProgress < 0.999 && hasPose(n) && lb && lb.w > 0 && lb.h > 0);
    const needsPush = effOpacity < 1 || Boolean(nodeBlend);
    const nodeFlatEditorial = nm?.styleOverride ? nm.styleOverride === "editorial" : flatEditorial;

    if (needsPush) {
      out.push({
        op: "push",
        opacity: effOpacity,
        clip: null,
        shadow: null,
        blendMode: nodeBlend,
      });
    }
    if (useAmbientContactShadow && lb) {
      const shRadius =
        n.type === "shape"
          ? n.kind === "ellipse"
            ? Math.min(n.widthMm, n.heightMm) / 2
            : (n.cornerRadiusMm ?? n.radiusMm)
          : n.type === "linked_panel"
            ? n.clipShape === "circle"
              ? Math.min(n.widthMm, n.heightMm) / 2
              : (n.clipRadiusMm ?? 0)
            : 0;
      const rings = buildAmbientContactShadowPaths(lb, shRadius, 1.0);
      for (const ring of rings) {
        out.push({
          op: "path",
          id,
          path: txPath(m, ring.cmds),
          fill: ring.fill,
          fillOpacity: ring.fillOpacity,
          stroke: null,
          strokePt: 0,
          dataShader: "ambient-contact-shadow",
        });
      }
    }
    if (activeClipRect && lb) {
      const wb = transformBox(poseM, lb);
      const p = Math.max(0, Math.min(1, activeClipRect.progress));
      const pad = 1.5;
      let clipBox: Box;
      switch (activeClipRect.direction) {
        case "right_to_left":
          clipBox = { x: wb.x + wb.w * (1 - p), y: wb.y - pad, w: wb.w * p, h: wb.h + 2 * pad };
          break;
        case "bottom_to_top":
          clipBox = { x: wb.x - pad, y: wb.y + wb.h * (1 - p), w: wb.w + 2 * pad, h: wb.h * p };
          break;
        case "top_to_bottom":
          clipBox = { x: wb.x - pad, y: wb.y, w: wb.w + 2 * pad, h: wb.h * p };
          break;
        case "left_to_right":
        default:
          clipBox = { x: wb.x, y: wb.y - pad, w: wb.w * p, h: wb.h + 2 * pad };
          break;
      }
      out.push({ op: "push", opacity: 1, clip: null, clipRect: clipBox });
    } else if (needsRevealClip && lb && nm) {
      const rw = lb.w * nm.revealProgress;
      const clipPoly: Point[] = [
        apply(poseM, [lb.x, lb.y]),
        apply(poseM, [lb.x + rw, lb.y]),
        apply(poseM, [lb.x + rw, lb.y + lb.h]),
        apply(poseM, [lb.x, lb.y + lb.h]),
      ];
      out.push({ op: "push", opacity: 1, clip: clipPoly });
    }

    switch (n.type) {
      case "icon": {
        const credit = ownGet(doc.attribution, n.iconId);
        const vb = credit?.viewBox ?? [128, 128];
        const h = (n.widthMm * vb[1]) / vb[0];
        const tl = apply(poseM, [0, 0]);
        const isProtectedVerbatim = credit?.normalization_tier === "PreserveVerbatimSanitized" && credit?.source !== "Imported Vector SVG";
        const iconStyleOverride = nm?.styleOverride ?? motion?.renderStyleOverride ?? null;
        const useStudioRecolor =
          iconStyleOverride === "studio"
            ? !isProtectedVerbatim
            : iconStyleOverride === "editorial"
              ? false
              : n.style === "studio" && !isProtectedVerbatim;
        const recolor = useStudioRecolor ? opts.recolor(theme, n.overrides) : null;
        const tintAmt = !isProtectedVerbatim && !recolor && n.tintHex && n.tintAmount && n.tintAmount > 0 ? Math.min(0.25, n.tintAmount) : 0;
        const tintHex = tintAmt > 0 && n.tintHex ? n.tintHex : null;
        const key = `${n.iconId}:${credit?.sha256_norm ?? "none"}|${recolor ? Object.values(recolor).join("") : "orig"}${tintHex ? `|t:${tintHex}:${tintAmt.toFixed(3)}` : ""}`;
        const useMatrix = nodeHasAffine && isNonUniformOrSkewed(poseM);
        const spriteDraw: SpriteDraw = {
          op: "sprite",
          id,
          key,
          iconId: n.iconId,
          box: useMatrix ? { x: tl[0], y: tl[1], w: n.widthMm, h } : { x: tl[0], y: tl[1], w: n.widthMm * s, h: h * s },
          rotationDeg: rotationOf(poseM),
          flipX: useMatrix ? undefined : n.flipX || undefined,
          flipY: useMatrix ? undefined : n.flipY || undefined,
          recolor,
          tintHex,
          tintAmount: tintAmt || undefined,
          shadow: nodeShadow,
        };
        if (useMatrix) {
          spriteDraw.matrix = mul(poseM, localFlipMatrix({ x: 0, y: 0, w: n.widthMm, h }, n.flipX, n.flipY));
        }
        out.push(spriteDraw);
        break;
      }
      case "parametric_membrane": {
        const ops = getCachedProceduralOps(
          n,
          `mem:${nodeFlatEditorial ? 1 : 0}:${themeSig}`,
          () => membraneRenderOps(n, paint(n.head), paint(n.tail), nodeFlatEditorial),
        );
        const emitted =
          nm && nm.drawProgress < 0.999 ? ops.slice(0, Math.max(1, Math.ceil(ops.length * nm.drawProgress))) : ops;
        emitOps(id, m, emitted, s, nodeHasAffine);
        break;
      }
      case "parametric_dna": {
        const ops = getCachedProceduralOps(
          n,
          `dna:${nodeFlatEditorial ? 1 : 0}:${themeSig}`,
          () => dnaRenderOps(n.spine, n.pitchMm, n.amplitudeMm, n.rungs, paint(n.strands[0]), paint(n.strands[1]), nodeFlatEditorial),
        );
        const emitted =
          nm && nm.drawProgress < 0.999 ? ops.slice(0, Math.max(1, Math.ceil(ops.length * nm.drawProgress))) : ops;
        emitOps(id, m, emitted, s, nodeHasAffine);
        break;
      }
      case "parametric_protein": {
        const cachedPaths = getProteinProjectionCache(n)?.paths;
        if (cachedPaths && cachedPaths.length > 0) {
          for (const pp of cachedPaths) {
            const parsed = parseSvgPathD(pp.d);
            if (parsed.length === 0) continue;
            out.push({
              op: "path",
              id,
              path: txPath(m, parsed),
              fill: pp.fill ?? null,
              fillOpacity: pp.fillOpacity,
              stroke: pp.stroke ?? null,
              strokePt: pp.stroke && pp.strokeWidthMm ? (pp.strokeWidthMm / PT_TO_MM) * s : 0,
            });
          }
        } else {
          const qKey = n.cameraQuat ? n.cameraQuat.map((v) => v.toFixed(4)).join(",") : "1,0,0,0";
          const ops = getCachedProceduralOps(
            n,
            `protein:${n.renderStyle ?? "cartoon_ribbon"}:${n.colorMode ?? "secondary_structure"}:${qKey}:${n.zoom ?? 1}:${n.widthMm ?? DEFAULT_PROTEIN_SIZE_MM}:${n.heightMm ?? n.widthMm ?? DEFAULT_PROTEIN_SIZE_MM}:${themeSig}`,
            () => buildProteinSchematicOps(n, theme),
          );
          emitOps(id, m, ops, s, nodeHasAffine);
        }
        break;
      }
      case "data_plot": {
        const bundle = buildDataPlotBundle(n, theme);
        out.push({ op: "push", opacity: 1, clip: null, groupId: n.id, groupName: n.title || n.name });
        emitOps(id, m, bundle.ops, s, nodeHasAffine);
        if (bundle.yLabelOp) {
          const yl = bundle.yLabelOp;
          out.push({
            op: "text",
            id,
            at: apply(m, yl.at),
            rotationDeg: rotationOf(m) - 90,
            scale: s,
            fontPt: yl.fontPt,
            align: "center",
            lines: [[{ text: yl.text, bold: false, italic: false, baseline: "normal", ink: yl.ink, math: MATH_RE.test(yl.text) }]],
          });
        }
        if (bundle.rotatedTexts) {
          for (const rt of bundle.rotatedTexts) {
            out.push({
              op: "text",
              id,
              at: apply(m, rt.at),
              rotationDeg: rotationOf(m) + rt.rotationDeg,
              scale: s,
              fontPt: rt.fontPt,
              align: rt.align,
              lines: [[{ text: rt.text, bold: Boolean(rt.bold), italic: Boolean(rt.italic), baseline: "normal", ink: rt.ink, math: MATH_RE.test(rt.text) }]],
            });
          }
        }
        out.push({ op: "pop" });
        break;
      }
      case "microplate": {
        const fill = (w: Well) => (w.fill ? paint(w.fill) : theme.slots[0]);
        const ops = getCachedProceduralOps(
          n,
          `plate:${nodeFlatEditorial ? 1 : 0}:${themeSig}`,
          () =>
            plateRenderOps(n.format, n.widthMm, n.wells.length ? n.wells : [], fill, theme.stroke, {
              colorEncoding: n.colorEncoding,
              colorRamp: n.colorRamp,
              showColorbar: n.showColorbar,
              units: n.units,
              flatEditorial: nodeFlatEditorial,
            }),
        );
        emitOps(id, m, ops, s, nodeHasAffine);
        break;
      }
      case "labware": {
        const lw = labwarePaths(n.kind, n.widthMm, n.heightMm, n.fraction, paint(n.liquid), theme.stroke);
        out.push({ op: "push", opacity: 1, clip: lw.clip.clip.map((p) => apply(m, p)) });
        emitPaths(id, m, lw.clip.paths, s, nodeHasAffine);
        out.push({ op: "pop" });
        emitPaths(id, m, lw.paths, s, nodeHasAffine);
        break;
      }
      case "shape": {
        const localCmds = shapeOrPathLocalCmds(n);
        const worldCmds = txPath(m, localCmds);
        const dash =
          n.dash && n.dash.length > 0
            ? n.dash.map((v) => v * s)
            : n.strokeDash === "dashed"
              ? [Math.max(3, n.strokePt * 4.5) * s, Math.max(2, n.strokePt * 2.8) * s]
              : n.strokeDash === "dotted"
                ? [Math.max(0.4, n.strokePt * 0.7) * s, Math.max(2, n.strokePt * 2.8) * s]
                : undefined;
        const canFill = n.kind !== "line" && n.kind !== "bracket";
        const resolvedFill = canFill
          ? lowerRichFill(n.fill, n.fillGradient, n.fillPattern, { x: 0, y: 0, w: n.widthMm, h: n.heightMm }, m, s, paint, nodeHasAffine)
          : { fill: null, fillPaint: undefined };
        emitExtraStrokes(id, worldCmds, n.extraStrokes, true, s);
        out.push({
          op: "path",
          id,
          path: worldCmds,
          fill: resolvedFill.fill,
          fillPaint: resolvedFill.fillPaint,
          stroke: n.stroke && n.strokePt > 0 ? paint(n.stroke) : null,
          strokePt: n.strokePt * s,
          dash,
          shadow: nodeShadow,
        });
        emitExtraStrokes(id, worldCmds, n.extraStrokes, false, s);
        break;
      }
      case "vector_path": {
        if (n.anchors.length === 0) break;
        const localCmds = shapeOrPathLocalCmds(n);
        const worldCmds = txPath(m, localCmds);
        const strokeHex = n.stroke && n.strokePt > 0 ? paint(n.stroke) : null;
        const effStrokePt = n.strokePt * s;
        const resolvedFill = lowerRichFill(n.fill, n.fillGradient, n.fillPattern, lb ?? { x: 0, y: 0, w: 1, h: 1 }, m, s, paint, nodeHasAffine);
        const cap = n.lineCap ?? "round";
        const join = n.lineJoin ?? "round";
        const hasVariableWidth = Boolean(n.widthProfile && n.widthProfile.length > 0 && strokeHex);
        emitExtraStrokes(id, worldCmds, n.extraStrokes, true, s, cap, join);
        const pathDraw: PathDraw = {
          op: "path",
          id,
          path: worldCmds,
          fill: resolvedFill.fill,
          fillPaint: resolvedFill.fillPaint,
          stroke: hasVariableWidth ? null : strokeHex,
          strokePt: hasVariableWidth ? 0 : effStrokePt,
          strokeCap: cap,
          strokeJoin: join,
          dash: !hasVariableWidth && n.dash && n.dash.length > 0 ? n.dash.map((v) => v * s) : undefined,
          shadow: nodeShadow,
        };
        if (n.fillRule) pathDraw.fillRule = n.fillRule;
        if (pathDraw.fill || pathDraw.fillPaint || (pathDraw.stroke && pathDraw.strokePt > 0)) {
          out.push(pathDraw);
        }
        if (hasVariableWidth && n.widthProfile && strokeHex) {
          const expandedLocal = expandVariableWidthPath(localCmds, n.widthProfile, n.nibAngleDeg);
          if (expandedLocal.length > 0) {
            out.push({
              op: "path",
              id,
              path: txPath(m, expandedLocal),
              fill: strokeHex,
              stroke: null,
              strokePt: 0,
            });
          }
        }
        emitExtraStrokes(id, worldCmds, n.extraStrokes, false, s, cap, join);
        if (!n.closed && strokeHex && n.anchors.length >= 2) {
          const markerScale = Math.max(1.2, effStrokePt * PT_TO_MM * 3.2);
          if (n.markerStart && n.markerStart !== "none") {
            const a0 = n.anchors[0];
            const a1 = n.anchors[1];
            const tip = apply(m, [a0.x, a0.y]);
            const fromLocal: Point =
              a0.outX !== undefined && a0.outY !== undefined && Math.hypot(a0.outX - a0.x, a0.outY - a0.y) > 1e-4
                ? [a0.outX, a0.outY]
                : a1.inX !== undefined && a1.inY !== undefined && Math.hypot(a1.inX - a0.x, a1.inY - a0.y) > 1e-4
                  ? [a1.inX, a1.inY]
                  : [a1.x, a1.y];
            const from = apply(m, fromLocal);
            emitStrokeMarker(out, id, n.markerStart, from, tip, markerScale, strokeHex, effStrokePt);
          }
          if (n.markerEnd && n.markerEnd !== "none") {
            const last = n.anchors[n.anchors.length - 1];
            const prev = n.anchors[n.anchors.length - 2];
            const tip = apply(m, [last.x, last.y]);
            const fromLocal: Point =
              last.inX !== undefined && last.inY !== undefined && Math.hypot(last.inX - last.x, last.inY - last.y) > 1e-4
                ? [last.inX, last.inY]
                : prev.outX !== undefined && prev.outY !== undefined && Math.hypot(prev.outX - last.x, prev.outY - last.y) > 1e-4
                  ? [prev.outX, prev.outY]
                  : [prev.x, prev.y];
            const from = apply(m, fromLocal);
            emitStrokeMarker(out, id, n.markerEnd, from, tip, markerScale, strokeHex, effStrokePt);
          }
        }
        break;
      }
      case "text": {
        const rawLines = n.boxWidthMm ? wrapTextLines(n, n.boxWidthMm) : textLines(n);
        const lines = rawLines.map((line) =>
          line.map((r) => ({ text: r.text, bold: r.bold, italic: r.italic, baseline: r.baseline, ink: paint(r.ink as Paint), math: MATH_RE.test(r.text) })),
        );
        const textDraw: TextDraw = {
          op: "text",
          id,
          at: apply(poseM, [0, 0]),
          rotationDeg: rotationOf(poseM),
          scale: s,
          fontPt: n.fontPt,
          align: n.align,
          lines,
        };
        if (nodeHasAffine && isNonUniformOrSkewed(poseM)) textDraw.matrix = poseM;
        if (n.fontFamily) textDraw.fontFamily = n.fontFamily;
        if (n.lineHeight !== undefined) textDraw.lineHeight = n.lineHeight;
        if (n.letterSpacingEm !== undefined) textDraw.letterSpacingEm = n.letterSpacingEm;
        if (n.haloHex) {
          textDraw.haloHex = n.haloHex;
          textDraw.haloPt = n.haloPt ?? 1.5;
        }
        if (n.outlined) textDraw.outlined = true;
        if (n.pathId) {
          const resolved = resolvePathWorldCmds(n.pathId, scope);
          if (resolved && resolved.cmds.length > 0) {
            textDraw.textPath = { cmds: resolved.cmds, offset: n.pathOffset ?? 0 };
          }
        }
        out.push(textDraw);
        break;
      }
      case "linked_panel": {
        const media = opts.mediaFor(n.sourceId);
        const tl = apply(poseM, [0, 0]);
        const useMatrix = nodeHasAffine && isNonUniformOrSkewed(poseM);
        let clipShapeCmds: Cmd[] | null = null;
        if (n.clipShape === "circle") {
          const r = Math.min(n.widthMm, n.heightMm) * 0.5;
          clipShapeCmds = txPath(poseM, circle(n.widthMm * 0.5, n.heightMm * 0.5, r));
        } else if (n.clipShape === "rounded_rect" && (n.clipRadiusMm ?? 0) > 0) {
          const r = Math.min(n.clipRadiusMm ?? 0, n.widthMm * 0.5, n.heightMm * 0.5);
          clipShapeCmds = txPath(poseM, rect(0, 0, n.widthMm, n.heightMm, r));
        }
        if (clipShapeCmds) {
          out.push({ op: "push", opacity: 1, clip: null, clipCmds: clipShapeCmds });
        }
        if (media) {
          const spriteDraw: SpriteDraw = {
            op: "sprite",
            id,
            key: `media|${media.sha256}`,
            iconId: "",
            media: media.sha256,
            box: useMatrix ? { x: tl[0], y: tl[1], w: n.widthMm, h: n.heightMm } : { x: tl[0], y: tl[1], w: n.widthMm * s, h: n.heightMm * s },
            rotationDeg: rotationOf(poseM),
            flipX: useMatrix ? undefined : n.flipX || undefined,
            flipY: useMatrix ? undefined : n.flipY || undefined,
            recolor: null,
            shadow: nodeShadow,
          };
          if (useMatrix) {
            spriteDraw.matrix = mul(poseM, localFlipMatrix({ x: 0, y: 0, w: n.widthMm, h: n.heightMm }, n.flipX, n.flipY));
          }
          if (n.cropRect) spriteDraw.cropRect = n.cropRect;
          out.push(spriteDraw);
        } else {
          // Missing media: overlay-only placeholder (never exported, FIG-011 reports it).
          const hatch: Cmd[] = [];
          for (let x = -n.heightMm; x < n.widthMm; x += 3) hatch.push(["M", Math.max(0, x), Math.max(0, -x)], ["L", Math.min(n.widthMm, x + n.heightMm), Math.min(n.heightMm, n.widthMm - x)]);
          out.push({ op: "path", id, path: txPath(poseM, rect(0, 0, n.widthMm, n.heightMm)), fill: "#F1F5F9", stroke: "#94A3B8", strokePt: 0.5, ui: true });
          out.push({ op: "path", id, path: txPath(poseM, hatch), fill: null, stroke: "#CBD5E1", strokePt: 0.4, ui: true });
        }
        if (clipShapeCmds) {
          out.push({ op: "pop" });
        }
        if (n.zoomSource) {
          const resolvedSrc = resolveNodeWorldMatrix(n.zoomSource.panelId, scope);
          const srcNode = resolvedSrc?.node;
          if (srcNode && srcNode.type === "linked_panel") {
            const srcFlip = localFlipMatrix({ x: 0, y: 0, w: srcNode.widthMm, h: srcNode.heightMm }, srcNode.flipX, srcNode.flipY);
            const srcM = mul(resolvedSrc.matrix, srcFlip);
            const r = n.zoomSource.rectNorm;
            const sTL = apply(srcM, [r.x * srcNode.widthMm, r.y * srcNode.heightMm]);
            const sTR = apply(srcM, [(r.x + r.w) * srcNode.widthMm, r.y * srcNode.heightMm]);
            const sBR = apply(srcM, [(r.x + r.w) * srcNode.widthMm, (r.y + r.h) * srcNode.heightMm]);
            const sBL = apply(srcM, [r.x * srcNode.widthMm, (r.y + r.h) * srcNode.heightMm]);
            const zStroke = paint(n.zoomSource.stroke ?? "stroke");
            const zStrokePt = (n.zoomSource.strokePt ?? 0.75) * s;
            // Source ROI indicator box
            out.push({
              op: "path",
              id,
              path: polyline([sTL, sTR, sBR, sBL], true),
              fill: null,
              stroke: zStroke,
              strokePt: zStrokePt,
            });
            // Inset loupe border
            const insetBorder = clipShapeCmds ?? txPath(poseM, rect(0, 0, n.widthMm, n.heightMm));
            out.push({
              op: "path",
              id,
              path: insetBorder,
              fill: null,
              stroke: zStroke,
              strokePt: zStrokePt,
            });
            // Optional callout connector lines from source ROI to inset corners (projected onto circle rim when clipShape === "circle")
            if (n.zoomSource.showCalloutLines !== false) {
              const insetPoint = (localCorner: Point): Point => {
                if (n.clipShape === "circle") {
                  const lcx = n.widthMm * 0.5;
                  const lcy = n.heightMm * 0.5;
                  const lr = Math.min(n.widthMm, n.heightMm) * 0.5;
                  const vx = localCorner[0] - lcx;
                  const vy = localCorner[1] - lcy;
                  const vlen = Math.hypot(vx, vy) || 1;
                  return apply(poseM, [lcx + (vx / vlen) * lr, lcy + (vy / vlen) * lr]);
                }
                return apply(poseM, localCorner);
              };
              const dTL = insetPoint([0, 0]);
              const dTR = insetPoint([n.widthMm, 0]);
              const dBR = insetPoint([n.widthMm, n.heightMm]);
              const dBL = insetPoint([0, n.heightMm]);
              const sCx = (sTL[0] + sTR[0] + sBR[0] + sBL[0]) * 0.25;
              const sCy = (sTL[1] + sTR[1] + sBR[1] + sBL[1]) * 0.25;
              const dCx = (dTL[0] + dTR[0] + dBR[0] + dBL[0]) * 0.25;
              const dCy = (dTL[1] + dTR[1] + dBR[1] + dBL[1]) * 0.25;
              const dx = dCx - sCx;
              const dy = dCy - sCy;
              const roiPts: Point[] = [sTL, sTR, sBR, sBL];
              let pairs: [Point, Point][];
              if (dx >= Math.abs(dy)) {
                const rightTwo = [...roiPts].sort((a, b) => b[0] - a[0]).slice(0, 2).sort((a, b) => a[1] - b[1]);
                pairs = [[rightTwo[0], dTL], [rightTwo[1], dBL]];
              } else if (-dx >= Math.abs(dy)) {
                const leftTwo = [...roiPts].sort((a, b) => a[0] - b[0]).slice(0, 2).sort((a, b) => a[1] - b[1]);
                pairs = [[leftTwo[0], dTR], [leftTwo[1], dBR]];
              } else if (dy >= 0) {
                const botTwo = [...roiPts].sort((a, b) => b[1] - a[1]).slice(0, 2).sort((a, b) => a[0] - b[0]);
                pairs = [[botTwo[0], dTL], [botTwo[1], dTR]];
              } else {
                const topTwo = [...roiPts].sort((a, b) => a[1] - b[1]).slice(0, 2).sort((a, b) => a[0] - b[0]);
                pairs = [[topTwo[0], dBL], [topTwo[1], dBR]];
              }
              for (const [p0, p1] of pairs) {
                out.push({
                  op: "path",
                  id,
                  path: polyline([p0, p1]),
                  fill: null,
                  stroke: zStroke,
                  strokePt: zStrokePt,
                });
              }
            }
          }
        }
        break;
      }
      case "group": {
        const gm = mul(poseM, flipM);

        const emitGroupContent = (instGm: Mat, childScope: RenderScope) => {
          // 1. Live symbol expansion (with cycle guard & shared node budget)
          const sym = n.symbolRef ? ownGet(doc.symbols, n.symbolRef) : undefined;
          if (sym && !symbolStack.has(sym.id)) {
            if (expandedNodes >= MAX_EXPANDED_NODES) return;
            const nextStack = new Set(symbolStack);
            nextStack.add(sym.id);
            const symScope: RenderScope = {
              nodes: sym.nodes,
              parents: getSymbolParents(sym),
              instanceMatrix: instGm,
              parentScope: childScope,
            };
            for (const rid of sym.rootIds) {
              drawNode(rid, instGm, visible, symScope, nextStack, nodeHasAffine);
            }
          }
          // 2. Group children (with optional Illustrator-style clipping mask or live V4 booleanOp)
          const clipNode = n.clipChildId ? ownGet(nodeMap, n.clipChildId) : undefined;
          const isClosedBoolShape = (cn: SceneNode | undefined): cn is ShapeNode | VectorPathNode => {
            if (!cn || !cn.visible) return false;
            if (cn.type === "shape") return cn.kind !== "line" && cn.kind !== "bracket";
            if (cn.type === "vector_path") return cn.closed && cn.anchors.length >= 2;
            return false;
          };
          const boolPathChildren = n.booleanOp
            ? n.children.map((cid) => ownGet(nodeMap, cid)).filter(isClosedBoolShape)
            : [];
          if (n.booleanOp && boolPathChildren.length >= 2) {
            const toWorldAnchors = (cn: ShapeNode | VectorPathNode) => {
              const clb = localBoxInScope(doc, cn, nodeMap);
              const cm = mul(instGm, mul(poseMatrix(cn), localFlipMatrix(clb, cn.flipX, cn.flipY)));
              let localAnchors: import("../scene/types").PathAnchor[];
              if (cn.type === "vector_path") {
                localAnchors = cn.anchors;
              } else {
                const w = cn.widthMm;
                const h = cn.heightMm;
                const r = cn.cornerRadiusMm ?? cn.radiusMm;
                switch (cn.kind) {
                  case "rect":
                    localAnchors = r > 0 ? buildRoundedRectPath(w, h, r) : buildRectPath(w, h);
                    break;
                  case "ellipse":
                    localAnchors = buildEllipsePath(w, h);
                    break;
                  case "polygon":
                    localAnchors = buildPolygonPath(cn.sides ?? 6, w, h);
                    break;
                  case "star":
                    localAnchors = buildStarPath(cn.sides ?? 5, cn.innerRadiusRatio ?? 0.45, w, h);
                    break;
                  case "callout":
                    localAnchors = buildCalloutPath(w, h, r > 0 ? r : 2.5);
                    break;
                  default:
                    localAnchors = buildRectPath(w, h);
                    break;
                }
              }
              return localAnchors.map((a) => {
                const [x, y] = apply(cm, [a.x, a.y]);
                const outA: import("../scene/types").PathAnchor = { x, y };
                if (a.inX !== undefined && a.inY !== undefined) {
                  const [ix, iy] = apply(cm, [a.inX, a.inY]);
                  outA.inX = ix;
                  outA.inY = iy;
                }
                if (a.outX !== undefined && a.outY !== undefined) {
                  const [ox, oy] = apply(cm, [a.outX, a.outY]);
                  outA.outX = ox;
                  outA.outY = oy;
                }
                if (a.smooth !== undefined) outA.smooth = a.smooth;
                return outA;
              });
            };
            const primaryNode = boolPathChildren[0];
            const primaryScale = strokeScaleOf(mul(instGm, poseMatrix(primaryNode)));
            let contours: import("../scene/types").PathAnchor[][] = [toWorldAnchors(primaryNode)];
            for (let bi = 1; bi < boolPathChildren.length; bi++) {
              const rhs = toWorldAnchors(boolPathChildren[bi]);
              const nextContours: import("../scene/types").PathAnchor[][] = [];
              if (contours.length === 0) {
                if (n.booleanOp === "unite" || n.booleanOp === "exclude") nextContours.push(rhs);
              } else {
                for (const lhs of contours) {
                  const res = booleanPathsMulti(lhs, rhs, n.booleanOp);
                  nextContours.push(...res);
                }
              }
              contours = nextContours;
            }
            const combinedCmds: Cmd[] = contours.flatMap((ring) => anchorsToPathCmds(ring, true));
            if (combinedCmds.length > 0) {
              const pFill = primaryNode.fill ? paint(primaryNode.fill) : null;
              const pStroke = primaryNode.stroke && primaryNode.strokePt > 0 ? paint(primaryNode.stroke) : null;
              out.push({
                op: "path",
                id,
                path: combinedCmds,
                fill: pFill,
                fillRule: n.booleanOp === "exclude" || contours.length > 1 ? "evenodd" : "nonzero",
                stroke: pStroke,
                strokePt: pStroke ? primaryNode.strokePt * primaryScale : 0,
              });
            }
            // Render any non-path children (e.g. text labels, icons, connectors, nested groups) without dropping them
            const boolIdSet = new Set(boolPathChildren.map((cn) => cn.id));
            for (const cid of n.children) {
              if (!boolIdSet.has(cid)) {
                drawNode(cid, instGm, visible, childScope, symbolStack, nodeHasAffine);
              }
            }
          } else if (n.clipChildId && clipNode && (clipNode.type === "shape" || clipNode.type === "vector_path")) {
            const clb = localBoxInScope(doc, clipNode, nodeMap);
            const cm = mul(instGm, mul(poseMatrix(clipNode), localFlipMatrix(clb, clipNode.flipX, clipNode.flipY)));
            const clipCmds = txPath(cm, shapeOrPathLocalCmds(clipNode));
            const clipRule = clipNode.type === "vector_path" ? clipNode.fillRule : undefined;
            out.push({ op: "push", opacity: 1, clip: null, clipCmds, clipRule });
            for (const c of n.children) {
              if (c !== n.clipChildId) drawNode(c, instGm, visible, childScope, symbolStack, nodeHasAffine);
            }
            out.push({ op: "pop" });
            emitClipNodeStrokeOnly(clipNode, instGm, nodeMap);
          } else {
            n.children.forEach((c) => drawNode(c, instGm, visible, childScope, symbolStack, nodeHasAffine));
          }
        };

        const emitWithRepeat = (baseGm: Mat) => {
          if (!n.repeat) {
            emitGroupContent(baseGm, scope);
            return;
          }
          const runRepeatInstance = (instGm: Mat): boolean => {
            if (expandedNodes >= MAX_EXPANDED_NODES) return false;
            const iterScope: RenderScope = {
              nodes: scope.nodes,
              parents: scope.parents,
              instanceMatrix: instGm,
              rootGroupId: n.id,
              parentScope: scope,
            };
            emitGroupContent(instGm, iterScope);
            return true;
          };
          if (n.repeat.kind === "radial") {
            const count = n.repeat.count;
            const radius = n.repeat.radiusMm;
            const startDeg = n.repeat.startAngleDeg ?? 0;
            const rotateItems = n.repeat.rotateItems ?? true;
            for (let i = 0; i < count; i++) {
              const angleDeg = startDeg + (360 * i) / count;
              const rad = (angleDeg * Math.PI) / 180;
              const tx = Math.cos(rad) * radius;
              const ty = Math.sin(rad) * radius;
              const itemM = poseMatrix({ originMm: [tx, ty], rotationDeg: rotateItems ? angleDeg : 0, scale: 1 });
              if (!runRepeatInstance(mul(baseGm, itemM))) break;
            }
          } else if (n.repeat.kind === "grid") {
            const { rows, cols, gapXMm, gapYMm } = n.repeat;
            outerGrid: for (let r = 0; r < rows; r++) {
              for (let c = 0; c < cols; c++) {
                if (!runRepeatInstance(mul(baseGm, [1, 0, 0, 1, c * gapXMm, r * gapYMm]))) break outerGrid;
              }
            }
          } else if (n.repeat.kind === "path") {
            const resolved = resolvePathWorldCmds(n.repeat.pathId, scope);
            if (!resolved || resolved.cmds.length === 0) {
              runRepeatInstance(baseGm);
              return;
            }
            const sample = sampleCmdsArcLength(resolved.cmds);
            const count = n.repeat.count;
            const alignTangent = n.repeat.alignTangent ?? true;
            const parentScale = strokeScaleOf(parent);
            for (let i = 0; i < count; i++) {
              const t = resolved.closed ? i / count : count > 1 ? i / (count - 1) : 0.5;
              const pt = sampleAtDistance(sample, t * sample.length);
              const instM: Mat = alignTangent
                ? mul(
                    poseMatrix({
                      originMm: pt.point,
                      rotationDeg: pt.angleDeg,
                      scale: n.scale * parentScale,
                      scaleX: n.scaleX,
                      scaleY: n.scaleY,
                      skewXDeg: n.skewXDeg,
                      skewYDeg: n.skewYDeg,
                    }),
                    flipM,
                  )
                : [baseGm[0], baseGm[1], baseGm[2], baseGm[3], pt.point[0], pt.point[1]];
              if (!runRepeatInstance(instM)) break;
            }
          }
        };

        if (n.panel) {
          const f = n.panel.frame;
          out.push({ op: "push", opacity: 1, clip: null, groupId: n.id, groupName: `Panel ${n.panel.letter}`, isLayer: true });
          out.push({ op: "push", opacity: 1, clip: [[f.x, f.y], [f.x + f.w, f.y], [f.x + f.w, f.y + f.h], [f.x, f.y + f.h]].map((p) => apply(poseM, p as Point)) });
          emitWithRepeat(gm);
          out.push({ op: "pop" });
          const at = apply(poseM, [f.x + n.panel.offsetMm[0], f.y + n.panel.offsetMm[1]]);
          const labelDim = nm ? nm.labelDimFactor : 1;
          if (labelDim < 0.999) out.push({ op: "push", opacity: labelDim, clip: null });
          out.push({ op: "text", id, at, rotationDeg: rotationOf(poseM), scale: s, fontPt: n.panel.labelPt, align: "left", lines: [[{ text: n.panel.letter, bold: true, italic: false, baseline: "normal", ink: theme.stroke === "#E2E8F0" ? "#E2E8F0" : "#000000", math: false }]] });
          if (labelDim < 0.999) out.push({ op: "pop" });
          out.push({ op: "pop" });
        } else {
          out.push({ op: "push", opacity: 1, clip: null, groupId: n.id, groupName: n.name, booleanOp: n.booleanOp });
          emitWithRepeat(gm);
          out.push({ op: "pop" });
        }
        break;
      }
      case "connector": {
        const pa = resolvePortPointInScope(n.from.nodeId, n.from.port, scope);
        const pb = resolvePortPointInScope(n.to.nodeId, n.to.port, scope);
        if (pa && pb) {
          const fromNode = resolveNodeWorldMatrix(n.from.nodeId, scope)?.node;
          const toNode = resolveNodeWorldMatrix(n.to.nodeId, scope)?.node;
          const raw = routeConnectorBetween(doc, n, pa, pb, pm);
          const a = fromNode?.type === "text" ? toward(raw.a, raw.tangentFrom, TEXT_STANDOFF_MM) : raw.a;
          const b = toNode?.type === "text" ? toward(raw.b, raw.tangentTo, TEXT_STANDOFF_MM) : raw.b;
          const geo = a === raw.a && b === raw.b ? raw : routeConnectorBetween(doc, n, a, b, pm);
          drawConnectorWithGeo(doc, n, geo, pm, paint, out, motion, nm);
        }
        break;
      }
      case "scale_bar": {
        const resolvedPanel = resolveNodeWorldMatrix(n.panelId, scope);
        const panel = resolvedPanel?.node;
        const src = panel?.type === "linked_panel" ? ownGet(doc.provenance, panel.sourceId) : undefined;
        const media = src?.history[src.history.length - 1]?.media;
        if (!panel || panel.type !== "linked_panel" || !media?.umPerPx || !media.nativePx) break;
        const pmx = resolvedPanel.matrix;
        const wLocal = (n.lengthUm / media.umPerPx) * (panel.widthMm / media.nativePx[0]);
        const ink = paint(n.ink);
        const [ix, iy] = n.insetMm;
        const x0 = n.corner.endsWith("l") ? ix : panel.widthMm - ix - wLocal;
        const y0 = n.corner.startsWith("t") ? iy + n.fontPt * PT_TO_MM * 1.4 : panel.heightMm - iy;
        out.push({ op: "path", id, path: txPath(pmx, polyline([[x0, y0], [x0 + wLocal, y0]])), fill: null, stroke: ink, strokePt: n.strokePt * scaleOf(pmx) });
        const label = formatLength(n.lengthUm, n.unit);
        out.push({ op: "text", id, at: apply(pmx, [x0 + wLocal / 2, y0 - n.strokePt * PT_TO_MM - 0.6]), rotationDeg: rotationOf(pmx), scale: scaleOf(pmx), fontPt: n.fontPt, align: "center", lines: [[{ text: label, bold: true, italic: false, baseline: "normal", ink, math: false }]] });
        break;
      }
    }
    if (hasPose(n) && lb && lb.w > 0 && lb.h > 0 && n.editorialShader === "rim_bevel") {
      const shR =
        n.type === "shape"
          ? n.kind === "ellipse"
            ? Math.min(n.widthMm, n.heightMm) / 2
            : (n.cornerRadiusMm ?? n.radiusMm)
          : n.type === "linked_panel"
            ? n.clipShape === "circle"
              ? Math.min(n.widthMm, n.heightMm) / 2
              : (n.clipRadiusMm ?? 0)
            : 0;
      const bevel = buildRimBevelPaths(lb, shR, 135);
      out.push({ op: "push", opacity: 1, clip: null, clipCmds: txPath(m, bevel.clipCmds) });
      out.push({ op: "path", id, path: txPath(m, bevel.highlightCmds), fill: "#FFFFFF", fillOpacity: 0.38, fillRule: "evenodd", stroke: null, strokePt: 0, dataShader: "directional-rim-bevel" });
      out.push({ op: "path", id, path: txPath(m, bevel.shadowCmds), fill: "#1E293B", fillOpacity: 0.16, fillRule: "evenodd", stroke: null, strokePt: 0, dataShader: "directional-rim-bevel" });
      out.push({ op: "pop" });
    } else if (hasPose(n) && lb && lb.w > 0 && lb.h > 0 && n.editorialShader === "stipple") {
      const shR = n.type === "shape" ? (n.cornerRadiusMm ?? n.radiusMm) : 0;
      const stippleCmds = buildStipplePathCmds(lb, id.split("").reduce((acc, ch) => acc * 31 + ch.charCodeAt(0), 7));
      if (stippleCmds.length > 0) {
        out.push({ op: "push", opacity: 1, clip: null, clipCmds: txPath(m, rect(lb.x, lb.y, lb.w, lb.h, shR)) });
        out.push({ op: "path", id, path: txPath(m, stippleCmds), fill: theme.stroke, fillOpacity: 0.28, stroke: null, strokePt: 0, dataShader: "blue-noise-stipple" });
        out.push({ op: "pop" });
      }
    }
    if (activeClipRect || needsRevealClip) out.push({ op: "pop" });
    if (needsPush) out.push({ op: "pop" });
  };

  for (const layer of doc.layers) {
    if (!layer.visible) continue;
    out.push({ op: "push", opacity: 1, clip: null, groupId: `layer-${layer.id}`, groupName: layer.name, isLayer: true });
    for (const r of layer.roots) drawNode(r, IDENTITY, true, rootScope, EMPTY_SYM_STACK, false);
    out.push({ op: "pop" });
  }
  return out;
}

export function formatLength(lengthUm: number, unit: "nm" | "µm" | "mm"): string {
  const v = unit === "nm" ? lengthUm * 1000 : unit === "mm" ? lengthUm / 1000 : lengthUm;
  return `${Number(v.toFixed(3))} ${unit}`;
}

const TEXT_STANDOFF_MM = 0.8;

function norm(p: Point): Point {
  const l = Math.hypot(p[0], p[1]) || 1;
  return [p[0] / l, p[1] / l];
}

function toward(p: Point, q: Point, d: number): Point {
  const [ux, uy] = norm([q[0] - p[0], q[1] - p[1]]);
  return [p[0] + ux * d, p[1] + uy * d];
}

function evalPathPoint(cmds: Cmd[], frac: number): { p: Point; tangent: Point } {
  // Sample path into polyline segments and find point at `frac` of total arc length
  const pts: Point[] = [];
  let cur: Point = [0, 0];
  for (const c of cmds) {
    if (c[0] === "M") {
      cur = [c[1], c[2]];
      pts.push(cur);
    } else if (c[0] === "L") {
      cur = [c[1], c[2]];
      pts.push(cur);
    } else if (c[0] === "C") {
      const p0 = cur, c1: Point = [c[1], c[2]], c2: Point = [c[3], c[4]], p3: Point = [c[5], c[6]];
      for (let i = 1; i <= 32; i++) {
        const t = i / 32, u = 1 - t;
        pts.push([
          u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
          u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
        ]);
      }
      cur = p3;
    }
  }
  if (pts.length < 2) return { p: pts[0] ?? [0, 0], tangent: [1, 0] };
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const total = cum[cum.length - 1] || 1;
  const target = Math.max(0, Math.min(total, frac * total));
  let lo = 0, hi = cum.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (cum[mid] < target) lo = mid;
    else hi = mid;
  }
  const seg = cum[hi] - cum[lo] || 1;
  const f = (target - cum[lo]) / seg;
  const a = pts[lo], b = pts[hi];
  return { p: [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f], tangent: norm([b[0] - a[0], b[1] - a[1]]) };
}

/**
 * Generalized De Casteljau / arc-length path slicer returning sub-path over fraction [f0, f1].
 * Supports single cubic segments with exact De Casteljau subdivision and arbitrary polylines.
 */
export function slicePathByFraction(
  cmds: Cmd[],
  f0Raw: number,
  f1Raw: number,
): { cmds: Cmd[]; startPoint: Point; endPoint: Point; beforeEndPoint: Point; totalLenMm: number } {
  const safe0 = Number.isFinite(f0Raw) ? f0Raw : 0;
  const safe1 = Number.isFinite(f1Raw) ? f1Raw : 0;
  const f0 = Math.max(0, Math.min(1, safe0));
  const f1 = Math.max(f0, Math.min(1, safe1));
  const lerpPt = (a: Point, b: Point, t: number): Point => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
  const splitCubic = (a: Point, b: Point, c: Point, d: Point, t: number) => {
    const ab = lerpPt(a, b, t), bc = lerpPt(b, c, t), cd = lerpPt(c, d, t);
    const abc = lerpPt(ab, bc, t), bcd = lerpPt(bc, cd, t);
    const abcd = lerpPt(abc, bcd, t);
    return { left: [a, ab, abc, abcd] as const, right: [abcd, bcd, cd, d] as const };
  };

  // Single cubic segment: exact De Casteljau subdivision by arc-length fraction
  if (cmds.length === 2 && cmds[0][0] === "M" && cmds[1][0] === "C") {
    const p0: Point = [cmds[0][1], cmds[0][2]];
    const c1: Point = [cmds[1][1], cmds[1][2]];
    const c2: Point = [cmds[1][3], cmds[1][4]];
    const p3: Point = [cmds[1][5], cmds[1][6]];
    const steps = 48;
    const cum: number[] = [0];
    let prev = p0;
    for (let i = 1; i <= steps; i++) {
      const t = i / steps, u = 1 - t;
      const q: Point = [
        u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
        u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
      ];
      cum.push(cum[i - 1] + Math.hypot(q[0] - prev[0], q[1] - prev[1]));
      prev = q;
    }
    const totalLenMm = cum[steps];
    if (totalLenMm <= 1e-6 || f1 - f0 <= 1e-6) {
      return { cmds: [], startPoint: p0, endPoint: p0, beforeEndPoint: p0, totalLenMm };
    }
    if (f0 <= 1e-6 && f1 >= 1 - 1e-6) {
      return { cmds, startPoint: p0, endPoint: p3, beforeEndPoint: c2, totalLenMm };
    }
    const tAt = (dist: number): number => {
      let lo = 0, hi = steps;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (cum[mid] < dist) lo = mid;
        else hi = mid;
      }
      const span = cum[hi] - cum[lo] || 1;
      return (lo + (dist - cum[lo]) / span) / steps;
    };
    const t0 = f0 <= 0 ? 0 : tAt(f0 * totalLenMm);
    const t1 = f1 >= 1 ? 1 : tAt(f1 * totalLenMm);
    if (t1 <= t0 + 1e-9) {
      return { cmds: [], startPoint: p0, endPoint: p0, beforeEndPoint: p0, totalLenMm };
    }
    let [q0, q1, q2, q3] = [p0, c1, c2, p3];
    if (t1 < 1) {
      const s = splitCubic(q0, q1, q2, q3, t1);
      [q0, q1, q2, q3] = [s.left[0], s.left[1], s.left[2], s.left[3]];
    }
    if (t0 > 0) {
      const s = splitCubic(q0, q1, q2, q3, t0 / t1);
      [q0, q1, q2, q3] = [s.right[0], s.right[1], s.right[2], s.right[3]];
    }
    return {
      cmds: [["M", q0[0], q0[1]], ["C", q1[0], q1[1], q2[0], q2[1], q3[0], q3[1]]],
      startPoint: q0,
      endPoint: q3,
      beforeEndPoint: Math.hypot(q3[0] - q2[0], q3[1] - q2[1]) > 1e-4 ? q2 : q0,
      totalLenMm,
    };
  }

  // Polyline / general multi-command fallback
  const pts: Point[] = [];
  let cur: Point = [0, 0];
  for (const c of cmds) {
    if (c[0] === "M" || c[0] === "L") {
      cur = [c[1], c[2]];
      pts.push(cur);
    } else if (c[0] === "C") {
      const p0 = cur, c1: Point = [c[1], c[2]], c2: Point = [c[3], c[4]], p3: Point = [c[5], c[6]];
      for (let i = 1; i <= 24; i++) {
        const t = i / 24, u = 1 - t;
        pts.push([
          u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
          u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
        ]);
      }
      cur = p3;
    }
  }
  if (pts.length < 2) {
    const p = pts[0] ?? ([0, 0] as Point);
    return { cmds: [], startPoint: p, endPoint: p, beforeEndPoint: p, totalLenMm: 0 };
  }
  const cum: number[] = [0];
  for (let i = 1; i < pts.length; i++) {
    cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  }
  const totalLenMm = cum[cum.length - 1];
  if (totalLenMm <= 1e-6 || f1 - f0 <= 1e-6) {
    return { cmds: [], startPoint: pts[0], endPoint: pts[0], beforeEndPoint: pts[0], totalLenMm };
  }
  const d0 = f0 * totalLenMm;
  const d1 = f1 * totalLenMm;
  const sliced: Point[] = [];
  const sampleAt = (d: number): Point => {
    let lo = 0, hi = cum.length - 1;
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1;
      if (cum[mid] < d) lo = mid;
      else hi = mid;
    }
    const span = cum[hi] - cum[lo] || 1;
    return lerpPt(pts[lo], pts[hi], (d - cum[lo]) / span);
  };
  sliced.push(sampleAt(d0));
  for (let i = 1; i < pts.length - 1; i++) {
    if (cum[i] > d0 + 1e-6 && cum[i] < d1 - 1e-6) sliced.push(pts[i]);
  }
  sliced.push(sampleAt(d1));
  return {
    cmds: polyline(sliced),
    startPoint: sliced[0],
    endPoint: sliced[sliced.length - 1],
    beforeEndPoint: sliced[sliced.length - 2] ?? sliced[0],
    totalLenMm,
  };
}

function scaleAround(anchor: Point, scale: number): Mat {
  return [scale, 0, 0, scale, anchor[0] * (1 - scale), anchor[1] * (1 - scale)];
}

/** Exact De Casteljau trim of a single cubic or polyline shaft so caps never protrude past arrowheads/hollow tips. */
function trimPathEnds(cmds: Cmd[], trimStartMm: number, trimEndMm: number): Cmd[] {
  if (trimStartMm <= 0 && trimEndMm <= 0) return cmds;
  // Single cubic segment: use exact De Casteljau subdivision
  if (cmds.length === 2 && cmds[0][0] === "M" && cmds[1][0] === "C") {
    const p0: Point = [cmds[0][1], cmds[0][2]];
    const c1: Point = [cmds[1][1], cmds[1][2]];
    const c2: Point = [cmds[1][3], cmds[1][4]];
    const p3: Point = [cmds[1][5], cmds[1][6]];
    const steps = 40;
    const cum: number[] = [0];
    let prev = p0;
    for (let i = 1; i <= steps; i++) {
      const t = i / steps, u = 1 - t;
      const q: Point = [
        u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
        u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
      ];
      cum.push(cum[i - 1] + Math.hypot(q[0] - prev[0], q[1] - prev[1]));
      prev = q;
    }
    const L = cum[steps];
    if (L <= trimStartMm + trimEndMm + 0.2) return cmds;
    const tAt = (dist: number): number => {
      let lo = 0, hi = steps;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (cum[mid] < dist) lo = mid;
        else hi = mid;
      }
      const span = cum[hi] - cum[lo] || 1;
      return (lo + (dist - cum[lo]) / span) / steps;
    };
    const lerp = (a: Point, b: Point, t: number): Point => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
    const splitCubic = (a: Point, b: Point, c: Point, d: Point, t: number) => {
      const ab = lerp(a, b, t), bc = lerp(b, c, t), cd = lerp(c, d, t);
      const abc = lerp(ab, bc, t), bcd = lerp(bc, cd, t);
      const abcd = lerp(abc, bcd, t);
      return { left: [a, ab, abc, abcd] as const, right: [abcd, bcd, cd, d] as const };
    };
    const t0 = trimStartMm > 0 ? tAt(trimStartMm) : 0;
    const t1 = trimEndMm > 0 ? tAt(L - trimEndMm) : 1;
    let [q0, q1, q2, q3] = [p0, c1, c2, p3];
    if (t1 < 1) {
      const s = splitCubic(q0, q1, q2, q3, t1);
      [q0, q1, q2, q3] = [s.left[0], s.left[1], s.left[2], s.left[3]];
    }
    if (t0 > 0 && t1 > t0) {
      const s = splitCubic(q0, q1, q2, q3, t0 / t1);
      [q0, q1, q2, q3] = [s.right[0], s.right[1], s.right[2], s.right[3]];
    }
    return [["M", q0[0], q0[1]], ["C", q1[0], q1[1], q2[0], q2[1], q3[0], q3[1]]];
  }
  // Polyline segments
  const pts: Point[] = [];
  for (const c of cmds) if (c[0] === "M" || c[0] === "L") pts.push([c[1], c[2]]);
  if (pts.length < 2) return cmds;
  const out = pts.map((p) => [...p] as Point);
  if (trimEndMm > 0) {
    const a = out[out.length - 2], b = out[out.length - 1];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len > trimEndMm + 0.15) out[out.length - 1] = toward(b, a, trimEndMm);
  }
  if (trimStartMm > 0) {
    const a = out[0], b = out[1];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (len > trimStartMm + 0.15) out[0] = toward(a, b, trimStartMm);
  }
  return polyline(out);
}

function drawConnectorWithGeo(
  doc: FigSmithDocV1,
  c: ConnectorNode,
  geo: { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point },
  pm: ParentMap,
  paint: (p: Paint) => Hex,
  out: LocalDraw[],
  motion: EvaluatedFrame | null = null,
  nm: NodeMotionState | null = null,
) {
  const ink = paint(c.stroke);
  // Publication 2.2 × 1.5 mm tip scale (scales gently when strokePt > 0.85)
  const tipLen = Math.max(2.1, Math.min(3.2, 2.2 * Math.max(1, c.strokePt / 0.75)));
  const tipWid = tipLen * (1.5 / 2.2);
  const { a, b } = geo;
  const beforeB = lastBefore(geo.path, b);
  const afterA = firstAfter(geo.path, a);

  let trimStart = 0;
  let trimEnd = 0;
  switch (c.kind) {
    case "activation":
    case "transport":
      trimEnd = tipLen * 0.68;
      break;
    case "bidirectional":
      trimStart = tipLen * 0.68;
      trimEnd = tipLen * 0.68;
      break;
    case "inhibition":
      trimEnd = Math.max(0.25, c.strokePt * PT_TO_MM * 0.9);
      break;
    case "catalysis":
      trimEnd = tipLen * 0.78;
      break;
    case "binding":
    case "modulation":
      trimEnd = tipLen * 0.96;
      break;
    case "stimulation":
    case "necessary_stimulation":
      trimEnd = tipLen * 0.98;
      break;
  }

  const shaft = trimPathEnds(geo.path, trimStart, trimEnd);
  const transportDash =
    c.kind === "transport"
      ? [Math.max(2.8, c.strokePt * 4.2), Math.max(2.0, c.strokePt * 3.0)]
      : undefined;
  const transportDashOffset =
    motion && c.kind === "transport" ? -(motion.tSec * 12) : undefined;

  const drawProgress = nm ? nm.drawProgress : 1;
  const tipScale = nm ? nm.tipScale : 1;

  if (nm && drawProgress < 0.999) {
    const drawn = slicePathByFraction(shaft, 0, drawProgress);
    if (nm.drawMode === "dashed-to-solid" && drawProgress < 0.98 && nm.dashMorph < 0.99) {
      const guide = slicePathByFraction(shaft, drawProgress, Math.min(1, drawProgress + 0.24));
      if (guide.cmds.length > 0) {
        out.push({
          op: "path",
          id: c.id,
          path: guide.cmds,
          fill: null,
          stroke: ink,
          strokePt: c.strokePt,
          strokeOpacity: 0.35 * (1 - nm.dashMorph),
          dash: [2.4, 1.8],
        });
      }
    }
    if (drawn.cmds.length > 0) {
      const morphDash =
        transportDash ??
        (nm.drawMode === "dashed-to-solid" && nm.dashMorph < 0.99
          ? [3.0 + 18 * nm.dashMorph, Math.max(0.05, 2.2 * (1 - nm.dashMorph))]
          : undefined);
      out.push({
        op: "path",
        id: c.id,
        path: drawn.cmds,
        fill: null,
        stroke: ink,
        strokePt: c.strokePt,
        dash: morphDash,
        dashOffset: transportDashOffset,
      });
      // Subtle glowing signal bead at the advancing tip
      if (drawProgress > 0.04 && drawProgress < 0.96) {
        const beadR = Math.max(1.15, c.strokePt * PT_TO_MM * 2.8);
        const [bx, by] = drawn.endPoint;
        out.push({
          op: "path",
          id: c.id,
          path: circle(bx, by, beadR),
          fill: null,
          fillPaint: {
            kind: "radial",
            cx: bx,
            cy: by,
            r: beadR,
            stops: [
              { offset: 0, color: "#DE7454", opacity: 0.95 },
              { offset: 0.45, color: "#38BDF8", opacity: 0.55 },
              { offset: 1, color: "#38BDF8", opacity: 0 },
            ],
          },
          stroke: null,
          strokePt: 0,
        });
      }
    }
  } else {
    out.push({
      op: "path",
      id: c.id,
      path: shaft,
      fill: null,
      stroke: ink,
      strokePt: c.strokePt,
      dash: transportDash,
      dashOffset: transportDashOffset,
    });
  }

  const txTipB = (cmds: Cmd[]): Cmd[] =>
    Math.abs(tipScale - 1) > 1e-4 ? txPath(scaleAround(b, tipScale), cmds) : cmds;
  const txTipA = (cmds: Cmd[]): Cmd[] =>
    Math.abs(tipScale - 1) > 1e-4 ? txPath(scaleAround(a, tipScale), cmds) : cmds;

  if (tipScale > 0.02) {
    switch (c.kind) {
      case "activation":
      case "transport":
        out.push({ op: "path", id: c.id, path: txTipB(arrowHead(b, beforeB, tipLen, tipWid)), fill: ink, stroke: null, strokePt: 0 });
        break;
      case "inhibition":
        out.push({ op: "path", id: c.id, path: txTipB(barHead(b, beforeB, tipLen)), fill: null, stroke: ink, strokePt: Math.max(c.strokePt * 1.45, 0.95) });
        break;
      case "catalysis": {
        const r = tipLen * 0.39;
        const center = toward(b, beforeB, r);
        out.push({ op: "path", id: c.id, path: txTipB(circle(center[0], center[1], r)), fill: "#FFFFFF", stroke: ink, strokePt: Math.max(c.strokePt, 0.6) });
        break;
      }
      case "binding":
        out.push({ op: "path", id: c.id, path: txTipB(diamondHead(b, beforeB, tipLen, tipWid)), fill: ink, stroke: null, strokePt: 0 });
        break;
      case "bidirectional":
        out.push({ op: "path", id: c.id, path: txTipB(arrowHead(b, beforeB, tipLen, tipWid)), fill: ink, stroke: null, strokePt: 0 });
        out.push({ op: "path", id: c.id, path: txTipA(arrowHead(a, afterA, tipLen, tipWid)), fill: ink, stroke: null, strokePt: 0 });
        break;
      case "stimulation":
        out.push({ op: "path", id: c.id, path: txTipB(openTriangleHead(b, beforeB, tipLen, tipWid)), fill: "#FFFFFF", stroke: ink, strokePt: Math.max(c.strokePt, 0.6) });
        break;
      case "modulation":
        out.push({ op: "path", id: c.id, path: txTipB(diamondHead(b, beforeB, tipLen, tipWid)), fill: "#FFFFFF", stroke: ink, strokePt: Math.max(c.strokePt, 0.6) });
        break;
      case "necessary_stimulation":
        out.push({ op: "path", id: c.id, path: txTipB(necessaryBarHead(b, beforeB, tipLen, tipWid * 1.25, 0.65)), fill: null, stroke: ink, strokePt: Math.max(c.strokePt * 1.25, 0.75) });
        out.push({ op: "path", id: c.id, path: txTipB(openTriangleHead(b, beforeB, tipLen, tipWid)), fill: "#FFFFFF", stroke: ink, strokePt: Math.max(c.strokePt, 0.6) });
        break;
    }
  }

  // Midpoint badge pill (+P, -P, Ub, Ac, etc.) with 1 mm horizontal padding & 0.5 mm white halo
  if (c.badge && c.badge.trim().length > 0 && drawProgress >= 0.5) {
    const label = c.badge.trim();
    const badgePt = 6.0;
    const textW = measureText(label, badgePt, true, false);
    const pw = Math.max(4.4, textW + 2.0); // 1 mm horizontal padding each side
    const ph = 3.5;
    const halo = 0.5;

    // Slide slightly along curve if midpoint collides with an existing text node
    const textBoxes: Box[] = [];
    for (const node of Object.values(doc.nodes)) {
      if (node.type === "text" && node.visible) {
        const tb = worldBounds(doc, node.id, pm);
        if (tb) textBoxes.push(tb);
      }
    }
    const candidates = [0.5, 0.4, 0.6, 0.34, 0.66];
    let bestPt = evalPathPoint(geo.path, 0.5).p;
    for (const frac of candidates) {
      const pt = evalPathPoint(geo.path, frac).p;
      const box: Box = { x: pt[0] - pw / 2 - halo, y: pt[1] - ph / 2 - halo, w: pw + 2 * halo, h: ph + 2 * halo };
      if (!textBoxes.some((tb) => intersects(box, tb))) {
        bestPt = pt;
        break;
      }
    }

    const isPhospho = /^[+-]P$/i.test(label);
    const pillFill = isPhospho ? "#FEF2F2" : "#F1F5F9";
    const pillStroke = isPhospho ? "#B91C1C" : ink;
    const pillInk = isPhospho ? "#991B1B" : "#1E293B";

    // 0.5 mm white halo behind pill
    out.push({
      op: "path",
      id: c.id,
      path: rect(bestPt[0] - pw / 2 - halo, bestPt[1] - ph / 2 - halo, pw + 2 * halo, ph + 2 * halo, (ph + 2 * halo) / 2),
      fill: doc.artboard.backgroundHex,
      stroke: null,
      strokePt: 0,
    });
    // Crisp pill capsule
    out.push({
      op: "path",
      id: c.id,
      path: rect(bestPt[0] - pw / 2, bestPt[1] - ph / 2, pw, ph, ph / 2),
      fill: pillFill,
      stroke: pillStroke,
      strokePt: 0.55,
    });
    // Centered badge text
    out.push({
      op: "text",
      id: c.id,
      at: [bestPt[0], bestPt[1] + badgePt * PT_TO_MM * 0.34],
      rotationDeg: 0,
      scale: 1,
      fontPt: badgePt,
      align: "center",
      lines: [[{ text: label, bold: true, italic: false, baseline: "normal", ink: pillInk, math: MATH_RE.test(label) }]],
    });
  }
}

function lastBefore(path: Cmd[], b: Point): Point {
  for (let i = path.length - 1; i >= 0; i--) {
    const cmd = path[i];
    if (cmd[0] === "Z") continue;
    if (cmd[0] === "C") {
      const c2: Point = [cmd[3], cmd[4]];
      if (Math.hypot(b[0] - c2[0], b[1] - c2[1]) > 1e-4) return c2;
      const c1: Point = [cmd[1], cmd[2]];
      if (Math.hypot(b[0] - c1[0], b[1] - c1[1]) > 1e-4) return c1;
    } else {
      const p: Point = [cmd[1], cmd[2]];
      if (Math.hypot(b[0] - p[0], b[1] - p[1]) > 1e-4) return p;
    }
  }
  return [b[0] - 1, b[1]];
}

function firstAfter(path: Cmd[], a: Point): Point {
  for (let i = 1; i < path.length; i++) {
    const cmd = path[i];
    if (cmd[0] === "Z") continue;
    if (cmd[0] === "C") {
      const c1: Point = [cmd[1], cmd[2]];
      if (Math.hypot(c1[0] - a[0], c1[1] - a[1]) > 1e-4) return c1;
      const c2: Point = [cmd[3], cmd[4]];
      if (Math.hypot(c2[0] - a[0], c2[1] - a[1]) > 1e-4) return c2;
      const p3: Point = [cmd[5], cmd[6]];
      if (Math.hypot(p3[0] - a[0], p3[1] - a[1]) > 1e-4) return p3;
    } else {
      const p: Point = [cmd[1], cmd[2]];
      if (Math.hypot(p[0] - a[0], p[1] - a[1]) > 1e-4) return p;
    }
  }
  return [a[0] + 1, a[1]];
}

function emitStrokeMarker(
  out: LocalDraw[],
  id: Id,
  marker: StrokeMarker,
  from: Point,
  tip: Point,
  sizeMm: number,
  color: Hex,
  strokePt: number,
): void {
  if (marker === "none") return;
  const dx = tip[0] - from[0];
  const dy = tip[1] - from[1];
  const len = Math.hypot(dx, dy);
  const safeFrom: Point = len > 1e-4 ? from : [tip[0] - 1, tip[1]];
  if (marker === "arrow") {
    out.push({
      op: "path",
      id,
      path: arrowHead(safeFrom, tip, sizeMm * 1.4, sizeMm * 0.9),
      fill: color,
      stroke: null,
      strokePt: 0,
    });
  } else if (marker === "tbar") {
    out.push({
      op: "path",
      id,
      path: barHead(safeFrom, tip, sizeMm * 1.15),
      fill: null,
      stroke: color,
      strokePt: Math.max(strokePt, 0.75),
      strokeCap: "round",
    });
  } else if (marker === "circle") {
    out.push({
      op: "path",
      id,
      path: circle(tip[0], tip[1], sizeMm * 0.45),
      fill: color,
      stroke: null,
      strokePt: 0,
    });
  } else if (marker === "diamond") {
    out.push({
      op: "path",
      id,
      path: diamondHead(safeFrom, tip, sizeMm * 1.3, sizeMm * 0.8),
      fill: color,
      stroke: null,
      strokePt: 0,
    });
  }
}

/** Effective print pt of a text node (nominal × accumulated minimum singular scale). */
export function effectivePt(doc: FigSmithDocV1, id: Id, nominal: number, pm?: ParentMap): number {
  return nominal * minScale(worldMatrix(doc, id, pm));
}
export type { SceneNode };
