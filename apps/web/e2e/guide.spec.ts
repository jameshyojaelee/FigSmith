import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test } from "@playwright/test";

const __dirname = dirname(fileURLToPath(import.meta.url));
const HAS_STAGED_GUIDE_MEDIA = existsSync(
  join(__dirname, "..", "dist", "guide", "media", "demo-reviewer2-autofix.webp"),
);

const REQUIRED_ANCHORS = [
  "#ch-quickstart",
  "#ch-bioprimitives",
  "#ch-journals",
  "#ch-reviewer",
  "#ch-interop",
  "#ch-motion",
  "#ch-ai-mcp",
  "#ch-reference",
  "#cheatsheet",
];

test("Interactive Guide Book (/guide/) renders hero artboard, media theater, labs, reader drawer, spotlight, and zero overflow across desktop & mobile", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(`pageerror: ${String(e)}`));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.push(`console.error: ${msg.text()}`);
  });

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/guide/", { waitUntil: "networkidle" });

  // Verify all mandatory deep-link anchors exist
  for (const anchor of REQUIRED_ANCHORS) {
    await expect(page.locator(anchor)).toBeAttached();
  }

  // Verify links to Web Studio, Showcase, and Download Portal resolve cleanly
  await expect(page.locator('header a[href="../"]')).toBeVisible();
  await expect(page.locator('header a[href="../showcase/"]')).toBeVisible();
  await expect(page.locator('header a[href="../download/"]')).toBeVisible();

  // Verify Hero physical-mm artboard modes, CVD simulation, and loupe
  const artboard = page.locator("#hero-artboard");
  await expect(artboard.locator("[data-artboard-canvas]")).toBeVisible();
  await artboard.locator('[data-artboard-mode="dna"]').click();
  await expect(artboard.locator("[data-artboard-readout]")).toContainText("130°");
  await artboard.locator('[data-artboard-mode="cvd"]').click();
  await artboard.locator('[data-artboard-cvd="deuteranopia"]').click();
  await expect(artboard.locator("[data-artboard-readout]")).toContainText("Deuteranopia");
  await artboard.locator("[data-artboard-loupe-btn]").click();
  await expect(artboard.locator("[data-artboard-loupe]")).toBeVisible();
  await artboard.locator("[data-artboard-loupe-btn]").click();
  await expect(artboard.locator("[data-artboard-loupe]")).toBeHidden();

  // Verify Video & Feature Animation Reel Theater clip switch (leads with MP4, not outdated poster)
  await expect(page.locator("#guide-theater-screen video source")).toHaveAttribute(
    "src",
    "./media/figsmith-guide-walkthrough.mp4",
  );
  await page.locator('#guide-theater-rail [data-reel-id="reviewer"]').click();
  await expect(page.locator("#guide-theater-screen img")).toHaveAttribute(
    "src",
    HAS_STAGED_GUIDE_MEDIA
      ? "./media/demo-reviewer2-autofix.webp"
      : /^data:image\/svg\+xml,/,
  );

  // Verify Quickstart 4-surface switcher
  await page.locator('#quickstart-tabs button[data-qs-id="mcp"]').click();
  await expect(page.locator("#qs-code")).toContainText("install-agent");

  // Verify Pipeline scaling & 1-line JSON diff demos mounted
  await expect(page.locator('#pipeline-demos [data-demo="scaling"] canvas')).toHaveCount(2);
  await expect(page.locator('#pipeline-demos [data-demo="diff"] svg')).toBeVisible();

  // Verify Reviewer #2 Preflight Lab honest dual fix buttons
  const labBadge = page.locator("#lab-badge");
  await expect(labBadge).toContainText("50 / 100 BLOCKED");

  // Auto --fix repairs ONLY FIG-001 (50 -> 60 BLOCKED; 4 author findings remain)
  await page.locator("#lab-fix-auto").click();
  await expect(labBadge).toContainText("60 / 100 BLOCKED", { timeout: 5_000 });
  await expect(page.locator("#lab-fix-note")).toContainText("author");

  // Apply all fixes (auto + author) steps score cleanly to 100 / 100 PASS
  await page.locator("#lab-fix-all").click();
  await expect(labBadge).toContainText("100 / 100 PASS", { timeout: 10_000 });

  // Verify Reader Drawer open, surface switch (Studio -> CLI -> MCP -> JSON), and close
  await page.locator('#wt-grid [data-open-walkthrough="wt-bilayer-gpcr"]').click();
  const drawer = page.locator("#reader-backdrop");
  await expect(drawer).toHaveClass(/open/);
  await page.locator('#reader-mode-tabs button[data-mode="mcp"]').click();
  await expect(page.locator("#reader-content")).toContainText("draw_membrane");
  await page.locator('#reader-mode-tabs button[data-mode="json"]').click();
  await expect(page.locator("#reader-content")).toContainText("thicknessMm");
  await page.locator("#reader-close").click();
  await expect(drawer).not.toHaveClass(/open/);

  // Verify 8-Track Validation Explorer
  await page.locator('#track-list button[data-track-id="track7"]').click();
  await expect(page.locator("#track-headline")).toContainText("98.0%");

  // Verify Reference Catalog tabs (including all 38 MCP tools & 18 presets)
  await page.locator('#ref-tabs button[data-ref-tab="mcp"]').click();
  await expect(page.locator("#ref-grid .ref-item")).toHaveCount(38);
  await page.locator('#ref-tabs button[data-ref-tab="presets"]').click();
  await expect(page.locator("#ref-grid .ref-item")).toHaveCount(18);
  await page.locator('#ref-tabs button[data-ref-tab="rules"]').click();
  await expect(page.locator("#ref-grid .ref-item")).toHaveCount(15);

  // Verify Spotlight Search modal (Cmd/Ctrl+K)
  await page.locator("#spotlight-trigger").click();
  await expect(page.locator("#spotlight-backdrop")).toHaveClass(/open/);
  await page.locator("#spotlight-input").fill("FIG-013");
  await expect(page.locator("#spotlight-results")).toContainText("FIG-013");
  await page.keyboard.press("Escape");
  await expect(page.locator("#spotlight-backdrop")).not.toHaveClass(/open/);

  // Check 0px horizontal overflow across viewports in both light & dark themes
  const viewports = [
    { width: 1440, height: 900 },
    { width: 1280, height: 720 },
    { width: 375, height: 812 },
  ];
  for (const theme of ["light", "dark"] as const) {
    await page.evaluate((t) => document.documentElement.setAttribute("data-theme", t), theme);
    for (const vp of viewports) {
      await page.setViewportSize(vp);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `Overflow in ${theme} at ${vp.width}x${vp.height}`).toBeLessThanOrEqual(0);
    }
  }

  // Verify cross-page links to ../, ../showcase/, and ../download/ respond 200
  for (const rel of ["/", "/showcase/", "/download/"]) {
    const res = await page.request.get(rel);
    expect(res.status(), `GET ${rel}`).toBe(200);
  }

  expect(errors).toEqual([]);
});
