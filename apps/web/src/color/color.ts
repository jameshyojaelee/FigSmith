// Color science shared by Proof view, Reviewer #2 FIG-004/FIG-008 and Theme Recolor.
// CVD constants: docs/research/05 §2.2 (Viénot 1999 protan/deutan, Brettel 1997 tritan),
// applied in linear sRGB as the schema requires (decode → multiply → clamp → encode).
import type { Hex } from "../scene/types";

export type RGB = [number, number, number]; // 0..1 encoded sRGB

export function hexToRgb(hex: Hex): RGB {
  const n = parseInt(hex.slice(1), 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
}
export function rgbToHex([r, g, b]: RGB): Hex {
  const c = (v: number) => Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16).padStart(2, "0");
  return ("#" + c(r) + c(g) + c(b)).toUpperCase();
}
export const toLinear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
export const toEncoded = (c: number) => (c <= 0.0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - 0.055);

type M3 = [number, number, number, number, number, number, number, number, number];
export const PROTAN: M3 = [0.152286, 1.052583, -0.204868, 0.114503, 0.786281, 0.099216, -0.003882, -0.048116, 1.051998];
export const DEUTAN: M3 = [0.367322, 0.860646, -0.227968, 0.280085, 0.672501, 0.047413, -0.01182, 0.04294, 0.968881];
export const TRITAN_POS: M3 = [1.01354, 0.14268, -0.15622, -0.01181, 0.87561, 0.13619, 0.07707, 0.81208, 0.11085];
export const TRITAN_NEG: M3 = [0.93337, 0.19999, -0.13336, 0.05809, 0.82565, 0.11626, -0.37923, 1.13825, 0.24098];

export type CvdMode = "protanopia" | "deuteranopia" | "tritanopia" | "grayscale";

const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v);
function mulM(m: M3, r: number, g: number, b: number): RGB {
  return [clamp01(m[0] * r + m[1] * g + m[2] * b), clamp01(m[3] * r + m[4] * g + m[5] * b), clamp01(m[6] * r + m[7] * g + m[8] * b)];
}

/** Simulate in linear light; returns linear RGB. */
export function simulateLinear(mode: CvdMode, lr: number, lg: number, lb: number): RGB {
  switch (mode) {
    case "protanopia":
      return mulM(PROTAN, lr, lg, lb);
    case "deuteranopia":
      return mulM(DEUTAN, lr, lg, lb);
    case "tritanopia": {
      const p = 0.34478 * lr - 0.24645 * lg - 0.09833 * lb;
      return mulM(p >= 0 ? TRITAN_POS : TRITAN_NEG, lr, lg, lb);
    }
    case "grayscale": {
      const y = 0.2126 * lr + 0.7152 * lg + 0.0722 * lb;
      return [y, y, y];
    }
  }
}
export function simulateHex(mode: CvdMode, hex: Hex): Hex {
  const [r, g, b] = hexToRgb(hex).map(toLinear) as RGB;
  const s = simulateLinear(mode, r, g, b);
  return rgbToHex([toEncoded(s[0]), toEncoded(s[1]), toEncoded(s[2])]);
}

/** Apply a proof transform to RGBA pixels in place (inside paper bounds only, by caller). */
export function proofPixels(mode: CvdMode, data: Uint8ClampedArray): void {
  const lut = new Float32Array(256);
  for (let i = 0; i < 256; i++) lut[i] = toLinear(i / 255);
  for (let i = 0; i < data.length; i += 4) {
    const s = simulateLinear(mode, lut[data[i]], lut[data[i + 1]], lut[data[i + 2]]);
    data[i] = Math.round(toEncoded(s[0]) * 255);
    data[i + 1] = Math.round(toEncoded(s[1]) * 255);
    data[i + 2] = Math.round(toEncoded(s[2]) * 255);
  }
}

/** CMYK soft-proof estimate: high RGB chroma mask (max−min ≥ 0.80). Not a gamut check. */
export function highChromaMask(data: Uint8ClampedArray, w: number, h: number): Uint8Array {
  const mask = new Uint8Array(w * h);
  for (let i = 0, p = 0; p < w * h; i += 4, p++) {
    const mx = Math.max(data[i], data[i + 1], data[i + 2]);
    const mn = Math.min(data[i], data[i + 1], data[i + 2]);
    mask[p] = mx - mn >= 204 ? 1 : 0; // 0.80 × 255 = 204
  }
  return mask;
}

// ---- CIE Lab (D65) + CIEDE2000 ----
export function hexToLab(hex: Hex): [number, number, number] {
  const [r, g, b] = hexToRgb(hex).map(toLinear);
  return linearToLab(r, g, b);
}
export function linearToLab(r: number, g: number, b: number): [number, number, number] {
  const x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047;
  const y = 0.2126729 * r + 0.7151522 * g + 0.072175 * b;
  const z = (0.0193339 * r + 0.119192 * g + 0.9503041 * b) / 1.08883;
  const f = (t: number) => (t > 216 / 24389 ? Math.cbrt(t) : (24389 / 27 * t + 16) / 116);
  const fx = f(x), fy = f(y), fz = f(z);
  return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)];
}
export function deltaE2000(l1: [number, number, number], l2: [number, number, number]): number {
  const [L1, a1, b1] = l1, [L2, a2, b2] = l2;
  const rad = Math.PI / 180;
  const C1 = Math.hypot(a1, b1), C2 = Math.hypot(a2, b2);
  const Cb = (C1 + C2) / 2;
  const G = 0.5 * (1 - Math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)));
  const a1p = (1 + G) * a1, a2p = (1 + G) * a2;
  const C1p = Math.hypot(a1p, b1), C2p = Math.hypot(a2p, b2);
  const h = (b: number, a: number) => {
    if (a === 0 && b === 0) return 0;
    const v = Math.atan2(b, a) / rad;
    return v >= 0 ? v : v + 360;
  };
  const h1p = h(b1, a1p), h2p = h(b2, a2p);
  const dLp = L2 - L1, dCp = C2p - C1p;
  let dhp = 0;
  if (C1p * C2p !== 0) {
    dhp = h2p - h1p;
    if (dhp > 180) dhp -= 360;
    else if (dhp < -180) dhp += 360;
  }
  const dHp = 2 * Math.sqrt(C1p * C2p) * Math.sin((dhp * rad) / 2);
  const Lbp = (L1 + L2) / 2, Cbp = (C1p + C2p) / 2;
  let hbp = h1p + h2p;
  if (C1p * C2p !== 0) {
    if (Math.abs(h1p - h2p) > 180) hbp = h1p + h2p < 360 ? (hbp + 360) / 2 : (hbp - 360) / 2;
    else hbp /= 2;
  }
  const T = 1 - 0.17 * Math.cos((hbp - 30) * rad) + 0.24 * Math.cos(2 * hbp * rad) + 0.32 * Math.cos((3 * hbp + 6) * rad) - 0.2 * Math.cos((4 * hbp - 63) * rad);
  const dTheta = 30 * Math.exp(-(((hbp - 275) / 25) ** 2));
  const Rc = 2 * Math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7));
  const Sl = 1 + (0.015 * (Lbp - 50) ** 2) / Math.sqrt(20 + (Lbp - 50) ** 2);
  const Sc = 1 + 0.045 * Cbp, Sh = 1 + 0.015 * Cbp * T;
  const Rt = -Math.sin(2 * dTheta * rad) * Rc;
  return Math.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh));
}
export function relLuminance(hex: Hex): number {
  const [r, g, b] = hexToRgb(hex).map(toLinear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
export function contrastRatio(a: Hex, b: Hex): number {
  const la = relLuminance(a), lb = relLuminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}
export function isRed(hex: Hex): boolean {
  const [r, g, b] = hexToRgb(hex);
  return r >= 0.7 && g <= 0.25 && b <= 0.25;
}
export function isGreen(hex: Hex): boolean {
  const [r, g, b] = hexToRgb(hex);
  return g >= 0.65 && r <= 0.25 && b <= 0.25;
}

// ---- Oklab (Theme Recolor tonal ramps) ----
export function hexToOklab(hex: Hex): [number, number, number] {
  const [r, g, b] = hexToRgb(hex).map(toLinear);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
export function oklabToHex([L, a, b]: [number, number, number]): Hex {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s;
  const g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s;
  const bb = -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s;
  return rgbToHex([toEncoded(clamp01(r)), toEncoded(clamp01(g)), toEncoded(clamp01(bb))]);
}
/** Perceptual lighten (+) / darken (−) in Oklab L with chroma easing toward the extremes. */
export function oklabShift(hex: Hex, dL: number): Hex {
  const [L, a, b] = hexToOklab(hex);
  const nl = Math.max(0, Math.min(1, L + dL));
  const ease = dL > 0 ? 1 - Math.min(0.6, dL) : 1;
  return oklabToHex([nl, a * ease, b * ease]);
}
