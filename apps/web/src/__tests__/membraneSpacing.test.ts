import { describe, expect, it } from "vitest";
import { membraneRenderOps } from "../bio/primitives";
import { lineSpine } from "../scene/factory";
import { sampleSpine } from "../scene/geometry";
import type { Dock, Point, Spine } from "../scene/types";

const ring: Spine = {
  start: [3, 0],
  segments: [
    { c1: [3, 1.657], c2: [1.657, 3], end: [0, 3] },
    { c1: [-1.657, 3], c2: [-3, 1.657], end: [-3, 0] },
    { c1: [-3, -1.657], c2: [-1.657, -3], end: [0, -3] },
    { c1: [1.657, -3], c2: [3, -1.657], end: [3, 0] },
  ],
  closed: true,
};
const circumference = sampleSpine(ring, 64).length;
const dock = (t: number, gapMm: number): Dock => ({ iconId: "dock", side: "left", t, gapMm });

describe.each(["editorial", "studio"])("%s bilayer spacing", (style) => {
  function centers(spine: Spine, docks: Dock[] = []): Point[] {
    const params = { spine, docks, thicknessMm: spine.closed ? 2.3 : 5, headRadiusMm: 0.55, spacingMm: 1.3 };
    const ops = membraneRenderOps(params, "#4B93B2", "#CBD5E1", style === "editorial");
    const heads: Point[] = [];
    for (const op of ops) {
      if (op.kind !== "path" || op.path.role !== "head") continue;
      const start = op.path.path[0];
      if (start[0] !== "M") throw new Error("Expected a circular head");
      heads.push([start[1] - params.headRadiusMm, start[2]]);
    }
    expect(ops.find((op) => op.kind === "clip")?.paths.length ?? 0).toBe(2 * heads.length);
    return heads;
  }

  it.each([
    [3.3, [0, 1.65, 3.3]], // Three intervals would trigger alternating collision skips.
    [3.6, [0, 1.2, 2.4, 3.6]], // Rounding up is safe here.
    [3.9, [0, 1.3, 2.6, 3.9]],
  ] as const)("fills both rows of a %s mm line evenly", (length, expected) => {
    const points = centers(lineSpine(length));
    for (const sign of [-1, 1]) {
      const row = points.filter(([, y]) => Math.sign(y) === sign);
      expect(row.map(([x]) => Number(x.toFixed(6)))).toEqual(expected);
    }
  });

  it("reserves a narrow gap between regular 0.2 mm samples", () => {
    const points = centers(lineSpine(13), [dock(0.5, 0.1)]);
    expect(points.some(([x]) => Math.abs(x - 6.5) <= 0.05)).toBe(false);
  });

  it("keeps an uninterrupted ring closed without a duplicate at the seam", () => {
    const points = centers(ring);
    expect(points).toHaveLength(29);
    expect(points.filter(([x, y]) => x > 0 && Math.abs(y) < 0.1)).toHaveLength(2);
  });

  it.each([0, 0.46])("spaces each row continuously between both edges of a gap at t=%s", (t) => {
    const points = centers(ring, [dock(t, 4)]);
    const turn = 2 * Math.PI;
    const halfGap = (2 / circumference) * turn;
    for (const inner of [true, false]) {
      const angles = points.filter(([x, y]) => (Math.hypot(x, y) < 3) === inner)
        .map(([x, y]) => (Math.atan2(y, x) - t * turn + turn) % turn)
        .sort((a, b) => a - b);
      // The first sample beyond either edge is at most one 0.2 mm step away.
      for (const distance of [angles[0], turn - angles[angles.length - 1]]) {
        expect(distance).toBeGreaterThanOrEqual(halfGap);
        expect(distance).toBeLessThan(halfGap + 0.08);
      }
      const steps = angles.slice(1).map((angle, i) => angle - angles[i]);
      expect(Math.max(...steps) - Math.min(...steps)).toBeLessThan(0.02);
    }
  });

  it.each([circumference, 20])("reserves a full turn for a %s mm gap", (gap) => {
    expect(centers(ring, [dock(0.5, gap)])).toEqual([]);
  });
});
