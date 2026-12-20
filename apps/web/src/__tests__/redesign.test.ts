import { describe, expect, it } from "vitest";
import {
  CATALOG,
  computeCategoryCounts,
  facetsForIcon,
  ICON_CATEGORIES,
  iconById,
  iconSvgUrl,
  mergeLocalAndWasmHits,
  needsLightWell,
  registerInlineIconSvg,
  searchIconsWithTotal,
  type CatalogIcon,
} from "../catalog/catalog";
import { BASE_PX_PER_MM } from "../render/CanvasRenderer";
import { emptyDoc, insertEdits, makeIcon, makePanel, makeShape } from "../scene/factory";
import { applyEdits } from "../scene/store";
import { viewport } from "../state/viewport";
import { computeLayoutBoxes, PLATE_LAYOUTS } from "../templates/plateGenerator";
import { formatJournalBadge } from "../ui/PlateBuilderDialog";
import { computeSelectionCapabilities } from "../ui/SelectionBar";

describe("Astra 6.3 UI craft redesign unit contracts", () => {
  it("viewport.fit centers paper in unobscured usable rect and shifts by (fullCenter - usableCenter) / k", () => {
    viewport.set({ cssW: 932, cssH: 646, fitMode: true });
    viewport.fit(183, 135, { left: 264, right: 0, top: 0, bottom: 80 });
    const vp = viewport.get();
    const k = BASE_PX_PER_MM * vp.camera.zoom;
    const screenCx = (183 / 2 - vp.camera.cx) * k + vp.cssW / 2;
    const screenCy = (135 / 2 - vp.camera.cy) * k + vp.cssH / 2;
    const expectedUsableCx = 264 + (932 - 264) / 2;
    const expectedUsableCy = (646 - 80) / 2;
    expect(screenCx).toBeCloseTo(expectedUsableCx, 2);
    expect(screenCy).toBeCloseTo(expectedUsableCy, 2);

    // Refit ONLY when in Fit mode (manual zoom disables refit on inset change)
    viewport.actual(183, 135);
    const manualCam = { ...viewport.get().camera };
    viewport.setInsets({ left: 0, bottom: 80 }, { widthMm: 183, heightMm: 135 });
    expect(viewport.get().camera).toEqual(manualCam);
  });

  it("catalog exposes 11 visual biology categories, unlimited search, multi-facet mapping, and zero placeholder URLs", () => {
    expect(ICON_CATEGORIES.map((c) => c.label)).toEqual([
      "Featured",
      "All",
      "Cells & Immune",
      "Receptors",
      "DNA & RNA",
      "Organelles",
      "Microbes",
      "Animals & Organs",
      "Labware",
      "Molecules",
      "Clinical",
    ]);

    // No 120 cap when limit omitted
    const all = searchIconsWithTotal("", { zeroOnly: false, category: "all" });
    expect(all.items.length).toBe(CATALOG.length);
    expect(all.items.length).toBeGreaterThan(120);

    // Typing from Featured searches All; explicit biology filter is preserved
    const fromFeatured = searchIconsWithTotal("mouse", { zeroOnly: false, category: "featured" });
    expect(fromFeatured.items.length).toBeGreaterThan(0);
    const inLabware = searchIconsWithTotal("mouse", { zeroOnly: false, category: "labware-assays" });
    expect(inLabware.items.every((x) => facetsForIcon(x.icon).includes("labware-assays"))).toBe(true);

    // Category counts populate across facets
    const counts = computeCategoryCounts(false);
    expect(counts.all).toBe(CATALOG.length);
    expect(counts.featured).toBeGreaterThan(20);
    expect(counts["cells-immune"]).toBeGreaterThan(0);
    expect(counts["dna-rna-crispr"]).toBeGreaterThan(0);

    // Zero fake 3-letter gray initials placeholders
    for (const icon of CATALOG.slice(0, 50)) {
      const url = iconSvgUrl(icon.id);
      if (url) {
        expect(url).not.toContain("<text");
        expect(url).not.toContain("#E2E8F0");
      }
    }

    // Merge local & pack hits prefers pack rank, deduplicates, and filters zeroOnly/category before counting
    const sampleA = CATALOG[0];
    const sampleB = CATALOG[1];
    const merged = mergeLocalAndWasmHits(
      [sampleA, sampleB],
      [
        {
          iconId: sampleB.id,
          title: sampleB.title,
          spdx: sampleB.spdx,
          viewBox: sampleB.viewBox,
          ports: [],
          tier: sampleB.normalization_tier,
        },
      ],
      { zeroOnly: false, category: "all", query: "test" },
    );
    expect(merged.map((x) => x.id)).toEqual([sampleB.id, sampleA.id]);
  });

  it("needsLightWell distinguishes dark monochrome line art from colorful vector artwork", () => {
    const base: CatalogIcon = {
      id: "__test_dark_line_art",
      title: "Test Dark Line Art",
      source: "Test",
      sourceKey: "test",
      source_url: "",
      author: "Test",
      spdx: "CC0-1.0",
      zero_attribution_eligible: true,
      normalization_tier: "HarmonizeFull",
      sha256_norm: "0".repeat(64),
      bytes: 100,
      viewBox: [64, 64],
      ports: [],
      category: null,
      ontology: [],
      aliases: [],
      publicTags: [],
      modifications_history: [],
      notice: "CC0-1.0",
      hasLocalSvgFile: false,
    };
    registerInlineIconSvg(base.id, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path d="M4 4h56" stroke="#111827" fill="none"/></svg>');
    expect(needsLightWell(base)).toBe(true);

    const colorful: CatalogIcon = { ...base, id: "__test_color_art" };
    registerInlineIconSvg(colorful.id, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="24" fill="#38BDF8"/></svg>');
    expect(needsLightWell(colorful)).toBe(false);
  });

  it("SelectionBar capability guards enforce same-parent grouping, exclude panel frames from Ungroup, and expose icon style", () => {
    let doc = emptyDoc("sel-test", "nature-2col", 120);
    const panel = makePanel(doc, [4, 4], 80, 60, "a");
    doc = applyEdits(doc, insertEdits(doc, panel, null), (id) => {
      const i = iconById(id);
      return i
        ? {
            id: i.id,
            title: i.title,
            source: i.source,
            source_url: i.source_url,
            author: i.author,
            spdx: i.spdx,
            zero_attribution_eligible: i.zero_attribution_eligible,
            normalization_tier: i.normalization_tier,
            sha256_raw: i.sha256_norm,
            sha256_norm: i.sha256_norm,
            sha256_verbatim: i.sha256_norm,
            modifications_history: [],
            tags: [],
            viewBox: i.viewBox,
            ports: i.ports,
            notice: i.notice,
          }
        : undefined;
    });
    // Panel frame alone cannot be ungrouped
    const panelCaps = computeSelectionCapabilities(doc, [panel.id]);
    expect(panelCaps.isUngroup).toBe(false);
    expect(panelCaps.hasIcons).toBe(false);

    // Two shapes in the same parent can be grouped and aligned, not distributed
    const r1 = makeShape(doc, [10, 10], "rect", 15, 10);
    doc = applyEdits(doc, insertEdits(doc, r1, panel.id), () => undefined);
    const r2 = makeShape(doc, [30, 10], "ellipse", 15, 10);
    doc = applyEdits(doc, insertEdits(doc, r2, panel.id), () => undefined);
    const twoCaps = computeSelectionCapabilities(doc, [r1.id, r2.id]);
    expect(twoCaps.groupReason).toBeNull();
    expect(twoCaps.alignReason).toBeNull();
    expect(twoCaps.distributeReason).not.toBeNull();

    // Mixed icon style detection
    const catIcon = CATALOG[0];
    const ic1 = { ...makeIcon(doc, catIcon, [10, 30], 14), style: "studio" as const };
    doc = applyEdits(doc, insertEdits(doc, ic1, panel.id), () => undefined);
    const ic2 = { ...makeIcon(doc, catIcon, [30, 30], 14), style: "original" as const };
    doc = applyEdits(doc, insertEdits(doc, ic2, panel.id), () => undefined);
    const mixCaps = computeSelectionCapabilities(doc, [ic1.id, ic2.id]);
    expect(mixCaps.hasIcons).toBe(true);
    expect(mixCaps.iconStyleLabel).toBe("Mixed");
  });

  it("PlateBuilder schematic boxes match all 8 layout topologies and journal badge formatting", () => {
    for (const l of PLATE_LAYOUTS) {
      const boxes = computeLayoutBoxes(l.id, 84, 52, 4, 3);
      expect(boxes.length).toBe(l.panelCount);
      for (const b of boxes) {
        expect(b.w).toBeGreaterThan(0);
        expect(b.h).toBeGreaterThan(0);
      }
    }
    const heroLeft2 = computeLayoutBoxes("hero-left-2", 84, 52, 4, 3);
    expect(heroLeft2[0].h).toBeGreaterThan(heroLeft2[1].h * 1.8);
    expect(formatJournalBadge("nature-2col")).toBe("a,b,c 8 pt");
    expect(formatJournalBadge("cell-2col")).toBe("A,B,C 12 pt");
    expect(formatJournalBadge("science-2col")).toBe("A,B,C 9 pt");
  });
});
