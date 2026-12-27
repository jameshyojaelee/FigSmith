import { describe, expect, it } from "vitest";
import { runReviewer } from "../audit/reviewer";
import { deltaE2000, hexToLab, isGreen, isRed, simulateHex } from "../color/color";
import {
  upgradeDraftDocument,
  upgradeDraftSvgString,
  verifyDataCoordinateLock,
} from "../interop/draftUpgrader";
import { emptyDoc, insertEdits, makePanel, makeShape, makeText, makeVectorPath } from "../scene/factory";
import { JOURNAL_SPECS } from "../scene/registry";
import { applyEdits } from "../scene/store";
import type { FigSmithDocV1, ShapeNode, TextNode, VectorPathNode } from "../scene/types";
import { validateDoc } from "../scene/validate";
import { commitProposalBranch } from "../state/ghostDiff";

const noCredit = () => undefined;

const OKABE_ITO_SET = new Set([
  "#0072B2",
  "#D55E00",
  "#009E73",
  "#CC79A7",
  "#E69F00",
  "#56B4E9",
]);

/**
 * Realistic messy matplotlib / ggplot2 SVG draft:
 * - Full-bleed white backdrop + ggplot2 #EBEBEB plot background rect
 * - Horizontal & vertical pale gray / white interior gridlines
 * - 4-sided box spines (left, bottom, redundant top, redundant right)
 * - Problematic red (#FF0000) vs green (#00AA00) scatter circles & curve path
 * - Tiny 5 pt axis/gene labels + large 14 pt title
 * - Biological nomenclature tokens (TP53, in vivo, Trp53, E. coli)
 */
const MESSY_GGPLOT_SVG = `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="160mm" height="100mm" viewBox="0 0 160 100">
  <rect id="artboard-bg" x="0" y="0" width="160" height="100" fill="#FFFFFF" stroke="none"/>
  <rect id="panel-bg" x="20" y="14" width="120" height="68" fill="#EBEBEB" stroke="none"/>
  <g id="gridlines">
    <line id="grid-h1" x1="20" y1="31" x2="140" y2="31" stroke="#FFFFFF" stroke-width="0.6"/>
    <line id="grid-h2" x1="20" y1="48" x2="140" y2="48" stroke="#CCCCCC" stroke-width="0.6"/>
    <line id="grid-h3" x1="20" y1="65" x2="140" y2="65" stroke="#DDDDDD" stroke-width="0.6"/>
    <line id="grid-v1" x1="50" y1="14" x2="50" y2="82" stroke="#E5E5E5" stroke-width="0.5"/>
    <line id="grid-v2" x1="80" y1="14" x2="80" y2="82" stroke="#E5E5E5" stroke-width="0.5"/>
    <line id="grid-v3" x1="110" y1="14" x2="110" y2="82" stroke="#E5E5E5" stroke-width="0.5"/>
  </g>
  <g id="axes">
    <line id="spine-left" x1="20" y1="14" x2="20" y2="82" stroke="#1E293B" stroke-width="0.25"/>
    <line id="spine-bottom" x1="20" y1="82" x2="140" y2="82" stroke="#1E293B" stroke-width="0.25"/>
    <line id="spine-top" x1="20" y1="14" x2="140" y2="14" stroke="#1E293B" stroke-width="0.25"/>
    <line id="spine-right" x1="140" y1="14" x2="140" y2="82" stroke="#1E293B" stroke-width="0.25"/>
  </g>
  <g id="data-series">
    <circle id="pt-wt-1" cx="35" cy="68" r="1.8" fill="#00AA00" stroke="#000000" stroke-width="0.2"/>
    <circle id="pt-wt-2" cx="62" cy="54" r="1.8" fill="#00AA00" stroke="#000000" stroke-width="0.2"/>
    <circle id="pt-wt-3" cx="95" cy="41" r="1.8" fill="#00AA00" stroke="#000000" stroke-width="0.2"/>
    <circle id="pt-mut-1" cx="40" cy="44" r="1.8" fill="#FF0000" stroke="#000000" stroke-width="0.2"/>
    <circle id="pt-mut-2" cx="76" cy="30" r="1.8" fill="#FF0000" stroke="#000000" stroke-width="0.2"/>
    <circle id="pt-mut-3" cx="118" cy="22" r="1.8" fill="#FF0000" stroke="#000000" stroke-width="0.2"/>
    <path id="fit-curve-red" d="M 35 68 L 62 54 L 95 41 L 125 28" fill="none" stroke="#FF0000" stroke-width="0.7"/>
    <path id="fit-curve-green" d="M 35 72 L 62 63 L 95 55 L 125 49" fill="none" stroke="#00AA00" stroke-width="0.7"/>
  </g>
  <g id="labels">
    <text id="plot-title" x="80" y="9" text-anchor="middle" font-family="DejaVu Sans" font-size="14pt" fill="#111827">TP53 expression in vivo</text>
    <text id="xlab" x="80" y="94" text-anchor="middle" font-family="Helvetica" font-size="5pt" fill="#000000">Dose (nM) in E. coli</text>
    <text id="ylab" x="10" y="50" text-anchor="middle" font-family="Arial" font-size="5pt" fill="#000000">Trp53 mRNA fold change</text>
    <text id="tick-0" x="20" y="88" text-anchor="middle" font-size="5pt" fill="#000000">0</text>
    <text id="tick-1" x="140" y="88" text-anchor="middle" font-size="5pt" fill="#000000">100</text>
  </g>
</svg>`;

describe("One-Click Draft Upgrader & DataCoordinateLock", () => {
  it("upgrades a messy ggplot2/matplotlib SVG with 0.000 mm DataCoordinateLock drift and valid ProposalBranch", () => {
    const result = upgradeDraftSvgString(MESSY_GGPLOT_SVG, "messy_ggplot.svg");

    // 1. Strict schema validity (0 errors)
    expect(() => validateDoc(result.upgradedDoc)).not.toThrow();

    // 2. DataCoordinateLock zero-drift invariant
    expect(result.lockReport.lockedNodeIds.length).toBeGreaterThanOrEqual(8); // 6 scatter points + 2 curves
    expect(result.lockReport.verifiedZeroDrift).toBe(true);
    expect(result.lockReport.maxDriftMm).toBe(0);

    // 3. Chartjunk stripped: 2 backdrop rects + 6 gridlines + 2 top/right spines = 10
    expect(result.chartjunkRemovedCount).toBe(10);
    const remainingNodes = Object.values(result.upgradedDoc.nodes);
    const remainingNames = new Set(remainingNodes.map((n) => n.name));
    expect(remainingNames.has("artboard-bg")).toBe(false);
    expect(remainingNames.has("panel-bg")).toBe(false);
    expect(remainingNames.has("grid-h1")).toBe(false);
    expect(remainingNames.has("grid-h2")).toBe(false);
    expect(remainingNames.has("grid-v1")).toBe(false);
    expect(remainingNames.has("spine-top")).toBe(false);
    expect(remainingNames.has("spine-right")).toBe(false);
    // Left and bottom spines MUST survive!
    expect(remainingNames.has("spine-left")).toBe(true);
    expect(remainingNames.has("spine-bottom")).toBe(true);

    // 4. Red/Green clash remapped to Okabe-Ito, neutral inks untouched
    expect(result.colorsRemappedCount).toBeGreaterThanOrEqual(8);
    expect(result.upgradedDoc.theme.paletteId).toBe("okabe-ito");

    const scatterNodes = remainingNodes.filter(
      (n): n is ShapeNode => n.type === "shape" && n.kind === "ellipse",
    );
    expect(scatterNodes).toHaveLength(6);
    const scatterFills = new Set(scatterNodes.map((n) => n.fill));
    expect(scatterFills.size).toBe(2);
    for (const fill of scatterFills) {
      expect(fill).not.toBe("#FF0000");
      expect(fill).not.toBe("#00AA00");
      expect(OKABE_ITO_SET.has(fill ?? "")).toBe(true);
      expect(isRed(fill!)).toBe(false);
      expect(isGreen(fill!)).toBe(false);
    }
    // Neutral strokes (#000000) on scatter points & axis spines (#1E293B) must NOT be remapped
    for (const pt of scatterNodes) {
      expect(pt.stroke).toBe("#000000");
    }
    const leftSpine = remainingNodes.find((n) => n.name === "spine-left") as ShapeNode;
    expect(leftSpine.stroke).toBe("#1E293B");
    expect(leftSpine.strokePt).toBeGreaterThanOrEqual(0.5);

    // Verify CVD separation of remapped series fills under protanopia & deuteranopia
    const [c1, c2] = Array.from(scatterFills) as [string, string];
    expect(deltaE2000(hexToLab(simulateHex("protanopia", c1)), hexToLab(simulateHex("protanopia", c2)))).toBeGreaterThan(20);
    expect(deltaE2000(hexToLab(simulateHex("deuteranopia", c1)), hexToLab(simulateHex("deuteranopia", c2)))).toBeGreaterThan(20);

    // 5. Typography floor >= 7.5 pt, Arimo font family, never shrinks 14 pt title, bioTypeset auto-enabled
    expect(result.labelsUpgradedCount).toBeGreaterThanOrEqual(5);
    const texts = remainingNodes.filter((n): n is TextNode => n.type === "text");
    for (const t of texts) {
      expect(t.fontPt).toBeGreaterThanOrEqual(7.5);
      expect(t.fontFamily).toBe("Arimo");
    }

    const titleNode = texts.find((t) => t.name === "plot-title")!;
    expect(titleNode.fontPt).toBeCloseTo(14, 1); // never shrunk
    expect(titleNode.bioTypeset).toBe(true);
    expect(titleNode.speciesMode).toBe("human_hgnc");
    expect(titleNode.runs[0].ink).toBe("#111827"); // neutral ink preserved

    const xlabNode = texts.find((t) => t.name === "xlab")!;
    expect(xlabNode.fontPt).toBeGreaterThanOrEqual(7.5);
    expect(xlabNode.bioTypeset).toBe(true);
    expect(xlabNode.speciesMode).toBe("bacterial");

    const ylabNode = texts.find((t) => t.name === "ylab")!;
    expect(ylabNode.fontPt).toBeGreaterThanOrEqual(7.5);
    expect(ylabNode.bioTypeset).toBe(true);
    expect(ylabNode.speciesMode).toBe("mouse_mgi");

    // 6. Nature-2col journal width & crisp lowercase bold panel badge "a"
    expect(result.upgradedDoc.journalPreset).toBe("nature-2col");
    expect(result.upgradedDoc.artboard.widthMm).toBe(JOURNAL_SPECS["nature-2col"].widthMm);
    const badge = texts.find((t) => t.runs.map((r) => r.text).join("") === "a");
    expect(badge).toBeDefined();
    expect(badge!.runs[0].bold).toBe(true);
    expect(badge!.originMm[0]).toBeGreaterThanOrEqual(4);

    // 7. Ghost Visual Diff ProposalBranch has real hunks and commits cleanly
    expect(result.proposal.report.hunks.length).toBeGreaterThan(0);
    expect(result.proposal.acceptedHunkIds.length).toBeGreaterThan(0);
    const committed = commitProposalBranch(result.proposal);
    expect(() => validateDoc(committed.doc)).not.toThrow();
    expect(committed.appliedCount).toBe(result.proposal.acceptedHunkIds.length);

    // 8. Reviewer #2 preflight has zero FIG-001 (small type) and zero FIG-004 (red/green CVD) errors
    const review = runReviewer(
      result.upgradedDoc,
      1,
      { format: "pdf", dpi: 600 },
      { hasMedia: () => true },
    );
    expect(review.errors.filter((e) => e.rule === "FIG-001")).toHaveLength(0);
    expect(review.errors.filter((e) => e.rule === "FIG-004")).toHaveLength(0);
    expect(result.changesSummary.length).toBeGreaterThanOrEqual(4);
  });

  it("enforces Science/Cell uppercase badges and PLOS 8 pt preset font floor", () => {
    const scienceRes = upgradeDraftSvgString(MESSY_GGPLOT_SVG, "fig2.svg", {
      preset: "science-2col",
    });
    expect(() => validateDoc(scienceRes.upgradedDoc)).not.toThrow();
    expect(scienceRes.upgradedDoc.artboard.widthMm).toBe(JOURNAL_SPECS["science-2col"].widthMm);
    expect(scienceRes.lockReport.verifiedZeroDrift).toBe(true);
    expect(scienceRes.lockReport.maxDriftMm).toBe(0);
    const scienceTexts = Object.values(scienceRes.upgradedDoc.nodes).filter(
      (n): n is TextNode => n.type === "text",
    );
    const scienceBadge = scienceTexts.find((t) => t.runs.map((r) => r.text).join("") === "A");
    expect(scienceBadge).toBeDefined();
    expect(scienceBadge!.runs[0].bold).toBe(true);

    const plosRes = upgradeDraftSvgString(MESSY_GGPLOT_SVG, "fig3.svg", {
      preset: "plos-pace",
      minFontPt: 7.5, // PLOS minFontPt is 8 -> must upgrade to >= 8 pt!
    });
    expect(() => validateDoc(plosRes.upgradedDoc)).not.toThrow();
    expect(plosRes.upgradedDoc.artboard.widthMm).toBe(JOURNAL_SPECS["plos-pace"].widthMm);
    for (const n of Object.values(plosRes.upgradedDoc.nodes)) {
      if (n.type === "text") {
        expect(n.fontPt).toBeGreaterThanOrEqual(8);
      }
    }
  });

  it("remaps matplotlib (#D62728/#2CA02C), ggplot2 (#F8766D/#00BA38), and Set1 (#E41A1C/#4DAF4A) clashes deterministically", () => {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="120mm" height="80mm" viewBox="0 0 120 80">
      <circle id="mpl-r" cx="20" cy="40" r="2" fill="#D62728"/>
      <circle id="mpl-g" cx="35" cy="40" r="2" fill="#2CA02C"/>
      <circle id="gg-r" cx="50" cy="40" r="2" fill="#F8766D"/>
      <circle id="gg-g" cx="65" cy="40" r="2" fill="#00BA38"/>
      <circle id="set1-r" cx="80" cy="40" r="2" fill="#E41A1C"/>
      <circle id="set1-g" cx="95" cy="40" r="2" fill="#4DAF4A"/>
    </svg>`;
    const res = upgradeDraftSvgString(svg, "palettes.svg");
    expect(() => validateDoc(res.upgradedDoc)).not.toThrow();
    expect(res.colorsRemappedCount).toBe(6);
    expect(res.lockReport.verifiedZeroDrift).toBe(true);
    expect(res.lockReport.maxDriftMm).toBe(0);

    const circles = Object.values(res.upgradedDoc.nodes).filter(
      (n): n is ShapeNode => n.type === "shape" && n.kind === "ellipse",
    );
    for (const c of circles) {
      expect(OKABE_ITO_SET.has(c.fill ?? "")).toBe(true);
    }
  });

  it("strictly detects coordinate, anchor, scale, or deletion drift in verifyDataCoordinateLock", () => {
    const base = emptyDoc("lock-test", "nature-2col", 100);
    const dot = makeShape(base, [30, 45], "ellipse", 2.4, 2.4, { fill: "#FF0000", stroke: "#000000", strokePt: 0.5 });
    const curve = makeVectorPath(
      base,
      [20, 60],
      [
        { x: 0, y: 0 },
        { x: 30, y: -15 },
        { x: 60, y: -32 },
      ],
      { stroke: "#00AA00", strokePt: 1, fill: null },
    );
    let doc: FigSmithDocV1 = applyEdits(base, insertEdits(base, dot), noCredit);
    doc = applyEdits(doc, insertEdits(doc, curve), noCredit);

    const res = upgradeDraftDocument(doc);
    expect(res.lockReport.lockedNodeIds).toContain(dot.id);
    expect(res.lockReport.lockedNodeIds).toContain(curve.id);
    expect(res.lockReport.verifiedZeroDrift).toBe(true);
    expect(res.lockReport.maxDriftMm).toBe(0);

    // Case 1: Tamper with a scatter point's originMm by 0.25 mm
    const movedDoc = structuredClone(res.upgradedDoc);
    (movedDoc.nodes[dot.id] as ShapeNode).originMm = [30.25, 45];
    const movedReport = verifyDataCoordinateLock(doc, movedDoc, res.lockReport.lockedNodeIds);
    expect(movedReport.verifiedZeroDrift).toBe(false);
    expect(movedReport.maxDriftMm).toBeCloseTo(0.25, 5);

    // Case 2: Tamper with a vector_path anchor coordinate by 0.1 mm
    const anchorDoc = structuredClone(res.upgradedDoc);
    (anchorDoc.nodes[curve.id] as VectorPathNode).anchors[1].y = -15.1;
    const anchorReport = verifyDataCoordinateLock(doc, anchorDoc, res.lockReport.lockedNodeIds);
    expect(anchorReport.verifiedZeroDrift).toBe(false);
    expect(anchorReport.maxDriftMm).toBeCloseTo(0.1, 5);

    // Case 3: Tamper with a locked node's scale
    const scaledDoc = structuredClone(res.upgradedDoc);
    (scaledDoc.nodes[dot.id] as ShapeNode).scale = 1.05;
    const scaledReport = verifyDataCoordinateLock(doc, scaledDoc, res.lockReport.lockedNodeIds);
    expect(scaledReport.verifiedZeroDrift).toBe(false);
    expect(scaledReport.maxDriftMm).toBeGreaterThan(0);

    // Case 4: Delete a locked data node
    const deletedDoc = structuredClone(res.upgradedDoc);
    delete deletedDoc.nodes[dot.id];
    const deletedReport = verifyDataCoordinateLock(doc, deletedDoc, res.lockReport.lockedNodeIds);
    expect(deletedReport.verifiedZeroDrift).toBe(false);
    expect(deletedReport.maxDriftMm).toBe(Number.POSITIVE_INFINITY);
  });

  it("honors stripChartjunk: false, applyOkabeIto: false, and explicit speciesMode overrides", () => {
    const res = upgradeDraftSvgString(MESSY_GGPLOT_SVG, "preserve.svg", {
      stripChartjunk: false,
      applyOkabeIto: false,
      speciesMode: "mouse_mgi",
      minFontPt: 9,
    });
    expect(() => validateDoc(res.upgradedDoc)).not.toThrow();
    expect(res.chartjunkRemovedCount).toBe(0);
    expect(res.colorsRemappedCount).toBe(0);
    expect(res.lockReport.verifiedZeroDrift).toBe(true);
    expect(res.lockReport.maxDriftMm).toBe(0);

    const names = new Set(Object.values(res.upgradedDoc.nodes).map((n) => n.name));
    expect(names.has("panel-bg")).toBe(true);
    expect(names.has("grid-h1")).toBe(true);

    const titleNode = Object.values(res.upgradedDoc.nodes).find(
      (n): n is TextNode => n.type === "text" && n.name === "plot-title",
    )!;
    expect(titleNode.bioTypeset).toBe(true);
    expect(titleNode.speciesMode).toBe("mouse_mgi");

    const xlab = Object.values(res.upgradedDoc.nodes).find(
      (n): n is TextNode => n.type === "text" && n.name === "xlab",
    )!;
    expect(xlab.fontPt).toBeGreaterThanOrEqual(9);
  });

  it("upgrades multi-panel FigSmithDocV1 documents while locking visualRole === 'focal' nodes", () => {
    let doc = emptyDoc("multi-panel-draft", "biorxiv", 110);
    const p1 = makePanel(doc, [6, 6], 80, 90, "A");
    doc = applyEdits(doc, insertEdits(doc, p1), noCredit);
    const p2 = makePanel(doc, [92, 6], 80, 90, "B");
    doc = applyEdits(doc, insertEdits(doc, p2), noCredit);

    const focalMarker = makeShape(doc, [25, 40], "rect", 12, 18, { fill: "#FF0000", stroke: "#000000", strokePt: 0.5 });
    focalMarker.visualRole = "focal";
    doc = applyEdits(doc, insertEdits(doc, focalMarker, p1.id), noCredit);

    const label = makeText(doc, [10, 80], "BRCA1 vs control in vitro", 5);
    doc = applyEdits(doc, insertEdits(doc, label, p2.id), noCredit);

    const res = upgradeDraftDocument(doc, { preset: "nature-2col" });
    expect(() => validateDoc(res.upgradedDoc)).not.toThrow();

    // Panel badges normalized to Nature lowercase a, b
    const upgP1 = res.upgradedDoc.nodes[p1.id];
    const upgP2 = res.upgradedDoc.nodes[p2.id];
    expect(upgP1.type === "group" && upgP1.panel?.letter).toBe("a");
    expect(upgP2.type === "group" && upgP2.panel?.letter).toBe("b");

    // Focal node is locked with 0 drift, and its red fill is remapped to Okabe-Ito
    expect(res.lockReport.lockedNodeIds).toContain(focalMarker.id);
    expect(res.lockReport.verifiedZeroDrift).toBe(true);
    expect(res.lockReport.maxDriftMm).toBe(0);
    const upgFocal = res.upgradedDoc.nodes[focalMarker.id] as ShapeNode;
    expect(OKABE_ITO_SET.has(upgFocal.fill ?? "")).toBe(true);

    // BRCA1 label upgraded
    const upgLabel = res.upgradedDoc.nodes[label.id] as TextNode;
    expect(upgLabel.fontPt).toBeGreaterThanOrEqual(7.5);
    expect(upgLabel.fontFamily).toBe("Arimo");
    expect(upgLabel.bioTypeset).toBe(true);
    expect(upgLabel.speciesMode).toBe("human_hgnc");
  });

  it("handles pt-unit matplotlib SVGs with path gridlines, reversed lines, and Mus musculus labels", () => {
    const mplPtSvg = `<svg xmlns="http://www.w3.org/2000/svg" width="432pt" height="288pt" viewBox="0 0 432 288">
      <rect x="0" y="0" width="432" height="288" fill="#FFFFFF"/>
      <rect x="54" y="36" width="335" height="216" fill="#F0F0F0"/>
      <path id="mpl-grid-1" d="M 54 108 L 389 108" fill="none" stroke="#DDDDDD" stroke-width="0.8"/>
      <path id="mpl-grid-2" d="M 54 180 L 389 180" fill="none" stroke="#CCCCCC" stroke-width="0.8"/>
      <line id="rev-bottom-spine" x1="389" y1="252" x2="54" y2="252" stroke="#000000" stroke-width="0.8"/>
      <line id="rev-left-spine" x1="54" y1="252" x2="54" y2="36" stroke="#000000" stroke-width="0.8"/>
      <line id="top-spine" x1="54" y1="36" x2="389" y2="36" stroke="#000000" stroke-width="0.8"/>
      <line id="right-spine" x1="389" y1="36" x2="389" y2="252" stroke="#000000" stroke-width="0.8"/>
      <path id="curve-a" d="M 70 220 C 120 180 200 120 350 70" fill="none" stroke="#D62728" stroke-width="1.5"/>
      <path id="curve-b" d="M 70 230 C 140 210 230 190 350 150" fill="none" stroke="#2CA02C" stroke-width="1.5"/>
      <text id="species-label" x="220" y="274" text-anchor="middle" font-size="6pt" fill="#000000">Kras survival in Mus musculus</text>
    </svg>`;

    const res = upgradeDraftSvgString(mplPtSvg, "matplotlib_km.svg", { preset: "cell-2col" });
    expect(() => validateDoc(res.upgradedDoc)).not.toThrow();
    expect(res.upgradedDoc.artboard.widthMm).toBe(JOURNAL_SPECS["cell-2col"].widthMm);
    expect(res.lockReport.lockedNodeIds.length).toBeGreaterThanOrEqual(2);
    expect(res.lockReport.verifiedZeroDrift).toBe(true);
    expect(res.lockReport.maxDriftMm).toBe(0);
    // 2 background rects + 2 path gridlines + 2 top/right spines = 6 chartjunk elements
    expect(res.chartjunkRemovedCount).toBe(6);
    expect(res.colorsRemappedCount).toBe(2);

    const speciesText = Object.values(res.upgradedDoc.nodes).find(
      (n): n is TextNode => n.type === "text" && n.name === "species-label",
    )!;
    expect(speciesText.fontPt).toBeGreaterThanOrEqual(7.5);
    expect(speciesText.bioTypeset).toBe(true);
    expect(speciesText.speciesMode).toBe("mouse_mgi");

    // Verify ProposalBranch commits cleanly
    const committed = commitProposalBranch(res.proposal);
    expect(() => validateDoc(committed.doc)).not.toThrow();
  });
});
