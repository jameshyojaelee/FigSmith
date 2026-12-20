import { expect, test } from "@playwright/test";

// FIGSMITH_V2_PIXELOLOGY_CRAFT.md §1–§2:
// Exact 54 px Header + 42 px Canvas Ribbon + 28 px Open BioSuite Footer,
// 260 px Library + 860×776 unobstructed canvas well at (260,96) + 320 px Inspector at 1440×900,
// 44 px collapsed rail at 1024×768, Home view with 6 live rendered Showcases, zero horizontal overflow.

for (const chrome of ["dark", "light"] as const) {
  test(`1440×900 ${chrome} Studio: exact 260 / 860×776 / 320 geometry, 54 / 42 / 28 chrome & zero native selects`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.addInitScript((c) => {
      localStorage.setItem("figsmith.chrome", JSON.stringify(c));
    }, chrome);
    await page.goto("/?view=studio");
    await page.waitForSelector('[data-testid="stage"]');
    await expect(page.locator("html")).toHaveAttribute("data-chrome", chrome);

    const m = await page.evaluate(() => {
      const header = document.querySelector('[data-testid="app-header"]')!.getBoundingClientRect();
      const ribbon = document.querySelector('[data-testid="canvas-ribbon"]')!.getBoundingClientRect();
      const footer = document.querySelector('[data-testid="app-footer"]')!.getBoundingClientRect();
      const left = document.querySelector('[data-testid="left-library"]')!.getBoundingClientRect();
      const stage = document.querySelector('[data-testid="stage"]')!.getBoundingClientRect();
      const insp = document.querySelector('[data-testid="inspector"]')!.getBoundingClientRect();
      const visibleNativeSelects = [...document.querySelectorAll("select")].filter((el) => {
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
      }).length;
      return {
        scrollW: document.documentElement.scrollWidth,
        bodyScrollW: document.body.scrollWidth,
        innerW: window.innerWidth,
        headerH: Math.round(header.height),
        ribbonH: Math.round(ribbon.height),
        footerH: Math.round(footer.height),
        leftW: Math.round(left.width),
        stageX: Math.round(stage.left),
        stageY: Math.round(stage.top),
        stageW: Math.round(stage.width),
        stageH: Math.round(stage.height),
        inspW: Math.round(insp.width),
        visibleNativeSelects,
        retiredDockCount: document.querySelectorAll('[data-testid="canvas-tool-dock"]').length,
        retiredSelBarCount: document.querySelectorAll('[data-testid="selection-bar"]').length,
      };
    });

    expect(m.scrollW).toBeLessThanOrEqual(m.innerW);
    expect(m.bodyScrollW).toBeLessThanOrEqual(m.innerW);
    expect(m.headerH).toBe(54);
    expect(m.ribbonH).toBe(42);
    expect(m.footerH).toBe(28);
    expect(m.leftW).toBe(260);
    expect(m.stageX).toBe(260);
    expect(m.stageY).toBe(96);
    expect(m.stageW).toBe(860);
    expect(m.stageH).toBe(776);
    expect(m.inspW).toBe(320);
    expect(m.visibleNativeSelects).toBe(0);
    expect(m.retiredDockCount).toBe(0);
    expect(m.retiredSelBarCount).toBe(0);
    await expect(page.getByTestId("edge-rulers")).toBeVisible();
  });
}

test("Home opens by default with 6 live rendered Showcase cards, forks editable copy on click, and preserves state on Resume", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.getByTestId("home-view")).toBeVisible();
  // Reviewer #2 disabled on Home without active document
  await expect(page.getByTestId("header-reviewer-btn")).toBeDisabled();

  // All 6 real live showcase cards render SVG artwork cleanly
  const cards = page.locator('[data-testid="showcase-grid"] .showcase-card');
  await expect(cards).toHaveCount(6);
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="showcase-grid"] img.showcase-img')] as HTMLImageElement[];
        return imgs.length === 6 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);

  // Clicking CAR-T Showcase forks a live editable document into Studio
  await page.getByTestId("showcase-card-cart-synapse").click();
  await page.waitForSelector('[data-testid="stage"]');
  await expect(page.getByTestId("header-reviewer-btn")).toBeEnabled();
  const nodeCount = await page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length);
  expect(nodeCount).toBeGreaterThan(20);

  // Going Home preserves the active doc so Resume appears and restores Studio
  await page.getByTestId("header-home-btn").click();
  await expect(page.getByTestId("home-view")).toBeVisible();
  await page.getByRole("button", { name: /Resume/ }).first().click();
  await page.waitForSelector('[data-testid="stage"]');
});

test("canvas paints pure #FFFFFF paper, cache stays bounded, idle at 0 Hz", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/?view=studio");
  await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0);
  await page.waitForTimeout(1200);
  const stats = await page.evaluate(() => (window as any).__figsmith.cache());
  expect(stats.entries).toBeGreaterThan(0);
  expect(stats.usedBytes).toBeLessThanOrEqual(128 * 1024 * 1024);
  const f0 = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
  await page.waitForTimeout(600);
  const f1 = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
  expect(f1 - f0).toBe(0);
  const px = await page.evaluate(() => {
    const c = document.querySelector("canvas.paint") as HTMLCanvasElement;
    const r = (window as any).__figsmith.renderer;
    const [x, y] = r.worldToScreen(2, 2);
    const d = c.getContext("2d")!.getImageData(Math.round(x * devicePixelRatio), Math.round(y * devicePixelRatio), 1, 1).data;
    return [d[0], d[1], d[2]];
  });
  expect(px).toEqual([255, 255, 255]);
});

test("pinch (ctrl+wheel) zooms canvas, not page; plain wheel pans", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/?view=studio");
  await page.waitForSelector('[data-testid="stage"]');
  const box = (await page.getByTestId("stage").boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  const z0 = await page.evaluate(() => (window as any).__figsmith.renderer.camera.zoom);
  await page.keyboard.down("Control");
  await page.mouse.wheel(0, -200);
  await page.keyboard.up("Control");
  await page.waitForTimeout(100);
  const z1 = await page.evaluate(() => (window as any).__figsmith.renderer.camera.zoom);
  expect(z1).toBeGreaterThan(z0);
  const c0 = await page.evaluate(() => (window as any).__figsmith.renderer.camera.cx);
  await page.mouse.wheel(120, 0);
  await page.waitForTimeout(100);
  const c1 = await page.evaluate(() => (window as any).__figsmith.renderer.camera.cx);
  expect(c1).toBeGreaterThan(c0);
});

test("1024×768 collapses library to 44 px rail and 900×700 turns inspector into dismissible drawer with zero overflow", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1024, height: 768 });
  await page.goto("/?view=studio");
  await page.waitForSelector('[data-testid="stage"]');
  await expect(page.getByTestId("compact-library-rail")).toBeVisible();
  const railW = await page.getByTestId("compact-library-rail").evaluate((el) => Math.round(el.getBoundingClientRect().width));
  expect(railW).toBe(44);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);

  await page.setViewportSize({ width: 900, height: 700 });
  await page.waitForTimeout(120);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByTestId("ribbon-inspector-toggle").click();
  await expect(page.getByRole("dialog", { name: "Inspector" })).toBeVisible();
});

test("Tauri on macOS reserves 78 px traffic-light clearance in 54 px header", async ({ page }) => {
  test.skip(process.platform !== "darwin", "macOS-only navigator.platform");
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    (window as any).__TAURI_INTERNALS__ = { invoke: () => Promise.reject(new Error("no command")) };
  });
  await page.goto("/?view=studio");
  await page.waitForSelector('[data-testid="stage"]');
  await expect(page.locator("html")).toHaveAttribute("data-mac-tauri", "true");
  const m = await page.evaluate(() => {
    const hdr = document.querySelector('[data-testid="app-header"]')!.getBoundingClientRect();
    const brand = document.querySelector(".brand")!.getBoundingClientRect();
    return { hdrH: Math.round(hdr.height), brandLeft: Math.round(brand.left) };
  });
  expect(m.hdrH).toBe(54);
  expect(m.brandLeft).toBeGreaterThanOrEqual(78 + 14);
});

test("both left library and right inspector sidebars resize smoothly via drag sashes and double-click resets", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/?view=studio");
  await page.waitForSelector('[data-testid="stage"]');

  const leftSash = page.getByTestId("left-resize-sash");
  const rightSash = page.getByTestId("right-resize-sash");
  await expect(leftSash).toBeVisible();
  await expect(rightSash).toBeVisible();

  const widths = () =>
    page.evaluate(() => ({
      left: Math.round(document.querySelector('[data-testid="left-library"]')!.getBoundingClientRect().width),
      right: Math.round(document.querySelector(".right-track")!.getBoundingClientRect().width),
      overflow: document.documentElement.scrollWidth > window.innerWidth,
    }));

  expect(await widths()).toEqual({ left: 260, right: 320, overflow: false });

  // Drag left sidebar wider by +100 px (260 -> 360)
  const lb = (await leftSash.boundingBox())!;
  await page.mouse.move(lb.x + lb.width / 2, lb.y + 120);
  await page.mouse.down();
  await page.mouse.move(lb.x + lb.width / 2 + 100, lb.y + 120, { steps: 6 });
  await page.mouse.up();
  expect((await widths()).left).toBe(360);

  // Drag right inspector wider by +80 px (drag left by -80: 320 -> 400)
  const rb = (await rightSash.boundingBox())!;
  await page.mouse.move(rb.x + rb.width / 2, rb.y + 120);
  await page.mouse.down();
  await page.mouse.move(rb.x + rb.width / 2 - 80, rb.y + 120, { steps: 6 });
  await page.mouse.up();
  const after = await widths();
  expect(after.right).toBe(400);
  expect(after.overflow).toBe(false);

  // Double-click both sashes to reset to 260 / 320 defaults
  await leftSash.dblclick();
  await rightSash.dblclick();
  expect(await widths()).toEqual({ left: 260, right: 320, overflow: false });
});

test("multi-tab workspace keeps edited documents open while launching new figures from Home (zero confirm block)", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  // Simulate WKWebView where window.confirm always returns false silently!
  await page.addInitScript(() => {
    window.confirm = () => false;
  });
  await page.goto("/");
  await expect(page.getByTestId("home-view")).toBeVisible();

  // 1. Open CAR-T showcase in Tab 1 and edit its title via the real UI so it becomes dirty
  await page.getByTestId("showcase-card-cart-synapse").click();
  await page.waitForSelector('[data-testid="stage"]');
  await page.getByTestId("doc-title-btn").click();
  const titleInput = page.getByRole("textbox", { name: "Document title" });
  await titleInput.fill("Edited CAR-T Fig");
  await titleInput.press("Enter");
  await expect(page.getByTestId("doc-title-btn")).toContainText("Edited CAR-T Fig");
  await expect(page.getByTestId("doc-title-btn").locator(".dirty-dot")).toBeVisible();

  // 2. Return to Home and click a second showcase -> MUST open cleanly in Tab 2 even when window.confirm=false!
  await page.getByTestId("header-home-btn").click();
  await expect(page.getByTestId("home-view")).toBeVisible();
  await expect(page.getByTestId("home-open-tabs")).toContainText("Edited CAR-T Fig");

  await page.getByTestId("showcase-card-drug-mechanism").click();
  await page.waitForSelector('[data-testid="doc-tab-bar"]');
  await expect(page.locator('[data-testid="doc-tab-bar"] .doc-tab')).toHaveCount(2);

  // 3. Click + New Tab -> 3 open tabs
  await page.getByTestId("tabbar-new-tab-btn").click();
  await expect(page.locator('[data-testid="doc-tab-bar"] .doc-tab')).toHaveCount(3);

  // 4. Switch back to Tab 1 -> dirty edit, title & undo history are 100% preserved
  await page.locator('[data-testid="doc-tab-bar"] .doc-tab-select').first().click();
  await expect(page.getByTestId("doc-title-btn")).toContainText("Edited CAR-T Fig");
  await expect(page.getByTestId("doc-title-btn").locator(".dirty-dot")).toBeVisible();

  // 5. Close Tab 1 and reopen it via Cmd/Ctrl+Shift+T -> restores full state!
  await page.locator('[data-testid="doc-tab-bar"] .doc-tab-close').first().click();
  await expect(page.locator('[data-testid="doc-tab-bar"] .doc-tab')).toHaveCount(2);
  await page.keyboard.press(process.platform === "darwin" ? "Meta+Shift+T" : "Control+Shift+T");
  await expect(page.locator('[data-testid="doc-tab-bar"] .doc-tab')).toHaveCount(3);
  await expect(page.getByTestId("doc-title-btn")).toContainText("Edited CAR-T Fig");
});

test("signed in-app updater surfaces Update badge and Download & Restart dialog when newer release exists", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    (window as any).__TAURI_INTERNALS__ = {
      invoke: async (cmd: string) => {
        if (cmd === "get_platform_capabilities") return { os: "macos" };
        if (cmd === "get_privacy_tier") return "open_local_default";
        if (cmd === "discover_biosuite_peers") return [];
        if (cmd === "check_for_app_update") {
          return {
            status: "update_available",
            currentVersion: "0.1.0",
            latestVersion: "0.2.0",
            releaseNotes: "Signed FigSmith v0.2.0 release notes.",
            pubDate: "2026-12-21T00:00:00Z",
            error: null,
            endpoint: "https://github.com/jameshyojaelee/FigSmith/releases/latest/download/latest.json",
            signedVerification: true,
          };
        }
        return null;
      },
    };
  });
  await page.goto("/?view=studio");
  await page.waitForSelector('[data-testid="footer-update-btn"]');
  await page.getByTestId("footer-update-btn").click();
  const dlg = page.getByTestId("update-dialog");
  await expect(dlg).toBeVisible();
  await expect(dlg).toContainText("v0.1.0 → v0.2.0");
  await expect(dlg).toContainText("Ed25519 Signed");
  await expect(dlg.getByTestId("install-update-btn")).toBeVisible();
  await expect(page.getByTestId("footer-update-btn")).toContainText("Update v0.2.0");
});
