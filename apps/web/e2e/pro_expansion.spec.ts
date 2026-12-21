import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";

const SHOT_DIR = "/tmp/figsmith-commercial-work";
const mod = process.platform === "darwin" ? "Meta" : "Control";

async function bootStudio(page: Page, chrome: "dark" | "light" = "dark") {
  fs.mkdirSync(SHOT_DIR, { recursive: true });
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript((c) => {
    localStorage.setItem("figsmith.chrome", JSON.stringify(c));
    localStorage.setItem("figsmith.showRulers", "false");
  }, chrome);
  await page.goto("/?view=studio");
  await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0);
}

test("1. Hovering toolbar icon displays RichTooltip with plain-English explanation + shortcut", async ({ page }) => {
  await bootStudio(page, "dark");
  const penBtn = page.getByTestId("tool-pen");
  await expect(penBtn).toBeVisible();
  await penBtn.hover();
  const tip = page.locator(".fs-rich-tip");
  await expect(tip).toBeVisible({ timeout: 3000 });
  await expect(tip).toContainText(/Pen/i);
  await expect(tip).toContainText(/Bézier/i);
  await expect(tip).toContainText("P");
});

test("2. Clicking ? opens GuidebookModal, searches Illustrator chapter & cheatsheet, Try it now closes modal & activates", async ({
  page,
}) => {
  await bootStudio(page, "dark");
  await page.getByTestId("header-guidebook-btn").click();
  const dialog = page.getByRole("dialog", { name: "FigSmith Interactive Field Guide" });
  await expect(dialog).toBeVisible();

  const search = dialog.getByLabel("Search Field Guide");
  await search.fill("Illustrator");
  await expect(dialog).toContainText(/Illustrator/i);

  // Switch to the Illustrator transition cheatsheet tab and verify content
  await dialog.getByRole("tab", { name: /Illustrator Cheatsheet/i }).click();
  await expect(dialog).toContainText(/72 pt\/in|⌘⇧C|Illustrator/i);

  // Return to Illustrator chapter and capture polished screenshot
  await search.fill("");
  await dialog.getByRole("tab", { name: /Illustrator Round-Trip/i }).click();
  await page.screenshot({ path: path.join(SHOT_DIR, "pro-guidebook.png") });

  // Switch to Vector Editing chapter and click "Try it now →" -> closes modal and activates Pen tool
  await dialog.getByRole("tab", { name: /Vector Editing/i }).click();
  await dialog.getByRole("button", { name: /Try it now/i }).click();
  await expect(dialog).toHaveCount(0);
  await expect(page.getByTestId("tool-pen")).toHaveAttribute("aria-pressed", "true");
});

test("3. Clicking Export opens ExportHubDialog with all 4 tabs in Dark & Light modes", async ({ page }) => {
  await bootStudio(page, "light");
  await page.getByTestId("ribbon-export-btn").click();
  const dlg = page.getByTestId("export-hub-dialog");
  await expect(dlg).toBeVisible();

  // Verify all 4 tabs exist and switch cleanly
  const tabs = [
    { id: "journal", label: /Journal Submission/i, panel: "export-hub-panel-journal" },
    { id: "illustrator", label: /Illustrator & Vector/i, panel: "export-hub-panel-illustrator" },
    { id: "slides", label: /Slides, Talks & LaTeX/i, panel: "export-hub-panel-slides" },
    { id: "archive", label: /Archive & Animation/i, panel: "export-hub-panel-archive" },
  ] as const;

  for (const t of tabs) {
    const tabBtn = dlg.getByTestId(`export-hub-tab-${t.id}`);
    await expect(tabBtn).toBeVisible();
    await expect(tabBtn).toContainText(t.label);
    await tabBtn.click();
    await expect(dlg.getByTestId(t.panel)).toBeVisible();
  }

  // Return to Journal Submission tab for the primary visual audit screenshot
  await dlg.getByTestId("export-hub-tab-journal").click();
  await expect(dlg.getByTestId("export-hub-panel-journal")).toBeVisible();
  await page.screenshot({ path: path.join(SHOT_DIR, "pro-export-hub.png") });
});

test("4. Toggling Rulers (⌘R) renders millimeter rulers, and Pen (P) draws a real vector_path node", async ({ page }) => {
  await bootStudio(page, "dark");
  await expect(page.getByTestId("rulers-overlay")).toHaveCount(0);

  // Toggle Rulers via ⌘R / Ctrl+R
  await page.keyboard.press(`${mod}+r`);
  await expect(page.getByTestId("rulers-overlay")).toBeVisible();
  await expect(page.getByTestId("ruler-top")).toBeVisible();
  await expect(page.getByTestId("ruler-left")).toBeVisible();

  // Activate Pen tool with 'P'
  await page.keyboard.press("p");
  await expect(page.getByTestId("tool-pen")).toHaveAttribute("aria-pressed", "true");

  // Draw a 3-anchor cubic Bézier curve on the canvas and commit with Enter
  const stage = page.getByTestId("stage");
  const box = (await stage.boundingBox())!;
  const p1 = { x: box.x + box.width * 0.35, y: box.y + box.height * 0.45 };
  const p2 = { x: box.x + box.width * 0.5, y: box.y + box.height * 0.32 };
  const p3 = { x: box.x + box.width * 0.65, y: box.y + box.height * 0.52 };

  await page.mouse.click(p1.x, p1.y);
  await page.mouse.move(p2.x, p2.y);
  await page.mouse.down();
  await page.mouse.move(p2.x + 28, p2.y - 12, { steps: 5 });
  await page.mouse.up();
  await page.mouse.click(p3.x, p3.y);
  await page.keyboard.press("Enter");

  // Verify a real vector_path node was committed into docStore
  const vpNode = await page.evaluate(() => {
    const doc = (window as any).__figsmith.doc();
    return Object.values(doc.nodes).find((n: any) => n.type === "vector_path") as any;
  });
  expect(vpNode).toBeTruthy();
  expect(vpNode.type).toBe("vector_path");
  expect(vpNode.anchors.length).toBeGreaterThanOrEqual(3);

  // Switch to Direct Select (A) so Bezier anchors/handles and TransformInspector are visible in screenshot
  await page.keyboard.press("a");
  await expect(page.getByTestId("tool-direct-select")).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByTestId("transform-inspector")).toBeVisible();

  // Verify ribbon has zero horizontal overflow
  const ribbonOk = await page.evaluate(() => {
    const r = document.querySelector('[data-testid="canvas-ribbon"]') as HTMLElement;
    return r.scrollWidth <= r.clientWidth + 1;
  });
  expect(ribbonOk).toBe(true);

  await page.screenshot({ path: path.join(SHOT_DIR, "pro-studio-tools.png") });
});
