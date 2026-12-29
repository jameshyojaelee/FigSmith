// Spatial Lasso-to-Prompt (`ScopedRunPolicy`) & Canvas-Anchored Comment Pins (`CanvasCommentPin`).
// Enforces strict region containment for Copilot edits while permitting required shared ledger updates.
import type { PrivacyTier } from "../bridge/platform";
import { mm3 } from "../scene/canonical";
import { parentMap, worldBounds, worldMatrix, type Mat, type ParentMap } from "../scene/geometry";
import type { Box, Edit, FigSmithDocV1, Id, Mm, NodeType, SceneNode } from "../scene/types";
import {
  MODIFY_ARTBOARD_HUNK_ID,
  MODIFY_METADATA_HUNK_ID,
  MODIFY_MOTION_HUNK_ID,
  MODIFY_PALETTE_HUNK_ID,
  addNodeHunkId,
  applySelectedHunks,
  diffDocuments,
  modifyNodeHunkId,
  removeNodeHunkId,
  resolveHunkSelection,
  type GhostDiffReport,
} from "./ghostDiff";

export type PointMm = { x: Mm; y: Mm };
export type RectMm = { x: Mm; y: Mm; w: Mm; h: Mm };

export type RectLassoRegion = {
  kind: "rect";
  rect: RectMm;
  label?: string;
};

export type PolygonLassoRegion = {
  kind: "polygon";
  points: PointMm[];
  label?: string;
};

export type LassoRegion = RectLassoRegion | PolygonLassoRegion;

export type ScopedRunPolicyOptions = {
  includeLockedCanvasNodes?: boolean;
  allowArtboardChanges?: boolean;
  allowPaletteChanges?: boolean;
  allowMotionChanges?: boolean;
  allowMetadataChanges?: boolean;
  allowNewNodesOutsideRegion?: boolean;
};

export type ScopedRunPolicy = {
  region: LassoRegion;
  regionBoundsMm: RectMm;
  editableNodeIds: Id[];
  lockedNodeIds: Id[];
  allowArtboardChanges: boolean;
  allowPaletteChanges: boolean;
  allowMotionChanges: boolean;
  allowMetadataChanges: boolean;
  allowNewNodesOutsideRegion: boolean;
};

export type EditableNodeSummary = {
  id: Id;
  type: NodeType;
  name: string;
  boundsMm: Box | null;
  detail?: string;
};

export type SpatialPromptEnvelope = {
  policy: ScopedRunPolicy;
  regionSummary: string;
  editableNodeSummaries: EditableNodeSummary[];
  systemConstraintBlock: string;
  promptText: string;
};

export type ScopeViolationKind =
  | "locked_node_modified"
  | "locked_node_removed"
  | "out_of_scope_addition"
  | "locked_symbol_modified"
  | "unauthorized_artboard_change"
  | "unauthorized_palette_change"
  | "unauthorized_motion_change"
  | "unauthorized_metadata_change";

export type ScopeViolation = {
  kind: ScopeViolationKind;
  hunkId: string;
  nodeId?: Id;
  symbolId?: Id;
  reason: string;
};

export type ScopedPolicyEnforcementResult = {
  doc: FigSmithDocV1;
  editBatch: Edit[];
  appliedHunkIds: string[];
  rejectedHunkIds: string[];
  violations: ScopeViolation[];
  clean: boolean;
};

export type CanvasCommentPin = {
  id: Id;
  xMm: Mm;
  yMm: Mm;
  nodeId?: Id;
  text: string;
  author: string;
  resolved: boolean;
  mentionsCopilot: boolean;
  createdAtMs?: number;
  ruleCode?: string;
};

const EPS = 1e-9;

/** Normalize a RectMm so w >= 0 and h >= 0. */
export function normalizeRectMm(rect: RectMm): RectMm {
  const x = rect.w >= 0 ? rect.x : rect.x + rect.w;
  const y = rect.h >= 0 ? rect.y : rect.y + rect.h;
  return { x, y, w: Math.abs(rect.w), h: Math.abs(rect.h) };
}

/** Axis-aligned bounding box of a LassoRegion. */
export function lassoRegionBounds(region: LassoRegion): RectMm {
  if (region.kind === "rect") return normalizeRectMm(region.rect);
  if (region.points.length === 0) return { x: 0, y: 0, w: 0, h: 0 };
  let x0 = Infinity;
  let y0 = Infinity;
  let x1 = -Infinity;
  let y1 = -Infinity;
  for (const p of region.points) {
    if (p.x < x0) x0 = p.x;
    if (p.y < y0) y0 = p.y;
    if (p.x > x1) x1 = p.x;
    if (p.y > y1) y1 = p.y;
  }
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}

/** Inclusive AABB-AABB overlap test (handles zero-area line/point boxes cleanly). */
export function rectsIntersect(a: RectMm, b: RectMm): boolean {
  const na = normalizeRectMm(a);
  const nb = normalizeRectMm(b);
  return (
    na.x <= nb.x + nb.w + EPS &&
    nb.x <= na.x + na.w + EPS &&
    na.y <= nb.y + nb.h + EPS &&
    nb.y <= na.y + na.h + EPS
  );
}

export function pointInRect(pt: PointMm, rect: RectMm): boolean {
  const r = normalizeRectMm(rect);
  return pt.x >= r.x - EPS && pt.x <= r.x + r.w + EPS && pt.y >= r.y - EPS && pt.y <= r.y + r.h + EPS;
}

function pointOnSegment(p: PointMm, a: PointMm, b: PointMm): boolean {
  const cross = (p.y - a.y) * (b.x - a.x) - (p.x - a.x) * (b.y - a.y);
  if (Math.abs(cross) > 1e-7 * Math.max(1, Math.hypot(b.x - a.x, b.y - a.y))) return false;
  return (
    p.x >= Math.min(a.x, b.x) - EPS &&
    p.x <= Math.max(a.x, b.x) + EPS &&
    p.y >= Math.min(a.y, b.y) - EPS &&
    p.y <= Math.max(a.y, b.y) + EPS
  );
}

function orientation(a: PointMm, b: PointMm, c: PointMm): number {
  const v = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
  if (Math.abs(v) <= EPS) return 0;
  return v > 0 ? 1 : -1;
}

function segmentsIntersect(a: PointMm, b: PointMm, c: PointMm, d: PointMm): boolean {
  const o1 = orientation(a, b, c);
  const o2 = orientation(a, b, d);
  const o3 = orientation(c, d, a);
  const o4 = orientation(c, d, b);
  if (o1 !== o2 && o3 !== o4) return true;
  if (o1 === 0 && pointOnSegment(c, a, b)) return true;
  if (o2 === 0 && pointOnSegment(d, a, b)) return true;
  if (o3 === 0 && pointOnSegment(a, c, d)) return true;
  if (o4 === 0 && pointOnSegment(b, c, d)) return true;
  return false;
}

/**
 * Exact point-in-polygon test (ray-casting even-odd rule with inclusive edge/vertex boundary check).
 * Supports both convex and concave simple polygons.
 */
export function pointInPolygon(pt: PointMm, polygon: readonly PointMm[]): boolean {
  const n = polygon.length;
  if (n < 3) return false;

  // Boundary check first
  for (let i = 0, j = n - 1; i < n; j = i++) {
    if (pointOnSegment(pt, polygon[j], polygon[i])) return true;
  }

  // Ray-casting along +x
  let inside = false;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const pi = polygon[i];
    const pj = polygon[j];
    const crossesY = (pi.y > pt.y) !== (pj.y > pt.y);
    if (crossesY) {
      const intersectX = pi.x + ((pt.y - pi.y) * (pj.x - pi.x)) / (pj.y - pi.y);
      if (pt.x < intersectX) inside = !inside;
    }
  }
  return inside;
}

/**
 * Exact polygon vs axis-aligned bounding box intersection test:
 * 1. Fast AABB rejection.
 * 2. Any polygon vertex inside box.
 * 3. Any box corner (or center) inside polygon.
 * 4. Any polygon edge intersecting any box edge.
 */
export function polygonIntersectsBox(polygon: readonly PointMm[], box: Box): boolean {
  if (polygon.length < 3) return false;
  const polyBox = lassoRegionBounds({ kind: "polygon", points: polygon as PointMm[] });
  const normBox = normalizeRectMm(box);
  if (!rectsIntersect(polyBox, normBox)) return false;

  // Condition 2: any polygon vertex inside box
  for (const p of polygon) {
    if (pointInRect(p, normBox)) return true;
  }

  // Condition 3: any box corner or center inside polygon
  const boxCorners: PointMm[] = [
    { x: normBox.x, y: normBox.y },
    { x: normBox.x + normBox.w, y: normBox.y },
    { x: normBox.x + normBox.w, y: normBox.y + normBox.h },
    { x: normBox.x, y: normBox.y + normBox.h },
  ];
  for (const c of boxCorners) {
    if (pointInPolygon(c, polygon)) return true;
  }
  if (pointInPolygon({ x: normBox.x + normBox.w / 2, y: normBox.y + normBox.h / 2 }, polygon)) {
    return true;
  }

  // Condition 4: any polygon edge intersects any box edge
  const boxEdges: Array<[PointMm, PointMm]> = [
    [boxCorners[0], boxCorners[1]],
    [boxCorners[1], boxCorners[2]],
    [boxCorners[2], boxCorners[3]],
    [boxCorners[3], boxCorners[0]],
  ];
  const n = polygon.length;
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const p1 = polygon[j];
    const p2 = polygon[i];
    for (const [b1, b2] of boxEdges) {
      if (segmentsIntersect(p1, p2, b1, b2)) return true;
    }
  }

  return false;
}

export function pointInLassoRegion(pt: PointMm, region: LassoRegion): boolean {
  if (region.kind === "rect") return pointInRect(pt, region.rect);
  return pointInPolygon(pt, region.points);
}

export function boxIntersectsLassoRegion(box: Box, region: LassoRegion): boolean {
  if (region.kind === "rect") return rectsIntersect(region.rect, box);
  return polygonIntersectsBox(region.points, box);
}

export function nodeIntersectsLasso(
  doc: FigSmithDocV1,
  nodeId: Id,
  region: LassoRegion,
  pm: ParentMap = parentMap(doc),
): boolean {
  const b = worldBounds(doc, nodeId, pm);
  if (!b) return false;
  return boxIntersectsLassoRegion(b, region);
}

function isNodeCanvasLocked(doc: FigSmithDocV1, nodeId: Id, pm: ParentMap): boolean {
  const n = doc.nodes[nodeId];
  if (!n) return false;
  if (n.locked) return true;
  const loc = pm.get(nodeId);
  if (loc) {
    const layer = doc.layers.find((l) => l.id === loc.layer);
    if (layer?.locked) return true;
    let cur = loc.parent;
    while (cur) {
      if (doc.nodes[cur]?.locked) return true;
      cur = pm.get(cur)?.parent ?? null;
    }
  }
  return false;
}

/**
 * Compute a deterministic `ScopedRunPolicy` partitioning `doc.nodes` into
 * `editableNodeIds` (intersecting `region` and unlocked) and `lockedNodeIds` (all others).
 */
export function buildScopedRunPolicy(
  doc: FigSmithDocV1,
  region: LassoRegion,
  options: ScopedRunPolicyOptions = {},
): ScopedRunPolicy {
  const pm = parentMap(doc);
  const editableSet = new Set<Id>();
  const lockedSet = new Set<Id>();

  for (const nodeId of Object.keys(doc.nodes).sort()) {
    const inRegion = nodeIntersectsLasso(doc, nodeId, region, pm);
    const canvasLocked = !options.includeLockedCanvasNodes && isNodeCanvasLocked(doc, nodeId, pm);
    if (inRegion && !canvasLocked) {
      editableSet.add(nodeId);
    } else {
      lockedSet.add(nodeId);
    }
  }

  // Any GroupNode containing >= 1 locked descendant must itself be locked so group-level
  // transforms, visibility, opacity, or deletion cannot silently mutate locked descendants.
  for (const lockedId of [...lockedSet]) {
    let anc = pm.get(lockedId)?.parent ?? null;
    const seen = new Set<Id>();
    while (anc && !seen.has(anc)) {
      seen.add(anc);
      if (editableSet.has(anc)) {
        editableSet.delete(anc);
        lockedSet.add(anc);
      }
      anc = pm.get(anc)?.parent ?? null;
    }
  }

  const editableNodeIds = [...editableSet].sort();
  const lockedNodeIds = [...lockedSet].sort();

  return {
    region,
    regionBoundsMm: lassoRegionBounds(region),
    editableNodeIds,
    lockedNodeIds,
    allowArtboardChanges: options.allowArtboardChanges ?? false,
    allowPaletteChanges: options.allowPaletteChanges ?? false,
    allowMotionChanges: options.allowMotionChanges ?? false,
    allowMetadataChanges: options.allowMetadataChanges ?? false,
    allowNewNodesOutsideRegion: options.allowNewNodesOutsideRegion ?? false,
  };
}

function summarizeNodeDetail(node: SceneNode, redact: boolean): string | undefined {
  switch (node.type) {
    case "text":
      return redact
        ? `text=[REDACTED_R18] (${node.runs.length} run${node.runs.length === 1 ? "" : "s"}, ${node.fontPt}pt)`
        : `text="${node.runs.map((r) => r.text).join("").slice(0, 60)}"`;
    case "icon":
      return `iconId=${node.iconId}`;
    case "connector":
      return `${node.kind}: ${node.from.nodeId}:${node.from.port} -> ${node.to.nodeId}:${node.to.port}`;
    case "shape":
      return `shape=${node.kind}`;
    case "group":
      return node.panel
        ? `panel=${node.panel.letter} (${node.children.length} children)`
        : `group (${node.children.length} children)`;
    case "scale_bar":
      return `${node.lengthUm} ${node.unit} on ${node.panelId}`;
    case "labware":
      return `labware=${node.kind}`;
    case "microplate":
      return `${node.format}-well plate`;
    case "data_plot":
      return redact
        ? `data_plot=${node.plotKind} (${node.series.length} series, [REDACTED_R18])`
        : `data_plot=${node.plotKind} (${node.series.length} series)`;
    case "parametric_protein":
      return `protein=${node.renderStyle ?? "cartoon_ribbon"} (${node.pinnedResidues?.length ?? 0} pinned)`;
    default:
      return undefined;
  }
}

/**
 * Build a deterministic prompt-context envelope anchoring Copilot strictly to the lassoed region.
 * Under `metrics_only_redaction` / `airgapped_local_only`, scrubs raw `TextNode` strings,
 * user-authored node names, and custom region labels so sensitive text never leaks (R13-FATAL-5).
 */
export function buildSpatialPromptEnvelope(
  doc: FigSmithDocV1,
  region: LassoRegion,
  userPrompt: string,
  policy: ScopedRunPolicy = buildScopedRunPolicy(doc, region),
  privacyTier: PrivacyTier = "open_local_default",
): SpatialPromptEnvelope {
  const redact = privacyTier !== "open_local_default";
  const pm = parentMap(doc);
  const rb = policy.regionBoundsMm;
  const labelPrefix = !redact && region.label ? `${region.label} — ` : "";
  const geomDesc =
    region.kind === "rect"
      ? `rect (${mm3(rb.x)}, ${mm3(rb.y)}, ${mm3(rb.w)}x${mm3(rb.h)} mm)`
      : `polygon (${region.points.length} vertices, bounds ${mm3(rb.x)}, ${mm3(rb.y)}, ${mm3(rb.w)}x${mm3(rb.h)} mm)`;
  const regionSummary = `${labelPrefix}${geomDesc}`;

  const editableNodeSummaries: EditableNodeSummary[] = [];
  for (const id of policy.editableNodeIds) {
    if (!Object.hasOwn(doc.nodes, id)) continue;
    const node = doc.nodes[id];
    const bounds = worldBounds(doc, id, pm);
    editableNodeSummaries.push({
      id,
      type: node.type,
      name: redact ? id : node.name,
      boundsMm: bounds
        ? { x: mm3(bounds.x), y: mm3(bounds.y), w: mm3(bounds.w), h: mm3(bounds.h) }
        : null,
      detail: summarizeNodeDetail(node, redact),
    });
  }

  const editableLines =
    editableNodeSummaries.length > 0
      ? editableNodeSummaries
          .map((s) => {
            const bStr = s.boundsMm
              ? `[${s.boundsMm.x},${s.boundsMm.y} ${s.boundsMm.w}x${s.boundsMm.h}mm]`
              : "[unbounded]";
            const namePart = redact ? "" : `, "${s.name}"`;
            return `- ${s.id} (${s.type}${namePart}) ${bStr}${s.detail ? ` · ${s.detail}` : ""}`;
          })
          .join("\n")
      : "- (none — empty region; you may add new nodes strictly inside this region)";

  const lockedPreview =
    policy.lockedNodeIds.length > 0
      ? `${policy.lockedNodeIds.length} locked node(s) outside scope (${policy.lockedNodeIds.slice(0, 12).join(", ")}${policy.lockedNodeIds.length > 12 ? ", ..." : ""})`
      : "0 locked nodes";

  const systemConstraintBlock = [
    `[SPATIAL SCOPE LOCK — FigSmith ScopedRunPolicy]`,
    `Document: ${doc.documentId} (${doc.journalPreset}, ${doc.artboard.widthMm}x${doc.artboard.heightMm} mm)`,
    `Lasso Region: ${regionSummary}`,
    `Editable Nodes (${editableNodeSummaries.length}):`,
    editableLines,
    `Locked Boundary: ${lockedPreview}.`,
    `Hard Rules:`,
    `1. ONLY modify or remove nodes listed in Editable Nodes.`,
    `2. NEVER modify, move, restyle, or delete any node in Locked Boundary.`,
    `3. Place any newly created nodes inside the Lasso Region bounds (${mm3(rb.x)}..${mm3(rb.x + rb.w)} mm, ${mm3(rb.y)}..${mm3(rb.y + rb.h)} mm).`,
    `4. Shared attribution/symbol ledger updates strictly required by newly added in-scope icons/symbols are permitted.`,
    `5. Do NOT change artboard dimensions, palette/theme, or motion unless explicitly permitted.`,
  ].join("\n");

  const promptText = `${systemConstraintBlock}\n\n[USER REQUEST]\n${userPrompt.trim()}`;

  return {
    policy,
    regionSummary,
    editableNodeSummaries,
    systemConstraintBlock,
    promptText,
  };
}

type LockedNodeInvariantState = {
  mat: Mat;
  visible: boolean;
  opacity: number;
  layer: Id | null;
  parentChain: Id[];
};

function computeLockedNodeState(
  doc: FigSmithDocV1,
  nodeId: Id,
  pm: ParentMap,
): LockedNodeInvariantState | null {
  if (!Object.hasOwn(doc.nodes, nodeId)) return null;
  const node = doc.nodes[nodeId];
  const loc = pm.get(nodeId);
  const layerId = loc?.layer ?? null;
  const layer = layerId ? doc.layers.find((l) => l.id === layerId) : undefined;
  let visible = (layer ? layer.visible : true) && node.visible;
  let opacity = node.opacity;
  const parentChain: Id[] = [];
  let cur = loc?.parent ?? null;
  const seen = new Set<Id>();
  while (cur && !seen.has(cur)) {
    seen.add(cur);
    parentChain.push(cur);
    const anc = Object.hasOwn(doc.nodes, cur) ? doc.nodes[cur] : undefined;
    if (anc) {
      if (!anc.visible) visible = false;
      opacity *= anc.opacity;
    }
    cur = pm.get(cur)?.parent ?? null;
  }
  return {
    mat: worldMatrix(doc, nodeId, pm),
    visible,
    opacity,
    layer: layerId,
    parentChain,
  };
}

function lockedStateChanged(a: LockedNodeInvariantState, b: LockedNodeInvariantState): string | null {
  for (let i = 0; i < 6; i++) {
    if (Math.abs(a.mat[i] - b.mat[i]) > 1e-6) return "world transform changed";
  }
  if (a.visible !== b.visible) return "effective visibility changed";
  if (Math.abs(a.opacity - b.opacity) > 1e-6) return "effective opacity changed";
  if (a.layer !== b.layer) return "layer membership changed";
  if (
    a.parentChain.length !== b.parentChain.length ||
    a.parentChain.some((id, idx) => b.parentChain[idx] !== id)
  ) {
    return "parent chain changed";
  }
  return null;
}

/**
 * Filter and reject any unauthorized out-of-scope mutations against `policy` while allowing
 * strictly necessary shared-ledger updates (such as `attribution` credits or `symbols` needed
 * by icons/nodes added inside the lasso).
 *
 * Returns a `validateDoc`-clean filtered document, its atomic `Edit[]` batch, and structured `violations`.
 */
export function enforceScopedRunPolicy(
  baseDoc: FigSmithDocV1,
  proposedDoc: FigSmithDocV1,
  policy: ScopedRunPolicy,
  existingReport?: GhostDiffReport,
): ScopedPolicyEnforcementResult {
  const report = existingReport ?? diffDocuments(baseDoc, proposedDoc);
  const basePM = parentMap(baseDoc);
  const propPM = parentMap(proposedDoc);

  // Propagate locked status upward to any ancestor group containing >= 1 locked descendant
  // (protects even manually constructed policies that forgot to lock an ancestor group).
  const lockedSet = new Set(policy.lockedNodeIds);
  for (const lid of [...lockedSet]) {
    let anc = basePM.get(lid)?.parent ?? null;
    const seen = new Set<Id>();
    while (anc && !seen.has(anc)) {
      seen.add(anc);
      lockedSet.add(anc);
      anc = basePM.get(anc)?.parent ?? null;
    }
  }

  const baseLockedLayerIds = new Set(baseDoc.layers.filter((l) => l.locked).map((l) => l.id));
  const propLockedLayerIds = new Set(proposedDoc.layers.filter((l) => l.locked).map((l) => l.id));

  // Collect symbol IDs referenced by locked base nodes so we protect them from unauthorized modification/removal
  const lockedSymbolIds = new Set<Id>();
  const collectLockedSymbols = (symId: Id) => {
    if (lockedSymbolIds.has(symId)) return;
    lockedSymbolIds.add(symId);
    const sym = baseDoc.symbols?.[symId];
    if (!sym) return;
    for (const sn of Object.values(sym.nodes)) {
      if (sn.type === "group" && sn.symbolRef) collectLockedSymbols(sn.symbolRef);
    }
  };
  for (const lid of lockedSet) {
    const ln = baseDoc.nodes[lid];
    if (ln?.type === "group" && ln.symbolRef) collectLockedSymbols(ln.symbolRef);
  }

  const allowedCandidates: string[] = [];
  const rejectedIds: string[] = [];
  const violations: ScopeViolation[] = [];

  for (const hunk of report.hunks) {
    switch (hunk.kind) {
      case "ModifyNode": {
        if (lockedSet.has(hunk.nodeId)) {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "locked_node_modified",
            hunkId: hunk.id,
            nodeId: hunk.nodeId,
            reason: `Unauthorized modification of out-of-scope locked node "${hunk.nodeId}"`,
          });
        } else {
          allowedCandidates.push(hunk.id);
        }
        break;
      }
      case "RemoveNode": {
        if (lockedSet.has(hunk.nodeId)) {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "locked_node_removed",
            hunkId: hunk.id,
            nodeId: hunk.nodeId,
            reason: `Unauthorized removal of out-of-scope locked node "${hunk.nodeId}"`,
          });
        } else {
          allowedCandidates.push(hunk.id);
        }
        break;
      }
      case "AddNode": {
        // Reject any addition into a locked parent group or a locked layer (even if allowNewNodesOutsideRegion is true)
        const loc = propPM.get(hunk.nodeId);
        const targetLayerId = loc?.layer ?? hunk.layerId;
        let lockedAncestor: Id | null = null;
        let anc = loc?.parent ?? hunk.parentId ?? null;
        const seenAnc = new Set<Id>();
        while (anc && !seenAnc.has(anc)) {
          seenAnc.add(anc);
          if (
            lockedSet.has(anc) ||
            baseDoc.nodes[anc]?.locked ||
            proposedDoc.nodes[anc]?.locked
          ) {
            lockedAncestor = anc;
            break;
          }
          anc = propPM.get(anc)?.parent ?? null;
        }
        const intoLockedLayer =
          Boolean(targetLayerId) &&
          (baseLockedLayerIds.has(targetLayerId) || propLockedLayerIds.has(targetLayerId));

        if (lockedAncestor) {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "out_of_scope_addition",
            hunkId: hunk.id,
            nodeId: hunk.nodeId,
            reason: `Unauthorized addition of "${hunk.nodeId}" into locked parent group "${lockedAncestor}"`,
          });
        } else if (intoLockedLayer) {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "out_of_scope_addition",
            hunkId: hunk.id,
            nodeId: hunk.nodeId,
            reason: `Unauthorized addition of "${hunk.nodeId}" into locked layer "${targetLayerId}"`,
          });
        } else if (policy.allowNewNodesOutsideRegion) {
          allowedCandidates.push(hunk.id);
        } else {
          const inRegion = nodeIntersectsLasso(proposedDoc, hunk.nodeId, policy.region, propPM);
          if (inRegion) {
            allowedCandidates.push(hunk.id);
          } else {
            rejectedIds.push(hunk.id);
            violations.push({
              kind: "out_of_scope_addition",
              hunkId: hunk.id,
              nodeId: hunk.nodeId,
              reason: `Newly added node "${hunk.nodeId}" falls outside the lassoed spatial region`,
            });
          }
        }
        break;
      }
      case "ModifyCredits": {
        // Shared ledger updates: do NOT eagerly accept unreferenced credits, and do NOT flag
        // newly added credits as violations — resolveHunkSelection will auto-include every
        // credit strictly required by accepted in-scope icons/nodes/symbols!
        if (hunk.changeType === "remove") {
          // Only allow removing credits no longer referenced (survival check protects locked nodes)
          allowedCandidates.push(hunk.id);
        }
        break;
      }
      case "ModifySymbol": {
        if (hunk.changeType === "add") {
          // Let dependency closure pull in newly added symbols referenced by in-scope nodes
        } else if (lockedSymbolIds.has(hunk.symbolId)) {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "locked_symbol_modified",
            hunkId: hunk.id,
            symbolId: hunk.symbolId,
            reason: `Unauthorized ${hunk.changeType} of symbol "${hunk.symbolId}" referenced by locked nodes`,
          });
        } else {
          allowedCandidates.push(hunk.id);
        }
        break;
      }
      case "ModifyArtboard": {
        if (policy.allowArtboardChanges) {
          allowedCandidates.push(hunk.id);
        } else {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "unauthorized_artboard_change",
            hunkId: MODIFY_ARTBOARD_HUNK_ID,
            reason: "Unauthorized artboard/preset change outside scoped run policy",
          });
        }
        break;
      }
      case "ModifyPalette": {
        if (policy.allowPaletteChanges) {
          allowedCandidates.push(hunk.id);
        } else {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "unauthorized_palette_change",
            hunkId: MODIFY_PALETTE_HUNK_ID,
            reason: "Unauthorized theme/palette change outside scoped run policy",
          });
        }
        break;
      }
      case "ModifyMotion": {
        if (policy.allowMotionChanges) {
          allowedCandidates.push(hunk.id);
        } else {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "unauthorized_motion_change",
            hunkId: MODIFY_MOTION_HUNK_ID,
            reason: "Unauthorized motion timeline change outside scoped run policy",
          });
        }
        break;
      }
      case "ModifyMetadata": {
        if (policy.allowMetadataChanges) {
          allowedCandidates.push(hunk.id);
        } else {
          rejectedIds.push(hunk.id);
          violations.push({
            kind: "unauthorized_metadata_change",
            hunkId: MODIFY_METADATA_HUNK_ID,
            reason: "Unauthorized figure title/caption metadata change outside scoped run policy",
          });
        }
        break;
      }
    }
  }

  // Snapshot base-doc world matrix, effective visibility, effective opacity, and parent chain for every locked node.
  const baseLockedStates = new Map<Id, LockedNodeInvariantState>();
  for (const lid of lockedSet) {
    const st = computeLockedNodeState(baseDoc, lid, basePM);
    if (st) baseLockedStates.set(lid, st);
  }

  const rejectedSet = new Set(rejectedIds);
  let resolution = resolveHunkSelection(report, allowedCandidates, rejectedSet);
  let applied = applySelectedHunks(baseDoc, proposedDoc, resolution.resolvedIds, {
    report,
    rejectedHunkIds: rejectedSet,
  });

  // Post-apply invariance verification: ensure NO locked node's world matrix, visibility,
  // effective opacity, or parent chain drifted via any accepted ancestor/wrapper/sibling hunk.
  const maxGuardPasses = report.hunks.length + 2;
  for (let pass = 0; pass < maxGuardPasses; pass++) {
    const nextPM = parentMap(applied.doc);
    const newlyForbidden: string[] = [];
    for (const [lid, baseState] of baseLockedStates.entries()) {
      const nextState = computeLockedNodeState(applied.doc, lid, nextPM);
      const diffReason = !nextState ? "node disappeared" : lockedStateChanged(baseState, nextState);
      if (!diffReason) continue;

      const resolved = new Set(applied.resolution.resolvedIds);
      const candidates = new Set<string>();
      for (const hid of [modifyNodeHunkId(lid), removeNodeHunkId(lid)]) {
        if (resolved.has(hid)) candidates.add(hid);
      }
      for (const anc of [...baseState.parentChain, ...(nextState?.parentChain ?? [])]) {
        for (const hid of [addNodeHunkId(anc), modifyNodeHunkId(anc), removeNodeHunkId(anc)]) {
          if (resolved.has(hid)) candidates.add(hid);
        }
      }
      if (candidates.size === 0) {
        // Fallback: reject any remaining accepted node/artboard hunks so locked state is strictly preserved
        for (const hid of resolved) {
          const h = report.hunkById[hid];
          if (h && h.kind !== "ModifyCredits") candidates.add(hid);
        }
      }
      for (const hid of candidates) {
        if (!rejectedSet.has(hid)) {
          rejectedSet.add(hid);
          newlyForbidden.push(hid);
          violations.push({
            kind: "locked_node_modified",
            hunkId: hid,
            nodeId: lid,
            reason: `Blocked "${hid}" because locked node "${lid}" invariant failed (${diffReason})`,
          });
        }
      }
    }
    if (newlyForbidden.length === 0) break;
    resolution = resolveHunkSelection(report, allowedCandidates, rejectedSet);
    applied = applySelectedHunks(baseDoc, proposedDoc, resolution.resolvedIds, {
      report,
      rejectedHunkIds: rejectedSet,
    });
  }

  const allRejected = Array.from(new Set([...rejectedSet, ...resolution.autoExcludedIds])).sort();

  return {
    doc: applied.doc,
    editBatch: applied.editBatch,
    appliedHunkIds: applied.resolution.resolvedIds,
    rejectedHunkIds: allRejected,
    violations,
    clean: violations.length === 0,
  };
}

// ---- Canvas-Anchored Comment Pins (@copilot & Reviewer #2) ----

const COPILOT_MENTION_RE = /(^|[\s([{"'])@copilot\b/i;

export function detectCopilotMention(text: string): boolean {
  return COPILOT_MENTION_RE.test(text);
}

export type CreateCommentPinInput = {
  id: Id;
  xMm: Mm;
  yMm: Mm;
  nodeId?: Id;
  text: string;
  author: string;
  resolved?: boolean;
  mentionsCopilot?: boolean;
  createdAtMs?: number;
  ruleCode?: string;
};

export function createCommentPin(input: CreateCommentPinInput): CanvasCommentPin {
  const pin: CanvasCommentPin = {
    id: input.id,
    xMm: mm3(input.xMm),
    yMm: mm3(input.yMm),
    text: input.text,
    author: input.author,
    resolved: input.resolved ?? false,
    mentionsCopilot: input.mentionsCopilot ?? detectCopilotMention(input.text),
  };
  if (input.nodeId !== undefined) pin.nodeId = input.nodeId;
  if (input.createdAtMs !== undefined) pin.createdAtMs = input.createdAtMs;
  if (input.ruleCode !== undefined) pin.ruleCode = input.ruleCode;
  return pin;
}

export function setCommentPinResolved(pin: CanvasCommentPin, resolved: boolean): CanvasCommentPin {
  return { ...pin, resolved };
}

export function commentPinsInRegion(
  pins: readonly CanvasCommentPin[],
  region: LassoRegion,
): CanvasCommentPin[] {
  return pins.filter((p) => pointInLassoRegion({ x: p.xMm, y: p.yMm }, region));
}

/**
 * Derive a rectangular LassoRegion anchored on a `CanvasCommentPin` (using its anchored
 * `nodeId` world bounds + padding when available, or a centered square around `(xMm, yMm)`).
 */
export function createLassoFromCommentPin(
  doc: FigSmithDocV1,
  pin: CanvasCommentPin,
  padOrRadiusMm = 10,
): RectLassoRegion {
  const pad = Math.max(0, padOrRadiusMm);
  if (pin.nodeId && Object.hasOwn(doc.nodes, pin.nodeId)) {
    const b = worldBounds(doc, pin.nodeId);
    if (b) {
      return {
        kind: "rect",
        rect: {
          x: mm3(b.x - pad),
          y: mm3(b.y - pad),
          w: mm3(b.w + 2 * pad),
          h: mm3(b.h + 2 * pad),
        },
        label: `Comment pin ${pin.id} (anchored to ${pin.nodeId})`,
      };
    }
  }
  return {
    kind: "rect",
    rect: {
      x: mm3(pin.xMm - pad),
      y: mm3(pin.yMm - pad),
      w: mm3(2 * pad),
      h: mm3(2 * pad),
    },
    label: `Comment pin ${pin.id} at (${pin.xMm}, ${pin.yMm}) mm`,
  };
}

/**
 * Build a scoped Copilot prompt envelope anchored to a `@copilot` or Reviewer #2 comment pin.
 */
export function buildCommentPinPromptEnvelope(
  doc: FigSmithDocV1,
  pin: CanvasCommentPin,
  padOrRadiusMm = 10,
  options: ScopedRunPolicyOptions = {},
): SpatialPromptEnvelope {
  const region = createLassoFromCommentPin(doc, pin, padOrRadiusMm);
  const policy = buildScopedRunPolicy(doc, region, options);
  const ruleTag = pin.ruleCode ? ` [${pin.ruleCode}]` : "";
  const prompt = `Resolve canvas comment from ${pin.author}${ruleTag} at (${pin.xMm}, ${pin.yMm}) mm${pin.nodeId ? ` on node "${pin.nodeId}"` : ""}: ${pin.text}`;
  return buildSpatialPromptEnvelope(doc, region, prompt, policy);
}
