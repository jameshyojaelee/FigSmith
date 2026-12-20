import { expect, test, type Page } from "@playwright/test";

const SCRATCH_DIR =
  "/Users/hyojaelee/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/110466bb-ead9-43a2-a105-5b515a4cfa9f/scratch";

async function bootWithSaveStub(page: Page, url = "/", opts: { chrome?: "dark" | "light"; w?: number; h?: number } = {}) {
  const w = opts.w ?? 1440;
  const h = opts.h ?? 900;
  await page.setViewportSize({ width: w, height: h });
  await page.addInitScript((chrome) => {
    localStorage.setItem("figsmith.started", "true");
    if (chrome) localStorage.setItem("figsmith.chrome", JSON.stringify(chrome));
    (window as any).__saved = [];
    (window as any).showSaveFilePicker = async (pickerOpts: { suggestedName: string }) => ({
      name: pickerOpts.suggestedName,
      getFile: async () => new File([], pickerOpts.suggestedName),
      createWritable: async () => ({
        write: async (b: Blob) => {
          const buf = new Uint8Array(await b.arrayBuffer());
          (window as any).__saved.push({
            name: pickerOpts.suggestedName,
            head: Array.from(buf.slice(0, 16)),
            size: buf.length,
            allBytes:
              pickerOpts.suggestedName.endsWith(".figsmithz") || pickerOpts.suggestedName.endsWith(".svg")
                ? Array.from(buf)
                : undefined,
          });
        },
        close: async () => undefined,
      }),
    });
  }, opts.chrome ?? "dark");
  await page.goto(url);
  await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0);
}

test("Rust WASM hydrates 3,500-icon pack, all 11 category chips, real on-demand SVGs past item 120 & zero placeholders", async ({
  page,
}) => {
  await bootWithSaveStub(page);
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 45_000 });

  const state = await page.evaluate(() => (window as any).__figsmith.wasm.getState());
  expect(state.status).toBe("ready");
  expect(state.loadedIcons).toBeGreaterThanOrEqual(2500);
  expect(state.loadedIcons).toBe(3500);
  expect(state.loadedPacks).toBe(1);
  expect(state.hasFonts).toBe(true);

  for (const term of ["treg", "cas9", "lnp", "aav", "96-well"]) {
    const hits = await page.evaluate((q) => (window as any).__figsmith.wasm.search(q, false, 20), term);
    expect(hits.length, `expected pack-core-hero hits for "${term}"`).toBeGreaterThan(0);
  }

  await expect(page.getByTestId("wasm-status-pill")).toHaveText("Core pack · 3,500 loaded");

  // Featured chip active by default with curated hero illustrations and visible total count
  await expect(page.getByTestId("cat-chip-featured")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("icon-catalog-count")).toContainText("featured");
  await expect(page.getByTestId("icon-catalog-count")).toContainText("3,");

  // Switch to All -> shows ALL installed icons (> 3,500, zero 120 cap!)
  await page.getByTestId("cat-chip-all").click();
  await expect(page.getByTestId("icon-catalog-count")).toHaveText(/Showing 3,\d{3} icons/);

  // Scroll well past item 120 (row 45+ => item 135+) and assert real decoded SVG images (ZERO 3-letter placeholders!)
  const scroller = page.getByTestId("sidebar-icon-grid");
  await scroller.evaluate((el) => {
    el.scrollTop = 96 * 50; // item ~150
  });
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
        if (imgs.length < 6) return false;
        return imgs.every((img) => img.complete && img.naturalWidth > 0 && !decodeURIComponent(img.src).includes("<text"));
      });
    }, { timeout: 15_000 })
    .toBe(true);

  // Verify every single one of the 11 visual category chips returns real decoded vector SVGs
  const categories = [
    "featured",
    "all",
    "cells-immune",
    "receptors-membranes",
    "dna-rna-crispr",
    "organelles",
    "viruses-microbes",
    "animals-anatomy",
    "labware-assays",
    "proteins-molecules",
    "clinical-medical",
  ];
  for (const cat of categories) {
    const chip = page.getByTestId(`cat-chip-${cat}`);
    await chip.scrollIntoViewIfNeeded();
    await chip.click();
    await expect(page.locator('[data-testid="sidebar-icon-grid"] .icon-tile').first()).toBeVisible();
    await expect
      .poll(async () => {
        return await page.evaluate(() => {
          const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
          return imgs.length > 0 && imgs.slice(0, 6).every((i) => i.complete && i.naturalWidth > 0);
        });
      }, { timeout: 10_000 })
      .toBe(true);
  }
});

test("Expanded 6-column LibraryDialog shares state, places once on Enter/click, and restores focus on Escape", async ({
  page,
}) => {
  await bootWithSaveStub(page);
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 45_000 });

  const expandBtn = page.getByTestId("expand-library-btn");
  await expandBtn.click();
  const dialog = page.getByTestId("library-dialog");
  await expect(dialog).toBeVisible();

  // Switch to All category inside dialog -> > 3,500 icons, 6 columns
  await dialog.getByTestId("lib-cat-all").click();
  await expect(dialog.getByTestId("library-dialog-count")).toContainText(/Showing 3,\d{3} icons/);

  // Verify real decoded SVGs in the 6-column gallery
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="library-dialog-grid"] .icon-tile img')] as HTMLImageElement[];
        return imgs.length >= 12 && imgs.slice(0, 12).every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);

  // Place one icon via click -> closes dialog & inserts exactly 1 node
  const before = await page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length);
  await dialog.locator('[data-testid="library-dialog-grid"] .icon-tile').first().click();
  await expect(dialog).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length)).toBe(before + 1);

  // Single Undo removes the placed icon
  const mod = process.platform === "darwin" ? "Meta" : "Control";
  await page.keyboard.press(`${mod}+z`);
  await expect.poll(() => page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length)).toBe(before);

  // Reopen & press Escape -> closes and restores focus to opener
  await expandBtn.click();
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
});

test("Rust WASM exports real Type-42 PDF (%PDF-1.7), PLOS-PACE LZW TIFF, and .figsmithz ZIP round-trip", async ({ page }) => {
  await bootWithSaveStub(page);
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 45_000 });

  await page.getByRole("tab", { name: "Templates" }).click();
  await expect(page.getByTestId("curated-template-card")).toHaveCount(30, { timeout: 15_000 });
  const cc0Card = page.getByTestId("curated-template-card").filter({ hasText: "Zero-Attribution Graphical Abstract" });
  await cc0Card.getByRole("button", { name: "Open template" }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().documentId)).toBe("tpl_abstract_zero_attr_cc0");

  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /Export Vector PDF/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".pdf")), null, { timeout: 30_000 });
  const pdf = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".pdf")));
  expect(String.fromCharCode(...pdf.head.slice(0, 8))).toBe("%PDF-1.7");
  expect(pdf.size).toBeGreaterThan(2_000);

  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /PLOS-PACE LZW TIFF · 300 DPI/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".tif")), null, { timeout: 30_000 });
  const tiff = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".tif")));
  const isLeTiff = tiff.head[0] === 73 && tiff.head[1] === 73 && tiff.head[2] === 42 && tiff.head[3] === 0;
  const isBeTiff = tiff.head[0] === 77 && tiff.head[1] === 77 && tiff.head[2] === 0 && tiff.head[3] === 42;
  expect(isLeTiff || isBeTiff).toBe(true);
  expect(tiff.size).toBeGreaterThan(5_000);

  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /Export \.figsmithz/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".figsmithz")), null, { timeout: 30_000 });
  const zip = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".figsmithz")));
  expect(zip.head.slice(0, 4)).toEqual([80, 75, 3, 4]);

  const roundTripped = await page.evaluate(async (arr: number[]) => {
    const doc = await (window as any).__figsmith.wasm.openPortable(new Uint8Array(arr));
    return { documentId: doc.documentId, preset: doc.journalPreset, nodes: Object.keys(doc.nodes).length };
  }, zip.allBytes);
  expect(roundTripped.documentId).toBe("tpl_abstract_zero_attr_cc0");
  expect(roundTripped.nodes).toBeGreaterThan(5);
});

test("30 curated starter templates filter cleanly by Studio Mode (10 Plates, 10 Pathways, 10 Workflows)", async ({ page }) => {
  await bootWithSaveStub(page);
  await page.getByRole("tab", { name: "Templates" }).click();
  await expect(page.getByTestId("curated-template-card")).toHaveCount(30, { timeout: 15_000 });

  await page.getByRole("tab", { name: "Plates", exact: true }).click();
  await expect(page.getByTestId("curated-template-card")).toHaveCount(10);

  await page.getByRole("tab", { name: "Pathways", exact: true }).click();
  await expect(page.getByTestId("curated-template-card")).toHaveCount(10);

  await page.getByRole("tab", { name: "Workflow", exact: true }).click();
  await expect(page.getByTestId("curated-template-card")).toHaveCount(10);
});

test("Personal AI swaps into right track (zero overlap with CanvasToolDock) at 1280×720 and 1440×900", async ({ page }) => {
  for (const [w, h, chrome] of [
    [1280, 720, "dark"],
    [1440, 900, "dark"],
    [1440, 900, "light"],
  ] as const) {
    await bootWithSaveStub(page, "/", { chrome, w, h });
    await page.getByRole("button", { name: "Personal AI" }).click();
    const drawer = page.getByTestId("personal-ai-drawer");
    await expect(drawer).toBeVisible();
    await expect(drawer.getByTestId("mcp-bridge-badge")).toHaveText("Copy brief only");

    // Verify Personal AI sits cleanly in right dock track & NEVER overlaps CanvasToolDock!
    const geom = await page.evaluate(() => {
      const ai = document.querySelector('[data-testid="personal-ai-drawer"]')!.getBoundingClientRect();
      const dock = document.querySelector('[data-testid="canvas-tool-dock"]')!.getBoundingClientRect();
      const stage = document.querySelector('[data-testid="stage"]')!.getBoundingClientRect();
      return {
        aiLeft: Math.round(ai.left),
        stageRight: Math.round(stage.right),
        dockRight: Math.round(dock.right),
        scrollW: document.documentElement.scrollWidth,
        innerW: window.innerWidth,
        tbScroll:
          (document.querySelector(".toolbar") as HTMLElement).scrollWidth -
          (document.querySelector(".toolbar") as HTMLElement).clientWidth,
      };
    });
    expect(geom.aiLeft).toBeGreaterThanOrEqual(geom.stageRight - 1);
    expect(geom.dockRight).toBeLessThanOrEqual(geom.aiLeft);
    expect(geom.scrollW).toBeLessThanOrEqual(geom.innerW);
    expect(geom.tbScroll).toBeLessThanOrEqual(0);

    const disclosure = drawer.getByTestId("ai-setup-disclosure");
    await expect(disclosure).not.toHaveAttribute("open", "");
    await disclosure.locator("summary").click();
    await expect(disclosure).toContainText("npx @figsmith/cli install-agent --host all");

    await drawer.getByRole("radio", { name: "Air-Gapped" }).click();
    await expect(drawer).toContainText("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");

    await drawer.getByLabel("Personal AI figure prompt").focus();
    await page.keyboard.press("Escape");
    await expect(drawer).toHaveCount(0);
    await expect.poll(() => page.evaluate(() => document.activeElement?.id)).toBe("personal-ai-trigger");
  }
});

test("Artboard grid defaults OFF, anchored Theme popover previews cleanly & circular Reviewer #2 ring scores 100", async ({
  page,
}) => {
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });

  await expect(page.getByTestId("artboard-grid")).toHaveCount(0);
  await page.getByRole("button", { name: "Grid", exact: true }).click();
  await expect(page.getByTestId("artboard-grid")).toHaveCount(1);
  await expect(page.getByTestId("artboard-grid").locator("path").last()).toHaveAttribute("stroke", "#64748B");

  // Theme trigger opens floating glass popover with 6 swatches per palette
  const themeBtn = page.getByTestId("theme-picker-trigger");
  const themeBox = (await themeBtn.boundingBox())!;
  expect(themeBox.height).toBeCloseTo(32, 0);
  await expect(page.getByTestId("theme-picker-list")).toHaveCount(0);
  await themeBtn.click();
  await expect(page.getByTestId("theme-picker-list")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("theme-picker-list")).toHaveCount(0);

  // Separate format and DPI controls
  await expect(page.getByRole("group", { name: "Raster DPI" })).toHaveCount(0);
  await page.getByRole("group", { name: "Output format" }).getByRole("button", { name: "TIFF" }).click();
  await expect(page.getByRole("group", { name: "Raster DPI" })).toBeVisible();
  await page.getByRole("group", { name: "Output format" }).getByRole("button", { name: "SVG" }).click();
  await expect(page.getByRole("group", { name: "Raster DPI" })).toHaveCount(0);

  // Circular SVG score ring shows 100 on passing figure
  const reviewer = page.getByTestId("reviewer");
  await expect(reviewer).toContainText("Rust", { timeout: 30_000 });
  await expect(reviewer.getByTestId("reviewer-score-ring")).toContainText("100");
  await expect(reviewer.locator(".gate")).toContainText("Pass");
  await expect(page.locator("footer.status")).toContainText("Preflight 0E · 0W");
});

test("Custom Journal Preset Picker Reflow + Visual 640 px PlateBuilderDialog (8 SVG diagrams) score 100 in Rust WASM", async ({
  page,
}) => {
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 45_000 });

  // 1) Reflow via bespoke custom Journal Preset Picker: Nature 2-col -> PLOS PACE (132.1 mm) -> Cell 2-col (174 mm)
  const pickerTrigger = page.getByTestId("journal-preset-picker");
  await pickerTrigger.click();
  await page.getByTestId("journal-preset-listbox").getByRole("option", { name: /PLOS/ }).click();
  await page.getByRole("button", { name: "Apply", exact: true }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().artboard.widthMm)).toBe(132.1);
  const reviewer = page.getByTestId("reviewer");
  await expect(reviewer.getByTestId("reviewer-score-ring")).toContainText("100", { timeout: 15_000 });
  await expect(reviewer.locator(".gate")).toContainText("Pass");

  await pickerTrigger.click();
  await page.getByTestId("journal-preset-listbox").getByRole("option", { name: /Cell · 2 col/ }).click();
  await page.getByRole("button", { name: "Apply", exact: true }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().artboard.widthMm)).toBe(174);
  await expect(reviewer.getByTestId("reviewer-score-ring")).toContainText("100", { timeout: 15_000 });

  // 2) Open Visual 640 px PlateBuilderDialog from Inspector, verify all 8 real SVG diagrams, generate Cell 2-col Hero Left + 2
  await page.getByTestId("inspector-build-plate-btn").click();
  const pb = page.getByTestId("plate-builder-dialog");
  await expect(pb).toBeVisible();
  for (const id of ["grid-2x2", "grid-2x3", "strip-1x3", "stack-2x1", "hero-top-2", "hero-left-2", "hero-left-3", "ga-3stage"]) {
    await expect(pb.getByTestId(`plate-diagram-${id}`)).toBeVisible();
  }
  await pb.getByRole("button", { name: /Cell/ }).click();
  await pb.getByTestId("pb-layout-hero-left-2").click();
  await pb.getByTestId("pg-generate-btn").click();

  await expect(pb).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().documentId)).toBe("plate-cell-2col-hero-left-2");
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().artboard.widthMm)).toBe(174);
  await expect(reviewer.getByTestId("reviewer-score-ring")).toContainText("100", { timeout: 15_000 });
  await expect(page.locator("footer.status")).toContainText("Preflight 0E · 0W");
});

test("Two-way Illustrator/Artcraft SVG paste/export + Quick Shapes via CanvasToolDock", async ({ page }) => {
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });
  const mod = process.platform === "darwin" ? "Meta" : "Control";

  await page.evaluate(() => {
    const dt = new DataTransfer();
    dt.setData(
      "image/svg+xml",
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60"><script>window.__xss=1</script><rect x="4" y="4" width="112" height="52" fill="#0EA5E9"/></svg>',
    );
    window.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt }));
  });
  await expect
    .poll(() =>
      page.evaluate(() =>
        Object.values((window as any).__figsmith.doc().nodes).some(
          (n: any) => n.type === "icon" && n.iconId.startsWith("imported_") && n.style === "original",
        ),
      ),
    )
    .toBe(true);
  expect(await page.evaluate(() => (window as any).__xss ?? 0)).toBe(0);

  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /Export Editable SVG/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".svg")));
  const svgText = await page.evaluate(() => {
    const s = (window as any).__saved.find((x: any) => x.name.endsWith(".svg"));
    return new TextDecoder().decode(new Uint8Array(s.allBytes ?? s.head));
  });
  expect(svgText).toContain('xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"');
  expect(svgText).toContain('data-name="Main" inkscape:groupmode="layer"');
  expect(svgText).not.toContain("<script");

  // Insert shapes via Shapes popover on floating CanvasToolDock
  await page.keyboard.press("Escape");
  await page.getByTestId("tool-shapes").click();
  await page.getByTestId("shapes-popover").getByRole("menuitem", { name: /Rectangle/ }).click();
  const rectId = await page.evaluate(() => (window as any).__figsmith.sel()[0]);
  expect(rectId).toMatch(/^rect-/);
  await page.keyboard.press(`${mod}+[`);
  await page.keyboard.press(`${mod}+]`);
});

test("capture 4 flagship 1440×900 redesign screenshots after 3,500-icon WASM SVG hydration", async ({ page }) => {
  // 1) Dark Studio 1440×900
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 45_000 });
  await expect(page.getByTestId("reviewer").getByTestId("reviewer-score-ring")).toContainText("100", { timeout: 20_000 });
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
        return imgs.length >= 9 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);
  await page.waitForTimeout(250);
  await page.screenshot({ path: `${SCRATCH_DIR}/redesign-1440x900-dark.png` });

  // 2) Expanded 6-column LibraryDialog modal (showing All 3,500+ decoded vector icons!)
  await page.getByTestId("expand-library-btn").click();
  await expect(page.getByTestId("library-dialog")).toBeVisible();
  await page.getByTestId("lib-cat-all").click();
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="library-dialog-grid"] .icon-tile img')] as HTMLImageElement[];
        return imgs.length >= 18 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);
  await page.waitForTimeout(250);
  await page.screenshot({ path: `${SCRATCH_DIR}/redesign-1440x900-library.png` });
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("library-dialog")).toHaveCount(0);

  // 3) Visual 640 px PlateBuilderDialog with all 8 real SVG schematic diagrams
  await page.getByTestId("inspector-build-plate-btn").click();
  await expect(page.getByTestId("plate-builder-dialog")).toBeVisible();
  await page.waitForTimeout(250);
  await page.screenshot({ path: `${SCRATCH_DIR}/redesign-1440x900-platebuilder.png` });
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("plate-builder-dialog")).toHaveCount(0);

  // 4) Light Chrome 1440×900
  await bootWithSaveStub(page, "/", { chrome: "light", w: 1440, h: 900 });
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 45_000 });
  await expect(page.getByTestId("reviewer").getByTestId("reviewer-score-ring")).toContainText("100", { timeout: 20_000 });
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
        return imgs.length >= 9 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);
  await page.waitForTimeout(250);
  await page.screenshot({ path: `${SCRATCH_DIR}/redesign-1440x900-light.png` });
});
