// Publication-grade Parametric Bio-Brush geometry (mm coordinates, pt × 25.4/72 strokes).
// Author once here → displayList.ts → CanvasRenderer.ts + exportFigure.ts (1:1 parity).
// Mirrors figsmith-bio constants: physical mm, arc-length spacing, B-DNA 130° phase, 10.5 bp/turn.
import { hexToOklab, oklabShift, oklabToHex } from "../color/color";
import { atLength, PLATE_ASPECT, sampleSpine } from "../scene/geometry";
import { PT_TO_MM } from "../scene/registry";
import type { Cmd, ColorEncoding, ColorRamp, Dock, Hex, LabwareKind, PlateFormat, Point, Spine, Well } from "../scene/types";

export type GradientStop = { offset: number; color: Hex; opacity?: number };
export type LinearGradientSpec = {
  kind: "linear";
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  stops: GradientStop[];
};
export type RadialGradientSpec = {
  kind: "radial";
  cx: number;
  cy: number;
  r: number;
  fx?: number;
  fy?: number;
  stops: GradientStop[];
};
export type HatchPatternSpec = {
  kind: "hatch";
  style: "diagonal" | "crosshatch";
  stroke: Hex;
  strokePt: number;
  spacingMm: number;
  background?: Hex | null;
  opacity?: number;
};
export type RichPaint = LinearGradientSpec | RadialGradientSpec | HatchPatternSpec;

export type ShadowSpec = {
  dxMm: number;
  dyMm: number;
  blurMm: number;
  color: Hex;
  opacity: number;
};

/** Default publication soft neutral drop shadow (§3: 0.35 mm down, 0.45 mm blur, 12% ink). */
export const DEFAULT_DROP_SHADOW: ShadowSpec = {
  dxMm: 0,
  dyMm: 0.35,
  blurMm: 0.45,
  color: "#111827",
  opacity: 0.12,
};

export type LocalPath = {
  path: Cmd[];
  fill: string | null;
  fillPaint?: RichPaint | null;
  fillOpacity?: number;
  stroke: string | null;
  strokePt: number;
  strokeOpacity?: number;
  strokeCap?: "round" | "butt" | "square";
  dash?: number[];
  shadow?: ShadowSpec | null;
  role?: string;
};

export type LocalText = {
  at: Point;
  text: string;
  fontPt: number;
  bold?: boolean;
  italic?: boolean;
  align?: "left" | "center" | "right";
  ink: Hex;
  rotationDeg?: number;
};

export type LocalClip = { clip: Point[]; paths: LocalPath[] };

export type LocalOp =
  | { kind: "path"; path: LocalPath }
  | { kind: "text"; text: LocalText }
  | { kind: "clip"; clipCmds: Cmd[]; paths: LocalPath[] };

const K = 0.5522847498; // circle cubic kappa

export function circle(cx: number, cy: number, r: number): Cmd[] {
  const k = K * r;
  return [
    ["M", cx + r, cy],
    ["C", cx + r, cy + k, cx + k, cy + r, cx, cy + r],
    ["C", cx - k, cy + r, cx - r, cy + k, cx - r, cy],
    ["C", cx - r, cy - k, cx - k, cy - r, cx, cy - r],
    ["C", cx + k, cy - r, cx + r, cy - k, cx + r, cy],
    ["Z"],
  ];
}
export function ellipse(cx: number, cy: number, rx: number, ry: number): Cmd[] {
  const kx = K * rx, ky = K * ry;
  return [
    ["M", cx + rx, cy],
    ["C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry],
    ["C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy],
    ["C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry],
    ["C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy],
    ["Z"],
  ];
}
export function rect(x: number, y: number, w: number, h: number, r = 0): Cmd[] {
  if (r <= 0) return [["M", x, y], ["L", x + w, y], ["L", x + w, y + h], ["L", x, y + h], ["Z"]];
  r = Math.min(r, w / 2, h / 2);
  const k = K * r;
  return [
    ["M", x + r, y], ["L", x + w - r, y], ["C", x + w - r + k, y, x + w, y + r - k, x + w, y + r],
    ["L", x + w, y + h - r], ["C", x + w, y + h - r + k, x + w - r + k, y + h, x + w - r, y + h],
    ["L", x + r, y + h], ["C", x + r - k, y + h, x, y + h - r + k, x, y + h - r],
    ["L", x, y + r], ["C", x, y + r - k, x + r - k, y, x + r, y], ["Z"],
  ];
}
export function polyline(pts: Point[], close = false): Cmd[] {
  const out: Cmd[] = pts.map((p, i) => [i === 0 ? "M" : "L", p[0], p[1]] as Cmd);
  if (close) out.push(["Z"]);
  return out;
}
export function spinePath(sp: Spine): Cmd[] {
  const out: Cmd[] = [["M", sp.start[0], sp.start[1]]];
  for (const s of sp.segments) out.push(["C", s.c1[0], s.c1[1], s.c2[0], s.c2[1], s.end[0], s.end[1]]);
  if (sp.closed) out.push(["Z"]);
  return out;
}

/** Mix toward white in sRGB (display helper for derived tints). */
export function tint(hex: string, f: number): string {
  const n = parseInt(hex.slice(1), 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => Math.round(c + (255 - c) * f));
  return "#" + ch.map((c) => c.toString(16).padStart(2, "0")).join("").toUpperCase();
}

export function darker(hex: string, f = 0.28): string {
  const n = parseInt(hex.slice(1), 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => Math.round(c * (1 - f)));
  return "#" + ch.map((c) => c.toString(16).padStart(2, "0")).join("").toUpperCase();
}

export function oklabLerp(low: Hex, high: Hex, t: number): Hex {
  const c = Math.max(0, Math.min(1, t));
  const lo = hexToOklab(low), hi = hexToOklab(high);
  return oklabToHex([
    lo[0] + (hi[0] - lo[0]) * c,
    lo[1] + (hi[1] - lo[1]) * c,
    lo[2] + (hi[2] - lo[2]) * c,
  ]);
}

// ---------------- 3D Studio-Shaded Lipid Bilayer ----------------
export type MembraneParams = { spine: Spine; thicknessMm: number; headRadiusMm: number; spacingMm: number; docks: Dock[] };

function headSphereColors(head: Hex): { hi: Hex; mid: Hex; shade: Hex; outline: Hex; coreTint: Hex; tailColor: Hex } {
  const up = head.toUpperCase();
  // Default editorial blue-teal palette specified in V2 craft spec §4
  if (up === "#47A3B8" || up === "#4B93B2" || up === "#67B7D1" || up === "#6BA3BE") {
    return {
      hi: "#E6F4F9",
      mid: "#4B93B2",
      shade: "#27576E",
      outline: "#1D3E4F",
      coreTint: "#A5C6E0",
      tailColor: "#6F94AE",
    };
  }
  return {
    hi: tint(oklabShift(up, 0.24), 0.55),
    mid: up,
    shade: oklabShift(up, -0.22),
    outline: oklabShift(up, -0.34),
    coreTint: tint(up, 0.55),
    tailColor: tint(oklabShift(up, -0.08), 0.3),
  };
}

/** Build a tapered S-curved hydrophobic acyl tail polygon (0.18 mm neck → 0.05 mm rounded tip). */
function taperedTailRibbon(
  start: Point,
  end: Point,
  t: Point,
  n: Point,
  side: number,
  wStart: number,
  wEnd: number,
  swaySign: number,
  headR: number,
): Cmd[] {
  const dx = end[0] - start[0], dy = end[1] - start[1];
  const segLen = Math.hypot(dx, dy) || 1;
  // S-curve control points: organic double bend inside the hydrophobic core
  const sway = Math.min(headR * 0.42, segLen * 0.22) * swaySign;
  const c1: Point = [
    start[0] + dx * 0.34 + t[0] * sway,
    start[1] + dy * 0.34 + t[1] * sway,
  ];
  const c2: Point = [
    start[0] + dx * 0.72 - t[0] * sway * 0.75,
    start[1] + dy * 0.72 - t[1] * sway * 0.75,
  ];

  const steps = 8;
  const left: Point[] = [];
  const right: Point[] = [];
  for (let i = 0; i <= steps; i++) {
    const u = i / steps;
    const v = 1 - u;
    const px = v * v * v * start[0] + 3 * v * v * u * c1[0] + 3 * v * u * u * c2[0] + u * u * u * end[0];
    const py = v * v * v * start[1] + 3 * v * v * u * c1[1] + 3 * v * u * u * c2[1] + u * u * u * end[1];
    // Derivative along cubic
    const dtx = 3 * v * v * (c1[0] - start[0]) + 6 * v * u * (c2[0] - c1[0]) + 3 * u * u * (end[0] - c2[0]);
    const dty = 3 * v * v * (c1[1] - start[1]) + 6 * v * u * (c2[1] - c1[1]) + 3 * u * u * (end[1] - c2[1]);
    const dl = Math.hypot(dtx, dty) || 1;
    const nx = -dty / dl, ny = dtx / dl;
    const hw = (wStart * (1 - u) + wEnd * u) * 0.5;
    left.push([px + nx * hw, py + ny * hw]);
    right.push([px - nx * hw, py - ny * hw]);
  }
  void n;
  void side;
  return polyline([...left, ...right.reverse()], true);
}

type LeafletSample = { hc: Point; spinePt: Point; t: Point; n: Point; side: number; d: number };

/** Sample one leaflet along its own offset arc length so inner bends never crush heads. */
function sampleLeaflet(
  s: ReturnType<typeof sampleSpine>,
  m: MembraneParams,
  side: number,
): LeafletSample[] {
  const L = s.length;
  const { headRadiusMm: r, spacingMm: spacing, docks, spine: { closed } } = m;
  // Even the narrowest dock must interrupt the sample grid.
  const resolution = docks.reduce((step, dock) => Math.min(step, dock.gapMm), 0.2);
  const fineSteps = Math.max(48, Math.ceil(L / Math.max(0.1, resolution)));
  const offsetDist = m.thicknessMm / 2 - r;
  const inGap = (d: number) => docks.some((dock) => {
    const distance = Math.abs(d - dock.t * L);
    return (closed ? Math.min(distance, L - distance) : distance) <= dock.gapMm / 2;
  });

  // Build contiguous non-gap runs on this offset curve
  type PtRec = { hc: Point; spinePt: Point; t: Point; n: Point; d: number };
  const runs: PtRec[][] = [];
  let cur: PtRec[] = [];
  for (let i = 0; i <= fineSteps; i++) {
    const d = (i / fineSteps) * L;
    if (inGap(d)) {
      if (cur.length) runs.push(cur);
      cur = [];
      continue;
    }
    const { p, t } = atLength(s, d);
    const n: Point = [-t[1], t[0]];
    const hc: Point = [p[0] + n[0] * side * offsetDist, p[1] + n[1] * side * offsetDist];
    cur.push({ hc, spinePt: p, t, n, d });
  }
  // A gap opens the loop. Join the pieces of a run that crosses the spine seam.
  if (closed && cur.length && runs[0]?.[0].d === 0) {
    runs[0] = cur.concat(runs[0]);
  } else if (cur.length) {
    runs.push(cur);
  }

  const loop = closed && docks.length === 0;
  const minCenterDist = Math.max(spacing * 0.94, 2.08 * r) * 0.92;
  const effSpacing = Math.max(spacing, 2.12 * r);
  const placed: LeafletSample[] = [];

  for (const run of runs) {
    // Cumulative arc length along the offset curve itself
    const cum: number[] = [0];
    for (let i = 1; i < run.length; i++) {
      cum.push(cum[i - 1] + Math.hypot(run[i].hc[0] - run[i - 1].hc[0], run[i].hc[1] - run[i - 1].hc[1]));
    }
    const runLen = cum[cum.length - 1];
    if (runLen < r * 0.5) continue;
    // Avoid rounding up to a step that the collision guard would reject.
    const intervals = Math.max(1, Math.min(Math.round(runLen / effSpacing), Math.floor(runLen / minCenterDist)));
    const step = runLen / intervals;
    const endIdx = loop ? intervals - 1 : intervals;
    for (let k = 0; k <= endIdx; k++) {
      const target = Math.min(runLen, k * step);
      let lo = 0, hi = cum.length - 1;
      while (hi - lo > 1) {
        const mid = (lo + hi) >> 1;
        if (cum[mid] < target) lo = mid;
        else hi = mid;
      }
      const span = cum[hi] - cum[lo] || 1;
      const frac = (target - cum[lo]) / span;
      const a = run[lo], b = run[hi];
      const hc: Point = [a.hc[0] + (b.hc[0] - a.hc[0]) * frac, a.hc[1] + (b.hc[1] - a.hc[1]) * frac];
      const spinePt: Point = [a.spinePt[0] + (b.spinePt[0] - a.spinePt[0]) * frac, a.spinePt[1] + (b.spinePt[1] - a.spinePt[1]) * frac];
      const tx = a.t[0] + (b.t[0] - a.t[0]) * frac;
      const ty = a.t[1] + (b.t[1] - a.t[1]) * frac;
      const tl = Math.hypot(tx, ty) || 1;
      const tVec: Point = [tx / tl, ty / tl];
      const nVec: Point = [-tVec[1], tVec[0]];
      const d = a.d + (b.d - a.d) * frac;
      // Guard against tight-curvature collisions with any already-placed head on this leaflet
      if (placed.some((prev) => Math.hypot(prev.hc[0] - hc[0], prev.hc[1] - hc[1]) < minCenterDist)) continue;
      placed.push({ hc, spinePt, t: tVec, n: nVec, side, d });
    }
  }
  return placed;
}

export function membraneRenderOps(m: MembraneParams, head: string, tail: string, flatEditorial = false): LocalOp[] {
  const s = sampleSpine(m.spine, 64);
  const L = s.length;
  const half = m.thicknessMm / 2;
  const r = m.headRadiusMm;

  const pal = headSphereColors(head);
  const coreHalf = Math.max(half * 0.45, half - r * 0.72);

  // Build continuous hydrophobic core band polygon
  const coreA: Point[] = [];
  const coreB: Point[] = [];
  const coreSteps = Math.max(16, Math.ceil(L / 0.45));
  for (let i = 0; i <= coreSteps; i++) {
    const { p, t } = atLength(s, (i / coreSteps) * L);
    const n: Point = [-t[1], t[0]];
    coreA.push([p[0] + n[0] * coreHalf, p[1] + n[1] * coreHalf]);
    coreB.push([p[0] - n[0] * coreHalf, p[1] - n[1] * coreHalf]);
  }
  const coreCmds = polyline([...coreA, ...coreB.reverse()], true);

  const ops: LocalOp[] = [];
  // 1. Continuous soft translucent hydrophobic core band
  ops.push({
    kind: "path",
    path: {
      path: coreCmds,
      fill: flatEditorial ? "#E8EFF5" : pal.coreTint,
      fillOpacity: flatEditorial ? 0.55 : 0.22,
      stroke: null,
      strokePt: 0,
      role: "core",
    },
  });

  // 2. Sample both leaflets with dock footprint reservation & anti-overlap packing
  const outerHeads = sampleLeaflet(s, m, 1);
  const innerHeads = sampleLeaflet(s, m, -1);
  const allHeads = [...outerHeads, ...innerHeads];

  // 3. Clipped inward hydrophobic tails stopping short of midline
  const tailScale = r / 0.55;
  const wStart = 0.18 * tailScale;
  const wEnd = 0.05 * tailScale;
  const tailPaths: LocalPath[] = [];
  const tailColor = tail === "#CBD5E1" ? pal.tailColor : tail;

  for (let idx = 0; idx < allHeads.length; idx++) {
    const { hc, spinePt, t, n, side } = allHeads[idx];
    const midlineClearance = Math.max(0.14 * half, 0.22 * tailScale);
    for (const oIdx of [-1, 1]) {
      const o = oIdx * 0.36;
      const startPt: Point = [
        hc[0] + t[0] * o * r - n[0] * side * r * 0.72,
        hc[1] + t[1] * o * r - n[1] * side * r * 0.72,
      ];
      const tipJitter = flatEditorial ? 0 : ((idx + (oIdx > 0 ? 1 : 0)) % 2 === 0 ? 1 : -1) * 0.12 * r;
      const endPt: Point = [
        spinePt[0] + t[0] * (o * r * 0.92 + tipJitter) + n[0] * side * midlineClearance,
        spinePt[1] + t[1] * (o * r * 0.92 + tipJitter) + n[1] * side * midlineClearance,
      ];
      if (flatEditorial) {
        tailPaths.push({
          path: polyline([startPt, endPt]),
          fill: null,
          stroke: "#64748B",
          strokePt: Math.max(0.28, 0.34 * tailScale),
          strokeOpacity: 0.72,
          strokeCap: "round",
          role: "tail",
        });
      } else {
        tailPaths.push({
          path: taperedTailRibbon(startPt, endPt, t, n, side, wStart, wEnd, oIdx * side, r),
          fill: tailColor,
          fillOpacity: 0.62,
          stroke: null,
          strokePt: 0,
          role: "tail",
        });
      }
    }
  }
  if (tailPaths.length) {
    ops.push({ kind: "clip", clipCmds: coreCmds, paths: tailPaths });
  }

  // 4. Phospholipid heads: matte flat (Editorial) vs 3D radial-shaded (Studio 3D)
  for (const { hc } of allHeads) {
    if (flatEditorial) {
      ops.push({
        kind: "path",
        path: {
          path: circle(hc[0], hc[1], r),
          fill: pal.mid,
          stroke: pal.outline,
          strokePt: 0.32,
          role: "head",
        },
      });
    } else {
      const fx = hc[0] - 0.36 * r;
      const fy = hc[1] - 0.44 * r;
      ops.push({
        kind: "path",
        path: {
          path: circle(hc[0], hc[1], r),
          fill: pal.mid,
          fillPaint: {
            kind: "radial",
            cx: hc[0],
            cy: hc[1],
            r,
            fx,
            fy,
            stops: [
              { offset: 0, color: pal.hi },
              { offset: 0.55, color: pal.mid },
              { offset: 1, color: pal.shade },
            ],
          },
          stroke: pal.outline,
          strokePt: 0.25,
          role: "head",
        },
      });
    }
  }
  return ops;
}

/** Flat LocalPath[] export (used by LeftDock PathPreview and backward-compatible callers). */
export function membranePaths(m: MembraneParams, head: string, tail: string): LocalPath[] {
  const out: LocalPath[] = [];
  for (const op of membraneRenderOps(m, head, tail)) {
    if (op.kind === "path") out.push(op.path);
    else if (op.kind === "clip") out.push(...op.paths);
  }
  return out;
}

/** Point, tangent and left normal at fraction t along a spine (for docking). */
export function spineFrame(sp: Spine, t: number): { p: Point; tangent: Point; normal: Point; length: number } {
  const s = sampleSpine(sp, 64);
  const { p, t: tan } = atLength(s, t * s.length);
  return { p, tangent: tan, normal: [-tan[1], tan[0]], length: s.length };
}

// ---------------- Glossy Woven B-DNA Double Helix ----------------
export const DNA_PHASE_DEG = 130;
export const DNA_BP_PER_TURN = 10.5;

const BASE_PAIR_TINTS: [Hex, Hex][] = [
  ["#5BA4B5", "#DDA35E"], // A - T
  ["#6690CC", "#D2798B"], // G - C
  ["#DDA35E", "#5BA4B5"], // T - A
  ["#D2798B", "#6690CC"], // C - G
];

function glossyStrandPaths(
  contourPts: Point[],
  bodyPts: Point[],
  color: Hex,
  sc: number,
  role: string,
  roundStart: boolean,
  roundEnd: boolean,
  flatEditorial = false,
): LocalPath[] {
  if (contourPts.length < 2 || bodyPts.length < 2) return [];
  const contourCmds = polyline(contourPts);
  const bodyCmds = polyline(bodyPts);
  const contourColor = oklabShift(color, flatEditorial ? -0.26 : -0.32);
  const contourPt = ((flatEditorial ? 1.15 : 1.35) * sc) / PT_TO_MM;
  const bodyPt = ((flatEditorial ? 0.88 : 1.05) * sc) / PT_TO_MM;
  const out: LocalPath[] = [];
  // Rounded outer caps ONLY at true helix start/end so internal split seams have zero dark notch
  if (roundStart) {
    out.push({ path: circle(contourPts[0][0], contourPts[0][1], (flatEditorial ? 0.575 : 0.675) * sc), fill: contourColor, stroke: null, strokePt: 0, role: `${role}_cap_start` });
  }
  if (roundEnd) {
    const last = contourPts[contourPts.length - 1];
    out.push({ path: circle(last[0], last[1], (flatEditorial ? 0.575 : 0.675) * sc), fill: contourColor, stroke: null, strokePt: 0, role: `${role}_cap_end` });
  }
  out.push(
    { path: contourCmds, fill: null, stroke: contourColor, strokePt: contourPt, strokeCap: "butt", role: `${role}_contour` },
    { path: bodyCmds, fill: null, stroke: color, strokePt: bodyPt, strokeCap: "round", role: `${role}_body` },
  );
  if (!flatEditorial) {
    // Upper-left specular highlight ribbon shifted by (-0.14, -0.18) mm × sc (Studio 3D only)
    const hiCmds = polyline(bodyPts.map(([x, y]) => [x - 0.14 * sc, y - 0.18 * sc]));
    const highlightPt = (0.22 * sc) / PT_TO_MM;
    out.push({ path: hiCmds, fill: null, stroke: tint(color, 0.72), strokePt: highlightPt, strokeOpacity: 0.85, strokeCap: "round", role: `${role}_highlight` });
  }
  return out;
}

/** Build a ribbon polygon around a polyline segment (for clipping the 14% crossing shadow to the rear strand). */
function strandRibbonPolygon(pts: Point[], halfWidth: number): Cmd[] {
  if (pts.length < 2) return [];
  const left: Point[] = [];
  const right: Point[] = [];
  for (let i = 0; i < pts.length; i++) {
    const prev = pts[Math.max(0, i - 1)];
    const next = pts[Math.min(pts.length - 1, i + 1)];
    const dx = next[0] - prev[0], dy = next[1] - prev[1];
    const dl = Math.hypot(dx, dy) || 1;
    const nx = -dy / dl, ny = dx / dl;
    left.push([pts[i][0] + nx * halfWidth, pts[i][1] + ny * halfWidth]);
    right.push([pts[i][0] - nx * halfWidth, pts[i][1] - ny * halfWidth]);
  }
  return polyline([...left, ...right.reverse()], true);
}

export function dnaRenderOps(
  sp: Spine,
  pitchMm: number,
  amplitudeMm: number,
  rungs: boolean,
  strandA: string,
  strandB: string,
  flatEditorial = false,
): LocalOp[] {
  const s = sampleSpine(sp, 64);
  const L = s.length;
  const rad = Math.PI / 180;
  const sc = Math.max(0.55, Math.min(1.25, amplitudeMm / 3.2));

  const strandPt = (d: number, phaseDeg: number): Point => {
    const { p, t } = atLength(s, d);
    const n: Point = [-t[1], t[0]];
    const theta = ((360 * d) / pitchMm + phaseDeg) * rad;
    const off = amplitudeMm * Math.sin(theta);
    return [p[0] + n[0] * off, p[1] + n[1] * off];
  };
  const strandDepth = (d: number, phaseDeg: number): number => {
    const theta = ((360 * d) / pitchMm + phaseDeg) * rad;
    return Math.cos(theta);
  };

  // Crossings at theta = 25° + 180°k; split midpoints (max separation) at theta = 115° + 180°k
  const splits: number[] = [0];
  for (let k = -1; ; k++) {
    const dSplit = ((115 + 180 * k) / 360) * pitchMm;
    if (dSplit >= L - 1e-4) break;
    if (dSplit > 1e-4) splits.push(dSplit);
  }
  splits.push(L);

  // Collect all crossing locations d_c inside (0, L)
  const crossings: number[] = [];
  for (let k = -1; ; k++) {
    const dc = ((25 + 180 * k) / 360) * pitchMm;
    if (dc >= L) break;
    if (dc > 0) crossings.push(dc);
  }

  // Precompute all rung positions along spine
  const rungStep = pitchMm / DNA_BP_PER_TURN;
  const rungDs: { d: number; idx: number }[] = [];
  if (rungs) {
    let idx = 0;
    for (let d = rungStep * 0.5; d < L; d += rungStep, idx++) {
      rungDs.push({ d, idx });
    }
  }

  const ops: LocalOp[] = [];
  const sampleRange = (d0: number, d1: number, phaseDeg: number): Point[] => {
    const span = Math.max(0.01, d1 - d0);
    const steps = Math.max(6, Math.ceil((span / pitchMm) * 44));
    const pts: Point[] = [];
    for (let i = 0; i <= steps; i++) {
      pts.push(strandPt(d0 + (i / steps) * span, phaseDeg));
    }
    return pts;
  };

  for (let si = 0; si < splits.length - 1; si++) {
    const d0 = splits[si];
    const d1 = splits[si + 1];
    if (d1 - d0 < 1e-4) continue;

    // Crossing inside this cell (if any) dictates which strand is in front
    const dc = crossings.find((c) => c >= d0 && c <= d1);
    const dEval = dc ?? (d0 + d1) * 0.5;
    const aInFront = strandDepth(dEval, 0) >= strandDepth(dEval, DNA_PHASE_DEG);
    const rearPhase = aInFront ? DNA_PHASE_DEG : 0;
    const frontPhase = aInFront ? 0 : DNA_PHASE_DEG;
    const rearCol = aInFront ? strandB : strandA;
    const frontCol = aInFront ? strandA : strandB;

    const isFirst = si === 0;
    const isLast = si === splits.length - 2;
    const bodyPad = 0.12 * sc;
    const bodyStart = Math.max(0, d0 - (isFirst ? 0 : bodyPad));
    const bodyEnd = Math.min(L, d1 + (isLast ? 0 : bodyPad));

    const rearContourPts = sampleRange(d0, d1, rearPhase);
    const rearBodyPts = sampleRange(bodyStart, bodyEnd, rearPhase);
    const frontContourPts = sampleRange(d0, d1, frontPhase);
    const frontBodyPts = sampleRange(bodyStart, bodyEnd, frontPhase);

    // 1. Rear strand segment (matte flat in Editorial mode, 3-layer glossy in Studio 3D)
    for (const p of glossyStrandPaths(rearContourPts, rearBodyPts, rearCol, sc, "rear", isFirst, isLast, flatEditorial)) {
      ops.push({ kind: "path", path: p });
    }

    // 2. Paired rounded base-pair rungs with 0.3 mm central H-bond gap
    for (const rItem of rungDs) {
      if (rItem.d < d0 || rItem.d >= d1) continue;
      const pA = strandPt(rItem.d, 0);
      const pB = strandPt(rItem.d, DNA_PHASE_DEG);
      const dx = pB[0] - pA[0], dy = pB[1] - pA[1];
      const dist = Math.hypot(dx, dy);
      const minRungDist = 1.15 * sc;
      if (dist < minRungDist) continue;
      const ux = dx / dist, uy = dy / dist;
      const inset = Math.min(0.42 * sc, dist * 0.2);
      const halfGap = 0.15; // 0.30 mm central H-bond gap!
      const midX = (pA[0] + pB[0]) * 0.5;
      const midY = (pA[1] + pB[1]) * 0.5;
      const [colA, colB] = BASE_PAIR_TINTS[rItem.idx % BASE_PAIR_TINTS.length];
      const rungEdgePt = (0.52 * sc) / PT_TO_MM;
      const rungBodyPt = (0.36 * sc) / PT_TO_MM;

      const s1: Point = [pA[0] + ux * inset, pA[1] + uy * inset];
      const e1: Point = [midX - ux * halfGap, midY - uy * halfGap];
      const s2: Point = [midX + ux * halfGap, midY + uy * halfGap];
      const e2: Point = [pB[0] - ux * inset, pB[1] - uy * inset];

      if (Math.hypot(e1[0] - s1[0], e1[1] - s1[1]) > 0.12) {
        ops.push({ kind: "path", path: { path: polyline([s1, e1]), fill: null, stroke: oklabShift(colA, -0.25), strokePt: rungEdgePt, strokeCap: "round", role: "rung_edge" } });
        ops.push({ kind: "path", path: { path: polyline([s1, e1]), fill: null, stroke: colA, strokePt: rungBodyPt, strokeCap: "round", role: "rung_body" } });
      }
      if (Math.hypot(e2[0] - s2[0], e2[1] - s2[1]) > 0.12) {
        ops.push({ kind: "path", path: { path: polyline([s2, e2]), fill: null, stroke: oklabShift(colB, -0.25), strokePt: rungEdgePt, strokeCap: "round", role: "rung_edge" } });
        ops.push({ kind: "path", path: { path: polyline([s2, e2]), fill: null, stroke: colB, strokePt: rungBodyPt, strokeCap: "round", role: "rung_body" } });
      }
    }

    // 3. Crossing depth cue: crisp white knockout in Editorial Flat, clipped 14% shadow in Studio 3D
    if (dc !== undefined && dc > d0 + 0.15 && dc < d1 - 0.15) {
      const shSpan = Math.min(pitchMm * 0.16, 2.2 * sc);
      const rearLocal = sampleRange(Math.max(bodyStart, dc - shSpan), Math.min(bodyEnd, dc + shSpan), rearPhase);
      const clipPoly = strandRibbonPolygon(rearLocal, 0.72 * sc);
      const frontLocal = sampleRange(Math.max(bodyStart, dc - shSpan * 0.7), Math.min(bodyEnd, dc + shSpan * 0.7), frontPhase);
      if (clipPoly.length && frontLocal.length >= 2) {
        const frontCmds = polyline(frontLocal);
        ops.push({
          kind: "clip",
          clipCmds: clipPoly,
          paths: flatEditorial
            ? [{ path: frontCmds, fill: null, stroke: "#FFFFFF", strokePt: (1.55 * sc) / PT_TO_MM, strokeCap: "round", role: "crossing_knockout" }]
            : [
                { path: frontCmds, fill: null, stroke: "#0F172A", strokePt: (2.25 * sc) / PT_TO_MM, strokeOpacity: 0.06, strokeCap: "round", role: "crossing_shadow_outer" },
                { path: frontCmds, fill: null, stroke: "#0F172A", strokePt: (1.65 * sc) / PT_TO_MM, strokeOpacity: 0.14, strokeCap: "round", role: "crossing_shadow" },
              ],
        });
      }
    }

    // 4. Front strand segment
    for (const p of glossyStrandPaths(frontContourPts, frontBodyPts, frontCol, sc, "front", isFirst, isLast, flatEditorial)) {
      ops.push({ kind: "path", path: p });
    }
  }

  return ops;
}

export function dnaPaths(sp: Spine, pitchMm: number, amplitudeMm: number, rungs: boolean, strandA: string, strandB: string): LocalPath[] {
  const out: LocalPath[] = [];
  for (const op of dnaRenderOps(sp, pitchMm, amplitudeMm, rungs, strandA, strandB)) {
    if (op.kind === "path") out.push(op.path);
  }
  return out;
}

// ---------------- Publication-Grade SBS Microplate ----------------
export const PLATE_GRID: Record<PlateFormat, [number, number]> = { 6: [2, 3], 12: [3, 4], 24: [4, 6], 48: [6, 8], 96: [8, 12], 384: [16, 24] };

export type PlateRenderOptions = {
  colorEncoding?: ColorEncoding;
  colorRamp?: ColorRamp;
  showColorbar?: boolean;
  units?: string;
  flatEditorial?: boolean;
};

/** Chamfered SBS outer frame with distinctive clipped upper-left A1 notch. */
function sbsPlateFrame(x: number, y: number, w: number, h: number, notch: number, r: number): Cmd[] {
  const cr = Math.min(r, w * 0.04, h * 0.04);
  const k = K * cr;
  const nc = Math.min(notch, w * 0.08, h * 0.1);
  return [
    ["M", x + nc, y],
    ["L", x + w - cr, y],
    ["C", x + w - cr + k, y, x + w, y + cr - k, x + w, y + cr],
    ["L", x + w, y + h - cr],
    ["C", x + w, y + h - cr + k, x + w - cr + k, y + h, x + w - cr, y + h],
    ["L", x + cr, y + h],
    ["C", x + cr - k, y + h, x, y + h - cr + k, x, y + h - cr],
    ["L", x, y + nc],
    ["Z"],
  ];
}

function formatTickValue(v: number): string {
  if (Math.abs(v) >= 100 || Number.isInteger(v)) return String(Math.round(v));
  if (Math.abs(v) >= 10) return Number(v.toFixed(1)).toString();
  return Number(v.toFixed(2)).toString();
}

export function wellCenters(format: PlateFormat, widthMm: number): { r: number; pts: Point[]; rows: number; cols: number } {
  const [rows, cols] = PLATE_GRID[format];
  const h = widthMm * PLATE_ASPECT;
  const leftGutter = widthMm * 0.115;
  const rightMargin = widthMm * 0.055;
  const topGutter = h * 0.155;
  const bottomMargin = h * 0.065;
  const pitch = Math.min((widthMm - leftGutter - rightMargin) / cols, (h - topGutter - bottomMargin) / rows);
  const gridW = pitch * cols;
  const gridH = pitch * rows;
  const x0 = leftGutter + (widthMm - leftGutter - rightMargin - gridW) * 0.5 + pitch * 0.5;
  const y0 = topGutter + (h - topGutter - bottomMargin - gridH) * 0.5 + pitch * 0.5;
  const pts: Point[] = [];
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) pts.push([x0 + c * pitch, y0 + r * pitch]);
  return { r: pitch * 0.375, pts, rows, cols };
}

export function wellLabel(i: number, format: PlateFormat): string {
  const cols = PLATE_GRID[format][1];
  return String.fromCharCode(65 + Math.floor(i / cols)) + String((i % cols) + 1);
}

export function plateRenderOps(
  format: PlateFormat,
  widthMm: number,
  wells: Well[],
  resolveFill: (w: Well) => string | null,
  stroke: string,
  opts?: PlateRenderOptions,
): LocalOp[] {
  const totalH = widthMm * PLATE_ASPECT;
  const hasRamp = opts?.colorEncoding === "continuous" && !!opts?.colorRamp && (opts.colorRamp.min ?? 0) < (opts.colorRamp.max ?? 1);
  const showBar = hasRamp && opts?.showColorbar !== false;

  const hasMissing = wells.some((w) => w.status === "missing");
  const hasOverflow = wells.some((w) => w.status === "overflow");
  const hasUndet = wells.some((w) => w.status === "undetermined");
  const hasAnyStatus = hasMissing || hasOverflow || hasUndet;

  // When colorbar is enabled, fit chamfered plate + colorbar + optional status key strictly inside widthMm × totalH!
  const bodyW = showBar ? widthMm * 0.805 : widthMm;
  const bodyH = bodyW * PLATE_ASPECT;
  const bodyY = showBar && hasAnyStatus ? 0 : (totalH - bodyH) * 0.5;

  const ops: LocalOp[] = [];
  const notch = Math.max(1.8, Math.min(3.4, bodyW * 0.052));
  const cornerR = Math.max(0.8, Math.min(1.6, bodyW * 0.022));

  const flatEd = Boolean(opts?.flatEditorial);

  // 1. Chamfered outer rim with A1 notch (clean matte in Editorial Flat, beveled gradient in Studio 3D)
  ops.push({
    kind: "path",
    path: {
      path: sbsPlateFrame(0, bodyY, bodyW, bodyH, notch, cornerR),
      fill: flatEd ? "#FFFFFF" : "#F1F5F9",
      fillPaint: flatEd
        ? null
        : {
            kind: "linear",
            x1: 0,
            y1: bodyY,
            x2: bodyW,
            y2: bodyY + bodyH,
            stops: [
              { offset: 0, color: "#F8FAFC" },
              { offset: 0.55, color: "#EEF2F7" },
              { offset: 1, color: "#E2E8F0" },
            ],
          },
      stroke: stroke === "#E2E8F0" ? "#94A3B8" : "#64748B",
      strokePt: 0.6,
      role: "body",
    },
  });

  const skirt = Math.max(0.65, bodyW * 0.017);
  if (!flatEd) {
    ops.push({
      kind: "path",
      path: {
        path: sbsPlateFrame(skirt, bodyY + skirt, bodyW - 2 * skirt, bodyH - 2 * skirt, Math.max(1.2, notch - skirt * 0.6), Math.max(0.5, cornerR * 0.7)),
        fill: "#F8FAFC",
        stroke: "#CBD5E1",
        strokePt: 0.35,
        role: "skirt",
      },
    });
  }

  // 2. Well grid & tabular A–H / 1–12 coordinate headers
  const { r, pts, rows, cols } = wellCenters(format, bodyW);
  const pitch = cols > 1 ? pts[1][0] - pts[0][0] : r * 2.6;
  const hdrPt = Math.max(3.6, Math.min(6.2, (pitch * 0.48) / PT_TO_MM));
  const hdrInk = "#475569";

  // Column numbers 1..cols
  const colHeaderY = bodyY + Math.max(skirt + hdrPt * PT_TO_MM * 0.95, (pts[0][1] - r) * 0.68);
  for (let c = 0; c < cols; c++) {
    // For 384-well plates label every 2nd column so labels never collide
    if (cols > 12 && c % 2 === 1) continue;
    ops.push({
      kind: "text",
      text: {
        at: [pts[c][0], colHeaderY],
        text: String(c + 1),
        fontPt: hdrPt,
        bold: true,
        align: "center",
        ink: hdrInk,
      },
    });
  }
  // Row letters A..H
  const rowHeaderX = Math.max(skirt + 1.4, (pts[0][0] - r) * 0.56);
  for (let row = 0; row < rows; row++) {
    if (rows > 12 && row % 2 === 1) continue;
    const p = pts[row * cols];
    ops.push({
      kind: "text",
      text: {
        at: [rowHeaderX, bodyY + p[1] + hdrPt * PT_TO_MM * 0.34],
        text: String.fromCharCode(65 + row),
        fontPt: hdrPt,
        bold: true,
        align: "center",
        ink: hdrInk,
      },
    });
  }

  // Shared value -> color function across wells and legend
  const ramp = opts?.colorRamp;
  const rampMin = ramp?.min ?? 0;
  const rampMax = ramp?.max ?? 1;
  const wellColor = (w: Well): Hex | null => {
    if (w.status !== "ok") return null;
    if (hasRamp && ramp && w.value !== null) {
      return oklabLerp(ramp.low, ramp.high, (w.value - rampMin) / (rampMax - rampMin));
    }
    return resolveFill(w);
  };

  // 3. Machined well sockets + exact central color disks + outer-18% meniscus shading
  const spacingHatch = Math.max(0.45, r * 0.68);
  pts.forEach((rawP, i) => {
    const cx = rawP[0], cy = bodyY + rawP[1];
    const w = wells[i];

    // Subtle inset socket bezel around well (Studio 3D only)
    if (!flatEd) {
      ops.push({
        kind: "path",
        path: {
          path: circle(cx, cy, r * 1.1),
          fill: "#E2E8F0",
          fillPaint: {
            kind: "linear",
            x1: cx - r,
            y1: cy - r,
            x2: cx + r,
            y2: cy + r,
            stops: [
              { offset: 0, color: "#CBD5E1" },
              { offset: 0.5, color: "#E2E8F0" },
              { offset: 1, color: "#FFFFFF" },
            ],
          },
          stroke: null,
          strokePt: 0,
          role: "well_socket",
        },
      });
    }

    if (!w || w.status === "missing") {
      // Missing = diagonal hatch
      ops.push({
        kind: "path",
        path: {
          path: circle(cx, cy, r),
          fill: "#FFFFFF",
          fillPaint: {
            kind: "hatch",
            style: "diagonal",
            stroke: "#94A3B8",
            strokePt: 0.3,
            spacingMm: spacingHatch,
            background: "#FFFFFF",
          },
          stroke: "#94A3B8",
          strokePt: 0.25,
          role: "well_missing",
        },
      });
      return;
    }

    if (w.status === "overflow") {
      // Overflow = crosshatch
      ops.push({
        kind: "path",
        path: {
          path: circle(cx, cy, r),
          fill: "#FEF3C7",
          fillPaint: {
            kind: "hatch",
            style: "crosshatch",
            stroke: "#475569",
            strokePt: 0.3,
            spacingMm: spacingHatch,
            background: "#FFFBEB",
          },
          stroke: "#475569",
          strokePt: 0.28,
          role: "well_overflow",
        },
      });
      return;
    }

    if (w.status === "undetermined") {
      // Undetermined = open ring
      ops.push({
        kind: "path",
        path: {
          path: circle(cx, cy, r),
          fill: "#FFFFFF",
          stroke: "#94A3B8",
          strokePt: 0.25,
          role: "well_undetermined_bg",
        },
      });
      ops.push({
        kind: "path",
        path: {
          path: circle(cx, cy, r * 0.58),
          fill: null,
          stroke: "#475569",
          strokePt: 0.48,
          role: "well_undetermined_ring",
        },
      });
      return;
    }

    // Status "ok": exact solid well disk so center 82% matches colorbar 100% faithfully
    const col = wellColor(w) ?? "#47A3B8";
    ops.push({
      kind: "path",
      path: {
        path: circle(cx, cy, r),
        fill: col,
        stroke: flatEd ? "#64748B" : null,
        strokePt: flatEd ? 0.25 : 0,
        strokeOpacity: flatEd ? 0.65 : undefined,
        role: "well_fill",
      },
    });
    if (!flatEd) {
      // Outer-18% meniscus shading overlay ONLY (Studio 3D)
      ops.push({
        kind: "path",
        path: {
          path: circle(cx, cy, r),
          fill: null,
          fillPaint: {
            kind: "radial",
            cx,
            cy,
            r,
            fx: cx,
            fy: cy,
            stops: [
              { offset: 0, color: "#0F172A", opacity: 0 },
              { offset: 0.82, color: "#0F172A", opacity: 0 },
              { offset: 0.93, color: "#0F172A", opacity: 0.08 },
              { offset: 1, color: "#0F172A", opacity: 0.22 },
            ],
          },
          stroke: "#64748B",
          strokePt: 0.2,
          strokeOpacity: 0.55,
          role: "well_meniscus",
        },
      });
    }
  });

  // 4. Integrated labeled min/mid/max colorbar legend + units (using 17 OKLab-sampled stops!)
  if (showBar && ramp) {
    const barX = bodyW + Math.max(2.2, widthMm * 0.042);
    const barW = Math.max(2.2, Math.min(3.4, widthMm * 0.046));
    const tickPt = Math.max(4.5, Math.min(6.0, widthMm * 0.095));
    const unitLabel = opts?.units ?? "Value";
    const unitY = bodyY + tickPt * PT_TO_MM * 1.1;
    const barTop = unitY + 2.0;
    const barBottom = bodyY + bodyH - 1.2;
    const barH = Math.max(8, barBottom - barTop);

    // Units heading above colorbar
    ops.push({
      kind: "text",
      text: {
        at: [barX, unitY],
        text: unitLabel,
        fontPt: tickPt,
        bold: true,
        align: "left",
        ink: "#334155",
      },
    });

    // Perceptually exact OKLab gradient stops (top = max/high, bottom = min/low)
    const stops: GradientStop[] = [];
    const N_STOPS = 16;
    for (let k = 0; k <= N_STOPS; k++) {
      const f = k / N_STOPS;
      stops.push({ offset: f, color: oklabLerp(ramp.low, ramp.high, 1 - f) });
    }
    ops.push({
      kind: "path",
      path: {
        path: rect(barX, barTop, barW, barH, 0.35),
        fill: ramp.high,
        fillPaint: { kind: "linear", x1: barX, y1: barTop, x2: barX, y2: barTop + barH, stops },
        stroke: "#64748B",
        strokePt: 0.35,
        role: "colorbar",
      },
    });

    const midVal = (rampMin + rampMax) * 0.5;
    const ticks: [number, string][] = [
      [barTop, formatTickValue(rampMax)],
      [barTop + barH * 0.5, formatTickValue(midVal)],
      [barTop + barH, formatTickValue(rampMin)],
    ];
    for (const [ty, label] of ticks) {
      ops.push({
        kind: "path",
        path: {
          path: polyline([[barX + barW, ty], [barX + barW + 0.9, ty]]),
          fill: null,
          stroke: "#64748B",
          strokePt: 0.35,
          role: "colorbar_tick",
        },
      });
      ops.push({
        kind: "text",
        text: {
          at: [barX + barW + 1.4, ty + tickPt * PT_TO_MM * 0.32],
          text: label,
          fontPt: tickPt,
          align: "left",
          ink: "#334155",
        },
      });
    }
  }

  // 5. Compact status key for Missing / Overflow / Undetermined whenever present
  if (hasAnyStatus && showBar) {
    const keyPt = Math.max(4.4, Math.min(5.5, widthMm * 0.085));
    const keyY = bodyY + bodyH + Math.max(2.6, (totalH - (bodyY + bodyH)) * 0.58);
    const swR = Math.max(0.85, Math.min(1.2, keyPt * PT_TO_MM * 0.52));
    let kx = 1.6;
    const keyStep = Math.max(13, widthMm * 0.23);

    if (hasMissing) {
      ops.push({
        kind: "path",
        path: {
          path: circle(kx + swR, keyY - swR * 0.35, swR),
          fill: "#FFFFFF",
          fillPaint: { kind: "hatch", style: "diagonal", stroke: "#94A3B8", strokePt: 0.28, spacingMm: swR * 0.75, background: "#FFFFFF" },
          stroke: "#94A3B8",
          strokePt: 0.25,
          role: "key_missing",
        },
      });
      ops.push({ kind: "text", text: { at: [kx + swR * 2 + 1.1, keyY], text: "Missing", fontPt: keyPt, align: "left", ink: "#475569" } });
      kx += keyStep;
    }
    if (hasOverflow) {
      ops.push({
        kind: "path",
        path: {
          path: circle(kx + swR, keyY - swR * 0.35, swR),
          fill: "#FFFBEB",
          fillPaint: { kind: "hatch", style: "crosshatch", stroke: "#475569", strokePt: 0.28, spacingMm: swR * 0.75, background: "#FFFBEB" },
          stroke: "#475569",
          strokePt: 0.28,
          role: "key_overflow",
        },
      });
      ops.push({ kind: "text", text: { at: [kx + swR * 2 + 1.1, keyY], text: "Overflow", fontPt: keyPt, align: "left", ink: "#475569" } });
      kx += keyStep + 1;
    }
    if (hasUndet) {
      ops.push({
        kind: "path",
        path: { path: circle(kx + swR, keyY - swR * 0.35, swR), fill: "#FFFFFF", stroke: "#94A3B8", strokePt: 0.25, role: "key_undet_bg" },
      });
      ops.push({
        kind: "path",
        path: { path: circle(kx + swR, keyY - swR * 0.35, swR * 0.56), fill: null, stroke: "#475569", strokePt: 0.42, role: "key_undet_ring" },
      });
      ops.push({ kind: "text", text: { at: [kx + swR * 2 + 1.1, keyY], text: "Undet.", fontPt: keyPt, align: "left", ink: "#475569" } });
    }
  }

  return ops;
}

export function platePaths(
  format: PlateFormat,
  widthMm: number,
  wells: Well[],
  resolveFill: (w: Well) => string | null,
  stroke: string,
  opts?: PlateRenderOptions,
): LocalPath[] {
  const out: LocalPath[] = [];
  for (const op of plateRenderOps(format, widthMm, wells, resolveFill, stroke, opts)) {
    if (op.kind === "path") out.push(op.path);
  }
  return out;
}

// ---------------- Labware ----------------
export function labwareSilhouette(kind: LabwareKind, w: number, h: number): Point[] {
  switch (kind) {
    case "tube":
      return [[w * 0.18, h * 0.1], [w * 0.82, h * 0.1], [w * 0.82, h * 0.72], [w * 0.5, h], [w * 0.18, h * 0.72]];
    case "flask":
      return [[w * 0.38, 0], [w * 0.62, 0], [w * 0.62, h * 0.32], [w, h * 0.96], [w * 0.96, h], [w * 0.04, h], [0, h * 0.96], [w * 0.38, h * 0.32]];
    case "beaker":
      return [[0, 0], [w * 0.08, h * 0.04], [w * 0.1, h], [w * 0.9, h], [w * 0.92, h * 0.04], [w, 0]];
    case "syringe":
      return [[w * 0.3, h * 0.12], [w * 0.7, h * 0.12], [w * 0.7, h * 0.86], [w * 0.52, h * 0.9], [w * 0.48, h * 0.9], [w * 0.3, h * 0.86]];
    case "dish":
      return [[0, h * 0.35], [w, h * 0.35], [w, h], [0, h]];
  }
}
export function labwarePaths(kind: LabwareKind, w: number, h: number, fraction: number, liquid: string, stroke: string): { paths: LocalPath[]; clip: LocalClip } {
  const sil = labwareSilhouette(kind, w, h);
  const top = kind === "tube" ? h * 0.1 : kind === "flask" ? h * 0.32 : kind === "syringe" ? h * 0.12 : kind === "dish" ? h * 0.35 : h * 0.04;
  const bottom = kind === "syringe" ? h * 0.9 : h;
  const level = bottom - (bottom - top) * fraction;
  const clip: LocalClip = {
    clip: sil,
    paths: [
      {
        path: rect(-1, level, w + 2, h - level + 1),
        fill: liquid,
        fillPaint: {
          kind: "linear",
          x1: 0,
          y1: level,
          x2: w,
          y2: level,
          stops: [
            { offset: 0, color: tint(liquid, 0.25) },
            { offset: 0.35, color: liquid },
            { offset: 1, color: oklabShift(liquid, -0.14) },
          ],
        },
        stroke: null,
        strokePt: 0.25,
        role: "liquid",
      },
    ],
  };
  const paths: LocalPath[] = [{ path: polyline(sil, true), fill: null, stroke, strokePt: 0.6, role: "outline" }];
  if (kind === "tube") paths.push({ path: rect(w * 0.12, 0, w * 0.76, h * 0.1, 0.4), fill: tint(stroke, 0.55), stroke, strokePt: 0.5, role: "cap" });
  if (kind === "syringe") {
    paths.push({ path: polyline([[w * 0.5, 0], [w * 0.5, h * 0.12]]), fill: null, stroke, strokePt: 0.8, role: "plunger" });
    paths.push({ path: polyline([[w * 0.3, 0], [w * 0.7, 0]]), fill: null, stroke, strokePt: 0.8, role: "thumb" });
    paths.push({ path: polyline([[w * 0.5, h * 0.9], [w * 0.5, h]]), fill: null, stroke, strokePt: 0.4, role: "needle" });
  }
  if (kind === "dish") paths.push({ path: rect(-w * 0.03, h * 0.2, w * 1.06, h * 0.18, 0.5), fill: null, stroke, strokePt: 0.5, role: "lid" });
  return { paths, clip };
}

// ---------------- SBGN Connector Tips (All 9 kinds, 2.2 × 1.5 mm publication scale) ----------------
function tipBasis(tip: Point, from: Point): [number, number] {
  const dx = tip[0] - from[0], dy = tip[1] - from[1];
  const len = Math.hypot(dx, dy) || 1;
  return [dx / len, dy / len];
}

/** Sleek tapered publication arrowhead (2.2 × 1.5 mm default, subtle concave base notch). */
export function arrowHead(tip: Point, from: Point, length = 2.2, width = length * (1.5 / 2.2)): Cmd[] {
  const [ux, uy] = tipBasis(tip, from);
  const bx = tip[0] - ux * length, by = tip[1] - uy * length;
  const nx = tip[0] - ux * (length * 0.84), ny = tip[1] - uy * (length * 0.84);
  const hw = width * 0.5;
  return [
    ["M", tip[0], tip[1]],
    ["L", bx - uy * hw, by + ux * hw],
    ["L", nx, ny],
    ["L", bx + uy * hw, by - ux * hw],
    ["Z"],
  ];
}

/** Open triangle tip (SBGN stimulation & necessary_stimulation). */
export function openTriangleHead(tip: Point, from: Point, length = 2.2, width = length * (1.5 / 2.2)): Cmd[] {
  const [ux, uy] = tipBasis(tip, from);
  const bx = tip[0] - ux * length, by = tip[1] - uy * length;
  const hw = width * 0.5;
  return [
    ["M", tip[0], tip[1]],
    ["L", bx - uy * hw, by + ux * hw],
    ["L", bx + uy * hw, by - ux * hw],
    ["Z"],
  ];
}

/** Diamond tip (SBGN binding = filled, modulation = open). */
export function diamondHead(tip: Point, from: Point, length = 2.2, width = length * (1.5 / 2.2)): Cmd[] {
  const [ux, uy] = tipBasis(tip, from);
  const mx = tip[0] - ux * (length * 0.5), my = tip[1] - uy * (length * 0.5);
  const bx = tip[0] - ux * length, by = tip[1] - uy * length;
  const hw = width * 0.5;
  return [
    ["M", tip[0], tip[1]],
    ["L", mx - uy * hw, my + ux * hw],
    ["L", bx, by],
    ["L", mx + uy * hw, my - ux * hw],
    ["Z"],
  ];
}

/** Perpendicular T-bar tip (SBGN inhibition, or crossbar behind open triangle for necessary_stimulation). */
export function barHead(tip: Point, from: Point, width = 2.2): Cmd[] {
  const [ux, uy] = tipBasis(tip, from);
  const hw = width * 0.55;
  return [
    ["M", tip[0] - uy * hw, tip[1] + ux * hw],
    ["L", tip[0] + uy * hw, tip[1] - ux * hw],
  ];
}

/** Perpendicular crossbar placed cleanly behind an open triangle for SBGN necessary_stimulation. */
export function necessaryBarHead(tip: Point, from: Point, triLen = 2.1, width = 1.9, gap = 0.7): Cmd[] {
  const [ux, uy] = tipBasis(tip, from);
  const cx = tip[0] - ux * (triLen + gap);
  const cy = tip[1] - uy * (triLen + gap);
  const hw = width * 0.5;
  return [
    ["M", cx - uy * hw, cy + ux * hw],
    ["L", cx + uy * hw, cy - ux * hw],
  ];
}
