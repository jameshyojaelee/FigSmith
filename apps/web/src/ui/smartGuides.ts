// Live Smart Guides & Alt-hover mm distance readouts (Illustrator / Figma craft).
// Pure geometry calculations in world mm — zero React/DOM dependency.

import { mm3, roundAway } from "../scene/canonical";
import { parentMap, union, worldBounds, type ParentMap } from "../scene/geometry";
import type { ArtboardGuide, Box, FigSmithDocV1, Id, Mm, Point } from "../scene/types";
import { computeAllArtboards } from "../state/proActions";

export type SmartGuideKind = "edge" | "center" | "artboard" | "margin" | "guide";

export type SmartGuideLine = {
  axis: "x" | "y";
  posMm: Mm;
  fromMm: Mm;
  toMm: Mm;
  kind: SmartGuideKind;
  targetId?: Id;
  label?: string;
};

export type EqualSpacingSpan = {
  fromMm: Mm;
  toMm: Mm;
  crossMm: Mm;
};

export type EqualSpacingGuide = {
  axis: "x" | "y";
  gapMm: Mm;
  spans: [EqualSpacingSpan, EqualSpacingSpan];
};

export type SmartSnapResult = {
  snappedDeltaMm: Point;
  guides: SmartGuideLine[];
  equalSpacingGuides: EqualSpacingGuide[];
};

export type DistanceReadout = {
  axis: "x" | "y";
  fromMm: Point;
  toMm: Point;
  distanceMm: Mm;
  label: string;
  targetKind: "node" | "artboard";
  targetId?: Id;
};

function ownGet<T>(map: Record<string, T> | undefined, key: string): T | undefined {
  return map && Object.hasOwn(map, key) ? map[key] : undefined;
}

function formatMm(v: number): string {
  return `${roundAway(Math.max(0, v), 2)} mm`;
}

function selectionUnionBox(doc: FigSmithDocV1, ids: Id[], pm: ParentMap): Box | null {
  let acc: Box | null = null;
  for (const id of ids) {
    const b = worldBounds(doc, id, pm);
    if (b) acc = acc ? union(acc, b) : b;
  }
  return acc;
}

function isAncestorOf(pm: ParentMap, maybeAncestor: Id, nodeId: Id): boolean {
  let cur = pm.get(nodeId)?.parent ?? null;
  while (cur !== null) {
    if (cur === maybeAncestor) return true;
    cur = pm.get(cur)?.parent ?? null;
  }
  return false;
}

function collectExcludedIds(doc: FigSmithDocV1, movingIds: Id[], pm: ParentMap): Set<Id> {
  const excluded = new Set<Id>();
  const walk = (id: Id) => {
    if (excluded.has(id)) return;
    excluded.add(id);
    const n = ownGet(doc.nodes, id);
    if (n?.type === "group") {
      for (const c of n.children) walk(c);
    }
  };
  for (const id of movingIds) {
    walk(id);
    // Exclude all non-panel ancestor groups so dragging a child never snaps to its
    // parent group's pre-drag bounds (panel frames with `panel !== null` stay snappable).
    let anc = pm.get(id)?.parent ?? null;
    while (anc !== null) {
      const ancNode = ownGet(doc.nodes, anc);
      if (ancNode?.type === "group" && ancNode.panel === null) {
        excluded.add(anc);
      }
      anc = pm.get(anc)?.parent ?? null;
    }
  }
  return excluded;
}

function collectAllAncestors(movingIds: Id[], pm: ParentMap): Set<Id> {
  const ancestors = new Set<Id>();
  for (const id of movingIds) {
    let anc = pm.get(id)?.parent ?? null;
    while (anc !== null) {
      ancestors.add(anc);
      anc = pm.get(anc)?.parent ?? null;
    }
  }
  return ancestors;
}

function isNodeVisible(doc: FigSmithDocV1, id: Id, pm: ParentMap, hiddenLayers: Set<Id>): boolean {
  const n = ownGet(doc.nodes, id);
  if (!n || !n.visible) return false;
  const meta = pm.get(id);
  if (meta && hiddenLayers.has(meta.layer)) return false;
  let cur = meta?.parent ?? null;
  while (cur !== null) {
    const p = ownGet(doc.nodes, cur);
    if (!p || !p.visible) return false;
    cur = pm.get(cur)?.parent ?? null;
  }
  return true;
}

function pickArtboardForBox(doc: FigSmithDocV1, box: Box): { box: Box; id: Id; guides: ArtboardGuide[] } {
  const all = computeAllArtboards(doc);
  const cx = box.x + box.w / 2;
  const cy = box.y + box.h / 2;
  for (const ab of all) {
    if (cx >= ab.originMm[0] && cx <= ab.originMm[0] + ab.widthMm && cy >= ab.originMm[1] && cy <= ab.originMm[1] + ab.heightMm) {
      return {
        id: ab.id,
        box: { x: ab.originMm[0], y: ab.originMm[1], w: ab.widthMm, h: ab.heightMm },
        guides: ab.guides ?? [],
      };
    }
  }
  const primary = all[0];
  return {
    id: primary.id,
    box: { x: primary.originMm[0], y: primary.originMm[1], w: primary.widthMm, h: primary.heightMm },
    guides: primary.guides ?? [],
  };
}

function rangesOverlap(a0: number, a1: number, b0: number, b1: number): boolean {
  return Math.min(a1, b1) - Math.max(a0, b0) > 1e-4;
}

type LineCandidate = {
  pos: number;
  kind: SmartGuideKind;
  from: number;
  to: number;
  targetId?: Id;
  priority: number; // lower = preferred on ties
};

type SpacingCandidate = {
  delta: number;
  gapMm: number;
  spans: [EqualSpacingSpan, EqualSpacingSpan];
};

function findEqualSpacingCandidates(
  axis: "x" | "y",
  proposed: Box,
  siblings: { id: Id; box: Box }[],
  thresholdMm: number,
  pm: ParentMap,
): SpacingCandidate[] {
  const isX = axis === "x";
  const mStart = isX ? proposed.x : proposed.y;
  const mSize = isX ? proposed.w : proposed.h;
  const mCross0 = isX ? proposed.y : proposed.x;
  const mCross1 = isX ? proposed.y + proposed.h : proposed.x + proposed.w;

  // Consider siblings that overlap on the cross axis (visual row/column neighbors)
  const neighbors = siblings
    .filter((s) => {
      const c0 = isX ? s.box.y : s.box.x;
      const c1 = isX ? s.box.y + s.box.h : s.box.x + s.box.w;
      return rangesOverlap(mCross0, mCross1, c0, c1);
    })
    .map((s) => ({
      id: s.id,
      box: s.box,
      start: isX ? s.box.x : s.box.y,
      end: isX ? s.box.x + s.box.w : s.box.y + s.box.h,
      c0: isX ? s.box.y : s.box.x,
      c1: isX ? s.box.y + s.box.h : s.box.x + s.box.w,
    }))
    .sort((a, b) => a.start - b.start || a.end - b.end);

  const out: SpacingCandidate[] = [];
  if (neighbors.length < 2) return out;

  const crossMid = (a0: number, a1: number, b0: number, b1: number) => {
    const lo = Math.max(a0, b0);
    const hi = Math.min(a1, b1);
    return mm3(lo < hi ? (lo + hi) / 2 : (a0 + a1) / 2);
  };

  // True if any third sibling (not an ancestor container of A/B) overlaps the open interval (gapStart, gapEnd).
  const isGapObstructed = (
    gapStart: number,
    gapEnd: number,
    ignoreIdxA: number,
    ignoreIdxB: number,
    idA: Id,
    idB: Id,
  ): boolean => {
    for (let k = 0; k < neighbors.length; k++) {
      if (k === ignoreIdxA || k === ignoreIdxB) continue;
      const s = neighbors[k];
      if (isAncestorOf(pm, s.id, idA) || isAncestorOf(pm, s.id, idB)) continue;
      if (s.end > gapStart + 1e-4 && s.start < gapEnd - 1e-4) {
        return true;
      }
    }
    return false;
  };

  for (let i = 0; i < neighbors.length; i++) {
    for (let j = i + 1; j < neighbors.length; j++) {
      const a = neighbors[i];
      const b = neighbors[j];
      if (isAncestorOf(pm, a.id, b.id) || isAncestorOf(pm, b.id, a.id)) continue;
      const abGap = b.start - a.end;
      if (abGap <= 0.1) continue;

      // Only compare adjacent non-overlapping pairs where no third sibling lies in the gap (a.end, b.start)
      if (isGapObstructed(a.end, b.start, i, j, a.id, b.id)) continue;

      // Pattern 1: A --g-- B --g-- [Moving] (also verify gap (b.end, targetStart) is empty)
      const targetStart = b.end + abGap;
      const delta = targetStart - mStart;
      if (
        Math.abs(delta) <= thresholdMm &&
        !isGapObstructed(b.end, targetStart, i, j, a.id, b.id)
      ) {
        out.push({
          delta,
          gapMm: mm3(abGap),
          spans: [
            { fromMm: mm3(a.end), toMm: mm3(b.start), crossMm: crossMid(a.c0, a.c1, b.c0, b.c1) },
            { fromMm: mm3(b.end), toMm: mm3(targetStart), crossMm: crossMid(b.c0, b.c1, mCross0, mCross1) },
          ],
        });
      }

      // Pattern 2: [Moving] --g-- A --g-- B (also verify gap (leftTargetEnd, a.start) is empty)
      const leftTargetStart = a.start - abGap - mSize;
      const leftDelta = leftTargetStart - mStart;
      if (
        Math.abs(leftDelta) <= thresholdMm &&
        !isGapObstructed(leftTargetStart + mSize, a.start, i, j, a.id, b.id)
      ) {
        out.push({
          delta: leftDelta,
          gapMm: mm3(abGap),
          spans: [
            { fromMm: mm3(leftTargetStart + mSize), toMm: mm3(a.start), crossMm: crossMid(mCross0, mCross1, a.c0, a.c1) },
            { fromMm: mm3(a.end), toMm: mm3(b.start), crossMm: crossMid(a.c0, a.c1, b.c0, b.c1) },
          ],
        });
      }

      // Pattern 3: A --g-- [Moving] --g-- B (centered gap between A and B; whole gap (a.end, b.start) already verified empty)
      const betweenSpace = abGap - mSize;
      if (betweenSpace > 0.2) {
        const g = betweenSpace / 2;
        const midTargetStart = a.end + g;
        const midDelta = midTargetStart - mStart;
        if (Math.abs(midDelta) <= thresholdMm) {
          out.push({
            delta: midDelta,
            gapMm: mm3(g),
            spans: [
              { fromMm: mm3(a.end), toMm: mm3(midTargetStart), crossMm: crossMid(a.c0, a.c1, mCross0, mCross1) },
              { fromMm: mm3(midTargetStart + mSize), toMm: mm3(b.start), crossMm: crossMid(mCross0, mCross1, b.c0, b.c1) },
            ],
          });
        }
      }
    }
  }

  return out;
}

/**
 * Compute magnetic smart-guide snap for a dragged selection, snapping to sibling
 * edges/centers, artboard center/edges/margins, user ArtboardGuides, and equal-spacing
 * gaps between neighboring panels/nodes.
 */
export function computeSmartSnap(
  doc: FigSmithDocV1,
  movingIds: Id[],
  proposedDeltaMm: Point,
  thresholdMm = 1.5,
  activeArtboard?: Box,
): SmartSnapResult {
  if (!Number.isFinite(proposedDeltaMm[0]) || !Number.isFinite(proposedDeltaMm[1])) {
    return { snappedDeltaMm: [0, 0], guides: [], equalSpacingGuides: [] };
  }
  const safeThreshold = Number.isFinite(thresholdMm) && thresholdMm >= 0 ? thresholdMm : 0;
  const fallbackDelta: Point = [mm3(proposedDeltaMm[0]), mm3(proposedDeltaMm[1])];
  if (movingIds.length === 0) {
    return { snappedDeltaMm: fallbackDelta, guides: [], equalSpacingGuides: [] };
  }

  const pm = parentMap(doc);
  const baseBox = selectionUnionBox(doc, movingIds, pm);
  if (!baseBox) {
    return { snappedDeltaMm: fallbackDelta, guides: [], equalSpacingGuides: [] };
  }

  const proposed: Box = {
    x: baseBox.x + proposedDeltaMm[0],
    y: baseBox.y + proposedDeltaMm[1],
    w: baseBox.w,
    h: baseBox.h,
  };

  const detectedAb = pickArtboardForBox(doc, proposed);
  const abBox = activeArtboard ?? detectedAb.box;

  // Match guides from the artboard corresponding to activeArtboard (or detected artboard)
  let abGuides: ArtboardGuide[] = detectedAb.guides;
  if (activeArtboard) {
    const matched = computeAllArtboards(doc).find(
      (ab) =>
        Math.abs(ab.originMm[0] - activeArtboard.x) < 1e-3 &&
        Math.abs(ab.originMm[1] - activeArtboard.y) < 1e-3,
    );
    abGuides = matched?.guides ?? doc.artboard.guides ?? [];
  }

  const excluded = collectExcludedIds(doc, movingIds, pm);
  const movingAncestors = collectAllAncestors(movingIds, pm);
  const hiddenLayers = new Set(doc.layers.filter((l) => !l.visible).map((l) => l.id));

  const xLines: LineCandidate[] = [];
  const yLines: LineCandidate[] = [];
  const siblings: { id: Id; box: Box }[] = [];

  // 1. User ArtboardGuides (highest priority)
  for (const g of abGuides) {
    if (g.axis === "x") {
      xLines.push({ pos: abBox.x + g.posMm, kind: "guide", from: abBox.y, to: abBox.y + abBox.h, targetId: g.id, priority: 0 });
    } else {
      yLines.push({ pos: abBox.y + g.posMm, kind: "guide", from: abBox.x, to: abBox.x + abBox.w, targetId: g.id, priority: 0 });
    }
  }

  // 2. Sibling node edges and centers
  for (const id of Object.keys(doc.nodes)) {
    if (excluded.has(id)) continue;
    if (!isNodeVisible(doc, id, pm, hiddenLayers)) continue;
    const n = doc.nodes[id];
    if (n.type === "connector" || n.type === "scale_bar") continue;
    const b = worldBounds(doc, id, pm);
    if (!b || (b.w === 0 && b.h === 0)) continue;
    // Enclosing panel frames remain edge/center snap targets but are not equal-spacing siblings
    if (!movingAncestors.has(id)) {
      siblings.push({ id, box: b });
    }
    xLines.push(
      { pos: b.x, kind: "edge", from: b.y, to: b.y + b.h, targetId: id, priority: 1 },
      { pos: b.x + b.w / 2, kind: "center", from: b.y, to: b.y + b.h, targetId: id, priority: 1 },
      { pos: b.x + b.w, kind: "edge", from: b.y, to: b.y + b.h, targetId: id, priority: 1 },
    );
    yLines.push(
      { pos: b.y, kind: "edge", from: b.x, to: b.x + b.w, targetId: id, priority: 1 },
      { pos: b.y + b.h / 2, kind: "center", from: b.x, to: b.x + b.w, targetId: id, priority: 1 },
      { pos: b.y + b.h, kind: "edge", from: b.x, to: b.x + b.w, targetId: id, priority: 1 },
    );
  }

  // 3. Artboard edges & center
  xLines.push(
    { pos: abBox.x, kind: "artboard", from: abBox.y, to: abBox.y + abBox.h, priority: 2 },
    { pos: abBox.x + abBox.w / 2, kind: "artboard", from: abBox.y, to: abBox.y + abBox.h, priority: 2 },
    { pos: abBox.x + abBox.w, kind: "artboard", from: abBox.y, to: abBox.y + abBox.h, priority: 2 },
  );
  yLines.push(
    { pos: abBox.y, kind: "artboard", from: abBox.x, to: abBox.x + abBox.w, priority: 2 },
    { pos: abBox.y + abBox.h / 2, kind: "artboard", from: abBox.x, to: abBox.x + abBox.w, priority: 2 },
    { pos: abBox.y + abBox.h, kind: "artboard", from: abBox.x, to: abBox.x + abBox.w, priority: 2 },
  );

  // 4. Artboard print margins (5 mm standard journal safe margin when artboard >= 30 mm)
  const marginMm = 5;
  if (abBox.w >= 30 && abBox.h >= 30) {
    xLines.push(
      { pos: abBox.x + marginMm, kind: "margin", from: abBox.y, to: abBox.y + abBox.h, priority: 3 },
      { pos: abBox.x + abBox.w - marginMm, kind: "margin", from: abBox.y, to: abBox.y + abBox.h, priority: 3 },
    );
    yLines.push(
      { pos: abBox.y + marginMm, kind: "margin", from: abBox.x, to: abBox.x + abBox.w, priority: 3 },
      { pos: abBox.y + abBox.h - marginMm, kind: "margin", from: abBox.x, to: abBox.x + abBox.w, priority: 3 },
    );
  }

  // 5. Equal-spacing candidates
  const xSpacing = findEqualSpacingCandidates("x", proposed, siblings, safeThreshold, pm);
  const ySpacing = findEqualSpacingCandidates("y", proposed, siblings, safeThreshold, pm);

  const movingXs = [proposed.x, proposed.x + proposed.w / 2, proposed.x + proposed.w];
  const movingYs = [proposed.y, proposed.y + proposed.h / 2, proposed.y + proposed.h];

  const pickBestAxisDelta = (
    movingCoords: number[],
    lines: LineCandidate[],
    spacings: SpacingCandidate[],
  ): number => {
    let bestDelta = 0;
    let bestAbs = safeThreshold + 1;
    let bestPrio = 999;

    for (const c of lines) {
      for (const v of movingCoords) {
        const d = c.pos - v;
        const ad = Math.abs(d);
        if (ad <= safeThreshold && (ad < bestAbs - 1e-6 || (Math.abs(ad - bestAbs) <= 1e-6 && c.priority < bestPrio))) {
          bestDelta = d;
          bestAbs = ad;
          bestPrio = c.priority;
        }
      }
    }

    for (const sp of spacings) {
      const ad = Math.abs(sp.delta);
      if (ad <= safeThreshold && (ad < bestAbs - 1e-6 || (Math.abs(ad - bestAbs) <= 1e-6 && 1 < bestPrio))) {
        bestDelta = sp.delta;
        bestAbs = ad;
        bestPrio = 1;
      }
    }

    return bestAbs <= safeThreshold ? bestDelta : 0;
  };

  const snapDx = pickBestAxisDelta(movingXs, xLines, xSpacing);
  const snapDy = pickBestAxisDelta(movingYs, yLines, ySpacing);

  const snappedDeltaMm: Point = [mm3(proposedDeltaMm[0] + snapDx), mm3(proposedDeltaMm[1] + snapDy)];
  const snappedBox: Box = {
    x: baseBox.x + snappedDeltaMm[0],
    y: baseBox.y + snappedDeltaMm[1],
    w: baseBox.w,
    h: baseBox.h,
  };

  // Collect all aligned guides matching the final snapped box
  const guides: SmartGuideLine[] = [];
  const snappedXs = [snappedBox.x, snappedBox.x + snappedBox.w / 2, snappedBox.x + snappedBox.w];
  const snappedYs = [snappedBox.y, snappedBox.y + snappedBox.h / 2, snappedBox.y + snappedBox.h];
  const EPS = 0.005;

  const seenX = new Map<string, SmartGuideLine>();
  for (const c of xLines) {
    if (snappedXs.some((v) => Math.abs(c.pos - v) <= EPS)) {
      const posMm = mm3(c.pos);
      const fromMm = mm3(Math.min(snappedBox.y, c.from));
      const toMm = mm3(Math.max(snappedBox.y + snappedBox.h, c.to));
      const key = `${posMm}:${c.kind}`;
      const existing = seenX.get(key);
      if (existing) {
        existing.fromMm = mm3(Math.min(existing.fromMm, fromMm));
        existing.toMm = mm3(Math.max(existing.toMm, toMm));
      } else {
        const line: SmartGuideLine = { axis: "x", posMm, fromMm, toMm, kind: c.kind };
        if (c.targetId) line.targetId = c.targetId;
        seenX.set(key, line);
      }
    }
  }

  const seenY = new Map<string, SmartGuideLine>();
  for (const c of yLines) {
    if (snappedYs.some((v) => Math.abs(c.pos - v) <= EPS)) {
      const posMm = mm3(c.pos);
      const fromMm = mm3(Math.min(snappedBox.x, c.from));
      const toMm = mm3(Math.max(snappedBox.x + snappedBox.w, c.to));
      const key = `${posMm}:${c.kind}`;
      const existing = seenY.get(key);
      if (existing) {
        existing.fromMm = mm3(Math.min(existing.fromMm, fromMm));
        existing.toMm = mm3(Math.max(existing.toMm, toMm));
      } else {
        const line: SmartGuideLine = { axis: "y", posMm, fromMm, toMm, kind: c.kind };
        if (c.targetId) line.targetId = c.targetId;
        seenY.set(key, line);
      }
    }
  }

  guides.push(...seenX.values(), ...seenY.values());

  // Collect matching equal-spacing guides at the final snapped position
  const equalSpacingGuides: EqualSpacingGuide[] = [];
  const finalXSpacings = findEqualSpacingCandidates("x", snappedBox, siblings, EPS, pm);
  const finalYSpacings = findEqualSpacingCandidates("y", snappedBox, siblings, EPS, pm);
  const seenSpacing = new Set<string>();

  for (const sp of finalXSpacings) {
    const key = `x:${sp.gapMm}:${sp.spans[0].fromMm}:${sp.spans[0].toMm}:${sp.spans[1].fromMm}:${sp.spans[1].toMm}`;
    if (!seenSpacing.has(key)) {
      seenSpacing.add(key);
      equalSpacingGuides.push({ axis: "x", gapMm: sp.gapMm, spans: sp.spans });
    }
  }
  for (const sp of finalYSpacings) {
    const key = `y:${sp.gapMm}:${sp.spans[0].fromMm}:${sp.spans[0].toMm}:${sp.spans[1].fromMm}:${sp.spans[1].toMm}`;
    if (!seenSpacing.has(key)) {
      seenSpacing.add(key);
      equalSpacingGuides.push({ axis: "y", gapMm: sp.gapMm, spans: sp.spans });
    }
  }

  return { snappedDeltaMm, guides, equalSpacingGuides };
}

/**
 * Compute exact horizontal and vertical mm distance readouts between the selected
 * node(s) and either `hoverNodeId` or the nearest enclosing artboard edges
 * (Illustrator / Figma Alt-hover distance inspector).
 */
export function measureAltHoverDistances(
  doc: FigSmithDocV1,
  selectedIds: Id[],
  hoverNodeId: Id | null,
): DistanceReadout[] {
  if (selectedIds.length === 0) return [];
  const pm = parentMap(doc);
  const hiddenLayers = new Set(doc.layers.filter((l) => !l.visible).map((l) => l.id));
  const visibleSelectedIds = selectedIds.filter((id) => isNodeVisible(doc, id, pm, hiddenLayers));
  if (visibleSelectedIds.length === 0) return [];
  const selBox = selectionUnionBox(doc, visibleSelectedIds, pm);
  if (!selBox) return [];

  const selSet = new Set(visibleSelectedIds);
  const selCx = mm3(selBox.x + selBox.w / 2);
  const selCy = mm3(selBox.y + selBox.h / 2);

  // Measure against a hovered visible sibling / container node
  if (
    hoverNodeId !== null &&
    !selSet.has(hoverNodeId) &&
    isNodeVisible(doc, hoverNodeId, pm, hiddenLayers)
  ) {
    const hoverBox = worldBounds(doc, hoverNodeId, pm);
    if (!hoverBox) return [];

    const readouts: DistanceReadout[] = [];
    const selRight = selBox.x + selBox.w;
    const selBottom = selBox.y + selBox.h;
    const hovRight = hoverBox.x + hoverBox.w;
    const hovBottom = hoverBox.y + hoverBox.h;

    const xDisjointRight = selRight <= hoverBox.x + 1e-6;
    const xDisjointLeft = hovRight <= selBox.x + 1e-6;
    const yDisjointBottom = selBottom <= hoverBox.y + 1e-6;
    const yDisjointTop = hovBottom <= selBox.y + 1e-6;

    if (xDisjointRight || xDisjointLeft || yDisjointBottom || yDisjointTop) {
      const overlapYLo = Math.max(selBox.y, hoverBox.y);
      const overlapYHi = Math.min(selBottom, hovBottom);
      const midY = mm3(overlapYLo < overlapYHi ? (overlapYLo + overlapYHi) / 2 : selCy);

      const overlapXLo = Math.max(selBox.x, hoverBox.x);
      const overlapXHi = Math.min(selRight, hovRight);
      const midX = mm3(overlapXLo < overlapXHi ? (overlapXLo + overlapXHi) / 2 : selCx);

      if (xDisjointRight) {
        const d = mm3(hoverBox.x - selRight);
        readouts.push({
          axis: "x",
          fromMm: [mm3(selRight), midY],
          toMm: [mm3(hoverBox.x), midY],
          distanceMm: d,
          label: formatMm(d),
          targetKind: "node",
          targetId: hoverNodeId,
        });
      } else if (xDisjointLeft) {
        const d = mm3(selBox.x - hovRight);
        readouts.push({
          axis: "x",
          fromMm: [mm3(hovRight), midY],
          toMm: [mm3(selBox.x), midY],
          distanceMm: d,
          label: formatMm(d),
          targetKind: "node",
          targetId: hoverNodeId,
        });
      }

      if (yDisjointBottom) {
        const d = mm3(hoverBox.y - selBottom);
        readouts.push({
          axis: "y",
          fromMm: [midX, mm3(selBottom)],
          toMm: [midX, mm3(hoverBox.y)],
          distanceMm: d,
          label: formatMm(d),
          targetKind: "node",
          targetId: hoverNodeId,
        });
      } else if (yDisjointTop) {
        const d = mm3(selBox.y - hovBottom);
        readouts.push({
          axis: "y",
          fromMm: [midX, mm3(hovBottom)],
          toMm: [midX, mm3(selBox.y)],
          distanceMm: d,
          label: formatMm(d),
          targetKind: "node",
          targetId: hoverNodeId,
        });
      }

      return readouts;
    }

    // Overlapping or nested boxes: measure inner edge insets
    const inner = selBox.w * selBox.h <= hoverBox.w * hoverBox.h ? selBox : hoverBox;
    const outer = inner === selBox ? hoverBox : selBox;
    const icx = mm3(inner.x + inner.w / 2);
    const icy = mm3(inner.y + inner.h / 2);

    const leftD = mm3(inner.x - outer.x);
    if (leftD > 0) {
      readouts.push({
        axis: "x",
        fromMm: [mm3(outer.x), icy],
        toMm: [mm3(inner.x), icy],
        distanceMm: leftD,
        label: formatMm(leftD),
        targetKind: "node",
        targetId: hoverNodeId,
      });
    }
    const rightD = mm3(outer.x + outer.w - (inner.x + inner.w));
    if (rightD > 0) {
      readouts.push({
        axis: "x",
        fromMm: [mm3(inner.x + inner.w), icy],
        toMm: [mm3(outer.x + outer.w), icy],
        distanceMm: rightD,
        label: formatMm(rightD),
        targetKind: "node",
        targetId: hoverNodeId,
      });
    }
    const topD = mm3(inner.y - outer.y);
    if (topD > 0) {
      readouts.push({
        axis: "y",
        fromMm: [icx, mm3(outer.y)],
        toMm: [icx, mm3(inner.y)],
        distanceMm: topD,
        label: formatMm(topD),
        targetKind: "node",
        targetId: hoverNodeId,
      });
    }
    const bottomD = mm3(outer.y + outer.h - (inner.y + inner.h));
    if (bottomD > 0) {
      readouts.push({
        axis: "y",
        fromMm: [icx, mm3(inner.y + inner.h)],
        toMm: [icx, mm3(outer.y + outer.h)],
        distanceMm: bottomD,
        label: formatMm(bottomD),
        targetKind: "node",
        targetId: hoverNodeId,
      });
    }
    return readouts;
  }

  // Measure against nearest enclosing artboard edges
  const ab = pickArtboardForBox(doc, selBox);
  const readouts: DistanceReadout[] = [];
  const leftDist = mm3(selBox.x - ab.box.x);
  const rightDist = mm3(ab.box.x + ab.box.w - (selBox.x + selBox.w));
  const topDist = mm3(selBox.y - ab.box.y);
  const bottomDist = mm3(ab.box.y + ab.box.h - (selBox.y + selBox.h));

  if (leftDist >= 0) {
    readouts.push({
      axis: "x",
      fromMm: [mm3(ab.box.x), selCy],
      toMm: [mm3(selBox.x), selCy],
      distanceMm: leftDist,
      label: formatMm(leftDist),
      targetKind: "artboard",
      targetId: ab.id,
    });
  }
  if (rightDist >= 0) {
    readouts.push({
      axis: "x",
      fromMm: [mm3(selBox.x + selBox.w), selCy],
      toMm: [mm3(ab.box.x + ab.box.w), selCy],
      distanceMm: rightDist,
      label: formatMm(rightDist),
      targetKind: "artboard",
      targetId: ab.id,
    });
  }
  if (topDist >= 0) {
    readouts.push({
      axis: "y",
      fromMm: [selCx, mm3(ab.box.y)],
      toMm: [selCx, mm3(selBox.y)],
      distanceMm: topDist,
      label: formatMm(topDist),
      targetKind: "artboard",
      targetId: ab.id,
    });
  }
  if (bottomDist >= 0) {
    readouts.push({
      axis: "y",
      fromMm: [selCx, mm3(selBox.y + selBox.h)],
      toMm: [selCx, mm3(ab.box.y + ab.box.h)],
      distanceMm: bottomDist,
      label: formatMm(bottomDist),
      targetKind: "artboard",
      targetId: ab.id,
    });
  }

  return readouts;
}
