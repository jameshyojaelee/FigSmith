import { describe, expect, it } from "vitest";
import {
  buildEditablePlotNodes,
  decodeTiff,
  decodeTiffToPngDataUrl,
  detectImportKind,
  inspectPdfMetadata,
  parseEpsToNodes,
  parseTabularData,
  type ImportedSceneNode,
  type VectorPathNodeSpec,
} from "./universalImport";
import {
  buildAttributionBibtex,
  buildEpsFromSvg,
  buildLatexSnippet,
  buildMarkdownSnippet,
  buildPptxBytes,
  buildSlidesBundleZip,
  injectJfifDpi,
  readJfifDpi,
  rgbToCmyk,
} from "./universalExport";

// ---- Test Helpers ----

/** Recursively assert that every numeric field on a scene node is finite (zero NaN / Infinity). */
function assertNoNaN(value: unknown, path = "root"): void {
  if (typeof value === "number") {
    expect(Number.isFinite(value), `Expected finite number at ${path}, got ${value}`).toBe(true);
    return;
  }
  if (Array.isArray(value)) {
    value.forEach((item, idx) => assertNoNaN(item, `${path}[${idx}]`));
    return;
  }
  if (value && typeof value === "object") {
    for (const [k, v] of Object.entries(value)) {
      assertNoNaN(v, `${path}.${k}`);
    }
  }
}

/** Minimal ZIP reader (parses STORE local entries from buildZipStore output) for PPTX & bundle verification. */
function readZipEntries(zip: Uint8Array): Map<string, Uint8Array> {
  const view = new DataView(zip.buffer, zip.byteOffset, zip.byteLength);
  const decoder = new TextDecoder();
  const entries = new Map<string, Uint8Array>();
  let pos = 0;
  while (pos + 30 <= zip.length && view.getUint32(pos, true) === 0x04034b50) {
    const compMethod = view.getUint16(pos + 8, true);
    expect(compMethod).toBe(0);
    const compSize = view.getUint32(pos + 18, true);
    const nameLen = view.getUint16(pos + 26, true);
    const extraLen = view.getUint16(pos + 28, true);
    const name = decoder.decode(zip.subarray(pos + 30, pos + 30 + nameLen));
    const dataStart = pos + 30 + nameLen + extraLen;
    entries.set(name, zip.subarray(dataStart, dataStart + compSize));
    pos = dataStart + compSize;
  }
  return entries;
}

/** PackBits encoder for TIFF compression=32773 test fixtures. */
function encodePackBits(raw: Uint8Array): Uint8Array {
  const out: number[] = [];
  let i = 0;
  while (i < raw.length) {
    let run = 1;
    while (i + run < raw.length && run < 128 && raw[i + run] === raw[i]) run++;
    if (run >= 3) {
      out.push((257 - run) & 0xff, raw[i]);
      i += run;
    } else {
      const start = i;
      let lit = 0;
      while (i < raw.length && lit < 128) {
        if (i + 2 < raw.length && raw[i] === raw[i + 1] && raw[i] === raw[i + 2]) break;
        i++;
        lit++;
      }
      out.push(lit - 1);
      for (let k = start; k < start + lit; k++) out.push(raw[k]);
    }
  }
  return new Uint8Array(out);
}

/** Minimal MSB-first TIFF LZW encoder (early-change) for compression=5 test fixtures. */
function encodeTiffLzw(raw: Uint8Array): Uint8Array {
  const CLEAR = 256;
  const EOI = 257;
  const bytes: number[] = [];
  let bitBuf = 0;
  let bitCount = 0;
  const writeBits = (code: number, width: number) => {
    bitBuf = (bitBuf << width) | code;
    bitCount += width;
    while (bitCount >= 8) {
      bitCount -= 8;
      bytes.push((bitBuf >>> bitCount) & 0xff);
      bitBuf &= (1 << bitCount) - 1;
    }
  };

  let dict = new Map<string, number>();
  let nextCode = 258;
  let codeSize = 9;
  const reset = () => {
    dict = new Map();
    for (let i = 0; i < 256; i++) dict.set(String.fromCharCode(i), i);
    nextCode = 258;
    codeSize = 9;
  };

  reset();
  writeBits(CLEAR, codeSize);

  let w = "";
  for (let i = 0; i < raw.length; i++) {
    const c = String.fromCharCode(raw[i]);
    const wc = w + c;
    if (dict.has(wc)) {
      w = wc;
    } else {
      writeBits(dict.get(w)!, codeSize);
      if (nextCode < 4094) {
        dict.set(wc, nextCode++);
        if (nextCode === 512) codeSize = 10;
        else if (nextCode === 1024) codeSize = 11;
        else if (nextCode === 2048) codeSize = 12;
      } else {
        writeBits(CLEAR, codeSize);
        reset();
      }
      w = c;
    }
  }
  if (w.length > 0) writeBits(dict.get(w)!, codeSize);
  writeBits(EOI, codeSize);
  if (bitCount > 0) bytes.push((bitBuf << (8 - bitCount)) & 0xff);
  return new Uint8Array(bytes);
}

/** Synthetic single-strip TIFF writer (LE or BE, 8/16-bit, Grayscale/RGB/RGBA, Uncompressed/PackBits/LZW, DPI). */
function buildTestTiff(opts: {
  width: number;
  height: number;
  samplesPerPixel: number;
  bitsPerSample: number;
  photometric: number;
  compression?: number;
  predictor?: number;
  xDpi?: number;
  yDpi?: number;
  littleEndian?: boolean;
  pixelBytes: Uint8Array;
}): Uint8Array {
  const little = opts.littleEndian ?? true;
  const compression = opts.compression ?? 1;
  const predictor = opts.predictor ?? 1;

  // Apply horizontal differencing if predictor === 2
  const prepped = new Uint8Array(opts.pixelBytes);
  if (predictor === 2 && opts.bitsPerSample === 8) {
    const rowStride = opts.width * opts.samplesPerPixel;
    for (let r = 0; r < opts.height; r++) {
      const base = r * rowStride;
      for (let i = rowStride - 1; i >= opts.samplesPerPixel; i--) {
        prepped[base + i] = (prepped[base + i] - prepped[base + i - opts.samplesPerPixel]) & 0xff;
      }
    }
  }

  const stripPayload =
    compression === 32773
      ? encodePackBits(prepped)
      : compression === 5
        ? encodeTiffLzw(prepped)
        : prepped;

  interface TagDef {
    tag: number;
    type: number;
    count: number;
    inlineVal?: number;
    extraBytes?: Uint8Array;
  }

  const tags: TagDef[] = [
    { tag: 256, type: 4, count: 1, inlineVal: opts.width },
    { tag: 257, type: 4, count: 1, inlineVal: opts.height },
  ];

  // BitsPerSample (tag 258): if samples > 2, must be stored externally
  if (opts.samplesPerPixel === 1) {
    tags.push({ tag: 258, type: 3, count: 1, inlineVal: opts.bitsPerSample });
  } else {
    const bpsBuf = new Uint8Array(opts.samplesPerPixel * 2);
    const bv = new DataView(bpsBuf.buffer);
    for (let i = 0; i < opts.samplesPerPixel; i++) bv.setUint16(i * 2, opts.bitsPerSample, little);
    tags.push({ tag: 258, type: 3, count: opts.samplesPerPixel, extraBytes: bpsBuf });
  }

  tags.push(
    { tag: 259, type: 3, count: 1, inlineVal: compression },
    { tag: 262, type: 3, count: 1, inlineVal: opts.photometric },
    { tag: 273, type: 4, count: 1, inlineVal: 0 }, // StripOffset patched below
    { tag: 277, type: 3, count: 1, inlineVal: opts.samplesPerPixel },
    { tag: 278, type: 4, count: 1, inlineVal: opts.height },
    { tag: 279, type: 4, count: 1, inlineVal: stripPayload.length },
  );

  if (opts.xDpi) {
    const rat = new Uint8Array(8);
    const rv = new DataView(rat.buffer);
    rv.setUint32(0, Math.round(opts.xDpi * 100), little);
    rv.setUint32(4, 100, little);
    tags.push({ tag: 282, type: 5, count: 1, extraBytes: rat });
  }
  if (opts.yDpi) {
    const rat = new Uint8Array(8);
    const rv = new DataView(rat.buffer);
    rv.setUint32(0, Math.round(opts.yDpi * 100), little);
    rv.setUint32(4, 100, little);
    tags.push({ tag: 283, type: 5, count: 1, extraBytes: rat });
  }
  tags.push({ tag: 296, type: 3, count: 1, inlineVal: 2 }); // inch
  if (predictor !== 1) {
    tags.push({ tag: 317, type: 3, count: 1, inlineVal: predictor });
  }

  tags.sort((a, b) => a.tag - b.tag);

  const ifdOffset = 8;
  const ifdSize = 2 + tags.length * 12 + 4;
  let extraOffset = ifdOffset + ifdSize;
  const extraOffsets = new Map<number, number>();
  for (const t of tags) {
    if (t.extraBytes && t.extraBytes.length > 4) {
      extraOffsets.set(t.tag, extraOffset);
      extraOffset += t.extraBytes.length;
    }
  }
  const stripOffset = extraOffset;
  const totalLen = stripOffset + stripPayload.length;

  const out = new Uint8Array(totalLen);
  const view = new DataView(out.buffer);
  out[0] = little ? 0x49 : 0x4d;
  out[1] = little ? 0x49 : 0x4d;
  view.setUint16(2, 42, little);
  view.setUint32(4, ifdOffset, little);

  view.setUint16(ifdOffset, tags.length, little);
  let entryPos = ifdOffset + 2;
  for (const t of tags) {
    view.setUint16(entryPos, t.tag, little);
    view.setUint16(entryPos + 2, t.type, little);
    view.setUint32(entryPos + 4, t.count, little);
    if (t.tag === 273) {
      view.setUint32(entryPos + 8, stripOffset, little);
    } else if (t.extraBytes) {
      if (t.extraBytes.length <= 4) {
        out.set(t.extraBytes, entryPos + 8);
      } else {
        const off = extraOffsets.get(t.tag)!;
        view.setUint32(entryPos + 8, off, little);
        out.set(t.extraBytes, off);
      }
    } else if (t.type === 3 && t.count === 1) {
      view.setUint16(entryPos + 8, t.inlineVal ?? 0, little);
    } else {
      view.setUint32(entryPos + 8, t.inlineVal ?? 0, little);
    }
    entryPos += 12;
  }
  view.setUint32(entryPos, 0, little); // next IFD = 0
  out.set(stripPayload, stripOffset);
  return out;
}

// ---- 1. File-Type Detection Tests ----

describe("detectImportKind", () => {
  it("routes all supported figure and tabular formats via magic bytes and extensions", () => {
    expect(detectImportKind("plate.png", new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])).kind).toBe("png");
    expect(detectImportKind("photo.jpg", new Uint8Array([0xff, 0xd8, 0xff, 0xe0])).kind).toBe("jpeg");
    expect(detectImportKind("img.webp", new Uint8Array([0x52, 0x49, 0x46, 0x46, 0, 0, 0, 0, 0x57, 0x45, 0x42, 0x50])).kind).toBe("webp");
    expect(detectImportKind("blot.tif", new Uint8Array([0x49, 0x49, 0x2a, 0x00, 8, 0, 0, 0])).kind).toBe("tiff");
    expect(detectImportKind("blot_be.tiff", new Uint8Array([0x4d, 0x4d, 0x00, 0x2a, 0, 0, 0, 8])).kind).toBe("tiff");
    expect(detectImportKind("doc.pdf", "%PDF-1.7\n").kind).toBe("pdf");
    expect(detectImportKind("art.ai", "%PDF-1.6\n").kind).toBe("ai");
    expect(detectImportKind("vec.eps", "%!PS-Adobe-3.0 EPSF-3.0\n").kind).toBe("eps");
    expect(detectImportKind("fig.svg", '<svg xmlns="http://www.w3.org/2000/svg"></svg>').kind).toBe("svg");
    expect(detectImportKind("proj.figsmith", '{"schemaVersion":"figsmith-v1.0.0"}').kind).toBe("figsmith");
    expect(detectImportKind("bundle.figsmithz", new Uint8Array([0x50, 0x4b, 0x03, 0x04, 20, 0])).kind).toBe("figsmithz");
    expect(detectImportKind("counts.csv").kind).toBe("csv");
    expect(detectImportKind("genes.tsv").kind).toBe("tsv");
    expect(detectImportKind("table.json", '[{"gene":"TP53","log2FC":2.3}]').kind).toBe("json");
  });
});

// ---- 2. CSV / TSV / JSON Parsing & 4 Editable Vector Plot Types ----

describe("parseTabularData & buildEditablePlotNodes", () => {
  it("parses quoted CSV fields, scientific notation, and missing values accurately", () => {
    const csv = [
      'gene,"pathway, note",log2FC,FDR',
      'TP53,"p53, ""guardian""",2.45,1.2e-6',
      'EGFR,"RTK signaling",-1.8E+0,NA',
      'ACTB,"housekeeping",0.05,0.89',
      'MYC,"oncogene","",N/A',
    ].join("\r\n");

    const table = parseTabularData(csv);
    expect(table.format).toBe("csv");
    expect(table.headers).toEqual(["gene", "pathway, note", "log2FC", "FDR"]);
    expect(table.rowCount).toBe(4);
    expect(table.rows[0]["pathway, note"]).toBe('p53, "guardian"');
    expect(table.rows[0].FDR).toBeCloseTo(1.2e-6, 12);
    expect(table.rows[1].log2FC).toBeCloseTo(-1.8, 6);
    expect(table.rows[1].FDR).toBeNull();
    expect(table.rows[3].log2FC).toBeNull();
    expect(table.rows[3].FDR).toBeNull();
    expect(table.columns[2].kind).toBe("numeric");
    expect(table.columns[3].kind).toBe("numeric");
    expect(table.columns[2].missingCount).toBe(1);
    expect(table.columns[3].missingCount).toBe(2);
  });

  it("keeps heatmap columns aligned when the TSV row label header is blank", () => {
    const tsv = "\uFEFF\tControl\tTreated\r\nA\t1\t2\r\nB\t3\t4\r\n";
    for (const format of ["auto", "tsv"] as const) {
      const table = parseTabularData(tsv, { format });
      expect(table.headers).toEqual(["col_1", "Control", "Treated"]);
      expect(table.rows[0]).toMatchObject({ col_1: "A", Control: 1, Treated: 2 });
      expect(table.columns[2].numericValues).toEqual([2, 4]);
      const plot = buildEditablePlotNodes(table, "heatmap", [0, 0], [60, 40]);
      const cells = plot.nodes.filter((n) => n.type === "shape" && n.name.startsWith("Cell "));
      expect(cells).toHaveLength(4);
      expect(cells.some((n) => n.name.includes("B×Treated"))).toBe(true);
    }
  });

  it("counts a leading tab when detecting TSV and still trims whitespace before quotes", () => {
    expect(parseTabularData("\tSignal, mean\nA\t1\n").headers).toEqual(["col_1", "Signal, mean"]);
    expect(parseTabularData('  "Region"\tValue\nA\t1').headers).toEqual(["Region", "Value"]);
  });

  it("parses TSV and JSON datasets", () => {
    const tsv = "Condition\tReplicate\tSignal\nCtrl\tA\t10.2\nCtrl\tB\t11.4\nDrug\tA\t25.8\nDrug\tB\t24.1\n";
    const t = parseTabularData(tsv);
    expect(t.format).toBe("tsv");
    expect(t.rowCount).toBe(4);
    expect(t.columns[2].kind).toBe("numeric");

    const json = JSON.stringify([
      { sample: "S1", expression: 3.2e1 },
      { sample: "S2", expression: null },
      { sample: "S3", expression: 4.8e1 },
    ]);
    const jt = parseTabularData(json);
    expect(jt.format).toBe("json");
    expect(jt.rowCount).toBe(3);
    expect(jt.columns[1].numericValues).toEqual([32, null, 48]);
  });

  it("generates bar_sd with bars, SD error bars, overlaid points, and zero NaN coordinates", () => {
    const csv = [
      "Condition,Treatment,Intensity",
      "WT,Vehicle,12.1",
      "WT,Vehicle,14.3",
      "WT,Vehicle,13.2",
      "WT,Drug,28.5",
      "WT,Drug,31.2",
      "WT,Drug,29.8",
      "KO,Vehicle,11.0",
      "KO,Vehicle,10.4",
      "KO,Drug,15.6",
      "KO,Drug,17.2",
    ].join("\n");

    const table = parseTabularData(csv);
    const plot = buildEditablePlotNodes(table, "bar_sd", [10, 15], [85, 58], { title: "Fluorescence Assay", badgeText: "Data" });
    expect(plot.warnings).toEqual([]);
    expect(plot.nodes.length).toBeGreaterThan(20);
    expect(plot.group.children.length).toBe(plot.nodes.length - 1);

    const bars = plot.nodes.filter((n) => n.type === "shape" && n.kind === "rect" && n.name.startsWith("Bar "));
    const sdStems = plot.nodes.filter((n) => n.type === "vector_path" && n.name.startsWith("SD Stem"));
    const dots = plot.nodes.filter((n) => n.type === "shape" && n.kind === "ellipse" && n.name.startsWith("Point "));
    expect(bars.length).toBe(4);
    expect(sdStems.length).toBe(4);
    expect(dots.length).toBe(10);

    for (const node of plot.nodes) assertNoNaN(node, node.id);
  });

  it("generates scatter_volcano in auto-detected Volcano mode with hit colors & thresholds and zero NaN", () => {
    const tsv = [
      "gene\tlog2FC\tFDR",
      "TP53\t2.8\t1e-8",
      "BRCA1\t-2.4\t4.5e-6",
      "EGFR\t1.9\t0.002",
      "ACTB\t0.15\t0.75",
      "GAPDH\t-0.3\t0.42",
      "ZERO_P\t3.5\t0",
      "MISSING\tNA\t0.01",
    ].join("\n");

    const table = parseTabularData(tsv);
    const plot = buildEditablePlotNodes(table, "scatter_volcano", [5, 5], [90, 62], { badgeText: "Synthetic" });
    expect(plot.warnings).toEqual([]);
    expect(plot.summary).toContain("volcano mode");
    expect(plot.summary).toContain("4 significant hits");

    const thresholds = plot.nodes.filter(
      (n): n is VectorPathNodeSpec => n.type === "vector_path" && (n.name.includes("Threshold") && Boolean(n.dash?.length)),
    );
    expect(thresholds.length).toBe(3); // 1 horizontal FDR + 2 vertical ±FC

    const dots = plot.nodes.filter((n) => n.type === "shape" && n.kind === "ellipse");
    expect(dots.length).toBe(6); // 7 rows minus 1 missing log2FC
    const fills = dots.map((d) => (d.type === "shape" ? d.fill : null));
    expect(fills).toContain("#D55E00"); // Enriched
    expect(fills).toContain("#0072B2"); // Depleted
    expect(fills).toContain("#94A3B8"); // NS

    const hitLabels = plot.nodes.filter((n) => n.type === "text" && n.name.startsWith("Hit Label "));
    expect(hitLabels.length).toBeGreaterThanOrEqual(3);

    for (const node of plot.nodes) assertNoNaN(node, node.id);
  });

  it("generates line_dose curves with replicate error bars & legend and zero NaN", () => {
    const csv = [
      "Dose_uM,Series,Viability",
      "0.01,Compound A,98",
      "0.01,Compound A,101",
      "0.1,Compound A,84",
      "0.1,Compound A,88",
      "1,Compound A,42",
      "1,Compound A,47",
      "10,Compound A,12",
      "10,Compound A,15",
      "0.01,Compound B,99",
      "0.1,Compound B,95",
      "1,Compound B,78",
      "10,Compound B,51",
    ].join("\n");

    const table = parseTabularData(csv);
    const plot = buildEditablePlotNodes(table, "line_dose", [0, 0], [88, 56]);
    expect(plot.warnings).toEqual([]);
    const curves = plot.nodes.filter((n): n is VectorPathNodeSpec => n.type === "vector_path" && n.name.startsWith("Curve "));
    expect(curves.length).toBe(2);
    expect(curves[0].anchors.length).toBe(4);
    const errBars = plot.nodes.filter((n) => n.type === "vector_path" && n.name.startsWith("Err "));
    expect(errBars.length).toBeGreaterThan(0);

    for (const node of plot.nodes) assertNoNaN(node, node.id);
  });

  it("generates heatmap with Viridis & Terracotta-Slate palettes, colorbar, and zero NaN even with missing/flat cells", () => {
    const csv = [
      "Gene,Ctrl_1,Ctrl_2,Drug_1,Drug_2",
      "IFNG,-1.2,-0.8,2.1,2.5",
      "STAT1,-0.9,-1.0,1.8,NA",
      "MYC,1.5,1.4,-1.3,-1.7",
    ].join("\n");

    const table = parseTabularData(csv);
    const hmViridis = buildEditablePlotNodes(table, "heatmap", [12, 8], [80, 52], { heatmapPalette: "viridis" });
    const hmTerra = buildEditablePlotNodes(table, "heatmap", [12, 8], [80, 52], { heatmapPalette: "terracotta-slate" });

    const cells = hmViridis.nodes.filter((n) => n.type === "shape" && n.kind === "rect" && n.name.startsWith("Cell "));
    expect(cells.length).toBe(12); // 3 rows × 4 cols
    const missingCell = cells.find((c) => c.name.includes("STAT1×Drug_2"));
    expect(missingCell?.type === "shape" && missingCell.fill).toBe("#E2E8F0");
    expect(hmTerra.summary).toContain("terracotta-slate");

    // Constant-value matrix must still produce zero NaN
    const flatTable = parseTabularData("Row,A,B\nR1,5,5\nR2,5,5");
    const hmFlat = buildEditablePlotNodes(flatTable, "heatmap", [0, 0], [60, 40]);

    for (const node of [...hmViridis.nodes, ...hmTerra.nodes, ...hmFlat.nodes] as ImportedSceneNode[]) {
      assertNoNaN(node, node.id);
    }
  });
});

// ---- 3. Pure-TS TIFF Decoder Tests ----

describe("decodeTiff & decodeTiffToPngDataUrl", () => {
  it("decodes uncompressed 8-bit RGB TIFF with exact pixels, 300 DPI metadata, and valid PNG output", () => {
    // 2x2 RGB: red, green, blue, warm white
    const rgb = new Uint8Array([
      220, 40, 30,
      30, 180, 90,
      20, 100, 210,
      248, 246, 241,
    ]);
    const tiff = buildTestTiff({
      width: 2,
      height: 2,
      samplesPerPixel: 3,
      bitsPerSample: 8,
      photometric: 2,
      xDpi: 300,
      yDpi: 300,
      pixelBytes: rgb,
    });

    const decoded = decodeTiffToPngDataUrl(tiff);
    expect(decoded.width).toBe(2);
    expect(decoded.height).toBe(2);
    expect(decoded.xDpi).toBe(300);
    expect(decoded.yDpi).toBe(300);
    expect(decoded.physicalWidthMm).toBeCloseTo((2 / 300) * 25.4, 3);
    expect(Array.from(decoded.rgba.slice(0, 4))).toEqual([220, 40, 30, 255]);
    expect(Array.from(decoded.rgba.slice(4, 8))).toEqual([30, 180, 90, 255]);
    expect(Array.from(decoded.rgba.slice(8, 12))).toEqual([20, 100, 210, 255]);
    expect(Array.from(decoded.rgba.slice(12, 16))).toEqual([248, 246, 241, 255]);

    // Valid PNG signature & base64 data URL
    expect(Array.from(decoded.pngBytes.slice(0, 8))).toEqual([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
    expect(decoded.dataUrl.startsWith("data:image/png;base64,")).toBe(true);
  });

  it("decodes uncompressed 8-bit & 16-bit Grayscale microscopy/Western blot TIFFs (BlackIsZero & WhiteIsZero)", () => {
    // 8-bit BlackIsZero
    const gray8 = new Uint8Array([0, 64, 192, 255]);
    const tiff8 = buildTestTiff({
      width: 2,
      height: 2,
      samplesPerPixel: 1,
      bitsPerSample: 8,
      photometric: 1,
      xDpi: 600,
      yDpi: 600,
      pixelBytes: gray8,
    });
    const d8 = decodeTiff(tiff8);
    expect(d8.xDpi).toBe(600);
    expect(Array.from(d8.rgba)).toEqual([
      0, 0, 0, 255,
      64, 64, 64, 255,
      192, 192, 192, 255,
      255, 255, 255, 255,
    ]);

    // 16-bit Big-Endian WhiteIsZero
    const gray16 = new Uint8Array(4 * 2);
    const gv = new DataView(gray16.buffer);
    gv.setUint16(0, 0x0000, false); // inverted -> 255
    gv.setUint16(2, 0x8000, false); // 128 -> inverted 127
    gv.setUint16(4, 0xc000, false); // 192 -> inverted 63
    gv.setUint16(6, 0xffff, false); // 255 -> inverted 0
    const tiff16 = buildTestTiff({
      width: 2,
      height: 2,
      samplesPerPixel: 1,
      bitsPerSample: 16,
      photometric: 0,
      littleEndian: false,
      pixelBytes: gray16,
    });
    const d16 = decodeTiff(tiff16);
    expect(d16.bitsPerSample).toBe(16);
    expect(Array.from(d16.rgba)).toEqual([
      255, 255, 255, 255,
      127, 127, 127, 255,
      63, 63, 63, 255,
      0, 0, 0, 255,
    ]);
  });

  it("decodes PackBits and LZW + Horizontal Predictor compressed TIFFs", () => {
    const pixels = new Uint8Array(4 * 4 * 3);
    for (let i = 0; i < 16; i++) {
      pixels[i * 3] = (i * 17) & 0xff;
      pixels[i * 3 + 1] = 120;
      pixels[i * 3 + 2] = (255 - i * 11) & 0xff;
    }

    const packBitsTiff = buildTestTiff({
      width: 4,
      height: 4,
      samplesPerPixel: 3,
      bitsPerSample: 8,
      photometric: 2,
      compression: 32773,
      pixelBytes: pixels,
    });
    const dPb = decodeTiff(packBitsTiff);
    expect(dPb.compression).toBe(32773);
    for (let i = 0; i < 16; i++) {
      expect(dPb.rgba[i * 4]).toBe(pixels[i * 3]);
      expect(dPb.rgba[i * 4 + 1]).toBe(pixels[i * 3 + 1]);
      expect(dPb.rgba[i * 4 + 2]).toBe(pixels[i * 3 + 2]);
    }

    const lzwTiff = buildTestTiff({
      width: 4,
      height: 4,
      samplesPerPixel: 3,
      bitsPerSample: 8,
      photometric: 2,
      compression: 5,
      predictor: 2,
      pixelBytes: pixels,
    });
    const dLzw = decodeTiff(lzwTiff);
    expect(dLzw.compression).toBe(5);
    for (let i = 0; i < 16; i++) {
      expect(dLzw.rgba[i * 4]).toBe(pixels[i * 3]);
      expect(dLzw.rgba[i * 4 + 1]).toBe(pixels[i * 3 + 1]);
      expect(dLzw.rgba[i * 4 + 2]).toBe(pixels[i * 3 + 2]);
    }
  });
});

// ---- 4. EPS Export & Import Round-Trip Tests ----

describe("buildEpsFromSvg <-> parseEpsToNodes round-trip", () => {
  it("round-trips SVG shapes and cubic paths through RGB and CMYK EPS with exact mm geometry", () => {
    const svg = [
      `<svg xmlns="http://www.w3.org/2000/svg" width="80mm" height="50mm" viewBox="0 0 80 50">`,
      `  <rect x="10" y="10" width="25" height="15" fill="#0072B2" stroke="#111827" stroke-width="0.5"/>`,
      `  <path d="M 45 12 C 52 5 64 25 70 14" fill="none" stroke="#D55E00" stroke-width="0.7" stroke-dasharray="2 1"/>`,
      `</svg>`,
    ].join("\n");

    const epsRgb = buildEpsFromSvg(svg, 80, 50, { colorSpace: "rgb", title: "RoundTrip Test" });
    expect(epsRgb.startsWith("%!PS-Adobe-3.0 EPSF-3.0")).toBe(true);
    expect(epsRgb).toContain("%%HiResBoundingBox: 0.0000 0.0000 226.7717 141.7323");
    expect(epsRgb).toContain("setrgbcolor");
    expect(epsRgb).toContain("%%EOF");

    const parsedRgb = parseEpsToNodes(epsRgb);
    expect(parsedRgb.widthMm).toBeCloseTo(80, 2);
    expect(parsedRgb.heightMm).toBeCloseTo(50, 2);
    // Filled + stroked rect merges back into 1 node, plus 1 cubic path = 2 nodes
    expect(parsedRgb.nodes.length).toBe(2);

    const rectNode = parsedRgb.nodes[0];
    expect(rectNode.closed).toBe(true);
    expect(rectNode.fill).toBe("#0072B2");
    expect(rectNode.stroke).toBe("#111827");
    expect(rectNode.originMm[0]).toBeCloseTo(10, 1);
    expect(rectNode.originMm[1]).toBeCloseTo(10, 1);

    const curveNode = parsedRgb.nodes[1];
    expect(curveNode.closed).toBe(false);
    expect(curveNode.fill).toBeNull();
    expect(curveNode.stroke).toBe("#D55E00");
    expect(curveNode.anchors[0].outX).toBeDefined();
    expect(curveNode.anchors[1].inX).toBeDefined();
    expect(curveNode.dash && curveNode.dash.length).toBe(2);

    // CMYK round-trip
    const epsCmyk = buildEpsFromSvg(svg, 80, 50, { colorSpace: "cmyk" });
    expect(epsCmyk).toContain("setcmykcolor");
    const parsedCmyk = parseEpsToNodes(epsCmyk);
    expect(parsedCmyk.nodes.length).toBe(2);
    expect(parsedCmyk.nodes[0].fill).toBe("#0072B2");
    expect(parsedCmyk.nodes[1].stroke).toBe("#D55E00");

    for (const n of [...parsedRgb.nodes, ...parsedCmyk.nodes]) assertNoNaN(n, n.id);
  });

  it("converts RGB to CMYK accurately", () => {
    expect(rgbToCmyk(0, 0, 0)).toEqual([0, 0, 0, 1]);
    expect(rgbToCmyk(1, 1, 1)).toEqual([0, 0, 0, 0]);
    const [c, m, y, k] = rgbToCmyk(0, 1, 1);
    expect(c).toBeCloseTo(1, 4);
    expect(m).toBeCloseTo(0, 4);
    expect(y).toBeCloseTo(0, 4);
    expect(k).toBeCloseTo(0, 4);
  });
});

// ---- 5. PDF Metadata Inspector Tests ----

describe("inspectPdfMetadata", () => {
  it("extracts physical MediaBox mm, page count, and fallback recommendation", () => {
    const fakePdf = [
      "%PDF-1.7",
      "1 0 obj << /Type /Pages /Count 2 >> endobj",
      "2 0 obj << /Type /Page /MediaBox [0 0 252.2835 198.4252] /Resources << /Font << /F1 5 0 R >> /XObject << /Im1 6 0 R >> >> >> endobj",
      "3 0 obj << /Type /Page /MediaBox [0 0 252.2835 198.4252] >> endobj",
      "4 0 obj << /Length 28 >> stream\nBT /F1 8 Tf (Panel A) Tj ET\n10 10 m 80 10 l S\nendstream endobj",
      "5 0 obj << /Type /Font /Subtype /Type0 /FontFile2 7 0 R >> endobj",
      "%%EOF",
    ].join("\n");

    const info = inspectPdfMetadata(fakePdf);
    expect(info.valid).toBe(true);
    expect(info.pdfVersion).toBe("1.7");
    expect(info.pageCount).toBe(2);
    expect(info.widthMm).toBeCloseTo(89, 1);
    expect(info.heightMm).toBeCloseTo(70, 1);
    expect(info.hasTextStreams).toBe(true);
    expect(info.hasVectorStreams).toBe(true);
    expect(info.hasEmbeddedFonts).toBe(true);
    expect(info.hasXObjects).toBe(true);
    expect(info.importRecommendation).toBe("browser-raster-fallback");
    expect(info.fallbackHint).toContain("embedded CID/Type0 fonts");
  });
});

// ---- 6. PPTX, High-DPI JPEG Header, and Snippet / Bundle Export Tests ----

describe("buildPptxBytes, injectJfifDpi, and publishing snippets", () => {
  it("produces a valid OOXML .pptx ZIP containing dual SVG (<a16:svgBlip>) + PNG media & speaker notes", () => {
    const svgText = '<svg xmlns="http://www.w3.org/2000/svg" width="183mm" height="120mm" viewBox="0 0 183 120"><rect width="183" height="120" fill="#FFFFFF"/></svg>';
    const pngBytes = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0, 0, 0, 13]);

    const pptx = buildPptxBytes({
      svgText,
      pngBytes,
      widthMm: 183,
      heightMm: 120,
      title: "Figure 1: CRISPR Screen Overview",
      creditsText: "Icons: BioIcons (CC-BY 4.0); Plot: FigSmith",
    });

    // ZIP local header magic PK\x03\x04
    expect(Array.from(pptx.slice(0, 4))).toEqual([0x50, 0x4b, 0x03, 0x04]);

    const entries = readZipEntries(pptx);
    const dec = new TextDecoder();

    expect(entries.has("[Content_Types].xml")).toBe(true);
    expect(entries.has("ppt/presentation.xml")).toBe(true);
    expect(entries.has("ppt/slides/slide1.xml")).toBe(true);
    expect(entries.has("ppt/slides/_rels/slide1.xml.rels")).toBe(true);
    expect(entries.has("ppt/notesSlides/notesSlide1.xml")).toBe(true);
    expect(entries.has("ppt/media/image1.svg")).toBe(true);
    expect(entries.has("ppt/media/image1.png")).toBe(true);

    const contentTypes = dec.decode(entries.get("[Content_Types].xml")!);
    expect(contentTypes).toContain('Extension="svg" ContentType="image/svg+xml"');
    expect(contentTypes).toContain('Extension="png" ContentType="image/png"');

    const slideXml = dec.decode(entries.get("ppt/slides/slide1.xml")!);
    expect(slideXml).toContain("<a16:svgBlip");
    expect(slideXml).toContain('r:embed="rId2"');
    expect(slideXml).toContain('r:embed="rId3"');
    expect(slideXml).toContain("Figure 1: CRISPR Screen Overview");

    const notesXml = dec.decode(entries.get("ppt/notesSlides/notesSlide1.xml")!);
    expect(notesXml).toContain("BioIcons (CC-BY 4.0)");

    expect(dec.decode(entries.get("ppt/media/image1.svg")!)).toBe(svgText);
    expect(Array.from(entries.get("ppt/media/image1.png")!)).toEqual(Array.from(pngBytes));
  });

  it("injects and reads 300/600 DPI JFIF APP0 headers in JPEG bytes", () => {
    // Minimal synthetic JPEG (SOI + EOI)
    const minimalJpeg = new Uint8Array([0xff, 0xd8, 0xff, 0xd9]);
    const jpeg300 = injectJfifDpi(minimalJpeg, 300);
    expect(readJfifDpi(jpeg300)).toEqual({ xDpi: 300, yDpi: 300, units: 1 });

    // Updating an existing JFIF header in-place to 600 DPI
    const jpeg600 = injectJfifDpi(jpeg300, 600);
    expect(jpeg600.length).toBe(jpeg300.length);
    expect(readJfifDpi(jpeg600)).toEqual({ xDpi: 600, yDpi: 600, units: 1 });
  });

  it("generates LaTeX, Markdown, BibTeX, and complete Slides Bundle ZIP", () => {
    const tex = buildLatexSnippet({
      fileName: "fig1.eps",
      widthMm: 183,
      caption: "Cell viability & IC50 curves (50% threshold).",
      journalPreset: "nature-2col",
    });
    expect(tex).toContain("\\begin{figure*}[t]");
    expect(tex).toContain("\\includegraphics[width=183mm]{fig1.eps}");
    expect(tex).toContain("viability \\& IC50 curves (50\\% threshold)");

    const md = buildMarkdownSnippet({
      fileName: "fig1.svg",
      title: "Figure 1",
      caption: "Signaling overview.",
      widthMm: 89,
    });
    expect(md).toContain("![Figure 1](fig1.svg){width=89mm}");

    const bib = buildAttributionBibtex({
      title: "Figure 1",
      year: 2026,
      credits: [
        { id: "cc0-cell", title: "Cell", author: "Anon", source: "BioIcons", source_url: "", spdx: "CC0-1.0", zero_attribution_eligible: true },
        { id: "ribosome-1", title: "80S Ribosome", author: "Servier", source: "SMART", source_url: "https://smart.servier.com", spdx: "CC-BY-4.0", zero_attribution_eligible: false },
      ],
    });
    expect(bib).toContain("@software{figsmith_2026,");
    expect(bib).toContain("@misc{asset_ribosome_1,");
    expect(bib).not.toContain("cc0_cell");

    const bundle = buildSlidesBundleZip({
      title: "Figure 1 Overview",
      svgText: '<svg xmlns="http://www.w3.org/2000/svg" width="89mm" height="60mm" viewBox="0 0 89 60"><rect width="89" height="60" fill="#FFFFFF"/></svg>',
      pngBytes: new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
      widthMm: 89,
      heightMm: 60,
      journalPreset: "nature-1col",
    });
    const entries = readZipEntries(bundle);
    expect(entries.has("figure-1-overview.pptx")).toBe(true);
    expect(entries.has("figure-1-overview.eps")).toBe(true);
    expect(entries.has("figure-1-overview.svg")).toBe(true);
    expect(entries.has("figure-1-overview.png")).toBe(true);
    expect(entries.has("figure-1-overview.tex")).toBe(true);
    expect(entries.has("references.bib")).toBe(true);
    expect(entries.has("ATTRIBUTION.md")).toBe(true);
  });
});

// ---- 7. Security & DoS Regressions ----

describe("Security & DoS regressions (universalImport & universalExport)", () => {
  /** Build a minimal TIFF header with arbitrary raw tag values (for malicious header tests). */
  function buildMalformedTiff(tags: Array<{ tag: number; type: number; count: number; val: number }>): Uint8Array {
    const sorted = [...tags].sort((a, b) => a.tag - b.tag);
    const buf = new Uint8Array(8 + 2 + sorted.length * 12 + 4 + 16);
    const v = new DataView(buf.buffer);
    buf[0] = 0x49;
    buf[1] = 0x49;
    v.setUint16(2, 42, true);
    v.setUint32(4, 8, true);
    v.setUint16(8, sorted.length, true);
    let pos = 10;
    for (const t of sorted) {
      v.setUint16(pos, t.tag, true);
      v.setUint16(pos + 2, t.type, true);
      v.setUint32(pos + 4, t.count, true);
      if (t.type === 3 && t.count === 1) v.setUint16(pos + 8, t.val, true);
      else v.setUint32(pos + 8, t.val, true);
      pos += 12;
    }
    v.setUint32(pos, 0, true);
    return buf;
  }

  it("CRIT #3: rejects giant TIFF dimensions, pixel-budget overflow, invalid SamplesPerPixel, rowsPerStrip=0, and huge tag count", () => {
    const giantDim = buildMalformedTiff([
      { tag: 256, type: 4, count: 1, val: 100_000 },
      { tag: 257, type: 4, count: 1, val: 100_000 },
      { tag: 273, type: 4, count: 1, val: 64 },
    ]);
    expect(() => decodeTiff(giantDim)).toThrow(/Invalid TIFF dimensions/i);

    const giantPixels = buildMalformedTiff([
      { tag: 256, type: 4, count: 1, val: 10_000 },
      { tag: 257, type: 4, count: 1, val: 10_000 }, // 100M > 64M cap
      { tag: 273, type: 4, count: 1, val: 64 },
    ]);
    expect(() => decodeTiff(giantPixels)).toThrow(/pixel count/i);

    const badSamples = buildMalformedTiff([
      { tag: 256, type: 4, count: 1, val: 4 },
      { tag: 257, type: 4, count: 1, val: 4 },
      { tag: 273, type: 4, count: 1, val: 64 },
      { tag: 277, type: 3, count: 1, val: 65_535 },
    ]);
    expect(() => decodeTiff(badSamples)).toThrow(/SamplesPerPixel/i);

    const zeroRowsPerStrip = buildMalformedTiff([
      { tag: 256, type: 4, count: 1, val: 4 },
      { tag: 257, type: 4, count: 1, val: 4 },
      { tag: 273, type: 4, count: 1, val: 64 },
      { tag: 278, type: 4, count: 1, val: 0 },
    ]);
    expect(() => decodeTiff(zeroRowsPerStrip)).toThrow(/RowsPerStrip/i);

    const hugeTagCount = buildMalformedTiff([
      { tag: 256, type: 4, count: 1, val: 4 },
      { tag: 257, type: 4, count: 1, val: 4 },
      { tag: 270, type: 2, count: 5_000_000, val: 0 }, // ImageDescription with absurd count
    ]);
    expect(() => decodeTiff(hugeTagCount)).toThrow(/safety cap/i);
  });

  it("HIGH #3: rejects corrupt TIFF LZW streams (invalid code after CLEAR_CODE and out-of-range code > nextCode)", () => {
    // Pack two 9-bit MSB-first codes: CLEAR(256) then 258 (>=256 invalid first code)
    // 256 = 0b100000000, 258 = 0b100000010 -> 18 bits: 10000000 01000000 10000000 -> 0x80, 0x40, 0x80
    const packCodes9 = (codes: number[]): Uint8Array => {
      const out: number[] = [];
      let buf = 0;
      let bits = 0;
      for (const c of codes) {
        buf = (buf << 9) | (c & 0x1ff);
        bits += 9;
        while (bits >= 8) {
          bits -= 8;
          out.push((buf >>> bits) & 0xff);
          buf &= (1 << bits) - 1;
        }
      }
      if (bits > 0) out.push((buf << (8 - bits)) & 0xff);
      return new Uint8Array(out);
    };

    const buildRawLzwTiff = (lzwBytes: Uint8Array): Uint8Array => {
      const base = buildTestTiff({
        width: 2,
        height: 2,
        samplesPerPixel: 1,
        bitsPerSample: 8,
        photometric: 1,
        compression: 1,
        pixelBytes: new Uint8Array(lzwBytes.length),
      });
      // Patch compression tag (259) to 5 and overwrite strip bytes with raw LZW bytes
      const v = new DataView(base.buffer);
      const count = v.getUint16(8, true);
      let stripOff = 0;
      for (let i = 0; i < count; i++) {
        const pos = 10 + i * 12;
        const tag = v.getUint16(pos, true);
        if (tag === 259) v.setUint16(pos + 8, 5, true);
        if (tag === 273) stripOff = v.getUint32(pos + 8, true);
      }
      base.set(lzwBytes, stripOff);
      return base;
    };

    const badFirst = buildRawLzwTiff(packCodes9([256, 256, 258, 257]));
    expect(() => decodeTiff(badFirst)).toThrow(/Corrupt TIFF LZW/i);

    const outOfRange = buildRawLzwTiff(packCodes9([256, 65, 400, 257]));
    expect(() => decodeTiff(outOfRange)).toThrow(/out-of-range code/i);
  });

  it("CRIT #4: EPS huge arc angles (1e15 0 arc / 0 1e9 arc) and deep gsave nesting do not hang or OOM", () => {
    const hostileEps = [
      "%!PS-Adobe-3.0 EPSF-3.0",
      "%%BoundingBox: 0 0 200 200",
      "newpath 50 50 20 1e15 0 arc stroke",
      "newpath 50 50 20 0 1e9 arc stroke",
      "newpath 50 50 20 -1e15 0 arcn stroke",
      "gsave ".repeat(300),
      "newpath 0 0 moveto 10 10 lineto stroke",
      "grestore ".repeat(300),
      "%%EOF",
    ].join("\n");

    const t0 = performance.now();
    const res = parseEpsToNodes(hostileEps);
    expect(performance.now() - t0).toBeLessThan(500);
    expect(res.nodes.length).toBe(4);
    for (const n of res.nodes) {
      expect(n.anchors.length).toBeLessThanOrEqual(5);
      assertNoNaN(n, n.id);
    }
    expect(res.warnings.some((w) => /stack cap/i.test(w))).toBe(true);
  });

  it("HIGH #4: CSV/JSON tabular parser blocks __proto__/constructor pollution and safely handles large scatter plots", () => {
    const csv = "__proto__,constructor,prototype,val\npolluted,bad,bad2,42\n";
    const tCsv = parseTabularData(csv);
    expect(tCsv.headers).toEqual(["col___proto__", "col_constructor", "col_prototype", "val"]);
    expect(Object.getPrototypeOf(tCsv.rows[0])).toBeNull();
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();

    const json = '[{"__proto__":{"polluted":true},"constructor":"bad","val":7}]';
    const tJson = parseTabularData(json);
    expect(Object.getPrototypeOf(tJson.rows[0])).toBeNull();
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();

    // 10,000 rows would risk stack overflow with Math.min(...arr) spreads & emit 10k DOM nodes without cap
    const bigLines = ["x,y"];
    for (let i = 0; i < 10_000; i++) bigLines.push(`${i},${(i * 17) % 100}`);
    const bigTable = parseTabularData(bigLines.join("\n"));
    const plot = buildEditablePlotNodes(bigTable, "scatter_volcano", [0, 0], [90, 60]);
    expect(plot.warnings.some((w) => /Downsampled/i.test(w))).toBe(true);
    const dots = plot.nodes.filter((n) => n.type === "shape" && n.kind === "ellipse");
    expect(dots.length).toBeLessThanOrEqual(5_000);
  });

  it("CRIT #5: EPS exporter blocks PostScript DSC newline injection and enforces Clean7Bit string escaping", () => {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="80mm" height="50mm" viewBox="0 0 80 50">
      <text x="10" y="20">Label\n(break)\r\u00E9</text>
    </svg>`;
    const eps = buildEpsFromSvg(svg, 80, 50, {
      creator: "FigSmith\n(evil) = showpage",
      title: "Fig1\r\n/pwn { quit } def\u2603",
    });

    const lines = eps.split("\n");
    const creatorLine = lines.find((l) => l.startsWith("%%Creator:"));
    const titleLine = lines.find((l) => l.startsWith("%%Title:"));
    expect(creatorLine).toBeDefined();
    expect(titleLine).toBeDefined();
    // Injected PostScript operators must NOT appear on their own lines
    expect(lines.some((l) => l.trim().startsWith("(evil)"))).toBe(false);
    expect(lines.some((l) => l.trim().startsWith("/pwn"))).toBe(false);
    // Clean7Bit: zero non-ASCII characters anywhere in the EPS output
    expect(/[^\x09\x0a\x20-\x7e]/.test(eps)).toBe(false);
    // Octal-escaped control & UTF-8 bytes in PostScript string literal
    expect(eps).toContain("\\012\\(break\\)\\015\\303\\251");
  });

  it("HIGH #8: LaTeX and BibTeX exporters block path traversal, brace/command injection, and comment newline breakouts", () => {
    const tex = buildLatexSnippet({
      fileName: "../../evil}{\\write18{id}}.eps",
      widthMm: 1e300,
      caption: "Safe caption",
      label: "fig:ok}\\input{/etc/passwd",
      journalPreset: "nature-1col\n\\write18{pwn}" as unknown as "nature-1col",
    });
    expect(tex).not.toContain("..");
    expect(tex).not.toContain("\\write18");
    expect(tex).not.toContain("\\input{");
    // Ensure comment line did not break into a new LaTeX command line
    const texLines = tex.split("\n");
    expect(texLines[0].startsWith("% Generated by FigSmith")).toBe(true);
    expect(texLines[1]).toBe("\\begin{figure}[t]");
    expect(texLines[3].trim()).toMatch(/^\\includegraphics\[width=[^\]]+\]\{[A-Za-z0-9._/-]+\}$/);
    expect(texLines[5].trim()).toMatch(/^\\label\{[A-Za-z0-9._:/-]+\}$/);

    const bib = buildAttributionBibtex({
      title: "Fig}\n@misc{injected",
      year: 2026,
      credits: [
        {
          id: "c1",
          title: "Icon",
          author: "Auth%1",
          source: "Src",
          source_url: "https://example.org/a}\n@misc{pwn%comment",
          spdx: "CC-BY-4.0}\n%bad" as unknown as "CC-BY-4.0",
          zero_attribution_eligible: false,
        },
      ],
    });
    expect(bib).not.toContain("\n@misc{injected");
    expect(bib).not.toContain("\n@misc{pwn");
    expect(bib).toContain("\\}");
    expect(bib).toContain("\\%");
  });

  it("MED #1 & LOW #1: strips XML 1.0 control chars, sanitizes PPTX-embedded SVG, and clamps extreme artboard dimensions", () => {
    const hostileSvg = `<svg xmlns="http://www.w3.org/2000/svg" width="80mm" height="50mm" viewBox="0 0 80 50">\x00<script>alert(1)</script><animate attributeName="x"/><rect onclick="evil()" href="javascript:alert(1)" width="10" height="10" fill="#DE7454"/></svg>`;
    const pptx = buildPptxBytes({
      svgText: hostileSvg,
      pngBytes: new Uint8Array([0x89, 0x50, 0x4e, 0x47]),
      widthMm: 1e300,
      heightMm: 1e300,
      title: "Fig\x00\x0B\x1FTitle",
    });
    const entries = readZipEntries(pptx);
    const dec = new TextDecoder();
    const coreXml = dec.decode(entries.get("docProps/core.xml")!);
    expect(/[\x00-\x08\x0B\x0C\x0E-\x1F]/.test(coreXml)).toBe(false);
    expect(coreXml).toContain("FigTitle");

    const embeddedSvg = dec.decode(entries.get("ppt/media/image1.svg")!);
    expect(embeddedSvg).not.toMatch(/<script/i);
    expect(embeddedSvg).not.toMatch(/<animate/i);
    expect(embeddedSvg).not.toMatch(/onclick/i);
    expect(embeddedSvg).not.toMatch(/javascript:/i);
    expect(/[\x00-\x08\x0B\x0C\x0E-\x1F]/.test(embeddedSvg)).toBe(false);

    const eps = buildEpsFromSvg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>', 1e300, 1e300);
    const hires = /%%HiResBoundingBox: [^\n]+/.exec(eps)?.[0] ?? "";
    expect(hires.length).toBeLessThan(80);
  });
});
