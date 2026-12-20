// Parametric Bio-Brush geometry (TypeScript preview path).
// Mirrors the figsmith-bio contract in docs/SCENE_SCHEMA_V1.md §3: physical mm,
// arc-length spacing, fixed B-DNA constants (130° minor-groove phase, 10.5 bp/turn).
// When figsmith-wasm exposes `frame`, the Rust expansion replaces these paths.
import { atLength, PLATE_ASPECT, sampleSpine } from "../scene/geometry";
import type { Cmd, Dock, LabwareKind, PlateFormat, Point, Spine, Well } from "../scene/types";

export type LocalPath = { path: Cmd[]; fill: string | null; stroke: string | null; strokePt: number; dash?: number[]; role?: string };
export type LocalClip = { clip: Point[]; paths: LocalPath[] };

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

// ---------------- Lipid bilayer ----------------
export type MembraneParams = { spine: Spine; thicknessMm: number; headRadiusMm: number; spacingMm: number; docks: Dock[] };

export function membranePaths(m: MembraneParams, head: string, tail: string): LocalPath[] {
  const s = sampleSpine(m.spine, 64);
  const L = s.length;
  const half = m.thicknessMm / 2;
  const r = m.headRadiusMm;
  const gaps = m.docks.map((d) => [d.t * L - d.gapMm / 2, d.t * L + d.gapMm / 2] as const);
  const inGap = (d: number) =>
    gaps.some(([a, b]) => (m.spine.closed ? inWrapped(d, a, b, L) : d >= a && d <= b));
  const out: LocalPath[] = [];
  // Hydrophobic core band (between tail tips) — drawn first, very light.
  const coreA: Point[] = [], coreB: Point[] = [];
  const steps = Math.max(8, Math.ceil(L / 0.5));
  for (let i = 0; i <= steps; i++) {
    const { p, t } = atLength(s, (i / steps) * L);
    const n: Point = [-t[1], t[0]];
    coreA.push([p[0] + n[0] * half * 0.55, p[1] + n[1] * half * 0.55]);
    coreB.push([p[0] - n[0] * half * 0.55, p[1] - n[1] * half * 0.55]);
  }
  out.push({ path: polyline([...coreA, ...coreB.reverse()], true), fill: tint(tail, 0.82), stroke: null, strokePt: 0.25, role: "core" });
  const tails: Cmd[] = [];
  const heads: Cmd[] = [];
  const count = Math.max(1, Math.floor(L / m.spacingMm));
  for (let i = 0; i <= count; i++) {
    const d = (i / count) * L;
    if (m.spine.closed && i === count) break;
    if (inGap(d)) continue;
    const { p, t } = atLength(s, d);
    const n: Point = [-t[1], t[0]];
    for (const side of [1, -1]) {
      const hc: Point = [p[0] + n[0] * side * (half - r), p[1] + n[1] * side * (half - r)];
      heads.push(...circle(hc[0], hc[1], r));
      const sway = 0.28 * r;
      for (const o of [-0.45, 0.45]) {
        const sx = hc[0] + t[0] * o * r - n[0] * side * r * 0.9;
        const sy = hc[1] + t[1] * o * r - n[1] * side * r * 0.9;
        const ex = p[0] + t[0] * (o * r + sway * side) + n[0] * side * half * 0.08;
        const ey = p[1] + t[1] * (o * r + sway * side) + n[1] * side * half * 0.08;
        tails.push(["M", sx, sy], ["L", ex, ey]);
      }
    }
  }
  const tailPt = Math.max(0.25, Math.min(0.8, r * 1.1 / 0.3528));
  out.push({ path: tails, fill: null, stroke: tail, strokePt: tailPt, role: "tails" });
  out.push({ path: heads, fill: head, stroke: darker(head), strokePt: 0.3, role: "heads" });
  return out;
}
function inWrapped(d: number, a: number, b: number, L: number) {
  const norm = (x: number) => ((x % L) + L) % L;
  const na = norm(a), nb = norm(b), nd = norm(d);
  return na <= nb ? nd >= na && nd <= nb : nd >= na || nd <= nb;
}
export function darker(hex: string, f = 0.28): string {
  const n = parseInt(hex.slice(1), 16);
  const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => Math.round(c * (1 - f)));
  return "#" + ch.map((c) => c.toString(16).padStart(2, "0")).join("").toUpperCase();
}

/** Point, tangent and left normal at fraction t along a spine (for docking). */
export function spineFrame(sp: Spine, t: number): { p: Point; tangent: Point; normal: Point; length: number } {
  const s = sampleSpine(sp, 64);
  const { p, t: tan } = atLength(s, t * s.length);
  return { p, tangent: tan, normal: [-tan[1], tan[0]], length: s.length };
}

// ---------------- B-DNA ----------------
export const DNA_PHASE_DEG = 130;
export const DNA_BP_PER_TURN = 10.5;

export function dnaPaths(sp: Spine, pitchMm: number, amplitudeMm: number, rungs: boolean, strandA: string, strandB: string): LocalPath[] {
  const s = sampleSpine(sp, 64);
  const L = s.length;
  const steps = Math.max(16, Math.ceil((L / pitchMm) * 48));
  const a: Point[] = [], b: Point[] = [];
  const at = (d: number, phaseDeg: number): Point => {
    const { p, t } = atLength(s, d);
    const n: Point = [-t[1], t[0]];
    const off = amplitudeMm * Math.sin(((360 * d) / pitchMm + phaseDeg) * (Math.PI / 180));
    return [p[0] + n[0] * off, p[1] + n[1] * off];
  };
  for (let i = 0; i <= steps; i++) {
    const d = (i / steps) * L;
    a.push(at(d, 0));
    b.push(at(d, DNA_PHASE_DEG));
  }
  const out: LocalPath[] = [];
  out.push({ path: polyline(b), fill: null, stroke: strandB, strokePt: Math.max(0.6, amplitudeMm * 1.1), role: "strandB" });
  if (rungs) {
    const step = pitchMm / DNA_BP_PER_TURN;
    const cmds: Cmd[] = [];
    for (let d = step / 2; d < L; d += step) {
      const p = at(d, 0), q = at(d, DNA_PHASE_DEG);
      cmds.push(["M", p[0], p[1]], ["L", q[0], q[1]]);
    }
    out.push({ path: cmds, fill: null, stroke: "#94A3B8", strokePt: Math.max(0.35, amplitudeMm * 0.45), role: "rungs" });
  }
  out.push({ path: polyline(a), fill: null, stroke: strandA, strokePt: Math.max(0.6, amplitudeMm * 1.1), role: "strandA" });
  return out;
}

// ---------------- Microplate ----------------
export const PLATE_GRID: Record<PlateFormat, [number, number]> = { 6: [2, 3], 12: [3, 4], 24: [4, 6], 48: [6, 8], 96: [8, 12], 384: [16, 24] };

export function wellCenters(format: PlateFormat, widthMm: number): { r: number; pts: Point[]; rows: number; cols: number } {
  const [rows, cols] = PLATE_GRID[format];
  const h = widthMm * PLATE_ASPECT;
  const mx = widthMm * 0.1, my = h * 0.12;
  const pitch = Math.min((widthMm - 2 * mx) / cols, (h - 2 * my) / rows);
  const x0 = (widthMm - pitch * cols) / 2 + pitch / 2;
  const y0 = (h - pitch * rows) / 2 + pitch / 2;
  const pts: Point[] = [];
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) pts.push([x0 + c * pitch, y0 + r * pitch]);
  return { r: pitch * 0.39, pts, rows, cols };
}
export function wellLabel(i: number, format: PlateFormat): string {
  const cols = PLATE_GRID[format][1];
  return String.fromCharCode(65 + Math.floor(i / cols)) + String((i % cols) + 1);
}

export function platePaths(format: PlateFormat, widthMm: number, wells: Well[], resolveFill: (w: Well) => string | null, stroke: string): LocalPath[] {
  const h = widthMm * PLATE_ASPECT;
  const out: LocalPath[] = [
    { path: rect(0, 0, widthMm, h, Math.min(3, widthMm * 0.03)), fill: "#F8FAFC", stroke, strokePt: 0.6, role: "body" },
  ];
  const { r, pts } = wellCenters(format, widthMm);
  const blank: Cmd[] = [];
  const marks: Cmd[] = [];
  pts.forEach((p, i) => {
    const w = wells[i];
    if (!w || w.status === "missing") {
      blank.push(...circle(p[0], p[1], r));
      return;
    }
    if (w.status === "ok") {
      out.push({ path: circle(p[0], p[1], r), fill: resolveFill(w), stroke: null, strokePt: 0.25 });
      return;
    }
    blank.push(...circle(p[0], p[1], r));
    if (w.status === "overflow") {
      for (const o of [-0.5, 0, 0.5]) marks.push(["M", p[0] - r * 0.7 + o * r, p[1] + r * 0.7], ["L", p[0] + r * 0.7 + o * r, p[1] - r * 0.7]);
    } else {
      marks.push(["M", p[0] - r * 0.6, p[1] - r * 0.6], ["L", p[0] + r * 0.6, p[1] + r * 0.6], ["M", p[0] + r * 0.6, p[1] - r * 0.6], ["L", p[0] - r * 0.6, p[1] + r * 0.6]);
    }
  });
  if (blank.length) out.push({ path: blank, fill: "#FFFFFF", stroke: "#94A3B8", strokePt: 0.3, role: "blank" });
  if (marks.length) out.push({ path: marks, fill: null, stroke: "#475569", strokePt: 0.35, role: "marks" });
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
  const clip: LocalClip = { clip: sil, paths: [{ path: rect(-1, level, w + 2, h - level + 1), fill: liquid, stroke: null, strokePt: 0.25, role: "liquid" }] };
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

// ---------------- SBGN connector tips ----------------
export function arrowHead(tip: Point, from: Point, size: number): Cmd[] {
  const dx = tip[0] - from[0], dy = tip[1] - from[1];
  const len = Math.hypot(dx, dy) || 1;
  const ux = dx / len, uy = dy / len;
  const bx = tip[0] - ux * size, by = tip[1] - uy * size;
  return [["M", tip[0], tip[1]], ["L", bx - uy * size * 0.5, by + ux * size * 0.5], ["L", bx + uy * size * 0.5, by - ux * size * 0.5], ["Z"]];
}
export function barHead(tip: Point, from: Point, size: number): Cmd[] {
  const dx = tip[0] - from[0], dy = tip[1] - from[1];
  const len = Math.hypot(dx, dy) || 1;
  const ux = dx / len, uy = dy / len;
  return [["M", tip[0] - uy * size * 0.6, tip[1] + ux * size * 0.6], ["L", tip[0] + uy * size * 0.6, tip[1] - ux * size * 0.6]];
}
