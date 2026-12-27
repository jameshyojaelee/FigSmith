import { expect, test } from "@playwright/test";

test("Editorial Showcase Portal (/showcase/) renders interactive hero, Before/After slider, CNS tabs & 9 skills with zero errors", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(msg.text());
  });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/showcase/");

  await expect(page.locator("h1")).toContainText("publication figures");
  await expect(page.locator("svg.anatomy")).toBeVisible();
  await expect(page.locator("#scatter")).toBeVisible();
  await expect(page.locator("#before")).toBeVisible();
  await expect(page.locator("#after")).toBeVisible();
  await expect(page.locator("input[type='range']")).toBeVisible();

  // All 9 agent skills listed in the skill gallery
  const skillCount = await page.locator("#skills li").count();
  expect(skillCount).toBe(9);

  // CNS Proof Gallery tabs switch and point to real V4 fusion templates
  await expect(page.locator("#open")).toHaveAttribute("href", "../?template=v4_fusion_simpson_cell_subtypes");
  await page.locator("#journals [role='tab']").nth(1).click();
  await expect(page.locator("#open")).toHaveAttribute("href", "../?template=v4_fusion_crispr_screen_volcano");
  await page.locator("#journals [role='tab']").nth(2).click();
  await expect(page.locator("#open")).toHaveAttribute("href", "../?template=v4_fusion_cart_survival_km");

  expect(errors).toEqual([]);
});

test("V4 Data + Schematic CNS Fusion template deep-link loads DataBoundPlotNode and scores 100 in Rust WASM", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/?template=v4_fusion_simpson_cell_subtypes");
  await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0, null, { timeout: 30_000 });
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1;
    },
    null,
    { timeout: 45_000 },
  );

  await expect
    .poll(() => page.evaluate(() => (window as any).__figsmith.doc().documentId), { timeout: 15_000 })
    .toBe("v4_fusion_simpson_cell_subtypes");

  const dataPlots = await page.evaluate(() =>
    Object.values((window as any).__figsmith.doc().nodes).filter((n: any) => n.type === "data_plot").length,
  );
  expect(dataPlots).toBe(2);
  await expect(page.getByTestId("ribbon-reviewer-pill")).toContainText("100", { timeout: 25_000 });
});
