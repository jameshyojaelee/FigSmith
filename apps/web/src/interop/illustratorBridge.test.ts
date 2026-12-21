import { afterEach, describe, expect, it, vi } from "vitest";
import type { FigSmithDocV1, GroupNode, TextNode } from "../scene/types";
import {
  ILLUSTRATOR_FONT_STACK,
  MM_TO_PT,
  buildIllustratorSvg,
  copyForIllustrator,
  extractAdobeAiVectorStream,
  extractRoundtripMetadata,
  illustratorPtToMm,
  mmToIllustratorPt,
  parseIllustratorSvgToNodes,
  type ImportedBrushNode,
  type VectorPathNodeSpec,
} from "./illustratorBridge";

function makeSampleDoc(): FigSmithDocV1 {
  return {
    schemaVersion: "figsmith-v1.0.0",
    documentId: "doc-illustrator-test",
    title: "Synaptic Vesicle Fusion Plate",
    journalPreset: "nature-2col",
    artboard: {
      unit: "mm",
      widthMm: 183,
      heightMm: 120,
      bleedMm: 0,
      backgroundHex: "#FFFFFF",
    },
    theme: {
      paletteId: "editorial",
      slots: ["#DE7454", "#6794B8", "#52A386", "#C85A3A", "#3E6B8E", "#2D7A5F"],
      stroke: "#1A1917",
    },
    layers: [
      { id: "layer-main", name: "Main Layer", visible: true, locked: false, roots: [] },
      { id: "layer-ann", name: "Annotations", visible: true, locked: false, roots: [] },
    ],
    nodes: {},
    attribution: {
      "bio-vesicle-01": {
        id: "bio-vesicle-01",
        title: "Synaptic Vesicle",
        source: "BioIcons",
        source_url: "https://bioicons.com",
        author: "Servier Medical Art",
        spdx: "CC-BY-4.0",
        zero_attribution_eligible: false,
        normalization_tier: "HarmonizeFull",
        sha256_raw: "aaa",
        sha256_norm: "bbb",
        sha256_verbatim: "ccc",
        modifications_history: ["Recolored to editorial palette"],
        tags: ["vesicle"],
        viewBox: [128, 128],
        ports: [],
        notice: "CC-BY-4.0 Servier",
      },
    },
    provenance: {},
    captionPanelRefs: ["a", "b"],
  };
}

async function deflateBytes(input: Uint8Array): Promise<Uint8Array> {
  const cs = new CompressionStream("deflate");
  const writer = cs.writable.getWriter();
  const copy = new Uint8Array(input.byteLength);
  copy.set(input);
  void writer.write(copy).then(() => writer.close());
  const reader = cs.readable.getReader();
  const chunks: Uint8Array[] = [];
  let total = 0;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    if (value) {
      chunks.push(value);
      total += value.byteLength;
    }
  }
  const merged = new Uint8Array(total);
  let offset = 0;
  for (const c of chunks) {
    merged.set(c, offset);
    offset += c.byteLength;
  }
  return merged;
}

async function buildMockPdfAi(opts: {
  mediaBox: [number, number, number, number];
  streamBody: string;
  compress?: boolean;
}): Promise<Uint8Array> {
  const [x0, y0, x1, y1] = opts.mediaBox;
  const header = `%PDF-1.6\n%\xE2\xE3\xCF\xD3\n`;
  const obj1 = `1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n`;
  const obj2 = `2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n`;
  const obj3 = `3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [${x0} ${y0} ${x1} ${y1}] /Contents 4 0 R >>\nendobj\n`;
  const rawBodyBytes = new TextEncoder().encode(opts.streamBody);
  const payloadBytes = opts.compress ? await deflateBytes(rawBodyBytes) : rawBodyBytes;
  const filterStr = opts.compress ? " /Filter /FlateDecode" : "";
  const obj4Prefix = `4 0 obj\n<< /Length ${payloadBytes.byteLength}${filterStr} >>\nstream\n`;
  const obj4Suffix = `\nendstream\nendobj\n%%EOF\n`;

  const enc = new TextEncoder();
  const part1 = enc.encode(header + obj1 + obj2 + obj3 + obj4Prefix);
  const part3 = enc.encode(obj4Suffix);
  const out = new Uint8Array(part1.byteLength + payloadBytes.byteLength + part3.byteLength);
  out.set(part1, 0);
  out.set(payloadBytes, part1.byteLength);
  out.set(part3, part1.byteLength + payloadBytes.byteLength);
  return out;
}

describe("Adobe Illustrator CSS .st0/.st1 class expansion (no black silhouettes)", () => {
  it("expands Illustrator <style> .st0/.st1/multi-selector rules & inline overrides onto imported nodes", () => {
    const illustratorSvg = `<?xml version="1.0" encoding="utf-8"?>
<!-- Generator: Adobe Illustrator 28.0.0, SVG Export Plug-In . SVG Version: 6.00 Build 0)  -->
<svg version="1.1" id="Layer_1" xmlns="http://www.w3.org/2000/svg"
     x="0px" y="0px" viewBox="0 0 283.4646 141.7323" style="enable-background:new 0 0 283.4646 141.7323;" xml:space="preserve">
  <style type="text/css">
    <![CDATA[
      .st0{fill:#E63946;stroke:#1D3557;stroke-width:2;stroke-miterlimit:10;}
      .st1{fill:none;stroke:#457B9D;stroke-width:1.5;stroke-dasharray:4,2;stroke-linecap:round;stroke-linejoin:round;}
      .st2, .st3{fill:#52A386;}
      circle.st4{fill:rgb(222, 116, 84);stroke:#1A1917;stroke-width:1;}
    ]]>
  </style>
  <g id="Layer_Receptors" data-name="Receptors">
    <rect id="box1" class="st0" x="28.3465" y="14.1732" width="85.0394" height="56.6929" rx="5.6693"/>
    <path id="axon1" class="st1" d="M 28.3465 99.2126 C 56.6929 70.8661 113.3858 127.5591 170.0787 99.2126"/>
    <polygon id="tri1" class="st3" points="198.4252,28.3465 226.7717,85.0394 170.0787,85.0394"/>
    <circle id="vesicle1" class="st4" cx="240.9449" cy="42.5197" r="14.1732"/>
    <rect id="override1" class="st0" style="fill:#6794B8;stroke:none;" x="10" y="10" width="20" height="20"/>
  </g>
</svg>`;

    const result = parseIllustratorSvgToNodes(illustratorSvg);
    expect(result.detectedSourceApp).toBe("illustrator");
    expect(result.detectedDpi).toBe(72);

    const allNodes = Object.values(result.nodes);
    const box1 = allNodes.find((n) => n.name === "box1") as ImportedBrushNode;
    const axon1 = allNodes.find((n) => n.name === "axon1") as VectorPathNodeSpec;
    const tri1 = allNodes.find((n) => n.name === "tri1") as VectorPathNodeSpec;
    const vesicle1 = allNodes.find((n) => n.name === "vesicle1") as ImportedBrushNode;
    const override1 = allNodes.find((n) => n.name === "override1") as ImportedBrushNode;

    // None of the Illustrator styled nodes fall back to black (#000000)!
    expect(box1.type).toBe("shape");
    expect(box1.fill).toBe("#E63946");
    expect(box1.stroke).toBe("#1D3557");
    expect(box1.strokePt).toBeCloseTo(2, 2);
    expect(box1.radiusMm).toBeCloseTo(2, 2);

    expect(axon1.type).toBe("vector_path");
    expect(axon1.fill).toBeNull(); // .st1 fill:none preserved!
    expect(axon1.stroke).toBe("#457B9D");
    expect(axon1.strokePt).toBeCloseTo(1.5, 2);
    expect(axon1.dash).toEqual([4, 2]);
    expect(axon1.lineCap).toBe("round");
    expect(axon1.lineJoin).toBe("round");
    expect(axon1.anchors).toHaveLength(2);
    expect(axon1.anchors[0].outX).toBeDefined();
    expect(axon1.anchors[1].inX).toBeDefined();

    expect(tri1.type).toBe("vector_path");
    expect(tri1.closed).toBe(true);
    expect(tri1.fill).toBe("#52A386");

    expect(vesicle1.type).toBe("shape");
    expect(vesicle1.kind).toBe("ellipse");
    expect(vesicle1.fill).toBe("#DE7454");
    expect(vesicle1.stroke).toBe("#1A1917");
    expect(vesicle1.widthMm).toBeCloseTo(10, 2);
    expect(vesicle1.heightMm).toBeCloseTo(10, 2);

    // Inline style="" overrides .st0 class
    expect(override1.fill).toBe("#6794B8");
    expect(override1.stroke).toBeNull();
  });
});

describe("72 DPI Adobe Illustrator SVG vs 96 DPI Inkscape SVG physical mm accuracy", () => {
  it("resolves 72 DPI Illustrator SVG coordinates to exact millimetres (0% 1.333x drift)", () => {
    // 100 mm x 50 mm at 72 DPI = 283.4646 x 141.7323 pt
    // Rect at (10 mm, 5 mm) size 50 mm x 25 mm -> (28.3465, 14.1732) size (141.7323, 70.8661)
    const aiSvg = `<!-- Generator: Adobe Illustrator 27.9.0 -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 283.4646 141.7323">
  <rect id="ai-rect" x="28.3465" y="14.1732" width="141.7323" height="70.8661" fill="#DE7454"/>
</svg>`;
    const parsed = parseIllustratorSvgToNodes(aiSvg);
    expect(parsed.detectedDpi).toBe(72);
    expect(parsed.sourceDimensionsMm.widthMm).toBeCloseTo(100, 2);
    expect(parsed.sourceDimensionsMm.heightMm).toBeCloseTo(50, 2);

    const rect = Object.values(parsed.nodes).find((n) => n.name === "ai-rect") as ImportedBrushNode;
    expect(rect.originMm[0]).toBeCloseTo(10, 2);
    expect(rect.originMm[1]).toBeCloseTo(5, 2);
    expect(rect.widthMm).toBeCloseTo(50, 2);
    expect(rect.heightMm).toBeCloseTo(25, 2);
  });

  it("resolves 96 DPI Inkscape SVG coordinates to exact millimetres", () => {
    // 100 mm x 50 mm at 96 DPI = 377.9528 x 188.9764 px
    // Rect at (10 mm, 5 mm) size 50 mm x 25 mm -> (37.7953, 18.8976) size (188.9764, 94.4882)
    const inkSvg = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
     width="377.9528px" height="188.9764px" viewBox="0 0 377.9528 188.9764">
  <g inkscape:groupmode="layer" inkscape:label="Inkscape Layer">
    <rect id="ink-rect" x="37.7953" y="18.8976" width="188.9764" height="94.4882" fill="#3E6B8E"/>
  </g>
</svg>`;
    const parsed = parseIllustratorSvgToNodes(inkSvg);
    expect(parsed.detectedSourceApp).toBe("inkscape");
    expect(parsed.detectedDpi).toBe(96);
    expect(parsed.sourceDimensionsMm.widthMm).toBeCloseTo(100, 2);
    expect(parsed.sourceDimensionsMm.heightMm).toBeCloseTo(50, 2);
    expect(parsed.layers[0].name).toBe("Inkscape Layer");

    const rect = Object.values(parsed.nodes).find((n) => n.name === "ink-rect") as ImportedBrushNode;
    expect(rect.originMm[0]).toBeCloseTo(10, 2);
    expect(rect.originMm[1]).toBeCloseTo(5, 2);
    expect(rect.widthMm).toBeCloseTo(50, 2);
    expect(rect.heightMm).toBeCloseTo(25, 2);
  });
});

describe("Full FigSmith -> Illustrator SVG -> FigSmith lossless round-trip", () => {
  it("matches exact 72-dpi Rust scaling math (< 0.001 mm) and round-trips layers, paths, text & metadata", () => {
    const doc = makeSampleDoc();
    const rawFigSmithSvg = `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="183mm" height="120mm" viewBox="0 0 183 120">
  <style>
    :root { --membrane: #3E6B8E; }
    .signal { fill: none; stroke: var(--accent, #C85A3A); stroke-width: 0.7056; vector-effect: non-scaling-stroke; }
  </style>
  <g id="main" data-name="Main Layer">
    <rect id="panel-bg" x="10" y="15" width="75" height="45" rx="2" fill="var(--membrane)" stroke="#1A1917" stroke-width="0.3528"/>
    <path id="curve-1" class="signal" d="M 12 40 C 25 20 55 60 72 40"/>
  </g>
  <g id="ann" data-name="Annotations">
    <text id="label-a" x="12" y="12" font-family="Inter, sans-serif" font-size="2.8222" font-weight="700" fill="var(--ink)" text-anchor="start">Panel A: <tspan dy="0.8">Ca2+</tspan> influx</text>
    <line id="scale-bar" x1="120" y1="100" x2="145" y2="100" stroke="#1A1917" stroke-width="0.5292"/>
  </g>
</svg>`;

    const illustratorSvg = buildIllustratorSvg(doc, rawFigSmithSvg);

    // 1. Verify exact 72-dpi PostScript pt root attributes matching Rust illustrator.rs to < 0.001 mm
    expect(illustratorSvg).toContain('width="183mm"');
    expect(illustratorSvg).toContain('height="120mm"');
    const vbMatch = /viewBox="0 0 ([0-9.]+) ([0-9.]+)"/.exec(illustratorSvg);
    expect(vbMatch).not.toBeNull();
    const vbW = Number(vbMatch![1]);
    const vbH = Number(vbMatch![2]);
    expect(Math.abs(vbW - mmToIllustratorPt(183))).toBeLessThan(0.001);
    expect(Math.abs(vbH - mmToIllustratorPt(120))).toBeLessThan(0.001);
    expect(Math.abs(illustratorPtToMm(vbW) - 183)).toBeLessThan(0.001);
    expect(Math.abs(illustratorPtToMm(vbH) - 120)).toBeLessThan(0.001);

    // Inner artboard transform uses exact 72/25.4 scale factor
    expect(illustratorSvg).toContain(`id="FigSmith_Artboard" transform="scale(${MM_TO_PT.toFixed(6)})"`);

    // Named layers for Illustrator + Inkscape/Affinity
    expect(illustratorSvg).toContain('id="Layer_Main_Layer" data-name="Main Layer"');
    expect(illustratorSvg).toContain('inkscape:groupmode="layer" inkscape:label="Main Layer"');
    expect(illustratorSvg).toContain('id="Layer_Annotations" data-name="Annotations"');

    // Editable text font stack & zero CSS hazards
    expect(illustratorSvg).toContain(`font-family="${ILLUSTRATOR_FONT_STACK}"`);
    expect(illustratorSvg).not.toContain("var(");
    expect(illustratorSvg).not.toContain("<style");
    expect(illustratorSvg).not.toContain("vector-effect");

    // Roundtrip metadata present & directly extractable
    const metaDirect = extractRoundtripMetadata(illustratorSvg);
    expect(metaDirect?.journalPreset).toBe("nature-2col");
    expect(metaDirect?.attribution["bio-vesicle-01"]?.author).toBe("Servier Medical Art");

    // 2. Round-trip back into FigSmith native nodes!
    const imported = parseIllustratorSvgToNodes(illustratorSvg);
    expect(imported.detectedSourceApp).toBe("figsmith");
    expect(imported.detectedDpi).toBeNull(); // explicit mm dimensions
    expect(imported.sourceDimensionsMm.widthMm).toBeCloseTo(183, 3);
    expect(imported.sourceDimensionsMm.heightMm).toBeCloseTo(120, 3);

    // Synthetic FigSmith_Artboard unwrapped cleanly so user layers are top-level!
    expect(imported.layers.map((l) => l.name)).toEqual(["Main Layer", "Annotations"]);
    const topGroups = imported.rootIds.map((id) => imported.nodes[id] as GroupNode);
    expect(topGroups.every((g) => g.type === "group")).toBe(true);
    expect(topGroups.map((g) => g.name)).toEqual(["Main Layer", "Annotations"]);

    // Verify exact mm coordinates survived FigSmith -> 72-dpi Illustrator -> FigSmith!
    const allNodes = Object.values(imported.nodes);
    const panelBg = allNodes.find((n) => n.name === "panel-bg") as ImportedBrushNode;
    expect(panelBg.type).toBe("shape");
    expect(panelBg.originMm[0]).toBeCloseTo(10, 2);
    expect(panelBg.originMm[1]).toBeCloseTo(15, 2);
    expect(panelBg.widthMm).toBeCloseTo(75, 2);
    expect(panelBg.heightMm).toBeCloseTo(45, 2);
    expect(panelBg.fill).toBe("#3E6B8E");
    expect(panelBg.strokePt).toBeCloseTo(1, 2);

    const curve = allNodes.find((n) => n.name === "curve-1") as VectorPathNodeSpec;
    expect(curve.type).toBe("vector_path");
    expect(curve.fill).toBeNull();
    expect(curve.stroke).toBe("#C85A3A");
    expect(curve.strokePt).toBeCloseTo(2, 2);
    expect(curve.anchors).toHaveLength(2);
    expect(curve.originMm[0] + curve.anchors[0].x).toBeCloseTo(12, 2);
    expect(curve.originMm[1] + curve.anchors[0].y).toBeCloseTo(40, 2);
    expect(curve.originMm[0] + curve.anchors[1].x).toBeCloseTo(72, 2);
    expect(curve.originMm[1] + curve.anchors[1].y).toBeCloseTo(40, 2);

    const label = allNodes.find((n) => n.name === "label-a") as TextNode;
    expect(label.type).toBe("text");
    expect(label.originMm[0]).toBeCloseTo(12, 2);
    expect(label.originMm[1]).toBeCloseTo(12, 2);
    expect(label.fontPt).toBeCloseTo(8, 1);
    expect(label.runs.map((r) => r.text).join("")).toBe("Panel A: Ca2+ influx");
    expect(label.runs[0].bold).toBe(true);
    expect(label.runs.some((r) => r.baseline === "sub" && r.text === "Ca2+")).toBe(true);

    const scaleBar = allNodes.find((n) => n.name === "scale-bar") as ImportedBrushNode;
    expect(scaleBar.type).toBe("shape");
    expect(scaleBar.kind).toBe("line");
    expect(scaleBar.originMm[0]).toBeCloseTo(120, 2);
    expect(scaleBar.widthMm).toBeCloseTo(25, 2);
    expect(scaleBar.strokePt).toBeCloseTo(1.5, 2);

    // Roundtrip metadata recovered intact
    expect(imported.roundtripMetadata).not.toBeNull();
    expect(imported.roundtripMetadata!.journalPreset).toBe("nature-2col");
    expect(imported.roundtripMetadata!.title).toBe("Synaptic Vesicle Fusion Plate");
    expect(imported.roundtripMetadata!.attribution["bio-vesicle-01"].spdx).toBe("CC-BY-4.0");
  });
});

describe("copyForIllustrator clipboard bridge & browser fallbacks", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("writes both image/svg+xml and text/plain via ClipboardItem when supported", async () => {
    const writtenItems: Array<Record<string, Blob>> = [];
    class MockClipboardItem {
      data: Record<string, Blob>;
      constructor(data: Record<string, Blob>) {
        this.data = data;
      }
    }
    vi.stubGlobal("ClipboardItem", MockClipboardItem);
    vi.stubGlobal("navigator", {
      clipboard: {
        write: vi.fn(async (items: MockClipboardItem[]) => {
          writtenItems.push(items[0].data);
        }),
        writeText: vi.fn(),
      },
    });

    const doc = makeSampleDoc();
    const res = await copyForIllustrator(
      doc,
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 183 120"><rect x="0" y="0" width="50" height="30" fill="#DE7454"/></svg>`,
    );

    expect(res.ok).toBe(true);
    expect(res.method).toBe("clipboard-item-dual");
    expect(res.formatsWritten).toEqual(["image/svg+xml", "text/plain"]);
    expect(writtenItems).toHaveLength(1);
    expect(Object.keys(writtenItems[0]).sort()).toEqual(["image/svg+xml", "text/plain"]);
    expect(await writtenItems[0]["image/svg+xml"].text()).toContain('id="FigSmith_Artboard"');
  });

  it("falls back cleanly to navigator.clipboard.writeText when ClipboardItem rejects image/svg+xml", async () => {
    const writeText = vi.fn(async (_text: string) => {});
    class ThrowingClipboardItem {
      constructor() {
        throw new TypeError("image/svg+xml not supported");
      }
    }
    vi.stubGlobal("ClipboardItem", ThrowingClipboardItem);
    vi.stubGlobal("navigator", {
      clipboard: {
        write: vi.fn(),
        writeText,
      },
    });

    const doc = makeSampleDoc();
    const res = await copyForIllustrator(
      doc,
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 183 120"><circle cx="20" cy="20" r="10" fill="#52A386"/></svg>`,
    );

    expect(res.ok).toBe(true);
    expect(res.method).toBe("clipboard-text");
    expect(res.formatsWritten).toEqual(["text/plain"]);
    expect(writeText).toHaveBeenCalledTimes(1);
    expect(writeText.mock.calls[0][0]).toContain('width="183mm"');
  });
});

describe("Modern PDF-compatible Adobe .ai binary extraction & legacy .ai diagnostic", () => {
  it("extracts uncompressed PDF-compatible .ai vector operators (m/l/c/re/rg/RG/w/cm/f/B) in exact mm", async () => {
    // 100 mm x 50 mm MediaBox = 283.4646 x 141.7323 pt
    // PDF y-up: top of page is y=141.7323 pt (0 mm), bottom is y=0 pt (50 mm)
    const stream = [
      "q",
      "0.8706 0.4549 0.3294 rg", // #DE7454 fill
      "28.3465 85.0394 141.7323 28.3465 re", // x=10mm, y_bottom=30mm..y_top=40mm -> y_down: 10mm..20mm, w=50mm, h=10mm
      "f",
      "Q",
      "q",
      "1 0 0 1 28.3465 0 cm", // translate +10 mm in X
      "0.2431 0.4196 0.5569 rg", // #3E6B8E fill
      "0.1020 0.0980 0.0902 RG", // #1A1917 stroke
      "1.5 w",
      "1 J 1 j",
      "0 14.1732 m", // (10mm, 45mm)
      "56.6929 14.1732 l", // (30mm, 45mm)
      "85.0394 42.5197 85.0394 70.8661 56.6929 85.0394 c",
      "h",
      "B",
      "Q",
    ].join("\n");

    const aiBytes = await buildMockPdfAi({
      mediaBox: [0, 0, 283.4646, 141.7323],
      streamBody: stream,
      compress: false,
    });

    const result = await extractAdobeAiVectorStream(aiBytes);
    expect(result.ok).toBe(true);
    expect(result.format).toBe("pdf-compatible-ai");
    expect(result.isPdfCompatible).toBe(true);
    expect(result.pdfVersion).toBe("1.6");
    expect(result.mediaBoxMm?.widthMm).toBeCloseTo(100, 2);
    expect(result.mediaBoxMm?.heightMm).toBeCloseTo(50, 2);
    expect(result.streamsParsed).toBe(1);
    expect(result.nodes).toHaveLength(2);

    const rectPath = result.nodes[0];
    expect(rectPath.type).toBe("vector_path");
    expect(rectPath.closed).toBe(true);
    expect(rectPath.fill).toBe("#DE7454");
    expect(rectPath.stroke).toBeNull();
    expect(rectPath.originMm[0]).toBeCloseTo(10, 2);
    expect(rectPath.originMm[1]).toBeCloseTo(10, 2);
    expect(rectPath.anchors).toHaveLength(4);

    const curvedPath = result.nodes[1];
    expect(curvedPath.closed).toBe(true);
    expect(curvedPath.fill).toBe("#3E6B8E");
    expect(curvedPath.stroke).toBe("#1A1917");
    expect(curvedPath.strokePt).toBeCloseTo(1.5, 2);
    expect(curvedPath.lineCap).toBe("round");
    expect(curvedPath.lineJoin).toBe("round");
    // Translated by +10 mm in X via `cm`
    expect(curvedPath.originMm[0] + curvedPath.anchors[0].x).toBeCloseTo(10, 2);
    expect(curvedPath.anchors.some((a) => a.outX !== undefined && a.outY !== undefined)).toBe(true);
    expect(curvedPath.anchors.some((a) => a.inX !== undefined && a.inY !== undefined)).toBe(true);
  });

  it("decompresses /FlateDecode PDF-compatible .ai streams cleanly", async () => {
    const stream = "0.3216 0.6392 0.5255 rg\n28.3465 28.3465 85.0394 56.6929 re\nf\n";
    const compressedAi = await buildMockPdfAi({
      mediaBox: [0, 0, 283.4646, 141.7323],
      streamBody: stream,
      compress: true,
    });

    const result = await extractAdobeAiVectorStream(compressedAi);
    expect(result.ok).toBe(true);
    expect(result.flateStreamsDecompressed).toBe(1);
    expect(result.nodes).toHaveLength(1);
    expect(result.nodes[0].fill).toBe("#52A386");
    expect(result.nodes[0].closed).toBe(true);
    expect(result.nodes[0].originMm[0]).toBeCloseTo(10, 2);
  });

  it("gracefully detects legacy non-PDF PostScript .ai files with an actionable message", async () => {
    const legacyAi = new TextEncoder().encode(
      "%!PS-Adobe-3.0\n%%Creator: Adobe Illustrator(TM) 8.0\n%%Title: LegacyPlate.ai\n%%BoundingBox: 0 0 612 792\n%%EndComments\n",
    );
    const result = await extractAdobeAiVectorStream(legacyAi);
    expect(result.ok).toBe(false);
    expect(result.format).toBe("legacy-postscript-ai");
    expect(result.isPdfCompatible).toBe(false);
    expect(result.nodes).toEqual([]);
    expect(result.error).toMatch(/Create PDF Compatible File/i);
    expect(result.error).toMatch(/SVG/i);
  });

  it("gracefully detects modern .ai files saved without PDF Content", async () => {
    const stubAi = await buildMockPdfAi({
      mediaBox: [0, 0, 612, 792],
      streamBody: "BT /F1 12 Tf 72 720 Td (This is an Adobe Illustrator File that was saved without PDF Content) Tj ET",
      compress: false,
    });
    const result = await extractAdobeAiVectorStream(stubAi);
    expect(result.ok).toBe(false);
    expect(result.format).toBe("pdf-without-content");
    expect(result.isPdfCompatible).toBe(false);
    expect(result.error).toMatch(/saved without PDF Content/i);
  });
});

describe("Security & DoS regressions (illustratorBridge)", () => {
  it("CRIT #1: aborts FlateDecode zip-bomb streams at the byte budget without OOM or unhandled rejection", async () => {
    // 33 MiB of zeros compresses to ~33 KiB via deflate, exceeding MAX_FLATE_STREAM_BYTES (32 MiB)
    const rawBomb = new Uint8Array(33 * 1024 * 1024);
    const deflatedBomb = await deflateBytes(rawBomb);
    expect(deflatedBomb.byteLength).toBeLessThan(200_000);

    const enc = new TextEncoder();
    const prefix = enc.encode(
      `%PDF-1.6\n1 0 obj\n<< /Type /Page /MediaBox [0 0 283.4646 141.7323] >>\nendobj\n` +
        `2 0 obj\n<< /Length ${deflatedBomb.byteLength} /Filter /FlateDecode >>\nstream\n`,
    );
    const suffix = enc.encode(`\nendstream\nendobj\n%%EOF\n`);
    const aiBytes = new Uint8Array(prefix.byteLength + deflatedBomb.byteLength + suffix.byteLength);
    aiBytes.set(prefix, 0);
    aiBytes.set(deflatedBomb, prefix.byteLength);
    aiBytes.set(suffix, prefix.byteLength + deflatedBomb.byteLength);

    const res = await extractAdobeAiVectorStream(aiBytes);
    expect(res.ok).toBe(true);
    expect(res.flateStreamsDecompressed).toBe(0);
    expect(res.warnings.some((w) => /budget/i.test(w))).toBe(true);
  });

  it("CRIT #2: PDF tokenizer terminates cleanly on stray ')', single '>', '{', and '}' delimiters", async () => {
    const malformedStream = ") > { } )) >> > {{{ }}} 0.5 0.2 0.1 rg 28.3465 28.3465 56.6929 28.3465 re f";
    const aiBytes = await buildMockPdfAi({
      mediaBox: [0, 0, 283.4646, 141.7323],
      streamBody: malformedStream,
      compress: false,
    });

    const t0 = performance.now();
    const res = await extractAdobeAiVectorStream(aiBytes);
    expect(performance.now() - t0).toBeLessThan(500);
    expect(res.ok).toBe(true);
    expect(res.nodes).toHaveLength(1);
    expect(res.nodes[0].closed).toBe(true);
  });

  it("HIGH #1: strips <script>, nested <script>, <animate*>, <set>, <handler>, <foreignObject>, <iframe>, on*, and unsafe href/src", () => {
    const doc = makeSampleDoc();
    const hostileSvg = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 183 120">
      <defs><linearGradient id="safeGrad"><stop offset="0" stop-color="#DE7454"/></linearGradient></defs>
      <script>alert(1)</script>
      <script><script></script>alert(2)</script>
      <foreignObject width="50" height="50"><div>evil</div></foreignObject>
      <iframe src="https://evil.test"/>
      <object data="https://evil.test"/>
      <embed src="https://evil.test"/>
      <handler>evil()</handler>
      <rect id="r1" x="10" y="10" width="20" height="20" fill="#DE7454" OnLoad="alert(1)" ONCLICK="alert(2)">
        <animate attributeName="x" from="0" to="10" dur="1s"/>
        <set attributeName="fill" to="red"/>
        <animateTransform attributeName="transform" type="rotate" from="0" to="360"/>
        <animateMotion path="M0,0 L10,10"/>
      </rect>
      <a href="javascript:alert(1)" xlink:href="vbscript:msgbox(1)"><circle cx="40" cy="40" r="5" fill="#3E6B8E"/></a>
      <image id="img-bad1" href="https://evil.test/track.png" x="0" y="0" width="10" height="10"/>
      <image id="img-bad2" xlink:href="data:text/html,&lt;script&gt;alert(1)&lt;/script&gt;" x="0" y="0" width="10" height="10"/>
      <image id="img-bad3" href="data:image/svg+xml;base64,PHN2Zy8+" x="0" y="0" width="10" height="10"/>
      <image id="img-ok" href="data:image/png;base64,iVBORw0KGgo=" x="0" y="0" width="10" height="10"/>
      <use id="use-ok" href="#safeGrad"/>
    </svg>`;

    const out = buildIllustratorSvg(doc, hostileSvg);
    expect(out).not.toMatch(/<script/i);
    expect(out).not.toMatch(/alert\(/i);
    expect(out).not.toMatch(/<foreignObject/i);
    expect(out).not.toMatch(/<animate/i);
    expect(out).not.toMatch(/<set\b/i);
    expect(out).not.toMatch(/<handler/i);
    expect(out).not.toMatch(/<iframe|<object|<embed/i);
    expect(out).not.toMatch(/onload|onclick/i);
    expect(out).not.toMatch(/javascript:|vbscript:|evil\.test|data:text\/html|data:image\/svg\+xml/i);
    // Safe fragment and safe PNG data URL preserved
    expect(out).toContain('href="#safeGrad"');
    expect(out).toContain('href="data:image/png;base64,iVBORw0KGgo="');
  });

  it("HIGH #2: caps CSS var() Billion Laughs expansion and prevents XML injection via CSS tokens", () => {
    const doc = makeSampleDoc();
    const defs: string[] = [];
    for (let k = 0; k < 15; k++) {
      defs.push(`--v${k}: var(--v${k + 1}) var(--v${k + 1}) var(--v${k + 1}) var(--v${k + 1});`);
    }
    defs.push(`--v15: #DE7454;`);
    defs.push(`--inj: </g><script>alert(1)</script><g>;`);

    const bombSvg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 183 120">
      <style>:root { ${defs.join(" ")} }</style>
      <rect x="0" y="0" width="10" height="10" fill="var(--v0)" stroke="var(--inj)"/>
    </svg>`;

    const t0 = performance.now();
    const out = buildIllustratorSvg(doc, bombSvg);
    expect(performance.now() - t0).toBeLessThan(1000);
    expect(out.length).toBeLessThan(200_000);
    expect(out).not.toMatch(/<script/i);
  });

  it("HIGH #5: avoids ReDoS on pathological rgb(), <style>, and large SVG path strings", () => {
    const longSpaces = " ".repeat(20_000);
    const longCssNoBrace = "a".repeat(50_000);
    const bigPath = "M 0 0 " + Array.from({ length: 3000 }, (_, i) => `L ${i} ${i % 50}`).join(" ");
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">
      <style>${longCssNoBrace} .st0 { fill: rgb(10${longSpaces}x); }</style>
      <path class="st0" d="${bigPath}"/>
    </svg>`;

    const t0 = performance.now();
    const parsed = parseIllustratorSvgToNodes(svg);
    expect(performance.now() - t0).toBeLessThan(1000);
    expect(Object.keys(parsed.nodes).length).toBeGreaterThan(0);
  });

  it("MED #3: enforces XML recursion depth cap (> 64) without stack overflow", () => {
    const doc = makeSampleDoc();
    const depth = 500;
    const nested = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">` +
      "<g>".repeat(depth) +
      `<rect x="1" y="1" width="10" height="10" fill="#DE7454"/>` +
      "</g>".repeat(depth) +
      `</svg>`;

    expect(() => buildIllustratorSvg(doc, nested)).not.toThrow();
    expect(() => parseIllustratorSvgToNodes(nested)).not.toThrow();
  });
});
