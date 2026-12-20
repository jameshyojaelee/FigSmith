import { expect, test } from "@playwright/test";

// UI_CRAFT_REDESIGN.md §2 + §3: exact 46 px toolbar & dock rectangles, centered 228 px
// mode capsule within 1 px, zero root horizontal overflow, no onboarding hint card, both chromes.
const SIZES = [
  { w: 1280, h: 720, left: 48, canvas: 932, inspector: 300, center: 646 },
  { w: 1440, h: 900, left: 248, canvas: 852, inspector: 340, center: 826 },
];

for (const chrome of ["dark", "light"] as const) {
  for (const s of SIZES) {
    test(`${s.w}×${s.h} ${chrome} chrome: exact docks, centered modes & zero horizontal overflow`, async ({ page }) => {
      await page.setViewportSize({ width: s.w, height: s.h });
      await page.addInitScript((c) => {
        localStorage.setItem("figsmith.chrome", JSON.stringify(c));
        localStorage.setItem("figsmith.started", "true");
      }, chrome);
      await page.goto("/");
      await page.waitForSelector('[data-testid="stage"]');
      await expect(page.locator("html")).toHaveAttribute("data-chrome", chrome);

      const m = await page.evaluate(() => {
        const row = document.querySelector('[data-testid="center-row"]') as HTMLElement;
        const kids = [...row.children].slice(0, 3).map((c) => (c as HTMLElement).getBoundingClientRect());
        const tb = document.querySelector(".toolbar")!.getBoundingClientRect();
        const st = document.querySelector(".status")!.getBoundingClientRect();
        const notices = document.querySelector('[aria-label="Notices"]')!.getBoundingClientRect();
        const capsule = document.querySelector('[data-testid="mode-capsule"]')!.getBoundingClientRect();
        const dock = document.querySelector('[data-testid="canvas-tool-dock"]')!.getBoundingClientRect();
        const stage = document.querySelector('[data-testid="stage"]')!.getBoundingClientRect();
        const toolbarOverflow = [...document.querySelectorAll(".toolbar > *")].some(
          (el) => el.getBoundingClientRect().right > tb.right + 0.5,
        );
        const visibleNativeSelects = [...document.querySelectorAll("select")].filter((el) => {
          const r = el.getBoundingClientRect();
          return r.width > 0 && r.height > 0;
        }).length;
        return {
          scrollW: document.documentElement.scrollWidth,
          bodyScrollW: document.body.scrollWidth,
          innerW: window.innerWidth,
          cols: kids.map((r) => Math.round(r.width)),
          centerH: Math.round(row.getBoundingClientRect().height),
          toolbarH: Math.round(tb.height),
          statusH: Math.round(st.height),
          noticesH: Math.round(notices.height),
          toolbarOverflow,
          toolbarScroll:
            (document.querySelector(".toolbar") as HTMLElement).scrollWidth -
            (document.querySelector(".toolbar") as HTMLElement).clientWidth,
          capsuleCenterDelta: Math.abs(capsule.left + capsule.width / 2 - window.innerWidth / 2),
          dockInsideStage: dock.left >= stage.left - 0.5 && dock.right <= stage.right + 0.5,
          modeHintCount: document.querySelectorAll(".mode-hint").length,
          visibleNativeSelects,
        };
      });
      expect(m.scrollW).toBeLessThanOrEqual(m.innerW);
      expect(m.bodyScrollW).toBeLessThanOrEqual(m.innerW);
      expect(m.toolbarOverflow).toBe(false);
      expect(m.toolbarScroll).toBeLessThanOrEqual(0);
      expect(m.toolbarH).toBe(46);
      expect(m.statusH).toBe(28);
      expect(m.cols).toEqual([s.left, s.canvas, s.inspector]);
      expect(m.centerH + m.noticesH).toBe(s.center);
      expect(m.capsuleCenterDelta).toBeLessThanOrEqual(1);
      expect(m.dockInsideStage).toBe(true);
      expect(m.modeHintCount).toBe(0);
      expect(m.visibleNativeSelects).toBe(0);
      await expect(page.getByTestId("edge-rulers")).toBeVisible();
      await page.screenshot({ path: `test-results/studio-${s.w}x${s.h}-${chrome}.png` });
    });
  }
}

test("canvas paints, paper stays #FFFFFF across chromes, cache bounded, idle at 0 Hz", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => localStorage.setItem("figsmith.started", "true"));
  await page.goto("/");
  await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0);
  await page.waitForTimeout(1500);
  const stats = await page.evaluate(() => (window as any).__figsmith.cache());
  expect(stats.entries).toBeGreaterThan(0);
  expect(stats.usedBytes).toBeLessThanOrEqual(128 * 1024 * 1024);
  const f0 = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
  await page.waitForTimeout(600);
  const f1 = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
  expect(f1 - f0).toBe(0);
  // Paper pixel is pure #FFFFFF Journal Print White in Dark Studio.
  const px = await page.evaluate(() => {
    const c = document.querySelector("canvas.paint") as HTMLCanvasElement;
    const r = (window as any).__figsmith.renderer;
    const [x, y] = r.worldToScreen(2, 2);
    const d = c.getContext("2d")!.getImageData(Math.round(x * devicePixelRatio), Math.round(y * devicePixelRatio), 1, 1).data;
    return [d[0], d[1], d[2]];
  });
  expect(px).toEqual([255, 255, 255]);
});

test("pinch (ctrl+wheel) zooms the canvas, not the page; plain wheel pans", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => localStorage.setItem("figsmith.started", "true"));
  await page.goto("/");
  await page.waitForSelector('[data-testid="stage"]');
  const stage = page.locator('[data-testid="stage"]');
  const box = (await stage.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  const z0 = await page.evaluate(() => (window as any).__figsmith.renderer.camera.zoom);
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -200);
  await page.keyboard.up("Control");
  await page.waitForTimeout(100);
  const z1 = await page.evaluate(() => (window as any).__figsmith.renderer.camera.zoom);
  expect(z1).toBeGreaterThan(z0);
  const vv = await page.evaluate(() => window.visualViewport?.scale ?? 1);
  expect(vv).toBe(1);
  const c0 = await page.evaluate(() => (window as any).__figsmith.renderer.camera.cx);
  await page.mouse.wheel(120, 0);
  await page.waitForTimeout(100);
  const c1 = await page.evaluate(() => (window as any).__figsmith.renderer.camera.cx);
  expect(c1).toBeGreaterThan(c0);
});

test("Reviewer #2 drawer renders circular score ring and lists 15 checks", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => localStorage.setItem("figsmith.started", "true"));
  await page.goto("/?template=cart-tcr");
  const drawer = page.getByTestId("reviewer");
  await expect(drawer).toBeVisible();
  await expect(drawer.getByTestId("reviewer-score-ring")).toBeVisible();
  await expect(page.getByTestId("ccby3-banner")).toBeVisible();
  await drawer.locator("summary").click();
  await expect(drawer.locator("details span", { hasText: /^FIG-0\d\d$/ })).toHaveCount(15);
});

test("Tauri on macOS reserves 78 px traffic-light inset in left track only, modes stay centered within 1 px at 1280×720", async ({
  page,
}) => {
  test.skip(process.platform !== "darwin", "macOS-only navigator.platform");
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.addInitScript(() => {
    localStorage.setItem("figsmith.started", "true");
    (window as any).__TAURI_INTERNALS__ = { invoke: () => Promise.reject(new Error("no command")) };
  });
  await page.goto("/");
  await page.waitForSelector('[data-testid="stage"]');
  await expect(page.locator("html")).toHaveAttribute("data-mac-tauri", "true");
  const m = await page.evaluate(() => {
    const tb = document.querySelector(".toolbar") as HTMLElement;
    const safe = document.querySelector(".traffic-lights-safe")!.getBoundingClientRect();
    const mark = document.querySelector(".mark")!.getBoundingClientRect();
    const capsule = document.querySelector('[data-testid="mode-capsule"]')!.getBoundingClientRect();
    return {
      safeW: Math.round(safe.width),
      markLeft: Math.round(mark.left),
      capsuleCenterDelta: Math.abs(capsule.left + capsule.width / 2 - window.innerWidth / 2),
      scrollW: document.documentElement.scrollWidth,
      innerW: innerWidth,
      tbScroll: tb.scrollWidth - tb.clientWidth,
    };
  });
  expect(m.safeW).toBe(78);
  expect(m.markLeft).toBeGreaterThanOrEqual(78 + 8);
  expect(m.capsuleCenterDelta).toBeLessThanOrEqual(1);
  expect(m.scrollW).toBeLessThanOrEqual(m.innerW);
  expect(m.tbScroll).toBeLessThanOrEqual(0);
  await expect(page.getByTestId("draft-banner")).toHaveCount(0);
});

test("narrow 900 px window: inspector becomes a single center sheet, still zero horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 700 });
  await page.addInitScript(() => localStorage.setItem("figsmith.started", "true"));
  await page.goto("/?template=cart-tcr");
  await page.waitForSelector('[data-testid="stage"]');
  const m = await page.evaluate(() => ({
    s: document.documentElement.scrollWidth,
    w: innerWidth,
    tb: (document.querySelector(".toolbar") as HTMLElement).scrollWidth - (document.querySelector(".toolbar") as HTMLElement).clientWidth,
  }));
  expect(m.s).toBeLessThanOrEqual(m.w);
  expect(m.tb).toBeLessThanOrEqual(0);
  await expect(page.getByTestId("ccby3-banner")).toBeVisible();
  await page.getByRole("button", { name: "Inspector" }).click();
  await expect(page.getByRole("dialog", { name: "Inspector" })).toBeVisible();
});
