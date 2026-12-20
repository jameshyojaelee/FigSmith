import { expect, test, type Page } from "@playwright/test";

// Stub the File System Access API so Save/Export write into memory we can inspect.
async function boot(page: Page, url = "/") {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    localStorage.setItem("figsmith.started", "true");
    (window as any).__saved = [];
    (window as any).showSaveFilePicker = async (opts: { suggestedName: string }) => ({
      name: opts.suggestedName,
      getFile: async () => new File([], opts.suggestedName),
      createWritable: async () => ({
        write: async (b: Blob) => {
          const buf = new Uint8Array(await b.arrayBuffer());
          (window as any).__saved.push({
            name: opts.suggestedName,
            bytes: Array.from(buf.slice(0, 64)),
            text:
              b.type.includes("svg") || opts.suggestedName.endsWith(".figsmith")
                ? new TextDecoder().decode(buf)
                : null,
            size: buf.length,
          });
        },
        close: async () => undefined,
      }),
    });
  });
  await page.goto(url);
  await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0);
}
const mod = process.platform === "darwin" ? "Meta" : "Control";

test("Save writes canonical .figsmith JSON that matches the in-memory scene", async ({ page }) => {
  await boot(page);
  await page.keyboard.press(`${mod}+s`);
  await page.waitForFunction(() => (window as any).__saved.length > 0);
  const saved = await page.evaluate(() => (window as any).__saved[0]);
  expect(saved.name).toMatch(/\.figsmith$/);
  expect(saved.text.startsWith('{\n  "artboard": {')).toBe(true);
  expect(saved.text.endsWith("}\n")).toBe(true);
  const same = await page.evaluate((t) => {
    const sort = (v: any): any =>
      Array.isArray(v)
        ? v.map(sort)
        : v && typeof v === "object"
          ? Object.fromEntries(Object.keys(v).sort().map((k) => [k, sort(v[k])]))
          : v;
    return JSON.stringify(sort(JSON.parse(t))) === JSON.stringify(sort((window as any).__figsmith.doc()));
  }, saved.text);
  expect(same).toBe(true);
  await expect(page.getByTestId("doc-status-pill")).toHaveText("Saved");
});

test("Export SVG (physical mm + credits) and PNG (exact pixels + pHYs) through the bridge", async ({ page }) => {
  await boot(page, "/?template=cart-tcr");
  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /Export (?:Editable )?SVG/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".svg")));
  const svg = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".svg")).text as string);
  expect(svg).toContain('width="183mm" height="120mm" viewBox="0 0 183 120"');
  expect(svg).toContain("figsmith:credits");
  expect(svg).toContain("CC-BY-3.0");
  expect(svg).not.toContain("<script");
  expect(svg).not.toContain("foreignObject");
  expect((svg.match(/<tspan/g) ?? []).length).toBeGreaterThan(10);
  await page.getByRole("button", { name: "Export" }).click();
  await page.getByRole("menuitem", { name: /PNG · 300 DPI/ }).click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".png")), null, { timeout: 30_000 });
  const png = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".png")));
  expect(png.bytes.slice(0, 8)).toEqual([137, 80, 78, 71, 13, 10, 26, 10]);
  const width = (png.bytes[16] << 24) | (png.bytes[17] << 16) | (png.bytes[18] << 8) | png.bytes[19];
  const height = (png.bytes[20] << 24) | (png.bytes[21] << 16) | (png.bytes[22] << 8) | png.bytes[23];
  expect([width, height]).toEqual([Math.round((183 * 300) / 25.4), Math.round((120 * 300) / 25.4)]);
  expect(String.fromCharCode(...png.bytes.slice(37, 41))).toBe("pHYs");
});

test("Command palette applies Okabe-Ito theme as one undoable step", async ({ page }) => {
  await boot(page);
  await page.keyboard.press(`${mod}+k`);
  await page.keyboard.type("okabe");
  await page.keyboard.press("Enter");
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().theme.paletteId)).toBe("okabe-ito");
  await page.keyboard.press(`${mod}+z`);
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().theme.paletteId)).toBe("editorial");
  await page.keyboard.press(`${mod}+Shift+z`);
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().theme.paletteId)).toBe("okabe-ito");
});

test("icon search uses ontology synonyms, Zero-Attribution excludes CC-BY, and hover opens AssetPreview", async ({ page }) => {
  await boot(page);
  const search = page.getByLabel("Search icons");
  await search.fill("CAR-T");
  await expect(page.locator(".icon-tile").first()).toBeVisible();
  await search.fill("antibody");
  await expect(page.locator(".icon-tile").first()).toBeVisible();
  const allLabels = await page.locator(".icon-tile").evaluateAll((els) => els.map((e) => e.getAttribute("aria-label") ?? ""));
  expect(allLabels.some((t) => t.includes("BY"))).toBe(true);

  await page.getByLabel("Zero-Attribution · CC0/PD only").check();
  await expect.poll(async () => {
    const labels = await page.locator(".icon-tile").evaluateAll((els) => els.map((e) => e.getAttribute("aria-label") ?? ""));
    return labels.length > 0 && labels.every((t) => /\b(CC0|PD|US Gov PD)$/.test(t));
  }).toBe(true);

  // Focus tile opens 264 px floating AssetPreview immediately without sticky footer
  await page.locator(".icon-tile").first().focus();
  await expect(page.getByTestId("asset-preview-card")).toBeVisible();
});

test("draw a membrane with M, verify SelectionBar appears, nudge, and delete with undo", async ({ page }) => {
  await boot(page, "/?template=crispr-timeline");
  const before = await page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length);
  const box = (await page.getByTestId("stage").boundingBox())!;
  await page.keyboard.press("m");
  await expect(page.getByTestId("tool-membrane")).toHaveAttribute("aria-pressed", "true");
  await page.mouse.move(box.x + 120, box.y + 120);
  await page.mouse.down();
  await page.mouse.move(box.x + 420, box.y + 130, { steps: 6 });
  await page.mouse.up();
  await expect.poll(() => page.evaluate(() => Object.values((window as any).__figsmith.doc().nodes).filter((n: any) => n.type === "parametric_membrane").length)).toBe(1);
  await expect(page.getByTestId("selection-bar")).toBeVisible();
  const id = await page.evaluate(() => (Object.values((window as any).__figsmith.doc().nodes).find((n: any) => n.type === "parametric_membrane") as any).id);
  const x0 = await page.evaluate((i) => (window as any).__figsmith.doc().nodes[i].originMm[0], id);
  await page.keyboard.press("Shift+ArrowRight");
  await expect.poll(() => page.evaluate((i) => (window as any).__figsmith.doc().nodes[i].originMm[0], id)).toBeCloseTo(x0 + 1, 3);
  await page.keyboard.press("Backspace");
  await expect.poll(() => page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length)).toBe(before);
  await page.keyboard.press(`${mod}+z`);
  await expect.poll(() => page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length)).toBe(before + 1);
});

test("Reviewer #2 click-to-focus selects the offending node", async ({ page }) => {
  await boot(page);
  await page.evaluate(() => {
    const f = (window as any).__figsmith;
    const t = Object.values(f.doc().nodes).find((n: any) => n.type === "text") as any;
    (window as any).__tid = t.id;
  });
  const tid = await page.evaluate(() => (window as any).__tid);
  await page.getByRole("tab", { name: "Layers" }).click();
  await page.getByRole("button", { name: new RegExp(`^${tid} ·`) }).first().click();
  const size = page.getByLabel("Size", { exact: true });
  await size.fill("4");
  await size.press("Enter");
  const row = page.getByTestId("reviewer").locator(".finding", { hasText: "SMALL_TYPE" });
  await expect(row).toBeVisible();
  await page.keyboard.press("Escape");
  await row.click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.sel())).toEqual([tid]);
  await row.getByRole("button", { name: "Fix" }).click();
  await expect(page.getByTestId("reviewer").locator(".finding", { hasText: "SMALL_TYPE" })).toHaveCount(0);
});
