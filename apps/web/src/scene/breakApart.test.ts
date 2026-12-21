import { describe, expect, it, vi } from "vitest";
import {
  breakApartSelection,
  canBreakApart,
  canEmbedSelection,
  combineSubpathsToCompoundAnchors,
  describeBreakApart,
  embedLinkedPanels,
  extractCompoundSubpaths,
  isEmbeddedLinkedPanel,
  isProtectedVerbatimIcon,
  lowerDnaToSvg,
  lowerLabwareToSvg,
  lowerMembraneToSvg,
  lowerPlateToSvg,
  type BreakApartResolvers,
} from "./breakApart";
import { emptyDoc, makeDna, makeLabware, makeMembrane, makePanel, makePlate, makeShape, makeVectorPath } from "./factory";
import { parentMap, worldBounds } from "./geometry";
import { DocStore } from "./store";
import type {
  Credit,
  FigSmithDocV1,
  GroupNode,
  IconNode,
  Id,
  LinkedPanelNode,
  SceneNode,
  Source,
  VectorPathNode,
} from "./types";
import { validateDoc } from "./validate";

const SHA_A = "a".repeat(64);
const SHA_B = "b".repeat(64);
const SHA_C = "c".repeat(64);

function makeCredit(overrides: Partial<Credit> & { id: Id }): Credit {
  return {
    title: "Test Bio Icon",
    source: "BioIcons",
    source_url: "https://bioicons.com/test",
    author: "Servier Medical Art",
    spdx: "CC-BY-4.0",
    zero_attribution_eligible: false,
    normalization_tier: "HarmonizeFull",
    sha256_raw: SHA_A,
    sha256_norm: SHA_B,
    sha256_verbatim: SHA_C,
    modifications_history: [],
    tags: ["cell", "organelle"],
    viewBox: [100, 100],
    ports: [
      { name: "N", x: 50, y: 0 },
      { name: "E", x: 100, y: 50 },
      { name: "S", x: 50, y: 100 },
      { name: "W", x: 0, y: 50 },
    ],
    notice: "Servier Medical Art (CC-BY-4.0)",
    ...overrides,
  };
}

function addNodeToRoot(doc: FigSmithDocV1, node: SceneNode, layerIdx = 0): void {
  doc.nodes[node.id] = node;
  doc.layers[layerIdx].roots.push(node.id);
}

function assertNoNaNs(value: unknown, path = "$"): void {
  if (typeof value === "number") {
    expect(Number.isFinite(value), `Non-finite number at ${path}: ${value}`).toBe(true);
    expect(Object.is(value, -0), `Negative zero at ${path}`).toBe(false);
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((v, i) => assertNoNaNs(v, `${path}[${i}]`));
    return;
  }
  if (value && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) {
      assertNoNaNs(v, `${path}.${k}`);
    }
  }
}

const SAMPLE_ICON_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <rect id="outer" x="10" y="20" width="80" height="60" rx="6" fill="#4B93B2" stroke="#1E293B" stroke-width="2" data-bio-token="--bio-fill-primary"/>
  <circle id="nucleus" cx="50" cy="50" r="18" fill="#E07A5F" stroke="#1E293B" stroke-width="1.5"/>
  <path id="curve" d="M 20 50 C 35 30 65 70 80 50" fill="none" stroke="#1E293B" stroke-width="2"/>
</svg>`;

const SAMPLE_LINKED_PLOT_SVG = `<svg xmlns="http://www.w3.org/2000/svg" width="80mm" height="50mm" viewBox="0 0 80 50">
  <rect x="0" y="0" width="80" height="50" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="0.5"/>
  <path d="M 10 40 L 30 25 L 55 18 L 72 8" fill="none" stroke="#2563EB" stroke-width="1.2"/>
  <circle cx="30" cy="25" r="2.5" fill="#2563EB"/>
  <text x="40" y="47" font-size="3.2" text-anchor="middle" fill="#0F172A">Time (min)</text>
</svg>`;

function makeLinkedPanelDoc(opts: {
  app?: Source["selector"]["app"];
  mime?: "image/png" | "image/svg+xml";
  withScaleBar?: boolean;
} = {}): { doc: FigSmithDocV1; panel: LinkedPanelNode } {
  const doc = emptyDoc("test-linked", "nature-2col", 120, "Linked Figure");
  const panel: LinkedPanelNode = {
    id: "linked-1",
    name: "FlowCyto Gate A",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [15, 22],
    rotationDeg: 0,
    scale: 1,
    type: "linked_panel",
    sourceId: "linked-1",
    widthMm: 60,
    heightMm: 40,
  };
  const mime = opts.mime ?? "image/png";
  const src: Source = {
    selector: {
      app: opts.app ?? "flowcyto",
      file: mime === "image/svg+xml" ? "dose_curve.svg" : "gate_a.png",
      kind: mime === "image/svg+xml" ? "plot" : "gate",
      key: "linked-1",
    },
    render: {
      preset: "nature-2col",
      widthMm: 60,
      heightMm: 40,
      dpi: 300,
      format: mime === "image/svg+xml" ? "svg" : "png",
    },
    history: [
      {
        sourceSha256: SHA_A,
        rawInputSha256s: [],
        reproScriptSha256: null,
        appVersion: "flowcyto-2.1.0",
        modality: mime === "image/svg+xml" ? "plot" : "fluorescence",
        audit: null,
        media: {
          mime,
          sha256: SHA_A,
          bytes: 12345,
          nativePx: mime === "image/svg+xml" ? null : [1200, 800],
          umPerPx: mime === "image/svg+xml" ? null : 0.25,
          embeddedBarVerified: false,
        },
      },
    ],
  };

  addNodeToRoot(doc, makeShape(doc, [2, 2], "rect", 10, 10));
  addNodeToRoot(doc, panel);
  addNodeToRoot(doc, makeShape(doc, [85, 2], "rect", 10, 10));
  doc.provenance[panel.sourceId] = src;

  if (opts.withScaleBar) {
    addNodeToRoot(doc, {
      id: "sb-1",
      name: "Scale Bar",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      type: "scale_bar",
      panelId: panel.id,
      lengthUm: 50,
      unit: "µm",
      corner: "br",
      insetMm: [2, 2],
      ink: "#FFFFFF",
      strokePt: 2,
      fontPt: 7,
    });
  }

  validateDoc(doc);
  return { doc, panel };
}

describe("breakApart & embed engine", () => {
  describe("Icon SVG break apart", () => {
    it("breaks apart an icon into exact-position editable vectors, preserving creditIds, z-order, and 0 NaNs", async () => {
      const doc = emptyDoc("test-icon", "nature-2col", 120, "Icon Test");
      const credit = makeCredit({ id: "bio-cell-1", viewBox: [100, 100] });
      doc.attribution[credit.id] = credit;

      const before = makeShape(doc, [5, 5], "rect", 10, 10);
      const icon: IconNode = {
        id: "icon-1",
        name: "Mitochondrion",
        visible: true,
        locked: false,
        opacity: 0.9,
        creditIds: [credit.id],
        originMm: [25, 30],
        rotationDeg: 0,
        scale: 1,
        type: "icon",
        iconId: credit.id,
        widthMm: 40, // height = 40mm (viewBox 100x100)
        style: "original",
        overrides: {},
      };
      const after = makeShape(doc, [80, 5], "ellipse", 12, 12);

      addNodeToRoot(doc, before);
      addNodeToRoot(doc, icon);
      addNodeToRoot(doc, after);
      validateDoc(doc);

      const cap = describeBreakApart(doc, [icon.id]);
      expect(cap.canBreakApart).toBe(true);
      expect(cap.kind).toBe("icon");
      expect(cap.label).toBe("Break Apart Icon into Editable Vectors");
      expect(cap.disabledReason).toBeNull();

      const resolvers: BreakApartResolvers = {
        resolveIconSvg: async (id) => (id === credit.id ? SAMPLE_ICON_SVG : null),
      };

      const res = await breakApartSelection(doc, [icon.id], resolvers);
      expect(res.warnings).toEqual([]);
      expect(res.removedIds).toEqual([icon.id]);
      expect(res.createdIds).toHaveLength(1); // default wraps in a selectable GroupNode
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);

      // Z-order preserved strictly between `before` and `after`
      const groupId = res.createdIds[0];
      expect(res.nextDoc.layers[0].roots).toEqual([before.id, groupId, after.id]);

      const grp = res.nextDoc.nodes[groupId] as GroupNode;
      expect(grp.type).toBe("group");
      expect(grp.originMm).toEqual([25, 30]);
      expect(grp.opacity).toBe(0.9);
      expect(grp.creditIds).toEqual([credit.id]);
      expect(grp.children.length).toBe(3);

      // Every expanded child inherits `creditIds` and attribution ledger stays intact
      for (const cid of grp.children) {
        expect(res.nextDoc.nodes[cid].creditIds).toEqual([credit.id]);
      }
      expect(res.nextDoc.attribution[credit.id]).toBeDefined();

      // Exact mm world bounds check: rect in viewBox [10..90, 20..80] scaled to 40x40 at origin (25,30)
      // => world [25 + 4 .. 25 + 36, 30 + 8 .. 30 + 32] = { x: 29, y: 38, w: 32, h: 24 }
      const wb = worldBounds(res.nextDoc, groupId)!;
      expect(wb.x).toBeCloseTo(29, 2);
      expect(wb.y).toBeCloseTo(38, 2);
      expect(wb.w).toBeCloseTo(32, 2);
      expect(wb.h).toBeCloseTo(24, 2);

      // Second click (break apart the wrapper group) ungroups directly to sibling nodes at identical world bounds
      const res2 = await breakApartSelection(res.nextDoc, [groupId], resolvers);
      validateDoc(res2.nextDoc);
      assertNoNaNs(res2.nextDoc);
      expect(res2.createdIds).toHaveLength(3);
      expect(res2.nextDoc.layers[0].roots).toEqual([before.id, ...res2.createdIds, after.id]);
      const rectChild = res2.nextDoc.nodes[res2.createdIds[0]];
      const wbRect = worldBounds(res2.nextDoc, rectChild.id)!;
      expect(wbRect.x).toBeCloseTo(29, 2);
      expect(wbRect.y).toBeCloseTo(38, 2);
      expect(wbRect.w).toBeCloseTo(32, 2);
      expect(wbRect.h).toBeCloseTo(24, 2);
    });

    it("supports flattened icon break apart with rotation, scale, flipX, studio recolor, and panel membership", async () => {
      const doc = emptyDoc("test-icon-flat", "nature-2col", 120, "Icon Flatten");
      const credit = makeCredit({ id: "bio-cell-2", viewBox: [100, 100] });
      doc.attribution[credit.id] = credit;

      const panel = makePanel(doc, [10, 10], 80, 60, "A");
      const icon: IconNode = {
        id: "icon-rot",
        name: "Rotated Cell",
        visible: true,
        locked: false,
        opacity: 1,
        creditIds: [credit.id],
        originMm: [20, 15],
        rotationDeg: 30,
        scale: 1.5,
        flipX: true,
        type: "icon",
        iconId: credit.id,
        widthMm: 20,
        style: "studio",
        overrides: { slot1: "#D946EF" },
      };
      panel.children.push(icon.id);
      doc.nodes[panel.id] = panel;
      doc.nodes[icon.id] = icon;
      doc.layers[0].roots.push(panel.id);
      validateDoc(doc);

      const res = await breakApartSelection(
        doc,
        [icon.id],
        { resolveIconSvg: () => SAMPLE_ICON_SVG },
        { flatten: true },
      );

      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.createdIds).toHaveLength(3);

      // Still inside panel A
      const updatedPanel = res.nextDoc.nodes[panel.id] as GroupNode;
      expect(updatedPanel.children).toEqual(res.createdIds);
      const pm = parentMap(res.nextDoc);
      for (const cid of res.createdIds) {
        expect(pm.get(cid)?.parent).toBe(panel.id);
        expect(res.nextDoc.nodes[cid].creditIds).toEqual([credit.id]);
      }

      // Studio recolor override (#D946EF) was applied to the primary token rect before decomposition
      const firstPiece = res.nextDoc.nodes[res.createdIds[0]] as VectorPathNode;
      expect(firstPiece.fill).toBe("#D946EF");
    });

    it("blocks locked nodes, locked layers, and protected verbatim icons, while allowing Imported Vector SVG", async () => {
      const doc = emptyDoc("test-guards", "nature-2col", 120, "Guards");
      const verbatimCredit = makeCredit({
        id: "verbatim-1",
        source: "BioIcons",
        normalization_tier: "PreserveVerbatimSanitized",
      });
      const importedCredit = makeCredit({
        id: "imported-1",
        source: "Imported Vector SVG",
        normalization_tier: "PreserveVerbatimSanitized",
      });
      const okCredit = makeCredit({ id: "ok-1", normalization_tier: "HarmonizeFull" });
      doc.attribution[verbatimCredit.id] = verbatimCredit;
      doc.attribution[importedCredit.id] = importedCredit;
      doc.attribution[okCredit.id] = okCredit;

      const verbatimIcon: IconNode = {
        id: "icon-verbatim",
        name: "Verbatim Organelle",
        visible: true,
        locked: false,
        opacity: 1,
        creditIds: [verbatimCredit.id],
        originMm: [10, 10],
        rotationDeg: 0,
        scale: 1,
        type: "icon",
        iconId: verbatimCredit.id,
        widthMm: 20,
        style: "original",
        overrides: {},
      };
      const importedIcon: IconNode = {
        ...verbatimIcon,
        id: "icon-imported",
        name: "Imported SVG",
        creditIds: [importedCredit.id],
        iconId: importedCredit.id,
      };
      const lockedIcon: IconNode = {
        ...verbatimIcon,
        id: "icon-locked",
        name: "Locked Icon",
        locked: true,
        creditIds: [okCredit.id],
        iconId: okCredit.id,
      };

      addNodeToRoot(doc, verbatimIcon);
      addNodeToRoot(doc, importedIcon);
      addNodeToRoot(doc, lockedIcon);
      validateDoc(doc);

      expect(isProtectedVerbatimIcon(doc, verbatimIcon)).toBe(true);
      expect(isProtectedVerbatimIcon(doc, importedIcon)).toBe(false);

      const vCap = describeBreakApart(doc, [verbatimIcon.id]);
      expect(vCap.canBreakApart).toBe(false);
      expect(vCap.disabledReason).toMatch(/verbatim/i);

      const lCap = describeBreakApart(doc, [lockedIcon.id]);
      expect(lCap.canBreakApart).toBe(false);
      expect(lCap.disabledReason).toMatch(/locked/i);

      expect(canBreakApart(doc, [importedIcon.id])).toBe(true);

      // Attempting breakApart on verbatim + locked leaves doc unchanged with clear warnings
      const blockedRes = await breakApartSelection(doc, [verbatimIcon.id, lockedIcon.id], {
        resolveIconSvg: () => SAMPLE_ICON_SVG,
      });
      expect(blockedRes.createdIds).toEqual([]);
      expect(blockedRes.nextDoc).toBe(doc);
      expect(blockedRes.warnings).toHaveLength(2);

      // Imported Vector SVG decomposes cleanly
      const okRes = await breakApartSelection(doc, [importedIcon.id], {
        resolveIconSvg: () => SAMPLE_ICON_SVG,
      });
      expect(okRes.createdIds).toHaveLength(1);
      validateDoc(okRes.nextDoc);
    });
  });

  describe("Biological primitives break apart (Membrane, B-DNA, Microplate, Labware)", () => {
    it("expands a Parametric Membrane into movable phospholipid heads/tails so 3 heads can be deleted for a channel", async () => {
      const doc = emptyDoc("test-mem", "nature-2col", 120, "Membrane");
      const mem = makeMembrane(doc, [20, 40], 40, 4);
      addNodeToRoot(doc, mem);
      validateDoc(doc);

      const cap = describeBreakApart(doc, [mem.id]);
      expect(cap.canBreakApart).toBe(true);
      expect(cap.kind).toBe("primitive");
      expect(cap.label).toBe("Expand Biological Primitive into Editable Paths");

      const svg = lowerMembraneToSvg(mem, doc.theme);
      expect(svg).toContain("<svg");
      expect(svg).toContain("<path");

      const res = await breakApartSelection(doc, [mem.id], {}, { flatten: true });
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.removedIds).toEqual([mem.id]);

      const heads = res.createdIds
        .map((id) => res.nextDoc.nodes[id])
        .filter((n) => n.name.startsWith("Phospholipid Head"));
      const tails = res.createdIds
        .map((id) => res.nextDoc.nodes[id])
        .filter((n) => n.name.startsWith("Acyl Tail"));

      expect(heads.length).toBeGreaterThan(20);
      expect(tails.length).toBeGreaterThan(40);
      expect(heads[0].type).toBe("shape");

      // Delete 3 phospholipid heads to open a membrane channel and verify document stays valid
      const toDelete = new Set(heads.slice(5, 8).map((h) => h.id));
      const channelDoc: FigSmithDocV1 = {
        ...res.nextDoc,
        nodes: Object.fromEntries(Object.entries(res.nextDoc.nodes).filter(([k]) => !toDelete.has(k))),
        layers: res.nextDoc.layers.map((l) => ({ ...l, roots: l.roots.filter((r) => !toDelete.has(r)) })),
      };
      validateDoc(channelDoc);
      expect(Object.keys(channelDoc.nodes).length).toBe(Object.keys(res.nextDoc.nodes).length - 3);
    });

    it("expands Parametric B-DNA into independent strands and recolorable base-pair rungs", async () => {
      const doc = emptyDoc("test-dna", "nature-2col", 120, "DNA");
      const dna = makeDna(doc, [15, 30], 45);
      addNodeToRoot(doc, dna);
      validateDoc(doc);

      const svg = lowerDnaToSvg(dna, doc.theme);
      expect(svg).toContain("<svg");
      expect(svg).toContain("<path");

      const res = await breakApartSelection(doc, [dna.id], {}, { flatten: true });
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);

      const rungs = res.createdIds
        .map((id) => res.nextDoc.nodes[id])
        .filter((n) => n.type === "vector_path" && n.name.startsWith("Base Pair "));
      const strands = res.createdIds
        .map((id) => res.nextDoc.nodes[id])
        .filter((n) => n.type === "vector_path" && n.name.startsWith("DNA "));

      expect(rungs.length).toBeGreaterThan(10);
      expect(strands.length).toBeGreaterThan(4);

      // Independently recolor a single base pair rung
      const targetRung = rungs[2] as VectorPathNode;
      const recoloredDoc: FigSmithDocV1 = {
        ...res.nextDoc,
        nodes: {
          ...res.nextDoc.nodes,
          [targetRung.id]: { ...targetRung, stroke: "#FF0055" },
        },
      };
      validateDoc(recoloredDoc);
      expect((recoloredDoc.nodes[targetRung.id] as VectorPathNode).stroke).toBe("#FF0055");
    });

    it("expands a 96-well Microplate into individual named wells (Well A1..Well H12), headers, and frame", async () => {
      const doc = emptyDoc("test-plate", "nature-2col", 120, "Plate");
      const wells = Array.from({ length: 96 }, (_, i) => ({
        value: Number((i / 95).toFixed(4)),
        status: "ok" as const,
        fill: null,
      }));
      const plate = makePlate(doc, [10, 12], 96, 60, wells, {
        colorEncoding: "continuous",
        colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 1 },
        showColorbar: true,
        units: "OD450",
      });
      addNodeToRoot(doc, plate);
      validateDoc(doc);

      const svg = lowerPlateToSvg(plate, doc.theme);
      expect(svg).toContain("<svg");
      expect(svg).toContain("OD450");

      const res = await breakApartSelection(doc, [plate.id], {}, { flatten: false });
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.createdIds).toHaveLength(1);

      const grp = res.nextDoc.nodes[res.createdIds[0]] as GroupNode;
      const children = grp.children.map((id) => res.nextDoc.nodes[id]);
      const wellNodes = children.filter((n) => n.name.startsWith("Well "));
      const textNodes = children.filter((n) => n.type === "text");
      const frameNode = children.find((n) => n.name === "Plate Frame");

      expect(wellNodes).toHaveLength(96);
      expect(wellNodes[0].name).toBe("Well A1");
      expect(wellNodes[95].name).toBe("Well H12");
      expect(frameNode).toBeDefined();
      expect(textNodes.length).toBeGreaterThanOrEqual(20); // 8 rows + 12 cols + colorbar labels
    });

    it("expands Labware into editable liquid and glass silhouette paths", async () => {
      const doc = emptyDoc("test-labware", "nature-2col", 120, "Labware");
      const tube = makeLabware(doc, [20, 20], "tube");
      addNodeToRoot(doc, tube);
      validateDoc(doc);

      const svg = lowerLabwareToSvg(tube, doc.theme);
      expect(svg).toContain("<svg");

      const res = await breakApartSelection(doc, [tube.id], {}, { flatten: true });
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.createdIds.length).toBeGreaterThanOrEqual(3); // liquid + outline + cap
    });
  });

  describe("Compound vector_path release & shape-to-path conversion", () => {
    it("releases a multi-subpath compound vector_path into independent vector_path nodes preserving exact world bounds", async () => {
      const doc = emptyDoc("test-compound", "nature-2col", 120, "Compound");
      const outer = [
        { x: 0, y: 0, smooth: false },
        { x: 30, y: 0, smooth: false },
        { x: 30, y: 20, smooth: false },
        { x: 0, y: 20, smooth: false },
      ];
      const inner = [
        { x: 8, y: 5, smooth: false },
        { x: 22, y: 5, smooth: false },
        { x: 22, y: 15, smooth: false },
        { x: 8, y: 15, smooth: false },
      ];
      const combined = combineSubpathsToCompoundAnchors([
        { anchors: outer, closed: true },
        { anchors: inner, closed: true },
      ]);
      expect(extractCompoundSubpaths(combined.anchors, combined.closed)).toHaveLength(2);

      const cp = makeVectorPath(doc, [12, 18], combined.anchors, {
        name: "Hollow Frame",
        closed: combined.closed,
        fill: "#3B82F6",
        stroke: "#0F172A",
        strokePt: 1,
      });
      addNodeToRoot(doc, cp);
      validateDoc(doc);

      const cap = describeBreakApart(doc, [cp.id]);
      expect(cap.canBreakApart).toBe(true);
      expect(cap.kind).toBe("compound_path");
      expect(cap.label).toBe("Release Compound Path");

      const res = await breakApartSelection(doc, [cp.id]);
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.createdIds).toHaveLength(2);
      expect(res.removedIds).toEqual([cp.id]);

      const b0 = worldBounds(res.nextDoc, res.createdIds[0])!;
      const b1 = worldBounds(res.nextDoc, res.createdIds[1])!;
      expect(b0).toEqual({ x: 12, y: 18, w: 30, h: 20 });
      expect(b1).toEqual({ x: 20, y: 23, w: 14, h: 10 });

      // Released simple paths are no longer compound
      expect(canBreakApart(res.nextDoc, [res.createdIds[0]])).toBe(false);
    });

    it("converts geometric shapes (rect, star, callout, bracket) to editable cubic Bézier vector_path nodes", async () => {
      const doc = emptyDoc("test-shapes", "nature-2col", 120, "Shapes");
      const star = makeShape(doc, [15, 20], "star", 24, 24, { sides: 5, innerRadiusRatio: 0.45, fill: "#F59E0B", stroke: "#78350F", strokePt: 1 });
      const bracket = makeShape(doc, [50, 20], "bracket", 20, 6, { stroke: "#1E293B", strokePt: 0.75 });
      addNodeToRoot(doc, star);
      addNodeToRoot(doc, bracket);
      validateDoc(doc);

      const cap = describeBreakApart(doc, [star.id]);
      expect(cap.canBreakApart).toBe(true);
      expect(cap.kind).toBe("shape");

      const res = await breakApartSelection(doc, [star.id, bracket.id]);
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.createdIds).toHaveLength(2);

      const starPath = res.nextDoc.nodes[res.createdIds[0]] as VectorPathNode;
      const bracketPath = res.nextDoc.nodes[res.createdIds[1]] as VectorPathNode;
      expect(starPath.type).toBe("vector_path");
      expect(starPath.closed).toBe(true);
      expect(starPath.anchors).toHaveLength(10); // 5 outer + 5 inner star vertices
      expect(starPath.originMm).toEqual([15, 20]);

      expect(bracketPath.type).toBe("vector_path");
      expect(bracketPath.closed).toBe(false);
      expect(bracketPath.fill).toBeNull();
    });
  });

  describe("Embed linked_panel (raster self-contained & editable SVG vectors)", () => {
    it("embeds a linked raster panel self-contained into provenance, preserving its scale bar", async () => {
      const { doc, panel } = makeLinkedPanelDoc({ app: "flowcyto", mime: "image/png", withScaleBar: true });
      const embedCap = canEmbedSelection(doc, [panel.id]);
      expect(embedCap.canEmbed).toBe(true);
      expect(embedCap.canEmbedRaster).toBe(true);
      expect(embedCap.canEmbedVectors).toBe(false);
      expect(isEmbeddedLinkedPanel(doc, panel)).toBe(false);

      const stored: Array<{ sha: string; mime: string }> = [];
      const storeBlob = vi.fn((sha: string, _dataUrl: string, mime: string) => {
        stored.push({ sha, mime });
      });

      // Tiny 1x1 PNG data URL
      const pngDataUrl = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=";
      const res = await embedLinkedPanels(
        doc,
        [panel.id],
        {
          resolveLinkedSource: async () => ({
            kind: "raster",
            dataUrl: pngDataUrl,
            nativePx: [1200, 800],
          }),
          storeEmbeddedBlob: storeBlob,
        },
        { mode: "raster" },
      );

      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.removedIds).toEqual([]);
      expect(res.createdIds).toEqual([panel.id]);
      expect(storeBlob).toHaveBeenCalledTimes(1);
      expect(stored[0].mime).toBe("image/png");
      expect(stored[0].sha).toMatch(/^[0-9a-f]{64}$/);

      // Provenance cleared live external app dependency & recorded history note
      const updatedPanel = res.nextDoc.nodes[panel.id] as LinkedPanelNode;
      expect(isEmbeddedLinkedPanel(res.nextDoc, updatedPanel)).toBe(true);
      const prov = res.nextDoc.provenance[panel.sourceId];
      expect(prov.selector.app).toBe("local");
      expect(prov.selector.file).toBe("embedded:gate_a.png");
      expect(prov.history).toHaveLength(2);
      expect(prov.history[1].appVersion).toContain("embedded");
      expect(prov.history[1].appVersion).toContain("flowcyto");
      expect(prov.history[1].media.umPerPx).toBe(0.25); // preserved calibration!

      // Scale bar stays attached and valid
      expect(res.nextDoc.nodes["sb-1"]).toBeDefined();
      expect(res.embeddedMedia?.[panel.id]?.sha256).toBe(stored[0].sha);
    });

    it("embeds a linked SVG panel as editable native vector paths, shapes, and live text", async () => {
      const { doc, panel } = makeLinkedPanelDoc({ app: "sigcurve", mime: "image/svg+xml" });
      const embedCap = canEmbedSelection(doc, [panel.id]);
      expect(embedCap.canEmbed).toBe(true);
      expect(embedCap.canEmbedVectors).toBe(true);

      const baCap = describeBreakApart(doc, [panel.id]);
      expect(baCap.canBreakApart).toBe(true);
      expect(baCap.label).toBe("Embed & Break Apart");

      const res = await embedLinkedPanels(
        doc,
        [panel.id],
        {
          resolveLinkedSource: async () => ({
            kind: "svg",
            svgText: SAMPLE_LINKED_PLOT_SVG,
          }),
        },
        { mode: "vectors", flatten: false },
      );

      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.removedIds).toEqual([panel.id]);
      expect(res.createdIds).toHaveLength(1);
      expect(res.nextDoc.provenance[panel.sourceId]).toBeUndefined();

      // Replaced at exact z-order index 1 (between the two rects)
      expect(res.nextDoc.layers[0].roots[1]).toBe(res.createdIds[0]);

      const grp = res.nextDoc.nodes[res.createdIds[0]] as GroupNode;
      expect(grp.originMm).toEqual([15, 22]);
      const types = grp.children.map((id) => res.nextDoc.nodes[id].type);
      expect(types).toContain("vector_path");
      expect(types).toContain("shape");
      expect(types).toContain("text");

      // Bounds mapped pixel-for-pixel into panel's 60x40 mm frame at (15, 22)
      const wb = worldBounds(res.nextDoc, grp.id)!;
      expect(wb.x).toBeCloseTo(15, 1);
      expect(wb.y).toBeCloseTo(22, 1);
      expect(wb.w).toBeCloseTo(60, 1);
      expect(wb.h).toBeCloseTo(40, 1);
    });
  });

  describe("Group break apart & atomic 1-step Undo/Redo with DocStore", () => {
    it("blocks panel frames and supports 1-step DocStore Undo/Redo on break apart", async () => {
      const doc = emptyDoc("test-undo", "nature-2col", 120, "Undo Test");
      const panel = makePanel(doc, [10, 10], 50, 40, "A");
      const rect = makeShape(doc, [12, 14], "rect", 16, 10);
      panel.children.push(rect.id);
      doc.nodes[panel.id] = panel;
      doc.nodes[rect.id] = rect;
      doc.layers[0].roots.push(panel.id);
      validateDoc(doc);

      // Panel frames cannot be broken apart
      const panelCap = describeBreakApart(doc, [panel.id]);
      expect(panelCap.canBreakApart).toBe(false);
      expect(panelCap.disabledReason).toMatch(/panel frame/i);

      // Commit break-apart result into DocStore as 1 atomic step and test Undo/Redo
      const store = new DocStore(doc, () => undefined);
      const res = await breakApartSelection(store.doc, [rect.id]);
      const commit = store.commitReplace(res.nextDoc, res.summary);
      expect(commit.ok).toBe(true);
      expect(store.doc.nodes[rect.id]).toBeUndefined();
      expect(store.doc.nodes[res.createdIds[0]].type).toBe("vector_path");

      expect(store.undo()).toBe(true);
      expect(store.doc.nodes[rect.id]?.type).toBe("shape");
      expect(store.doc.nodes[res.createdIds[0]]).toBeUndefined();

      expect(store.redo()).toBe(true);
      expect(store.doc.nodes[res.createdIds[0]]?.type).toBe("vector_path");
    });

    it("ungroups a rotated, scaled, flipped group while preserving exact world bounds and creditIds", async () => {
      const doc = emptyDoc("test-grp-tf", "nature-2col", 120, "Group Transform");
      const credit = makeCredit({ id: "grp-cred-1" });
      doc.attribution[credit.id] = credit;

      const child = makeShape(doc, [5, 4], "rect", 10, 6);
      const grp: GroupNode = {
        id: "grp-1",
        name: "Transformed Group",
        visible: true,
        locked: false,
        opacity: 0.8,
        creditIds: [credit.id],
        originMm: [20, 25],
        rotationDeg: 90,
        scale: 1.5,
        flipX: true,
        type: "group",
        children: [child.id],
        panel: null,
      };
      doc.nodes[child.id] = child;
      doc.nodes[grp.id] = grp;
      doc.layers[0].roots.push(grp.id);
      validateDoc(doc);

      const beforeBounds = worldBounds(doc, child.id)!;
      const res = await breakApartSelection(doc, [grp.id]);
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.createdIds).toEqual([child.id]);
      expect(res.removedIds).toEqual([grp.id]);

      const afterBounds = worldBounds(res.nextDoc, child.id)!;
      expect(afterBounds.x).toBeCloseTo(beforeBounds.x, 2);
      expect(afterBounds.y).toBeCloseTo(beforeBounds.y, 2);
      expect(afterBounds.w).toBeCloseTo(beforeBounds.w, 2);
      expect(afterBounds.h).toBeCloseTo(beforeBounds.h, 2);
      expect(res.nextDoc.nodes[child.id].opacity).toBeCloseTo(0.8, 4);
      expect(res.nextDoc.nodes[child.id].creditIds).toEqual([credit.id]);
    });

    it("releases bridge-connected & self-intersecting compound paths and handles locked layers + linked scale bars", async () => {
      // 1. Self-intersecting bowtie closed path splits into 2 triangular loops
      const bowtie = [
        { x: 0, y: 0, smooth: false },
        { x: 20, y: 20, smooth: false },
        { x: 20, y: 0, smooth: false },
        { x: 0, y: 20, smooth: false },
      ];
      const bowtieSubs = extractCompoundSubpaths(bowtie, true);
      expect(bowtieSubs).toHaveLength(2);

      // 2. Locked layer blocks break apart & embed
      const { doc, panel } = makeLinkedPanelDoc({ app: "pstash", mime: "image/svg+xml", withScaleBar: true });
      doc.layers[0].locked = true;
      expect(canBreakApart(doc, [panel.id])).toBe(false);
      expect(canEmbedSelection(doc, [panel.id]).canEmbed).toBe(false);

      // Unlock layer -> breakApartSelection on SVG linked panel decomposes into vectors and cleanly removes dependent scale bar with warning
      doc.layers[0].locked = false;
      const res = await breakApartSelection(doc, [panel.id], {
        resolveLinkedSource: () => ({ kind: "svg", svgText: SAMPLE_LINKED_PLOT_SVG }),
      });
      validateDoc(res.nextDoc);
      assertNoNaNs(res.nextDoc);
      expect(res.nextDoc.nodes["sb-1"]).toBeUndefined();
      expect(res.warnings.some((w) => /scale bar/i.test(w))).toBe(true);
    });
  });
});
