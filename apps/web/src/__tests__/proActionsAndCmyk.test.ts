import { describe, expect, it } from "vitest";
import { auditDocumentCmykGamut, cmykToHex, rgbToCmyk, simulateCmykSoftProof } from "../color/cmyk";
import { hexToOklab } from "../color/color";
import { recolorSpec } from "../color/recolor";
import { buildDisplayList } from "../render/displayList";
import {
  emptyDoc,
  insertEdits,
  makeConnector,
  makePanel,
  makeShape,
  makeText,
  makeVectorPath,
} from "../scene/factory";
import { poseMatrix, worldBounds, worldMatrix } from "../scene/geometry";
import { JOURNAL_SPECS, PALETTES, themeFor } from "../scene/registry";
import { applyEdits } from "../scene/store";
import type {
  Credit,
  Edit,
  FigSmithDocV1,
  GroupNode,
  IconNode,
  LinkedPanelNode,
  ParametricMembraneNode,
  ScaleBarNode,
  ShapeNode,
  Source,
  TextNode,
  VectorPathNode,
} from "../scene/types";
import { validateDoc } from "../scene/validate";
import {
  addArtboardSpec,
  buildApplyRepeatEdits,
  buildCreateSymbolEdits,
  buildDetachSymbolEdits,
  buildExactGapDistributeEdits,
  buildGlobalRecolorEdits,
  buildGlobalRecolorWithSymbols,
  buildInstantiateSymbolEdits,
  buildKeyObjectAlignEdits,
  buildMakeClippingMaskEdits,
  buildPaletteHarmonizeMap,
  buildReleaseClippingMaskEdits,
  buildZoomLoupeEdits,
  computeAllArtboards,
  decomposePoseMatrix,
  extractDocumentColors,
  selectSame,
} from "../state/proActions";
import { computeSmartSnap, measureAltHoverDistances } from "../ui/smartGuides";

const dummyCredit: Credit = {
  id: "bio-cell",
  title: "Cell",
  source: "BioIcons",
  source_url: "https://bioicons.com",
  author: "Test Author",
  spdx: "CC0-1.0",
  zero_attribution_eligible: true,
  normalization_tier: "HarmonizeFull",
  sha256_raw: "1".repeat(64),
  sha256_norm: "2".repeat(64),
  sha256_verbatim: "3".repeat(64),
  modifications_history: [],
  tags: ["cell"],
  viewBox: [128, 128],
  ports: [
    { name: "N", x: 64, y: 0 },
    { name: "E", x: 128, y: 64 },
    { name: "S", x: 64, y: 128 },
    { name: "W", x: 0, y: 64 },
  ],
  notice: "",
};

const resolveTestCredit = (id: string): Credit | undefined => (id === dummyCredit.id ? dummyCredit : undefined);

function dummySource(key = "img-1"): Source {
  const sha = "a".repeat(64);
  return {
    selector: { app: "local", file: "microscopy.png", kind: "image", key },
    render: { preset: "nature-2col", widthMm: 60, heightMm: 40, dpi: 300, format: "png" },
    history: [
      {
        sourceSha256: sha,
        rawInputSha256s: [],
        reproScriptSha256: null,
        appVersion: "1.0.0",
        modality: "fluorescence",
        audit: null,
        media: {
          mime: "image/png",
          sha256: sha,
          bytes: 256,
          nativePx: [600, 400],
          umPerPx: 0.25,
          embeddedBarVerified: false,
        },
      },
    ],
  };
}

function commitAndValidate(doc: FigSmithDocV1, edits: Edit[]): FigSmithDocV1 {
  const next = applyEdits(doc, edits, resolveTestCredit);
  return validateDoc(next);
}

describe("proActions: Select Same", () => {
  it("matches fill, stroke, strokePt, fontPt, fontFamily, and type resolving theme slots to hex", () => {
    let doc = emptyDoc("select-same");
    // Editorial slot1 is #47A3B8, stroke is #233044
    const s1 = makeShape(doc, [10, 10], "rect", 20, 12, { fill: "slot1", stroke: "stroke", strokePt: 1.25 });
    doc = commitAndValidate(doc, insertEdits(doc, s1));

    const s2 = makeShape(doc, [40, 10], "ellipse", 18, 12, { fill: "#47A3B8", stroke: "#233044", strokePt: 1.25 });
    doc = commitAndValidate(doc, insertEdits(doc, s2));

    const s3 = makeShape(doc, [70, 10], "rect", 15, 10, { fill: "slot3", stroke: "#E06A65", strokePt: 0.5 });
    doc = commitAndValidate(doc, insertEdits(doc, s3));

    const vp = makeVectorPath(doc, [10, 40], [{ x: 0, y: 0 }, { x: 15, y: 0 }, { x: 15, y: 10 }], {
      closed: true,
      fill: "#47A3B8",
      stroke: "#0072B2",
      strokePt: 1.25,
    });
    doc = commitAndValidate(doc, insertEdits(doc, vp));

    const conn = makeConnector(doc, { nodeId: s1.id, port: "E" }, { nodeId: s2.id, port: "W" }, "activation", "straight", {
      stroke: "#233044",
      strokePt: 1.25,
    });
    doc = commitAndValidate(doc, insertEdits(doc, conn));

    const t1 = makeText(doc, [10, 70], "Alpha", 9, "left", { fontFamily: "Helvetica" });
    doc = commitAndValidate(doc, insertEdits(doc, t1));
    const t2 = makeText(doc, [40, 70], "Beta", 9, "left", { fontFamily: "helvetica" });
    doc = commitAndValidate(doc, insertEdits(doc, t2));
    const t3 = makeText(doc, [70, 70], "Gamma", 12, "left", { fontFamily: "Arimo" });
    doc = commitAndValidate(doc, insertEdits(doc, t3));

    // Locked node with matching fill should be skipped
    const lockedShape: ShapeNode = { ...makeShape(doc, [100, 10], "rect", 10, 10, { fill: "slot1" }), locked: true };
    doc = commitAndValidate(doc, insertEdits(doc, lockedShape));

    expect(selectSame(doc, s1.id, "fill")).toEqual([s1.id, s2.id, vp.id]);
    expect(selectSame(doc, s1.id, "stroke")).toEqual([s1.id, s2.id, conn.id]);
    expect(selectSame(doc, s1.id, "strokePt")).toEqual([s1.id, s2.id, vp.id, conn.id]);
    expect(selectSame(doc, t1.id, "fontPt")).toEqual([t1.id, t2.id]);
    expect(selectSame(doc, t1.id, "fontFamily")).toEqual([t1.id, t2.id]);
    expect(selectSame(doc, s1.id, "type")).toEqual([s1.id, s2.id, s3.id]);
    expect(selectSame(doc, "missing-node", "fill")).toEqual([]);

    // No-fill shapes match each other without matching filled shapes
    const nf1 = makeShape(doc, [10, 90], "rect", 12, 8, { fill: null, stroke: "stroke", strokePt: 1 });
    doc = commitAndValidate(doc, insertEdits(doc, nf1));
    const nf2 = makeShape(doc, [30, 90], "ellipse", 12, 8, { fill: null, stroke: "stroke", strokePt: 1 });
    doc = commitAndValidate(doc, insertEdits(doc, nf2));
    expect(selectSame(doc, nf1.id, "fill")).toEqual([nf1.id, nf2.id]);
  });
});

describe("proActions: Global Recolor Artwork & Palette Harmonize", () => {
  it("extracts colors across all paint channels and remaps atomically while passing validateDoc", () => {
    let doc = emptyDoc("global-recolor");
    const s1 = makeShape(doc, [10, 10], "rect", 25, 15, {
      fill: "#F8766D",
      stroke: "#111111",
      strokePt: 0.75,
      fillGradient: {
        kind: "linear",
        angleDeg: 0,
        stops: [
          { offset: 0, color: "#F8766D" },
          { offset: 1, color: "#00BA38" },
        ],
      },
      extraStrokes: [{ stroke: "#619CFF", strokePt: 1.5 }],
    });
    doc = commitAndValidate(doc, insertEdits(doc, s1));

    const vp = makeVectorPath(doc, [45, 10], [{ x: 0, y: 0 }, { x: 20, y: 0 }, { x: 10, y: 15 }], {
      closed: true,
      fill: null,
      fillPattern: { kind: "hatch45", color: "#00BA38", background: "#FFFFFF", spacingMm: 2 },
      stroke: "#619CFF",
      strokePt: 1,
    });
    doc = commitAndValidate(doc, insertEdits(doc, vp));

    const txt = makeText(doc, [10, 40], [
      { text: "Up ", bold: true, italic: false, baseline: "normal", ink: "#F8766D" },
      { text: "Axis", bold: false, italic: false, baseline: "normal", ink: "#111111" },
    ], 8, "left", { haloHex: "#FFFFFF", haloPt: 1 });
    doc = commitAndValidate(doc, insertEdits(doc, txt));

    const icon: IconNode = {
      id: "icon-1",
      name: "icon-1",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [dummyCredit.id],
      originMm: [80, 10],
      rotationDeg: 0,
      scale: 1,
      type: "icon",
      iconId: dummyCredit.id,
      widthMm: 16,
      style: "studio",
      overrides: { slot1: "#F8766D", stroke: "#111111" },
    };
    doc = commitAndValidate(doc, insertEdits(doc, icon));

    const extracted = extractDocumentColors(doc);
    const hexes = extracted.map((c) => c.hex);
    expect(hexes).toContain("#F8766D");
    expect(hexes).toContain("#00BA38");
    expect(hexes).toContain("#619CFF");
    expect(hexes).toContain("#FFFFFF");
    expect(hexes).toContain("#111111");

    const f876 = extracted.find((c) => c.hex === "#F8766D")!;
    expect(f876.count).toBe(4); // shape fill, gradient stop 0, text run 0, icon override slot1
    expect(f876.nodeIds).toEqual(expect.arrayContaining([s1.id, txt.id, icon.id]));

    // Scoped extraction only inspects requested nodes
    const scoped = extractDocumentColors(doc, [vp.id]);
    expect(scoped.map((c) => c.hex).sort()).toEqual(["#00BA38", "#619CFF", "#FFFFFF"]);

    // Harmonize ggplot2 colors onto Okabe-Ito
    const harmonizeMap = buildPaletteHarmonizeMap(hexes, "okabe-ito");
    expect(harmonizeMap["#FFFFFF"]).toBe("#FFFFFF");
    expect(harmonizeMap["#111111"]).toBe("#111111");

    const oiSlots = PALETTES["okabe-ito"].slots;
    expect(oiSlots).toContain(harmonizeMap["#F8766D"]);
    expect(oiSlots).toContain(harmonizeMap["#00BA38"]);
    expect(oiSlots).toContain(harmonizeMap["#619CFF"]);
    // All 3 distinct ggplot2 series map to 3 distinct Okabe-Ito slots
    expect(new Set([harmonizeMap["#F8766D"], harmonizeMap["#00BA38"], harmonizeMap["#619CFF"]]).size).toBe(3);

    const edits = buildGlobalRecolorEdits(doc, harmonizeMap);
    expect(edits.length).toBe(4);
    const recolored = commitAndValidate(doc, edits);

    const newS1 = recolored.nodes[s1.id] as ShapeNode;
    expect(newS1.fill).toBe(harmonizeMap["#F8766D"]);
    expect(newS1.stroke).toBe("#111111");
    expect(newS1.fillGradient?.stops[1].color).toBe(harmonizeMap["#00BA38"]);
    expect(newS1.extraStrokes?.[0].stroke).toBe(harmonizeMap["#619CFF"]);

    const newVp = recolored.nodes[vp.id] as VectorPathNode;
    expect(newVp.fillPattern?.color).toBe(harmonizeMap["#00BA38"]);
    expect(newVp.fillPattern?.background).toBe("#FFFFFF");

    const newTxt = recolored.nodes[txt.id] as TextNode;
    expect(newTxt.runs[0].ink).toBe(harmonizeMap["#F8766D"]);
    expect(newTxt.runs[1].ink).toBe("#111111");
    expect(newTxt.haloHex).toBe("#FFFFFF");

    const newIcon = recolored.nodes[icon.id] as IconNode;
    expect(newIcon.overrides.slot1).toBe(harmonizeMap["#F8766D"]);
    expect(newIcon.overrides.stroke).toBe("#111111");
  });
});

describe("proActions: Key-Object Alignment & Exact-mm Distribute", () => {
  it("locks keyObjectId stationary (0 delta) across all 6 alignment modes", () => {
    let doc = emptyDoc("key-align");
    const a = makeShape(doc, [10, 10], "rect", 20, 10);
    doc = commitAndValidate(doc, insertEdits(doc, a));
    const key = makeShape(doc, [50, 30], "rect", 30, 20); // x:50..80, cx:65, y:30..50, cy:40
    doc = commitAndValidate(doc, insertEdits(doc, key));
    const c = makeShape(doc, [95, 70], "rect", 10, 14);
    doc = commitAndValidate(doc, insertEdits(doc, c));

    const ids = [a.id, key.id, c.id];

    for (const mode of ["left", "centerX", "right", "top", "centerY", "bottom"] as const) {
      const edits = buildKeyObjectAlignEdits(doc, ids, key.id, mode);
      expect(edits.some((e) => e.op === "put" && e.node.id === key.id)).toBe(false);
      const next = commitAndValidate(doc, edits);
      const kb = worldBounds(next, key.id)!;
      const ab = worldBounds(next, a.id)!;
      const cb = worldBounds(next, c.id)!;

      // Key object did not budge by even 0.001 mm
      expect(kb).toEqual({ x: 50, y: 30, w: 30, h: 20 });

      if (mode === "left") {
        expect(ab.x).toBeCloseTo(50, 3);
        expect(cb.x).toBeCloseTo(50, 3);
      } else if (mode === "centerX") {
        expect(ab.x + ab.w / 2).toBeCloseTo(65, 3);
        expect(cb.x + cb.w / 2).toBeCloseTo(65, 3);
      } else if (mode === "right") {
        expect(ab.x + ab.w).toBeCloseTo(80, 3);
        expect(cb.x + cb.w).toBeCloseTo(80, 3);
      } else if (mode === "top") {
        expect(ab.y).toBeCloseTo(30, 3);
        expect(cb.y).toBeCloseTo(30, 3);
      } else if (mode === "centerY") {
        expect(ab.y + ab.h / 2).toBeCloseTo(40, 3);
        expect(cb.y + cb.h / 2).toBeCloseTo(40, 3);
      } else if (mode === "bottom") {
        expect(ab.y + ab.h).toBeCloseTo(50, 3);
        expect(cb.y + cb.h).toBeCloseTo(50, 3);
      }
    }
  });

  it("distributes nodes with exact gapMm anchored on keyObjectId (middle or null)", () => {
    let doc = emptyDoc("exact-distribute");
    const n1 = makeShape(doc, [5, 10], "rect", 15, 10);
    doc = commitAndValidate(doc, insertEdits(doc, n1));
    const n2 = makeShape(doc, [40, 10], "rect", 20, 10);
    doc = commitAndValidate(doc, insertEdits(doc, n2));
    const n3 = makeShape(doc, [100, 10], "rect", 12, 10);
    doc = commitAndValidate(doc, insertEdits(doc, n3));

    // Anchor on middle node n2 (x: 40..60) with exact 5 mm gap
    const editsX = buildExactGapDistributeEdits(doc, [n1.id, n2.id, n3.id], n2.id, "x", 5);
    expect(editsX.some((e) => e.op === "put" && e.node.id === n2.id)).toBe(false);
    const nextX = commitAndValidate(doc, editsX);

    const b1 = worldBounds(nextX, n1.id)!;
    const b2 = worldBounds(nextX, n2.id)!;
    const b3 = worldBounds(nextX, n3.id)!;
    expect(b2.x).toBeCloseTo(40, 3); // stationary anchor
    expect(b2.x - (b1.x + b1.w)).toBeCloseTo(5, 3);
    expect(b3.x - (b2.x + b2.w)).toBeCloseTo(5, 3);

    // Null anchor uses leftmost node (n1 at x=5)
    const editsNull = buildExactGapDistributeEdits(doc, [n1.id, n2.id, n3.id], null, "x", 4);
    const nextNull = commitAndValidate(doc, editsNull);
    const nb1 = worldBounds(nextNull, n1.id)!;
    const nb2 = worldBounds(nextNull, n2.id)!;
    const nb3 = worldBounds(nextNull, n3.id)!;
    expect(nb1.x).toBeCloseTo(5, 3);
    expect(nb2.x - (nb1.x + nb1.w)).toBeCloseTo(4, 3);
    expect(nb3.x - (nb2.x + nb2.w)).toBeCloseTo(4, 3);

    // Vertical exact gap distribution
    const v1 = makeShape(doc, [10, 5], "rect", 10, 8);
    doc = commitAndValidate(doc, insertEdits(doc, v1));
    const v2 = makeShape(doc, [10, 30], "rect", 10, 12);
    doc = commitAndValidate(doc, insertEdits(doc, v2));
    const v3 = makeShape(doc, [10, 70], "rect", 10, 6);
    doc = commitAndValidate(doc, insertEdits(doc, v3));

    const editsY = buildExactGapDistributeEdits(doc, [v1.id, v2.id, v3.id], v1.id, "y", 3.5);
    const nextY = commitAndValidate(doc, editsY);
    const vb1 = worldBounds(nextY, v1.id)!;
    const vb2 = worldBounds(nextY, v2.id)!;
    const vb3 = worldBounds(nextY, v3.id)!;
    expect(vb1.y).toBeCloseTo(5, 3);
    expect(vb2.y - (vb1.y + vb1.h)).toBeCloseTo(3.5, 3);
    expect(vb3.y - (vb2.y + vb2.h)).toBeCloseTo(3.5, 3);
  });
});

describe("proActions: Clipping Masks (Cmd+7)", () => {
  it("wraps selection using topmost shape/vector_path as clipChildId and releases preserving world coords", () => {
    let doc = emptyDoc("clip-mask");
    const bg = makeShape(doc, [15, 20], "rect", 40, 30, { fill: "slot1" });
    doc = commitAndValidate(doc, insertEdits(doc, bg));
    const maskCircle = makeShape(doc, [25, 25], "ellipse", 20, 20, { fill: "#FFFFFF", stroke: "stroke" });
    doc = commitAndValidate(doc, insertEdits(doc, maskCircle));
    const label = makeText(doc, [28, 36], "Inside", 8);
    doc = commitAndValidate(doc, insertEdits(doc, label));

    const origBgBounds = worldBounds(doc, bg.id)!;
    const origMaskBounds = worldBounds(doc, maskCircle.id)!;
    const origLabelBounds = worldBounds(doc, label.id)!;

    // Even though `label` (TextNode) is topmost in paint order, topmost ShapeNode/VectorPathNode is `maskCircle`
    const makeEdits = buildMakeClippingMaskEdits(doc, [bg.id, maskCircle.id, label.id], "clip-grp-1");
    expect(makeEdits.length).toBeGreaterThan(0);
    const clippedDoc = commitAndValidate(doc, makeEdits);

    const grp = clippedDoc.nodes["clip-grp-1"] as GroupNode;
    expect(grp.type).toBe("group");
    expect(grp.clipChildId).toBe(maskCircle.id);
    expect(grp.children).toEqual([bg.id, maskCircle.id, label.id]);

    // World positions preserved identically
    expect(worldBounds(clippedDoc, bg.id)).toEqual(origBgBounds);
    expect(worldBounds(clippedDoc, maskCircle.id)).toEqual(origMaskBounds);
    expect(worldBounds(clippedDoc, label.id)).toEqual(origLabelBounds);

    // Move the clipping group by (+12, +8), then release
    const movedDoc = commitAndValidate(clippedDoc, [
      { op: "put", node: { ...grp, originMm: [grp.originMm[0] + 12, grp.originMm[1] + 8] } },
    ]);
    const movedBgBounds = worldBounds(movedDoc, bg.id)!;
    const movedMaskBounds = worldBounds(movedDoc, maskCircle.id)!;
    expect(movedBgBounds.x).toBeCloseTo(origBgBounds.x + 12, 3);
    expect(movedBgBounds.y).toBeCloseTo(origBgBounds.y + 8, 3);

    const releaseEdits = buildReleaseClippingMaskEdits(movedDoc, "clip-grp-1");
    const releasedDoc = commitAndValidate(movedDoc, releaseEdits);

    expect(releasedDoc.nodes["clip-grp-1"]).toBeUndefined();
    expect(releasedDoc.layers[0].roots).toEqual([bg.id, maskCircle.id, label.id]);
    expect(worldBounds(releasedDoc, bg.id)).toEqual(movedBgBounds);
    expect(worldBounds(releasedDoc, maskCircle.id)).toEqual(movedMaskBounds);

    // Rotated & scaled clipping mask release preserves world bounds & passes validateDoc
    const clipEdits2 = buildMakeClippingMaskEdits(releasedDoc, [bg.id, maskCircle.id], "clip-grp-rot");
    let rotDoc = commitAndValidate(releasedDoc, clipEdits2);
    const rotGrp = rotDoc.nodes["clip-grp-rot"] as GroupNode;
    rotDoc = commitAndValidate(rotDoc, [
      { op: "put", node: { ...rotGrp, rotationDeg: 30, scale: 1.5 } },
    ]);
    const rotBgBounds = worldBounds(rotDoc, bg.id)!;
    const rotMaskBounds = worldBounds(rotDoc, maskCircle.id)!;
    const unrotDoc = commitAndValidate(rotDoc, buildReleaseClippingMaskEdits(rotDoc, "clip-grp-rot"));
    expect(worldBounds(unrotDoc, bg.id)!.x).toBeCloseTo(rotBgBounds.x, 2);
    expect(worldBounds(unrotDoc, bg.id)!.y).toBeCloseTo(rotBgBounds.y, 2);
    expect(worldBounds(unrotDoc, maskCircle.id)!.x).toBeCloseTo(rotMaskBounds.x, 2);
    expect(worldBounds(unrotDoc, maskCircle.id)!.y).toBeCloseTo(rotMaskBounds.y, 2);
  });
});

describe("proActions: Zoom Loupe / Inset Generator", () => {
  it("creates aspect-matched zoom LinkedPanelNode sharing sourceId and passing validateDoc", () => {
    let doc = emptyDoc("zoom-loupe");
    const panel: LinkedPanelNode = {
      id: "panel-img-1",
      name: "Microscopy",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "panel-img-1",
      widthMm: 60,
      heightMm: 40,
    };
    const src = dummySource("panel-img-1");
    const ins = insertEdits(doc, panel);
    doc = commitAndValidate(doc, [{ op: "bind", node: panel, source: src }, ...ins.slice(1)]);

    // Crop region is 0.25 of 60 mm (= 15 mm) wide by 0.5 of 40 mm (= 20 mm) tall -> aspect 4/3
    const edits = buildZoomLoupeEdits(
      doc,
      panel.id,
      { x: 0.2, y: 0.25, w: 0.25, h: 0.5 },
      [80, 10],
      30,
      "zoom-inset-1",
      "circle",
    );
    expect(edits.length).toBeGreaterThan(0);
    const next = commitAndValidate(doc, edits);

    const inset = next.nodes["zoom-inset-1"] as LinkedPanelNode;
    expect(inset.type).toBe("linked_panel");
    expect(inset.sourceId).toBe(inset.id);
    expect(next.provenance[inset.id]?.history[0]?.media.sha256).toBe(
      next.provenance[panel.sourceId]?.history[0]?.media.sha256,
    );
    expect(inset.widthMm).toBe(30);
    expect(inset.heightMm).toBe(40); // 30 * (20 / 15) = 40
    expect(inset.cropRect).toEqual({ x: 0.2, y: 0.25, w: 0.25, h: 0.5 });
    expect(inset.clipShape).toBe("circle");
    expect(inset.zoomSource).toEqual({
      panelId: panel.id,
      rectNorm: { x: 0.2, y: 0.25, w: 0.25, h: 0.5 },
      showCalloutLines: true,
      stroke: "stroke",
      strokePt: 0.75,
    });
  });
});

describe("proActions: Live Symbols", () => {
  it("creates a normalized SymbolDef, instantiates copies, and detaches into independent nodes", () => {
    let doc = emptyDoc("live-symbols");
    const body = makeShape(doc, [30, 40], "ellipse", 12, 12, { fill: "slot1" });
    doc = commitAndValidate(doc, insertEdits(doc, body));
    const badge = makeText(doc, [32, 48], "CD8", 7);
    doc = commitAndValidate(doc, insertEdits(doc, badge));

    const { symbols, edits } = buildCreateSymbolEdits(
      doc,
      [body.id, badge.id],
      "sym-tcell",
      "T Cell",
      "inst-1",
    );
    expect(edits.length).toBeGreaterThan(0);
    expect(symbols["sym-tcell"]).toBeDefined();
    expect(symbols["sym-tcell"].rootIds).toEqual([body.id, badge.id]);
    expect(symbols["sym-tcell"].widthMm).toBeGreaterThanOrEqual(12);
    expect(symbols["sym-tcell"].heightMm).toBeGreaterThanOrEqual(12);
    // Normalized to [0, 0]
    expect((symbols["sym-tcell"].nodes[body.id] as ShapeNode).originMm).toEqual([0, 0]);

    const docWithSym = commitAndValidate({ ...doc, symbols }, edits);
    expect(docWithSym.nodes[body.id]).toBeUndefined();
    expect(docWithSym.nodes[badge.id]).toBeUndefined();
    const inst1 = docWithSym.nodes["inst-1"] as GroupNode;
    expect(inst1.symbolRef).toBe("sym-tcell");
    expect(inst1.originMm).toEqual([30, 40]);

    // Instantiate second copy at [80, 50]
    const instEdits = buildInstantiateSymbolEdits(docWithSym, "sym-tcell", [80, 50], "inst-2");
    const docWithTwo = commitAndValidate(docWithSym, instEdits);
    const inst2 = docWithTwo.nodes["inst-2"] as GroupNode;
    expect(inst2.symbolRef).toBe("sym-tcell");
    expect(inst2.originMm).toEqual([80, 50]);

    // Detach inst-2 into independent editable nodes
    let seq = 0;
    const detachEdits = buildDetachSymbolEdits(docWithTwo, "inst-2", (base) => `${base}-copy-${++seq}`);
    const detachedDoc = commitAndValidate(docWithTwo, detachEdits);

    const detachedGrp = detachedDoc.nodes["inst-2"] as GroupNode;
    expect(detachedGrp.symbolRef).toBeUndefined();
    expect(detachedGrp.children.length).toBe(2);
    expect(detachedDoc.nodes[detachedGrp.children[0]]?.type).toBe("shape");
    expect(detachedDoc.nodes[detachedGrp.children[1]]?.type).toBe("text");
    // inst-1 remains a live symbol instance
    expect((detachedDoc.nodes["inst-1"] as GroupNode).symbolRef).toBe("sym-tcell");

    // Symbol containing an icon + internal connector preserves credits and remaps connector endpoints on detach
    let iconDoc = emptyDoc("sym-with-icon");
    const ic1: IconNode = {
      id: "ic-1",
      name: "ic-1",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [dummyCredit.id],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "icon",
      iconId: dummyCredit.id,
      widthMm: 10,
      style: "studio",
      overrides: {},
    };
    const ic2: IconNode = { ...ic1, id: "ic-2", name: "ic-2", originMm: [30, 10] };
    iconDoc = commitAndValidate(iconDoc, insertEdits(iconDoc, ic1));
    iconDoc = commitAndValidate(iconDoc, insertEdits(iconDoc, ic2));
    const link = makeConnector(iconDoc, { nodeId: ic1.id, port: "E" }, { nodeId: ic2.id, port: "W" });
    iconDoc = commitAndValidate(iconDoc, insertEdits(iconDoc, link));

    const symRes = buildCreateSymbolEdits(iconDoc, [ic1.id, ic2.id, link.id], "sym-pair", "Cell Pair", "pair-inst");
    const pairedDoc = commitAndValidate({ ...iconDoc, symbols: symRes.symbols }, symRes.edits);
    expect(pairedDoc.attribution[dummyCredit.id]).toBeDefined();

    let nSeq = 0;
    const detachedPaired = commitAndValidate(
      pairedDoc,
      buildDetachSymbolEdits(pairedDoc, "pair-inst", (b) => `${b}-d${++nSeq}`),
    );
    const detachedPairGrp = detachedPaired.nodes["pair-inst"] as GroupNode;
    expect(detachedPairGrp.children).toHaveLength(3);
    const detachedConn = detachedPaired.nodes[detachedPairGrp.children[2]];
    expect(detachedConn.type).toBe("connector");
    if (detachedConn.type === "connector") {
      expect(detachedConn.from.nodeId).toBe(detachedPairGrp.children[0]);
      expect(detachedConn.to.nodeId).toBe(detachedPairGrp.children[1]);
    }
  });
});

describe("proActions: Parametric Repeats & Multi-Artboards", () => {
  it("wraps selection into a repeat GroupNode and updates existing GroupNode repeat", () => {
    let doc = emptyDoc("repeats");
    const bead = makeShape(doc, [20, 20], "ellipse", 4, 4, { fill: "slot2" });
    doc = commitAndValidate(doc, insertEdits(doc, bead));
    const spine = makeVectorPath(doc, [10, 60], [{ x: 0, y: 0 }, { x: 80, y: 0 }], { stroke: "stroke", strokePt: 1 });
    doc = commitAndValidate(doc, insertEdits(doc, spine));

    const gridEdits = buildApplyRepeatEdits(
      doc,
      [bead.id],
      { kind: "grid", rows: 2, cols: 4, gapXMm: 6, gapYMm: 6 },
      "rep-grp-1",
    );
    const gridDoc = commitAndValidate(doc, gridEdits);
    const repGrp = gridDoc.nodes["rep-grp-1"] as GroupNode;
    expect(repGrp.repeat).toEqual({ kind: "grid", rows: 2, cols: 4, gapXMm: 6, gapYMm: 6 });
    expect(repGrp.children).toEqual([bead.id]);

    // Update existing GroupNode directly to a radial repeat
    const radialEdits = buildApplyRepeatEdits(
      gridDoc,
      ["rep-grp-1"],
      { kind: "radial", count: 8, radiusMm: 14, startAngleDeg: 0, rotateItems: true },
      "unused-id",
    );
    const radialDoc = commitAndValidate(gridDoc, radialEdits);
    expect((radialDoc.nodes["rep-grp-1"] as GroupNode).repeat).toEqual({
      kind: "radial",
      count: 8,
      radiusMm: 14,
      startAngleDeg: 0,
      rotateItems: true,
    });

    // Update to a path repeat referencing `spine`
    const pathEdits = buildApplyRepeatEdits(
      radialDoc,
      ["rep-grp-1"],
      { kind: "path", pathId: spine.id, count: 6, alignTangent: true },
      "unused-id",
    );
    const pathDoc = commitAndValidate(radialDoc, pathEdits);
    expect((pathDoc.nodes["rep-grp-1"] as GroupNode).repeat).toEqual({
      kind: "path",
      pathId: spine.id,
      count: 6,
      alignTangent: true,
    });
  });

  it("computes all artboards and appends new artboards with 20 mm gutter passing validateDoc", () => {
    const doc = emptyDoc("multi-ab", "nature-2col", 120, "Main Fig");
    expect(computeAllArtboards(doc)).toHaveLength(1);
    expect(computeAllArtboards(doc)[0].originMm).toEqual([0, 0]);
    expect(computeAllArtboards(doc)[0].widthMm).toBe(JOURNAL_SPECS["nature-2col"].widthMm);

    const ab2 = addArtboardSpec(doc, "nature-1col", "Supp Fig 1");
    expect(ab2.originMm).toEqual([JOURNAL_SPECS["nature-2col"].widthMm + 20, 0]);
    expect(ab2.widthMm).toBe(JOURNAL_SPECS["nature-1col"].widthMm);

    const doc2 = validateDoc({ ...doc, artboards: [ab2] });
    expect(computeAllArtboards(doc2)).toHaveLength(2);

    const ab3 = addArtboardSpec(doc2, "cell-1col");
    expect(ab3.originMm).toEqual([ab2.originMm[0] + ab2.widthMm + 20, 0]);
    const doc3 = validateDoc({ ...doc2, artboards: [ab2, ab3] });
    expect(computeAllArtboards(doc3)).toHaveLength(3);
  });
});

describe("smartGuides: Live Smart Snap & Alt-Hover Distances", () => {
  it("snaps to sibling edges/centers, user ArtboardGuides, artboard center, and equal-spacing gaps", () => {
    let doc = emptyDoc("smart-guides", "nature-2col", 120);
    doc = {
      ...doc,
      artboard: {
        ...doc.artboard,
        guides: [
          { id: "g-x", axis: "x", posMm: 25 },
          { id: "g-y", axis: "y", posMm: 15 },
        ],
      },
    };

    // Two panels A (x: 10..40) and B (x: 50..80) -> gap = 10 mm
    const pA = makePanel(doc, [10, 20], 30, 30, "a");
    doc = commitAndValidate(doc, insertEdits(doc, pA));
    const pB = makePanel(doc, [50, 20], 30, 30, "b");
    doc = commitAndValidate(doc, insertEdits(doc, pB));
    // Third panel C starting at x=95, y=20 (will drag near x=90 for equal 10 mm gap!)
    const pC = makePanel(doc, [95, 20], 30, 30, "c");
    doc = commitAndValidate(doc, insertEdits(doc, pC));

    // Drag pC by (-4.4, 0.3) -> proposed x = 90.6 (within 1.5 mm of 90.0 equal gap!), proposed y = 20.3 (within 1.5 mm of top y=20!)
    const eqSnap = computeSmartSnap(doc, [pC.id], [-4.4, 0.3], 1.5);
    expect(eqSnap.snappedDeltaMm[0]).toBeCloseTo(-5, 3); // 95 - 5 = 90 -> exact 10 mm gap!
    expect(eqSnap.snappedDeltaMm[1]).toBeCloseTo(0, 3); // snapped back to y=20 sibling top edge
    expect(eqSnap.equalSpacingGuides.length).toBeGreaterThanOrEqual(1);
    expect(eqSnap.equalSpacingGuides[0].axis).toBe("x");
    expect(eqSnap.equalSpacingGuides[0].gapMm).toBeCloseTo(10, 3);
    expect(eqSnap.guides.some((g) => g.axis === "y" && g.posMm === 20 && g.kind === "edge")).toBe(true);

    // Drag a shape near user ArtboardGuide x=25 and y=15
    const box = makeShape(doc, [20, 10], "rect", 10, 10);
    doc = commitAndValidate(doc, insertEdits(doc, box));
    const guideSnap = computeSmartSnap(doc, [box.id], [4.6, 5.4], 1.5);
    expect(guideSnap.snappedDeltaMm).toEqual([5, 5]); // left=25, top=15
    expect(guideSnap.guides.some((g) => g.kind === "guide" && g.axis === "x" && g.posMm === 25)).toBe(true);
    expect(guideSnap.guides.some((g) => g.kind === "guide" && g.axis === "y" && g.posMm === 15)).toBe(true);

    // Drag a shape near artboard horizontal center (183 / 2 = 91.5)
    const centered = makeShape(doc, [80, 80], "rect", 20, 10); // center x = 90
    doc = commitAndValidate(doc, insertEdits(doc, centered));
    const abSnap = computeSmartSnap(doc, [centered.id], [1.2, 0], 1.5);
    expect(abSnap.snappedDeltaMm[0]).toBeCloseTo(1.5, 3); // center 90 + 1.5 = 91.5
    expect(abSnap.guides.some((g) => g.kind === "artboard" && g.axis === "x" && g.posMm === 91.5)).toBe(true);
  });

  it("measures exact Alt-hover mm distances to hovered sibling and to artboard edges", () => {
    let doc = emptyDoc("alt-hover", "nature-2col", 100); // 183 x 100 mm
    const a = makeShape(doc, [20, 25], "rect", 30, 20); // x:20..50, y:25..45
    doc = commitAndValidate(doc, insertEdits(doc, a));
    const b = makeShape(doc, [62.5, 25], "rect", 20, 20); // x:62.5..82.5 -> 12.5 mm right of a
    doc = commitAndValidate(doc, insertEdits(doc, b));

    const siblingDist = measureAltHoverDistances(doc, [a.id], b.id);
    expect(siblingDist).toHaveLength(1);
    expect(siblingDist[0].axis).toBe("x");
    expect(siblingDist[0].distanceMm).toBeCloseTo(12.5, 3);
    expect(siblingDist[0].label).toBe("12.5 mm");
    expect(siblingDist[0].targetKind).toBe("node");
    expect(siblingDist[0].targetId).toBe(b.id);

    // Hovering empty canvas measures distance to all 4 artboard edges
    const abDist = measureAltHoverDistances(doc, [a.id], null);
    expect(abDist).toHaveLength(4);
    const byAxisAndDist = abDist.map((d) => ({ axis: d.axis, dist: d.distanceMm }));
    expect(byAxisAndDist).toEqual([
      { axis: "x", dist: 20 },
      { axis: "x", dist: 133 }, // 183 - 50
      { axis: "y", dist: 25 },
      { axis: "y", dist: 55 }, // 100 - 45
    ]);

    // Nested containment: shape inside panel frame measures all 4 inner insets
    const panel = makePanel(doc, [100, 10], 60, 50, "a");
    doc = commitAndValidate(doc, insertEdits(doc, panel));
    const inner = makeShape(doc, [10, 8], "rect", 20, 15);
    doc = commitAndValidate(doc, insertEdits(doc, inner, panel.id));
    const nestedDist = measureAltHoverDistances(doc, [inner.id], panel.id);
    expect(nestedDist.map((d) => d.distanceMm)).toEqual([10, 30, 8, 27]);

    // Centered equal-spacing snap between two siblings (A --g-- [Moving] --g-- B)
    const leftBox = makeShape(doc, [10, 70], "rect", 20, 10); // x:10..30
    doc = commitAndValidate(doc, insertEdits(doc, leftBox));
    const rightBox = makeShape(doc, [70, 70], "rect", 20, 10); // x:70..90
    doc = commitAndValidate(doc, insertEdits(doc, rightBox));
    const midBox = makeShape(doc, [41, 70], "rect", 20, 10); // centered gap would be x=40 (10 mm each side)
    doc = commitAndValidate(doc, insertEdits(doc, midBox));
    const midSnap = computeSmartSnap(doc, [midBox.id], [-0.4, 0], 1.5);
    expect(midSnap.snappedDeltaMm[0]).toBeCloseTo(-1, 3);
    expect(midSnap.equalSpacingGuides.some((g) => g.axis === "x" && Math.abs(g.gapMm - 10) < 0.01)).toBe(true);
  });
});

describe("cmyk: RGB/CMYK Engine & SWOP/FOGRA39 Soft-Proofing", () => {
  it("round-trips RGB <-> CMYK accurately across primaries, neutrals, and journal tones", () => {
    expect(rgbToCmyk("#000000")).toEqual({ c: 0, m: 0, y: 0, k: 100 });
    expect(rgbToCmyk("#FFFFFF")).toEqual({ c: 0, m: 0, y: 0, k: 0 });
    expect(rgbToCmyk("#00FFFF")).toEqual({ c: 100, m: 0, y: 0, k: 0 });
    expect(rgbToCmyk("#FF00FF")).toEqual({ c: 0, m: 100, y: 0, k: 0 });
    expect(rgbToCmyk("#FFFF00")).toEqual({ c: 0, m: 0, y: 100, k: 0 });

    for (const hex of ["#000000", "#FFFFFF", "#0072B2", "#E69F00", "#009E73", "#CC79A7", "#47A3B8", "#233044"]) {
      expect(cmykToHex(rgbToCmyk(hex))).toBe(hex);
    }
  });

  it("flags neon RGB colors as out-of-gamut while keeping Okabe-Ito & Editorial journal palettes in-gamut", () => {
    for (const neon of ["#00FF00", "#00FFFF", "#FF00FF", "#0000FF", "#39FF14"]) {
      const res = simulateCmykSoftProof(neon);
      expect(res.outOfGamut).toBe(true);
      expect(res.deltaE).toBeGreaterThan(0.04);
      expect(res.proofHex).not.toBe(neon);
      expect(res.proofHex).toMatch(/^#[0-9A-F]{6}$/);
    }

    for (const okabeHex of [...PALETTES["okabe-ito"].slots, PALETTES["okabe-ito"].stroke]) {
      const res = simulateCmykSoftProof(okabeHex);
      expect(res.outOfGamut).toBe(false);
      expect(res.deltaE).toBeLessThanOrEqual(0.04);
    }

    for (const edHex of [...PALETTES.editorial.slots, PALETTES.editorial.stroke, "#FFFFFF", "#000000"]) {
      const res = simulateCmykSoftProof(edHex);
      expect(res.outOfGamut).toBe(false);
      expect(res.deltaE).toBeLessThanOrEqual(0.04);
    }
  });

  it("audits a FigSmith document for out-of-gamut CMYK print colors sorted by severity", () => {
    let doc = emptyDoc("cmyk-audit");
    doc = commitAndValidate(doc, [{ op: "theme", theme: themeFor("okabe-ito") }]);

    const safe = makeShape(doc, [10, 10], "rect", 20, 10, { fill: "slot1", stroke: "stroke" });
    doc = commitAndValidate(doc, insertEdits(doc, safe));
    expect(auditDocumentCmykGamut(doc)).toEqual([]);

    const neonGreen = makeShape(doc, [40, 10], "rect", 20, 10, { fill: "#00FF00", stroke: "stroke" });
    doc = commitAndValidate(doc, insertEdits(doc, neonGreen));
    const neonCyan = makeShape(doc, [70, 10], "rect", 20, 10, { fill: "#00FFFF", stroke: "#00FF00" });
    doc = commitAndValidate(doc, insertEdits(doc, neonCyan));

    const findings = auditDocumentCmykGamut(doc);
    expect(findings.map((f) => f.hex)).toEqual(["#00FF00", "#00FFFF"]);
    expect(findings[0].deltaE).toBeGreaterThan(findings[1].deltaE);
    expect(findings[0].nodeIds).toEqual([neonGreen.id, neonCyan.id]);
    expect(findings[1].nodeIds).toEqual([neonCyan.id]);
  });
});

// ============================================================================
// Phase 2B Adversarial Review Regression Tests (P0, P1, P2)
// ============================================================================

describe("Phase 2B Regressions: P0/P1/P2 Fixes", () => {
  it("P0-1 & P2-3: composes zoom inset cropRect on pre-cropped flipped panels and rejects NaN/out-of-bounds", () => {
    let doc = emptyDoc("zoom-compose");
    const panel: LinkedPanelNode = {
      id: "panel-precropped",
      name: "Cropped Microscopy",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      flipX: true,
      flipY: true,
      type: "linked_panel",
      sourceId: "panel-precropped",
      widthMm: 60,
      heightMm: 40,
      cropRect: { x: 0.2, y: 0.1, w: 0.5, h: 0.5 },
    };
    const src = dummySource("panel-precropped");
    const ins = insertEdits(doc, panel);
    doc = commitAndValidate(doc, [{ op: "bind", node: panel, source: src }, ...ins.slice(1)]);

    // Valid nested crop: r = { x: 0.2, y: 0.4, w: 0.4, h: 0.4 }
    const edits = buildZoomLoupeEdits(
      doc,
      panel.id,
      { x: 0.2, y: 0.4, w: 0.4, h: 0.4 },
      [80, 10],
      30,
      "zoom-nested-1",
    );
    const next = commitAndValidate(doc, edits);
    const inset = next.nodes["zoom-nested-1"] as LinkedPanelNode;
    // zoomSource.rectNorm stays relative to panel
    expect(inset.zoomSource?.rectNorm).toEqual({ x: 0.2, y: 0.4, w: 0.4, h: 0.4 });
    // cropRect composes sc + r * sc.size: x = 0.2 + 0.2*0.5 = 0.3, y = 0.1 + 0.4*0.5 = 0.3, w = 0.2, h = 0.2
    expect(inset.cropRect).toEqual({ x: 0.3, y: 0.3, w: 0.2, h: 0.2 });
    expect(inset.flipX).toBe(true);
    expect(inset.flipY).toBe(true);

    // P2-3: clamp [x0, x1] BEFORE subtracting when x < 0 and x + w > 0
    const clampedEdits = buildZoomLoupeEdits(
      doc,
      panel.id,
      { x: -0.2, y: 0.8, w: 0.5, h: 0.5 },
      [80, 50],
      20,
      "zoom-clamped",
    );
    const clampedDoc = commitAndValidate(doc, clampedEdits);
    const clampedInset = clampedDoc.nodes["zoom-clamped"] as LinkedPanelNode;
    // x clamped to [0, 0.3] -> w = 0.3 (NOT 0.5!); y clamped to [0.8, 1.0] -> h = 0.2
    expect(clampedInset.zoomSource?.rectNorm).toEqual({ x: 0, y: 0.8, w: 0.3, h: 0.2 });
    expect(clampedInset.cropRect).toEqual({ x: 0.2, y: 0.5, w: 0.15, h: 0.1 });

    // Reject NaN / non-finite / fully out-of-bounds inputs
    expect(buildZoomLoupeEdits(doc, panel.id, { x: Number.NaN, y: 0.1, w: 0.2, h: 0.2 }, [80, 10], 20, "bad-1")).toEqual([]);
    expect(buildZoomLoupeEdits(doc, panel.id, { x: 0.1, y: 0.1, w: Number.POSITIVE_INFINITY, h: 0.2 }, [80, 10], 20, "bad-2")).toEqual([]);
    expect(buildZoomLoupeEdits(doc, panel.id, { x: 1.2, y: 0.1, w: 0.3, h: 0.2 }, [80, 10], 20, "bad-3")).toEqual([]);
    expect(buildZoomLoupeEdits(doc, panel.id, { x: 0.1, y: 0.1, w: 0.2, h: 0.2 }, [Number.NaN, 10], 20, "bad-4")).toEqual([]);
  });

  it("P0-2: full 2x2 affine matrix decomposition preserves scaleX: 2 and skew on cross-parent reparenting", () => {
    let doc = emptyDoc("reparent-affine");
    // Create a parent group with rotation + scale
    const container: GroupNode = {
      id: "grp-parent",
      name: "Parent",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [20, 15],
      rotationDeg: 25,
      scale: 1.2,
      type: "group",
      children: [],
      panel: null,
    };
    doc = commitAndValidate(doc, insertEdits(doc, container));

    const stretched: ShapeNode = {
      ...makeShape(doc, [5, 8], "rect", 20, 10, { fill: "slot1" }),
      scaleX: 2,
      skewXDeg: 15,
    };
    doc = commitAndValidate(doc, insertEdits(doc, stretched, container.id));

    // Top-level mask circle in root layer (different parent from `stretched`)
    const maskCircle = makeShape(doc, [25, 20], "ellipse", 30, 30, { fill: "#FFFFFF", stroke: "stroke" });
    doc = commitAndValidate(doc, insertEdits(doc, maskCircle));

    const origMat = worldMatrix(doc, stretched.id);
    const origBounds = worldBounds(doc, stretched.id)!;

    // Reparent `stretched` from `grp-parent` into root-level clipping mask group
    const clipEdits = buildMakeClippingMaskEdits(doc, [stretched.id, maskCircle.id], "clip-reparent");
    const clippedDoc = commitAndValidate(doc, clipEdits);

    const newMat = worldMatrix(clippedDoc, stretched.id);
    for (let i = 0; i < 6; i++) {
      expect(newMat[i]).toBeCloseTo(origMat[i], 2);
    }
    const newBounds = worldBounds(clippedDoc, stretched.id)!;
    expect(newBounds.x).toBeCloseTo(origBounds.x, 2);
    expect(newBounds.y).toBeCloseTo(origBounds.y, 2);
    expect(newBounds.w).toBeCloseTo(origBounds.w, 2);
    expect(newBounds.h).toBeCloseTo(origBounds.h, 2);

    // Direct unit check on decomposePoseMatrix including extreme combined skew fallback
    const extremeMat = poseMatrix({ originMm: [12, 34], rotationDeg: 15, scale: 1, scaleX: 1.5, scaleY: 0.8, skewXDeg: 42, skewYDeg: 42 });
    const dec = decomposePoseMatrix(extremeMat);
    const recon = poseMatrix(dec);
    for (let i = 0; i < 6; i++) {
      expect(recon[i]).toBeCloseTo(extremeMat[i], 2);
    }
  });

  it("P0-3: symbol creation inside a transformed parent uses target-parent coordinates without double-transform", () => {
    let doc = emptyDoc("sym-in-transformed-parent");
    const parentGrp: GroupNode = {
      id: "xform-parent",
      name: "Transformed Parent",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [40, 20],
      rotationDeg: 30,
      scale: 2,
      type: "group",
      children: [],
      panel: null,
    };
    doc = commitAndValidate(doc, insertEdits(doc, parentGrp));

    const childA = makeShape(doc, [10, 5], "rect", 12, 8, { fill: "slot1" });
    doc = commitAndValidate(doc, insertEdits(doc, childA, parentGrp.id));
    const childB = makeShape(doc, [26, 5], "ellipse", 8, 8, { fill: "slot2" });
    doc = commitAndValidate(doc, insertEdits(doc, childB, parentGrp.id));

    const origA = worldBounds(doc, childA.id)!;
    const origB = worldBounds(doc, childB.id)!;
    const origUnion = {
      x: Math.min(origA.x, origB.x),
      y: Math.min(origA.y, origB.y),
      w: Math.max(origA.x + origA.w, origB.x + origB.w) - Math.min(origA.x, origB.x),
      h: Math.max(origA.y + origA.h, origB.y + origB.h) - Math.min(origA.y, origB.y),
    };

    const { symbols, edits } = buildCreateSymbolEdits(
      doc,
      [childA.id, childB.id],
      "sym-local",
      "Local Symbol",
      "inst-local",
    );
    const nextDoc = commitAndValidate({ ...doc, symbols }, edits);
    const inst = nextDoc.nodes["inst-local"] as GroupNode;

    // Instance sits at target-parent local anchor [10, 5], NOT world coords, and symbol dims are unscaled [24, 8]
    expect(inst.originMm).toEqual([10, 5]);
    expect(symbols["sym-local"].widthMm).toBeCloseTo(24, 3);
    expect(symbols["sym-local"].heightMm).toBeCloseTo(8, 3);
    expect((symbols["sym-local"].nodes[childA.id] as ShapeNode).scale).toBe(1);
    expect((symbols["sym-local"].nodes[childA.id] as ShapeNode).rotationDeg).toBe(0);

    const instBounds = worldBounds(nextDoc, inst.id)!;
    expect(instBounds.x).toBeCloseTo(origUnion.x, 2);
    expect(instBounds.y).toBeCloseTo(origUnion.y, 2);
    expect(instBounds.w).toBeCloseTo(origUnion.w, 2);
    expect(instBounds.h).toBeCloseTo(origUnion.h, 2);
  });

  it("P0-4: releasing clipping mask preserves group when it has opacity, repeat, scaleX, flip, blendMode, or symbolRef", () => {
    const cases: Array<{ label: string; patch: Partial<GroupNode> }> = [
      { label: "opacity", patch: { opacity: 0.6 } },
      { label: "repeat", patch: { repeat: { kind: "grid", rows: 1, cols: 2, gapXMm: 10, gapYMm: 0 } } },
      { label: "scaleX", patch: { scaleX: 2 } },
      { label: "flipX", patch: { flipX: true } },
      { label: "blendMode", patch: { blendMode: "multiply" } },
      { label: "visible", patch: { visible: false } },
      { label: "skewXDeg", patch: { skewXDeg: 15 } },
    ];

    for (const tc of cases) {
      let doc = emptyDoc(`release-${tc.label}`);
      const bg = makeShape(doc, [10, 10], "rect", 20, 20, { fill: "slot1" });
      doc = commitAndValidate(doc, insertEdits(doc, bg));
      const mask = makeShape(doc, [12, 12], "ellipse", 12, 12, { fill: "#FFFFFF" });
      doc = commitAndValidate(doc, insertEdits(doc, mask));

      doc = commitAndValidate(doc, buildMakeClippingMaskEdits(doc, [bg.id, mask.id], "mask-grp"));
      const grp = doc.nodes["mask-grp"] as GroupNode;
      doc = commitAndValidate(doc, [{ op: "put", node: { ...grp, ...tc.patch } }]);

      const released = commitAndValidate(doc, buildReleaseClippingMaskEdits(doc, "mask-grp"));
      const kept = released.nodes["mask-grp"] as GroupNode | undefined;
      expect(kept).toBeDefined();
      expect(kept?.clipChildId).toBeUndefined();
      for (const [k, v] of Object.entries(tc.patch)) {
        expect((kept as unknown as Record<string, unknown>)[k]).toEqual(v);
      }
    }
  });

  it("P0-5: detaching a symbol prepends symbol roots before g.children and isolates g.clipChildId in a nested mask group", () => {
    let doc = emptyDoc("detach-zorder-clip");
    const symShape = makeShape(doc, [10, 10], "rect", 15, 15, { fill: "slot1" });
    doc = commitAndValidate(doc, insertEdits(doc, symShape));
    const symRes = buildCreateSymbolEdits(doc, [symShape.id], "sym-bg", "BG Symbol", "inst-clip");
    doc = commitAndValidate({ ...doc, symbols: symRes.symbols }, symRes.edits);

    // Add clipped children directly onto the symbol instance group
    const fg = makeShape(doc, [2, 2], "rect", 12, 12, { fill: "slot2" });
    doc = commitAndValidate(doc, insertEdits(doc, fg, "inst-clip"));
    const clipMask = makeShape(doc, [4, 4], "ellipse", 8, 8, { fill: "#FFFFFF", stroke: "stroke" });
    doc = commitAndValidate(doc, insertEdits(doc, clipMask, "inst-clip"));
    const instWithClip = doc.nodes["inst-clip"] as GroupNode;
    doc = commitAndValidate(doc, [{ op: "put", node: { ...instWithClip, clipChildId: clipMask.id } }]);

    const beforeDisplay = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });

    let seq = 0;
    const detachEdits = buildDetachSymbolEdits(doc, "inst-clip", (base) => `${base}-d${++seq}`);
    const detached = commitAndValidate(doc, detachEdits);

    const outer = detached.nodes["inst-clip"] as GroupNode;
    expect(outer.symbolRef).toBeUndefined();
    expect(outer.clipChildId).toBeUndefined();
    // Symbol root is FIRST (behind), nested clip group is SECOND (in front)
    expect(outer.children).toHaveLength(2);
    expect(detached.nodes[outer.children[0]].type).toBe("shape");
    const nestedClip = detached.nodes[outer.children[1]] as GroupNode;
    expect(nestedClip.type).toBe("group");
    expect(nestedClip.clipChildId).toBe(clipMask.id);
    expect(nestedClip.children).toEqual([fg.id, clipMask.id]);

    // Display list draws detached symbol fill BEFORE clip push, matching live symbol z-order
    const afterDisplay = buildDisplayList(detached, { recolor: recolorSpec, mediaFor: () => null });
    const pathOpsBefore = beforeDisplay.filter((d) => d.op === "path").map((d) => d.fill);
    const pathOpsAfter = afterDisplay.filter((d) => d.op === "path").map((d) => d.fill);
    expect(pathOpsAfter).toEqual(pathOpsBefore);
  });

  it("P0-6: refuses symbolId collision without overwriting existing SymbolDef", () => {
    let doc = emptyDoc("sym-collision");
    const s1 = makeShape(doc, [10, 10], "rect", 10, 10, { fill: "slot1" });
    doc = commitAndValidate(doc, insertEdits(doc, s1));
    const s2 = makeShape(doc, [30, 10], "rect", 10, 10, { fill: "slot2" });
    doc = commitAndValidate(doc, insertEdits(doc, s2));

    const first = buildCreateSymbolEdits(doc, [s1.id], "sym-dup", "Original", "inst-a");
    doc = commitAndValidate({ ...doc, symbols: first.symbols }, first.edits);

    const collision = buildCreateSymbolEdits(doc, [s2.id], "sym-dup", "Overwrite Attempt", "inst-b");
    expect(collision.edits).toEqual([]);
    expect(collision.symbols["sym-dup"].name).toBe("Original");
    expect(doc.nodes[s2.id]).toBeDefined();
  });

  it("P1-2 & P1-3: preserves filtered-out external connectors (validMovedSet) and rejects cross-boundary references", () => {
    let doc = emptyDoc("sym-refs");
    const s1 = makeShape(doc, [10, 10], "rect", 10, 10);
    doc = commitAndValidate(doc, insertEdits(doc, s1));
    const s2 = makeShape(doc, [30, 10], "rect", 10, 10);
    doc = commitAndValidate(doc, insertEdits(doc, s2));
    const s3 = makeShape(doc, [60, 10], "rect", 10, 10);
    doc = commitAndValidate(doc, insertEdits(doc, s3));
    const s4 = makeShape(doc, [80, 10], "rect", 10, 10);
    doc = commitAndValidate(doc, insertEdits(doc, s4));

    // Connector strictly between external s3 and s4
    const extConn = makeConnector(doc, { nodeId: s3.id, port: "E" }, { nodeId: s4.id, port: "W" });
    doc = commitAndValidate(doc, insertEdits(doc, extConn));

    // P1-2: selecting [s1, s2, extConn] filters out extConn without orphaning it from layer roots
    const resKeepExt = buildCreateSymbolEdits(doc, [s1.id, s2.id, extConn.id], "sym-clean", "Clean", "inst-clean");
    expect(resKeepExt.edits.length).toBeGreaterThan(0);
    const cleanDoc = commitAndValidate({ ...doc, symbols: resKeepExt.symbols }, resKeepExt.edits);
    expect(cleanDoc.nodes[extConn.id]).toBeDefined();
    expect(cleanDoc.layers[0].roots).toContain(extConn.id);

    // P1-3a: external connector referencing a node inside the candidate symbol -> rejected
    const crossConn = makeConnector(doc, { nodeId: s1.id, port: "E" }, { nodeId: s3.id, port: "W" });
    const docWithCross = commitAndValidate(doc, insertEdits(doc, crossConn));
    expect(buildCreateSymbolEdits(docWithCross, [s1.id, s2.id], "sym-x1", "X1", "inst-x1").edits).toEqual([]);

    // P1-3b: moved text referencing external pathId -> rejected
    const guidePath = makeVectorPath(doc, [10, 50], [{ x: 0, y: 0 }, { x: 40, y: 0 }]);
    const docWithPath = commitAndValidate(doc, insertEdits(doc, guidePath));
    const pathText: TextNode = { ...makeText(docWithPath, [10, 50], "Curved", 8), pathId: guidePath.id };
    const docWithPathText = commitAndValidate(docWithPath, insertEdits(docWithPath, pathText));
    expect(buildCreateSymbolEdits(docWithPathText, [pathText.id], "sym-x2", "X2", "inst-x2").edits).toEqual([]);
    // External text referencing moved guidePath -> rejected
    expect(buildCreateSymbolEdits(docWithPathText, [guidePath.id], "sym-x3", "X3", "inst-x3").edits).toEqual([]);

    // P1-3c: moved parametric_membrane docking external icon -> rejected
    const ic: IconNode = {
      id: "dock-ic",
      name: "dock-ic",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [dummyCredit.id],
      originMm: [10, 70],
      rotationDeg: 0,
      scale: 1,
      type: "icon",
      iconId: dummyCredit.id,
      widthMm: 8,
      style: "studio",
      overrides: {},
    };
    const mem: ParametricMembraneNode = {
      id: "mem-1",
      name: "mem-1",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 80],
      rotationDeg: 0,
      scale: 1,
      type: "parametric_membrane",
      spine: { start: [0, 0], segments: [{ c1: [10, 0], c2: [20, 0], end: [30, 0] }], closed: false },
      thicknessMm: 4,
      headRadiusMm: 0.8,
      spacingMm: 2,
      head: "slot1",
      tail: "stroke",
      docks: [{ iconId: ic.id, t: 0.5, gapMm: 1, side: "left" }],
    };
    let dockDoc = commitAndValidate(doc, insertEdits(doc, ic));
    dockDoc = commitAndValidate(dockDoc, insertEdits(dockDoc, mem));
    expect(buildCreateSymbolEdits(dockDoc, [mem.id], "sym-mem", "Mem", "inst-mem").edits).toEqual([]);
    expect(buildCreateSymbolEdits(dockDoc, [ic.id], "sym-ic", "Ic", "inst-ic").edits).toEqual([]);

    // P1-3d: scale_bar referencing moved panel -> rejected
    const lpanel: LinkedPanelNode = {
      id: "lp-1",
      name: "LP",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "linked_panel",
      sourceId: "lp-1",
      widthMm: 40,
      heightMm: 30,
    };
    const insLp = insertEdits(doc, lpanel);
    let lpDoc = commitAndValidate(doc, [{ op: "bind", node: lpanel, source: dummySource("lp-1") }, ...insLp.slice(1)]);
    const sb: ScaleBarNode = {
      id: "sb-1",
      name: "sb-1",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      type: "scale_bar",
      panelId: lpanel.id,
      lengthUm: 10,
      unit: "µm",
      corner: "br",
      insetMm: [2, 2],
      ink: "stroke",
      strokePt: 1,
      fontPt: 7,
    };
    lpDoc = commitAndValidate(lpDoc, insertEdits(lpDoc, sb));
    expect(buildCreateSymbolEdits(lpDoc, [lpanel.id], "sym-lp", "LP", "inst-lp").edits).toEqual([]);
  });

  it("P1-4: clears stale clipChildId on old parent group when moving mask child via clip, symbol, or repeat", () => {
    const makeClippedParent = () => {
      let doc = emptyDoc("stale-clip-parent");
      const bg = makeShape(doc, [10, 10], "rect", 30, 30, { fill: "slot1" });
      doc = commitAndValidate(doc, insertEdits(doc, bg));
      const mask = makeShape(doc, [15, 15], "ellipse", 15, 15, { fill: "#FFFFFF", stroke: "stroke" });
      doc = commitAndValidate(doc, insertEdits(doc, mask));
      const other = makeShape(doc, [50, 10], "rect", 15, 15, { fill: "slot2" });
      doc = commitAndValidate(doc, insertEdits(doc, other));
      doc = commitAndValidate(doc, buildMakeClippingMaskEdits(doc, [bg.id, mask.id], "old-mask-grp"));
      return { doc, bg, mask, other };
    };

    // 1. Moving `mask` into a new clipping mask group clears old-mask-grp.clipChildId
    {
      const { doc, mask, other } = makeClippedParent();
      const next = commitAndValidate(doc, buildMakeClippingMaskEdits(doc, [mask.id, other.id], "new-mask-grp"));
      expect((next.nodes["old-mask-grp"] as GroupNode).clipChildId).toBeUndefined();
    }
    // 2. Moving `mask` into a symbol clears old-mask-grp.clipChildId
    {
      const { doc, mask } = makeClippedParent();
      const res = buildCreateSymbolEdits(doc, [mask.id], "sym-mask", "Mask", "inst-mask");
      const next = commitAndValidate({ ...doc, symbols: res.symbols }, res.edits);
      expect((next.nodes["old-mask-grp"] as GroupNode).clipChildId).toBeUndefined();
    }
    // 3. Moving `mask` into a repeat group clears old-mask-grp.clipChildId
    {
      const { doc, mask } = makeClippedParent();
      const next = commitAndValidate(
        doc,
        buildApplyRepeatEdits(doc, [mask.id], { kind: "grid", rows: 1, cols: 3, gapXMm: 8, gapYMm: 0 }, "rep-mask"),
      );
      expect((next.nodes["old-mask-grp"] as GroupNode).clipChildId).toBeUndefined();
    }
  });

  it("P1-5: key-object align and exact-gap distribute drop ancestors/descendants of keyObjectId and nested selection duplicates", () => {
    let doc = emptyDoc("key-hierarchy");
    const grp: GroupNode = {
      id: "grp-a",
      name: "Group A",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [20, 20],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
    };
    doc = commitAndValidate(doc, insertEdits(doc, grp));
    const childKey = makeShape(doc, [5, 5], "rect", 15, 10); // world x: 25..40
    doc = commitAndValidate(doc, insertEdits(doc, childKey, grp.id));
    const other = makeShape(doc, [80, 50], "rect", 10, 10); // world x: 80..90
    doc = commitAndValidate(doc, insertEdits(doc, other));

    // Align with keyObject = childKey while parent `grp` is ALSO selected -> grp must NOT move, childKey 0-delta!
    const alignEdits = buildKeyObjectAlignEdits(doc, [grp.id, childKey.id, other.id], childKey.id, "left");
    expect(alignEdits.some((e) => e.op === "put" && (e.node.id === grp.id || e.node.id === childKey.id))).toBe(false);
    const aligned = commitAndValidate(doc, alignEdits);
    expect(worldBounds(aligned, childKey.id)).toEqual(worldBounds(doc, childKey.id));
    expect(worldBounds(aligned, other.id)!.x).toBeCloseTo(25, 3);

    // Align with keyObject = grp while descendant `childKey` is ALSO selected -> childKey must NOT move!
    const alignEdits2 = buildKeyObjectAlignEdits(doc, [grp.id, childKey.id, other.id], grp.id, "left");
    expect(alignEdits2.some((e) => e.op === "put" && (e.node.id === grp.id || e.node.id === childKey.id))).toBe(false);

    // Exact-gap distribute with keyObject = childKey while parent `grp` is ALSO selected -> childKey 0-delta!
    const distEdits = buildExactGapDistributeEdits(doc, [grp.id, childKey.id, other.id], childKey.id, "x", 6);
    expect(distEdits.some((e) => e.op === "put" && (e.node.id === grp.id || e.node.id === childKey.id))).toBe(false);
    const distributed = commitAndValidate(doc, distEdits);
    expect(worldBounds(distributed, childKey.id)).toEqual(worldBounds(doc, childKey.id));
    expect(worldBounds(distributed, other.id)!.x).toBeCloseTo(46, 3); // 25 + 15 + 6 = 46
  });

  it("P1-6: path repeat excludes its own guide path and any ancestor group containing the guide path", () => {
    let doc = emptyDoc("path-repeat-exclude");
    const bead = makeShape(doc, [10, 10], "ellipse", 4, 4, { fill: "slot1" });
    doc = commitAndValidate(doc, insertEdits(doc, bead));

    const guideGrp: GroupNode = {
      id: "guide-holder",
      name: "Guide Holder",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 40],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
    };
    doc = commitAndValidate(doc, insertEdits(doc, guideGrp));
    const guide = makeVectorPath(doc, [0, 0], [{ x: 0, y: 0 }, { x: 60, y: 0 }], { stroke: "stroke", strokePt: 1 });
    doc = commitAndValidate(doc, insertEdits(doc, guide, guideGrp.id));

    // Selecting [bead, guide, guideGrp] excludes BOTH `guide` and its ancestor `guideGrp`
    const edits = buildApplyRepeatEdits(
      doc,
      [bead.id, guide.id, guideGrp.id],
      { kind: "path", pathId: guide.id, count: 5, alignTangent: true },
      "rep-path-1",
    );
    const next = commitAndValidate(doc, edits);
    const repGrp = next.nodes["rep-path-1"] as GroupNode;
    expect(repGrp.children).toEqual([bead.id]);
    expect(repGrp.repeat).toEqual({ kind: "path", pathId: guide.id, count: 5, alignTangent: true });

    // Selecting ONLY the ancestor group containing the guide path refuses
    expect(
      buildApplyRepeatEdits(
        doc,
        [guideGrp.id],
        { kind: "path", pathId: guide.id, count: 4 },
        "rep-path-bad",
      ),
    ).toEqual([]);
  });

  it("P1-7 & P2-6: CMYK audit & color extraction cover doc.symbols and icon studio slots; recolor respects locked layers/ancestors & updates symbols", () => {
    let doc = emptyDoc("sym-cmyk-and-recolor");
    doc = commitAndValidate(doc, [{ op: "theme", theme: themeFor("okabe-ito") }]);

    // Create a symbol containing neon #00FF00
    const neonInSym = makeShape(doc, [10, 10], "rect", 12, 12, { fill: "#00FF00", stroke: "stroke" });
    doc = commitAndValidate(doc, insertEdits(doc, neonInSym));
    const symRes = buildCreateSymbolEdits(doc, [neonInSym.id], "sym-neon", "Neon Sym", "inst-neon");
    doc = commitAndValidate({ ...doc, symbols: symRes.symbols }, symRes.edits);

    // Icon without explicit overrides inherits studio theme slots
    const studioIcon: IconNode = {
      id: "icon-studio",
      name: "icon-studio",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [dummyCredit.id],
      originMm: [40, 10],
      rotationDeg: 0,
      scale: 1,
      type: "icon",
      iconId: dummyCredit.id,
      widthMm: 12,
      style: "studio",
      overrides: {},
    };
    doc = commitAndValidate(doc, insertEdits(doc, studioIcon));

    // Locked ancestor group & locked layer shapes with #00FF00
    const lockedGrp: GroupNode = {
      id: "locked-parent",
      name: "Locked Parent",
      visible: true,
      locked: true,
      opacity: 1,
      creditIds: [],
      originMm: [60, 10],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
    };
    doc = commitAndValidate(doc, insertEdits(doc, lockedGrp));
    const childInLockedGrp = makeShape(doc, [0, 0], "rect", 10, 10, { fill: "#00FF00" });
    doc = commitAndValidate(doc, insertEdits(doc, childInLockedGrp, lockedGrp.id));

    const shapeInLockedLayer = makeShape(doc, [80, 10], "rect", 10, 10, { fill: "#00FF00" });
    doc = commitAndValidate(doc, [
      { op: "put", node: shapeInLockedLayer },
      {
        op: "layers",
        layers: [
          ...doc.layers,
          { id: "layer-locked", name: "Locked Layer", visible: true, locked: true, roots: [shapeInLockedLayer.id] },
        ],
      },
    ]);

    // 1. Audit finds #00FF00 inside doc.symbols[*].nodes
    const findings = auditDocumentCmykGamut(doc);
    const neonFinding = findings.find((f) => f.hex === "#00FF00");
    expect(neonFinding).toBeDefined();
    expect(neonFinding?.nodeIds).toContain(neonInSym.id);

    // 2. extractDocumentColors includes studio icon's inherited theme slot1 (#0072B2)
    const extracted = extractDocumentColors(doc);
    const slot1Entry = extracted.find((c) => c.hex === "#0072B2");
    expect(slot1Entry?.nodeIds).toContain(studioIcon.id);

    // 3. buildGlobalRecolorWithSymbols skips locked-ancestor & locked-layer nodes, remaps studio icon slot1, and updates symbol!
    const recolorRes = buildGlobalRecolorWithSymbols(doc, {
      "#00FF00": "#009E73",
      "#0072B2": "#CC79A7",
    });
    const nextDoc = commitAndValidate({ ...doc, symbols: recolorRes.symbols }, recolorRes.edits);
    expect((nextDoc.nodes[childInLockedGrp.id] as ShapeNode).fill).toBe("#00FF00"); // skipped (locked ancestor)
    expect((nextDoc.nodes[shapeInLockedLayer.id] as ShapeNode).fill).toBe("#00FF00"); // skipped (locked layer)
    expect((nextDoc.nodes[studioIcon.id] as IconNode).overrides.slot1).toBe("#CC79A7"); // remapped via overrides
    expect((nextDoc.symbols!["sym-neon"].nodes[neonInSym.id] as ShapeNode).fill).toBe("#009E73"); // symbol updated
  });

  it("P1-8, P1-9 & P2-7: smart guides exclude non-panel parent groups, ignore obstructed equal-spacing pairs, guard NaN, and skip hidden nodes", () => {
    let doc = emptyDoc("smart-guide-fixes", "nature-2col", 120);

    // P1-8: child inside a non-panel group must NOT snap to parent group's pre-drag bounds
    const plainGrp: GroupNode = {
      id: "plain-grp",
      name: "Plain Group",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [20, 20],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [],
      panel: null,
    };
    doc = commitAndValidate(doc, insertEdits(doc, plainGrp));
    const child1 = makeShape(doc, [0, 0], "rect", 12, 10); // world x: 20..32
    doc = commitAndValidate(doc, insertEdits(doc, child1, plainGrp.id));
    const child2 = makeShape(doc, [30, 30], "rect", 12, 10); // world x: 50..62 (parent bounds: x=20..62, cx=41)
    doc = commitAndValidate(doc, insertEdits(doc, child2, plainGrp.id));

    // Drag child1 slightly by (+0.6, 0) -> within 1.5 mm of parent left edge (x=20), must NOT snap back to 0!
    const childSnap = computeSmartSnap(doc, [child1.id], [0.6, 0], 1.5);
    expect(childSnap.snappedDeltaMm[0]).toBeCloseTo(0.6, 3);
    expect(childSnap.guides.some((g) => g.targetId === plainGrp.id)).toBe(false);

    // P1-9: equal-spacing must ignore obstructed pairs (A, B) when blocker X sits between A and B
    let spDoc = emptyDoc("equal-spacing-obstructed", "nature-2col", 120);
    const boxA = makeShape(spDoc, [25, 40], "rect", 10, 10); // x: 25..35
    spDoc = commitAndValidate(spDoc, insertEdits(spDoc, boxA));
    const boxX = makeShape(spDoc, [45, 40], "rect", 10, 10); // x: 45..55 (obstructs A..B!)
    spDoc = commitAndValidate(spDoc, insertEdits(spDoc, boxX));
    const boxB = makeShape(spDoc, [65, 40], "rect", 10, 10); // x: 65..75 (A..B gap = 30 obstructed; X..B gap = 10)
    spDoc = commitAndValidate(spDoc, insertEdits(spDoc, boxB));
    // Drag boxM near x=105 (which would match obstructed A..B gap of 30 mm from B's right edge 75 + 30 = 105!)
    const boxM = makeShape(spDoc, [105.5, 40], "rect", 10, 10);
    spDoc = commitAndValidate(spDoc, insertEdits(spDoc, boxM));

    const obsSnap = computeSmartSnap(spDoc, [boxM.id], [-0.2, 0], 1.5);
    // Should NOT produce a 30 mm equal-spacing guide across obstructed pair (A, B)
    expect(obsSnap.equalSpacingGuides.some((g) => Math.abs(g.gapMm - 30) < 0.5)).toBe(false);
    expect(obsSnap.snappedDeltaMm[0]).toBeCloseTo(-0.2, 3);

    // P1-9b: proposed gap between dragged box and neighbor must also be empty
    let spDoc2 = emptyDoc("equal-spacing-proposed-obstructed", "nature-2col", 120);
    const sA = makeShape(spDoc2, [10, 40], "rect", 10, 10); // x: 10..20
    spDoc2 = commitAndValidate(spDoc2, insertEdits(spDoc2, sA));
    const sB = makeShape(spDoc2, [35, 40], "rect", 10, 10); // x: 35..45 (clean 15 mm gap from sA)
    spDoc2 = commitAndValidate(spDoc2, insertEdits(spDoc2, sB));
    const blocker = makeShape(spDoc2, [50, 40], "rect", 4, 10); // x: 50..54 sits inside proposed gap (45..60)!
    spDoc2 = commitAndValidate(spDoc2, insertEdits(spDoc2, blocker));
    const sM = makeShape(spDoc2, [60.4, 40], "rect", 10, 10); // near 45 + 15 = 60
    spDoc2 = commitAndValidate(spDoc2, insertEdits(spDoc2, sM));
    const propObsSnap = computeSmartSnap(spDoc2, [sM.id], [-0.2, 0], 1.5);
    expect(propObsSnap.equalSpacingGuides.some((g) => Math.abs(g.gapMm - 15) < 0.5)).toBe(false);

    // P2-7a: NaN / non-finite proposedDeltaMm returns [0, 0] with empty guides
    expect(computeSmartSnap(spDoc, [boxM.id], [Number.NaN, 2], 1.5)).toEqual({
      snappedDeltaMm: [0, 0],
      guides: [],
      equalSpacingGuides: [],
    });

    // P2-7b: measureAltHoverDistances skips hidden nodes and hidden layers
    const hiddenNode: ShapeNode = { ...makeShape(spDoc, [120, 40], "rect", 10, 10), visible: false };
    spDoc = commitAndValidate(spDoc, insertEdits(spDoc, hiddenNode));
    expect(measureAltHoverDistances(spDoc, [hiddenNode.id], null)).toEqual([]);
    const hoverHidden = measureAltHoverDistances(spDoc, [boxA.id], hiddenNode.id);
    expect(hoverHidden.every((r) => r.targetId !== hiddenNode.id)).toBe(true);

    const hiddenLayerNode = makeShape(spDoc, [140, 40], "rect", 10, 10);
    spDoc = commitAndValidate(spDoc, [
      { op: "put", node: hiddenLayerNode },
      {
        op: "layers",
        layers: [
          ...spDoc.layers,
          { id: "layer-hidden", name: "Hidden", visible: false, locked: false, roots: [hiddenLayerNode.id] },
        ],
      },
    ]);
    expect(measureAltHoverDistances(spDoc, [hiddenLayerNode.id], null)).toEqual([]);
  });

  it("P2-1 & P2-2: CMYK soft-proofing is monotonic for yellow (#FFEC00 -> #FFFF00) and keeps all 6 press primaries in-gamut", () => {
    const proofChroma = (hex: string) => {
      const proof = simulateCmykSoftProof(hex);
      const [, a, b] = hexToOklab(proof.proofHex);
      return Math.hypot(a, b);
    };

    // #FFFF00 proof chroma must be >= #FFEC00 proof chroma (never muddy pale cream!)
    expect(proofChroma("#FFFF00")).toBeGreaterThanOrEqual(proofChroma("#FFEC00"));

    // All 6 primary/secondary press inks are strictly in-gamut
    for (const primary of ["#E32420", "#FFEC00", "#009944", "#009FE3", "#2B3990", "#E5007E"]) {
      const res = simulateCmykSoftProof(primary);
      expect(res.outOfGamut).toBe(false);
      expect(res.deltaE).toBe(0);
      expect(res.proofHex).toBe(primary);
    }
  });

  it("P2-4 & P2-5: sanitizeRepeat enforces rows*cols<=256 and finite clamped bounds; cleanLabel preserves emoji surrogate pairs", () => {
    let doc = emptyDoc("repeat-and-emoji");
    const bead = makeShape(doc, [10, 10], "ellipse", 4, 4, { fill: "slot1" });
    doc = commitAndValidate(doc, insertEdits(doc, bead));

    // Grid rows=32, cols=32 would be 1024 (> 256) and out-of-range gaps; sanitizeRepeat clamps safely
    const gridDoc = commitAndValidate(
      doc,
      buildApplyRepeatEdits(
        doc,
        [bead.id],
        { kind: "grid", rows: 32, cols: 32, gapXMm: 5000, gapYMm: -5000 },
        "rep-clamp-grid",
      ),
    );
    const gridRep = (gridDoc.nodes["rep-clamp-grid"] as GroupNode).repeat;
    expect(gridRep).toEqual({ kind: "grid", rows: 32, cols: 8, gapXMm: 1000, gapYMm: -1000 });

    // Radial NaN count & extreme startAngleDeg sanitize cleanly and pass validateDoc
    const radialDoc = commitAndValidate(
      gridDoc,
      buildApplyRepeatEdits(
        gridDoc,
        ["rep-clamp-grid"],
        { kind: "radial", count: Number.NaN, radiusMm: Number.NaN, startAngleDeg: 720 },
        "unused",
      ),
    );
    const radialRep = (radialDoc.nodes["rep-clamp-grid"] as GroupNode).repeat;
    expect(radialRep).toEqual({ kind: "radial", count: 2, radiusMm: 0, startAngleDeg: 360 });

    // P2-5: 130 emoji characters (each is a UTF-16 surrogate pair) truncated to 120 code points with zero lone surrogates
    const longEmojiName = "🧬".repeat(130);
    const ab = addArtboardSpec(doc, "nature-1col", longEmojiName);
    expect([...ab.name]).toHaveLength(120);
    // Verify no unpaired high/low UTF-16 surrogates exist
    expect(ab.name).toBe("🧬".repeat(120));
    validateDoc({ ...doc, artboards: [ab] });
  });
});
