import { describe, expect, it } from "vitest";
import { runReviewer } from "../audit/reviewer";
import { sanitizeExternalSvg } from "../catalog/importSvg";
import { buildDisplayList } from "../render/displayList";
import { exportSvg } from "../render/exportFigure";
import { JOURNAL_SPECS } from "../scene/registry";
import type { GroupNode, Preset, Target } from "../scene/types";
import { validateDoc } from "../scene/validate";
import * as A from "../state/actions";
import { docStore, studio } from "../state/studio";
import { generateJournalPlate, PLATE_LAYOUTS } from "../templates/plateGenerator";

const SVG_TARGET: Target = { format: "svg", dpi: null };
const ctx = { hasMedia: () => true };

describe("Two-way Illustrator / Artcraft / Inkscape SVG interop (#79)", () => {
  it("sanitizes incoming external SVGs (strips script, on*, foreignObject, DTD, remote hrefs) and preserves viewBox", () => {
    const hostile = `<?xml version="1.0"?>
      <!DOCTYPE svg [ <!ENTITY xxe SYSTEM "file:///etc/passwd"> ]>
      <svg xmlns="http://www.w3.org/2000/svg" width="40mm" height="20mm" viewBox="0 0 200 100" onload="alert(1)">
        <script>alert("xss")</script>
        <foreignObject width="50" height="50"><body xmlns="http://www.w3.org/1999/xhtml"><img src=x onerror=alert(1)/></body></foreignObject>
        <a href="javascript:alert(1)"><path d="M10 10 L190 90" stroke="#2563EB" onclick="evil()"/></a>
        <image href="https://evil.example/track.png" width="10" height="10"/>
      </svg>`;
    const parsed = sanitizeExternalSvg(hostile, "illustrator-artwork.svg");
    expect(parsed.title).toBe("illustrator-artwork");
    expect(parsed.viewBox).toEqual([200, 100]);
    expect(parsed.defaultWidthMm).toBe(40);
    expect(parsed.sanitizedSvg).not.toMatch(/<script/i);
    expect(parsed.sanitizedSvg).not.toMatch(/<foreignObject/i);
    expect(parsed.sanitizedSvg).not.toMatch(/<!DOCTYPE|<!ENTITY/i);
    expect(parsed.sanitizedSvg).not.toMatch(/\bonload=|\bonclick=|\bonerror=/i);
    expect(parsed.sanitizedSvg).not.toMatch(/javascript:/i);
    expect(parsed.sanitizedSvg).not.toMatch(/https:\/\/evil\.example/i);
    expect(parsed.sanitizedSvg).toContain('<path d="M10 10 L190 90"');
  });

  it("rejects empty or script-only SVG payloads cleanly", () => {
    expect(() => sanitizeExternalSvg("")).toThrow();
    expect(() => sanitizeExternalSvg("<svg><script>alert(1)</script></svg>")).toThrow(/no drawable/i);
  });

  it("imports external SVG as original-style IconNode with user provenance and exports named-layer Illustrator/Inkscape SVG", async () => {
    docStore.replace(generateJournalPlate({ preset: "nature-2col", layout: "grid-2x2", populated: false, palette: "editorial" }));
    studio.set({ selection: [] });
    const imported = await A.importExternalSvg(
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50"><script>bad()</script><rect x="2" y="2" width="96" height="46" fill="#0EA5E9"/></svg>`,
      "artcraft-badge.svg",
    );
    expect(imported).not.toBeNull();
    expect(imported!.style).toBe("original");
    const credit = docStore.doc.attribution[imported!.iconId];
    expect(credit).toMatchObject({
      spdx: "CC0-1.0",
      source: "Imported Vector SVG",
      normalization_tier: "PreserveVerbatimSanitized",
      zero_attribution_eligible: true,
    });

    const list = buildDisplayList(docStore.doc, {
      recolor: (t) => ({ primary: t.slots[0], secondary: t.slots[1], accent: t.slots[2], highlight: t.slots[3], slot: t.slots[4], neutral: "#E2E8F0", stroke: t.stroke }),
      mediaFor: () => null,
    });
    const outSvg = await exportSvg(docStore.doc, list);
    expect(outSvg).toContain('xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"');
    expect(outSvg).toContain('data-name="Main" inkscape:groupmode="layer" inkscape:label="Main"');
    expect(outSvg).toContain('data-name="Panel a" inkscape:groupmode="layer" inkscape:label="Panel a"');
    expect(outSvg).not.toContain("<script");
    expect(outSvg).not.toContain("<foreignObject");
    expect(outSvg).not.toContain("<style");
    expect(outSvg).not.toContain("vector-effect");
  });
});

describe("Illustrator ergonomics: Group/Ungroup, Z-Order, Align/Distribute, Shapes (#79)", () => {
  it("supports Shapes (rect/ellipse/line), Group/Ungroup with single undo, Z-order, and Align/Distribute", () => {
    docStore.replace(generateJournalPlate({ preset: "nature-2col", layout: "grid-2x2", populated: false, palette: "editorial" }));
    studio.set({ selection: [] });

    A.addBrush("rect");
    const rId = studio.get().selection[0];
    A.addBrush("ellipse");
    const eId = studio.get().selection[0];
    A.addBrush("line");
    const lId = studio.get().selection[0];
    expect(docStore.doc.nodes[rId]?.type).toBe("shape");
    expect(docStore.doc.nodes[eId]?.type).toBe("shape");
    expect(docStore.doc.nodes[lId]?.type).toBe("shape");

    // Position the 3 shapes horizontally and test Align + Distribute
    const rNode = docStore.doc.nodes[rId] as Extract<typeof docStore.doc.nodes[string], { type: "shape" }>;
    const eNode = docStore.doc.nodes[eId] as Extract<typeof docStore.doc.nodes[string], { type: "shape" }>;
    const lNode = docStore.doc.nodes[lId] as Extract<typeof docStore.doc.nodes[string], { type: "shape" }>;
    A.commit(
      [
        { op: "put", node: { ...rNode, originMm: [10, 20] } },
        { op: "put", node: { ...eNode, originMm: [40, 45] } },
        { op: "put", node: { ...lNode, originMm: [100, 30] } },
      ],
      "Position shapes",
    );

    studio.set({ selection: [rId, eId, lId] });
    expect(A.alignSelection("top")).toBe(true);
    expect((docStore.doc.nodes[eId] as typeof eNode).originMm[1]).toBe(20);
    expect((docStore.doc.nodes[lId] as typeof lNode).originMm[1]).toBe(20);
    expect(A.alignSelection("distribute-h")).toBe(true);

    // Z-order: Send line to back, bring forward
    studio.set({ selection: [lId] });
    expect(A.arrangeSelection("back")).toBe(true);
    expect(docStore.doc.layers[0].roots[0]).toBe(lId);
    expect(A.arrangeSelection("forward")).toBe(true);
    expect(docStore.doc.layers[0].roots[1]).toBe(lId);
    expect(A.arrangeSelection("front")).toBe(true);
    expect(docStore.doc.layers[0].roots.at(-1)).toBe(lId);

    // Group & Ungroup preserving exact world coordinates + single-step undo
    studio.set({ selection: [rId, eId] });
    const beforeRx = (docStore.doc.nodes[rId] as typeof rNode).originMm[0];
    const grp = A.groupSelection();
    expect(grp).not.toBeNull();
    expect((docStore.doc.nodes[grp!.id] as GroupNode).children).toEqual([rId, eId]);

    const released = A.ungroupSelection();
    expect(released).toEqual([rId, eId]);
    expect(docStore.doc.nodes[grp!.id]).toBeUndefined();
    expect((docStore.doc.nodes[rId] as typeof rNode).originMm[0]).toBeCloseTo(beforeRx, 3);

    // Single undo restores the group
    expect(docStore.undo()).toBe(true);
    expect(docStore.doc.nodes[grp!.id]?.type).toBe("group");
  });
});

describe("1-Click Journal Figure Plate Generator & Proportional Reflow (#82)", () => {
  it("generates valid 0E · 0W plates across all 16 mainstream journals and all 8 layouts", () => {
    for (const preset of Object.keys(JOURNAL_SPECS) as Preset[]) {
      const doc = validateDoc(generateJournalPlate({ preset, layout: "hero-left-2", populated: true, palette: "editorial" }));
      expect(doc.artboard.widthMm).toBe(JOURNAL_SPECS[preset].widthMm);
      const rep = runReviewer(doc, 0, SVG_TARGET, ctx);
      expect(rep.errors, `${preset} errors`).toEqual([]);
      expect(rep.warnings, `${preset} warnings`).toEqual([]);
    }
    for (const layout of PLATE_LAYOUTS) {
      const doc = validateDoc(generateJournalPlate({ preset: "cell-2col", layout: layout.id, populated: true, palette: "okabe-ito" }));
      const panels = Object.values(doc.nodes).filter((n) => n.type === "group" && n.panel);
      expect(panels.length).toBe(layout.panelCount);
      const rep = runReviewer(doc, 0, SVG_TARGET, ctx);
      expect(rep.errors, `${layout.id} errors`).toEqual([]);
      expect(rep.warnings, `${layout.id} warnings`).toEqual([]);
    }
  });

  it("proportionally reflows Nature 2-col starter into PLOS PACE (132.1 mm) and Cell 2-col (174 mm) with 0E · 0W in 1 undo step", () => {
    docStore.replace(generateJournalPlate({ preset: "nature-2col", layout: "grid-2x3", populated: true, palette: "editorial" }));
    A.setPreset("plos-pace");
    expect(docStore.doc.artboard.widthMm).toBe(132.1);
    const plosRep = runReviewer(docStore.doc, docStore.rev, SVG_TARGET, ctx);
    expect(plosRep.errors).toEqual([]);
    expect(plosRep.warnings).toEqual([]);
    const plosLetters = Object.values(docStore.doc.nodes)
      .filter((n): n is GroupNode => n.type === "group" && n.panel !== null)
      .map((g) => g.panel!.letter)
      .sort();
    expect(plosLetters).toEqual(["A", "B", "C", "D", "E", "F"]);

    A.setPreset("cell-2col");
    expect(docStore.doc.artboard.widthMm).toBe(174);
    const cellRep = runReviewer(docStore.doc, docStore.rev, SVG_TARGET, ctx);
    expect(cellRep.errors).toEqual([]);
    expect(cellRep.warnings).toEqual([]);

    // Single undo returns to PLOS PACE, second undo returns to Nature 2-col
    expect(docStore.undo()).toBe(true);
    expect(docStore.doc.journalPreset).toBe("plos-pace");
    expect(docStore.undo()).toBe(true);
    expect(docStore.doc.journalPreset).toBe("nature-2col");
    expect(docStore.doc.artboard.widthMm).toBe(183);
  });
});
