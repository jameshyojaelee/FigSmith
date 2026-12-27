import { describe, expect, it } from "vitest";
import { runReviewer } from "../audit/reviewer";
import { dnaRenderOps, membraneRenderOps, plateRenderOps } from "../bio/primitives";
import { CATALOG, creditFor } from "../catalog/catalog";
import { recolorSpec } from "../color/recolor";
import { buildDisplayList, tintSvg } from "../render/displayList";
import { exportSvg } from "../render/exportFigure";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import { arcSpine, emptyDoc, insertEdits, lineSpine, makeConnector, makeDna, makeIcon, makeMembrane, makePlate, makeShape } from "../scene/factory";
import { applyEdits } from "../scene/store";
import type { ConnectorKind, IconNode, Target } from "../scene/types";
import { validateDoc, ValidationError } from "../scene/validate";
import { LEGACY_TEMPLATE_MAP, resolveTemplateById, SHOWCASE_STARTERS, syntheticWells } from "../templates/templates";

const SVG: Target = { format: "svg", dpi: null };
const ctx = { hasMedia: () => true };

describe("V2 Scene Schema Parity & Canonicalization", () => {
  it("defaults makeIcon style to 'original' and omits false flipX/flipY/shadow in canonical JSON", () => {
    const base = emptyDoc("v2-parity");
    const catIcon = CATALOG[0];
    const ic = makeIcon(base, catIcon, [10, 10], 16);
    expect(ic.style).toBe("original");

    const withFalseFlags: IconNode = { ...ic, flipX: false, flipY: false, shadow: false };
    const docFalse = applyEdits(base, insertEdits(base, withFalseFlags), creditFor);
    const canonFalse = encodeCanonical(docFalse);
    expect(canonFalse).not.toContain('"flipX"');
    expect(canonFalse).not.toContain('"flipY"');
    expect(canonFalse).not.toContain('"shadow"');

    const withTrueFlags: IconNode = { ...ic, flipX: true, flipY: true, shadow: true, tintHex: "#3B82F6", tintAmount: 0.15 };
    const docTrue = applyEdits(base, insertEdits(base, withTrueFlags), creditFor);
    const canonTrue = encodeCanonical(validateDoc(parseStrict(encodeCanonical(docTrue))));
    expect(canonTrue).toContain('"flipX": true');
    expect(canonTrue).toContain('"flipY": true');
    expect(canonTrue).toContain('"shadow": true');
    expect(canonTrue).toContain('"tintHex": "#3B82F6"');
    expect(canonTrue).toContain('"tintAmount": 0.15');

    // Out-of-range tintAmount (>0.25) is rejected
    const badTint: IconNode = { ...ic, tintHex: "#3B82F6", tintAmount: 0.3 };
    expect(() => validateDoc(applyEdits(base, insertEdits(base, badTint), creditFor))).toThrow(ValidationError);
  });

  it("validates all 9 SBGN connector kinds, bendMm, badge, shape strokeDash, and microplate showColorbar/units", () => {
    let doc = emptyDoc("v2-all-fields");
    const a = { ...makeShape(doc, [10, 10], "rect", 12, 8), strokeDash: "dashed" as const, shadow: true };
    doc = applyEdits(doc, insertEdits(doc, a), creditFor);
    const b = { ...makeShape(doc, [50, 10], "ellipse", 12, 8), strokeDash: "dotted" as const };
    doc = applyEdits(doc, insertEdits(doc, b), creditFor);

    const kinds: ConnectorKind[] = [
      "activation",
      "inhibition",
      "catalysis",
      "transport",
      "binding",
      "bidirectional",
      "stimulation",
      "modulation",
      "necessary_stimulation",
    ];
    for (const [i, k] of kinds.entries()) {
      const c = makeConnector(doc, { nodeId: a.id, port: "E" }, { nodeId: b.id, port: "W" }, k, "curve", {
        bendMm: i % 2 === 0 ? 4 : -4,
        badge: i === 0 ? "+P" : undefined,
      });
      doc = applyEdits(doc, insertEdits(doc, c), creditFor);
    }
    const plate = makePlate(doc, [10, 40], 96, 60, syntheticWells(96, "#EFF6FF", "#1D4ED8"), {
      colorEncoding: "continuous",
      colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 100 },
      showColorbar: true,
      units: "% Viability",
    });
    doc = applyEdits(doc, insertEdits(doc, plate), creditFor);

    const bytes = encodeCanonical(validateDoc(doc));
    expect(encodeCanonical(validateDoc(parseStrict(bytes)))).toBe(bytes);
    expect(bytes).toContain('"necessary_stimulation"');
    expect(bytes).toContain('"badge": "+P"');
    expect(bytes).toContain('"strokeDash": "dashed"');
    expect(bytes).toContain('"showColorbar": true');
    expect(bytes).toContain('"units": "% Viability"');
  });
});

describe("Publication Primitives & Rich SVG Export", () => {
  it("emits 3D radial bilayer heads, clipped tapered tails, woven depth-sorted B-DNA with crossing shadows, and SBS plate colorbar", async () => {
    const memOps = membraneRenderOps(
      { spine: arcSpine(60, 6), thicknessMm: 5, headRadiusMm: 0.55, spacingMm: 1.3, docks: [] },
      "#4B93B2",
      "#CBD5E1",
    );
    expect(memOps.some((o) => o.kind === "path" && o.path.role === "core" && o.path.fillOpacity === 0.22)).toBe(true);
    expect(memOps.some((o) => o.kind === "clip")).toBe(true);
    expect(memOps.some((o) => o.kind === "path" && o.path.fillPaint?.kind === "radial" && o.path.fillPaint.fx !== undefined)).toBe(true);

    const dnaOps = dnaRenderOps(lineSpine(40), 16, 3.2, true, "#265E9E", "#C96A88");
    expect(dnaOps.some((o) => o.kind === "clip")).toBe(true); // 14% crossing shadow clipped to rear strand
    expect(dnaOps.some((o) => o.kind === "path" && o.path.role === "front_highlight")).toBe(true);
    expect(dnaOps.some((o) => o.kind === "path" && o.path.role === "rung_body")).toBe(true);

    const wells = syntheticWells(96, "#EFF6FF", "#1D4ED8");
    wells[5] = { value: null, status: "undetermined", fill: null };
    const plateOps = plateRenderOps(96, 70, wells, (w) => w.fill ?? "#47A3B8", "#233044", {
      colorEncoding: "continuous",
      colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 1 },
      showColorbar: true,
      units: "RFU",
    });
    expect(plateOps.some((o) => o.kind === "path" && o.path.role === "colorbar" && o.path.fillPaint?.kind === "linear")).toBe(true);
    expect(plateOps.some((o) => o.kind === "path" && o.path.fillPaint?.kind === "hatch" && o.path.fillPaint.style === "diagonal")).toBe(true);
    expect(plateOps.some((o) => o.kind === "path" && o.path.fillPaint?.kind === "hatch" && o.path.fillPaint.style === "crosshatch")).toBe(true);
    expect(plateOps.some((o) => o.kind === "path" && o.path.role === "well_undetermined_ring")).toBe(true);
    expect(plateOps.some((o) => o.kind === "text" && o.text.text === "RFU")).toBe(true);

    // Export full scene to clean SVG with userSpaceOnUse gradients, patterns, clips, and shadows
    let doc = emptyDoc("v2-svg-export", "nature-2col", 100);
    doc = applyEdits(doc, insertEdits(doc, makeMembrane(doc, [10, 20], 60, 5)), creditFor);
    doc = applyEdits(doc, insertEdits(doc, makeDna(doc, [10, 55], 45)), creditFor);
    doc = applyEdits(
      doc,
      insertEdits(
        doc,
        makePlate(doc, [95, 20], 96, 74, wells, {
          colorEncoding: "continuous",
          colorRamp: { low: "#EFF6FF", high: "#1D4ED8", min: 0, max: 1 },
          showColorbar: true,
          units: "RFU",
        }),
      ),
      creditFor,
    );
    const sh = { ...makeShape(doc, [10, 72], "rect", 24, 12), shadow: true, strokeDash: "dashed" as const };
    doc = applyEdits(doc, insertEdits(doc, sh), creditFor);

    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const svg = await exportSvg(doc, list);
    expect(svg).toContain('gradientUnits="userSpaceOnUse"');
    expect(svg).toContain("<radialGradient");
    expect(svg).toContain("<linearGradient");
    expect(svg).toContain("<pattern");
    expect(svg).toContain("<clipPath");
    expect(svg).toContain('data-shader="ambient-contact-shadow"');
    expect(svg).not.toContain("<filter");
    expect(svg).not.toContain("<foreignObject");
    expect(svg).not.toContain("<style");
    expect(svg).not.toMatch(/\sclass=/);
    expect(svg).not.toContain("var(");
  });

  it("renders matte Editorial Flat primitives with zero radial gradients, zero glossy highlights, and zero 3D plate bevels", () => {
    const memOps = membraneRenderOps(
      { spine: arcSpine(60, 6), thicknessMm: 5, headRadiusMm: 0.55, spacingMm: 1.3, docks: [] },
      "#4B93B2",
      "#CBD5E1",
      true,
    );
    expect(memOps.some((o) => o.kind === "path" && o.path.role === "head")).toBe(true);
    expect(memOps.some((o) => o.kind === "path" && o.path.fillPaint?.kind === "radial")).toBe(false);

    const dnaOps = dnaRenderOps(lineSpine(40), 16, 3.2, true, "#4B78A6", "#C86D58", true);
    expect(dnaOps.some((o) => o.kind === "path" && o.path.role === "front_highlight")).toBe(false);
    expect(dnaOps.some((o) => o.kind === "clip" && o.paths.some((p) => p.role === "crossing_knockout"))).toBe(true);

    const wells = syntheticWells(96, "#DCE7F3", "#2B4663");
    const plateOps = plateRenderOps(96, 70, wells, (w) => w.fill ?? "#4B78A6", "#334155", {
      colorEncoding: "continuous",
      colorRamp: { low: "#DCE7F3", high: "#2B4663", min: 0, max: 1 },
      showColorbar: true,
      units: "RFU",
      flatEditorial: true,
    });
    expect(plateOps.some((o) => o.kind === "path" && o.path.role === "well_meniscus")).toBe(false);
    expect(plateOps.some((o) => o.kind === "path" && o.path.role === "well_socket")).toBe(false);
    expect(plateOps.some((o) => o.kind === "path" && o.path.role === "body" && !o.path.fillPaint)).toBe(true);
  });

  it("tintSvg preserves lightness/highlights/strokes while blending chroma", () => {
    const src = '<svg viewBox="0 0 10 10"><rect fill="#FFFFFF"/><rect fill="#111111"/><rect fill="#55AA77"/></svg>';
    const tinted = tintSvg(src, "#1D4ED8", 0.2);
    expect(tinted).toContain('fill="#FFFFFF"'); // pure white highlight preserved
    expect(tinted).toContain('fill="#111111"'); // dark outline preserved
    expect(tinted).not.toContain('fill="#55AA77"'); // midtone chroma subtly shifted
  });
});

describe("Six Museum-Grade Live Editable Showcase Figures", () => {
  it("exposes all 6 showcase starters with 0 Reviewer #2 errors, 0 warnings, and pure shaded Servier/NIH artwork", () => {
    expect(SHOWCASE_STARTERS.map((s) => s.id)).toEqual([
      "cart-synapse",
      "drug-mechanism",
      "mouse-biodistribution",
      "intracellular-signaling",
      "viral-innate",
      "assay-dose-response",
    ]);

    for (const s of SHOWCASE_STARTERS) {
      const doc = validateDoc(s.build());
      // Canonical round-trip stability
      const canon = encodeCanonical(doc);
      expect(encodeCanonical(validateDoc(parseStrict(canon)))).toBe(canon);

      // Every placed icon uses original shaded style and approved Servier/NIH IDs ONLY
      const icons = Object.values(doc.nodes).filter((n): n is IconNode => n.type === "icon");
      expect(icons.length, `${s.id} should place real shaded icons`).toBeGreaterThan(0);
      for (const ic of icons) {
        expect(ic.style, `${s.id}:${ic.iconId}`).toBe("original");
        expect(
          ic.iconId.startsWith("bioicons_servier_servier_") || ic.iconId.startsWith("niaid_"),
          `${s.id} uses unapproved icon ${ic.iconId}`,
        ).toBe(true);
      }

      // Reviewer #2: ZERO errors AND ZERO warnings!
      const rep = runReviewer(doc, 0, SVG, ctx);
      expect(rep.errors, `${s.id} errors`).toEqual([]);
      expect(rep.warnings, `${s.id} warnings`).toEqual([]);
    }
  });

  it("maps legacy template keys cleanly via resolveTemplateById", () => {
    for (const [legacy, target] of Object.entries(LEGACY_TEMPLATE_MAP)) {
      const resolved = resolveTemplateById(legacy);
      expect(resolved?.id).toBe(target);
    }
  });
});
