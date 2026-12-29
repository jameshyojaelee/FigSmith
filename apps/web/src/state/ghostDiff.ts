// Deterministic Shadow ProposalBranch Ghost Visual Diff & Dependency-Closed Hunk Resolution.
// Produces atomic, 1-step-undoable Edit[] batches guaranteed to pass validateDoc on every subset.
import { encodeCanonical, mm3 } from "../scene/canonical";
import { parentMap, worldBounds, type ParentMap } from "../scene/geometry";
import { applyEdits, type CreditResolver } from "../scene/store";
import type {
  Artboard,
  ArtboardSpec,
  Box,
  Credit,
  Edit,
  FigSmithDocV1,
  GroupNode,
  Id,
  Layer,
  Motion,
  MotionHook,
  NodeType,
  Point,
  Preset,
  SceneNode,
  Source,
  SymbolDef,
  Theme,
} from "../scene/types";
import { validateDoc } from "../scene/validate";

export type FigSmithDoc = FigSmithDocV1;

function ownGet<T>(map: Record<string, T> | undefined, key: string): T | undefined {
  return map && Object.hasOwn(map, key) ? map[key] : undefined;
}

function clone<T>(v: T): T {
  return structuredClone(v);
}

function canonicalEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (a === undefined || b === undefined) return a === b;
  return encodeCanonical(a) === encodeCanonical(b);
}

function boxCenter(b: Box | null): Point | null {
  if (!b) return null;
  return [mm3(b.x + b.w / 2), mm3(b.y + b.h / 2)];
}

export type PropertyDiff = {
  property: string;
  before: unknown;
  after: unknown;
};

export type AddNodeHunk = {
  id: string;
  kind: "AddNode";
  nodeId: Id;
  nodeType: NodeType;
  label: string;
  proposedNode: SceneNode;
  parentId: Id | null;
  layerId: Id;
  proposedBounds: Box | null;
  dependsOn: string[];
};

export type RemoveNodeHunk = {
  id: string;
  kind: "RemoveNode";
  nodeId: Id;
  nodeType: NodeType;
  label: string;
  baseNode: SceneNode;
  parentId: Id | null;
  layerId: Id;
  baseBounds: Box | null;
  dependsOn: string[];
};

export type ModifyNodeHunk = {
  id: string;
  kind: "ModifyNode";
  nodeId: Id;
  nodeType: NodeType;
  label: string;
  baseNode: SceneNode;
  proposedNode: SceneNode;
  baseBounds: Box | null;
  proposedBounds: Box | null;
  displacementMm: { dx: number; dy: number };
  propertyDiffs: PropertyDiff[];
  reparented: boolean;
  dependsOn: string[];
};

export type ModifyArtboardHunk = {
  id: string;
  kind: "ModifyArtboard";
  label: string;
  basePreset: Preset;
  proposedPreset: Preset;
  baseArtboard: Artboard;
  proposedArtboard: Artboard;
  baseArtboards: ArtboardSpec[] | undefined;
  proposedArtboards: ArtboardSpec[] | undefined;
  propertyDiffs: PropertyDiff[];
  dependsOn: string[];
};

export type ModifyPaletteHunk = {
  id: string;
  kind: "ModifyPalette";
  label: string;
  baseTheme: Theme;
  proposedTheme: Theme;
  propertyDiffs: PropertyDiff[];
  dependsOn: string[];
};

export type ModifyMotionHunk = {
  id: string;
  kind: "ModifyMotion";
  label: string;
  baseMotion: Motion | undefined;
  proposedMotion: Motion | undefined;
  dependsOn: string[];
};

export type ModifyCreditsHunk = {
  id: string;
  kind: "ModifyCredits";
  creditId: Id;
  changeType: "add" | "remove" | "modify";
  label: string;
  baseCredit: Credit | null;
  proposedCredit: Credit | null;
  dependsOn: string[];
};

export type ModifySymbolHunk = {
  id: string;
  kind: "ModifySymbol";
  symbolId: Id;
  changeType: "add" | "remove" | "modify";
  label: string;
  baseSymbol: SymbolDef | null;
  proposedSymbol: SymbolDef | null;
  dependsOn: string[];
};

export type ModifyMetadataHunk = {
  id: string;
  kind: "ModifyMetadata";
  label: string;
  baseTitle: string;
  proposedTitle: string;
  baseCaptionPanelRefs: string[] | null;
  proposedCaptionPanelRefs: string[] | null;
  propertyDiffs: PropertyDiff[];
  dependsOn: string[];
};

export type ModifyMotionHooksHunk = {
  id: string;
  kind: "ModifyMotionHooks";
  label: string;
  baseMotionHooks: Record<Id, MotionHook> | undefined;
  proposedMotionHooks: Record<Id, MotionHook> | undefined;
  propertyDiffs: PropertyDiff[];
  dependsOn: string[];
};

export type ModifyLayersHunk = {
  id: string;
  kind: "ModifyLayers";
  label: string;
  baseLayers: Layer[];
  proposedLayers: Layer[];
  propertyDiffs: PropertyDiff[];
  dependsOn: string[];
};

export type ModifyProvenanceHunk = {
  id: string;
  kind: "ModifyProvenance";
  sourceId: Id;
  changeType: "add" | "remove" | "modify";
  label: string;
  baseSource: Source | null;
  proposedSource: Source | null;
  propertyDiffs: PropertyDiff[];
  dependsOn: string[];
};

export type GhostHunk =
  | AddNodeHunk
  | RemoveNodeHunk
  | ModifyNodeHunk
  | ModifyArtboardHunk
  | ModifyPaletteHunk
  | ModifyMotionHunk
  | ModifyMotionHooksHunk
  | ModifyLayersHunk
  | ModifyProvenanceHunk
  | ModifyCreditsHunk
  | ModifySymbolHunk
  | ModifyMetadataHunk;

export type GhostDiffSummary = {
  totalHunks: number;
  addedNodes: number;
  removedNodes: number;
  modifiedNodes: number;
  displacedNodes: number;
  artboardChanged: boolean;
  paletteChanged: boolean;
  motionChanged: boolean;
  motionHooksChanged: boolean;
  layersChanged: boolean;
  provenanceChanged: number;
  creditsChanged: number;
  symbolsChanged: number;
};

export type GhostDiffReport = {
  baseDocumentId: Id;
  proposedDocumentId: Id;
  hunks: GhostHunk[];
  hunkById: Record<string, GhostHunk>;
  summary: GhostDiffSummary;
  /** Snapshots kept so resolveHunkSelection has full topological context. */
  baseDoc: FigSmithDocV1;
  proposedDoc: FigSmithDocV1;
};

export type HunkResolutionResult = {
  resolvedIds: string[];
  autoIncludedIds: string[];
  autoExcludedIds: string[];
  reasons: Record<string, string>;
};

export type ApplyHunksResult = {
  doc: FigSmithDocV1;
  appliedCount: number;
  editBatch: Edit[];
  resolution: HunkResolutionResult;
};

export type GhostOverlayStyle = {
  strokeHex: string;
  fillHex: string;
  fillOpacity: number;
  dashed: boolean;
};

export type GhostOverlayItem =
  | {
      kind: "added";
      hunkId: string;
      nodeId: Id;
      nodeType: NodeType;
      label: string;
      boundsMm: Box;
      accepted: boolean;
      style: GhostOverlayStyle;
    }
  | {
      kind: "removed";
      hunkId: string;
      nodeId: Id;
      nodeType: NodeType;
      label: string;
      boundsMm: Box;
      accepted: boolean;
      style: GhostOverlayStyle;
    }
  | {
      kind: "displaced" | "modified";
      hunkId: string;
      nodeId: Id;
      nodeType: NodeType;
      label: string;
      baseBoundsMm: Box;
      proposedBoundsMm: Box;
      baseCenterMm: Point;
      proposedCenterMm: Point;
      displacementMm: { dx: number; dy: number; distanceMm: number };
      accepted: boolean;
      style: GhostOverlayStyle;
    };

export type ProposalBranch = {
  id: string;
  label: string;
  baseDoc: FigSmithDocV1;
  proposedDoc: FigSmithDocV1;
  report: GhostDiffReport;
  acceptedHunkIds: string[];
  rejectedHunkIds: string[];
  resolution: HunkResolutionResult;
};

export function addNodeHunkId(nodeId: Id): string {
  return `add-node:${nodeId}`;
}
export function removeNodeHunkId(nodeId: Id): string {
  return `remove-node:${nodeId}`;
}
export function modifyNodeHunkId(nodeId: Id): string {
  return `modify-node:${nodeId}`;
}
export function modifyCreditHunkId(creditId: Id): string {
  return `modify-credits:${creditId}`;
}
export function modifySymbolHunkId(symbolId: Id): string {
  return `modify-symbol:${symbolId}`;
}
export function modifyProvenanceHunkId(sourceId: Id): string {
  return `modify-provenance:${sourceId}`;
}
export const MODIFY_ARTBOARD_HUNK_ID = "modify-artboard";
export const MODIFY_PALETTE_HUNK_ID = "modify-palette";
export const MODIFY_MOTION_HUNK_ID = "modify-motion";
export const MODIFY_MOTION_HOOKS_HUNK_ID = "modify-motion-hooks";
export const MODIFY_LAYERS_HUNK_ID = "modify-layers";
export const MODIFY_METADATA_HUNK_ID = "modify-metadata";

function diffRecordFields(
  before: Record<string, unknown>,
  after: Record<string, unknown>,
  ignoreKeys: ReadonlySet<string> = new Set(),
): PropertyDiff[] {
  const keys = Array.from(new Set([...Object.keys(before), ...Object.keys(after)])).sort();
  const diffs: PropertyDiff[] = [];
  for (const key of keys) {
    if (ignoreKeys.has(key)) continue;
    const bv = before[key];
    const av = after[key];
    if (!canonicalEqual(bv, av)) {
      diffs.push({ property: key, before: bv, after: av });
    }
  }
  return diffs;
}

/**
 * Determine if a GroupNode's child order among surviving shared children changed,
 * ignoring purely added/removed children (which are owned by AddNode/RemoveNode hunks).
 */
function sharedChildrenReordered(baseChildren: readonly Id[], proposedChildren: readonly Id[]): boolean {
  const propSet = new Set(proposedChildren);
  const baseSet = new Set(baseChildren);
  const baseShared = baseChildren.filter((c) => propSet.has(c));
  const propShared = proposedChildren.filter((c) => baseSet.has(c));
  if (baseShared.length !== propShared.length) return true;
  for (let i = 0; i < baseShared.length; i++) {
    if (baseShared[i] !== propShared[i]) return true;
  }
  return false;
}

function collectNodeDirectDependencies(
  node: SceneNode,
  proposedDoc: FigSmithDocV1,
  baseDoc: FigSmithDocV1,
  proposedPM: ParentMap,
): string[] {
  const deps = new Set<string>();
  const addNodeDep = (targetId: Id) => {
    if (!Object.hasOwn(baseDoc.nodes, targetId) && Object.hasOwn(proposedDoc.nodes, targetId)) {
      deps.add(addNodeHunkId(targetId));
    }
  };
  const addCreditDep = (creditId: Id) => {
    if (!Object.hasOwn(baseDoc.attribution, creditId) && Object.hasOwn(proposedDoc.attribution, creditId)) {
      deps.add(modifyCreditHunkId(creditId));
    }
  };
  const addSymbolDep = (symId: Id) => {
    if (!ownGet(baseDoc.symbols, symId) && ownGet(proposedDoc.symbols, symId)) {
      deps.add(modifySymbolHunkId(symId));
    }
  };

  // Ancestor groups that are newly added
  let curParent = proposedPM.get(node.id)?.parent ?? null;
  while (curParent) {
    addNodeDep(curParent);
    curParent = proposedPM.get(curParent)?.parent ?? null;
  }

  for (const cid of node.creditIds) addCreditDep(cid);
  if (node.type === "icon") addCreditDep(node.iconId);
  if (node.type === "connector") {
    addNodeDep(node.from.nodeId);
    addNodeDep(node.to.nodeId);
  } else if (node.type === "scale_bar") {
    addNodeDep(node.panelId);
  } else if (node.type === "parametric_membrane") {
    for (const d of node.docks) addNodeDep(d.iconId);
  } else if (node.type === "linked_panel") {
    if (node.zoomSource) addNodeDep(node.zoomSource.panelId);
  } else if (node.type === "text") {
    if (node.pathId) addNodeDep(node.pathId);
  } else if (node.type === "group") {
    if (node.clipChildId) addNodeDep(node.clipChildId);
    if (node.symbolRef) addSymbolDep(node.symbolRef);
    if (node.repeat?.kind === "path") addNodeDep(node.repeat.pathId);
  }

  deps.delete(addNodeHunkId(node.id));
  return [...deps].sort();
}

function collectSymbolDirectDependencies(
  sym: SymbolDef,
  proposedDoc: FigSmithDocV1,
  baseDoc: FigSmithDocV1,
): string[] {
  const deps = new Set<string>();
  for (const n of Object.values(sym.nodes)) {
    for (const cid of n.creditIds) {
      if (!Object.hasOwn(baseDoc.attribution, cid) && Object.hasOwn(proposedDoc.attribution, cid)) {
        deps.add(modifyCreditHunkId(cid));
      }
    }
    if (n.type === "icon" && !Object.hasOwn(baseDoc.attribution, n.iconId) && Object.hasOwn(proposedDoc.attribution, n.iconId)) {
      deps.add(modifyCreditHunkId(n.iconId));
    }
    if (n.type === "group" && n.symbolRef && n.symbolRef !== sym.id) {
      if (!ownGet(baseDoc.symbols, n.symbolRef) && ownGet(proposedDoc.symbols, n.symbolRef)) {
        deps.add(modifySymbolHunkId(n.symbolRef));
      }
    }
    if (n.type === "text" && n.pathId && !Object.hasOwn(sym.nodes, n.pathId)) {
      if (!Object.hasOwn(baseDoc.nodes, n.pathId) && Object.hasOwn(proposedDoc.nodes, n.pathId)) {
        deps.add(addNodeHunkId(n.pathId));
      }
    }
    if (n.type === "group" && n.repeat?.kind === "path" && !Object.hasOwn(sym.nodes, n.repeat.pathId)) {
      if (!Object.hasOwn(baseDoc.nodes, n.repeat.pathId) && Object.hasOwn(proposedDoc.nodes, n.repeat.pathId)) {
        deps.add(addNodeHunkId(n.repeat.pathId));
      }
    }
  }
  return [...deps].sort();
}

/**
 * Compute typed atomic hunks between `baseDoc` and `proposedDoc`.
 * Both input documents must be valid FigSmithDocV1 documents.
 */
export function diffDocuments(baseDoc: FigSmithDocV1, proposedDoc: FigSmithDocV1): GhostDiffReport {
  const basePM = parentMap(baseDoc);
  const propPM = parentMap(proposedDoc);
  const hunks: GhostHunk[] = [];

  const allNodeIds = Array.from(new Set([...Object.keys(baseDoc.nodes), ...Object.keys(proposedDoc.nodes)])).sort();
  let addedNodes = 0;
  let removedNodes = 0;
  let modifiedNodes = 0;
  let displacedNodes = 0;

  for (const nodeId of allNodeIds) {
    const baseNode = ownGet(baseDoc.nodes, nodeId);
    const propNode = ownGet(proposedDoc.nodes, nodeId);

    if (!baseNode && propNode) {
      const loc = propPM.get(nodeId) ?? { parent: null, layer: proposedDoc.layers[0].id };
      const proposedBounds = worldBounds(proposedDoc, nodeId, propPM);
      const hunk: AddNodeHunk = {
        id: addNodeHunkId(nodeId),
        kind: "AddNode",
        nodeId,
        nodeType: propNode.type,
        label: `Add ${propNode.type} "${propNode.name || nodeId}"`,
        proposedNode: clone(propNode),
        parentId: loc.parent,
        layerId: loc.layer,
        proposedBounds,
        dependsOn: collectNodeDirectDependencies(propNode, proposedDoc, baseDoc, propPM),
      };
      hunks.push(hunk);
      addedNodes++;
      continue;
    }

    if (baseNode && !propNode) {
      const loc = basePM.get(nodeId) ?? { parent: null, layer: baseDoc.layers[0].id };
      const baseBounds = worldBounds(baseDoc, nodeId, basePM);
      const dependsOn: string[] = [];
      if (baseNode.type === "group") {
        for (const cid of baseNode.children) {
          if (!Object.hasOwn(proposedDoc.nodes, cid)) {
            dependsOn.push(removeNodeHunkId(cid));
          }
        }
        dependsOn.sort();
      }
      const hunk: RemoveNodeHunk = {
        id: removeNodeHunkId(nodeId),
        kind: "RemoveNode",
        nodeId,
        nodeType: baseNode.type,
        label: `Remove ${baseNode.type} "${baseNode.name || nodeId}"`,
        baseNode: clone(baseNode),
        parentId: loc.parent,
        layerId: loc.layer,
        baseBounds,
        dependsOn,
      };
      hunks.push(hunk);
      removedNodes++;
      continue;
    }

    if (baseNode && propNode) {
      const baseLoc = basePM.get(nodeId) ?? { parent: null, layer: baseDoc.layers[0].id };
      const propLoc = propPM.get(nodeId) ?? { parent: null, layer: proposedDoc.layers[0].id };
      const reparented = baseLoc.parent !== propLoc.parent || baseLoc.layer !== propLoc.layer;

      const ignoreChildren = baseNode.type === "group" && propNode.type === "group";
      const propertyDiffs = diffRecordFields(
        baseNode as unknown as Record<string, unknown>,
        propNode as unknown as Record<string, unknown>,
        ignoreChildren ? new Set(["children"]) : new Set(),
      );
      if (ignoreChildren && sharedChildrenReordered(baseNode.children, propNode.children)) {
        propertyDiffs.push({
          property: "children",
          before: baseNode.children,
          after: propNode.children,
        });
      }
      if (reparented) {
        if (baseLoc.parent !== propLoc.parent) {
          propertyDiffs.push({ property: "parentId", before: baseLoc.parent, after: propLoc.parent });
        }
        if (baseLoc.layer !== propLoc.layer) {
          propertyDiffs.push({ property: "layerId", before: baseLoc.layer, after: propLoc.layer });
        }
      }

      if (propertyDiffs.length > 0) {
        const baseBounds = worldBounds(baseDoc, nodeId, basePM);
        const proposedBounds = worldBounds(proposedDoc, nodeId, propPM);
        const bc = boxCenter(baseBounds);
        const pc = boxCenter(proposedBounds);
        let dx = 0;
        let dy = 0;
        if (bc && pc) {
          dx = mm3(pc[0] - bc[0]);
          dy = mm3(pc[1] - bc[1]);
        } else if ("originMm" in baseNode && "originMm" in propNode) {
          dx = mm3(propNode.originMm[0] - baseNode.originMm[0]);
          dy = mm3(propNode.originMm[1] - baseNode.originMm[1]);
        }
        if (Math.hypot(dx, dy) > 1e-3) displacedNodes++;

        const hunk: ModifyNodeHunk = {
          id: modifyNodeHunkId(nodeId),
          kind: "ModifyNode",
          nodeId,
          nodeType: propNode.type,
          label: `Modify ${propNode.type} "${propNode.name || nodeId}"`,
          baseNode: clone(baseNode),
          proposedNode: clone(propNode),
          baseBounds,
          proposedBounds,
          displacementMm: { dx, dy },
          propertyDiffs,
          reparented,
          dependsOn: collectNodeDirectDependencies(propNode, proposedDoc, baseDoc, propPM),
        };
        hunks.push(hunk);
        modifiedNodes++;
      }
    }
  }

  // Artboard / preset / multi-artboard diff
  let artboardChanged = false;
  const artboardDiffs: PropertyDiff[] = [];
  if (baseDoc.journalPreset !== proposedDoc.journalPreset) {
    artboardDiffs.push({ property: "journalPreset", before: baseDoc.journalPreset, after: proposedDoc.journalPreset });
  }
  if (!canonicalEqual(baseDoc.artboard, proposedDoc.artboard)) {
    artboardDiffs.push(...diffRecordFields(baseDoc.artboard as Record<string, unknown>, proposedDoc.artboard as Record<string, unknown>));
  }
  if (!canonicalEqual(baseDoc.artboards, proposedDoc.artboards)) {
    artboardDiffs.push({ property: "artboards", before: baseDoc.artboards, after: proposedDoc.artboards });
  }
  if (artboardDiffs.length > 0) {
    artboardChanged = true;
    hunks.push({
      id: MODIFY_ARTBOARD_HUNK_ID,
      kind: "ModifyArtboard",
      label: `Modify artboard (${proposedDoc.journalPreset}, ${proposedDoc.artboard.widthMm}x${proposedDoc.artboard.heightMm} mm)`,
      basePreset: baseDoc.journalPreset,
      proposedPreset: proposedDoc.journalPreset,
      baseArtboard: clone(baseDoc.artboard),
      proposedArtboard: clone(proposedDoc.artboard),
      baseArtboards: baseDoc.artboards ? clone(baseDoc.artboards) : undefined,
      proposedArtboards: proposedDoc.artboards ? clone(proposedDoc.artboards) : undefined,
      propertyDiffs: artboardDiffs,
      dependsOn: [],
    });
  }

  // Palette / theme diff
  let paletteChanged = false;
  if (!canonicalEqual(baseDoc.theme, proposedDoc.theme)) {
    paletteChanged = true;
    hunks.push({
      id: MODIFY_PALETTE_HUNK_ID,
      kind: "ModifyPalette",
      label: `Modify palette (${baseDoc.theme.paletteId} -> ${proposedDoc.theme.paletteId})`,
      baseTheme: clone(baseDoc.theme),
      proposedTheme: clone(proposedDoc.theme),
      propertyDiffs: diffRecordFields(
        baseDoc.theme as unknown as Record<string, unknown>,
        proposedDoc.theme as unknown as Record<string, unknown>,
      ),
      dependsOn: [],
    });
  }

  // Motion diff
  let motionChanged = false;
  if (!canonicalEqual(baseDoc.motion, proposedDoc.motion)) {
    motionChanged = true;
    hunks.push({
      id: MODIFY_MOTION_HUNK_ID,
      kind: "ModifyMotion",
      label: proposedDoc.motion
        ? baseDoc.motion
          ? `Modify motion (${proposedDoc.motion.preset}, ${proposedDoc.motion.durationS}s)`
          : `Add motion (${proposedDoc.motion.preset}, ${proposedDoc.motion.durationS}s)`
        : "Remove motion timeline",
      baseMotion: baseDoc.motion ? clone(baseDoc.motion) : undefined,
      proposedMotion: proposedDoc.motion ? clone(proposedDoc.motion) : undefined,
      dependsOn: [],
    });
  }

  // MotionHooks diff (R15-FATAL-8)
  let motionHooksChanged = false;
  const baseHooks = baseDoc.motionHooks ?? {};
  const propHooks = proposedDoc.motionHooks ?? {};
  const hookDiffs = diffRecordFields(
    baseHooks as Record<string, unknown>,
    propHooks as Record<string, unknown>,
  );
  if (hookDiffs.length > 0) {
    motionHooksChanged = true;
    const hookDeps = new Set<string>();
    for (const nid of Object.keys(propHooks)) {
      if (!Object.hasOwn(baseDoc.nodes, nid) && Object.hasOwn(proposedDoc.nodes, nid)) {
        hookDeps.add(addNodeHunkId(nid));
      }
    }
    hunks.push({
      id: MODIFY_MOTION_HOOKS_HUNK_ID,
      kind: "ModifyMotionHooks",
      label: `Modify motion hooks (${hookDiffs.length} ${hookDiffs.length === 1 ? "node" : "nodes"})`,
      baseMotionHooks: baseDoc.motionHooks ? clone(baseDoc.motionHooks) : undefined,
      proposedMotionHooks: proposedDoc.motionHooks ? clone(proposedDoc.motionHooks) : undefined,
      propertyDiffs: hookDiffs,
      dependsOn: [...hookDeps].sort(),
    });
  }

  // Layers diff: name, visible, locked, layer list/order, and surviving root z-order (R15-FATAL-8)
  let layersChanged = false;
  const layerDiffs: PropertyDiff[] = [];
  const baseLayerIds = baseDoc.layers.map((l) => l.id);
  const propLayerIds = proposedDoc.layers.map((l) => l.id);
  if (!canonicalEqual(baseLayerIds, propLayerIds)) {
    layerDiffs.push({ property: "layerOrder", before: baseLayerIds, after: propLayerIds });
  }
  const baseLayerMap = new Map(baseDoc.layers.map((l) => [l.id, l]));
  const propLayerMap = new Map(proposedDoc.layers.map((l) => [l.id, l]));
  for (const lid of Array.from(new Set([...baseLayerIds, ...propLayerIds])).sort()) {
    const bl = baseLayerMap.get(lid);
    const pl = propLayerMap.get(lid);
    if (!bl || !pl) continue;
    if (bl.name !== pl.name) layerDiffs.push({ property: `layers.${lid}.name`, before: bl.name, after: pl.name });
    if (bl.visible !== pl.visible) layerDiffs.push({ property: `layers.${lid}.visible`, before: bl.visible, after: pl.visible });
    if (bl.locked !== pl.locked) layerDiffs.push({ property: `layers.${lid}.locked`, before: bl.locked, after: pl.locked });
    if (sharedChildrenReordered(bl.roots, pl.roots)) {
      layerDiffs.push({ property: `layers.${lid}.roots`, before: bl.roots, after: pl.roots });
    }
  }
  if (layerDiffs.length > 0) {
    layersChanged = true;
    hunks.push({
      id: MODIFY_LAYERS_HUNK_ID,
      kind: "ModifyLayers",
      label: `Modify layers (${layerDiffs.map((d) => d.property).slice(0, 2).join(", ")}${layerDiffs.length > 2 ? "…" : ""})`,
      baseLayers: clone(baseDoc.layers),
      proposedLayers: clone(proposedDoc.layers),
      propertyDiffs: layerDiffs,
      dependsOn: [],
    });
  }

  // Provenance diff: media.sha256, umPerPx, calibration, and source history (R15-FATAL-8)
  const allProvIds = Array.from(
    new Set([...Object.keys(baseDoc.provenance), ...Object.keys(proposedDoc.provenance)]),
  ).sort();
  let provenanceChanged = 0;
  for (const sourceId of allProvIds) {
    const bs = ownGet(baseDoc.provenance, sourceId) ?? null;
    const ps = ownGet(proposedDoc.provenance, sourceId) ?? null;
    if (canonicalEqual(bs, ps)) continue;
    provenanceChanged++;
    const pDiffs: PropertyDiff[] = [];
    if (bs && ps) {
      const bLast = bs.history[bs.history.length - 1];
      const pLast = ps.history[ps.history.length - 1];
      if (bLast?.media.sha256 !== pLast?.media.sha256) {
        pDiffs.push({
          property: "media.sha256",
          before: bLast?.media.sha256 ?? null,
          after: pLast?.media.sha256 ?? null,
        });
      }
      if (bLast?.media.umPerPx !== pLast?.media.umPerPx) {
        pDiffs.push({
          property: "media.umPerPx",
          before: bLast?.media.umPerPx ?? null,
          after: pLast?.media.umPerPx ?? null,
        });
      }
      if (!canonicalEqual(bs.selector, ps.selector)) {
        pDiffs.push({ property: "selector", before: bs.selector, after: ps.selector });
      }
      if (!canonicalEqual(bs.render, ps.render)) {
        pDiffs.push({ property: "render", before: bs.render, after: ps.render });
      }
      if (pDiffs.length === 0) {
        pDiffs.push({ property: "history", before: bs.history.length, after: ps.history.length });
      }
    } else if (ps) {
      const pLast = ps.history[ps.history.length - 1];
      pDiffs.push({ property: "media.sha256", before: null, after: pLast?.media.sha256 ?? null });
      if (pLast?.media.umPerPx != null) {
        pDiffs.push({ property: "media.umPerPx", before: null, after: pLast.media.umPerPx });
      }
    } else if (bs) {
      const bLast = bs.history[bs.history.length - 1];
      pDiffs.push({ property: "media.sha256", before: bLast?.media.sha256 ?? null, after: null });
    }
    const changeType: "add" | "remove" | "modify" = !bs ? "add" : !ps ? "remove" : "modify";
    hunks.push({
      id: modifyProvenanceHunkId(sourceId),
      kind: "ModifyProvenance",
      sourceId,
      changeType,
      label:
        changeType === "add"
          ? `Add provenance "${sourceId}"`
          : changeType === "remove"
            ? `Remove provenance "${sourceId}"`
            : `Modify provenance "${sourceId}" (${pDiffs.map((d) => d.property).join(", ")})`,
      baseSource: bs ? clone(bs) : null,
      proposedSource: ps ? clone(ps) : null,
      propertyDiffs: pDiffs,
      dependsOn: [],
    });
  }

  // Symbols diff (per symbol ID for fine-grained dependency closure)
  const baseSymbols = baseDoc.symbols ?? {};
  const propSymbols = proposedDoc.symbols ?? {};
  const allSymbolIds = Array.from(new Set([...Object.keys(baseSymbols), ...Object.keys(propSymbols)])).sort();
  let symbolsChanged = 0;
  for (const symbolId of allSymbolIds) {
    const bs = ownGet(baseSymbols, symbolId) ?? null;
    const ps = ownGet(propSymbols, symbolId) ?? null;
    if (!bs && ps) {
      symbolsChanged++;
      hunks.push({
        id: modifySymbolHunkId(symbolId),
        kind: "ModifySymbol",
        symbolId,
        changeType: "add",
        label: `Add symbol "${ps.name || symbolId}"`,
        baseSymbol: null,
        proposedSymbol: clone(ps),
        dependsOn: collectSymbolDirectDependencies(ps, proposedDoc, baseDoc),
      });
    } else if (bs && !ps) {
      symbolsChanged++;
      hunks.push({
        id: modifySymbolHunkId(symbolId),
        kind: "ModifySymbol",
        symbolId,
        changeType: "remove",
        label: `Remove symbol "${bs.name || symbolId}"`,
        baseSymbol: clone(bs),
        proposedSymbol: null,
        dependsOn: [],
      });
    } else if (bs && ps && !canonicalEqual(bs, ps)) {
      symbolsChanged++;
      hunks.push({
        id: modifySymbolHunkId(symbolId),
        kind: "ModifySymbol",
        symbolId,
        changeType: "modify",
        label: `Modify symbol "${ps.name || symbolId}"`,
        baseSymbol: clone(bs),
        proposedSymbol: clone(ps),
        dependsOn: collectSymbolDirectDependencies(ps, proposedDoc, baseDoc),
      });
    }
  }

  // Credits / attribution diff (per credit ID for fine-grained dependency closure)
  const allCreditIds = Array.from(
    new Set([...Object.keys(baseDoc.attribution), ...Object.keys(proposedDoc.attribution)]),
  ).sort();
  let creditsChanged = 0;
  for (const creditId of allCreditIds) {
    const bc = ownGet(baseDoc.attribution, creditId) ?? null;
    const pc = ownGet(proposedDoc.attribution, creditId) ?? null;
    if (!bc && pc) {
      creditsChanged++;
      hunks.push({
        id: modifyCreditHunkId(creditId),
        kind: "ModifyCredits",
        creditId,
        changeType: "add",
        label: `Add credit "${pc.title || creditId}"`,
        baseCredit: null,
        proposedCredit: clone(pc),
        dependsOn: [],
      });
    } else if (bc && !pc) {
      creditsChanged++;
      hunks.push({
        id: modifyCreditHunkId(creditId),
        kind: "ModifyCredits",
        creditId,
        changeType: "remove",
        label: `Remove credit "${bc.title || creditId}"`,
        baseCredit: clone(bc),
        proposedCredit: null,
        dependsOn: [],
      });
    } else if (bc && pc && !canonicalEqual(bc, pc)) {
      creditsChanged++;
      hunks.push({
        id: modifyCreditHunkId(creditId),
        kind: "ModifyCredits",
        creditId,
        changeType: "modify",
        label: `Modify credit "${pc.title || creditId}"`,
        baseCredit: clone(bc),
        proposedCredit: clone(pc),
        dependsOn: [],
      });
    }
  }

  // Title & caption metadata diff
  const metaDiffs: PropertyDiff[] = [];
  if (baseDoc.title !== proposedDoc.title) {
    metaDiffs.push({ property: "title", before: baseDoc.title, after: proposedDoc.title });
  }
  if (!canonicalEqual(baseDoc.captionPanelRefs, proposedDoc.captionPanelRefs)) {
    metaDiffs.push({
      property: "captionPanelRefs",
      before: baseDoc.captionPanelRefs,
      after: proposedDoc.captionPanelRefs,
    });
  }
  if (metaDiffs.length > 0) {
    hunks.push({
      id: MODIFY_METADATA_HUNK_ID,
      kind: "ModifyMetadata",
      label: "Modify figure title / caption refs",
      baseTitle: baseDoc.title,
      proposedTitle: proposedDoc.title,
      baseCaptionPanelRefs: baseDoc.captionPanelRefs ? [...baseDoc.captionPanelRefs] : null,
      proposedCaptionPanelRefs: proposedDoc.captionPanelRefs ? [...proposedDoc.captionPanelRefs] : null,
      propertyDiffs: metaDiffs,
      dependsOn: [],
    });
  }

  const hunkById: Record<string, GhostHunk> = {};
  for (const h of hunks) hunkById[h.id] = h;

  return {
    baseDocumentId: baseDoc.documentId,
    proposedDocumentId: proposedDoc.documentId,
    hunks,
    hunkById,
    summary: {
      totalHunks: hunks.length,
      addedNodes,
      removedNodes,
      modifiedNodes,
      displacedNodes,
      artboardChanged,
      paletteChanged,
      motionChanged,
      motionHooksChanged,
      layersChanged,
      provenanceChanged,
      creditsChanged,
      symbolsChanged,
    },
    baseDoc,
    proposedDoc,
  };
}

function getEffectiveNodes(
  baseDoc: FigSmithDocV1,
  proposedDoc: FigSmithDocV1,
  accepted: ReadonlySet<string>,
): Map<Id, SceneNode> {
  const effective = new Map<Id, SceneNode>();
  for (const [id, node] of Object.entries(baseDoc.nodes)) {
    if (accepted.has(removeNodeHunkId(id))) continue;
    if (accepted.has(modifyNodeHunkId(id)) && Object.hasOwn(proposedDoc.nodes, id)) {
      effective.set(id, proposedDoc.nodes[id]);
    } else {
      effective.set(id, node);
    }
  }
  for (const [id, node] of Object.entries(proposedDoc.nodes)) {
    if (!Object.hasOwn(baseDoc.nodes, id) && accepted.has(addNodeHunkId(id))) {
      effective.set(id, node);
    }
  }
  return effective;
}

function getEffectiveSymbols(
  baseDoc: FigSmithDocV1,
  proposedDoc: FigSmithDocV1,
  accepted: ReadonlySet<string>,
): Map<Id, SymbolDef> {
  const effective = new Map<Id, SymbolDef>();
  const baseSyms = baseDoc.symbols ?? {};
  const propSyms = proposedDoc.symbols ?? {};
  for (const [sid, sym] of Object.entries(baseSyms)) {
    const hid = modifySymbolHunkId(sid);
    if (accepted.has(hid)) {
      const ps = ownGet(propSyms, sid);
      if (ps) effective.set(sid, ps);
    } else {
      effective.set(sid, sym);
    }
  }
  for (const [sid, sym] of Object.entries(propSyms)) {
    if (!Object.hasOwn(baseSyms, sid) && accepted.has(modifySymbolHunkId(sid))) {
      effective.set(sid, sym);
    }
  }
  return effective;
}

/**
 * Dependency-closed hunk selection resolver.
 * Guarantees that the resolved hunk set satisfies every topological & referential invariant
 * checked by `validateDoc`.
 *
 * Uses a monotone-forbid restart loop:
 * 1. Runs forward dependency closure from `initialAccepted \ forbidden`.
 * 2. Checks all surviving-reference constraints (connectors, scale bars, membrane docks,
 *    zoomSource, text/repeat paths, symbolRefs, credits, group children).
 * 3. Whenever a hunk violates a constraint or requires a forbidden hunk, adds it to `forbidden`
 *    with a clear human-readable reason and restarts forward closure cleanly so no orphaned
 *    auto-inclusions remain.
 */
const STANDARD_CARDINAL_PORTS = new Set(["N", "E", "S", "W", "north", "east", "south", "west"]);

function hasPinnedResiduePort(node: SceneNode | undefined, port: string): boolean {
  if (!node || node.type !== "parametric_protein") return false;
  const pinned = node.pinnedResidues;
  if (!pinned || pinned.length === 0) return false;
  const norm = port.startsWith("res:") ? port.slice(4) : port;
  const normLower = norm.toLowerCase();
  return pinned.some(
    (r) => r === port || r === norm || `res:${r}` === port || r.toLowerCase() === normLower,
  );
}

/** Targets that schema validation requires to live in the exact same group/root scope as `node`. */
function sameScopeTargets(node: SceneNode): Array<{ targetId: Id; role: string }> {
  if (node.type === "connector") {
    return [
      { targetId: node.from.nodeId, role: "connector start endpoint" },
      { targetId: node.to.nodeId, role: "connector end endpoint" },
    ];
  }
  if (node.type === "scale_bar") {
    return [{ targetId: node.panelId, role: "scale bar target panel" }];
  }
  if (node.type === "parametric_membrane") {
    return node.docks.map((d) => ({ targetId: d.iconId, role: "membrane docked icon" }));
  }
  return [];
}

function effectiveScopeOf(
  nodeId: Id,
  basePM: ParentMap,
  propPM: ParentMap,
  effectiveNodes: Map<Id, SceneNode>,
  accepted: ReadonlySet<string>,
): Id | null {
  const useProposed = accepted.has(addNodeHunkId(nodeId)) || accepted.has(modifyNodeHunkId(nodeId));
  const pm = useProposed ? propPM : basePM;
  const loc = pm.get(nodeId) ?? basePM.get(nodeId) ?? propPM.get(nodeId);
  let cur = loc?.parent ?? null;
  const seen = new Set<Id>();
  while (cur && !seen.has(cur)) {
    seen.add(cur);
    const cand = effectiveNodes.get(cur);
    if (cand && cand.type === "group") return cur;
    cur = pm.get(cur)?.parent ?? null;
  }
  return null;
}

export function resolveHunkSelection(
  report: GhostDiffReport,
  acceptedHunkIds: Iterable<string>,
  rejectedHunkIds: Iterable<string> = [],
): HunkResolutionResult {
  const { baseDoc, proposedDoc, hunkById } = report;
  const basePM = parentMap(baseDoc);
  const propPM = parentMap(proposedDoc);

  const initialAccepted = new Set<string>();
  for (const id of acceptedHunkIds) {
    if (Object.hasOwn(hunkById, id)) initialAccepted.add(id);
  }

  const forbidden = new Set<string>();
  const excludeReasons: Record<string, string> = {};
  for (const id of rejectedHunkIds) {
    if (Object.hasOwn(hunkById, id)) {
      forbidden.add(id);
      if (initialAccepted.has(id)) {
        excludeReasons[id] = `Explicitly rejected hunk "${id}"`;
      }
    }
  }

  const hunkOrder = new Map<string, number>();
  report.hunks.forEach((h, idx) => hunkOrder.set(h.id, idx));

  const maxPasses = report.hunks.length + 4;
  let finalAccepted = new Set<string>();
  let finalAutoIncluded = new Set<string>();
  let finalIncludeReasons: Record<string, string> = {};

  for (let pass = 0; pass < maxPasses; pass++) {
    const accepted = new Set<string>();
    const autoIncluded = new Set<string>();
    const includeReasons: Record<string, string> = {};
    for (const id of initialAccepted) {
      if (!forbidden.has(id)) accepted.add(id);
    }

    let restarted = false;

    const forbid = (hid: string, reason: string) => {
      if (!forbidden.has(hid)) {
        forbidden.add(hid);
        excludeReasons[hid] = reason;
        restarted = true;
      }
    };

    const requireHunk = (depId: string, ownerId: string, includeReason: string, blockedReason: string): boolean => {
      if (!Object.hasOwn(hunkById, depId)) return true;
      if (accepted.has(depId)) return true;
      if (forbidden.has(depId)) {
        forbid(ownerId, blockedReason);
        return false;
      }
      accepted.add(depId);
      autoIncluded.add(depId);
      if (!includeReasons[depId]) includeReasons[depId] = includeReason;
      return true;
    };

    // Phase 1: Forward closure (fixed point until no new auto-inclusions or a forbid triggers restart)
    let grew = true;
    while (grew && !restarted) {
      grew = false;
      const snapshot = [...accepted];
      for (const hid of snapshot) {
        if (restarted) break;
        const hunk = hunkById[hid];
        if (!hunk) continue;

        if (hunk.kind === "AddNode" || hunk.kind === "ModifyNode") {
          const node = hunk.proposedNode;

          // Newly added ancestor groups
          let anc = propPM.get(node.id)?.parent ?? null;
          while (anc) {
            const ancHid = addNodeHunkId(anc);
            if (Object.hasOwn(hunkById, ancHid)) {
              const beforeSize = accepted.size;
              if (
                !requireHunk(
                  ancHid,
                  hid,
                  `Included ancestor group "${anc}" required by ${hunk.kind === "AddNode" ? "added" : "reparented"} node "${node.id}"`,
                  `Excluded "${node.id}" because newly added ancestor group "${anc}" was rejected`,
                )
              ) {
                break;
              }
              if (accepted.size > beforeSize) grew = true;
            }
            anc = propPM.get(anc)?.parent ?? null;
          }
          if (restarted) break;

          // Required newly added target nodes
          const nodeTargets: Array<{ targetId: Id; role: string }> = [];
          if (node.type === "connector") {
            nodeTargets.push({ targetId: node.from.nodeId, role: "connector start endpoint" });
            nodeTargets.push({ targetId: node.to.nodeId, role: "connector end endpoint" });
          } else if (node.type === "scale_bar") {
            nodeTargets.push({ targetId: node.panelId, role: "scale bar target panel" });
          } else if (node.type === "parametric_membrane") {
            for (const d of node.docks) {
              nodeTargets.push({ targetId: d.iconId, role: "membrane docked icon" });
            }
          } else if (node.type === "linked_panel" && node.zoomSource) {
            nodeTargets.push({ targetId: node.zoomSource.panelId, role: "zoom inset source panel" });
          } else if (node.type === "text" && node.pathId) {
            nodeTargets.push({ targetId: node.pathId, role: "text-on-path target" });
          } else if (node.type === "group") {
            if (node.clipChildId) {
              nodeTargets.push({ targetId: node.clipChildId, role: "group clip mask child" });
            }
            if (node.repeat?.kind === "path") {
              nodeTargets.push({ targetId: node.repeat.pathId, role: "path repeat target" });
            }
          }

          for (const { targetId, role } of nodeTargets) {
            const targetAddHid = addNodeHunkId(targetId);
            if (Object.hasOwn(hunkById, targetAddHid)) {
              const beforeSize = accepted.size;
              if (
                !requireHunk(
                  targetAddHid,
                  hid,
                  `Included "${targetId}" (${role} for "${node.id}")`,
                  `Excluded "${node.id}" because required ${role} "${targetId}" was rejected`,
                )
              ) {
                break;
              }
              if (accepted.size > beforeSize) grew = true;
            }
          }
          if (restarted) break;

          // Newly added pinnedResidues ports on existing parametric_protein endpoints
          if (node.type === "connector") {
            for (const ep of [node.from, node.to]) {
              if (!STANDARD_CARDINAL_PORTS.has(ep.port)) {
                const baseTarget = ownGet(baseDoc.nodes, ep.nodeId);
                const propTarget = ownGet(proposedDoc.nodes, ep.nodeId);
                if (
                  baseTarget?.type === "parametric_protein" &&
                  propTarget?.type === "parametric_protein" &&
                  hasPinnedResiduePort(propTarget, ep.port) &&
                  !hasPinnedResiduePort(baseTarget, ep.port)
                ) {
                  const targetModHid = modifyNodeHunkId(ep.nodeId);
                  if (Object.hasOwn(hunkById, targetModHid)) {
                    const beforeSize = accepted.size;
                    if (
                      !requireHunk(
                        targetModHid,
                        hid,
                        `Included pinned residue update on protein "${ep.nodeId}" for connector "${node.id}" port "${ep.port}"`,
                        `Excluded "${node.id}" because pinned residue "${ep.port}" on protein "${ep.nodeId}" was rejected`,
                      )
                    ) {
                      break;
                    }
                    if (accepted.size > beforeSize) grew = true;
                  }
                }
              }
            }
          }
          if (restarted) break;

          // Couple same-scope reparenting hunks across Connector / ScaleBar / Membrane edges:
          // (a) Outgoing: if `node` lives in `propScope`, any existing target that moved into `propScope`
          //     in `proposedDoc` must have its `modify-node` hunk included.
          const propScope = propPM.get(node.id)?.parent ?? null;
          for (const { targetId, role } of sameScopeTargets(node)) {
            if (
              Object.hasOwn(baseDoc.nodes, targetId) &&
              Object.hasOwn(proposedDoc.nodes, targetId) &&
              (basePM.get(targetId)?.parent ?? null) !== propScope &&
              (propPM.get(targetId)?.parent ?? null) === propScope
            ) {
              const targetModHid = modifyNodeHunkId(targetId);
              if (Object.hasOwn(hunkById, targetModHid)) {
                const beforeSize = accepted.size;
                if (
                  !requireHunk(
                    targetModHid,
                    hid,
                    `Included reparenting of ${role} "${targetId}" to stay in same scope as "${node.id}"`,
                    `Excluded "${node.id}" because reparenting of ${role} "${targetId}" was rejected`,
                  )
                ) {
                  break;
                }
                if (accepted.size > beforeSize) grew = true;
              }
            }
          }
          if (restarted) break;

          // (b) Incoming: if `ModifyNode` reparents `node` to a new group scope, couple any
          //     base-doc Connector / ScaleBar / Membrane sharing a same-scope edge with `node`.
          if (hunk.kind === "ModifyNode" && (basePM.get(node.id)?.parent ?? null) !== propScope) {
            for (const [ownerId, baseOwner] of Object.entries(baseDoc.nodes)) {
              const match = sameScopeTargets(baseOwner).find((t) => t.targetId === node.id);
              if (!match) continue;
              if (Object.hasOwn(proposedDoc.nodes, ownerId)) {
                const ownerModHid = modifyNodeHunkId(ownerId);
                if (Object.hasOwn(hunkById, ownerModHid)) {
                  const beforeSize = accepted.size;
                  if (
                    !requireHunk(
                      ownerModHid,
                      hid,
                      `Included update to "${ownerId}" to preserve same-scope ${match.role} with "${node.id}"`,
                      `Excluded reparenting of "${node.id}" because "${ownerId}" (same-scope ${match.role}) was rejected`,
                    )
                  ) {
                    break;
                  }
                  if (accepted.size > beforeSize) grew = true;
                }
              } else {
                const ownerRemHid = removeNodeHunkId(ownerId);
                if (Object.hasOwn(hunkById, ownerRemHid)) {
                  const beforeSize = accepted.size;
                  if (
                    !requireHunk(
                      ownerRemHid,
                      hid,
                      `Included removal of "${ownerId}" whose same-scope ${match.role} "${node.id}" was reparented`,
                      `Excluded reparenting of "${node.id}" because "${ownerId}" must remain in the same scope`,
                    )
                  ) {
                    break;
                  }
                  if (accepted.size > beforeSize) grew = true;
                }
              }
            }
          }
          if (restarted) break;

          // If a group sets clipChildId to an existing node that was reparented into this group, pull in that reparenting hunk
          if (node.type === "group" && node.clipChildId) {
            const clipModHid = modifyNodeHunkId(node.clipChildId);
            if (
              Object.hasOwn(hunkById, clipModHid) &&
              propPM.get(node.clipChildId)?.parent === node.id &&
              basePM.get(node.clipChildId)?.parent !== node.id
            ) {
              const beforeSize = accepted.size;
              if (
                !requireHunk(
                  clipModHid,
                  hid,
                  `Included reparenting of clip mask child "${node.clipChildId}" into group "${node.id}"`,
                  `Excluded "${node.id}" because reparenting of clip mask child "${node.clipChildId}" was rejected`,
                )
              ) {
                break;
              }
              if (accepted.size > beforeSize) grew = true;
            }
          }
          if (restarted) break;

          // Newly added symbol definition
          if (node.type === "group" && node.symbolRef) {
            const symHid = modifySymbolHunkId(node.symbolRef);
            const symHunk = ownGet(hunkById, symHid);
            if (symHunk && symHunk.kind === "ModifySymbol" && symHunk.changeType === "add") {
              const beforeSize = accepted.size;
              if (
                !requireHunk(
                  symHid,
                  hid,
                  `Included symbol "${node.symbolRef}" referenced by group "${node.id}"`,
                  `Excluded "${node.id}" because required symbol "${node.symbolRef}" was rejected`,
                )
              ) {
                break;
              }
              if (accepted.size > beforeSize) grew = true;
            }
          }
          if (restarted) break;

          // Newly added credits (iconId + creditIds)
          const neededCredits = new Set<Id>(node.creditIds);
          if (node.type === "icon") neededCredits.add(node.iconId);
          for (const cid of neededCredits) {
            const credHid = modifyCreditHunkId(cid);
            const credHunk = ownGet(hunkById, credHid);
            if (credHunk && credHunk.kind === "ModifyCredits" && credHunk.changeType === "add") {
              const beforeSize = accepted.size;
              if (
                !requireHunk(
                  credHid,
                  hid,
                  `Included attribution credit "${cid}" required by node "${node.id}"`,
                  `Excluded "${node.id}" because required attribution credit "${cid}" was rejected`,
                )
              ) {
                break;
              }
              if (accepted.size > beforeSize) grew = true;
            }
          }
          if (restarted) break;

          // Newly added provenance entry required by linked_panel or bound microplate
          const neededSourceId =
            node.type === "linked_panel"
              ? node.sourceId
              : node.type === "microplate" && node.sourceId
                ? node.sourceId
                : null;
          if (neededSourceId) {
            const provHid = modifyProvenanceHunkId(neededSourceId);
            const provHunk = ownGet(hunkById, provHid);
            if (provHunk && provHunk.kind === "ModifyProvenance" && provHunk.changeType === "add") {
              const beforeSize = accepted.size;
              if (
                !requireHunk(
                  provHid,
                  hid,
                  `Included provenance "${neededSourceId}" required by node "${node.id}"`,
                  `Excluded "${node.id}" because required provenance "${neededSourceId}" was rejected`,
                )
              ) {
                break;
              }
              if (accepted.size > beforeSize) grew = true;
            }
          }
        } else if (hunk.kind === "RemoveNode") {
          // Removing a GroupNode cleanly pulls in RemoveNode for its removed children
          if (hunk.baseNode.type === "group") {
            for (const cid of hunk.baseNode.children) {
              const childRemoveHid = removeNodeHunkId(cid);
              if (Object.hasOwn(hunkById, childRemoveHid)) {
                const beforeSize = accepted.size;
                if (
                  !requireHunk(
                    childRemoveHid,
                    hid,
                    `Included child removal "${cid}" with deleted group "${hunk.nodeId}"`,
                    `Excluded removal of group "${hunk.nodeId}" because child "${cid}" must be retained`,
                  )
                ) {
                  break;
                }
                if (accepted.size > beforeSize) grew = true;
              }
            }
          }
        } else if (hunk.kind === "ModifySymbol" && hunk.proposedSymbol) {
          // Symbol transitive dependencies: nested symbolRefs, credits, external pathIds
          const sym = hunk.proposedSymbol;
          for (const sn of Object.values(sym.nodes)) {
            if (sn.type === "group" && sn.symbolRef && sn.symbolRef !== sym.id) {
              const nestedHid = modifySymbolHunkId(sn.symbolRef);
              const nestedHunk = ownGet(hunkById, nestedHid);
              if (nestedHunk && nestedHunk.kind === "ModifySymbol" && nestedHunk.changeType === "add") {
                const beforeSize = accepted.size;
                if (
                  !requireHunk(
                    nestedHid,
                    hid,
                    `Included nested symbol "${sn.symbolRef}" required by symbol "${sym.id}"`,
                    `Excluded symbol "${sym.id}" because nested symbol "${sn.symbolRef}" was rejected`,
                  )
                ) {
                  break;
                }
                if (accepted.size > beforeSize) grew = true;
              }
            }
            const symCredits = new Set<Id>(sn.creditIds);
            if (sn.type === "icon") symCredits.add(sn.iconId);
            for (const cid of symCredits) {
              const credHid = modifyCreditHunkId(cid);
              const credHunk = ownGet(hunkById, credHid);
              if (credHunk && credHunk.kind === "ModifyCredits" && credHunk.changeType === "add") {
                const beforeSize = accepted.size;
                if (
                  !requireHunk(
                    credHid,
                    hid,
                    `Included attribution credit "${cid}" required by symbol "${sym.id}"`,
                    `Excluded symbol "${sym.id}" because credit "${cid}" was rejected`,
                  )
                ) {
                  break;
                }
                if (accepted.size > beforeSize) grew = true;
              }
            }
            const extPathId =
              sn.type === "text" && sn.pathId && !Object.hasOwn(sym.nodes, sn.pathId)
                ? sn.pathId
                : sn.type === "group" && sn.repeat?.kind === "path" && !Object.hasOwn(sym.nodes, sn.repeat.pathId)
                  ? sn.repeat.pathId
                  : null;
            if (extPathId) {
              const pathAddHid = addNodeHunkId(extPathId);
              if (Object.hasOwn(hunkById, pathAddHid)) {
                const beforeSize = accepted.size;
                if (
                  !requireHunk(
                    pathAddHid,
                    hid,
                    `Included path "${extPathId}" referenced by symbol "${sym.id}"`,
                    `Excluded symbol "${sym.id}" because referenced path "${extPathId}" was rejected`,
                  )
                ) {
                  break;
                }
                if (accepted.size > beforeSize) grew = true;
              }
            }
          }
        }
      }
    }

    if (restarted) continue;

    // Phase 2: Survival integrity checks (forbid any removal that would dangle a surviving reference)
    const effectiveNodes = getEffectiveNodes(baseDoc, proposedDoc, accepted);
    const effectiveSymbols = getEffectiveSymbols(baseDoc, proposedDoc, accepted);

    const protectNode = (targetId: Id, reason: string) => {
      const remHid = removeNodeHunkId(targetId);
      if (accepted.has(remHid)) {
        forbid(remHid, reason);
      }
    };

    const protectSymbol = (symId: Id, reason: string) => {
      const symHid = modifySymbolHunkId(symId);
      const symHunk = ownGet(hunkById, symHid);
      if (symHunk && symHunk.kind === "ModifySymbol" && symHunk.changeType === "remove" && accepted.has(symHid)) {
        forbid(symHid, reason);
      }
    };

    const protectCredit = (credId: Id, reason: string) => {
      const credHid = modifyCreditHunkId(credId);
      const credHunk = ownGet(hunkById, credHid);
      if (credHunk && credHunk.kind === "ModifyCredits" && credHunk.changeType === "remove" && accepted.has(credHid)) {
        forbid(credHid, reason);
      }
    };

    const protectProvenance = (sourceId: Id, reason: string) => {
      const provHid = modifyProvenanceHunkId(sourceId);
      const provHunk = ownGet(hunkById, provHid);
      if (provHunk && provHunk.kind === "ModifyProvenance" && provHunk.changeType === "remove" && accepted.has(provHid)) {
        forbid(provHid, reason);
      }
    };

    for (const n of effectiveNodes.values()) {
      if (n.type === "connector") {
        protectNode(
          n.from.nodeId,
          `Retained endpoint "${n.from.nodeId}" because surviving connector "${n.id}" references it`,
        );
        protectNode(
          n.to.nodeId,
          `Retained endpoint "${n.to.nodeId}" because surviving connector "${n.id}" references it`,
        );
        // Pinned-residue port survival check on parametric_protein endpoints
        for (const ep of [n.from, n.to]) {
          if (!STANDARD_CARDINAL_PORTS.has(ep.port)) {
            const effTarget = effectiveNodes.get(ep.nodeId);
            if (effTarget?.type === "parametric_protein" && !hasPinnedResiduePort(effTarget, ep.port)) {
              const targetModHid = modifyNodeHunkId(ep.nodeId);
              const connAddHid = addNodeHunkId(n.id);
              const connModHid = modifyNodeHunkId(n.id);
              if (accepted.has(targetModHid)) {
                forbid(
                  targetModHid,
                  `Retained pinned residue "${ep.port}" on protein "${ep.nodeId}" because surviving connector "${n.id}" references it`,
                );
              } else if (accepted.has(connAddHid)) {
                forbid(
                  connAddHid,
                  `Excluded connector "${n.id}" because pinned residue "${ep.port}" is missing on protein "${ep.nodeId}"`,
                );
              } else if (accepted.has(connModHid)) {
                forbid(
                  connModHid,
                  `Excluded update to connector "${n.id}" because pinned residue "${ep.port}" is missing on protein "${ep.nodeId}"`,
                );
              }
            }
          }
        }
      } else if (n.type === "scale_bar") {
        protectNode(
          n.panelId,
          `Retained panel "${n.panelId}" because surviving scale_bar "${n.id}" references it`,
        );
      } else if (n.type === "parametric_membrane") {
        for (const d of n.docks) {
          protectNode(
            d.iconId,
            `Retained docked icon "${d.iconId}" because surviving membrane "${n.id}" references it`,
          );
        }
      } else if (n.type === "linked_panel" && n.zoomSource) {
        protectNode(
          n.zoomSource.panelId,
          `Retained source panel "${n.zoomSource.panelId}" because surviving zoom inset "${n.id}" references it`,
        );
      } else if (n.type === "text" && n.pathId) {
        protectNode(
          n.pathId,
          `Retained path "${n.pathId}" because surviving text-on-path "${n.id}" references it`,
        );
      } else if (n.type === "group") {
        if (n.clipChildId) {
          protectNode(
            n.clipChildId,
            `Retained clip mask child "${n.clipChildId}" because surviving group "${n.id}" clips to it`,
          );
          // Reparent-out protection: keep clip mask child inside its clipping group
          if (
            effectiveNodes.has(n.clipChildId) &&
            effectiveScopeOf(n.clipChildId, basePM, propPM, effectiveNodes, accepted) !== n.id
          ) {
            const cidModHid = modifyNodeHunkId(n.clipChildId);
            const grpAddHid = addNodeHunkId(n.id);
            const grpModHid = modifyNodeHunkId(n.id);
            if (accepted.has(cidModHid)) {
              forbid(
                cidModHid,
                `Retained clip mask child "${n.clipChildId}" inside group "${n.id}" because surviving group clips to it`,
              );
            } else if (accepted.has(grpAddHid)) {
              forbid(
                grpAddHid,
                `Excluded group "${n.id}" because clip mask child "${n.clipChildId}" is not inside it`,
              );
            } else if (accepted.has(grpModHid)) {
              forbid(
                grpModHid,
                `Excluded modification of group "${n.id}" because clip mask child "${n.clipChildId}" is not inside it`,
              );
            }
          }
        }
        if (n.symbolRef) {
          protectSymbol(
            n.symbolRef,
            `Retained symbol "${n.symbolRef}" because surviving group "${n.id}" references it`,
          );
        }
        if (n.repeat?.kind === "path") {
          protectNode(
            n.repeat.pathId,
            `Retained path "${n.repeat.pathId}" because surviving repeat group "${n.id}" references it`,
          );
        }
      }

      // Safety net for same-scope invariants across Connector / ScaleBar / Membrane edges
      for (const { targetId, role } of sameScopeTargets(n)) {
        if (effectiveNodes.has(targetId)) {
          const ownerScope = effectiveScopeOf(n.id, basePM, propPM, effectiveNodes, accepted);
          const targetScope = effectiveScopeOf(targetId, basePM, propPM, effectiveNodes, accepted);
          if (ownerScope !== targetScope) {
            const ownerAdd = addNodeHunkId(n.id);
            const ownerMod = modifyNodeHunkId(n.id);
            const targetMod = modifyNodeHunkId(targetId);
            const reason = `Excluded scope mismatch between "${n.id}" and ${role} "${targetId}" (must remain in same group scope)`;
            if (accepted.has(ownerAdd)) {
              forbid(ownerAdd, reason);
            } else if (accepted.has(ownerMod)) {
              forbid(ownerMod, reason);
            } else if (accepted.has(targetMod)) {
              forbid(targetMod, reason);
            }
          }
        }
      }

      const credits = new Set<Id>(n.creditIds);
      if (n.type === "icon") credits.add(n.iconId);
      for (const cid of credits) {
        protectCredit(
          cid,
          `Retained attribution credit "${cid}" because surviving node "${n.id}" references it`,
        );
      }
      if (n.type === "linked_panel") {
        protectProvenance(
          n.sourceId,
          `Retained provenance "${n.sourceId}" because surviving linked_panel "${n.id}" references it`,
        );
      } else if (n.type === "microplate" && n.sourceId) {
        protectProvenance(
          n.sourceId,
          `Retained provenance "${n.sourceId}" because surviving microplate "${n.id}" references it`,
        );
      }
    }

    for (const sym of effectiveSymbols.values()) {
      for (const sn of Object.values(sym.nodes)) {
        if (sn.type === "group" && sn.symbolRef) {
          protectSymbol(
            sn.symbolRef,
            `Retained symbol "${sn.symbolRef}" because surviving symbol "${sym.id}" references it`,
          );
        }
        if (sn.type === "text" && sn.pathId && !Object.hasOwn(sym.nodes, sn.pathId)) {
          protectNode(
            sn.pathId,
            `Retained path "${sn.pathId}" because surviving symbol "${sym.id}" references it`,
          );
        }
        if (sn.type === "group" && sn.repeat?.kind === "path" && !Object.hasOwn(sym.nodes, sn.repeat.pathId)) {
          protectNode(
            sn.repeat.pathId,
            `Retained path "${sn.repeat.pathId}" because surviving symbol "${sym.id}" references it`,
          );
        }
        const credits = new Set<Id>(sn.creditIds);
        if (sn.type === "icon") credits.add(sn.iconId);
        for (const cid of credits) {
          protectCredit(
            cid,
            `Retained attribution credit "${cid}" because surviving symbol "${sym.id}" references it`,
          );
        }
      }
    }

    if (!restarted) {
      finalAccepted = accepted;
      finalAutoIncluded = autoIncluded;
      finalIncludeReasons = includeReasons;
      break;
    }
  }

  const sortByReportOrder = (ids: Iterable<string>) =>
    [...ids].sort((a, b) => (hunkOrder.get(a) ?? 0) - (hunkOrder.get(b) ?? 0));

  const autoExcludedIds = sortByReportOrder([...initialAccepted].filter((id) => !finalAccepted.has(id)));
  const autoIncludedIds = sortByReportOrder(finalAutoIncluded);
  const resolvedIds = sortByReportOrder(finalAccepted);

  const reasons: Record<string, string> = {};
  for (const id of autoIncludedIds) {
    if (finalIncludeReasons[id]) reasons[id] = finalIncludeReasons[id];
  }
  for (const id of autoExcludedIds) {
    if (excludeReasons[id]) reasons[id] = excludeReasons[id];
  }

  return {
    resolvedIds,
    autoIncludedIds,
    autoExcludedIds,
    reasons,
  };
}

function mergeOrderedIds(
  primaryOrder: readonly Id[],
  secondaryOrder: readonly Id[],
  allowed: ReadonlySet<Id>,
): Id[] {
  const result: Id[] = [];
  const placed = new Set<Id>();
  for (const id of primaryOrder) {
    if (allowed.has(id) && !placed.has(id)) {
      result.push(id);
      placed.add(id);
    }
  }
  for (const id of secondaryOrder) {
    if (allowed.has(id) && !placed.has(id)) {
      result.push(id);
      placed.add(id);
    }
  }
  for (const id of [...allowed].sort()) {
    if (!placed.has(id)) {
      result.push(id);
      placed.add(id);
    }
  }
  return result;
}

function sanitizeMotion(motion: Motion | null, survivingNodes: Record<Id, SceneNode>): Motion | null {
  if (!motion) return null;
  const beats = motion.beats.map((b) => {
    if (!b.spotlight) return b;
    const filtered = b.spotlight.nodeIds.filter((nid) => Object.hasOwn(survivingNodes, nid));
    return {
      ...b,
      spotlight: filtered.length > 0 ? { ...b.spotlight, nodeIds: filtered } : null,
    };
  });
  const beatIds = new Set(beats.map((b) => b.id));
  const tracks = motion.tracks
    .filter((tr) => Object.hasOwn(survivingNodes, tr.nodeId))
    .map((tr) => {
      const target = survivingNodes[tr.nodeId];
      const actions = tr.actions.filter((a) => {
        if (a.kind === "caption_type" && !beatIds.has(a.beatId)) return false;
        if (
          a.kind === "draw_connector" &&
          target.type !== "connector" &&
          target.type !== "parametric_membrane" &&
          target.type !== "parametric_dna"
        ) {
          return false;
        }
        if (
          target.type === "scale_bar" &&
          (a.kind === "scale_pop" || a.kind === "slide_in" || a.kind === "move_to")
        ) {
          return false;
        }
        if (
          target.type === "scale_bar" &&
          a.kind === "fade_out" &&
          a.scaleEnd !== undefined &&
          Math.abs(a.scaleEnd - 1.0) > 1e-6
        ) {
          return false;
        }
        return true;
      });
      return { ...tr, actions };
    })
    .filter((tr) => tr.actions.length > 0);
  return { ...motion, beats, tracks };
}

function sanitizeMotionHooks(
  hooks: Record<Id, MotionHook> | undefined,
  survivingNodes: Record<Id, SceneNode>,
): Record<Id, MotionHook> | undefined {
  if (!hooks) return undefined;
  const out: Record<Id, MotionHook> = {};
  const seenKeys = new Set<string>();
  for (const nid of Object.keys(hooks).sort()) {
    if (!Object.hasOwn(survivingNodes, nid)) continue;
    const h = hooks[nid];
    if (!h || seenKeys.has(h.key)) continue;
    seenKeys.add(h.key);
    out[nid] = clone(h);
  }
  return Object.keys(out).length > 0 ? out : undefined;
}

export type ApplyHunksOptions = {
  rejectedHunkIds?: Iterable<string>;
  resolveCredit?: CreditResolver;
  report?: GhostDiffReport;
};

/**
 * Apply a partial (or full) selection of hunks from `proposedDoc` onto `baseDoc`.
 * Resolves topological/referential dependency closure, constructs a single atomic reversible
 * `Edit[]` batch (for 1-step Undo in `DocStore`), and asserts `validateDoc(doc)` passes.
 */
export function applySelectedHunks(
  baseDoc: FigSmithDocV1,
  proposedDoc: FigSmithDocV1,
  acceptedHunkIds: Iterable<string>,
  options: ApplyHunksOptions = {},
): ApplyHunksResult {
  const report = options.report ?? diffDocuments(baseDoc, proposedDoc);
  const resolution = resolveHunkSelection(report, acceptedHunkIds, options.rejectedHunkIds ?? []);
  const resolvedSet = new Set(resolution.resolvedIds);

  if (resolvedSet.size === 0) {
    const validated = validateDoc(clone(baseDoc));
    return { doc: validated, appliedCount: 0, editBatch: [], resolution };
  }

  const basePM = parentMap(baseDoc);
  const propPM = parentMap(proposedDoc);

  // 1. Construct surviving node map
  const survivingNodes: Record<Id, SceneNode> = {};
  for (const [id, baseNode] of Object.entries(baseDoc.nodes)) {
    if (resolvedSet.has(removeNodeHunkId(id))) continue;
    if (resolvedSet.has(modifyNodeHunkId(id)) && Object.hasOwn(proposedDoc.nodes, id)) {
      survivingNodes[id] = clone(proposedDoc.nodes[id]);
    } else {
      survivingNodes[id] = clone(baseNode);
    }
  }
  for (const [id, propNode] of Object.entries(proposedDoc.nodes)) {
    if (!Object.hasOwn(baseDoc.nodes, id) && resolvedSet.has(addNodeHunkId(id))) {
      survivingNodes[id] = clone(propNode);
    }
  }

  // 2. Construct surviving symbols
  const baseSyms = baseDoc.symbols ?? {};
  const propSyms = proposedDoc.symbols ?? {};
  const nextSymbolsMap: Record<Id, SymbolDef> = {};
  for (const [sid, bs] of Object.entries(baseSyms)) {
    const hid = modifySymbolHunkId(sid);
    if (resolvedSet.has(hid)) {
      const ps = ownGet(propSyms, sid);
      if (ps) nextSymbolsMap[sid] = clone(ps);
    } else {
      nextSymbolsMap[sid] = clone(bs);
    }
  }
  for (const [sid, ps] of Object.entries(propSyms)) {
    if (!Object.hasOwn(baseSyms, sid) && resolvedSet.has(modifySymbolHunkId(sid))) {
      nextSymbolsMap[sid] = clone(ps);
    }
  }
  const targetSymbols: Record<Id, SymbolDef> | undefined =
    Object.keys(nextSymbolsMap).length > 0 ? nextSymbolsMap : undefined;

  // 3. Assign each surviving node to a unique valid parent group or layer root (no dangling refs, no cycles)
  const desiredParent = new Map<Id, Id | null>();
  const desiredLayer = new Map<Id, Id>();
  const defaultLayerId = baseDoc.layers[0].id;

  const findNearestSurvivingAncestor = (startParent: Id | null, pm: ParentMap): Id | null => {
    let cur = startParent;
    const seen = new Set<Id>();
    while (cur && !seen.has(cur)) {
      seen.add(cur);
      const cand = ownGet(survivingNodes, cur);
      if (cand && cand.type === "group") return cur;
      cur = pm.get(cur)?.parent ?? null;
    }
    return null;
  };

  for (const id of Object.keys(survivingNodes)) {
    const useProposedPlacement = resolvedSet.has(addNodeHunkId(id)) || resolvedSet.has(modifyNodeHunkId(id));
    const pm = useProposedPlacement ? propPM : basePM;
    const loc = pm.get(id) ?? basePM.get(id) ?? propPM.get(id);
    const parent = findNearestSurvivingAncestor(loc?.parent ?? null, pm);
    desiredParent.set(id, parent);
    desiredLayer.set(id, loc?.layer ?? defaultLayerId);
  }

  // Break any accidental parent cycle from partial reparenting
  for (const id of Object.keys(survivingNodes)) {
    const visited = new Set<Id>([id]);
    let cur = desiredParent.get(id) ?? null;
    while (cur) {
      if (visited.has(cur)) {
        desiredParent.set(id, null);
        break;
      }
      visited.add(cur);
      cur = desiredParent.get(cur) ?? null;
    }
  }

  // Group children buckets and layer root buckets
  const childrenByGroup = new Map<Id, Set<Id>>();
  for (const [id, n] of Object.entries(survivingNodes)) {
    if (n.type === "group") childrenByGroup.set(id, new Set());
  }
  const rootsByLayer = new Map<Id, Set<Id>>();
  for (const [id, parent] of desiredParent.entries()) {
    if (parent && childrenByGroup.has(parent)) {
      childrenByGroup.get(parent)!.add(id);
    } else {
      const lid = desiredLayer.get(id) ?? defaultLayerId;
      if (!rootsByLayer.has(lid)) rootsByLayer.set(lid, new Set());
      rootsByLayer.get(lid)!.add(id);
    }
  }

  // Rebuild children arrays on every surviving GroupNode & clean soft references defensively
  for (const [id, n] of Object.entries(survivingNodes)) {
    if (n.type === "group") {
      const allowedChildren = childrenByGroup.get(id) ?? new Set<Id>();
      const baseChildren = baseDoc.nodes[id]?.type === "group" ? (baseDoc.nodes[id] as GroupNode).children : [];
      const propChildren = proposedDoc.nodes[id]?.type === "group" ? (proposedDoc.nodes[id] as GroupNode).children : [];
      const preferProposed = resolvedSet.has(addNodeHunkId(id)) || resolvedSet.has(modifyNodeHunkId(id));
      n.children = preferProposed
        ? mergeOrderedIds(propChildren, baseChildren, allowedChildren)
        : mergeOrderedIds(baseChildren, propChildren, allowedChildren);

      // Clean up clipChildId integrity if its target did not survive inside children
      if (n.clipChildId !== undefined) {
        const clipTarget = ownGet(survivingNodes, n.clipChildId);
        if (!n.children.includes(n.clipChildId) || !clipTarget || (clipTarget.type !== "shape" && clipTarget.type !== "vector_path")) {
          delete n.clipChildId;
        }
      }
      if (n.symbolRef !== undefined && (!targetSymbols || !Object.hasOwn(targetSymbols, n.symbolRef))) {
        delete n.symbolRef;
      }
      if (n.repeat?.kind === "path") {
        const pt = ownGet(survivingNodes, n.repeat.pathId);
        if (!pt || (pt.type !== "vector_path" && pt.type !== "shape")) {
          delete n.repeat;
        }
      }
    } else if (n.type === "text" && n.pathId !== undefined) {
      const pt = ownGet(survivingNodes, n.pathId);
      if (!pt || (pt.type !== "vector_path" && pt.type !== "shape")) {
        delete n.pathId;
        delete n.pathOffset;
      }
    } else if (n.type === "linked_panel" && n.zoomSource !== undefined) {
      const zp = ownGet(survivingNodes, n.zoomSource.panelId);
      if (!zp || zp.type !== "linked_panel") {
        delete n.zoomSource;
      }
    }
  }

  // Rebuild layers deterministically (honoring ModifyLayers metadata, layer ordering, and root z-order)
  const layersHunkAccepted = resolvedSet.has(MODIFY_LAYERS_HUNK_ID);
  const propLayerById = new Map(proposedDoc.layers.map((l) => [l.id, l]));
  const baseLayerById = new Map(baseDoc.layers.map((l) => [l.id, l]));
  const layerMetaById = new Map<Id, Layer>();
  const layerOrder: Id[] = [];

  if (layersHunkAccepted) {
    for (const l of proposedDoc.layers) {
      layerMetaById.set(l.id, l);
      layerOrder.push(l.id);
    }
    for (const l of baseDoc.layers) {
      if (!layerMetaById.has(l.id) && (rootsByLayer.get(l.id)?.size ?? 0) > 0) {
        layerMetaById.set(l.id, l);
        layerOrder.push(l.id);
      }
    }
  } else {
    for (const l of baseDoc.layers) {
      layerMetaById.set(l.id, l);
      layerOrder.push(l.id);
    }
    for (const l of proposedDoc.layers) {
      if (!layerMetaById.has(l.id)) {
        if (rootsByLayer.has(l.id) && (rootsByLayer.get(l.id)?.size ?? 0) > 0) {
          layerMetaById.set(l.id, l);
          layerOrder.push(l.id);
        }
      }
    }
  }

  const targetLayers: Layer[] = layerOrder.map((lid) => {
    const meta = layerMetaById.get(lid)!;
    const allowedRoots = rootsByLayer.get(lid) ?? new Set<Id>();
    const baseRoots = baseLayerById.get(lid)?.roots ?? [];
    const propRoots = propLayerById.get(lid)?.roots ?? [];
    return {
      id: meta.id,
      name: meta.name,
      visible: meta.visible,
      locked: meta.locked,
      roots: layersHunkAccepted
        ? mergeOrderedIds(propRoots, baseRoots, allowedRoots)
        : mergeOrderedIds(baseRoots, propRoots, allowedRoots),
    };
  });

  // 4. Construct target motion & motionHooks (pruned against survivingNodes so deletions never crash validateDoc)
  const rawMotion: Motion | null = resolvedSet.has(MODIFY_MOTION_HUNK_ID)
    ? proposedDoc.motion
      ? clone(proposedDoc.motion)
      : null
    : baseDoc.motion
      ? clone(baseDoc.motion)
      : null;
  const targetMotion = sanitizeMotion(rawMotion, survivingNodes);
  const rawMotionHooks = resolvedSet.has(MODIFY_MOTION_HOOKS_HUNK_ID)
    ? proposedDoc.motionHooks
    : baseDoc.motionHooks;
  const targetMotionHooks = sanitizeMotionHooks(rawMotionHooks, survivingNodes);

  // 4b. Construct target provenance honoring ModifyProvenance hunks and surviving references
  const targetProvenance: Record<Id, Source> = {};
  const referencedSourceIds = new Set<Id>();
  const collectProvRefs = (nodeMap: Record<Id, SceneNode>) => {
    for (const n of Object.values(nodeMap)) {
      if (n.type === "linked_panel") referencedSourceIds.add(n.sourceId);
      if (n.type === "microplate" && n.sourceId) referencedSourceIds.add(n.sourceId);
    }
  };
  collectProvRefs(survivingNodes);
  if (targetSymbols) {
    for (const sym of Object.values(targetSymbols)) collectProvRefs(sym.nodes);
  }
  const allCandidateProvIds = new Set<Id>([
    ...Object.keys(baseDoc.provenance),
    ...Object.keys(proposedDoc.provenance),
  ]);
  for (const sid of [...allCandidateProvIds].sort()) {
    const provHid = modifyProvenanceHunkId(sid);
    const provAccepted = resolvedSet.has(provHid);
    const bs = ownGet(baseDoc.provenance, sid);
    const ps = ownGet(proposedDoc.provenance, sid);
    const stillValidOwner = Object.hasOwn(survivingNodes, sid) || referencedSourceIds.has(sid);
    if (!stillValidOwner) continue;
    if (provAccepted) {
      if (ps) targetProvenance[sid] = clone(ps);
      else if (referencedSourceIds.has(sid) && bs) targetProvenance[sid] = clone(bs);
    } else if (bs) {
      targetProvenance[sid] = clone(bs);
    } else if (ps && referencedSourceIds.has(sid)) {
      targetProvenance[sid] = clone(ps);
    }
  }

  // 5. Build a single atomic reversible Edit[] batch for 1-step Undo in DocStore
  const editBatch: Edit[] = [];

  // 5a. Removals first
  for (const id of Object.keys(baseDoc.nodes).sort()) {
    if (!Object.hasOwn(survivingNodes, id)) {
      editBatch.push({ op: "remove", nodeId: id });
    }
  }

  // 5b. Symbols update
  if (!canonicalEqual(baseDoc.symbols, targetSymbols)) {
    editBatch.push({ op: "symbols", symbols: targetSymbols });
  }

  // 5c. Puts / binds for added or changed nodes (including groups with updated children)
  for (const id of Object.keys(survivingNodes).sort()) {
    const nextNode = survivingNodes[id];
    const prevNode = ownGet(baseDoc.nodes, id);
    const nodeChanged = !prevNode || !canonicalEqual(prevNode, nextNode);
    const nodeAccepted = resolvedSet.has(addNodeHunkId(id)) || resolvedSet.has(modifyNodeHunkId(id));
    const needsBind =
      nodeAccepted &&
      (nextNode.type === "linked_panel" || (nextNode.type === "microplate" && nextNode.sourceId !== null)) &&
      nextNode.sourceId === nextNode.id &&
      Object.hasOwn(proposedDoc.provenance, nextNode.sourceId) &&
      (!Object.hasOwn(baseDoc.provenance, nextNode.sourceId) ||
        !canonicalEqual(baseDoc.provenance[nextNode.sourceId], proposedDoc.provenance[nextNode.sourceId]));

    if (needsBind && (nextNode.type === "linked_panel" || nextNode.type === "microplate")) {
      editBatch.push({
        op: "bind",
        node: nextNode,
        source: clone(proposedDoc.provenance[nextNode.sourceId!]),
      });
    } else if (nodeChanged) {
      editBatch.push({ op: "put", node: nextNode });
    }
  }

  // 5d. Layers update
  if (!canonicalEqual(baseDoc.layers, targetLayers)) {
    editBatch.push({ op: "layers", layers: targetLayers });
  }

  // 5e. Artboard / preset / multi-artboards
  if (resolvedSet.has(MODIFY_ARTBOARD_HUNK_ID)) {
    if (
      baseDoc.journalPreset !== proposedDoc.journalPreset ||
      !canonicalEqual(baseDoc.artboard, proposedDoc.artboard)
    ) {
      editBatch.push({
        op: "layout",
        preset: proposedDoc.journalPreset,
        artboard: clone(proposedDoc.artboard),
      });
    }
    if (!canonicalEqual(baseDoc.artboards, proposedDoc.artboards)) {
      editBatch.push({
        op: "artboards",
        artboards: proposedDoc.artboards ? clone(proposedDoc.artboards) : undefined,
      });
    }
  }

  // 5f. Palette / theme
  if (resolvedSet.has(MODIFY_PALETTE_HUNK_ID)) {
    editBatch.push({ op: "theme", theme: clone(proposedDoc.theme) });
  }

  // 5g. Metadata (title / captionPanelRefs)
  if (resolvedSet.has(MODIFY_METADATA_HUNK_ID)) {
    if (baseDoc.title !== proposedDoc.title) {
      editBatch.push({ op: "title", title: proposedDoc.title });
    }
    if (!canonicalEqual(baseDoc.captionPanelRefs, proposedDoc.captionPanelRefs)) {
      editBatch.push({
        op: "caption",
        refs: proposedDoc.captionPanelRefs ? [...proposedDoc.captionPanelRefs] : null,
      });
    }
  }

  // 5h. Motion, MotionHooks & Provenance
  const baseMotionOrNull = baseDoc.motion ?? null;
  if (!canonicalEqual(baseMotionOrNull, targetMotion)) {
    editBatch.push({ op: "motion", motion: targetMotion });
  }
  if (!canonicalEqual(baseDoc.motionHooks, targetMotionHooks)) {
    editBatch.push({ op: "motionHooks", motionHooks: targetMotionHooks });
  }
  if (!canonicalEqual(baseDoc.provenance, targetProvenance)) {
    editBatch.push({ op: "provenance", provenance: targetProvenance });
  }

  // 6. Apply the atomic editBatch via store.applyEdits with a credit resolver backed by proposedDoc
  const creditResolver: CreditResolver = (creditId) => {
    const credHid = modifyCreditHunkId(creditId);
    if (resolvedSet.has(credHid) && Object.hasOwn(proposedDoc.attribution, creditId)) {
      return clone(proposedDoc.attribution[creditId]);
    }
    if (Object.hasOwn(baseDoc.attribution, creditId)) {
      return clone(baseDoc.attribution[creditId]);
    }
    if (Object.hasOwn(proposedDoc.attribution, creditId)) {
      return clone(proposedDoc.attribution[creditId]);
    }
    return options.resolveCredit?.(creditId);
  };

  const doc = applyEdits(baseDoc, editBatch, creditResolver);

  // Sync any accepted ModifyCredits updates on already-present credit IDs (e.g. updated notice/history)
  for (const hid of resolvedSet) {
    const hunk = ownGet(report.hunkById, hid);
    if (hunk && hunk.kind === "ModifyCredits" && hunk.proposedCredit) {
      if (Object.hasOwn(doc.attribution, hunk.creditId)) {
        doc.attribution[hunk.creditId] = clone(hunk.proposedCredit);
      }
    }
  }

  // 7. Strict invariant assertion: resulting document MUST be 100% validateDoc-clean
  const validated = validateDoc(doc);

  return {
    doc: validated,
    appliedCount: resolution.resolvedIds.length,
    editBatch,
    resolution,
  };
}

const ADDED_STYLE: GhostOverlayStyle = {
  strokeHex: "#10B981",
  fillHex: "#10B981",
  fillOpacity: 0.14,
  dashed: false,
};

const REMOVED_STYLE: GhostOverlayStyle = {
  strokeHex: "#EF4444",
  fillHex: "#EF4444",
  fillOpacity: 0.12,
  dashed: true,
};

const DISPLACED_STYLE: GhostOverlayStyle = {
  strokeHex: "#3B82F6",
  fillHex: "#3B82F6",
  fillOpacity: 0.1,
  dashed: false,
};

const MODIFIED_STYLE: GhostOverlayStyle = {
  strokeHex: "#F59E0B",
  fillHex: "#F59E0B",
  fillOpacity: 0.1,
  dashed: false,
};

/**
 * Compute lightweight renderable ghost markers (added green halo boxes, removed red dashed ghosts,
 * displaced motion vectors `baseCenter -> proposedCenter`) for the Before/After swipe curtain.
 */
export function buildGhostOverlayItems(
  baseDoc: FigSmithDocV1,
  proposedDoc: FigSmithDocV1,
  report: GhostDiffReport = diffDocuments(baseDoc, proposedDoc),
  acceptedHunkIds?: Iterable<string>,
): GhostOverlayItem[] {
  const acceptedSet = acceptedHunkIds ? new Set(acceptedHunkIds) : null;
  const basePM = parentMap(baseDoc);
  const propPM = parentMap(proposedDoc);
  const items: GhostOverlayItem[] = [];

  for (const hunk of report.hunks) {
    const accepted = acceptedSet ? acceptedSet.has(hunk.id) : true;
    if (hunk.kind === "AddNode") {
      const b = hunk.proposedBounds ?? worldBounds(proposedDoc, hunk.nodeId, propPM);
      if (!b) continue;
      items.push({
        kind: "added",
        hunkId: hunk.id,
        nodeId: hunk.nodeId,
        nodeType: hunk.nodeType,
        label: hunk.label,
        boundsMm: b,
        accepted,
        style: { ...ADDED_STYLE },
      });
    } else if (hunk.kind === "RemoveNode") {
      const b = hunk.baseBounds ?? worldBounds(baseDoc, hunk.nodeId, basePM);
      if (!b) continue;
      items.push({
        kind: "removed",
        hunkId: hunk.id,
        nodeId: hunk.nodeId,
        nodeType: hunk.nodeType,
        label: hunk.label,
        boundsMm: b,
        accepted,
        style: { ...REMOVED_STYLE },
      });
    } else if (hunk.kind === "ModifyNode") {
      const bb = hunk.baseBounds ?? worldBounds(baseDoc, hunk.nodeId, basePM);
      const pb = hunk.proposedBounds ?? worldBounds(proposedDoc, hunk.nodeId, propPM);
      if (!bb || !pb) continue;
      const bc = boxCenter(bb)!;
      const pc = boxCenter(pb)!;
      const dx = mm3(pc[0] - bc[0]);
      const dy = mm3(pc[1] - bc[1]);
      const distanceMm = mm3(Math.hypot(dx, dy));
      const displaced = distanceMm > 1e-3;
      items.push({
        kind: displaced ? "displaced" : "modified",
        hunkId: hunk.id,
        nodeId: hunk.nodeId,
        nodeType: hunk.nodeType,
        label: hunk.label,
        baseBoundsMm: bb,
        proposedBoundsMm: pb,
        baseCenterMm: bc,
        proposedCenterMm: pc,
        displacementMm: { dx, dy, distanceMm },
        accepted,
        style: displaced ? { ...DISPLACED_STYLE } : { ...MODIFIED_STYLE },
      });
    }
  }

  return items;
}

/**
 * Create a deterministic shadow ProposalBranch initialized with all hunks selected.
 */
export function createProposalBranch(
  baseDoc: FigSmithDocV1,
  proposedDoc: FigSmithDocV1,
  meta: { id?: string; label?: string } = {},
): ProposalBranch {
  const report = diffDocuments(baseDoc, proposedDoc);
  const allIds = report.hunks.map((h) => h.id);
  const resolution = resolveHunkSelection(report, allIds);
  return {
    id: meta.id ?? `branch-${baseDoc.documentId}`,
    label: meta.label ?? "Copilot Proposal",
    baseDoc,
    proposedDoc,
    report,
    acceptedHunkIds: [...resolution.resolvedIds],
    rejectedHunkIds: [],
    resolution,
  };
}

/**
 * Toggle a single hunk in a ProposalBranch while maintaining dependency closure.
 */
export function toggleBranchHunk(branch: ProposalBranch, hunkId: string, accept: boolean): ProposalBranch {
  const nextAccepted = new Set(branch.acceptedHunkIds);
  const nextRejected = new Set(branch.rejectedHunkIds);
  if (accept) {
    nextAccepted.add(hunkId);
    nextRejected.delete(hunkId);
  } else {
    nextAccepted.delete(hunkId);
    nextRejected.add(hunkId);
  }
  const resolution = resolveHunkSelection(branch.report, nextAccepted, nextRejected);
  return {
    ...branch,
    acceptedHunkIds: [...resolution.resolvedIds],
    rejectedHunkIds: [...nextRejected].sort(),
    resolution,
  };
}

/**
 * Materialize the active ProposalBranch selection into a validated doc + atomic 1-step Edit[] batch.
 */
export function commitProposalBranch(
  branch: ProposalBranch,
  options: Omit<ApplyHunksOptions, "report" | "rejectedHunkIds"> = {},
): ApplyHunksResult {
  return applySelectedHunks(branch.baseDoc, branch.proposedDoc, branch.acceptedHunkIds, {
    ...options,
    report: branch.report,
    rejectedHunkIds: branch.rejectedHunkIds,
  });
}
