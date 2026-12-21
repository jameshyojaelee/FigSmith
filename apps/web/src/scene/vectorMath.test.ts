import { describe, expect, it } from "vitest";
import {
  anchorsToSvgPathD,
  booleanPaths,
  booleanPathsMulti,
  buildArrowPath,
  buildBracketPath,
  buildCalloutPath,
  buildEllipsePath,
  buildPolygonPath,
  buildRectPath,
  buildRoundedRectPath,
  buildStarPath,
  evalCubic,
  evalCubicTangent,
  fitSmoothCubicPath,
  flipAnchors,
  hitTestAnchorsAndHandles,
  hitTestPath,
  insertAnchorOnPath,
  nearestPointOnCubic,
  parseSvgPathD,
  parseSvgSubpathsD,
  pathBoundsMm,
  polygonSignedArea,
  rotateAnchors,
  roundMm,
  samplePathPoints,
  scaleAnchors,
  simplifyPolylineDP,
  splitCubicAt,
  toggleAnchorSmooth,
  translateAnchors,
  type PathAnchor,
  type Vec2,
  type VectorPathNodeSpec,
} from "./vectorMath";

function enclosedArea(anchors: readonly PathAnchor[]): number {
  const pts = samplePathPoints(anchors, true, 32);
  if (pts.length > 1) pts.pop(); // drop closing duplicate
  return Math.abs(polygonSignedArea(pts));
}

describe("vectorMath — cubic Bézier evaluation, sampling & tight bounds", () => {
  it("evaluates endpoints, midpoint, and derivative of a cubic Bézier exactly", () => {
    const p0: Vec2 = [0, 0];
    const c1: Vec2 = [10, -12];
    const c2: Vec2 = [20, -12];
    const p3: Vec2 = [30, 0];

    expect(evalCubic(p0, c1, c2, p3, 0)).toEqual([0, 0]);
    expect(evalCubic(p0, c1, c2, p3, 1)).toEqual([30, 0]);
    const mid = evalCubic(p0, c1, c2, p3, 0.5);
    expect(mid[0]).toBeCloseTo(15, 6);
    expect(mid[1]).toBeCloseTo(-9, 6); // 0.75 * (-12)

    const tan = evalCubicTangent(p0, c1, c2, p3, 0.5);
    expect(tan[0]).toBeGreaterThan(0);
    expect(tan[1]).toBeCloseTo(0, 6); // horizontal tangent at arch apex
  });

  it("computes exact analytical tight bounds (not loose control-point hull)", () => {
    const arch: PathAnchor[] = [
      { x: 0, y: 0, outX: 10, outY: -12, smooth: true },
      { x: 30, y: 0, inX: 20, inY: -12, smooth: true },
    ];
    const b = pathBoundsMm(arch, false);
    expect(b.x).toBeCloseTo(0, 6);
    expect(b.y).toBeCloseTo(-9, 6); // tight curve apex, not -12 control hull
    expect(b.w).toBeCloseTo(30, 6);
    expect(b.h).toBeCloseTo(9, 6);

    expect(pathBoundsMm([], false)).toEqual({ x: 0, y: 0, w: 0, h: 0 });
  });

  it("samples straight and curved paths cleanly", () => {
    const rect = buildRectPath(20, 10);
    const pts = samplePathPoints(rect, true, 16);
    // Straight segments emit minimal vertices (4 corners + closing point)
    expect(pts.length).toBe(5);
    expect(pts[0]).toEqual([0, 0]);
    expect(pts[4]).toEqual([0, 0]);

    const ellipse = buildEllipsePath(20, 10);
    const ePts = samplePathPoints(ellipse, true, 16);
    expect(ePts.length).toBe(1 + 4 * 16);
  });

  it("de Casteljau splitCubicAt and insertAnchorOnPath preserve exact curve shape", () => {
    const p0: Vec2 = [0, 0];
    const c1: Vec2 = [4, -10];
    const c2: Vec2 = [16, 12];
    const p3: Vec2 = [24, 2];

    const split = splitCubicAt(p0, c1, c2, p3, 0.35);
    const direct = evalCubic(p0, c1, c2, p3, 0.35);
    expect(split.point[0]).toBeCloseTo(direct[0], 9);
    expect(split.point[1]).toBeCloseTo(direct[1], 9);

    // Points on left(u) match original(0.35*u) and right(u) match original(0.35 + 0.65*u)
    for (const u of [0.2, 0.5, 0.8]) {
      const l = evalCubic(...split.left, u);
      const origL = evalCubic(p0, c1, c2, p3, 0.35 * u);
      expect(l[0]).toBeCloseTo(origL[0], 9);
      expect(l[1]).toBeCloseTo(origL[1], 9);

      const r = evalCubic(...split.right, u);
      const origR = evalCubic(p0, c1, c2, p3, 0.35 + 0.65 * u);
      expect(r[0]).toBeCloseTo(origR[0], 9);
      expect(r[1]).toBeCloseTo(origR[1], 9);
    }

    const anchors: PathAnchor[] = [
      { x: 0, y: 0, outX: 4, outY: -10, smooth: false },
      { x: 24, y: 2, inX: 16, inY: 12, smooth: false },
    ];
    const inserted = insertAnchorOnPath(anchors, false, 0, 0.35);
    expect(inserted).toHaveLength(3);
    expect(inserted[1].smooth).toBe(true);
    const bOrig = pathBoundsMm(anchors, false);
    const bIns = pathBoundsMm(inserted, false);
    expect(bIns.x).toBeCloseTo(bOrig.x, 6);
    expect(bIns.y).toBeCloseTo(bOrig.y, 6);
    expect(bIns.w).toBeCloseTo(bOrig.w, 6);
    expect(bIns.h).toBeCloseTo(bOrig.h, 6);
  });

  it("toggles corner <-> smooth anchors cleanly with collinear handles", () => {
    const tri = buildPolygonPath(3, 20, 20);
    const smoothed = toggleAnchorSmooth(tri, 0, true);
    expect(smoothed[0].smooth).toBe(true);
    expect(smoothed[0].inX).toBeDefined();
    expect(smoothed[0].outX).toBeDefined();
    // Collinear horizontal tangent at top apex of symmetric triangle
    expect(smoothed[0].inY!).toBeCloseTo(smoothed[0].y, 6);
    expect(smoothed[0].outY!).toBeCloseTo(smoothed[0].y, 6);
    expect(smoothed[0].inX!).toBeLessThan(smoothed[0].x);
    expect(smoothed[0].outX!).toBeGreaterThan(smoothed[0].x);

    // Toggle back to sharp corner removes handles
    const cornered = toggleAnchorSmooth(smoothed, 0, true);
    expect(cornered[0].smooth).toBe(false);
    expect(cornered[0].inX).toBeUndefined();
    expect(cornered[0].outX).toBeUndefined();
  });
});

describe("vectorMath — hit-testing & anchor transforms", () => {
  it("hit-tests stroke, interior fill, and exterior accurately", () => {
    const ellipse = buildEllipsePath(40, 20);
    // Point on top edge -> stroke hit
    const topHit = hitTestPath(ellipse, true, [20, 0.3], 1.0);
    expect(topHit.hit).toBe(true);
    expect(topHit.kind).toBe("stroke");
    expect(topHit.distanceMm).toBeCloseTo(0.3, 2);

    // Point at center -> fill hit
    const centerHit = hitTestPath(ellipse, true, [20, 10], 1.0, true);
    expect(centerHit.hit).toBe(true);
    expect(centerHit.kind).toBe("fill");

    // Point outside -> miss
    const miss = hitTestPath(ellipse, true, [50, 50], 1.0, true);
    expect(miss.hit).toBe(false);
    expect(miss.kind).toBe("none");

    // Nearest point on cubic
    const np = nearestPointOnCubic([0, 0], [10, -12], [20, -12], [30, 0], [15, -15]);
    expect(np.t).toBeCloseTo(0.5, 3);
    expect(np.point[1]).toBeCloseTo(-9, 3);
    expect(np.dist).toBeCloseTo(6, 3);
  });

  it("hit-tests anchors and Bézier handles", () => {
    const ellipse = buildEllipsePath(40, 20);
    const aHit = hitTestAnchorsAndHandles(ellipse, [20.2, 0.1], 1.5);
    expect(aHit?.kind).toBe("anchor");
    expect(aHit?.anchorIndex).toBe(0);

    const outHandlePt: Vec2 = [ellipse[0].outX!, ellipse[0].outY!];
    const hHit = hitTestAnchorsAndHandles(ellipse, [outHandlePt[0] + 0.2, outHandlePt[1]], 1.5, [0]);
    expect(hHit?.kind).toBe("outHandle");
    expect(hHit?.anchorIndex).toBe(0);

    expect(hitTestAnchorsAndHandles(ellipse, [100, 100], 1.5)).toBeNull();
  });

  it("translates, scales, flips, and rotates anchors including their handles", () => {
    const arch: PathAnchor[] = [
      { x: 0, y: 0, outX: 10, outY: -12, smooth: true },
      { x: 20, y: 0, inX: 10, inY: -12, smooth: true },
    ];
    const moved = translateAnchors(arch, 5, 10);
    expect(moved[0].x).toBe(5);
    expect(moved[0].y).toBe(10);
    expect(moved[0].outX).toBe(15);
    expect(moved[0].outY).toBe(-2);

    const scaled = scaleAnchors(arch, 2, 0.5, [0, 0]);
    expect(scaled[1].x).toBe(40);
    expect(scaled[0].outY).toBe(-6);

    const flipped = flipAnchors(arch, false, true, [10, 0]);
    expect(flipped[0].outY).toBe(12);
    expect(flipped[1].inY).toBe(12);

    const rotated = rotateAnchors(buildRectPath(10, 10), 90, [5, 5]);
    const rb = pathBoundsMm(rotated, true);
    expect(rb.x).toBeCloseTo(0, 6);
    expect(rb.y).toBeCloseTo(0, 6);
    expect(rb.w).toBeCloseTo(10, 6);
    expect(rb.h).toBeCloseTo(10, 6);

    expect(roundMm(-0.0001)).toBe(0);
    expect(Object.is(roundMm(-0.0), -0)).toBe(false);
  });
});

describe("vectorMath — Freehand Pencil smoothing (DP + Catmull-Rom cubic fit)", () => {
  it("simplifies noisy polylines with Douglas-Peucker while preserving endpoints", () => {
    const noisy: Vec2[] = [];
    for (let i = 0; i <= 50; i++) {
      const x = i;
      const y = (i % 2 === 0 ? 0.1 : -0.1);
      noisy.push([x, y]);
    }
    const simplified = simplifyPolylineDP(noisy, 0.25);
    expect(simplified.length).toBe(2);
    expect(simplified[0]).toEqual(noisy[0]);
    expect(simplified[simplified.length - 1]).toEqual(noisy[noisy.length - 1]);
  });

  it("fits a smooth editable cubic Bézier path to hand-drawn sine wave and closed loop", () => {
    const wave: Vec2[] = [];
    for (let i = 0; i <= 80; i++) {
      const x = i * 0.5;
      const y = Math.sin((x / 40) * Math.PI * 2) * 8;
      wave.push([x, y]);
    }
    const fitted = fitSmoothCubicPath(wave, { epsilonMm: 0.4, closed: false });
    expect(fitted.length).toBeGreaterThanOrEqual(4);
    expect(fitted.length).toBeLessThan(20);
    // Interior anchors have smooth cubic handles
    expect(fitted[1].smooth).toBe(true);
    expect(fitted[1].inX).toBeDefined();
    expect(fitted[1].outX).toBeDefined();

    // Closed freehand circle stays close to radius 10
    const circlePts: Vec2[] = [];
    for (let i = 0; i < 64; i++) {
      const a = (i / 64) * Math.PI * 2;
      circlePts.push([10 + 10 * Math.cos(a), 10 + 10 * Math.sin(a)]);
    }
    const closedFit = fitSmoothCubicPath(circlePts, { epsilonMm: 0.3, closed: true });
    expect(closedFit.length).toBeGreaterThanOrEqual(6);
    expect(closedFit.length).toBeLessThan(24);
    const b = pathBoundsMm(closedFit, true);
    expect(b.w).toBeGreaterThan(19);
    expect(b.w).toBeLessThan(21);
    expect(b.h).toBeGreaterThan(19);
    expect(b.h).toBeLessThan(21);
  });
});

describe("vectorMath — Procedural Vector Shape Builders", () => {
  it("builds rect, rounded rect, ellipse, polygon, star, bracket, arrow, and callout with accurate bounds", () => {
    const rect = buildRectPath(30, 15);
    expect(rect).toHaveLength(4);
    expect(pathBoundsMm(rect, true)).toEqual({ x: 0, y: 0, w: 30, h: 15 });

    const rrect = buildRoundedRectPath(30, 15, 3);
    expect(rrect).toHaveLength(8);
    const rrb = pathBoundsMm(rrect, true);
    expect(rrb.w).toBeCloseTo(30, 3);
    expect(rrb.h).toBeCloseTo(15, 3);
    // Rounded rect area = w*h - (4 - pi)*r^2
    const expectedRRArea = 30 * 15 - (4 - Math.PI) * 9;
    expect(enclosedArea(rrect)).toBeCloseTo(expectedRRArea, 0);

    const ellipse = buildEllipsePath(20, 12);
    expect(ellipse).toHaveLength(4);
    const eb = pathBoundsMm(ellipse, true);
    expect(eb.w).toBeCloseTo(20, 3);
    expect(eb.h).toBeCloseTo(12, 3);
    expect(enclosedArea(ellipse)).toBeCloseTo(Math.PI * 10 * 6, 0);

    const hex = buildPolygonPath(6, 20, 20);
    expect(hex).toHaveLength(6);
    // Regular hexagon inscribed in R=10 circle has area = 1.5 * sqrt(3) * R^2 ≈ 259.808
    expect(enclosedArea(hex)).toBeCloseTo(1.5 * Math.sqrt(3) * 100, 0);

    const star = buildStarPath(5, 0.4, 20, 20);
    expect(star).toHaveLength(10);
    expect(enclosedArea(star)).toBeGreaterThan(80);
    expect(enclosedArea(star)).toBeLessThan(200);

    for (const kind of ["square", "curly", "round", "angled"] as const) {
      const br = buildBracketPath(kind, 24, 6);
      expect(br.length).toBeGreaterThanOrEqual(4);
      const bb = pathBoundsMm(br, false);
      expect(bb.x).toBeCloseTo(0, 2);
      expect(bb.y).toBeCloseTo(0, 2);
      expect(bb.w).toBeCloseTo(24, 2);
      expect(bb.h).toBeCloseTo(6, 2);
    }

    const arrow = buildArrowPath(24, 10);
    expect(arrow).toHaveLength(7);
    const ab = pathBoundsMm(arrow, true);
    expect(ab.w).toBeCloseTo(24, 2);
    expect(ab.h).toBeCloseTo(10, 2);

    const callout = buildCalloutPath(30, 18, 2.5, 4, 5);
    expect(callout.length).toBeGreaterThanOrEqual(7);
    const cb = pathBoundsMm(callout, true);
    expect(cb.w).toBeCloseTo(30, 2);
    expect(cb.h).toBeCloseTo(18, 2);
  });
});

describe("vectorMath — Full SVG `d` Parser & Serializer", () => {
  it("parses M/m, L/l, H/h, V/v, Z/z including compact negative numbers and implicit linetos", () => {
    const parsed = parseSvgPathD("M0 0 10 0v5h-5l-5 5z");
    expect(parsed.closed).toBe(true);
    expect(parsed.anchors.map((a) => [a.x, a.y])).toEqual([
      [0, 0],
      [10, 0],
      [10, 5],
      [5, 5],
      [0, 10],
    ]);

    const d = anchorsToSvgPathD(parsed.anchors, parsed.closed);
    expect(d).toBe("M 0 0 L 10 0 L 10 5 L 5 5 L 0 10 Z");
    expect(parseSvgPathD(d)).toEqual(parsed);
  });

  it("parses C/c, S/s, Q/q, T/t with exact reflection & quadratic-to-cubic degree elevation", () => {
    // Smooth cubic reflection: C 0 0 10 10 20 0 S 40 -10 40 0 -> reflected c1 = (30, -10)
    const cubicS = parseSvgPathD("M 0 0 C 0 10 10 10 20 0 S 40 -10 40 0");
    expect(cubicS.closed).toBe(false);
    expect(cubicS.anchors).toHaveLength(3);
    expect(cubicS.anchors[1].outX).toBeCloseTo(30, 6);
    expect(cubicS.anchors[1].outY).toBeCloseTo(-10, 6);
    expect(cubicS.anchors[1].smooth).toBe(true);

    // Quadratic Q + T: evaluate cubic elevation at t=0.5 matches quadratic formula (0.25*p0 + 0.5*q + 0.25*p2)
    const quad = parseSvgPathD("M 0 0 Q 10 -20 20 0 T 40 0");
    expect(quad.anchors).toHaveLength(3);
    const mid1 = evalCubic(
      [quad.anchors[0].x, quad.anchors[0].y],
      [quad.anchors[0].outX!, quad.anchors[0].outY!],
      [quad.anchors[1].inX!, quad.anchors[1].inY!],
      [quad.anchors[1].x, quad.anchors[1].y],
      0.5,
    );
    expect(mid1[0]).toBeCloseTo(10, 6);
    expect(mid1[1]).toBeCloseTo(-10, 6); // 0.25*0 + 0.5*(-20) + 0.25*0

    const mid2 = evalCubic(
      [quad.anchors[1].x, quad.anchors[1].y],
      [quad.anchors[1].outX!, quad.anchors[1].outY!],
      [quad.anchors[2].inX!, quad.anchors[2].inY!],
      [quad.anchors[2].x, quad.anchors[2].y],
      0.5,
    );
    expect(mid2[0]).toBeCloseTo(30, 6);
    expect(mid2[1]).toBeCloseTo(10, 6); // reflected quadratic control point at (30, +20)
  });

  it("parses elliptical arcs A/a (including compact flags 01 without whitespace) into accurate cubics", () => {
    // Full circle of radius 10 centered at (10, 10) using two 180-degree compact arcs
    const circle = parseSvgPathD("M0 10a10 10 0 1120 0a10 10 0 11-20 0Z");
    expect(circle.closed).toBe(true);
    const b = pathBoundsMm(circle.anchors, true);
    expect(b.x).toBeCloseTo(0, 2);
    expect(b.y).toBeCloseTo(0, 2);
    expect(b.w).toBeCloseTo(20, 2);
    expect(b.h).toBeCloseTo(20, 2);
    expect(enclosedArea(circle.anchors)).toBeCloseTo(Math.PI * 100, 0);

    // Round-trip via anchorsToSvgPathD preserves geometry & area
    const dOut = anchorsToSvgPathD(circle.anchors, circle.closed);
    const reparsed = parseSvgPathD(dOut);
    expect(reparsed.closed).toBe(true);
    expect(enclosedArea(reparsed.anchors)).toBeCloseTo(Math.PI * 100, 0);
  });

  it("parses multiple subpaths with parseSvgSubpathsD", () => {
    const subs = parseSvgSubpathsD("M0 0 L10 0 L10 10 Z M20 0 L30 0 L30 10 Z");
    expect(subs).toHaveLength(2);
    expect(subs[0].closed).toBe(true);
    expect(subs[1].closed).toBe(true);
    expect(subs[1].anchors[0].x).toBe(20);
  });
});

describe("vectorMath — Pathfinder Boolean Operations (unite, subtract, intersect, exclude)", () => {
  it("satisfies exact area conservation for two overlapping squares", () => {
    // A = [0, 10] x [0, 10] (area 100), B = [5, 15] x [5, 15] (area 100), overlap = [5, 10]^2 (area 25)
    const a = buildRectPath(10, 10);
    const b = translateAnchors(buildRectPath(10, 10), 5, 5);

    const united = booleanPaths(a, b, "unite");
    const intersected = booleanPaths(a, b, "intersect");
    const subtracted = booleanPaths(a, b, "subtract");
    const excludedContours = booleanPathsMulti(a, b, "exclude");

    expect(enclosedArea(united)).toBeCloseTo(175, 1);
    expect(enclosedArea(intersected)).toBeCloseTo(25, 1);
    expect(enclosedArea(subtracted)).toBeCloseTo(75, 1);

    // Exclude (XOR) yields two L-shaped pieces of area 75 each (total 150)
    expect(excludedContours).toHaveLength(2);
    const totalXorArea = excludedContours.reduce((s, r) => s + enclosedArea(r), 0);
    expect(totalXorArea).toBeCloseTo(150, 1);

    // Intersection bounding box is exact [5, 5, 5, 5] with 4 clean corner anchors
    expect(intersected).toHaveLength(4);
    expect(pathBoundsMm(intersected, true)).toEqual({ x: 5, y: 5, w: 5, h: 5 });
    // L-shaped subtraction has 6 clean corner anchors
    expect(subtracted).toHaveLength(6);
  });

  it("handles collinear shared edges cleanly (adjacent and aligned rects)", () => {
    // Two rects sharing edge x = 10: [0,10]x[0,10] and [10,20]x[0,10]
    const left = buildRectPath(10, 10);
    const right = translateAnchors(buildRectPath(10, 10), 10, 0);

    const merged = booleanPaths(left, right, "unite");
    expect(merged).toHaveLength(4);
    expect(pathBoundsMm(merged, true)).toEqual({ x: 0, y: 0, w: 20, h: 10 });
    expect(enclosedArea(merged)).toBeCloseTo(200, 1);

    // Aligned top edge subtract: [0,20]x[0,10] minus [5,15]x[0,5] -> U-shape (area 150)
    const big = buildRectPath(20, 10);
    const notch = translateAnchors(buildRectPath(10, 5), 5, 0);
    const uShape = booleanPaths(big, notch, "subtract");
    expect(enclosedArea(uShape)).toBeCloseTo(150, 1);
    expect(uShape).toHaveLength(8);
  });

  it("handles disjoint and nested shapes cleanly", () => {
    const a = buildRectPath(10, 10);
    const far = translateAnchors(buildRectPath(10, 10), 30, 0);
    expect(booleanPaths(a, far, "intersect")).toEqual([]);
    expect(booleanPathsMulti(a, far, "unite")).toHaveLength(2);
    expect(enclosedArea(booleanPaths(a, far, "subtract"))).toBeCloseTo(100, 1);

    // B completely inside A
    const inner = translateAnchors(buildRectPath(4, 4), 3, 3);
    expect(enclosedArea(booleanPaths(a, inner, "unite"))).toBeCloseTo(100, 1);
    expect(enclosedArea(booleanPaths(a, inner, "intersect"))).toBeCloseTo(16, 1);
  });

  it("performs high-precision boolean ops on curved paths (overlapping circles)", () => {
    // Two circles of radius 10 centered at (10,10) and (20,10) (distance d = R = 10)
    // Exact lens intersection area = 2 * R^2 * acos(0.5) - R^2 * sqrt(3)/2 = R^2 * (2*pi/3 - sqrt(3)/2) ≈ 122.837
    const c1 = buildEllipsePath(20, 20);
    const c2 = translateAnchors(buildEllipsePath(20, 20), 10, 0);
    const exactLens = 100 * ((2 * Math.PI) / 3 - Math.sqrt(3) / 2);
    const circleArea = Math.PI * 100;

    const inter = booleanPaths(c1, c2, "intersect");
    const uni = booleanPaths(c1, c2, "unite");
    const sub = booleanPaths(c1, c2, "subtract");

    expect(enclosedArea(inter)).toBeCloseTo(exactLens, 0);
    expect(enclosedArea(uni)).toBeCloseTo(2 * circleArea - exactLens, 0);
    expect(enclosedArea(sub)).toBeCloseTo(circleArea - exactLens, 0);
  });

  it("typechecks VectorPathNodeSpec contract cleanly", () => {
    const node: VectorPathNodeSpec = {
      id: "vp_demo",
      type: "vector_path",
      name: "Venn Union",
      originMm: [10, 15],
      rotationDeg: 0,
      scale: 1,
      opacity: 1,
      visible: true,
      locked: false,
      creditIds: [],
      anchors: buildEllipsePath(20, 20),
      closed: true,
      fill: "slot1",
      stroke: "stroke",
      strokePt: 1.0,
      dash: [3, 1.5],
      lineCap: "round",
      lineJoin: "round",
      markerStart: "none",
      markerEnd: "arrow",
      flipX: false,
      flipY: false,
    };
    expect(node.type).toBe("vector_path");
    expect(anchorsToSvgPathD(node.anchors, node.closed)).toContain("C ");
  });
});
