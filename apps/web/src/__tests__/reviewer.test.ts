import { describe, expect, it } from "vitest";
import { editsForFix } from "../audit/fixes";
import { ccBy3Banner, creditText, drawerRows, gateLabel } from "../audit/presentation";
import { RULES, runReviewer } from "../audit/reviewer";
import { creditFor, iconById, searchIconsWithTotal } from "../catalog/catalog";
import { emptyDoc, insertEdits, makeConnector, makeDna, makeIcon, makeMembrane, makePlate, makeShape, makeText, plateGrid } from "../scene/factory";
import { DocStore } from "../scene/store";
import type { FigSmithDocV1, Target } from "../scene/types";
import { syntheticWells, TEMPLATES } from "../templates/templates";

const SVG: Target = { format: "svg", dpi: null };
const ctx = { hasMedia: () => true };

function store(doc: FigSmithDocV1) {
  return new DocStore(doc, creditFor);
}

describe("Reviewer #2 live preflight", () => {
  it("always emits all 15 checks in rule order", () => {
    for (const t of TEMPLATES) {
      const r = runReviewer(t.build(), 0, SVG, ctx);
      expect(r.checks.map((c) => c.rule)).toEqual(RULES);
      for (const c of r.checks) expect(c.reason === null).toBe(c.status !== "incomplete");
    }
  });
  it("an empty Nature plate passes geometry and has no fabricated passes", () => {
    const r = runReviewer(emptyDoc("fig1"), 0, SVG, ctx);
    expect(r.errors).toEqual([]);
    expect(r.status).toBe("pass");
    expect(r.score).toBe(100);
  });
  it("flags 4 pt type under Nature (SMALL_TYPE) and the font_floor fix clears it", () => {
    const s = store(emptyDoc("fig1"));
    const t = { ...makeText(s.doc, [10, 20], "tiny label"), fontPt: 4 };
    expect(s.commit(insertEdits(s.doc, t), "add").ok).toBe(true);
    const r = runReviewer(s.doc, s.rev, SVG, ctx);
    const f = r.errors.find((e) => e.code === "SMALL_TYPE")!;
    expect(f.rule).toBe("FIG-001");
    expect(f.nodeIds).toEqual([t.id]);
    expect(f.fix?.id).toBe("fix-001-1");
    expect(r.status).toBe("blocked");
    expect(r.score).toBeNull(); // FIG-002 is incomplete without the native shaper
    expect(r.checks.find((c) => c.rule === "FIG-002")?.status).toBe("incomplete");
    const rows = drawerRows(s.doc, r);
    expect(rows[0]).toMatchObject({ rule: "FIG-001", severity: "error", code: "SMALL_TYPE", observed: "4 pt", threshold: "< 5 pt", fixLabel: "Raise to floor + 1 pt" });
    expect(rows[0].focus?.nodeIds).toEqual([t.id]);
    expect(gateLabel(r)).toBe("Blocked · 1 error");
    expect(s.commit(editsForFix(s.doc, r, f), "fix").ok).toBe(true);
    const r2 = runReviewer(s.doc, s.rev, SVG, ctx);
    expect(r2.errors.filter((e) => e.rule === "FIG-001")).toEqual([]);
    expect(r2.warnings.filter((e) => e.rule === "FIG-001")).toEqual([]);
  });
  it("detects skipped/wrong-case panel letters and resequences row-major", () => {
    const doc = emptyDoc("fig1");
    const s = store(doc);
    const panels = plateGrid(s.doc, 1, 3, 4, 4);
    panels[1] = { ...panels[1], panel: { ...panels[1].panel!, letter: "C" } };
    for (const p of panels) s.commit(insertEdits(s.doc, p), "panel");
    const r = runReviewer(s.doc, s.rev, SVG, ctx);
    const letter = r.errors.find((e) => e.code === "LETTER")!;
    expect(letter.nodeIds).toEqual([panels[1].id]);
    s.commit(editsForFix(s.doc, r, letter), "resequence");
    const letters = panels.map((p) => (s.doc.nodes[p.id] as typeof p).panel!.letter);
    expect(letters).toEqual(["a", "b", "c"]);
  });
  it("width off-preset by >0.5 mm is a FIG-006 WIDTH error", () => {
    const doc = emptyDoc("fig1");
    const r = runReviewer({ ...doc, artboard: { ...doc.artboard, widthMm: 180 } }, 0, SVG, ctx);
    expect(r.errors.map((e) => e.code)).toContain("WIDTH");
  });
  it("PNG on a pixel preset requires 300 DPI (FIG-014 FORMAT)", () => {
    const doc = emptyDoc("ga", "cell-graphical-abstract", 101.6);
    expect(runReviewer(doc, 0, { format: "png", dpi: 600 }, ctx).errors.map((e) => e.code)).toContain("FORMAT");
    expect(runReviewer(doc, 0, { format: "png", dpi: 300 }, ctx).errors.map((e) => e.code)).not.toContain("FORMAT");
  });
  it("text present → FIG-002 incomplete (needs native shaper), score null, never 'pass'", () => {
    const r = runReviewer(TEMPLATES[0].build(), 0, SVG, ctx);
    expect(r.checks.find((c) => c.rule === "FIG-002")).toEqual({ rule: "FIG-002", status: "incomplete", reason: "missing_engine" });
    expect(r.score).toBeNull();
    expect(["incomplete", "blocked"]).toContain(r.status);
  });
});

describe("CC-BY-3.0 attribution banner (R-17)", () => {
  it("shows for hidden and nested placements, counts distinct assets, clears on last removal, undo restores", () => {
    const s = store(emptyDoc("fig1"));
    const servier = iconById("bioicons_servier_servier_antibody_1")!;
    expect(servier.spdx).toBe("CC-BY-3.0");
    const [panel] = plateGrid(s.doc, 1, 1, 4, 4);
    s.commit(insertEdits(s.doc, panel), "panel");
    const a = { ...makeIcon(s.doc, servier, [5, 5]), visible: false };
    s.commit(insertEdits(s.doc, a, panel.id), "a");
    const b = makeIcon(s.doc, servier, [30, 5]);
    s.commit(insertEdits(s.doc, b), "b");
    expect(ccBy3Banner(s.doc)).toEqual({ show: true, count: 1 });
    expect(creditText(s.doc)).toMatch(/CC-BY-3.0 \| CC-BY-3.0 https:\/\/creativecommons.org\/licenses\/by\/3.0\//);
    s.commit([{ op: "remove", nodeId: a.id }], "rm a");
    expect(ccBy3Banner(s.doc).show).toBe(true);
    s.commit([{ op: "remove", nodeId: b.id }], "rm b");
    expect(ccBy3Banner(s.doc)).toEqual({ show: false, count: 0 });
    expect(s.doc.attribution).toEqual({});
    s.undo();
    expect(ccBy3Banner(s.doc).show).toBe(true);
  });
});

describe("document store", () => {
  it("increments revision per changing commit, not on no-ops, and rejects stale base revisions", () => {
    const s = store(emptyDoc("fig1"));
    const t = makeText(s.doc, [10, 20], "x");
    expect(s.commit(insertEdits(s.doc, t), "a").ok).toBe(true);
    expect(s.rev).toBe(1);
    s.commit([{ op: "title", title: s.doc.title }], "noop");
    expect(s.rev).toBe(1);
    const stale = s.commit([{ op: "title", title: "x" }], "t", 0);
    expect(stale).toMatchObject({ ok: false, error: "REVISION_CONFLICT", currentRev: 1 });
    s.undo();
    expect(s.rev).toBe(2);
    expect(s.doc.nodes[t.id]).toBeUndefined();
    s.redo();
    expect(s.doc.nodes[t.id]).toBeDefined();
  });
  it("rejects invalid candidates atomically before mutation", () => {
    const s = store(emptyDoc("fig1"));
    const bad = { ...makeText(s.doc, [10, 20], "x"), fontPt: 7.12345 };
    const r = s.commit(insertEdits(s.doc, bad), "bad");
    expect(r.ok).toBe(false);
    expect(Object.keys(s.doc.nodes)).toEqual([]);
    expect(s.rev).toBe(0);
  });
});

describe("FIG-004 semantic scope & continuous microplate ramp (Astra 6.3)", () => {
  it("(a) Nature starter scores 0E · 0W in TS reviewer and 100 when text-free", () => {
    const starter = TEMPLATES[0].build();
    const r = runReviewer(starter, 0, SVG, ctx);
    expect(r.errors).toEqual([]);
    expect(r.warnings).toEqual([]);
    expect(r.checks.find((c) => c.rule === "FIG-004")?.status).toBe("complete");

    // Same visual elements (membrane + continuous 96-well plate + B-DNA) without text achieves full score 100
    const s = store(emptyDoc("nature-visual-clean", "nature-2col", 135));
    s.commit(insertEdits(s.doc, makeMembrane(s.doc, [10, 30], 45, 4)), "mem");
    s.commit(
      insertEdits(
        s.doc,
        makePlate(s.doc, [65, 15], 96, 46, syntheticWells(96, "#EFF6FF", "#1D4ED8"), {
          colorEncoding: "continuous",
          colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 1 },
        }),
      ),
      "plate",
    );
    s.commit(insertEdits(s.doc, makeDna(s.doc, [120, 30], 45)), "dna");
    const rClean = runReviewer(s.doc, s.rev, SVG, ctx);
    expect(rClean.errors).toEqual([]);
    expect(rClean.warnings).toEqual([]);
    expect(rClean.status).toBe("pass");
    expect(rClean.score).toBe(100);
  });

  it("(b) categorical Editorial slots 1/2 still fail FIG-004 COLOR_PAIR", () => {
    const s = store(emptyDoc("editorial-cat", "nature-2col", 120));
    const a = { ...makeShape(s.doc, [10, 10], "rect", 20, 12), fill: "slot1" as const };
    s.commit(insertEdits(s.doc, a), "a");
    const b = { ...makeShape(s.doc, [32, 10], "rect", 20, 12), fill: "slot2" as const };
    s.commit(insertEdits(s.doc, b), "b");
    const r = runReviewer(s.doc, s.rev, SVG, ctx);
    const finding = r.errors.find((e) => e.rule === "FIG-004" && e.code === "COLOR_PAIR");
    expect(finding).toBeDefined();
    expect(finding?.nodeIds).toEqual([a.id, b.id].sort());
  });

  it("(c) unsafe cross-panel shared legend fails FIG-004 even when shapes do not touch", () => {
    const s = store(emptyDoc("cross-panel-legend", "nature-2col", 120));
    const panels = plateGrid(s.doc, 1, 2, 4, 8);
    panels.forEach((p) => s.commit(insertEdits(s.doc, p), "panel"));
    const swatchA = { ...makeShape(s.doc, [5, 10], "rect", 8, 8), fill: "slot1" as const };
    s.commit(insertEdits(s.doc, swatchA, panels[0].id), "a");
    const swatchB = { ...makeShape(s.doc, [5, 10], "rect", 8, 8), fill: "slot2" as const };
    s.commit(insertEdits(s.doc, swatchB, panels[1].id), "b");
    const r = runReviewer(s.doc, s.rev, SVG, ctx);
    const finding = r.errors.find((e) => e.rule === "FIG-004" && e.code === "COLOR_PAIR");
    expect(finding).toBeDefined();
    expect(finding?.nodeIds).toEqual([swatchA.id, swatchB.id].sort());
  });

  it("(d) adjacent red/green wells still fail FIG-004 RED_GREEN", () => {
    const s = store(emptyDoc("rg-wells", "nature-2col", 120));
    const wells = Array.from({ length: 6 }, (_, i) =>
      i === 0
        ? { value: 0.2, status: "ok" as const, fill: "#DC2626" as const }
        : i === 1
          ? { value: 0.8, status: "ok" as const, fill: "#16B826" as const }
          : { value: null, status: "missing" as const, fill: null },
    );
    const plate = makePlate(s.doc, [10, 10], 6, 40, wells);
    s.commit(insertEdits(s.doc, plate), "plate");
    const r = runReviewer(s.doc, s.rev, SVG, ctx);
    expect(r.errors.some((e) => e.rule === "FIG-004" && e.code === "RED_GREEN" && e.nodeIds.includes(plate.id))).toBe(true);
  });

  it("(e) falsely declared continuous plate with non-ramp fills still fails FIG-004", () => {
    const s = store(emptyDoc("fake-continuous", "nature-2col", 120));
    const wells = Array.from({ length: 6 }, (_, i) =>
      i === 0
        ? { value: 0.1, status: "ok" as const, fill: "slot1" as const }
        : i === 1
          ? { value: 0.9, status: "ok" as const, fill: "slot2" as const }
          : { value: null, status: "missing" as const, fill: null },
    );
    const plate = makePlate(s.doc, [10, 10], 6, 40, wells, {
      colorEncoding: "continuous",
      colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 1 },
    });
    s.commit(insertEdits(s.doc, plate), "plate");
    const r = runReviewer(s.doc, s.rev, SVG, ctx);
    expect(r.errors.some((e) => e.rule === "FIG-004" && e.code === "COLOR_PAIR" && e.nodeIds.includes(plate.id))).toBe(true);
  });

  it("enforces V2 cohesive shaded medical art admission on empty query and respects zeroOnly", () => {
    const { items } = searchIconsWithTotal("", { zeroOnly: false, limit: 120 });
    expect(items.length).toBeGreaterThan(20);
    const allowedSources = new Set(["niaid_bioart", "bioicons_servier", "figsmith_studio"]);
    expect(items.every((x) => allowedSources.has(x.icon.sourceKey))).toBe(true);
    const zero = searchIconsWithTotal("", { zeroOnly: true, limit: 120 });
    expect(zero.items.length).toBeGreaterThan(0);
    expect(zero.items.every((x) => x.icon.zero_attribution_eligible && allowedSources.has(x.icon.sourceKey))).toBe(true);
  });

  it("preserves 0.25 mm row tolerance in panelSequence, checks connector CVD strokes, and populates remediation hints", () => {
    const s = store(emptyDoc("reviewer-row-tol-ts", "nature-2col", 120));
    const panels = plateGrid(s.doc, 1, 2, 4, 4);
    panels[0] = { ...panels[0], originMm: [5, 10.05] };
    panels[1] = { ...panels[1], originMm: [95, 10.0] };
    for (const p of panels) s.commit(insertEdits(s.doc, p), "panel");
    const rAligned = runReviewer(s.doc, s.rev, SVG, ctx);
    expect(rAligned.errors.filter((e) => e.rule === "FIG-007" && e.code === "LETTER")).toEqual([]);

    // Red and green connectors trigger FIG-004 and include actionable remediation hints
    const n1 = makeShape(s.doc, [10, 60], "rect", 12, 10);
    expect(s.commit(insertEdits(s.doc, n1), "n1").ok).toBe(true);
    const n2 = makeShape(s.doc, [40, 60], "rect", 12, 10);
    expect(s.commit(insertEdits(s.doc, n2), "n2").ok).toBe(true);
    const n3 = makeShape(s.doc, [70, 60], "rect", 12, 10);
    expect(s.commit(insertEdits(s.doc, n3), "n3").ok).toBe(true);
    const cRed = makeConnector(s.doc, { nodeId: n1.id, port: "E" }, { nodeId: n2.id, port: "W" }, "activation", "straight", { stroke: "#DC2626", strokePt: 1 });
    expect(s.commit(insertEdits(s.doc, cRed), "cRed").ok).toBe(true);
    const cGreen = makeConnector(s.doc, { nodeId: n2.id, port: "E" }, { nodeId: n3.id, port: "W" }, "inhibition", "straight", { stroke: "#16B826", strokePt: 1 });
    expect(s.commit(insertEdits(s.doc, cGreen), "cGreen").ok).toBe(true);
    const rConn = runReviewer(s.doc, s.rev, SVG, ctx);
    const rg = rConn.errors.find((e) => e.rule === "FIG-004" && e.code === "RED_GREEN");
    expect(rg).toBeDefined();
    expect(rg?.remediation?.tool).toBe("apply_theme");
    expect(rg?.remediation?.suggestedValue).toBe("okabe-ito");
    expect(rg?.remediation?.hint.length).toBeGreaterThan(10);
  });
});
