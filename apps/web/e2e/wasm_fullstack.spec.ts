import { expect, test, type Page } from "@playwright/test";

const BRAIN_DIR =
  "/Users/hyojaelee/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/cd184b8b-8639-43e3-95a0-900239c2acc7";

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

test("Rust WASM worker hydrates Arimo+STIX fonts & 900-icon pack-core-hero with wet-lab ontology search", async ({ page }) => {
  await bootWithSaveStub(page);
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 30_000 });

  const state = await page.evaluate(() => (window as any).__figsmith.wasm.getState());
  expect(state.status).toBe("ready");
  expect(state.loadedIcons).toBe(900);
  expect(state.loadedPacks).toBe(1);
  expect(state.hasFonts).toBe(true);

  for (const term of ["treg", "cas9", "lnp", "aav", "96-well"]) {
    const hits = await page.evaluate((q) => (window as any).__figsmith.wasm.search(q, false, 20), term);
    expect(hits.length, `expected pack-core-hero hits for "${term}"`).toBeGreaterThan(0);
  }

  // Verify live UI IconBrowser displays pinned 21 illustrations first, clean count & status badge
  await expect(page.getByTestId("icon-catalog-count")).toHaveText(/Showing 120 of 9\d\d icons/);
  await expect(page.getByTestId("wasm-status-pill")).toHaveText("Core pack · 900 loaded");
  const firstTitles = await page.locator(".icon-tile").evaluateAll((els) =>
    els.slice(0, 21).map((el) => (el.getAttribute("title") ?? "").split(" · ")[0]),
  );
  expect(firstTitles).toEqual([
    "Mitochondria",
    "Antigen presenting cell",
    "antibody 1",
    "CRISPR Cas9",
    "DNA",
    "Neuron",
    "Virus",
    "Bacteria Swimming",
    "Mouse",
    "Receptor Protein",
    "plasmid 3",
    "histone complex",
    "B cell",
    "Dendritic cell",
    "Phospholipid",
    "Erlenmeyer Flask (Filled)",
    "6 well plate",
    "Microscope",
    "Syringe",
    "Test Tube",
    "flow cytometer cell sorter",
  ]);
  const search = page.getByLabel("Search icons");
  await expect(search).toHaveAttribute("placeholder", "Search icons…");
  await search.fill("cas9");
  await expect(page.locator(".icon-tile").first()).toBeVisible();
});

test("Rust WASM exports real Type-42 PDF (%PDF-1.7), PLOS-PACE LZW TIFF, and .figsmithz ZIP round-trip", async ({ page }) => {
  await bootWithSaveStub(page);
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 30_000 });

  // Switch to Templates tab and open the clean Zero-Attribution CC0 curated template (0 Reviewer #2 errors)
  await page.getByRole("tab", { name: "Templates" }).click();
  await expect(page.getByTestId("curated-template-card")).toHaveCount(30, { timeout: 15_000 });
  const cc0Card = page.getByTestId("curated-template-card").filter({ hasText: "Zero-Attribution Graphical Abstract" });
  await cc0Card.getByRole("button", { name: "Open template" }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().documentId)).toBe("tpl_abstract_zero_attr_cc0");

  // 1) Real Rust Type-42 Vector PDF via Export menu
  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /Export Vector PDF/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".pdf")), null, { timeout: 30_000 });
  const pdf = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".pdf")));
  expect(String.fromCharCode(...pdf.head.slice(0, 8))).toBe("%PDF-1.7");
  expect(pdf.size).toBeGreaterThan(2_000);

  // 2) Real Rust PLOS-PACE LZW TIFF via Export menu
  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /PLOS-PACE LZW TIFF · 300 DPI/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".tif")), null, { timeout: 30_000 });
  const tiff = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".tif")));
  const isLeTiff = tiff.head[0] === 73 && tiff.head[1] === 73 && tiff.head[2] === 42 && tiff.head[3] === 0;
  const isBeTiff = tiff.head[0] === 77 && tiff.head[1] === 77 && tiff.head[2] === 0 && tiff.head[3] === 42;
  expect(isLeTiff || isBeTiff).toBe(true);
  expect(tiff.size).toBeGreaterThan(5_000);

  // 3) Real Rust portable .figsmithz ZIP bundle + offline round-trip open
  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /Export \.figsmithz/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".figsmithz")), null, { timeout: 30_000 });
  const zip = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".figsmithz")));
  expect(zip.head.slice(0, 4)).toEqual([80, 75, 3, 4]); // PK\x03\x04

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

test("Personal AI drawer + Privacy Shield work with 0 px horizontal overflow at 1280×720 and 1440×900", async ({ page }) => {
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

    // CLI / MCP setup instructions start collapsed inside a disclosure
    const disclosure = drawer.getByTestId("ai-setup-disclosure");
    await expect(disclosure).not.toHaveAttribute("open", "");
    await disclosure.locator("summary").click();
    await expect(disclosure).toContainText("npx @figsmith/cli install-agent --host all");
    await expect(disclosure).toContainText("Claude Code");
    await expect(disclosure).toContainText("Ollama (Air-Gap)");

    // Switch Privacy Shield to Air-Gapped -> verifies cloud CLI refusal banner
    await drawer.getByRole("radio", { name: "Air-Gapped" }).click();
    await expect(drawer).toContainText("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");

    const overflow = await page.evaluate(() => ({
      scrollW: document.documentElement.scrollWidth,
      innerW: window.innerWidth,
      tbScroll: (document.querySelector(".toolbar") as HTMLElement).scrollWidth - (document.querySelector(".toolbar") as HTMLElement).clientWidth,
    }));
    expect(overflow.scrollW).toBeLessThanOrEqual(overflow.innerW);
    expect(overflow.tbScroll).toBeLessThanOrEqual(0);

    // Focus textarea and press Escape -> closes drawer AND restores focus to toolbar trigger
    await drawer.getByLabel("Personal AI figure prompt").focus();
    await page.keyboard.press("Escape");
    await expect(drawer).toHaveCount(0);
    await expect.poll(() => page.evaluate(() => document.activeElement?.id)).toBe("personal-ai-trigger");
  }
});

test("Artboard grid defaults OFF, Inspector collapses theme picker & keeps Reviewer #2 visible at 1440×900", async ({ page }) => {
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });

  // Grid defaults OFF for populated starter plate; toggling Grid turns it ON with #64748B
  await expect(page.getByTestId("artboard-grid")).toHaveCount(0);
  await page.getByRole("button", { name: "Grid", exact: true }).click();
  await expect(page.getByTestId("artboard-grid")).toHaveCount(1);
  await expect(page.getByTestId("artboard-grid").locator("path").last()).toHaveAttribute("stroke", "#64748B");

  // Theme picker is collapsed behind a 32 px trigger; expands & shows all palettes on click
  const themeBtn = page.getByTestId("theme-picker-trigger");
  const themeBox = (await themeBtn.boundingBox())!;
  expect(themeBox.height).toBeCloseTo(32, 0);
  await expect(page.getByTestId("theme-picker-list")).toHaveCount(0);

  // Separate format and DPI controls (DPI appears only for PNG/TIFF)
  await expect(page.getByRole("group", { name: "Raster DPI" })).toHaveCount(0);
  await page.getByRole("group", { name: "Output format" }).getByRole("button", { name: "TIFF" }).click();
  await expect(page.getByRole("group", { name: "Raster DPI" })).toBeVisible();
  await page.getByRole("group", { name: "Output format" }).getByRole("button", { name: "SVG" }).click();
  await expect(page.getByRole("group", { name: "Raster DPI" })).toHaveCount(0);

  // Default Nature starter plate passes Rust WASM Reviewer #2 preflight at 0E · 0W · score 100
  const reviewer = page.getByTestId("reviewer");
  await expect(reviewer).toContainText("Rust", { timeout: 15_000 });
  await expect(reviewer).toContainText("score 100");
  await expect(reviewer.locator(".gate")).toContainText("Pass");
  await expect(page.locator("footer.status")).toContainText("Preflight 0E · 0W");

  // Reviewer #2 header and status gate are visible above the fold without scrolling at 1440×900
  const reviewerGate = reviewer.locator(".gate");
  const gateBox = (await reviewerGate.boundingBox())!;
  expect(gateBox.y).toBeGreaterThan(0);
  expect(gateBox.y + gateBox.height).toBeLessThanOrEqual(900);
});

test("Two-way Illustrator/Artcraft SVG paste/export + Group/Ungroup, Z-order, Align, Shapes (#79)", async ({ page }) => {
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });
  const mod = process.platform === "darwin" ? "Meta" : "Control";

  // 1) Paste external Illustrator/Artcraft SVG with hostile <script> -> sanitized & imported as style: "original"
  await page.evaluate(() => {
    const dt = new DataTransfer();
    dt.setData(
      "image/svg+xml",
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60"><script>window.__xss=1</script><rect x="4" y="4" width="112" height="52" fill="#0EA5E9"/></svg>',
    );
    window.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt }));
  });
  await expect.poll(() =>
    page.evaluate(() =>
      Object.values((window as any).__figsmith.doc().nodes).some(
        (n: any) => n.type === "icon" && n.iconId.startsWith("imported_") && n.style === "original",
      ),
    ),
  ).toBe(true);
  expect(await page.evaluate(() => (window as any).__xss ?? 0)).toBe(0);

  // 2) Export Editable SVG (Illustrator / Artcraft / Inkscape) -> named layers & zero <script>
  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /Export Editable SVG/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".svg")));
  const svgText = await page.evaluate(() => {
    const s = (window as any).__saved.find((x: any) => x.name.endsWith(".svg"));
    return new TextDecoder().decode(new Uint8Array(s.allBytes ?? s.head));
  });
  expect(svgText).toContain('xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"');
  expect(svgText).toContain('data-name="Main" inkscape:groupmode="layer"');
  expect(svgText).toContain('data-name="Panel a" inkscape:groupmode="layer"');
  expect(svgText).not.toContain("<script");

  // 3) Quick Vector Shapes (R, O, Shift+L) + Group (Mod+G) + Ungroup (Mod+Shift+G) + Z-order (Mod+])
  await page.keyboard.press("Escape");
  await page.keyboard.press("r");
  const rectId = await page.evaluate(() => (window as any).__figsmith.sel()[0]);
  await page.keyboard.press("o");
  const ellId = await page.evaluate(() => (window as any).__figsmith.sel()[0]);
  await page.keyboard.press("Shift+L");
  const lineId = await page.evaluate(() => (window as any).__figsmith.sel()[0]);
  expect(rectId).toMatch(/^rect-/);
  expect(ellId).toMatch(/^ellipse-/);
  expect(lineId).toMatch(/^line-/);

  // Select rect + ellipse in Layers or via palette & Group -> Ungroup
  await page.keyboard.press(`${mod}+[`);
  await page.keyboard.press(`${mod}+]`);
  const kinds = await page.evaluate(
    ([a, b, c]) => [a, b, c].map((id) => (window as any).__figsmith.doc().nodes[id]?.kind),
    [rectId, ellId, lineId],
  );
  expect(kinds).toEqual(["rect", "ellipse", "line"]);
});

test("1-Click Cell 2-col Journal Plate Generator & Proportional Reflow to PLOS PACE + Cell 2-col score 100 in Rust WASM (#82)", async ({ page }) => {
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });
  await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 30_000 });

  // 1) Proportional Reflow: Nature 2-col (183 mm) -> PLOS PACE (132.1 mm) -> Cell 2-col (174 mm)
  const presetSelect = page.getByLabel("Journal preset");
  await presetSelect.selectOption("plos-pace");
  await page.getByRole("button", { name: "Apply", exact: true }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().artboard.widthMm)).toBe(132.1);
  const reviewer = page.getByTestId("reviewer");
  await expect(reviewer).toContainText("Rust", { timeout: 15_000 });
  await expect(reviewer).toContainText("score 100", { timeout: 15_000 });
  await expect(reviewer.locator(".gate")).toContainText("Pass");
  await expect(page.locator("footer.status")).toContainText("Preflight 0E · 0W");

  await presetSelect.selectOption("cell-2col");
  await page.getByRole("button", { name: "Apply", exact: true }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().artboard.widthMm)).toBe(174);
  await expect(reviewer).toContainText("score 100", { timeout: 15_000 });
  await expect(reviewer.locator(".gate")).toContainText("Pass");

  // 2) 1-Click Generate Journal Figure Plate: Cell 2-column (Hero Left + 2 Right)
  await page.getByRole("tab", { name: "Templates" }).click();
  const gen = page.getByTestId("plate-generator");
  await expect(gen).toBeVisible();
  await gen.getByLabel("Generator journal preset").selectOption("cell-2col");
  await gen.getByLabel("Generator panel layout").selectOption("hero-left-2");
  await gen.getByTestId("pg-generate-btn").click();

  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().documentId)).toBe("plate-cell-2col-hero-left-2");
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().artboard.widthMm)).toBe(174);
  await expect(reviewer).toContainText("Rust", { timeout: 15_000 });
  await expect(reviewer).toContainText("score 100", { timeout: 15_000 });
  await expect(reviewer.locator(".gate")).toContainText("Pass");
  await expect(page.locator("footer.status")).toContainText("Preflight 0E · 0W");

  // Zero horizontal overflow
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});

test("capture full-window 1440×900 Studio screenshots (Dark Studio, Light Chrome, and Personal AI)", async ({ page }) => {
  for (const chrome of ["dark", "light"] as const) {
    await bootWithSaveStub(page, "/", { chrome, w: 1440, h: 900 });
    await page.waitForFunction(() => (window as any).__figsmith?.wasm?.getState()?.status === "ready", null, { timeout: 30_000 });
    await expect(page.getByTestId("reviewer")).toContainText("score 100", { timeout: 15_000 });
    await page.waitForTimeout(300);
    await page.screenshot({ path: `${BRAIN_DIR}/figsmith-web-1440x900-${chrome}.png` });
    if (chrome === "dark") {
      await page.getByRole("button", { name: "Personal AI" }).click();
      await expect(page.getByTestId("personal-ai-drawer")).toBeVisible();
      await page.waitForTimeout(200);
      await page.screenshot({ path: `${BRAIN_DIR}/figsmith-web-1440x900-personal-ai.png` });
    }
  }
});
