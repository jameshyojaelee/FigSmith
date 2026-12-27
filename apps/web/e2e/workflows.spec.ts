import { readFileSync } from "node:fs";
import { expect, test, type Download, type Page } from "@playwright/test";

async function boot(page: Page, url = "/?view=studio") {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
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
            png: b.type === "image/png" ? b : null,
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
});

test("Export SVG (physical mm + credits) and PNG (exact pixels + pHYs) via Ribbon Export CTA", async ({ page }) => {
  await boot(page, "/?template=cart-synapse");
  await page.getByTestId("ribbon-export-btn").click();
  await expect(page.getByTestId("export-hub-dialog")).toBeVisible();
  await page.getByTestId("export-btn-svg").click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".svg")));
  const svg = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".svg")).text as string);
  expect(svg).toContain('width="183mm" height="100mm" viewBox="0 0 183 100"');
  expect(svg).toContain("figsmith:credits");
  expect(svg).toContain("CC-BY-3.0");
  expect(svg).not.toContain("<script");
  expect(svg).not.toContain("foreignObject");
  expect((svg.match(/<tspan/g) ?? []).length).toBeGreaterThan(10);

  await page.getByTestId("export-png-dpi").getByRole("radio", { name: "300" }).click();
  await page.getByTestId("export-btn-png").click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".png")), null, { timeout: 30_000 });
  const png = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".png")));
  expect(png.bytes.slice(0, 8)).toEqual([137, 80, 78, 71, 13, 10, 26, 10]);
  const width = (png.bytes[16] << 24) | (png.bytes[17] << 16) | (png.bytes[18] << 8) | png.bytes[19];
  const height = (png.bytes[20] << 24) | (png.bytes[21] << 16) | (png.bytes[22] << 8) | png.bytes[23];
  expect([width, height]).toEqual([Math.round((183 * 300) / 25.4), Math.round((100 * 300) / 25.4)]);
  expect(String.fromCharCode(...png.bytes.slice(37, 41))).toBe("pHYs");
});

test("Mixed library exports include one credit file named after the saved figure", async ({ page }) => {
  await boot(page);
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1;
    },
    null,
    { timeout: 45_000 },
  );
  await page.getByTestId("header-new-tab-btn").click();
  const place = async (id: string) => {
    await page.getByLabel("Search icons").fill(id);
    const tile = page.locator(`[data-icon-id="${id}"]`);
    await expect
      .poll(() => tile.locator("img").evaluate((img: HTMLImageElement) => img.naturalWidth), { timeout: 15_000 })
      .toBeGreaterThan(0);
    await tile.click();
  };
  const downloads: Download[] = [];
  page.on("download", (file) => downloads.push(file));
  const hub = page.getByTestId("export-hub-dialog");
  const svg = hub.getByTestId("export-btn-svg");
  const manual = hub.getByRole("button", { name: "Download credits" });

  await place("fs_ed_clin_serology_seroconversion_titer");
  await page.getByTestId("ribbon-export-btn").click();
  await expect(hub.getByTestId("export-hub-attribution-summary")).toContainText("CC0");
  await expect(manual).toHaveCount(0);
  await svg.click();
  await expect(hub.getByTestId("export-hub-feedback")).toContainText("Exported");
  await page.keyboard.press("Escape");

  await place("bioicons_servier_servier_antibody_1");
  await page.getByTestId("ribbon-export-btn").click();
  await expect(hub.getByTestId("export-hub-attribution-summary")).toContainText("1 Attributed Asset");
  await page.evaluate(() => {
    const picker = (window as any).showSaveFilePicker;
    (window as any).showSaveFilePicker = async (opts: { suggestedName: string }) => ({
      ...(await picker(opts)),
      name: "Review copy.svg",
    });
  });
  await svg.click();
  await expect(hub.getByTestId("export-hub-feedback")).toContainText("Exported");
  expect(await page.evaluate(() => (window as any).__saved[1].text)).toContain("CC-BY-3.0");
  await expect.poll(() => downloads.map((d) => d.suggestedFilename())).toEqual(["Review copy.svg.ATTRIBUTION.md"]);
  const ledger = readFileSync(await downloads[0].path(), "utf8");
  expect(ledger).toContain("CC-BY-3.0 Strict Attribution Notice");
  expect(ledger).toContain("antibody 1 | Servier | https://raw.githubusercontent.com/");
  expect(ledger).toContain("https://creativecommons.org/licenses/by/3.0/");
  expect(ledger).not.toContain("seroconversion titer");

  await page.evaluate(() => {
    (window as any).showSaveFilePicker = async () => { throw new DOMException("Cancelled", "AbortError"); };
  });
  await svg.click();
  await expect(svg).toBeEnabled();
  await expect(hub.getByTestId("export-hub-feedback")).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__saved.length)).toBe(2);

  await page.evaluate(() => { delete (window as any).showSaveFilePicker; });
  await hub.getByTestId("export-btn-eps").click();
  await expect.poll(() => downloads.length).toBe(3);
  const names = downloads.slice(1).map((d) => d.suggestedFilename()).sort();
  expect(names[0]).toMatch(/\.eps$/);
  expect(names[1]).toBe(`${names[0]}.ATTRIBUTION.md`);

  // Browsers may block a second automatic download. The manual copy must match.
  const copy = page.waitForEvent("download");
  await manual.click();
  expect(readFileSync(await (await copy).path(), "utf8")).toBe(ledger);
});

test("Export Hub PNG transparency preserves white artwork and clears only the background", async ({ page }) => {
  await boot(page);
  await page.getByTestId("header-new-tab-btn").click();
  await page.getByTestId("tool-shapes").click();
  await page.getByTestId("shapes-popover").getByRole("menuitem", { name: /Rectangle/ }).click();
  await page.evaluate(() => {
    const f = (window as any).__figsmith;
    const rect = f.doc().nodes[f.sel()[0]];
    f.docStore.commit([{ op: "put", node: { ...rect, fill: "#FFFFFF" } }], "White rectangle");
  });
  await page.getByTestId("ribbon-export-btn").click();
  await page.getByTestId("export-png-dpi").getByRole("radio", { name: "300" }).click();

  for (const background of ["White", "Transparent"]) {
    await page.getByTestId("export-png-bg").getByRole("radio", { name: background }).click();
    await page.getByTestId("export-btn-png").click();
    await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.png));
    const pixels = await page.evaluate(async () => {
      const saved = (window as any).__saved.splice(0).find((s: any) => s.png);
      const image = await createImageBitmap(saved.png);
      const ctx = document.createElement("canvas").getContext("2d")!;
      ctx.canvas.width = image.width;
      ctx.canvas.height = image.height;
      ctx.drawImage(image, 0, 0);
      image.close();
      const sample = (x: number, y: number) => Array.from(ctx.getImageData(x, y, 1, 1).data);
      return { corner: sample(0, 0), center: sample(ctx.canvas.width / 2, ctx.canvas.height / 2) };
    });
    expect(pixels.center).toEqual([255, 255, 255, 255]);
    expect(pixels.corner[3]).toBe(background === "Transparent" ? 0 : 255);
  }
});

test("Header Search commands / ⌘K applies Okabe-Ito color harmony as one undoable step", async ({ page }) => {
  await boot(page);
  await page.getByTestId("header-command-search").click();
  await page.keyboard.type("okabe");
  await page.keyboard.press("Enter");
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().theme.paletteId)).toBe("okabe-ito");
  await page.keyboard.press(`${mod}+z`);
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().theme.paletteId)).toBe("editorial");
  await page.keyboard.press(`${mod}+Shift+z`);
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().theme.paletteId)).toBe("okabe-ito");
});

test("Left library searches shaded art only, CC0/PD filter works, and hover/focus opens AssetPreview", async ({ page }) => {
  await boot(page);
  const search = page.getByLabel("Search icons");
  await search.fill("antibody");
  await expect
    .poll(async () => {
      const labels = await page.locator(".icon-tile").evaluateAll((els) => els.map((e) => e.getAttribute("aria-label") ?? ""));
      return labels.some((t) => /antibody/i.test(t) && t.includes("BY"));
    })
    .toBe(true);

  await page.getByRole("button", { name: "Zero-Attribution · CC0/PD only" }).click();
  await search.fill("mouse");
  await expect
    .poll(async () => {
      const labels = await page.locator(".icon-tile").evaluateAll((els) => els.map((e) => e.getAttribute("aria-label") ?? ""));
      return labels.length > 0 && labels.every((t) => /\b(CC0|PD|US Gov PD)$/.test(t));
    })
    .toBe(true);

  await page.locator(".icon-tile").first().focus();
  await expect(page.getByTestId("asset-preview-card")).toBeVisible();
});

test("Draw a membrane with M, verify Design tab opens automatically, nudge, and delete with undo", async ({ page }) => {
  await boot(page, "/?template=intracellular-signaling");
  const before = await page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length);
  const box = (await page.getByTestId("stage").boundingBox())!;
  await page.keyboard.press("m");
  await expect(page.getByTestId("tool-membrane")).toHaveAttribute("aria-pressed", "true");
  await page.mouse.move(box.x + 120, box.y + 120);
  await page.mouse.down();
  await page.mouse.move(box.x + 420, box.y + 130, { steps: 6 });
  await page.mouse.up();
  await expect
    .poll(() => page.evaluate(() => Object.values((window as any).__figsmith.doc().nodes).filter((n: any) => n.type === "parametric_membrane").length))
    .toBe(2);
  await expect(page.getByTestId("inspector-tab-design")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("design-membrane")).toBeVisible();

  const id = await page.evaluate(() => (window as any).__figsmith.sel()[0]);
  const x0 = await page.evaluate((i) => (window as any).__figsmith.doc().nodes[i].originMm[0], id);
  await page.keyboard.press("Shift+ArrowRight");
  await expect.poll(() => page.evaluate((i) => (window as any).__figsmith.doc().nodes[i].originMm[0], id)).toBeCloseTo(x0 + 1, 3);
  await page.keyboard.press("Backspace");
  await expect.poll(() => page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length)).toBe(before);
  await page.keyboard.press(`${mod}+z`);
  await expect.poll(() => page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length)).toBe(before + 1);
});

test("Design tab edits text size, Reviewer #2 sheet flags SMALL_TYPE and 1-click Fix clears it", async ({ page }) => {
  await boot(page, "/?template=drug-mechanism");
  const tid = await page.evaluate(() => {
    const f = (window as any).__figsmith;
    const t = Object.values(f.doc().nodes).find((n: any) => n.type === "text") as any;
    f.studio.set({ selection: [t.id] });
    return t.id;
  });

  await expect(page.getByTestId("design-typography")).toBeVisible();
  const size = page.getByLabel("Size", { exact: true });
  await size.fill("4");
  await size.press("Enter");

  // Open unified Reviewer #2 Sheet via Ribbon score pill
  await page.getByTestId("ribbon-reviewer-pill").click();
  const sheet = page.getByTestId("reviewer");
  await expect(sheet).toBeVisible();
  const row = sheet.locator(".finding", { hasText: "SMALL_TYPE" });
  await expect(row).toBeVisible();
  await row.getByRole("button", { name: "Fix" }).click();
  await expect(sheet.locator(".finding", { hasText: "SMALL_TYPE" })).toHaveCount(0);

  // Switch to Credits tab in the same Reviewer #2 sheet
  await sheet.getByRole("tab", { name: /Credits/ }).click();
  await expect(sheet).toContainText("Servier Medical Art");

  // Escape closes sheet
  await page.keyboard.press("Escape");
  await expect(sheet).toHaveCount(0);
  expect(tid).toBeTruthy();
});
