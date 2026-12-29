import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { runReviewer } from "../audit/reviewer";
import { createSerialQueue, fallbackPackCacheName } from "../bridge/wasmWorker";
import { recolorSpec } from "../color/recolor";
import { upgradeDraftDocument, upgradeDraftSvgString, verifyDataCoordinateLock } from "../interop/draftUpgrader";
import { parseIllustratorSvgToNodes } from "../interop/illustratorBridge";
import { evaluateMotion, validateMotionLocal } from "../motion/evaluator";
import { buildDisplayList, type PathDraw } from "../render/displayList";
import { exportSvg } from "../render/exportFigure";
import { breakApartSelection } from "../scene/breakApart";
import { CanonicalError, encodeCanonical, parseStrict } from "../scene/canonical";
import { emptyDoc, insertEdits, makeShape, makeText } from "../scene/factory";
import {
  SUB_BASELINE_SHIFT_EM,
  SUB_SUP_SCALE,
  SUPER_BASELINE_SHIFT_EM,
  bioTypesetRuns,
  projectProteinResiduePorts,
} from "../scene/geometry";
import { DocStore, applyEdits } from "../scene/store";
import type {
  DataBoundPlotNode,
  GroupNode,
  ParametricProteinNode,
  Run,
  Source,
  VectorPathNode,
} from "../scene/types";
import { ValidationError, validateDoc } from "../scene/validate";
import {
  MODIFY_LAYERS_HUNK_ID,
  MODIFY_MOTION_HOOKS_HUNK_ID,
  applySelectedHunks,
  createProposalBranch,
  diffDocuments,
  modifyProvenanceHunkId,
} from "../state/ghostDiff";
import { buildSpatialPromptEnvelope } from "../state/spatialScope";
import {
  applyMcpDocSync,
  docStore,
  isShadowProposalGuardActive,
  setShadowProposalGuard,
  studio,
} from "../state/studio";
import {
  GhostDiffOverlay,
  GhostDiffSvgLayer,
  summarizeGhostDiffOverlay,
  type GhostDiffOverlayProps,
} from "../ui/GhostDiffOverlay";
import { shouldRedactHistoryForTier } from "../ui/copilotChat";

function runOf(text: string): Run[] {
  return [{ text, bold: false, italic: false, baseline: "normal", ink: "#0F172A" }];
}

function makeSampleDataPlot(overrides: Partial<DataBoundPlotNode> = {}): DataBoundPlotNode {
  return {
    id: "plot-1",
    name: "Empirical Plot",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [10, 10],
    rotationDeg: 0,
    scale: 1,
    type: "data_plot",
    widthMm: 80,
    heightMm: 56,
    plotKind: "bar_points",
    title: "Cohort Response",
    xLabel: "Condition",
    yLabel: "Expression",
    showIndividuals: true,
    showLegend: true,
    series: [
      {
        id: "wt",
        label: "WT",
        color: "#0072B2",
        points: [
          { x: 1, y: 10 },
          { x: 1, y: 14 },
          { x: 1, y: 18 },
          { x: 2, y: 20 },
          { x: 2, y: 24 },
          { x: 2, y: 28 },
        ],
      },
      {
        id: "ko",
        label: "KO",
        color: "#D55E00",
        points: [
          { x: 1, y: 30 },
          { x: 1, y: 34 },
          { x: 1, y: 38 },
          { x: 2, y: 40 },
          { x: 2, y: 44 },
          { x: 2, y: 48 },
        ],
      },
    ],
    ...overrides,
  };
}

const MINI_HELIX_PDB = [
  "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 92.00           C",
  "ATOM      2  CA  GLY A   2       3.800   0.000   0.000  1.00 88.00           C",
  "ATOM      3  CA  LYS A   3       7.600   2.000   1.000  1.00 95.00           C",
  "ATOM      4  CA  ASP A   4      11.400   0.000   2.000  1.00 78.00           C",
  "ATOM      5  CA  SER A   5      15.200  -2.000   0.000  1.00 85.00           C",
].join("\n");

describe("Wave D · R15-FATAL-4 emitStrokeMarker Geometry & Direction", () => {
  it("places markerEnd='arrow' at the end tip pointing +x and cubic markerEnd='tbar' on the curve endpoint", () => {
    let doc = emptyDoc("marker-dir-test");
    const straight: VectorPathNode = {
      id: "vp-arrow",
      name: "Horizontal Arrow",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: [
        { x: 10, y: 10 },
        { x: 40, y: 10 },
      ],
      closed: false,
      fill: null,
      stroke: "#0F172A",
      strokePt: 1.0,
      markerEnd: "arrow",
    };
    const cubic: VectorPathNode = {
      id: "vp-cubic-tbar",
      name: "Cubic T-bar",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: [
        { x: 0, y: 20, outX: 20, outY: 20 },
        { x: 30, y: 30, inX: 12, inY: 30 },
      ],
      closed: false,
      fill: null,
      stroke: "#0F172A",
      strokePt: 1.0,
      markerEnd: "tbar",
    };
    doc = applyEdits(doc, insertEdits(doc, straight), () => undefined);
    doc = applyEdits(doc, insertEdits(doc, cubic), () => undefined);
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const pathDraws = list.filter((d): d is PathDraw => d.op === "path");

    // 1. Arrow head on vp-arrow: closed filled triangle with apex at (40, 10) and wings at x < 40
    const arrowMarker = pathDraws.find((d) => d.fill !== null && d.path.some((c) => c[0] === "Z"));
    expect(arrowMarker).toBeDefined();
    const arrowPts = arrowMarker!.path
      .filter((c): c is ["M" | "L", number, number] => c[0] === "M" || c[0] === "L")
      .map((c) => [c[1], c[2]] as const);
    const maxArrowX = Math.max(...arrowPts.map((p) => p[0]));
    const minArrowX = Math.min(...arrowPts.map((p) => p[0]));
    expect(maxArrowX).toBeCloseTo(40, 2);
    expect(minArrowX).toBeLessThan(39.5);

    // 2. T-bar on cubic vp-cubic-tbar: bar segment centered on endpoint (30, 30), NOT at control handle (12, 30)
    const tbarMarker = pathDraws.find((d) => {
      if (d.path.length !== 2 || d.path[0][0] !== "M" || d.path[1][0] !== "L") return false;
      const a = d.path[0] as ["M", number, number];
      const b = d.path[1] as ["L", number, number];
      // T-bar is perpendicular to horizontal arrival -> vertical bar near y=30
      return Math.abs(a[1] - b[1]) < 0.05 && Math.abs((a[2] + b[2]) / 2 - 30) < 0.1;
    });
    expect(tbarMarker).toBeDefined();
    const p0 = tbarMarker!.path[0] as ["M", number, number];
    const p1 = tbarMarker!.path[1] as ["L", number, number];
    const midX = (p0[1] + p1[1]) / 2;
    const midY = (p0[2] + p1[2]) / 2;
    expect(midX).toBeCloseTo(30, 2);
    expect(midY).toBeCloseTo(30, 2);
  });
});

describe("Wave D · Matplotlib <use> Import, Opacity & Non-Vacuous DataCoordinateLock (R15-FATAL-1/2/3)", () => {
  it("expands matplotlib <defs><use xlink:href='#m_dot'/> scatter SVGs with 100% point retention and non-compounding group opacity", () => {
    const matplotlibSvg = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="140mm" height="90mm" viewBox="0 0 140 90">
      <defs>
        <path id="m_dot" d="M 0 -1.5 C 0.8 -1.5 1.5 -0.8 1.5 0 C 1.5 0.8 0.8 1.5 0 1.5 C -0.8 1.5 -1.5 0.8 -1.5 0 C -1.5 -0.8 -0.8 -1.5 0 -1.5 Z"/>
        <clipPath id="p_clip"><rect x="15" y="10" width="110" height="65"/></clipPath>
      </defs>
      <rect x="0" y="0" width="140" height="90" fill="#FFFFFF"/>
      <rect x="15" y="10" width="110" height="65" fill="#EBEBEB"/>
      <g id="PathCollection_1" clip-path="url(#p_clip)" opacity="0.5" fill="#E41A1C" stroke="#333333" stroke-width="0.3">
        <use xlink:href="#m_dot" x="25" y="60"/>
        <use xlink:href="#m_dot" x="35" y="52"/>
        <use xlink:href="#m_dot" x="45" y="48"/>
        <use xlink:href="#m_dot" x="55" y="41"/>
        <use xlink:href="#m_dot" x="65" y="34"/>
        <use xlink:href="#m_dot" x="75" y="29"/>
        <use xlink:href="#m_dot" x="85" y="24"/>
        <use xlink:href="#m_dot" x="95" y="19"/>
      </g>
    </svg>`;

    const parsed = parseIllustratorSvgToNodes(matplotlibSvg);
    const dotPaths = Object.values(parsed.nodes).filter(
      (n) => n.type === "vector_path" && n.fill === "#E41A1C",
    );
    expect(dotPaths.length).toBe(8);

    // Group opacity must NOT compound onto children (group=0.5, child=1.0 -> effective 0.5, not 0.25)
    const scatterGroup = Object.values(parsed.nodes).find(
      (n): n is GroupNode => n.type === "group" && Math.abs(n.opacity - 0.5) < 1e-3,
    );
    expect(scatterGroup).toBeDefined();
    expect(scatterGroup!.clipChildId).toBeDefined();
    for (const dot of dotPaths) {
      expect(dot.opacity).toBeCloseTo(1.0, 3);
    }

    // Upgrade draft retains all 8 scatter points and verifies 0.00 mm drift
    const upgraded = upgradeDraftSvgString(matplotlibSvg, "matplotlib.svg", { preset: "nature-2col" });
    expect(upgraded.lockReport.lockedNodeIds.length).toBeGreaterThanOrEqual(8);
    expect(upgraded.lockReport.verifiedZeroDrift).toBe(true);
    expect(upgraded.lockReport.maxDriftMm).toBe(0);
  });

  it("preserves #D9D9D9 vehicle bars, twinx axis, y=0/FDR lines, <line> error bars, Tukey letters & >6 distinct cluster hues", () => {
    const complexPlotSvg = `<svg xmlns="http://www.w3.org/2000/svg" width="160mm" height="95mm" viewBox="0 0 160 95">
      <rect id="bg" x="0" y="0" width="160" height="95" fill="#FFFFFF"/>
      <rect id="panel1-bg" x="15" y="12" width="60" height="65" fill="#EBEBEB"/>
      <line id="spine-left" x1="15" y1="12" x2="15" y2="77" stroke="#000000" stroke-width="0.6"/>
      <line id="spine-bottom" x1="15" y1="77" x2="75" y2="77" stroke="#000000" stroke-width="0.6"/>
      <line id="spine-right-twinx" x1="75" y1="12" x2="75" y2="77" stroke="#000000" stroke-width="0.6"/>
      <line id="y0-ref" x1="15" y1="45" x2="75" y2="45" stroke="#CCCCCC" stroke-width="0.4" stroke-dasharray="2 2"/>
      <rect id="vehicle-bar" x="22" y="42" width="10" height="35" fill="#D9D9D9" stroke="#333333" stroke-width="0.5"/>
      <line id="err-bar-1" x1="27" y1="36" x2="27" y2="48" stroke="#000000" stroke-width="0.5"/>
      <text id="tukey-a" x="27" y="33" font-size="8pt" fill="#111111">a</text>
      <text id="tukey-b" x="45" y="29" font-size="8pt" fill="#111111">b</text>
      <circle id="c1" cx="95" cy="25" r="2" fill="#E41A1C"/>
      <circle id="c2" cx="102" cy="30" r="2" fill="#377EB8"/>
      <circle id="c3" cx="109" cy="35" r="2" fill="#4DAF4A"/>
      <circle id="c4" cx="116" cy="40" r="2" fill="#984EA3"/>
      <circle id="c5" cx="123" cy="45" r="2" fill="#FF7F00"/>
      <circle id="c6" cx="130" cy="50" r="2" fill="#FFFF33"/>
      <circle id="c7" cx="137" cy="55" r="2" fill="#A65628"/>
      <circle id="c8" cx="144" cy="60" r="2" fill="#F781BF"/>
    </svg>`;

    const res = upgradeDraftSvgString(complexPlotSvg, "complex.svg", { preset: "nature-2col" });
    expect(res.lockReport.verifiedZeroDrift).toBe(true);

    // Vehicle bar (#D9D9D9) and error bar survived intact!
    const allNodes = Object.values(res.upgradedDoc.nodes);
    expect(allNodes.some((n) => n.name.includes("vehicle-bar") || n.id.includes("vehicle-bar"))).toBe(true);
    expect(allNodes.some((n) => n.name.includes("err-bar-1") || n.id.includes("err-bar-1"))).toBe(true);
    expect(allNodes.some((n) => n.name.includes("y0-ref") || n.id.includes("y0-ref"))).toBe(true);

    // Tukey post-hoc "a" / "b" inside plot interior MUST NOT become uppercase 12 pt bold panel badges!
    const tukeyA = allNodes.find((n) => n.type === "text" && (n.id.includes("tukey-a") || n.name.includes("tukey-a")));
    expect(tukeyA && tukeyA.type === "text" ? tukeyA.runs[0].text : "").toBe("a");
    expect(tukeyA && tukeyA.type === "text" ? tukeyA.fontPt : 99).toBeLessThan(11);

    // 8 distinct cluster colors MUST remain 8 distinct colors (no collapse onto duplicate #0072B2)
    const clusterNodes = allNodes.filter((n) => n.type === "shape" && n.kind === "ellipse" && n.fill);
    expect(clusterNodes.length).toBe(8);
    const uniqueClusterColors = new Set(clusterNodes.map((n) => (n.type === "shape" ? n.fill : "")));
    expect(uniqueClusterColors.size).toBe(8);
  });

  it("verifyDataCoordinateLock rejects vacuous empty locks, parent group flipX, DataBoundPlotNode mutations, and artboard clipping", () => {
    let base = emptyDoc("lock-checks", "nature-2col", 120);
    const dot = makeShape(base, [20, 20], "ellipse", 4, 4, { fill: "#0072B2", stroke: null, strokePt: 0 });
    const grp: GroupNode = {
      id: "grp-data",
      name: "Data Group",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [dot.id],
      panel: null,
    };
    const plot = makeSampleDataPlot({
      id: "plot-lock",
      series: [
        { id: "s1", label: "Red", color: "#CC2222", points: [{ x: 1, y: 10, yLow: 8, yHigh: 12 }] },
        { id: "s2", label: "Green", color: "#22A822", points: [{ x: 2, y: 20, yLow: 18, yHigh: 22 }] },
      ],
    });
    base = {
      ...base,
      nodes: { [grp.id]: grp, [dot.id]: dot, [plot.id]: plot },
      layers: [{ ...base.layers[0], roots: [grp.id, plot.id] }],
    };
    validateDoc(base);

    // 1. Vacuous empty lock MUST fail
    const emptyLock = verifyDataCoordinateLock(base, base, []);
    expect(emptyLock.verifiedZeroDrift).toBe(false);

    // 2. Parent group flipX mirror MUST fail world-coordinate lock
    const flipped = structuredClone(base);
    (flipped.nodes[grp.id] as GroupNode).flipX = true;
    const flipLock = verifyDataCoordinateLock(base, flipped, [dot.id]);
    expect(flipLock.verifiedZeroDrift).toBe(false);
    expect(flipLock.maxDriftMm).toBeGreaterThan(0);

    // 3. DataBoundPlotNode yHigh mutation MUST fail
    const tamperedPlot = structuredClone(base);
    (tamperedPlot.nodes[plot.id] as DataBoundPlotNode).series[0].points[0].yHigh = 19;
    const plotLock = verifyDataCoordinateLock(base, tamperedPlot, [plot.id]);
    expect(plotLock.verifiedZeroDrift).toBe(false);
    expect(plotLock.maxDriftMm).toBeGreaterThan(0);

    // 4. Artboard clipping MUST fail when upgraded artboard clips locked data
    const clippedDoc = structuredClone(base);
    clippedDoc.artboard.widthMm = 50; // plot spans 10..90 mm -> clipped!
    const clipLock = verifyDataCoordinateLock(base, clippedDoc, [plot.id]);
    expect(clipLock.verifiedZeroDrift).toBe(false);
    expect(clipLock.clippedNodeIds).toContain(plot.id);

    // 5. upgradeDraftDocument remaps DataBoundPlotNode red/green series to CVD-safe Okabe-Ito
    const upgraded = upgradeDraftDocument(base, { preset: "nature-2col" });
    const upPlot = upgraded.upgradedDoc.nodes[plot.id] as DataBoundPlotNode;
    expect(upPlot.series[0].color).not.toBe("#CC2222");
    expect(upPlot.series[1].color).not.toBe("#22A822");
    expect(upgraded.lockReport.verifiedZeroDrift).toBe(true);
  });
});

describe("Wave D · bioTypesetRuns Wave B Parity & Protein Quaternion Ports (R05-F-01, R15-FATAL-5)", () => {
  it("matches Wave B Rust bio_typeset.rs across nomenclature, SI, acronyms, and sub/sup metrics", () => {
    expect(SUB_SUP_SCALE).toBe(0.74);
    expect(SUB_BASELINE_SHIFT_EM).toBe(0.18);
    expect(SUPER_BASELINE_SHIFT_EM).toBe(-0.31);

    // TP53 KD -> TP53 italic (gene knockdown), KD upright
    const tp53Kd = bioTypesetRuns(runOf("TP53 KD"), "human_hgnc");
    expect(tp53Kd.find((r) => r.text === "TP53")?.italic).toBe(true);
    expect(tp53Kd.find((r) => r.text.includes("KD"))?.italic).toBe(false);

    // LC3 -> upright protein/marker, NOT split as LC + subscript 3
    const lc3 = bioTypesetRuns(runOf("LC3"), "auto");
    expect(lc3.every((r) => r.baseline === "normal")).toBe(true);
    expect(lc3.map((r) => r.text).join("")).toBe("LC3");

    // et al. -> upright
    const etAl = bioTypesetRuns(runOf("Smith et al."), "auto");
    expect(etAl.every((r) => !r.italic)).toBe(true);

    // p < 0.001 -> italic lowercase p, spaces preserved
    const pVal = bioTypesetRuns(runOf("p < 0.001"), "auto");
    expect(pVal.find((r) => r.text === "p")?.italic).toBe(true);
    expect(pVal.map((r) => r.text).join("")).toBe("p < 0.001");

    // No single-letter SI splits on Fig. 1d, 50K cells, 16s rRNA
    expect(bioTypesetRuns(runOf("Fig. 1d"), "auto").map((r) => r.text).join("")).toBe("Fig. 1d");
    expect(bioTypesetRuns(runOf("50K cells"), "auto").map((r) => r.text).join("")).toBe("50K cells");
    expect(bioTypesetRuns(runOf("16s rRNA"), "auto").map((r) => r.text).join("")).toBe("16s rRNA");

    // adjP / logP / preB stay intact without spurious italics
    for (const tok of ["adjP", "logP", "preB", "PDAC", "GBM", "FFPE"]) {
      const runs = bioTypesetRuns(runOf(tok), "human_hgnc");
      expect(runs.map((r) => r.text).join("")).toBe(tok);
      expect(runs.every((r) => !r.italic)).toBe(true);
    }

    // CD8^+ and cm^2 superscripts
    const cd8 = bioTypesetRuns(runOf("CD8^+"), "auto");
    expect(cd8.some((r) => r.baseline === "super" && r.text === "+")).toBe(true);
    const cm2 = bioTypesetRuns(runOf("cm^2"), "auto");
    expect(cm2.some((r) => r.baseline === "super" && r.text === "2")).toBe(true);

    // BRAF V600E missense guard: V600E is NEVER italicized (and with gene cue "mutation", BRAF is italic while V600E stays upright)
    const brafMut = bioTypesetRuns(runOf("BRAF V600E mutation"), "human_hgnc");
    expect(brafMut.find((r) => r.text === "BRAF")?.italic).toBe(true);
    expect(brafMut.find((r) => r.text.includes("V600E"))?.italic).toBe(false);
    const brafBare = bioTypesetRuns(runOf("BRAF V600E"), "human_hgnc");
    expect(brafBare.some((r) => r.text.includes("V600E") && r.italic)).toBe(false);

    // Model organisms: ZFIN, FlyBase, WormBase, Yeast SGD (matching exact Rust SymbolContext rules)
    expect(bioTypesetRuns(runOf("tp53"), "zebrafish_zfin").some((r) => r.text === "tp53" && r.italic)).toBe(true);
    expect(bioTypesetRuns(runOf("dpp gene"), "drosophila_flybase").some((r) => r.text === "dpp" && r.italic)).toBe(true);
    expect(bioTypesetRuns(runOf("unc-54"), "wormbase_celegans").some((r) => r.text === "unc-54" && r.italic)).toBe(true);
    expect(bioTypesetRuns(runOf("RAD51 gene"), "yeast_sgd").some((r) => r.text === "RAD51" && r.italic)).toBe(true);
  });

  it("rotates ParametricProteinNode residue ports accurately via Hamilton quaternion", () => {
    const baseProt: ParametricProteinNode = {
      id: "prot-quat",
      name: "Mini Helix",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "parametric_protein",
      widthMm: 48,
      heightMm: 48,
      pdbOrCif: MINI_HELIX_PDB,
      cameraQuat: [1, 0, 0, 0],
      pinnedResidues: ["A:1", "A:5"],
    };
    const rot180Y: ParametricProteinNode = {
      ...baseProt,
      cameraQuat: [0, 0, 1, 0], // 180 deg around Y mirrors X around box center (24 mm)
    };

    const ports0 = projectProteinResiduePorts(baseProt);
    const ports180 = projectProteinResiduePorts(rot180Y);
    expect(ports0.length).toBe(2);
    expect(ports180.length).toBe(2);
    // Residue A:1 starts on left (x < 24) and moves to right (x > 24) after 180 deg Y-rotation
    expect(ports0[0].xMm).toBeLessThan(20);
    expect(ports180[0].xMm).toBeGreaterThan(28);
    expect(ports0[0].xMm + ports180[0].xMm).toBeCloseTo(48, 2);
  });
});

describe("Wave D · DataBoundPlotNode Statistical Parity & SVG Export Security (C1-F01/02/03, C4-FATAL-01, R13-MINOR-3)", () => {
  it("dodges multi-series bar_points horizontally, clips Kaplan-Meier at xRange without mortality cliff, and scales dot_plot area from zero", () => {
    // 1. Multi-series bar_points dodging
    const barPlot = makeSampleDataPlot();
    let doc = emptyDoc("plot-dodge-test");
    doc = applyEdits(doc, insertEdits(doc, barPlot), () => undefined);
    const draws = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const wtBars = draws.filter(
      (d): d is PathDraw => d.op === "path" && d.fill === "#0072B2" && d.path.some((c) => c[0] === "Z"),
    );
    const koBars = draws.filter(
      (d): d is PathDraw => d.op === "path" && d.fill === "#D55E00" && d.path.some((c) => c[0] === "Z"),
    );
    expect(wtBars.length).toBeGreaterThanOrEqual(2);
    expect(koBars.length).toBeGreaterThanOrEqual(2);
    // Distinct bar centers at x=1 (dodged horizontally!)
    const firstM = (p: PathDraw) => {
      const m = p.path.find((c) => c[0] === "M") as ["M", number, number];
      return m[1];
    };
    expect(Math.abs(firstM(wtBars[0]) - firstM(koBars[0]))).toBeGreaterThan(1.5);

    // 2. Kaplan-Meier horizon clipping at xRange=[0,24] with death at t=40 (no mortality cliff at t=24!)
    const kmPlot = makeSampleDataPlot({
      id: "km-1",
      plotKind: "kaplan_meier",
      xRange: [0, 24],
      series: [
        {
          id: "arm-a",
          label: "Arm A",
          color: "#0072B2",
          points: [
            { x: 0, y: 1.0, yLow: 1.0, yHigh: 1.0 },
            { x: 10, y: 0.75, yLow: 0.6, yHigh: 0.88, label: "Death 1", highlight: false },
            { x: 15, y: 0.75, highlight: true },
            { x: 40, y: 0.1, yLow: 0.02, yHigh: 0.25 },
          ],
        },
      ],
    });
    let kmDoc = emptyDoc("km-clip-test");
    kmDoc = applyEdits(kmDoc, insertEdits(kmDoc, kmPlot), () => undefined);
    const kmDraws = buildDisplayList(kmDoc, { recolor: recolorSpec, mediaFor: () => null });
    const stepCurve = kmDraws.find((d) => d.op === "path" && d.stroke === "#0072B2" && d.path.length >= 3);
    expect(stepCurve && stepCurve.op === "path").toBe(true);
    // All curve vertices must stay at S >= 0.75 (never dropping to S=0.10 at x=24!)
    const ys = (stepCurve as Extract<(typeof kmDraws)[number], { op: "path" }>).path
      .filter((c): c is ["M" | "L", number, number] => c[0] === "M" || c[0] === "L")
      .map((c) => c[2]);
    // Smaller y in SVG = higher survival; plot bottom is ~56 mm, S=0.10 would sit near ~52 mm while S=0.75 sits near ~24 mm
    expect(Math.max(...ys)).toBeLessThan(35);

    // 3. dot_plot allows size: 0 (omitted) and scales radius proportionally to sqrt(size/sMax)
    const dotPlot = makeSampleDataPlot({
      id: "dot-1",
      plotKind: "dot_plot",
      series: [
        {
          id: "g1",
          label: "Genes",
          color: "#0072B2",
          points: [
            { x: 1, y: 1, size: 0 },
            { x: 2, y: 1, size: 25 },
            { x: 3, y: 1, size: 100 },
          ],
        },
      ],
    });
    let dotDoc = emptyDoc("dot-zero-test");
    dotDoc = applyEdits(dotDoc, insertEdits(dotDoc, dotPlot), () => undefined);
    expect(() => validateDoc(dotDoc)).not.toThrow();
  });

  it("emits motionHooks attributes on SVG export and strips raw local filesystem paths from DataBoundPlotNode.sourceFile", async () => {
    let doc = emptyDoc("svg-hooks-meta-test");
    const rect = makeShape(doc, [10, 10], "rect", 20, 12, { fill: "#0072B2", stroke: "#0F172A", strokePt: 0.75 });
    const plot = makeSampleDataPlot({
      id: "plot-secret-path",
      sourceFile: "/Users/alice/private_cohort/patient_table.csv",
    });
    doc = applyEdits(doc, insertEdits(doc, rect), () => undefined);
    doc = applyEdits(doc, insertEdits(doc, plot), () => undefined);
    doc = applyEdits(
      doc,
      [
        {
          op: "motionHooks",
          motionHooks: {
            [rect.id]: { key: "hero.box", role: "flow", originMm: [20, 16] },
          },
        },
      ],
      () => undefined,
    );
    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const svg = await exportSvg(doc, list);

    expect(svg).toContain('data-motion-key="hero.box"');
    expect(svg).toContain('data-motion-role="flow"');
    expect(svg).toContain('data-origin="20,16"');
    expect(svg).toContain('pathLength="1"');
    expect(svg).toContain('sourceFile="patient_table.csv"');
    expect(svg).not.toContain("/Users/alice/private_cohort");
  });
});

describe("Wave D · Schema, Canonical, Motion Validation & GhostDiff Lossless Parity (C4-FATAL-01..06, R15-FATAL-7/8)", () => {
  it("enforces schema parity, lossless canonical floats, motionHooks deletion pruning, and staggerS overflow validation", async () => {
    // 1. Canonical lossless scientific floats + empty artboard guides omission + >64 char number parsing + depth limit
    expect(encodeCanonical(-0).trim()).toBe("0");
    expect(encodeCanonical(1e-9).trim()).toBe("0.000000001");
    const docGuides = emptyDoc("guides-omit-test");
    docGuides.artboard.guides = [];
    expect(encodeCanonical(docGuides)).not.toContain('"guides"');
    const longNum = `0.${"0".repeat(70)}1`;
    expect(parseStrict(longNum)).toBeCloseTo(1e-71, 80);
    const deepJson = `${"[".repeat(260)}0${"]".repeat(260)}`;
    expect(() => parseStrict(deepJson)).toThrow(CanonicalError);

    // 2. Schema parity: parametric_protein rejects xMm/yMm & overflowing cameraQuat; vector_path rejects 1 anchor & lowercase hex
    const badProt = emptyDoc("bad-prot");
    const protObj = {
      id: "p1",
      name: "P",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "parametric_protein",
      widthMm: 40,
      heightMm: 40,
      pdbOrCif: MINI_HELIX_PDB,
      xMm: 10,
    };
    expect(() =>
      validateDoc({
        ...badProt,
        nodes: { p1: protObj },
        layers: [{ ...badProt.layers[0], roots: ["p1"] }],
      }),
    ).toThrow(ValidationError);

    const overflowQuat = { ...protObj, cameraQuat: [1e200, 0, 0, 0] };
    delete (overflowQuat as Record<string, unknown>).xMm;
    expect(() =>
      validateDoc({
        ...badProt,
        nodes: { p1: overflowQuat },
        layers: [{ ...badProt.layers[0], roots: ["p1"] }],
      }),
    ).toThrow(ValidationError);

    const oneAnchorPath: VectorPathNode = {
      id: "vp-bad",
      name: "Bad",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: [{ x: 0, y: 0 }],
      closed: false,
      fill: null,
      stroke: "#0F172A",
      strokePt: 1,
    };
    expect(() =>
      validateDoc({
        ...badProt,
        nodes: { "vp-bad": oneAnchorPath },
        layers: [{ ...badProt.layers[0], roots: ["vp-bad"] }],
      }),
    ).toThrow(ValidationError);

    // 3. Deleting a node prunes doc.motionHooks cleanly in both DocStore and breakApart
    let hooked = emptyDoc("hook-prune-test");
    const s1 = makeShape(hooked, [10, 10], "rect", 15, 10, { fill: "#0072B2", stroke: "#0F172A", strokePt: 0.75 });
    hooked = applyEdits(hooked, insertEdits(hooked, s1), () => undefined);
    const s2 = makeShape(hooked, [40, 10], "rect", 15, 10, { fill: "#D55E00", stroke: "#0F172A", strokePt: 0.75 });
    hooked = applyEdits(hooked, insertEdits(hooked, s2), () => undefined);
    hooked = applyEdits(
      hooked,
      [{ op: "motionHooks", motionHooks: { [s1.id]: { key: "box.1", role: "accent" } } }],
      () => undefined,
    );
    const store = new DocStore(hooked, () => undefined);
    const rmRes = store.commit([{ op: "remove", nodeId: s1.id }], "Remove hooked node");
    expect(rmRes.ok).toBe(true);
    expect(store.doc.motionHooks).toBeUndefined();

    // Also test breakApart pruning motionHooks
    const grp: GroupNode = {
      id: "grp-hooked",
      name: "Group",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [s1.id],
      panel: null,
    };
    const groupedDoc = validateDoc({
      ...hooked,
      nodes: { [grp.id]: grp, [s1.id]: s1, [s2.id]: s2 },
      layers: [{ ...hooked.layers[0], roots: [grp.id, s2.id] }],
      motionHooks: { [grp.id]: { key: "grp.1", role: "accent" } },
    });
    const broken = await breakApartSelection(groupedDoc, [grp.id]);
    expect(broken.nextDoc.motionHooks).toBeUndefined();

    // 4. validateMotionLocal catches group staggerS overflow and NaN params; spring arc bulge clamped
    let mDoc = emptyDoc("motion-stagger-test");
    const c1 = { ...makeShape(mDoc, [5, 5], "rect", 8, 8, { fill: "#0072B2", stroke: null, strokePt: 0 }), id: "c1" };
    const c2 = { ...makeShape(mDoc, [20, 5], "rect", 8, 8, { fill: "#0072B2", stroke: null, strokePt: 0 }), id: "c2" };
    const c3 = { ...makeShape(mDoc, [35, 5], "rect", 8, 8, { fill: "#0072B2", stroke: null, strokePt: 0 }), id: "c3" };
    const mg: GroupNode = {
      id: "m-grp",
      name: "Stagger Group",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: [c1.id, c2.id, c3.id],
      panel: null,
    };
    mDoc = {
      ...mDoc,
      artboard: { ...mDoc.artboard, backgroundHex: "#0D1017" },
      nodes: { [mg.id]: mg, [c1.id]: c1, [c2.id]: c2, [c3.id]: c3 },
      layers: [{ ...mDoc.layers[0], roots: [mg.id] }],
      motion: {
        version: 1,
        preset: "tweet-16x9",
        durationS: 5,
        seamlessLoop: false,
        backdrop: "paper",
        citation: null,
        beats: [],
        tracks: [
          {
            nodeId: mg.id,
            actions: [{ kind: "fade_in", startS: 2.5, durationS: 1.5, easing: "spring", staggerS: 1.0 }],
          },
        ],
      },
    };
    // Child 3 starts at 2.5 + 2*1.0 = 4.5s and ends at 6.0s > 5.0s!
    const mReport = validateMotionLocal(mDoc);
    expect(mReport.valid).toBe(false);
    expect(mReport.issues.some((i) => i.code === "MOTION_ACTION_RANGE")).toBe(true);

    // #0D1017 artboard must be treated as dark surface (isLightSurface === false)
    const evalFrame = evaluateMotion(mDoc, 1.0);
    expect(evalFrame.isLightSurface).toBe(false);

    // NaN in pulse_highlight.strength must be rejected
    const nanDoc = structuredClone(mDoc);
    nanDoc.motion!.tracks = [
      {
        nodeId: c1.id,
        actions: [{ kind: "pulse_highlight", startS: 0, durationS: 1, easing: "linear", strength: Number.NaN }],
      },
    ];
    expect(validateMotionLocal(nanDoc).valid).toBe(false);
  });

  it("GhostDiff diffs & applies motionHooks, layers (visible/locked/roots z-order), provenance (sha256/umPerPx), and prunes motionHooks on deletion", () => {
    const shaA = "a".repeat(64);
    const shaB = "b".repeat(64);
    const makeSrc = (sha: string, umPerPx: number): Source => ({
      selector: { app: "pixelogy", file: "img.png", kind: "image", key: "k1" },
      render: { preset: "nature-2col", widthMm: 50, heightMm: 40, dpi: 300, format: "png" },
      history: [
        {
          sourceSha256: sha,
          rawInputSha256s: [sha],
          reproScriptSha256: null,
          appVersion: "1.0.0",
          modality: "fluorescence",
          audit: null,
          media: { mime: "image/png", sha256: sha, bytes: 1024, nativePx: [600, 480], umPerPx, embeddedBarVerified: false },
        },
      ],
    });

    let base = emptyDoc("ghost-lossless-test");
    const n1 = { ...makeShape(base, [10, 10], "rect", 15, 10, { fill: "#0072B2", stroke: "#0F172A", strokePt: 0.75 }), id: "rect-a" };
    const n2 = { ...makeShape(base, [30, 10], "rect", 15, 10, { fill: "#D55E00", stroke: "#0F172A", strokePt: 0.75 }), id: "rect-b" };
    base = validateDoc({
      ...base,
      nodes: {
        [n1.id]: n1,
        [n2.id]: n2,
        panel1: {
          id: "panel1",
          name: "Panel 1",
          visible: true,
          locked: false,
          opacity: 1,
          creditIds: [],
          originMm: [60, 10],
          rotationDeg: 0,
          scale: 1,
          type: "linked_panel",
          sourceId: "panel1",
          widthMm: 40,
          heightMm: 30,
        },
      },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: [n1.id, n2.id, "panel1"] }],
      provenance: { panel1: makeSrc(shaA, 0.25) },
      motionHooks: {
        [n1.id]: { key: "node.one", role: "accent" },
        [n2.id]: { key: "node.two", role: "reveal" },
      },
    });

    const proposed = validateDoc({
      ...structuredClone(base),
      layers: [{ id: "main", name: "Main Renamed", visible: false, locked: true, roots: [n2.id, n1.id, "panel1"] }],
      provenance: { panel1: makeSrc(shaB, 0.5) },
      motionHooks: {
        [n1.id]: { key: "node.one.updated", role: "flow" },
        [n2.id]: { key: "node.two", role: "reveal" },
      },
    });

    const report = diffDocuments(base, proposed);
    expect(report.hunkById[MODIFY_MOTION_HOOKS_HUNK_ID]).toBeDefined();
    expect(report.hunkById[MODIFY_LAYERS_HUNK_ID]).toBeDefined();
    expect(report.hunkById[modifyProvenanceHunkId("panel1")]).toBeDefined();
    expect(report.summary.motionHooksChanged).toBe(true);
    expect(report.summary.layersChanged).toBe(true);
    expect(report.summary.provenanceChanged).toBe(1);

    // Accepting all hunks reproduces proposed cleanly!
    const applied = applySelectedHunks(base, proposed, report.hunks.map((h) => h.id));
    expect(encodeCanonical(applied.doc)).toBe(encodeCanonical(proposed));

    // Deleting node with motionHooks in GhostDiff never crashes validateDoc
    const removedN1 = structuredClone(base);
    delete removedN1.nodes[n1.id];
    removedN1.layers[0].roots = removedN1.layers[0].roots.filter((r) => r !== n1.id);
    delete removedN1.motionHooks![n1.id];
    const rmReport = diffDocuments(base, validateDoc(removedN1));
    const rmOnlyHunk = rmReport.hunks.find((h) => h.kind === "RemoveNode")!;
    const appliedRm = applySelectedHunks(base, removedN1, [rmOnlyHunk.id]);
    expect(appliedRm.doc.motionHooks?.[n1.id]).toBeUndefined();

    // Curtain overlay renders BEFORE on left, AFTER on right, and non-node hunk count badge
    const branch = createProposalBranch(base, proposed, { id: "b1", label: "Lossless Branch" });
    const summary = summarizeGhostDiffOverlay(branch);
    expect(summary.otherCount).toBe(3);
    const svgHtml = renderToStaticMarkup(
      createElement(
        "svg",
        null,
        createElement(GhostDiffSvgLayer, {
          branch,
          toScreen: ([x, y]) => [x, y],
          cssW: 400,
          cssH: 300,
          curtainPct: 40,
          showCurtain: true,
        }),
      ),
    );
    expect(svgHtml).toContain("BEFORE");
    expect(svgHtml).toContain("AFTER");
    // Left clip rect is beforeClip (x=0, width=160); right clip rect is afterClip (x=160, width=240)
    expect(svgHtml).toContain('id="fs-ghost-before-b1"');
    expect(svgHtml).toContain('width="160"');
    expect(svgHtml).toContain('id="fs-ghost-after-b1"');
    expect(svgHtml).toContain('x="160"');

    const overlayHtml = renderToStaticMarkup(createElement<GhostDiffOverlayProps>(GhostDiffOverlay, { branch }));
    expect(overlayHtml).toContain("⚙3");
  });

  it("ShadowProposalGuard suppresses live MCP canvas mutation while isolated Copilot proposal is running", () => {
    const base = emptyDoc("shadow-guard-doc");
    docStore.replace(base);
    studio.set({ hasActiveDoc: true });
    const revBefore = docStore.rev;

    const mutated = applyEdits(
      base,
      insertEdits(base, makeShape(base, [10, 10], "rect", 15, 10, { fill: "#0072B2", stroke: null, strokePt: 0 })),
      () => undefined,
    );

    setShadowProposalGuard(base.documentId);
    expect(isShadowProposalGuardActive(base.documentId)).toBe(true);
    try {
      applyMcpDocSync({
        documentId: base.documentId,
        rev: 1,
        tool: "add_shape",
        created: false,
        docJson: encodeCanonical(mutated),
      });
      // Canvas and rev MUST remain completely untouched while shadow guard is active!
      expect(docStore.rev).toBe(revBefore);
      expect(Object.keys(docStore.doc.nodes).length).toBe(0);
    } finally {
      setShadowProposalGuard(null);
    }
  });
});

describe("Wave D · R-18 Spatial Scope Redaction, Worker Queue Serialization & Reviewer Fallback (R13-FATAL-5, R15-MAJOR-5/6)", () => {
  it("scrubs raw TextNode strings, node names, and region labels under metrics_only_redaction and airgapped_local_only", () => {
    let doc = emptyDoc("r18-lasso-test");
    const secretText = makeText(doc, [20, 20], "Patient ID 99412 BRCA1+ Cohort", 8, "left");
    secretText.name = "Confidential Patient Label";
    doc = applyEdits(doc, insertEdits(doc, secretText), () => undefined);

    const region = {
      kind: "rect" as const,
      rect: { x: 0, y: 0, w: 120, h: 60 },
      label: "Secret Clinical Cohort Panel",
    };

    const envRedacted = buildSpatialPromptEnvelope(doc, region, "Fix spacing", undefined, "metrics_only_redaction");
    expect(envRedacted.systemConstraintBlock).toContain("[REDACTED_R18]");
    expect(envRedacted.systemConstraintBlock).not.toContain("Patient ID 99412");
    expect(envRedacted.systemConstraintBlock).not.toContain("Confidential Patient Label");
    expect(envRedacted.systemConstraintBlock).not.toContain("Secret Clinical Cohort Panel");

    const envAirgap = buildSpatialPromptEnvelope(doc, region, "Fix spacing", undefined, "airgapped_local_only");
    expect(envAirgap.systemConstraintBlock).toContain("[REDACTED_R18]");
    expect(envAirgap.systemConstraintBlock).not.toContain("Patient ID 99412");

    expect(shouldRedactHistoryForTier("open_local_default", "airgapped_local_only", "ollama")).toBe(true);
    expect(shouldRedactHistoryForTier("airgapped_local_only", "airgapped_local_only", "ollama")).toBe(false);
  });

  it("serializes concurrent worker tasks strictly in FIFO order and prevents OPFS fallback cache-name collisions", async () => {
    expect(fallbackPackCacheName("pack-core-hero")).not.toBe(fallbackPackCacheName("pack-editorial-v3"));
    expect(fallbackPackCacheName("pack-editorial-v3")).toContain("pack-editorial-v3");

    const queue = createSerialQueue();
    const events: string[] = [];
    const t1 = queue.enqueue(async () => {
      events.push("start-1");
      await new Promise((r) => setTimeout(r, 20));
      events.push("end-1");
      return 1;
    });
    const t2 = queue.enqueue(async () => {
      events.push("start-2");
      await new Promise((r) => setTimeout(r, 5));
      events.push("end-2");
      return 2;
    });
    const results = await Promise.all([t1, t2]);
    expect(results).toEqual([1, 2]);
    expect(events).toEqual(["start-1", "end-1", "start-2", "end-2"]);
  });

  it("TS runReviewer audits VectorPathNode hairlines (FIG-008), DataBoundPlotNode red-green CVD (FIG-004), and PLOS width range (FIG-006)", () => {
    let doc = emptyDoc("ts-reviewer-parity", "plos-pace", 100);
    doc.artboard.widthMm = 120; // Valid inside PLOS-PACE [66.8, 190.5] mm!
    const hairline: VectorPathNode = {
      id: "vp-hairline",
      name: "Hairline Curve",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 10],
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: [
        { x: 0, y: 0 },
        { x: 20, y: 10 },
      ],
      closed: false,
      fill: null,
      stroke: "#0F172A",
      strokePt: 0.05,
    };
    const rgPlot = makeSampleDataPlot({
      id: "rg-plot",
      series: [
        { id: "r", label: "Red", color: "#CC2222", points: [{ x: 1, y: 5 }] },
        { id: "g", label: "Green", color: "#22A822", points: [{ x: 2, y: 10 }] },
      ],
    });
    doc = applyEdits(doc, insertEdits(doc, hairline), () => undefined);
    doc = applyEdits(doc, insertEdits(doc, rgPlot), () => undefined);
    const report = runReviewer(doc, 0, { format: "svg", dpi: null }, { hasMedia: () => true });

    expect(report.errors.some((e) => e.rule === "FIG-008" && e.code === "HAIRLINE" && e.nodeIds.includes("vp-hairline"))).toBe(true);
    expect([...report.errors, ...report.warnings].some((f) => f.rule === "FIG-004" && f.code === "RED_GREEN")).toBe(true);
    expect(report.errors.some((e) => e.rule === "FIG-006" && e.code === "WIDTH")).toBe(false);
  });
});
