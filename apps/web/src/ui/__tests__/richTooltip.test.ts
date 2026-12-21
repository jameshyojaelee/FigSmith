import { afterEach, describe, expect, it, vi } from "vitest";
import {
  computeOpenDelayMs,
  computeTooltipPosition,
  oppositePlacement,
  RICH_TOOLTIP_CSS,
  RichTooltipCoordinator,
  TOOLTIP_HANDOFF_WINDOW_MS,
  TOOLTIP_WARMUP_MS,
  type RectLike,
} from "../RichTooltip";
import {
  formatTooltipShortcut,
  getTooltipEntry,
  isValidGuideSection,
  TOOLTIP_ALIASES,
  TOOLTIP_CATALOG,
  TOOLTIP_LIST,
  VALID_GUIDE_SECTIONS,
} from "../tooltipCatalog";

function rect(left: number, top: number, width: number, height: number): RectLike {
  return { left, top, right: left + width, bottom: top + height, width, height };
}

describe("tooltipCatalog", () => {
  const REQUIRED_IDS = [
    // Canvas & vector tools
    "select",
    "direct-select",
    "hand",
    "pen",
    "pencil",
    "text",
    "connector",
    "membrane",
    "dna",
    "plate",
    "eyedropper",
    "shapes",
    "rect",
    "rounded-rect",
    "ellipse",
    "polygon",
    "star",
    "line",
    "bracket",
    "callout",
    "frame",
    "import-data",
    // Top bar & studio modes
    "mode-schematic",
    "mode-plate",
    "mode-workflow",
    "home",
    "toggle-sidebar",
    "command-palette",
    "privacy-shield",
    "theme-toggle",
    "guidebook",
    "copilot",
    "reviewer2",
    "animate-toggle",
    "export-hub",
    "copy-illustrator",
    "paste-illustrator",
    "rulers-toggle",
    "grid-toggle",
    "snap-toggle",
    "zoom-in",
    "zoom-out",
    "zoom-fit",
    "zoom-100",
    // Selection, arrange & Pathfinder
    "duplicate",
    "group",
    "ungroup",
    "bring-front",
    "send-back",
    "flip-h",
    "flip-v",
    "align-left",
    "align-center-x",
    "align-right",
    "align-top",
    "align-center-y",
    "align-bottom",
    "distribute-h",
    "distribute-v",
    "pathfinder-unite",
    "pathfinder-subtract",
    "pathfinder-intersect",
    "pathfinder-exclude",
    "icon-style-toggle",
    "delete",
    // Left library & Inspector
    "style-all",
    "style-editorial",
    "style-studio",
    "cc0-only",
    "expand-library",
    "journal-preset",
    "primitive-style",
    "color-harmony",
    "cvd-soft-proof",
    "output-target",
    // Motion Studio
    "motion-play",
    "motion-loop",
    "motion-preset",
    "motion-framing",
    "motion-dark-slide",
    "motion-auto-animate",
    "motion-ai-animate",
    "motion-export",
    "motion-add-beat",
    "motion-spotlight",
  ] as const;

  it("contains at least 60 unique entries and covers every required tool and control", () => {
    expect(TOOLTIP_LIST.length).toBeGreaterThanOrEqual(60);
    expect(Object.keys(TOOLTIP_CATALOG).length).toBe(TOOLTIP_LIST.length);

    for (const id of REQUIRED_IDS) {
      const entry = TOOLTIP_CATALOG[id];
      expect(entry, `Missing required tooltip entry: ${id}`).toBeDefined();
      expect(entry.id).toBe(id);
    }
  });

  it("enforces non-empty titles, concise summaries (<= 160 chars), and valid guideSection slugs", () => {
    const slugRe = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
    const placeholderRe = /\b(TODO|FIXME|TBD|LOREM)\b/i;

    for (const entry of TOOLTIP_LIST) {
      expect(entry.id.trim().length, `Empty id`).toBeGreaterThan(0);
      expect(entry.title.trim().length, `Empty title on ${entry.id}`).toBeGreaterThan(0);
      expect(entry.summary.trim().length, `Empty summary on ${entry.id}`).toBeGreaterThan(10);
      expect(
        entry.summary.length,
        `Summary too long (${entry.summary.length} > 160) on ${entry.id}: ${entry.summary}`,
      ).toBeLessThanOrEqual(160);
      expect(placeholderRe.test(entry.summary), `Placeholder text in ${entry.id}`).toBe(false);

      if (entry.howTo !== undefined) {
        expect(entry.howTo.trim().length, `Empty howTo on ${entry.id}`).toBeGreaterThan(0);
        expect(entry.howTo.length, `howTo too long on ${entry.id}`).toBeLessThanOrEqual(160);
      }

      if (entry.illustratorHint !== undefined) {
        expect(entry.illustratorHint.trim().length, `Empty illustratorHint on ${entry.id}`).toBeGreaterThan(0);
      }

      if (entry.guideSection !== undefined) {
        expect(slugRe.test(entry.guideSection), `Invalid slug format on ${entry.id}: ${entry.guideSection}`).toBe(true);
        expect(
          isValidGuideSection(entry.guideSection),
          `Unknown guideSection on ${entry.id}: ${entry.guideSection} (valid: ${VALID_GUIDE_SECTIONS.join(", ")})`,
        ).toBe(true);
      }
    }
  });

  it("resolves all legacy aliases cleanly via getTooltipEntry", () => {
    for (const [alias, canonical] of Object.entries(TOOLTIP_ALIASES)) {
      const resolved = getTooltipEntry(alias);
      expect(resolved, `Alias ${alias} -> ${canonical} failed to resolve`).toBeDefined();
      expect(resolved?.id).toBe(canonical);
    }
    expect(getTooltipEntry("non-existent-tooltip-id")).toBeUndefined();
  });

  it("formats keyboard shortcuts for macOS vs Windows/Linux", () => {
    expect(formatTooltipShortcut("⌘⇧G", true)).toBe("⌘⇧G");
    expect(formatTooltipShortcut("⌘⇧G", false)).toBe("Ctrl+Shift+G");
    expect(formatTooltipShortcut("⌥Click", false)).toBe("Alt+Click");
    expect(formatTooltipShortcut("⌫", false)).toBe("Del");
    expect(formatTooltipShortcut("V", false)).toBe("V");
  });
});

describe("computeTooltipPosition (viewport collision flipping & clamping)", () => {
  const viewport = { width: 1280, height: 800 };
  const tipSize = { width: 240, height: 84 };

  it("places centered below or above anchor when space is ample", () => {
    const anchor = rect(600, 300, 32, 32);
    const below = computeTooltipPosition(anchor, tipSize, viewport, "bottom");
    expect(below.placement).toBe("bottom");
    expect(below.flipped).toBe(false);
    expect(below.top).toBe(300 + 32 + 8);
    expect(below.left).toBe(600 + 16 - 120);
    expect(below.arrowOffset).toBe(120);

    const above = computeTooltipPosition(anchor, tipSize, viewport, "top");
    expect(above.placement).toBe("top");
    expect(above.flipped).toBe(false);
    expect(above.top).toBe(300 - 8 - 84);
    expect(above.left).toBe(600 + 16 - 120);
  });

  it("flips top -> bottom when anchor is near top header edge", () => {
    const headerBtn = rect(400, 12, 32, 30);
    const pos = computeTooltipPosition(headerBtn, tipSize, viewport, "top");
    expect(pos.placement).toBe("bottom");
    expect(pos.flipped).toBe(true);
    expect(pos.top).toBe(12 + 30 + 8);
  });

  it("flips bottom -> top when anchor is near bottom dock edge", () => {
    const footerBtn = rect(640, 760, 32, 28);
    const pos = computeTooltipPosition(footerBtn, tipSize, viewport, "bottom");
    expect(pos.placement).toBe("top");
    expect(pos.flipped).toBe(true);
    expect(pos.top).toBe(760 - 8 - 84);
  });

  it("flips left -> right and right -> left near horizontal edges", () => {
    const leftRailBtn = rect(8, 300, 32, 32);
    const fromLeft = computeTooltipPosition(leftRailBtn, tipSize, viewport, "left");
    expect(fromLeft.placement).toBe("right");
    expect(fromLeft.flipped).toBe(true);
    expect(fromLeft.left).toBe(8 + 32 + 8);

    const rightInspectorBtn = rect(1240, 300, 32, 32);
    const fromRight = computeTooltipPosition(rightInspectorBtn, tipSize, viewport, "right");
    expect(fromRight.placement).toBe("left");
    expect(fromRight.flipped).toBe(true);
    expect(fromRight.left).toBe(1240 - 8 - 240);
  });

  it("clamps horizontally within viewport margins and shifts arrowOffset to stay on anchor", () => {
    const farLeftAnchor = rect(6, 120, 28, 28);
    const leftClamped = computeTooltipPosition(farLeftAnchor, tipSize, viewport, "bottom");
    expect(leftClamped.left).toBe(10);
    expect(leftClamped.left + tipSize.width).toBeLessThanOrEqual(viewport.width - 10);
    expect(leftClamped.arrowOffset).toBeGreaterThanOrEqual(14);
    expect(leftClamped.arrowOffset).toBeLessThanOrEqual(tipSize.width - 14);

    const farRightAnchor = rect(1248, 120, 28, 28);
    const rightClamped = computeTooltipPosition(farRightAnchor, tipSize, viewport, "bottom");
    expect(rightClamped.left).toBe(viewport.width - 10 - tipSize.width);
    expect(rightClamped.arrowOffset).toBeGreaterThanOrEqual(tipSize.width - 26);
    expect(rightClamped.arrowOffset).toBeLessThanOrEqual(tipSize.width - 14);
  });

  it("clamps vertically for left/right placements near top and bottom corners", () => {
    const topRightBtn = rect(1236, 4, 32, 32);
    const pos = computeTooltipPosition(topRightBtn, tipSize, viewport, "right");
    expect(pos.placement).toBe("left");
    expect(pos.top).toBe(10);
    expect(pos.top + tipSize.height).toBeLessThanOrEqual(viewport.height - 10);
    expect(pos.arrowOffset).toBeGreaterThanOrEqual(14);
  });

  it("never produces NaN or negative off-screen coordinates on ultra-small viewports", () => {
    const tinyViewport = { width: 180, height: 70 };
    const anchor = rect(80, 20, 24, 24);
    const pos = computeTooltipPosition(anchor, tipSize, tinyViewport, "bottom");
    expect(Number.isFinite(pos.left)).toBe(true);
    expect(Number.isFinite(pos.top)).toBe(true);
    expect(pos.left).toBe(10);
    expect(pos.top).toBe(10);
  });

  it("computes opposite placements symmetrically", () => {
    expect(oppositePlacement("top")).toBe("bottom");
    expect(oppositePlacement("bottom")).toBe("top");
    expect(oppositePlacement("left")).toBe("right");
    expect(oppositePlacement("right")).toBe("left");
  });
});

describe("Figma-grade warm-up & instant handoff timing", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("enforces 320 ms cold warm-up, 0 ms instant handoff within 400 ms, and 0 ms immediate focus", () => {
    expect(TOOLTIP_WARMUP_MS).toBe(320);
    expect(TOOLTIP_HANDOFF_WINDOW_MS).toBe(400);

    // Cold first hover
    expect(computeOpenDelayMs({ isAnyOpen: false, lastClosedAt: null, now: 1000 })).toBe(320);

    // Keyboard :focus-visible opens immediately
    expect(computeOpenDelayMs({ isAnyOpen: false, lastClosedAt: null, now: 1000, immediate: true })).toBe(0);

    // Gliding while another tooltip is already open
    expect(computeOpenDelayMs({ isAnyOpen: true, lastClosedAt: null, now: 1000 })).toBe(0);

    // Gliding within 400 ms handoff window after closing previous tooltip
    expect(computeOpenDelayMs({ isAnyOpen: false, lastClosedAt: 1000, now: 1350 })).toBe(0);
    expect(computeOpenDelayMs({ isAnyOpen: false, lastClosedAt: 1000, now: 1400 })).toBe(0);

    // After 400 ms window expires, warm-up delay resumes
    expect(computeOpenDelayMs({ isAnyOpen: false, lastClosedAt: 1000, now: 1401 })).toBe(320);
  });

  it("coordinates warm-up, instant sibling glide, close-grace cancellation, and expiry", () => {
    vi.useFakeTimers();
    let clock = 10_000;
    const coord = new RichTooltipCoordinator(() => clock);
    const fakeEl = {} as HTMLElement;
    const selectEntry = TOOLTIP_CATALOG.select;
    const penEntry = TOOLTIP_CATALOG.pen;

    // 1. Cold hover waits 320 ms
    coord.requestOpen({
      ownerId: "btn-select",
      tooltipDomId: "tip-select",
      entry: selectEntry,
      anchorEl: fakeEl,
      placement: "bottom",
    });
    expect(coord.getSnapshot()).toBeNull();

    vi.advanceTimersByTime(319);
    clock += 319;
    expect(coord.getSnapshot()).toBeNull();

    vi.advanceTimersByTime(1);
    clock += 1;
    expect(coord.getSnapshot()?.entry.id).toBe("select");
    expect(coord.getSnapshot()?.handoff).toBe(false);

    // 2. Gliding directly to sibling opens in 0 ms with handoff=true
    coord.requestOpen({
      ownerId: "btn-pen",
      tooltipDomId: "tip-pen",
      entry: penEntry,
      anchorEl: fakeEl,
      placement: "bottom",
    });
    expect(coord.getSnapshot()?.entry.id).toBe("pen");
    expect(coord.getSnapshot()?.handoff).toBe(true);

    // 3. Pointer leaves trigger -> grace period; moving onto popup cancels close
    coord.scheduleClose("btn-pen", 110);
    vi.advanceTimersByTime(50);
    clock += 50;
    coord.cancelClose();
    vi.advanceTimersByTime(200);
    clock += 200;
    expect(coord.getSnapshot()?.entry.id).toBe("pen");

    // 4. Close and hover another icon within 400 ms -> instant 0 ms handoff
    coord.closeNow("btn-pen");
    expect(coord.getSnapshot()).toBeNull();
    clock += 250;
    coord.requestOpen({
      ownerId: "btn-select",
      tooltipDomId: "tip-select",
      entry: selectEntry,
      anchorEl: fakeEl,
      placement: "bottom",
    });
    expect(coord.getSnapshot()?.entry.id).toBe("select");
    expect(coord.getSnapshot()?.handoff).toBe(true);

    // 5. Close and wait > 400 ms -> reverts to 320 ms warm-up
    coord.closeNow("btn-select");
    clock += 500;
    coord.requestOpen({
      ownerId: "btn-pen",
      tooltipDomId: "tip-pen",
      entry: penEntry,
      anchorEl: fakeEl,
      placement: "bottom",
    });
    expect(coord.getSnapshot()).toBeNull();
    vi.advanceTimersByTime(320);
    expect(coord.getSnapshot()?.entry.id).toBe("pen");
    expect(coord.getSnapshot()?.handoff).toBe(false);
  });
});

describe("Editorial Terracotta & Warm Stone styling contract", () => {
  it("uses locked theme tokens with zero neon green or neon cyan", () => {
    expect(RICH_TOOLTIP_CSS).toContain("var(--panel");
    expect(RICH_TOOLTIP_CSS).toContain("var(--rim");
    expect(RICH_TOOLTIP_CSS).toContain("var(--text");
    expect(RICH_TOOLTIP_CSS).toContain("var(--sub");
    expect(RICH_TOOLTIP_CSS).toContain("var(--muted");
    expect(RICH_TOOLTIP_CSS).toContain("var(--accent");

    expect(RICH_TOOLTIP_CSS).toContain(".fs-rich-tip");
    expect(RICH_TOOLTIP_CSS).toContain(".fs-rich-tip-head");
    expect(RICH_TOOLTIP_CSS).toContain(".fs-rich-tip-kbd");
    expect(RICH_TOOLTIP_CSS).toContain(".fs-rich-tip-guide-btn");

    // Zero neon green (#34D399 / #10B981) or neon cyan (#38BDF8)
    expect(RICH_TOOLTIP_CSS).not.toMatch(/#(34d399|10b981|38bdf8)/i);
  });
});
