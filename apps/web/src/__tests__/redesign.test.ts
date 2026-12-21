import { describe, expect, it } from "vitest";
import {
  APPROVED_SOURCES,
  CATALOG,
  computeCategoryCounts,
  facetsForIcon,
  ICON_CATEGORIES,
  iconById,
  iconSvgUrl,
  isAdmittedCatalogIcon,
  mergeLocalAndWasmHits,
  needsLightWell,
  registerInlineIconSvg,
  searchIconsWithTotal,
  type CatalogIcon,
} from "../catalog/catalog";
import { BASE_PX_PER_MM } from "../render/CanvasRenderer";
import { emptyDoc, insertEdits, makeConnector, makeShape, makeText } from "../scene/factory";
import { applyEdits } from "../scene/store";
import * as A from "../state/actions";
import {
  closeTab,
  docStore,
  goHome,
  newBlankDocument,
  openRecentDoc,
  openShowcase,
  openTemplate,
  reopenClosedTab,
  resumeDocument,
  studio,
  switchTab,
} from "../state/studio";
import { viewport } from "../state/viewport";
import { computeLayoutBoxes, PLATE_LAYOUTS } from "../templates/plateGenerator";
import { formatJournalBadge } from "../ui/PlateBuilderDialog";

describe("FigSmith V2 Bio for Humanity Craft Unit Contracts", () => {
  it("viewport.fit centers paper with 32 px clearance in the unobstructed well", () => {
    viewport.set({ cssW: 860, cssH: 776, fitMode: true });
    viewport.fit(183, 100, { left: 0, right: 0, top: 0, bottom: 0 });
    const vp = viewport.get();
    const k = BASE_PX_PER_MM * vp.camera.zoom;
    const screenCx = (183 / 2 - vp.camera.cx) * k + vp.cssW / 2;
    const screenCy = (100 / 2 - vp.camera.cy) * k + vp.cssH / 2;
    expect(screenCx).toBeCloseTo(430, 2);
    expect(screenCy).toBeCloseTo(388, 2);

    // Refit ONLY when in Fit mode
    viewport.actual(183, 100);
    const manualCam = { ...viewport.get().camera };
    viewport.setInsets({ left: 260, bottom: 0 }, { widthMm: 183, heightMm: 100 });
    expect(viewport.get().camera).toEqual(manualCam);
  });

  it("catalog enforces single shaded-art admission gate (NIH BioArt, Servier, FigSmith Studio only) and splits Cells vs Immunity", () => {
    expect(ICON_CATEGORIES.map((c) => c.label)).toEqual([
      "All",
      "Cells",
      "Immunity",
      "Receptors",
      "DNA & RNA",
      "Organelles",
      "Microbes",
      "Animals & Organs",
      "Labware",
      "Molecules",
      "Clinical",
    ]);

    // Every admitted icon must come strictly from approved shaded sources — ZERO healthicons, scidraw, reactome, community!
    expect(CATALOG.length).toBeGreaterThan(50);
    for (const icon of CATALOG) {
      expect(APPROVED_SOURCES.has(icon.sourceKey), `unexpected source ${icon.sourceKey} for ${icon.id}`).toBe(true);
      expect(isAdmittedCatalogIcon(icon)).toBe(true);
      // Shaded medical art never uses white sticker backplates
      expect(needsLightWell(icon)).toBe(false);
    }

    const all = searchIconsWithTotal("", { zeroOnly: false, category: "all" });
    expect(all.items.length).toBe(CATALOG.length);
    expect(all.items.every((x) => APPROVED_SOURCES.has(x.icon.sourceKey))).toBe(true);

    // Legacy icons remain independently resolvable by ID for old documents, while excluded from gallery/search
    const legacy = iconById("healthicons_body_dna");
    if (legacy) {
      expect(isAdmittedCatalogIcon(legacy)).toBe(false);
      expect(all.items.some((x) => x.icon.id === legacy.id)).toBe(false);
    }

    // Category counts cover split Cells & Immunity facets
    const counts = computeCategoryCounts(false);
    expect(counts.all).toBe(CATALOG.length);
    expect(counts.cells).toBeGreaterThan(0);
    expect(counts.immunity).toBeGreaterThan(0);

    // Zero fake placeholder SVGs
    for (const icon of CATALOG.slice(0, 40)) {
      const url = iconSvgUrl(icon.id);
      if (url) {
        expect(url).not.toContain("<text");
      }
    }

    // mergeLocalAndWasmHits admits approved pack hits and rejects unapproved sources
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
        {
          iconId: "healthicons_fake_reject",
          title: "Flat Health Icon",
          spdx: "CC0-1.0",
          viewBox: [48, 48],
          ports: [],
          tier: "HarmonizeFull",
        },
      ],
      { zeroOnly: false, category: "all", query: "test" },
    );
    expect(merged.map((x) => x.id)).toEqual([sampleB.id, sampleA.id]);
    expect(facetsForIcon(sampleA)).toBeInstanceOf(Array);
  });

  it("needsLightWell returns false for approved shaded art and true only for unapproved monochrome black line art", () => {
    const customBlack: CatalogIcon = {
      id: "__test_custom_black",
      title: "Custom Line Art",
      source: "Imported Vector SVG",
      sourceKey: "imported_svg",
      source_url: "",
      author: "User",
      spdx: "CC0-1.0",
      zero_attribution_eligible: true,
      normalization_tier: "PreserveVerbatimSanitized",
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
    registerInlineIconSvg(customBlack.id, '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path d="M4 4h56" stroke="#111827" fill="none"/></svg>');
    expect(needsLightWell(customBlack)).toBe(true);

    const fsStudio: CatalogIcon = { ...customBlack, id: "fs_studio_test_car", sourceKey: "figsmith_studio", source: "FigSmith Studio" };
    expect(isAdmittedCatalogIcon(fsStudio)).toBe(true);
    expect(needsLightWell(fsStudio)).toBe(false);
  });

  it("Design actions support single-object parent alignment, scientific subscript symbol insertion, and layer duplication", () => {
    let doc = emptyDoc("v2-actions-test", "nature-2col", 120);
    const r1 = makeShape(doc, [20, 20], "rect", 20, 10);
    doc = applyEdits(doc, insertEdits(doc, r1, null), () => undefined);
    const t1 = makeText(doc, [10, 40], "Drug ");
    doc = applyEdits(doc, insertEdits(doc, t1, null), () => undefined);
    const c1 = makeConnector(doc, { nodeId: r1.id, port: "S" }, { nodeId: t1.id, port: "N" }, "necessary_stimulation", "curve", {
      bendMm: 3,
      badge: "+P",
    });
    doc = applyEdits(doc, insertEdits(doc, c1, null), () => undefined);
    docStore.replace(doc);

    // Selecting an object auto-opens Design tab; clearing returns to Canvas
    studio.set({ inspectorTab: "canvas", selection: [] });
    studio.set({ selection: [r1.id] });
    expect(studio.get().inspectorTab).toBe("design");
    expect(A.alignSelection("center-x")).toBe(true);
    expect((docStore.doc.nodes[r1.id] as Extract<typeof r1, { type: "shape" }>).originMm[0]).toBeCloseTo((183 - 20) / 2, 2);

    // Scientific symbol strip inserts IC₅₀ with proper subscript run
    expect(A.insertScientificSymbol(t1.id, "IC₅₀")).toBe(true);
    const updatedText = docStore.doc.nodes[t1.id];
    expect(updatedText.type).toBe("text");
    if (updatedText.type === "text") {
      expect(updatedText.runs.some((r) => r.text === "50" && r.baseline === "sub")).toBe(true);
    }

    // Duplicate layer node produces fresh ID
    const copyId = A.duplicateNodeById(r1.id);
    expect(copyId).not.toBeNull();
    expect(docStore.doc.nodes[copyId!]).toBeDefined();

    studio.set({ selection: [] });
    expect(studio.get().inspectorTab).toBe("canvas");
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
    expect(formatJournalBadge("nature-2col")).toBe("a,b,c 8 pt");
    expect(formatJournalBadge("cell-2col")).toBe("A,B,C 12 pt");
    expect(formatJournalBadge("science-2col")).toBe("A,B,C 9 pt");
  });

  it("Animate (motionDockOpen) is strictly false by default and resets to false across every workspace/document open & tab-switch path", () => {
    expect(studio.get().motionDockOpen).toBe(false);

    // 1. Open blank figure after Animate was toggled on -> MUST reset motionDockOpen to false
    studio.set({ motionDockOpen: true });
    newBlankDocument("pathway");
    expect(studio.get().view).toBe("studio");
    expect(studio.get().motionDockOpen).toBe(false);
    const blankTabId = studio.get().activeTabId!;

    // 2. Open Showcase starter -> MUST reset motionDockOpen to false
    studio.set({ motionDockOpen: true });
    openShowcase("cart-synapse");
    expect(studio.get().motionDockOpen).toBe(false);
    const showcaseTabId = studio.get().activeTabId!;

    // 3. Switch tabs -> MUST reset motionDockOpen to false
    studio.set({ motionDockOpen: true });
    switchTab(blankTabId);
    expect(studio.get().activeTabId).toBe(blankTabId);
    expect(studio.get().motionDockOpen).toBe(false);

    // 4. Open template -> MUST reset motionDockOpen to false
    studio.set({ motionDockOpen: true });
    openTemplate("drug-mechanism");
    expect(studio.get().motionDockOpen).toBe(false);

    // 5. Go Home & Resume -> MUST reset motionDockOpen to false
    studio.set({ motionDockOpen: true });
    goHome();
    expect(studio.get().view).toBe("home");
    expect(studio.get().motionDockOpen).toBe(false);
    studio.set({ motionDockOpen: true });
    resumeDocument();
    expect(studio.get().view).toBe("studio");
    expect(studio.get().motionDockOpen).toBe(false);

    // 6. Open recent doc -> MUST reset motionDockOpen to false
    const recent = studio.get().recentDocs[0];
    expect(recent).toBeDefined();
    studio.set({ motionDockOpen: true });
    openRecentDoc(recent);
    expect(studio.get().motionDockOpen).toBe(false);

    // 7. Close active tab & Reopen closed tab -> MUST reset motionDockOpen to false
    studio.set({ motionDockOpen: true });
    closeTab(studio.get().activeTabId!);
    expect(studio.get().motionDockOpen).toBe(false);
    studio.set({ motionDockOpen: true });
    reopenClosedTab();
    expect(studio.get().motionDockOpen).toBe(false);
    // Keep showcaseTabId referenced to verify switching back also resets motionDockOpen
    studio.set({ motionDockOpen: true });
    switchTab(showcaseTabId);
    expect(studio.get().motionDockOpen).toBe(false);

    // 8. Generate journal plate -> MUST reset motionDockOpen to false
    studio.set({ motionDockOpen: true });
    const ok = A.generateAndApplyPlate({
      preset: "nature-2col",
      layout: "grid-2x2",
      populated: false,
      palette: "editorial",
    });
    expect(ok).toBe(true);
    expect(studio.get().motionDockOpen).toBe(false);
  });
});
