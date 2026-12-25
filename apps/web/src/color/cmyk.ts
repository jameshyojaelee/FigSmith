// Device-independent heuristic CMYK conversion and perceptual Oklab press-gamut
// soft-proofing approximation (modeled on ISO Coated v2 / FOGRA39 & SWOP v2 press inks).
// Note: `rgbToCmyk` / `cmykToHex` use standard device-independent subtractive CMYK
// formulas (not an ICC profile transform), and `simulateCmykSoftProof` projects onto a
// convex coated-CMYK Oklab gamut hull approximation (not an ICC 3D LUT).

import { roundAway } from "../scene/canonical";
import type { FigSmithDocV1, Hex, Id } from "../scene/types";
import { extractDocumentColors } from "../state/proActions";
import { hexToOklab, hexToRgb, oklabToHex, rgbToHex } from "./color";

export type Cmyk = {
  c: number; // 0..100
  m: number; // 0..100
  y: number; // 0..100
  k: number; // 0..100
};

export type CmykSoftProofResult = {
  proofHex: Hex;
  outOfGamut: boolean;
  deltaE: number;
};

export type DocumentCmykGamutFinding = {
  hex: Hex;
  proofHex: Hex;
  deltaE: number;
  nodeIds: Id[];
};

const OUT_OF_GAMUT_DELTA_E = 0.04;
// Lightness weight during constant-hue convex-hull projection: preserves chroma richness
// while keeping projection strictly monotonic in input chroma at every hue/lightness.
const PROOF_LIGHTNESS_WEIGHT = 0.5;

function clampPct(v: number): number {
  if (!Number.isFinite(v)) return 0;
  return v < 0 ? 0 : v > 100 ? 100 : v;
}

/**
 * Convert `#RRGGBB` sRGB hex to device-independent heuristic CMYK percentages in `[0, 100]`.
 * Uses the standard naive subtractive CMYK formula (not an ICC profile conversion).
 */
export function rgbToCmyk(hex: Hex): Cmyk {
  const [r, g, b] = hexToRgb(hex);
  const k = 1 - Math.max(r, g, b);
  if (k >= 1 - 1e-9) {
    return { c: 0, m: 0, y: 0, k: 100 };
  }
  const denom = 1 - k;
  const c = ((1 - r - k) / denom) * 100;
  const m = ((1 - g - k) / denom) * 100;
  const y = ((1 - b - k) / denom) * 100;
  return {
    c: roundAway(clampPct(c), 2),
    m: roundAway(clampPct(m), 2),
    y: roundAway(clampPct(y), 2),
    k: roundAway(clampPct(k * 100), 2),
  };
}

/**
 * Convert device-independent heuristic CMYK percentages (`0..100`) to uppercase `#RRGGBB` sRGB hex.
 * Uses the standard naive subtractive CMYK inverse (not an ICC profile conversion).
 */
export function cmykToHex(cmyk: Cmyk): Hex {
  const c = clampPct(cmyk.c) / 100;
  const m = clampPct(cmyk.m) / 100;
  const y = clampPct(cmyk.y) / 100;
  const k = clampPct(cmyk.k) / 100;
  const r = (1 - c) * (1 - k);
  const g = (1 - m) * (1 - k);
  const b = (1 - y) * (1 - k);
  return rgbToHex([r, g, b]);
}

// ---- Coated-CMYK Perceptual Press-Gamut Hull in Oklab (Approximation, not an ICC LUT) ----
// Convex Oklab gamut ring formed by the 6 coated-paper offset lithography primary/secondary
// ink cusps (Red M+Y, Yellow Y, Green C+Y, Cyan C, Blue C+M, Magenta M) plus intermediate
// coated-press gamut boundary vertices (Orange 50M+100Y, Pure 100Y, Violet 50C+100M) so
// all 6 process primaries lie on/inside the convex hull and yellow gamut mapping is monotonic.
type HullVertex = { L: number; a: number; b: number; C: number; h: number };

const COATED_GAMUT_VERTICES: Hex[] = [
  "#E32420", // M + Y (Process Red)
  "#F39200", // 50M + 100Y (Process Orange)
  "#FFEC00", // Warm Process Yellow (100Y + trace M)
  "#FFF900", // Pure Process Yellow (100Y)
  "#009944", // C + Y (Process Green)
  "#009FE3", // C     (Process Cyan)
  "#2B3990", // C + M (Process Blue)
  "#8C4EA3", // 50C + 100M (Process Violet)
  "#E5007E", // M     (Process Magenta)
];

const HULL_VERTICES: HullVertex[] = COATED_GAMUT_VERTICES.map((hex) => {
  const [L, a, b] = hexToOklab(hex);
  const C = Math.hypot(a, b);
  const h = ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360;
  return { L, a, b, C, h };
}).sort((x, y) => x.h - y.h);

/**
 * Intersect the constant-hue ray at `hRad` with the convex Oklab `(a, b, L)` hull ring
 * to obtain the exact coated-CMYK gamut cusp `(C, L)` at that hue.
 */
function pressCuspAtHue(hRad: number): { L: number; C: number } {
  const ux = Math.cos(hRad);
  const uy = Math.sin(hRad);
  const n = HULL_VERTICES.length;
  for (let i = 0; i < n; i++) {
    const p = HULL_VERTICES[i];
    const q = HULL_VERTICES[(i + 1) % n];
    const dx = q.a - p.a;
    const dy = q.b - p.b;
    const det = ux * -dy - uy * -dx;
    if (Math.abs(det) < 1e-12) continue;
    const s = (p.a * -dy - p.b * -dx) / det;
    const t = (ux * p.b - uy * p.a) / det;
    if (s > 0 && t >= -1e-9 && t <= 1 + 1e-9) {
      const tc = Math.max(0, Math.min(1, t));
      return { L: p.L + (q.L - p.L) * tc, C: s };
    }
  }
  return { L: HULL_VERTICES[0].L, C: HULL_VERTICES[0].C };
}

/** Maximum reproducible Oklab chroma at lightness `L` on the convex `(C, L)` slice at `hRad`. */
function maxPressChroma(L: number, cusp: { L: number; C: number }): number {
  if (L <= 0 || L >= 1) return 0;
  return L <= cusp.L ? cusp.C * (L / cusp.L) : cusp.C * ((1 - L) / (1 - cusp.L));
}

/** Weighted nearest-point projection of `(C, L)` onto segment `(ax, ay) -> (bx, by)` in `(C, L)`. */
function projectOntoSegmentWeighted(
  C: number,
  L: number,
  ax: number,
  ay: number,
  bx: number,
  by: number,
  wL: number,
): [number, number] {
  const dx = bx - ax;
  const dy = (by - ay) * wL;
  const px = C - ax;
  const py = (L - ay) * wL;
  const len2 = dx * dx + dy * dy;
  const t = len2 > 0 ? Math.max(0, Math.min(1, (px * dx + py * dy) / len2)) : 0;
  return [ax + t * (bx - ax), ay + t * (by - ay)];
}

/**
 * Perceptual Oklab coated-CMYK soft-proofing approximation (not an ICC LUT).
 * Projects out-of-gamut colors monotonically along constant Oklab hue onto the convex
 * coated-CMYK gamut hull, flagging `outOfGamut` when Oklab `deltaE > 0.04`.
 */
export function simulateCmykSoftProof(hex: Hex): CmykSoftProofResult {
  const upper = hex.toUpperCase();
  const orig = hexToOklab(upper);
  const [L, a, b] = orig;
  const C = Math.hypot(a, b);

  if (C < 1e-6) {
    return { proofHex: upper, outOfGamut: false, deltaE: 0 };
  }

  const hRad = Math.atan2(b, a);
  const cusp = pressCuspAtHue(hRad);
  const cMax = maxPressChroma(L, cusp);

  if (C <= cMax + 1e-6) {
    return { proofHex: upper, outOfGamut: false, deltaE: 0 };
  }

  // Constant-hue nearest-point projection onto the convex gamut triangle (0,0)-(cusp.C,cusp.L)-(0,1).
  // Guaranteed monotonically non-decreasing in proof chroma as input saturation increases.
  const [uc, ul] = projectOntoSegmentWeighted(C, L, cusp.C, cusp.L, 0, 1, PROOF_LIGHTNESS_WEIGHT);
  const [lc, ll] = projectOntoSegmentWeighted(C, L, 0, 0, cusp.C, cusp.L, PROOF_LIGHTNESS_WEIGHT);
  const du = Math.hypot(C - uc, (L - ul) * PROOF_LIGHTNESS_WEIGHT);
  const dl = Math.hypot(C - lc, (L - ll) * PROOF_LIGHTNESS_WEIGHT);
  const [pC, pL] = du <= dl ? [uc, ul] : [lc, ll];

  const proofHex = oklabToHex([pL, Math.cos(hRad) * pC, Math.sin(hRad) * pC]);
  const proofLab = hexToOklab(proofHex);
  const rawDeltaE = Math.hypot(
    orig[0] - proofLab[0],
    orig[1] - proofLab[1],
    orig[2] - proofLab[2],
  );
  const deltaE = roundAway(rawDeltaE, 4);

  return {
    proofHex,
    outOfGamut: rawDeltaE > OUT_OF_GAMUT_DELTA_E,
    deltaE,
  };
}

/**
 * Audit every distinct effective color in a FigSmith document (including `doc.symbols`
 * and effective studio icon theme slots) against the coated-CMYK Oklab press-gamut
 * approximation, returning all out-of-gamut colors sorted by severity (`deltaE` desc).
 */
export function auditDocumentCmykGamut(doc: FigSmithDocV1): DocumentCmykGamutFinding[] {
  const entries = extractDocumentColors(doc);
  const findings: DocumentCmykGamutFinding[] = [];

  for (const entry of entries) {
    const proof = simulateCmykSoftProof(entry.hex);
    if (proof.outOfGamut) {
      findings.push({
        hex: entry.hex,
        proofHex: proof.proofHex,
        deltaE: proof.deltaE,
        nodeIds: entry.nodeIds,
      });
    }
  }

  return findings.sort((a, b) => b.deltaE - a.deltaE || (a.hex < b.hex ? -1 : a.hex > b.hex ? 1 : 0));
}
