import { describe, expect, it } from "vitest";
import { encodeCanonical } from "../scene/canonical";
import { emptyDoc, insertEdits, makeConnector, makeShape, makeText } from "../scene/factory";
import { artboardFor, themeFor } from "../scene/registry";
import { applyEdits, DocStore } from "../scene/store";
import type {
  Credit,
  FigSmithDocV1,
  GroupNode,
  IconNode,
  Motion,
  SceneNode,
  SymbolDef,
} from "../scene/types";
import { validateDoc } from "../scene/validate";
import {
  MODIFY_ARTBOARD_HUNK_ID,
  MODIFY_MOTION_HUNK_ID,
  MODIFY_PALETTE_HUNK_ID,
  addNodeHunkId,
  applySelectedHunks,
  buildGhostOverlayItems,
  commitProposalBranch,
  createProposalBranch,
  diffDocuments,
  modifyCreditHunkId,
  modifyNodeHunkId,
  modifySymbolHunkId,
  removeNodeHunkId,
  resolveHunkSelection,
  toggleBranchHunk,
} from "../state/ghostDiff";
import {
  buildCommentPinPromptEnvelope,
  buildScopedRunPolicy,
  buildSpatialPromptEnvelope,
  commentPinsInRegion,
  createCommentPin,
  createLassoFromCommentPin,
  detectCopilotMention,
  enforceScopedRunPolicy,
  pointInPolygon,
  polygonIntersectsBox,
  setCommentPinResolved,
  type LassoRegion,
  type PointMm,
} from "../state/spatialScope";

const HASH_A = "a".repeat(64);
const HASH_B = "b".repeat(64);
const HASH_C = "c".repeat(64);

function makeCredit(id: string, title = `Icon ${id}`): Credit {
  return {
    id,
    title,
    source: "BioIcons",
    source_url: `https://bioicons.example/${id}`,
    author: "Test Author",
    spdx: "CC0-1.0",
    zero_attribution_eligible: true,
    normalization_tier: "HarmonizeFull",
    sha256_raw: HASH_A,
    sha256_norm: HASH_B,
    sha256_verbatim: HASH_C,
    modifications_history: [],
    tags: ["cell", "receptor"],
    viewBox: [128, 128],
    ports: [
      { name: "N", x: 64, y: 0 },
      { name: "E", x: 128, y: 64 },
      { name: "S", x: 64, y: 128 },
      { name: "W", x: 0, y: 64 },
    ],
    notice: `Credit notice for ${id}`,
  };
}

function makeIconNode(id: string, iconId: string, x: number, y: number, widthMm = 16): IconNode {
  return {
    id,
    name: id,
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [iconId],
    originMm: [x, y],
    rotationDeg: 0,
    scale: 1,
    type: "icon",
    iconId,
    widthMm,
    style: "studio",
    overrides: {},
  };
}

function makeGroupNode(
  id: string,
  x: number,
  y: number,
  children: string[] = [],
  extra: Partial<Pick<GroupNode, "clipChildId" | "symbolRef" | "panel" | "locked">> = {},
): GroupNode {
  const g: GroupNode = {
    id,
    name: id,
    visible: true,
    locked: extra.locked ?? false,
    opacity: 1,
    creditIds: [],
    originMm: [x, y],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children,
    panel: extra.panel ?? null,
  };
  if (extra.clipChildId !== undefined) g.clipChildId = extra.clipChildId;
  if (extra.symbolRef !== undefined) g.symbolRef = extra.symbolRef;
  return g;
}

function addNodesToDoc(
  base: FigSmithDocV1,
  nodes: Array<{ node: SceneNode; parentId?: string | null }>,
  credits: Record<string, Credit> = {},
): FigSmithDocV1 {
  let doc = structuredClone(base);
  const resolver = (cid: string) => credits[cid] ?? doc.attribution[cid];
  for (const { node, parentId } of nodes) {
    const edits = insertEdits(doc, node, parentId ?? null);
    doc = validateDoc(applyEdits(doc, edits, resolver));
  }
  return doc;
}

function makeMotion(nodeId: string, durationS = 4): Motion {
  return {
    version: 1,
    preset: "journal-abstract-16x9",
    durationS,
    seamlessLoop: false,
    backdrop: "paper",
    citation: null,
    beats: [
      {
        id: "beat-1",
        title: "Activation",
        caption: "Ligand binds receptor",
        startS: 0,
        endS: durationS,
        camera: null,
        spotlight: { nodeIds: [nodeId], dimOpacity: 0.35 },
      },
    ],
    tracks: [
      {
        nodeId,
        actions: [{ kind: "fade_in", startS: 0, durationS: 1, easing: "ease_out" }],
      },
    ],
  };
}

describe("ghostDiff: deterministic shadow ProposalBranch visual diff & dependency closure", () => {
  it("supports full accept, full reject, exact displacement deltas, and 1-step atomic Undo in DocStore", () => {
    const credExisting = makeCredit("cred-existing");
    const credNew = makeCredit("cred-new");

    let baseDoc = emptyDoc("doc-full", "nature-2col", 120, "Base Title");
    const s1 = { ...makeShape(baseDoc, [10, 10], "rect", 20, 12), id: "s1", name: "Receptor" };
    const s2 = { ...makeShape(baseDoc, [60, 10], "ellipse", 18, 12), id: "s2", name: "Old Target" };
    const iconOld = makeIconNode("icon-old", credExisting.id, 10, 40, 14);
    baseDoc = addNodesToDoc(baseDoc, [{ node: s1 }, { node: s2 }, { node: iconOld }], {
      [credExisting.id]: credExisting,
    });

    // Build proposedDoc with: modified s1 (translated +15, -5 & recolored), removed s2,
    // added iconNew (+ credit), changed artboard, changed palette, added motion, changed title
    let proposedDoc = structuredClone(baseDoc);
    proposedDoc.nodes["s1"] = {
      ...s1,
      originMm: [25, 5],
      fill: "slot2",
    };
    const iconNew = makeIconNode("icon-new", credNew.id, 80, 40, 16);
    proposedDoc = validateDoc(
      applyEdits(
        proposedDoc,
        [
          ...insertEdits(proposedDoc, iconNew),
          { op: "remove", nodeId: "s2" },
          { op: "layout", preset: "cell-2col", artboard: artboardFor("cell-2col", 140) },
          { op: "theme", theme: themeFor("okabe-ito") },
          { op: "title", title: "Proposed Title" },
          { op: "motion", motion: makeMotion("s1", 5) },
        ],
        (cid) => (cid === credNew.id ? credNew : baseDoc.attribution[cid]),
      ),
    );

    const report = diffDocuments(baseDoc, proposedDoc);
    expect(report.summary.addedNodes).toBe(1);
    expect(report.summary.removedNodes).toBe(1);
    expect(report.summary.modifiedNodes).toBe(1);
    expect(report.summary.displacedNodes).toBe(1);
    expect(report.summary.artboardChanged).toBe(true);
    expect(report.summary.paletteChanged).toBe(true);
    expect(report.summary.motionChanged).toBe(true);
    expect(report.summary.creditsChanged).toBeGreaterThanOrEqual(1);

    const modS1 = report.hunkById[modifyNodeHunkId("s1")];
    expect(modS1?.kind).toBe("ModifyNode");
    if (modS1?.kind === "ModifyNode") {
      expect(modS1.displacementMm).toEqual({ dx: 15, dy: -5 });
      expect(modS1.propertyDiffs.map((d) => d.property)).toEqual(
        expect.arrayContaining(["originMm", "fill"]),
      );
    }

    // Full reject -> exact baseDoc, empty editBatch
    const rejected = applySelectedHunks(baseDoc, proposedDoc, []);
    expect(rejected.appliedCount).toBe(0);
    expect(rejected.editBatch).toEqual([]);
    expect(encodeCanonical(rejected.doc)).toBe(encodeCanonical(baseDoc));

    // Full accept -> matches proposedDoc and passes 1-step commit + undo in DocStore
    const allIds = report.hunks.map((h) => h.id);
    const accepted = applySelectedHunks(baseDoc, proposedDoc, allIds);
    expect(accepted.appliedCount).toBe(allIds.length);
    expect(accepted.editBatch.length).toBeGreaterThan(0);
    expect(validateDoc(accepted.doc)).toBeTruthy();
    expect(accepted.doc.nodes["s2"]).toBeUndefined();
    expect(accepted.doc.nodes["icon-new"]).toBeDefined();
    expect(accepted.doc.attribution[credNew.id]).toBeDefined();
    expect(accepted.doc.journalPreset).toBe("cell-2col");
    expect(accepted.doc.theme.paletteId).toBe("okabe-ito");
    expect(accepted.doc.motion?.durationS).toBe(5);
    expect(accepted.doc.title).toBe("Proposed Title");

    // Verify 1-step Undo in DocStore using editBatch directly
    const creditLookup = (cid: string) =>
      proposedDoc.attribution[cid] ?? baseDoc.attribution[cid];
    const store = new DocStore(baseDoc, creditLookup);
    const commitRes = store.commit(accepted.editBatch, "Accept Ghost Diff");
    expect(commitRes.ok).toBe(true);
    expect(store.rev).toBe(1);
    expect(store.doc.nodes["icon-new"]).toBeDefined();
    expect(store.doc.nodes["s2"]).toBeUndefined();
    expect(store.undo()).toBe(true);
    expect(encodeCanonical(store.doc)).toBe(encodeCanonical(baseDoc));
  });

  it("enforces connector -> endpoint dependency closure on both additions and removals", () => {
    let baseDoc = emptyDoc("doc-conn");
    const n1 = { ...makeShape(baseDoc, [10, 10], "rect", 15, 10), id: "n1" };
    const n2 = { ...makeShape(baseDoc, [50, 10], "rect", 15, 10), id: "n2" };
    const existingConn = {
      ...makeConnector(baseDoc, { nodeId: "n1", port: "E" }, { nodeId: "n2", port: "W" }),
      id: "conn-existing",
    };
    baseDoc = addNodesToDoc(baseDoc, [{ node: n1 }, { node: n2 }, { node: existingConn }]);

    // Proposed: removes n1 & conn-existing; adds n3, n4, and conn-new(n3 -> n4)
    let proposedDoc = validateDoc(
      applyEdits(
        baseDoc,
        [
          { op: "remove", nodeId: "conn-existing" },
          { op: "remove", nodeId: "n1" },
        ],
        () => undefined,
      ),
    );
    const n3 = { ...makeShape(proposedDoc, [10, 40], "rect", 15, 10), id: "n3" };
    const n4 = { ...makeShape(proposedDoc, [50, 40], "rect", 15, 10), id: "n4" };
    const connNew = {
      ...makeConnector(proposedDoc, { nodeId: "n3", port: "E" }, { nodeId: "n4", port: "W" }),
      id: "conn-new",
    };
    proposedDoc = addNodesToDoc(proposedDoc, [{ node: n3 }, { node: n4 }, { node: connNew }]);

    const report = diffDocuments(baseDoc, proposedDoc);

    // 1. Accepting ONLY conn-new automatically pulls in n3 and n4
    const resAdd = resolveHunkSelection(report, [addNodeHunkId("conn-new")]);
    expect(resAdd.resolvedIds).toEqual(
      expect.arrayContaining([addNodeHunkId("conn-new"), addNodeHunkId("n3"), addNodeHunkId("n4")]),
    );
    expect(resAdd.autoIncludedIds).toEqual(
      expect.arrayContaining([addNodeHunkId("n3"), addNodeHunkId("n4")]),
    );
    expect(resAdd.reasons[addNodeHunkId("n3")]).toMatch(/conn-new/);
    const appliedAdd = applySelectedHunks(baseDoc, proposedDoc, [addNodeHunkId("conn-new")]);
    expect(validateDoc(appliedAdd.doc)).toBeTruthy();
    expect(appliedAdd.doc.nodes["conn-new"]).toBeDefined();
    expect(appliedAdd.doc.nodes["n3"]).toBeDefined();
    expect(appliedAdd.doc.nodes["n4"]).toBeDefined();

    // 2. Accepting ONLY remove-node:n1 (while conn-existing survives!) MUST auto-exclude remove-node:n1
    const resRemEndpointOnly = resolveHunkSelection(report, [removeNodeHunkId("n1")]);
    expect(resRemEndpointOnly.resolvedIds).toEqual([]);
    expect(resRemEndpointOnly.autoExcludedIds).toEqual([removeNodeHunkId("n1")]);
    expect(resRemEndpointOnly.reasons[removeNodeHunkId("n1")]).toMatch(/conn-existing/);
    const appliedRemEndpointOnly = applySelectedHunks(baseDoc, proposedDoc, [removeNodeHunkId("n1")]);
    expect(validateDoc(appliedRemEndpointOnly.doc)).toBeTruthy();
    expect(appliedRemEndpointOnly.doc.nodes["n1"]).toBeDefined();
    expect(appliedRemEndpointOnly.doc.nodes["conn-existing"]).toBeDefined();

    // 3. Accepting BOTH remove-node:conn-existing and remove-node:n1 removes both cleanly
    const appliedRemBoth = applySelectedHunks(baseDoc, proposedDoc, [
      removeNodeHunkId("conn-existing"),
      removeNodeHunkId("n1"),
    ]);
    expect(validateDoc(appliedRemBoth.doc)).toBeTruthy();
    expect(appliedRemBoth.doc.nodes["n1"]).toBeUndefined();
    expect(appliedRemBoth.doc.nodes["conn-existing"]).toBeUndefined();

    // 4. Retargeting a connector away from n1 allows removing n1 ONLY when modify-node:conn-existing is also accepted
    let retargetDoc = validateDoc(
      applyEdits(
        baseDoc,
        [
          ...insertEdits(baseDoc, { ...makeShape(baseDoc, [10, 40], "rect", 15, 10), id: "n-alt" }),
          {
            op: "put",
            node: { ...existingConn, from: { nodeId: "n-alt", port: "E" } },
          },
          { op: "remove", nodeId: "n1" },
        ],
        () => undefined,
      ),
    );
    const retargetReport = diffDocuments(baseDoc, retargetDoc);
    // Rejecting modify-node:conn-existing while accepting remove-node:n1 MUST protect n1
    const resOnlyRemove = resolveHunkSelection(retargetReport, [removeNodeHunkId("n1")]);
    expect(resOnlyRemove.autoExcludedIds).toEqual([removeNodeHunkId("n1")]);
    // Accepting modify-node:conn-existing + remove-node:n1 auto-includes add-node:n-alt and removes n1 cleanly
    const resRetargetBoth = applySelectedHunks(baseDoc, retargetDoc, [
      modifyNodeHunkId("conn-existing"),
      removeNodeHunkId("n1"),
    ]);
    expect(validateDoc(resRetargetBoth.doc)).toBeTruthy();
    expect(resRetargetBoth.doc.nodes["n1"]).toBeUndefined();
    expect(resRetargetBoth.doc.nodes["n-alt"]).toBeDefined();
  });

  it("enforces group -> child ancestor/descendant closure, reject cascades, and surviving-connector protection", () => {
    let baseDoc = emptyDoc("doc-group");
    const outsideNode = { ...makeShape(baseDoc, [100, 10], "rect", 12, 10), id: "outside" };
    const oldGroup = makeGroupNode("g-old", 10, 10, []);
    const oldChildA = { ...makeShape(baseDoc, [0, 0], "rect", 10, 10), id: "old-a" };
    const oldChildB = { ...makeShape(baseDoc, [15, 0], "rect", 10, 10), id: "old-b" };
    baseDoc = addNodesToDoc(baseDoc, [
      { node: outsideNode },
      { node: oldGroup },
      { node: oldChildA, parentId: "g-old" },
      { node: oldChildB, parentId: "g-old" },
    ]);
    const extConn = {
      ...makeConnector(baseDoc, { nodeId: "old-a", port: "E" }, { nodeId: "outside", port: "W" }),
      id: "conn-ext",
    };
    baseDoc = addNodesToDoc(baseDoc, [{ node: extConn }]);

    // Proposed: removes conn-ext, g-old, old-a, old-b; adds nested g-outer -> g-inner -> leaf-1, leaf-2
    let proposedDoc = validateDoc(
      applyEdits(
        baseDoc,
        [
          { op: "remove", nodeId: "conn-ext" },
          { op: "remove", nodeId: "old-a" },
          { op: "remove", nodeId: "old-b" },
          { op: "remove", nodeId: "g-old" },
        ],
        () => undefined,
      ),
    );
    const gOuter = makeGroupNode("g-outer", 10, 50, []);
    const gInner = makeGroupNode("g-inner", 5, 5, []);
    const leaf1 = { ...makeShape(proposedDoc, [0, 0], "rect", 10, 8), id: "leaf-1" };
    const leaf2 = { ...makeShape(proposedDoc, [15, 0], "rect", 10, 8), id: "leaf-2" };
    proposedDoc = addNodesToDoc(proposedDoc, [
      { node: gOuter },
      { node: gInner, parentId: "g-outer" },
      { node: leaf1, parentId: "g-inner" },
      { node: leaf2, parentId: "g-inner" },
    ]);

    const report = diffDocuments(baseDoc, proposedDoc);

    // 1. Accepting leaf-1 automatically pulls in BOTH ancestor groups g-inner and g-outer (not leaf-2)
    const resChild = resolveHunkSelection(report, [addNodeHunkId("leaf-1")]);
    expect(resChild.resolvedIds).toEqual(
      expect.arrayContaining([addNodeHunkId("leaf-1"), addNodeHunkId("g-inner"), addNodeHunkId("g-outer")]),
    );
    expect(resChild.resolvedIds).not.toContain(addNodeHunkId("leaf-2"));
    const appliedChild = applySelectedHunks(baseDoc, proposedDoc, [addNodeHunkId("leaf-1")]);
    expect(validateDoc(appliedChild.doc)).toBeTruthy();
    expect((appliedChild.doc.nodes["g-inner"] as GroupNode).children).toEqual(["leaf-1"]);

    // 2. Rejecting added group g-outer automatically excludes its newly added descendants (g-inner, leaf-1)
    const resRejectGroup = resolveHunkSelection(
      report,
      [addNodeHunkId("g-outer"), addNodeHunkId("g-inner"), addNodeHunkId("leaf-1")],
      [addNodeHunkId("g-outer")],
    );
    expect(resRejectGroup.resolvedIds).toEqual([]);
    expect(resRejectGroup.autoExcludedIds).toEqual(
      expect.arrayContaining([addNodeHunkId("g-outer"), addNodeHunkId("g-inner"), addNodeHunkId("leaf-1")]),
    );

    // 3. Accepting remove g-old WITHOUT removing conn-ext: old-a is protected by conn-ext, so
    //    remove g-old is excluded AND sibling old-b is NOT orphaned-deleted!
    const resProtectedGroup = resolveHunkSelection(report, [removeNodeHunkId("g-old")]);
    expect(resProtectedGroup.resolvedIds).toEqual([]);
    expect(resProtectedGroup.autoExcludedIds).toContain(removeNodeHunkId("g-old"));
    const appliedProtected = applySelectedHunks(baseDoc, proposedDoc, [removeNodeHunkId("g-old")]);
    expect(validateDoc(appliedProtected.doc)).toBeTruthy();
    expect(appliedProtected.doc.nodes["g-old"]).toBeDefined();
    expect(appliedProtected.doc.nodes["old-a"]).toBeDefined();
    expect(appliedProtected.doc.nodes["old-b"]).toBeDefined();

    // 4. Accepting remove g-old WITH remove conn-ext cleanly removes g-old AND both children old-a, old-b
    const resDelGroup = resolveHunkSelection(report, [
      removeNodeHunkId("conn-ext"),
      removeNodeHunkId("g-old"),
    ]);
    expect(resDelGroup.resolvedIds).toEqual(
      expect.arrayContaining([
        removeNodeHunkId("conn-ext"),
        removeNodeHunkId("g-old"),
        removeNodeHunkId("old-a"),
        removeNodeHunkId("old-b"),
      ]),
    );
    const appliedDelGroup = applySelectedHunks(baseDoc, proposedDoc, [
      removeNodeHunkId("conn-ext"),
      removeNodeHunkId("g-old"),
    ]);
    expect(validateDoc(appliedDelGroup.doc)).toBeTruthy();
    expect(appliedDelGroup.doc.nodes["g-old"]).toBeUndefined();
    expect(appliedDelGroup.doc.nodes["old-a"]).toBeUndefined();
    expect(appliedDelGroup.doc.nodes["old-b"]).toBeUndefined();
  });

  it("enforces clipChildId, symbolRef, nested symbol, and attribution credit closure", () => {
    const credBase = makeCredit("cred-base");
    const credSym = makeCredit("cred-sym");
    const credDirect = makeCredit("cred-direct");

    const symKeep: SymbolDef = {
      id: "sym-keep",
      name: "Keep Symbol",
      widthMm: 10,
      heightMm: 10,
      nodes: {
        "sym-k-rect": {
          id: "sym-k-rect",
          name: "sym-k-rect",
          visible: true,
          locked: false,
          opacity: 1,
          creditIds: [],
          originMm: [0, 0],
          rotationDeg: 0,
          scale: 1,
          type: "shape",
          kind: "rect",
          widthMm: 10,
          heightMm: 10,
          radiusMm: 0,
          fill: "slot1",
          stroke: "stroke",
          strokePt: 0.5,
        },
      },
      rootIds: ["sym-k-rect"],
    };

    let baseDoc = emptyDoc("doc-sym-clip");
    baseDoc = validateDoc(
      applyEdits(baseDoc, [{ op: "symbols", symbols: { [symKeep.id]: symKeep } }], () => undefined),
    );
    const gExistingSym = makeGroupNode("g-existing-sym", 5, 5, [], { symbolRef: "sym-keep" });
    const iconBase = makeIconNode("icon-base", credBase.id, 30, 5, 12);
    baseDoc = addNodesToDoc(baseDoc, [{ node: gExistingSym }, { node: iconBase }], {
      [credBase.id]: credBase,
    });

    // Proposed:
    // - removes g-existing-sym & sym-keep
    // - removes icon-base & cred-base
    // - adds sym-new (which internally contains an icon using cred-sym!) + g-new-sym referencing sym-new
    // - adds g-clipped with clipChildId: "clip-mask" and child "clipped-content"
    // - adds icon-direct using cred-direct
    const symNew: SymbolDef = {
      id: "sym-new",
      name: "New Bio Symbol",
      widthMm: 14,
      heightMm: 14,
      nodes: {
        "sym-icon": makeIconNode("sym-icon", credSym.id, 0, 0, 14),
      },
      rootIds: ["sym-icon"],
    };

    let proposedDoc = validateDoc(
      applyEdits(
        baseDoc,
        [
          { op: "remove", nodeId: "g-existing-sym" },
          { op: "remove", nodeId: "icon-base" },
          { op: "symbols", symbols: { [symNew.id]: symNew } },
        ],
        (cid) => (cid === credSym.id ? credSym : baseDoc.attribution[cid]),
      ),
    );
    const gNewSym = makeGroupNode("g-new-sym", 50, 10, [], { symbolRef: "sym-new" });
    const gClipped = makeGroupNode("g-clipped", 10, 40, []);
    const clipMask = { ...makeShape(proposedDoc, [0, 0], "ellipse", 18, 18), id: "clip-mask" };
    const clippedContent = { ...makeShape(proposedDoc, [2, 2], "rect", 14, 14), id: "clipped-content" };
    const iconDirect = makeIconNode("icon-direct", credDirect.id, 80, 40, 14);
    proposedDoc = addNodesToDoc(
      proposedDoc,
      [
        { node: gNewSym },
        { node: gClipped },
        { node: clipMask, parentId: "g-clipped" },
        { node: clippedContent, parentId: "g-clipped" },
        { node: iconDirect },
      ],
      { [credSym.id]: credSym, [credDirect.id]: credDirect },
    );
    proposedDoc = validateDoc(
      applyEdits(
        proposedDoc,
        [
          {
            op: "put",
            node: { ...(proposedDoc.nodes["g-clipped"] as GroupNode), clipChildId: "clip-mask" },
          },
        ],
        (cid) => proposedDoc.attribution[cid],
      ),
    );

    const report = diffDocuments(baseDoc, proposedDoc);

    // 1. Accepting ONLY g-new-sym pulls in sym-new AND cred-sym (NOT cred-direct!)
    const resSym = resolveHunkSelection(report, [addNodeHunkId("g-new-sym")]);
    expect(resSym.resolvedIds).toEqual(
      expect.arrayContaining([
        addNodeHunkId("g-new-sym"),
        modifySymbolHunkId("sym-new"),
        modifyCreditHunkId("cred-sym"),
      ]),
    );
    expect(resSym.resolvedIds).not.toContain(modifyCreditHunkId("cred-direct"));
    const appSym = applySelectedHunks(baseDoc, proposedDoc, [addNodeHunkId("g-new-sym")]);
    expect(validateDoc(appSym.doc)).toBeTruthy();
    expect(appSym.doc.symbols?.["sym-new"]).toBeDefined();
    expect(appSym.doc.attribution["cred-sym"]).toBeDefined();
    expect(appSym.doc.attribution["cred-direct"]).toBeUndefined();

    // 2. Accepting ONLY clipped-content pulls in g-clipped AND clip-mask (preserving clipChildId!)
    const resClip = resolveHunkSelection(report, [addNodeHunkId("clipped-content")]);
    expect(resClip.resolvedIds).toEqual(
      expect.arrayContaining([
        addNodeHunkId("clipped-content"),
        addNodeHunkId("g-clipped"),
        addNodeHunkId("clip-mask"),
      ]),
    );
    const appClip = applySelectedHunks(baseDoc, proposedDoc, [addNodeHunkId("clipped-content")]);
    expect(validateDoc(appClip.doc)).toBeTruthy();
    expect((appClip.doc.nodes["g-clipped"] as GroupNode).clipChildId).toBe("clip-mask");

    // 3. Accepting ONLY remove sym-keep (while g-existing-sym survives) auto-excludes removing sym-keep
    const resProtectSym = resolveHunkSelection(report, [modifySymbolHunkId("sym-keep")]);
    expect(resProtectSym.autoExcludedIds).toEqual([modifySymbolHunkId("sym-keep")]);

    // 4. Accepting ONLY remove cred-base (while icon-base survives) auto-excludes removing cred-base
    const resProtectCred = resolveHunkSelection(report, [modifyCreditHunkId("cred-base")]);
    expect(resProtectCred.autoExcludedIds).toEqual([modifyCreditHunkId("cred-base")]);

    // 5. Accepting ONLY icon-direct pulls in cred-direct cleanly
    const appIcon = applySelectedHunks(baseDoc, proposedDoc, [addNodeHunkId("icon-direct")]);
    expect(validateDoc(appIcon.doc)).toBeTruthy();
    expect(appIcon.doc.nodes["icon-direct"]).toBeDefined();
    expect(appIcon.doc.attribution["cred-direct"]).toBeDefined();

    // 6. Removing a clipChildId node without modifying its parent group protects clipChildId (Rust diff.rs parity);
    //    accepting BOTH remove-node:clip-mask and modify-node:g-clipped removes it and clears clipChildId cleanly.
    const docAfterClipRemove = validateDoc(
      applyEdits(proposedDoc, [{ op: "remove", nodeId: "clip-mask" }], (cid) => proposedDoc.attribution[cid]),
    );
    const clipRemoveReport = diffDocuments(proposedDoc, docAfterClipRemove);
    const protectedClipRemove = applySelectedHunks(proposedDoc, docAfterClipRemove, [
      removeNodeHunkId("clip-mask"),
    ], { report: clipRemoveReport });
    expect(validateDoc(protectedClipRemove.doc)).toBeTruthy();
    expect(protectedClipRemove.resolution.autoExcludedIds).toContain(removeNodeHunkId("clip-mask"));
    expect(protectedClipRemove.doc.nodes["clip-mask"]).toBeDefined();
    expect((protectedClipRemove.doc.nodes["g-clipped"] as GroupNode).clipChildId).toBe("clip-mask");

    const fullClipRemove = applySelectedHunks(proposedDoc, docAfterClipRemove, [
      removeNodeHunkId("clip-mask"),
      modifyNodeHunkId("g-clipped"),
    ], { report: clipRemoveReport });
    expect(validateDoc(fullClipRemove.doc)).toBeTruthy();
    expect(fullClipRemove.doc.nodes["clip-mask"]).toBeUndefined();
    expect((fullClipRemove.doc.nodes["g-clipped"] as GroupNode).clipChildId).toBeUndefined();
  });

  it("gates provenance updates strictly on accepted panels and preserves pinnedResidues, clipChildId reparenting, and same_scope invariants", () => {
    // (a) P0-4: Rejected linked_panel MUST NOT overwrite baseDoc.provenance
    let baseProv = emptyDoc("doc-prov-gate");
    baseProv.provenance["lp1"] = {
      selector: { app: "pstash", file: "a.svg", kind: "plot", key: "lp1" },
      render: { preset: "nature-2col", widthMm: 30, heightMm: 20, dpi: 300, format: "svg" },
      history: [
        {
          sourceSha256: HASH_A,
          rawInputSha256s: [],
          reproScriptSha256: null,
          appVersion: "1.0.0",
          modality: "plot",
          audit: null,
          media: {
            mime: "image/svg+xml",
            sha256: HASH_B,
            bytes: 512,
            nativePx: null,
            umPerPx: null,
            embeddedBarVerified: false,
          },
        },
      ],
    };
    const lpNode: Extract<SceneNode, { type: "linked_panel" }> = {
      id: "lp1",
      name: "Panel A",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "lp1",
      widthMm: 30,
      heightMm: 20,
    };
    const helperBox = { ...makeShape(baseProv, [55, 10], "rect", 12, 10), id: "helper" };
    baseProv = addNodesToDoc(baseProv, [{ node: lpNode }, { node: helperBox }]);

    const propProv = structuredClone(baseProv);
    propProv.provenance["lp1"] = {
      ...propProv.provenance["lp1"],
      selector: { ...propProv.provenance["lp1"].selector, file: "b.svg" },
    };
    propProv.nodes["lp1"] = { ...lpNode, widthMm: 36 };
    propProv.nodes["helper"] = { ...helperBox, originMm: [62, 14] };

    // Accept ONLY helper move (reject lp1) -> lp1 provenance MUST remain "a.svg"!
    const provRes = applySelectedHunks(baseProv, propProv, [modifyNodeHunkId("helper")], {
      rejectedHunkIds: [modifyNodeHunkId("lp1")],
    });
    expect(validateDoc(provRes.doc)).toBeTruthy();
    expect(provRes.doc.provenance["lp1"].selector.file).toBe("a.svg");

    // (b) P1-2: Connector referencing a newly added pinnedResidues port pulls in protein ModifyNode;
    //           removing a pinned residue referenced by a surviving connector is forbidden.
    let baseProt = emptyDoc("doc-pinned-closure");
    const prot: SceneNode = {
      id: "prot1",
      name: "P53",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "parametric_protein",
      pdbOrCif: "ATOM      1  CA  ARG A   5       0.000   0.000   0.000  1.00 90.00           C\nEND",
      widthMm: 36,
      heightMm: 36,
      format: "pdb",
      pinnedResidues: ["A:ARG5"],
    };
    const lbl = { ...makeText(baseProt, [60, 20], "Mutation"), id: "lbl1" };
    baseProt = addNodesToDoc(baseProt, [{ node: prot }, { node: lbl }]);

    let propProt = structuredClone(baseProt);
    (propProt.nodes["prot1"] as Extract<SceneNode, { type: "parametric_protein" }>).pinnedResidues = [
      "A:ARG5",
      "A:HIS179",
    ];
    const connNew = {
      ...makeConnector(propProt, { nodeId: "prot1", port: "A:HIS179" }, { nodeId: "lbl1", port: "west" }),
      id: "c_res",
    };
    propProt = addNodesToDoc(propProt, [{ node: connNew }]);
    const repPin = diffDocuments(baseProt, propProt);
    const resPin = resolveHunkSelection(repPin, [addNodeHunkId("c_res")]);
    expect(resPin.resolvedIds).toEqual(
      expect.arrayContaining([addNodeHunkId("c_res"), modifyNodeHunkId("prot1")]),
    );

    // (c) P1-2: Reparenting clipChildId out of clipping group while group still clips to it is forbidden
    let baseClip = emptyDoc("doc-clip-reparent");
    const cmask = { ...makeShape(baseClip, [0, 0], "rect", 15, 15), id: "cmask" };
    const cbody = { ...makeShape(baseClip, [2, 2], "rect", 10, 10), id: "cbody" };
    const gclip: GroupNode = makeGroupNode("gclip", 10, 10, []);
    baseClip = addNodesToDoc(baseClip, [{ node: gclip }, { node: cmask, parentId: "gclip" }, { node: cbody, parentId: "gclip" }]);
    baseClip = validateDoc(
      applyEdits(
        baseClip,
        [{ op: "put", node: { ...(baseClip.nodes["gclip"] as GroupNode), clipChildId: "cmask" } }],
        () => undefined,
      ),
    );
    const propClip = structuredClone(baseClip);
    (propClip.nodes["gclip"] as GroupNode).children = ["cbody"];
    delete (propClip.nodes["gclip"] as GroupNode).clipChildId;
    propClip.layers[0].roots = ["gclip", "cmask"];
    const repClip = diffDocuments(baseClip, propClip);
    const resClipRep = resolveHunkSelection(repClip, [modifyNodeHunkId("cmask")]);
    expect(resClipRep.autoExcludedIds).toContain(modifyNodeHunkId("cmask"));

    // (d) P1-2: Same-scope coupling across connector & endpoints
    let baseScope = emptyDoc("doc-same-scope");
    const sa = { ...makeShape(baseScope, [10, 10], "rect", 12, 10), id: "sa" };
    const sb = { ...makeShape(baseScope, [45, 10], "rect", 12, 10), id: "sb" };
    const sc = { ...makeConnector(baseScope, { nodeId: "sa", port: "east" }, { nodeId: "sb", port: "west" }), id: "sc" };
    baseScope = addNodesToDoc(baseScope, [{ node: sa }, { node: sb }, { node: sc }]);

    const propScope = structuredClone(baseScope);
    propScope.nodes["g_wrap"] = makeGroupNode("g_wrap", 0, 0, ["sa", "sb", "sc"]);
    propScope.layers[0].roots = ["g_wrap"];
    const repScope = diffDocuments(baseScope, propScope);
    const resScope = resolveHunkSelection(repScope, [modifyNodeHunkId("sa")]);
    expect(resScope.resolvedIds).toEqual(
      expect.arrayContaining([
        modifyNodeHunkId("sa"),
        addNodeHunkId("g_wrap"),
        modifyNodeHunkId("sc"),
        modifyNodeHunkId("sb"),
      ]),
    );
    const resScopeRej = resolveHunkSelection(repScope, [modifyNodeHunkId("sa")], [modifyNodeHunkId("sb")]);
    expect(resScopeRej.resolvedIds).toEqual([]);
    expect(resScopeRej.autoExcludedIds).toContain(modifyNodeHunkId("sa"));
  });

  it("passes validateDoc on EVERY SINGLE ONE of the 2^8 = 256 partial hunk subsets", () => {
    const credA = makeCredit("cred-pow-a");
    let baseDoc = emptyDoc("doc-powerset");
    const b1 = { ...makeShape(baseDoc, [10, 10], "rect", 16, 12), id: "b1" };
    const b2 = { ...makeShape(baseDoc, [40, 10], "rect", 16, 12), id: "b2" };
    const bConn = {
      ...makeConnector(baseDoc, { nodeId: "b1", port: "E" }, { nodeId: "b2", port: "W" }),
      id: "b-conn",
    };
    baseDoc = addNodesToDoc(baseDoc, [{ node: b1 }, { node: b2 }, { node: bConn }]);
    baseDoc = validateDoc(applyEdits(baseDoc, [{ op: "motion", motion: makeMotion("b1", 3) }], () => undefined));

    // Proposed creates 8+ interdependent hunks
    let proposedDoc = validateDoc(
      applyEdits(
        baseDoc,
        [
          { op: "remove", nodeId: "b-conn" },
          { op: "remove", nodeId: "b2" },
          { op: "put", node: { ...b1, originMm: [20, 15] } },
          { op: "theme", theme: themeFor("cell-vibrant") },
          { op: "motion", motion: makeMotion("b1", 6) },
        ],
        () => undefined,
      ),
    );
    const gNew = makeGroupNode("g-new", 5, 45, []);
    const clipNew = { ...makeShape(proposedDoc, [0, 0], "rect", 20, 16), id: "clip-new" };
    const icNew = makeIconNode("ic-new", credA.id, 2, 2, 12);
    const cNew = {
      ...makeConnector(proposedDoc, { nodeId: "b1", port: "S" }, { nodeId: "ic-new", port: "N" }),
      id: "c-new",
    };
    proposedDoc = addNodesToDoc(
      proposedDoc,
      [
        { node: gNew },
        { node: clipNew, parentId: "g-new" },
        { node: icNew, parentId: "g-new" },
        { node: cNew },
      ],
      { [credA.id]: credA },
    );
    proposedDoc = validateDoc(
      applyEdits(
        proposedDoc,
        [{ op: "put", node: { ...(proposedDoc.nodes["g-new"] as GroupNode), clipChildId: "clip-new" } }],
        (cid) => proposedDoc.attribution[cid],
      ),
    );

    const report = diffDocuments(baseDoc, proposedDoc);
    // Pick 8 diverse hunks covering add/remove/modify/group/clip/icon/connector/palette
    const targetHunkIds = [
      addNodeHunkId("g-new"),
      addNodeHunkId("clip-new"),
      addNodeHunkId("ic-new"),
      addNodeHunkId("c-new"),
      removeNodeHunkId("b2"),
      removeNodeHunkId("b-conn"),
      modifyNodeHunkId("b1"),
      MODIFY_PALETTE_HUNK_ID,
    ];
    for (const hid of targetHunkIds) {
      expect(report.hunkById[hid]).toBeDefined();
    }

    let validatedSubsets = 0;
    const totalSubsets = 1 << targetHunkIds.length; // 256
    for (let mask = 0; mask < totalSubsets; mask++) {
      const subset: string[] = [];
      for (let bit = 0; bit < targetHunkIds.length; bit++) {
        if ((mask & (1 << bit)) !== 0) subset.push(targetHunkIds[bit]);
      }
      const res = applySelectedHunks(baseDoc, proposedDoc, subset, { report });
      expect(() => validateDoc(res.doc)).not.toThrow();
      validatedSubsets++;
    }
    expect(validatedSubsets).toBe(256);
  });

  it("computes Before/After ghost overlay vectors & ProposalBranch toggle workflow", () => {
    let baseDoc = emptyDoc("doc-overlay");
    const moved = { ...makeShape(baseDoc, [10, 10], "rect", 20, 10), id: "moved" };
    const restyled = { ...makeShape(baseDoc, [50, 10], "rect", 16, 10), id: "restyled" };
    const removed = { ...makeShape(baseDoc, [80, 10], "rect", 12, 12), id: "removed" };
    baseDoc = addNodesToDoc(baseDoc, [{ node: moved }, { node: restyled }, { node: removed }]);

    let proposedDoc = validateDoc(
      applyEdits(
        baseDoc,
        [
          { op: "remove", nodeId: "removed" },
          { op: "put", node: { ...moved, originMm: [22, 26] } }, // dx=+12, dy=+16 -> dist=20
          { op: "put", node: { ...restyled, fill: "slot3" } }, // dx=0, dy=0
        ],
        () => undefined,
      ),
    );
    const added = { ...makeShape(proposedDoc, [10, 50], "ellipse", 14, 14), id: "added" };
    proposedDoc = addNodesToDoc(proposedDoc, [{ node: added }]);

    const branch = createProposalBranch(baseDoc, proposedDoc, { id: "br-1", label: "Shift layout" });
    const items = buildGhostOverlayItems(baseDoc, proposedDoc, branch.report, branch.acceptedHunkIds);

    const addedItem = items.find((i) => i.nodeId === "added");
    expect(addedItem?.kind).toBe("added");
    expect(addedItem?.style.strokeHex).toBe("#10B981");
    expect(addedItem?.style.dashed).toBe(false);

    const removedItem = items.find((i) => i.nodeId === "removed");
    expect(removedItem?.kind).toBe("removed");
    expect(removedItem?.style.strokeHex).toBe("#EF4444");
    expect(removedItem?.style.dashed).toBe(true);

    const displacedItem = items.find((i) => i.nodeId === "moved");
    expect(displacedItem?.kind).toBe("displaced");
    if (displacedItem?.kind === "displaced") {
      expect(displacedItem.baseCenterMm).toEqual([20, 15]);
      expect(displacedItem.proposedCenterMm).toEqual([32, 31]);
      expect(displacedItem.displacementMm).toEqual({ dx: 12, dy: 16, distanceMm: 20 });
    }

    const modifiedItem = items.find((i) => i.nodeId === "restyled");
    expect(modifiedItem?.kind).toBe("modified");
    if (modifiedItem?.kind === "modified") {
      expect(modifiedItem.displacementMm.distanceMm).toBe(0);
    }

    // Toggle off "added" on the ProposalBranch and commit
    const toggled = toggleBranchHunk(branch, addNodeHunkId("added"), false);
    expect(toggled.acceptedHunkIds).not.toContain(addNodeHunkId("added"));
    const committed = commitProposalBranch(toggled);
    expect(validateDoc(committed.doc)).toBeTruthy();
    expect(committed.doc.nodes["added"]).toBeUndefined();
    expect(committed.doc.nodes["moved"]).toBeDefined();
    expect(committed.doc.nodes["removed"]).toBeUndefined();
  });
});

describe("spatialScope: Lasso-to-Prompt, ScopedRunPolicy enforcement, and CanvasCommentPin", () => {
  it("evaluates exact point-in-polygon and polygon-vs-AABB intersection including concave notches and edge crossings", () => {
    // Concave L-shaped polygon:
    // (0,0) -> (60,0) -> (60,20) -> (20,20) -> (20,60) -> (0,60)
    const lPoly: PointMm[] = [
      { x: 0, y: 0 },
      { x: 60, y: 0 },
      { x: 60, y: 20 },
      { x: 20, y: 20 },
      { x: 20, y: 60 },
      { x: 0, y: 60 },
    ];

    expect(pointInPolygon({ x: 10, y: 10 }, lPoly)).toBe(true);
    expect(pointInPolygon({ x: 10, y: 50 }, lPoly)).toBe(true);
    expect(pointInPolygon({ x: 50, y: 10 }, lPoly)).toBe(true);
    expect(pointInPolygon({ x: 0, y: 30 }, lPoly)).toBe(true); // on boundary edge
    expect(pointInPolygon({ x: 40, y: 40 }, lPoly)).toBe(false); // inside concave notch!

    // Box wholly inside the concave notch (inside polygon AABB [0..60, 0..60], but outside polygon!)
    expect(polygonIntersectsBox(lPoly, { x: 30, y: 30, w: 20, h: 20 })).toBe(false);
    // Box inside upper arm
    expect(polygonIntersectsBox(lPoly, { x: 35, y: 5, w: 10, h: 10 })).toBe(true);

    // Edge-crossing case: tall skinny bar passing through diamond with NO corners inside diamond
    // and NO diamond vertex inside bar
    const diamond: PointMm[] = [
      { x: 20, y: 10 },
      { x: 30, y: 20 },
      { x: 20, y: 30 },
      { x: 10, y: 20 },
    ];
    const crossingBar = { x: 18, y: 0, w: 4, h: 40 }; // vertices at x=18,22 y=0,40; diamond vertices at (20,10) inside bar!
    expect(polygonIntersectsBox(diamond, crossingBar)).toBe(true);

    // Pure edge-crossing without any vertex inside either shape:
    // Horizontal thin ribbon y in [19, 21], x in [0, 40] crossing rotated rectangle/triangle
    const narrowTriangle: PointMm[] = [
      { x: 20, y: 0 },
      { x: 24, y: 40 },
      { x: 16, y: 40 },
    ];
    const horizontalBar = { x: 0, y: 19, w: 40, h: 2 };
    // None of triangle's vertices (y=0 or y=40) are in bar (y in [19,21]),
    // and none of bar's corners (x=0 or x=40) are in triangle (x in [16,24])!
    // Only edge-edge crossing catches this!
    expect(polygonIntersectsBox(narrowTriangle, horizontalBar)).toBe(true);
  });

  it("partitions editable vs locked nodes with freeform polygon lasso and builds deterministic prompt envelopes", () => {
    let doc = emptyDoc("doc-lasso");
    const inArm = { ...makeShape(doc, [5, 5], "rect", 10, 10), id: "receptor-a", name: "PD-1 Receptor" };
    const inNotch = { ...makeShape(doc, [35, 35], "rect", 12, 12), id: "mito-outside", name: "Mitochondria" };
    const canvasLocked = {
      ...makeShape(doc, [5, 40], "rect", 10, 10),
      id: "locked-bg",
      name: "Locked Frame",
      locked: true,
    };
    const labelIn = { ...makeText(doc, [30, 8], "Synapse"), id: "label-synapse", name: "Synapse Label" };
    doc = addNodesToDoc(doc, [
      { node: inArm },
      { node: inNotch },
      { node: canvasLocked },
      { node: labelIn },
    ]);

    const polygonRegion: LassoRegion = {
      kind: "polygon",
      label: "Immunological Synapse",
      points: [
        { x: 0, y: 0 },
        { x: 60, y: 0 },
        { x: 60, y: 20 },
        { x: 20, y: 20 },
        { x: 20, y: 60 },
        { x: 0, y: 60 },
      ],
    };

    const policy = buildScopedRunPolicy(doc, polygonRegion);
    expect(policy.editableNodeIds).toEqual(["label-synapse", "receptor-a"]);
    expect(policy.lockedNodeIds).toEqual(["locked-bg", "mito-outside"]);

    const env1 = buildSpatialPromptEnvelope(doc, polygonRegion, "Add granzyme B vesicles");
    const env2 = buildSpatialPromptEnvelope(doc, polygonRegion, "Add granzyme B vesicles");
    expect(env1.promptText).toBe(env2.promptText); // strictly deterministic
    expect(env1.promptText).toContain("Immunological Synapse");
    expect(env1.promptText).toContain("receptor-a");
    expect(env1.promptText).toContain("label-synapse");
    expect(env1.promptText).toContain("mito-outside");
    expect(env1.promptText).toContain("Add granzyme B vesicles");
  });

  it("enforces ScopedRunPolicy: rejects out-of-scope mutations while permitting in-scope icons + shared attribution ledger", () => {
    const credAllowed = makeCredit("cred-granzyme");
    const credOutside = makeCredit("cred-rogue");

    let baseDoc = emptyDoc("doc-enforce");
    const inNode = { ...makeShape(baseDoc, [10, 10], "rect", 15, 10), id: "in-node" };
    const outNode = { ...makeShape(baseDoc, [100, 80], "rect", 20, 14), id: "out-node" };
    const outDelete = { ...makeShape(baseDoc, [120, 10], "rect", 12, 12), id: "out-delete" };
    baseDoc = addNodesToDoc(baseDoc, [{ node: inNode }, { node: outNode }, { node: outDelete }]);

    const lasso: LassoRegion = {
      kind: "rect",
      rect: { x: 0, y: 0, w: 50, h: 45 },
      label: "Panel A",
    };
    const policy = buildScopedRunPolicy(baseDoc, lasso);
    expect(policy.editableNodeIds).toEqual(["in-node"]);
    expect(policy.lockedNodeIds).toEqual(["out-delete", "out-node"]);

    // Case 1: Clean in-scope proposal (modifies in-node + adds icon inside lasso with new credit)
    const iconIn = makeIconNode("icon-in", credAllowed.id, 30, 12, 12);
    let cleanProposed = validateDoc(
      applyEdits(
        baseDoc,
        [{ op: "put", node: { ...inNode, fill: "slot2" } }, ...insertEdits(baseDoc, iconIn)],
        (cid) => (cid === credAllowed.id ? credAllowed : undefined),
      ),
    );
    const cleanRes = enforceScopedRunPolicy(baseDoc, cleanProposed, policy);
    expect(cleanRes.clean).toBe(true);
    expect(cleanRes.violations).toEqual([]);
    expect(validateDoc(cleanRes.doc)).toBeTruthy();
    expect((cleanRes.doc.nodes["in-node"] as typeof inNode).fill).toBe("slot2");
    expect(cleanRes.doc.nodes["icon-in"]).toBeDefined();
    expect(cleanRes.doc.attribution[credAllowed.id]).toBeDefined();

    // Case 2: Rogue proposal mutates out-node, deletes out-delete, adds rogue icon outside lasso,
    //         AND changes artboard + palette + motion (while also doing legitimate in-scope edits!)
    const iconRogue = makeIconNode("icon-rogue", credOutside.id, 140, 90, 14);
    let rogueProposed = validateDoc(
      applyEdits(
        cleanProposed,
        [
          ...insertEdits(cleanProposed, iconRogue),
          { op: "put", node: { ...outNode, originMm: [110, 90] } },
          { op: "remove", nodeId: "out-delete" },
          { op: "layout", preset: "science-2col", artboard: artboardFor("science-2col", 160) },
          { op: "theme", theme: themeFor("dark-presentation") },
          { op: "motion", motion: makeMotion("in-node", 4) },
        ],
        (cid) => (cid === credOutside.id ? credOutside : cleanProposed.attribution[cid]),
      ),
    );

    const enforced = enforceScopedRunPolicy(baseDoc, rogueProposed, policy);
    expect(enforced.clean).toBe(false);
    expect(enforced.violations.map((v) => v.kind)).toEqual(
      expect.arrayContaining([
        "locked_node_modified",
        "locked_node_removed",
        "out_of_scope_addition",
        "unauthorized_artboard_change",
        "unauthorized_palette_change",
        "unauthorized_motion_change",
      ]),
    );
    expect(enforced.rejectedHunkIds).toEqual(
      expect.arrayContaining([
        modifyNodeHunkId("out-node"),
        removeNodeHunkId("out-delete"),
        addNodeHunkId("icon-rogue"),
        MODIFY_ARTBOARD_HUNK_ID,
        MODIFY_PALETTE_HUNK_ID,
        MODIFY_MOTION_HUNK_ID,
      ]),
    );
    expect(validateDoc(enforced.doc)).toBeTruthy();
    // Legitimate in-scope edits + required credit survived!
    expect((enforced.doc.nodes["in-node"] as typeof inNode).fill).toBe("slot2");
    expect(enforced.doc.nodes["icon-in"]).toBeDefined();
    expect(enforced.doc.attribution[credAllowed.id]).toBeDefined();
    // Locked nodes & global doc state remained untouched!
    expect(encodeCanonical(enforced.doc.nodes["out-node"])).toBe(encodeCanonical(baseDoc.nodes["out-node"]));
    expect(encodeCanonical(enforced.doc.nodes["out-delete"])).toBe(encodeCanonical(baseDoc.nodes["out-delete"]));
    expect(enforced.doc.nodes["icon-rogue"]).toBeUndefined();
    expect(enforced.doc.attribution[credOutside.id]).toBeUndefined();
    expect(enforced.doc.journalPreset).toBe(baseDoc.journalPreset);
    expect(enforced.doc.theme.paletteId).toBe(baseDoc.theme.paletteId);
    expect(enforced.doc.motion).toBeUndefined();
  });

  it("models CanvasCommentPin for @copilot & Reviewer #2 and converts pins to scoped prompt envelopes", () => {
    expect(detectCopilotMention("@copilot increase font size to 7pt")).toBe(true);
    expect(detectCopilotMention("Please ask @CoPiLoT to align arrows")).toBe(true);
    expect(detectCopilotMention("contact user@copilot.org for info")).toBe(false);
    expect(detectCopilotMention("Regular peer comment")).toBe(false);

    let doc = emptyDoc("doc-pins");
    const target = { ...makeShape(doc, [20, 25], "rect", 18, 12), id: "panel-a-box" };
    const farAway = { ...makeShape(doc, [130, 90], "rect", 15, 10), id: "panel-b-box" };
    doc = addNodesToDoc(doc, [{ node: target }, { node: farAway }]);

    const pin1 = createCommentPin({
      id: "pin-1",
      xMm: 29.1234,
      yMm: 31.0,
      nodeId: "panel-a-box",
      text: "@copilot fix text contrast and spacing here",
      author: "researcher",
    });
    const pin2 = createCommentPin({
      id: "pin-2",
      xMm: 135,
      yMm: 95,
      nodeId: "panel-b-box",
      text: "FIG-002: Font size below 5pt minimum",
      author: "reviewer2",
      ruleCode: "FIG-002",
    });

    expect(pin1.xMm).toBe(29.123);
    expect(pin1.mentionsCopilot).toBe(true);
    expect(pin1.resolved).toBe(false);
    expect(pin2.mentionsCopilot).toBe(false);
    expect(pin2.ruleCode).toBe("FIG-002");

    const resolvedPin1 = setCommentPinResolved(pin1, true);
    expect(resolvedPin1.resolved).toBe(true);
    expect(pin1.resolved).toBe(false); // immutable

    const region: LassoRegion = { kind: "rect", rect: { x: 0, y: 0, w: 60, h: 60 } };
    expect(commentPinsInRegion([pin1, pin2], region).map((p) => p.id)).toEqual(["pin-1"]);

    const anchoredLasso = createLassoFromCommentPin(doc, pin1, 8);
    expect(anchoredLasso.rect).toEqual({ x: 12, y: 17, w: 34, h: 28 });

    const env = buildCommentPinPromptEnvelope(doc, pin1, 8);
    expect(env.policy.editableNodeIds).toEqual(["panel-a-box"]);
    expect(env.policy.lockedNodeIds).toEqual(["panel-b-box"]);
    expect(env.promptText).toContain("@copilot fix text contrast");
    expect(env.promptText).toContain("panel-a-box");

    const freePin = createCommentPin({
      id: "pin-free",
      xMm: 100,
      yMm: 50,
      text: "@copilot add scale bar",
      author: "user",
    });
    const freeLasso = createLassoFromCommentPin(doc, freePin, 12);
    expect(freeLasso.rect).toEqual({ x: 88, y: 38, w: 24, h: 24 });
  });

  it("P1-1: locks ancestor GroupNode with >= 1 locked descendant, blocks AddNode into locked group/layer, guards stale IDs, and enforces locked-node invariants", () => {
    let baseDoc = emptyDoc("doc-p1-scope");
    const childIn = { ...makeShape(baseDoc, [5, 5], "rect", 10, 10), id: "child-in" };
    const childOut = { ...makeShape(baseDoc, [95, 5], "rect", 10, 10), id: "child-out" };
    const grp = makeGroupNode("grp-mixed", 0, 0, []);
    baseDoc = addNodesToDoc(baseDoc, [
      { node: grp },
      { node: childIn, parentId: "grp-mixed" },
      { node: childOut, parentId: "grp-mixed" },
    ]);
    baseDoc.layers.push({ id: "layer-locked", name: "Locked Layer", visible: true, locked: true, roots: [] });

    const region: LassoRegion = { kind: "rect", rect: { x: 0, y: 0, w: 30, h: 30 }, label: "Left Only" };
    const policy = buildScopedRunPolicy(baseDoc, region);
    // grp-mixed contains locked descendant child-out -> grp-mixed MUST be locked!
    expect(policy.editableNodeIds).toEqual(["child-in"]);
    expect(policy.lockedNodeIds).toEqual(["child-out", "grp-mixed"]);

    // Missing/stale node ID in policy does not crash buildSpatialPromptEnvelope
    const stalePolicy = { ...policy, editableNodeIds: ["child-in", "deleted-ghost-id"] };
    expect(() => buildSpatialPromptEnvelope(baseDoc, region, "Refine", stalePolicy)).not.toThrow();

    // Rogue proposal tries to: (1) shift grp-mixed (which would move locked child-out),
    // (2) add a node inside locked grp-mixed, and (3) add a node into locked layer-locked!
    const rogue = structuredClone(baseDoc);
    (rogue.nodes["grp-mixed"] as GroupNode).originMm = [12, 0];
    (rogue.nodes["grp-mixed"] as GroupNode).opacity = 0.5;
    const rogueInGrp = { ...makeShape(rogue, [8, 8], "rect", 6, 6), id: "rogue-in-grp" };
    rogue.nodes["rogue-in-grp"] = rogueInGrp;
    (rogue.nodes["grp-mixed"] as GroupNode).children.push("rogue-in-grp");
    const rogueInLayer = { ...makeShape(rogue, [8, 8], "rect", 6, 6), id: "rogue-in-layer" };
    rogue.nodes["rogue-in-layer"] = rogueInLayer;
    rogue.layers[1].roots.push("rogue-in-layer");
    // Legitimate in-scope edit on child-in
    rogue.nodes["child-in"] = { ...childIn, fill: "slot4" };

    const enforced = enforceScopedRunPolicy(baseDoc, rogue, policy);
    expect(enforced.clean).toBe(false);
    expect(enforced.doc.nodes["rogue-in-grp"]).toBeUndefined();
    expect(enforced.doc.nodes["rogue-in-layer"]).toBeUndefined();
    expect((enforced.doc.nodes["grp-mixed"] as GroupNode).originMm).toEqual([0, 0]);
    expect((enforced.doc.nodes["grp-mixed"] as GroupNode).opacity).toBe(1);
    expect((enforced.doc.nodes["child-in"] as typeof childIn).fill).toBe("slot4");
    expect(encodeCanonical(enforced.doc.nodes["child-out"])).toBe(encodeCanonical(baseDoc.nodes["child-out"]));
  });
});
