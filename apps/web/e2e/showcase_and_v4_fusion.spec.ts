import { expect, test } from "@playwright/test";

test("Dark-First Scientific Drafting Bench Showcase (/showcase/) renders interactive 3D protein, live Reviewer #2 rules, Upgrade Draft, CNS plates & 9 skills with zero errors", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(msg.text());
  });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/showcase/");

  // Dark-first native FigSmith bench + asymmetric hero
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await expect(page.locator("h1")).toContainText("Precision vector studio for publication biology");

  // Interactive 3D Protein Projector + Empirical Volcano + Live Reviewer #2 Rule Inspector
  await expect(page.locator("#protein-stage")).toBeVisible();
  await expect(page.locator("#volcano-stage")).toBeVisible();
  await expect(page.locator("#r2-badge")).toContainText("100 / 100 PASS");

  // Toggle FIG-004 violation -> score drops; Fix all -> returns to 100/100 PASS
  await page.locator(".rule-chip[data-rule='fig004']").click();
  await expect(page.locator("#r2-badge")).toContainText("78 / 100 REVIEW");
  await page.locator("#r2-fix-all").click();
  await expect(page.locator("#r2-badge")).toContainText("100 / 100 PASS");

  // Switch 3D protein render style to Goodsell
  await page.locator("#protein-style button[data-style='goodsell']").click();
  await expect(page.locator("#protein-mode-label")).toContainText("GoodsellSilhouette");

  // Upgrade My Draft split comparator
  await expect(page.locator("#before")).toBeVisible();
  await expect(page.locator("#after")).toBeVisible();
  await expect(page.locator("#compare-slider")).toBeVisible();

  // All 9 agent skills listed in the skill gallery
  const skillCount = await page.locator("#skills li").count();
  expect(skillCount).toBe(9);

  // CNS Fusion Plate Deck tabs switch and point to real V4 fusion templates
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
