// Pure analytical easing functions for deterministic motion evaluation.
// Every easing clamps input u to [0, 1] and guarantees exact f(0) === 0 and f(1) === 1.
import type { MotionEasing } from "./types";

export function clamp01(u: number): number {
  if (!Number.isFinite(u) || u <= 0) return 0;
  if (u >= 1) return 1;
  return u;
}

export function clamp(v: number, lo: number, hi: number): number {
  const hiSafe = hi < lo ? lo : hi;
  if (!Number.isFinite(v) || v <= lo) return lo;
  if (v >= hiSafe) return hiSafe;
  return v;
}

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

export function linear(u: number): number {
  return clamp01(u);
}

/** Cubic ease-out: 1 - (1 - u)^3 */
export function easeOut(u: number): number {
  const t = clamp01(u);
  const inv = 1 - t;
  return 1 - inv * inv * inv;
}

/** Quartic ease-out: 1 - (1 - u)^4 */
export function quartOut(u: number): number {
  const t = clamp01(u);
  const inv = 1 - t;
  const inv2 = inv * inv;
  return 1 - inv2 * inv2;
}

/** Quintic ease-out: 1 - (1 - u)^5 */
export function quintOut(u: number): number {
  const t = clamp01(u);
  const inv = 1 - t;
  return 1 - inv * inv * inv * inv * inv;
}

/** C1 smoothstep: u^2 * (3 - 2u) */
export function smoothstep(u: number): number {
  const t = clamp01(u);
  return t * t * (3 - 2 * t);
}

/** C2 smootherstep: u^3 * (u * (6u - 15) + 10) */
export function smootherstep(u: number): number {
  const t = clamp01(u);
  return t * t * t * (t * (6 * t - 15) + 10);
}

/** Cubic ease-in-out */
export function cubicInOut(u: number): number {
  const t = clamp01(u);
  return t < 0.5 ? 4 * t * t * t : 1 - ((-2 * t + 2) ** 3) / 2;
}

/** Canonical ease_in_out matching exact C1 zero-derivative endpoints. */
export function easeInOut(u: number): number {
  return smoothstep(u);
}

// Closed-form normalized underdamped harmonic oscillator (zeta = 0.72, omega = 11.5).
// Produces ~3.8% tactile overshoot peaking near u ~= 0.39 and settling to exact 1.0 at u = 1.
const SPRING_ZETA = 0.72;
const SPRING_OMEGA = 11.5;
const SPRING_SQRT = Math.sqrt(1 - SPRING_ZETA * SPRING_ZETA);
const SPRING_OMEGA_D = SPRING_OMEGA * SPRING_SQRT;
const SPRING_SIN_COEFF = SPRING_ZETA / SPRING_SQRT;

function springRaw(t: number): number {
  const decay = Math.exp(-SPRING_ZETA * SPRING_OMEGA * t);
  const angle = SPRING_OMEGA_D * t;
  return 1 - decay * (Math.cos(angle) + SPRING_SIN_COEFF * Math.sin(angle));
}

const SPRING_AT_1 = springRaw(1);

export function spring(u: number): number {
  if (!Number.isFinite(u) || u <= 0) return 0;
  if (u >= 1) return 1;
  return springRaw(u) / SPRING_AT_1;
}

export function evalEasing(easing: MotionEasing, u: number): number {
  switch (easing) {
    case "linear":
      return linear(u);
    case "ease_out":
      return easeOut(u);
    case "ease_in_out":
      return easeInOut(u);
    case "spring":
      return spring(u);
  }
}
