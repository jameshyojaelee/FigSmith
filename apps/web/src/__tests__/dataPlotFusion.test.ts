import { describe, expect, it } from "vitest";
import { recolorSpec } from "../color/recolor";
import { upgradeDraftDocument } from "../interop/draftUpgrader";
import {
  buildDataPlotOps,
  buildDisplayList,
  OKABE_ITO_DATA_PALETTE,
  parseDataPlotCsvTsv,
  sha256HexString,
} from "../render/displayList";
import { exportArtboardSvg, exportSvg } from "../render/exportFigure";
import { breakApartSelection, describeBreakApart } from "../scene/breakApart";
import { emptyDoc, insertEdits } from "../scene/factory";
import {
  DEFAULT_DATA_PLOT_HEIGHT_MM,
  DEFAULT_DATA_PLOT_WIDTH_MM,
  localBox,
  nodePorts,
  worldBounds,
} from "../scene/geometry";
import { applyEdits } from "../scene/store";
import type { DataBoundPlotNode, DataPlotKind, FigSmithDocV1 } from "../scene/types";
import { MAX_DATA_PLOT_POINTS, validateDoc, ValidationError } from "../scene/validate";
import {
  buildExactGapDistributeEdits,
  buildGlobalRecolorEdits,
  buildKeyObjectAlignEdits,
  extractDocumentColors,
  selectSame,
} from "../state/proActions";

const ALL_PLOT_KINDS: readonly DataPlotKind[] = [
  "scatter",
  "volcano",
  "dot_plot",
  "violin_box",
  "kaplan_meier",
  "dose_response",
  "bar_points",
];

function makeSamplePlot(
  plotKind: DataPlotKind,
  overrides: Partial<DataBoundPlotNode> = {},
): DataBoundPlotNode {
  const base: DataBoundPlotNode = {
    id: `plot-${plotKind}`,
    name: `Plot ${plotKind}`,
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [12, 14],
    rotationDeg: 0,
    scale: 1,
    type: "data_plot",
    widthMm: 78,
    heightMm: 54,
    plotKind,
    title: `Empirical ${plotKind} assay`,
    xLabel: "Condition / Dose",
    yLabel: "Response (a.u.)",
    showIndividuals: true,
    showLegend: true,
    showTrend: plotKind === "scatter",
    series: [
      {
        id: "ctrl",
        label: "Control",
        color: OKABE_ITO_DATA_PALETTE[0],
        shape: "circle",
        points: [
          { x: 0, y: 1.0, size: 1.0, yLow: 0.88, yHigh: 1.0 },
          { x: 1, y: 0.85, size: 1.2, yLow: 0.72, yHigh: 0.96, label: "Ctrl-1" },
          { x: 2, y: 0.62, size: 1.4, yLow: 0.48, yHigh: 0.76 },
          { x: 3, y: 0.44, size: 1.1, yLow: 0.3, yHigh: 0.58, highlight: true, label: "Censor" },
        ],
      },
      {
        id: "treated",
        label: "Treated",
        color: OKABE_ITO_DATA_PALETTE[1],
        shape: "triangle",
        points: [
          { x: 0, y: 1.0, size: 1.0, yLow: 0.9, yHigh: 1.0 },
          { x: 1, y: 0.95, size: 1.6, yLow: 0.86, yHigh: 1.0 },
          { x: 2, y: 0.88, size: 1.9, yLow: 0.78, yHigh: 0.96, highlight: true, label: "TP53" },
          { x: 3, y: 0.81, size: 2.1, yLow: 0.69, yHigh: 0.92, highlight: true, label: "CD274" },
        ],
      },
    ],
    referenceLines: [
      { axis: "y", value: 0.5, label: "IC50", dashed: true, color: "#64748B" },
      { axis: "x", value: 1.5, label: "Cutoff", dashed: true, color: "#94A3B8" },
    ],
    sourceFile: "assay_data.csv",
    sourceSha256: sha256HexString("x,y,group\n0,1,Control\n"),
    fontSizePt: 7,
  };
  return { ...base, ...overrides };
}

function docWithNode(node: DataBoundPlotNode): FigSmithDocV1 {
  const doc = emptyDoc("doc-data-plot", "nature-2col", 120, "Data Plot Fusion Test");
  return applyEdits(doc, insertEdits(doc, node), () => undefined);
}

describe("DataBoundPlotNode schema validation & geometry", () => {
  it("validates all 7 DataPlotKind variants with validateDoc", () => {
    for (const kind of ALL_PLOT_KINDS) {
      const plot = makeSamplePlot(kind);
      const doc = docWithNode(plot);
      expect(() => validateDoc(doc)).not.toThrow();
    }
  });

  it("rejects invalid plotKind, shape, non-finite numbers, unknown keys, inverted bounds, and point cap", () => {
    const valid = docWithNode(makeSamplePlot("scatter"));
    expect(() => validateDoc(valid)).not.toThrow();

    // Unknown field (closed record)
    const badExtra = structuredClone(valid);
    (badExtra.nodes["plot-scatter"] as unknown as Record<string, unknown>).bogusField = 123;
    expect(() => validateDoc(badExtra)).toThrow(ValidationError);

    // Invalid plotKind
    const badKind = structuredClone(valid);
    (badKind.nodes["plot-scatter"] as unknown as Record<string, unknown>).plotKind = "pie_3d";
    expect(() => validateDoc(badKind)).toThrow(ValidationError);

    // Invalid shape
    const badShape = structuredClone(valid);
    const sNode = badShape.nodes["plot-scatter"] as DataBoundPlotNode;
    (sNode.series[0] as unknown as Record<string, unknown>).shape = "hexagon";
    expect(() => validateDoc(badShape)).toThrow(ValidationError);

    // Non-finite point coordinate
    const badNan = structuredClone(valid);
    (badNan.nodes["plot-scatter"] as DataBoundPlotNode).series[0].points[0].y = Number.NaN;
    expect(() => validateDoc(badNan)).toThrow(ValidationError);

    // Bad hex color
    const badHex = structuredClone(valid);
    (badHex.nodes["plot-scatter"] as DataBoundPlotNode).series[0].color = "not-a-hex";
    expect(() => validateDoc(badHex)).toThrow(ValidationError);

    // Inverted xRange
    const badRange = structuredClone(valid);
    (badRange.nodes["plot-scatter"] as DataBoundPlotNode).xRange = [10, 2];
    expect(() => validateDoc(badRange)).toThrow(ValidationError);

    // yLow > yHigh
    const badErr = structuredClone(valid);
    (badErr.nodes["plot-scatter"] as DataBoundPlotNode).series[0].points[0].yLow = 2.0;
    (badErr.nodes["plot-scatter"] as DataBoundPlotNode).series[0].points[0].yHigh = 0.5;
    expect(() => validateDoc(badErr)).toThrow(ValidationError);

    // Total point cap exceeded
    const tooMany = structuredClone(valid);
    const bigPts = Array.from({ length: MAX_DATA_PLOT_POINTS + 1 }, (_, i) => ({ x: i, y: i * 0.1 }));
    (tooMany.nodes["plot-scatter"] as DataBoundPlotNode).series[0].points = bigPts;
    expect(() => validateDoc(tooMany)).toThrow(ValidationError);
  });

  it("computes localBox, worldBounds, and 4 standard ports for explicit and default sizes", () => {
    const plot = makeSamplePlot("volcano", { widthMm: 82, heightMm: 58, originMm: [15, 20] });
    const doc = docWithNode(plot);
    expect(localBox(doc, plot)).toEqual({ x: 0, y: 0, w: 82, h: 58 });
    expect(worldBounds(doc, plot.id)).toEqual({ x: 15, y: 20, w: 82, h: 58 });
    const ports = nodePorts(doc, plot.id);
    expect(ports.map((p) => p.name)).toEqual(["north", "east", "south", "west"]);
    expect(ports[0].point).toEqual([56, 20]);

    const unsized = makeSamplePlot("scatter") as unknown as Record<string, unknown>;
    delete unsized.widthMm;
    delete unsized.heightMm;
    const docDefault = docWithNode(unsized as unknown as DataBoundPlotNode);
    // Rust schema.rs requires widthMm and heightMm on data_plot (R15-MAJOR-4)
    expect(() => validateDoc(docDefault)).toThrow(ValidationError);
    expect(localBox(docDefault, unsized as unknown as DataBoundPlotNode)).toEqual({
      x: 0,
      y: 0,
      w: DEFAULT_DATA_PLOT_WIDTH_MM,
      h: DEFAULT_DATA_PLOT_HEIGHT_MM,
    });
  });
});

describe("DataBoundPlotNode 120Hz displayList & SVG export", () => {
  it("renders LocalDraw primitives cleanly for all 7 plot kinds without NaN", () => {
    for (const kind of ALL_PLOT_KINDS) {
      const plot = makeSamplePlot(kind);
      const doc = docWithNode(plot);
      const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
      const paths = list.filter((d) => d.op === "path");
      const texts = list.filter((d) => d.op === "text");
      expect(paths.length).toBeGreaterThan(5);
      expect(texts.length).toBeGreaterThan(3);

      // Verify rotated Y-axis label is emitted
      const yLabel = texts.find(
        (t) => t.op === "text" && t.lines[0]?.[0]?.text === plot.yLabel,
      );
      expect(yLabel?.op).toBe("text");
      if (yLabel && yLabel.op === "text") {
        expect(yLabel.rotationDeg).toBe(-90);
      }

      // Verify zero NaN coordinates in every path command
      for (const p of paths) {
        if (p.op !== "path") continue;
        for (const cmd of p.path) {
          for (let i = 1; i < cmd.length; i++) {
            expect(Number.isFinite(cmd[i] as number)).toBe(true);
          }
        }
      }
    }

    // Also verify scatter trend line is generated when showTrend = true
    const scatterOps = buildDataPlotOps(makeSamplePlot("scatter", { showTrend: true }), emptyDoc("t").theme);
    const hasTrend = scatterOps.some(
      (op) => op.kind === "clip" && op.paths.some((p) => p.role === "trend_line"),
    );
    expect(hasTrend).toBe(true);
  });

  it("exports publication SVG via exportSvg & exportArtboardSvg with XML escaping", async () => {
    const plot = makeSamplePlot("volcano", {
      title: `TP53 <Up> & "MYC" 'Down'`,
      xLabel: "log2(FC) & Δ",
      yLabel: "-log10(P < 0.05)",
      sourceFile: `cohort_<1>&"raw".tsv`,
      series: [
        {
          id: "sig-hits",
          label: `Hits <FDR & "top">`,
          color: "#D55E00",
          shape: "diamond",
          points: [{ x: 2.4, y: 5.1, highlight: true, label: `Gene<A>&"B"` }],
        },
      ],
    });
    let doc = docWithNode(plot);
    doc = {
      ...doc,
      artboards: [
        {
          id: "ab-fig1",
          name: "Figure 1",
          preset: "nature-2col",
          originMm: [0, 0],
          widthMm: doc.artboard.widthMm,
          heightMm: doc.artboard.heightMm,
          bleedMm: 0,
          backgroundHex: "#FFFFFF",
        },
      ],
    };
    validateDoc(doc);

    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const primarySvg = await exportSvg(doc, list);
    const artboardSvg = await exportArtboardSvg(doc, list, "ab-fig1");

    for (const svg of [primarySvg, artboardSvg]) {
      expect(svg).toContain('xmlns="http://www.w3.org/2000/svg"');
      expect(svg).toContain("<figsmith:dataPlot");
      expect(svg).toContain('kind="volcano"');
      // XML special characters must be escaped everywhere
      expect(svg).toContain("TP53 &lt;Up&gt; &amp; &quot;MYC&quot; &#39;Down&#39;");
      expect(svg).toContain("Gene&lt;A&gt;&amp;&quot;B&quot;");
      expect(svg).toContain("Hits &lt;FDR &amp; &quot;top&quot;&gt;");
      expect(svg).not.toContain('title="TP53 <Up>');
      expect(svg).toContain("#D55E00");
    }
  });
});

describe("CSV / TSV parser helper, breakApart, proActions, and Draft Upgrader integration", () => {
  it("parses CSV and TSV inputs into Okabe-Ito series with SHA-256 provenance", () => {
    const csv = [
      "log2FC,negLog10P,group,label",
      "-2.1,4.8,Downregulated,MYC",
      "0.1,0.4,Neutral,",
      "2.5,6.2,Upregulated,TP53",
      "bad,row,Ignored,skip",
    ].join("\n");

    const parsedCsv = parseDataPlotCsvTsv(csv);
    expect(parsedCsv.format).toBe("csv");
    expect(parsedCsv.rowCount).toBe(3);
    expect(parsedCsv.series).toHaveLength(3);
    expect(parsedCsv.series[0].color).toBe(OKABE_ITO_DATA_PALETTE[0]);
    expect(parsedCsv.series[1].color).toBe(OKABE_ITO_DATA_PALETTE[1]);
    expect(parsedCsv.series[2].color).toBe(OKABE_ITO_DATA_PALETTE[2]);
    expect(parsedCsv.series[2].points[0].label).toBe("TP53");
    expect(parsedCsv.sha256).toMatch(/^[0-9a-f]{64}$/);
    expect(parsedCsv.sha256).toBe(sha256HexString(csv));

    const tsv = [
      "x\ty\tgroup\tlabel\tsize\tyLow\tyHigh\thighlight",
      "0.5\t12.0\tArm A\tBaseline\t1.5\t10.2\t13.8\tfalse",
      "2.0\t48.5\tArm A\tPeak\t2.4\t44.0\t53.0\ttrue",
    ].join("\n");
    const parsedTsv = parseDataPlotCsvTsv(tsv);
    expect(parsedTsv.format).toBe("tsv");
    expect(parsedTsv.rowCount).toBe(2);
    expect(parsedTsv.series[0].points[1].highlight).toBe(true);
    expect(parsedTsv.series[0].points[1].yLow).toBe(44.0);
    expect(parsedTsv.series[0].points[1].yHigh).toBe(53.0);

    // Parsed series validate cleanly inside a DataBoundPlotNode
    const doc = docWithNode(
      makeSamplePlot("scatter", {
        series: parsedCsv.series,
        sourceFile: "pasted-data.csv",
        sourceSha256: parsedCsv.sha256,
      }),
    );
    expect(() => validateDoc(doc)).not.toThrow();
  });

  it("supports breakApart (grouped & flattened) into schema-valid editable vectors", async () => {
    const plot = makeSamplePlot("bar_points");
    const doc = docWithNode(plot);

    const cap = describeBreakApart(doc, [plot.id]);
    expect(cap.canBreakApart).toBe(true);
    expect(cap.kind).toBe("primitive");

    const grouped = await breakApartSelection(doc, [plot.id], {}, { flatten: false });
    expect(grouped.removedIds).toContain(plot.id);
    expect(grouped.createdIds).toHaveLength(1);
    const wrapper = grouped.nextDoc.nodes[grouped.createdIds[0]];
    expect(wrapper?.type).toBe("group");
    if (wrapper?.type === "group") {
      expect(wrapper.children.length).toBeGreaterThan(8);
    }
    expect(() => validateDoc(grouped.nextDoc)).not.toThrow();

    const flat = await breakApartSelection(doc, [plot.id], {}, { flatten: true });
    expect(flat.createdIds.length).toBeGreaterThan(8);
    expect(() => validateDoc(flat.nextDoc)).not.toThrow();
  });

  it("supports proActions: extractDocumentColors, global recolor, selectSame, align & distribute", () => {
    const p1 = makeSamplePlot("scatter", { id: "plot-1", originMm: [10, 12], widthMm: 50, heightMm: 40 });
    const p2 = makeSamplePlot("volcano", { id: "plot-2", originMm: [80, 30], widthMm: 50, heightMm: 40 });
    let doc = emptyDoc("doc-pro-plots", "nature-2col", 120, "Pro Actions Data Plots");
    doc = applyEdits(doc, insertEdits(doc, p1), () => undefined);
    doc = applyEdits(doc, insertEdits(doc, p2), () => undefined);
    validateDoc(doc);

    // Extract colors & global recolor
    const colors = extractDocumentColors(doc);
    expect(colors.some((c) => c.hex === OKABE_ITO_DATA_PALETTE[0])).toBe(true);
    const recolorEdits = buildGlobalRecolorEdits(doc, { [OKABE_ITO_DATA_PALETTE[0]]: "#009E73" });
    expect(recolorEdits.length).toBe(2);
    const recoloredDoc = applyEdits(doc, recolorEdits, () => undefined);
    validateDoc(recoloredDoc);
    expect((recoloredDoc.nodes["plot-1"] as DataBoundPlotNode).series[0].color).toBe("#009E73");

    // Select same by type, fill, and fontPt
    expect(selectSame(doc, "plot-1", "type")).toEqual(["plot-1", "plot-2"]);
    expect(selectSame(doc, "plot-1", "fill")).toEqual(["plot-1", "plot-2"]);
    expect(selectSame(doc, "plot-1", "fontPt")).toEqual(["plot-1", "plot-2"]);

    // Key-object align top & exact gap distribute
    const alignEdits = buildKeyObjectAlignEdits(doc, ["plot-1", "plot-2"], "plot-1", "top");
    const alignedDoc = applyEdits(doc, alignEdits, () => undefined);
    expect((alignedDoc.nodes["plot-2"] as DataBoundPlotNode).originMm[1]).toBe(12);

    const distEdits = buildExactGapDistributeEdits(alignedDoc, ["plot-1", "plot-2"], "plot-1", "x", 8);
    const distDoc = applyEdits(alignedDoc, distEdits, () => undefined);
    expect((distDoc.nodes["plot-2"] as DataBoundPlotNode).originMm[0]).toBe(68);
    expect(() => validateDoc(distDoc)).not.toThrow();

    // Draft upgrader runs cleanly on documents containing DataBoundPlotNode
    const upgraded = upgradeDraftDocument(distDoc, { preset: "nature-2col" });
    expect(() => validateDoc(upgraded.upgradedDoc)).not.toThrow();
    expect(upgraded.proposal.id).toBeTruthy();
  });
});
