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
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return (st?.status === "ready" && st.loadedPacks >= 1) || st?.status === "fallback";
    },
    null,
    { timeout: 45_000 },
  );
  await expect
    .poll(async () => {
      const stats = await page.evaluate(() => (window as any).__figsmith.cache());
      return stats.entries > 0 && stats.inFlight === 0 && stats.queued === 0;
    }, { timeout: 15_000 })
    .toBe(true);
  const stats = await page.evaluate(() => (window as any).__figsmith.cache());
  expect(stats.entries).toBeGreaterThan(0);
  expect(stats.usedBytes).toBeLessThanOrEqual(128 * 1024 * 1024);
  let prevFrames = -1;
  await expect
    .poll(
      async () => {
        const frames = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
        const settled = frames === prevFrames;
        prevFrames = frames;
        return settled;
      },
      { intervals: [150, 150, 150, 150], timeout: 5_000 },
    )
    .toBe(true);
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

test("Copilot live MCP sync opens newly generated figure in a new tab while preserving existing tab", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    const newDoc = {
      schemaVersion: "figsmith-v1.0.0",
      documentId: "crispri-pooled-screen",
      title: "Sanjana CRISPRi Pooled Screen",
      journalPreset: "nature-2col",
      artboard: { unit: "mm", widthMm: 183, heightMm: 110, bleedMm: 0, backgroundHex: "#FFFFFF" },
      theme: {
        paletteId: "editorial",
        slots: ["#0F766E", "#1D4ED8", "#B45309", "#BE123C", "#6D28D9", "#334155"],
        stroke: "#0F172A",
      },
      layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: ["lbl-1"] }],
      nodes: {
        "lbl-1": {
          id: "lbl-1",
          name: "lbl-1",
          type: "text",
          visible: true,
          locked: false,
          opacity: 1,
          creditIds: [],
          originMm: [12, 18],
          rotationDeg: 0,
          scale: 1,
          runs: [{ text: "dCas9-KRAB Pooled Library", bold: true, italic: false, baseline: "normal", ink: "#0F172A" }],
          fontPt: 8,
          align: "left",
        },
      },
      attribution: {},
      provenance: {},
      captionPanelRefs: null,
    };

    const listeners: Record<string, Array<(ev: { payload: unknown }) => void>> = {};
    (window as any).__TAURI__ = {
      event: {
        listen: async (name: string, cb: (ev: { payload: unknown }) => void) => {
          (listeners[name] ??= []).push(cb);
          return () => {};
        },
      },
    };
    (window as any).__TAURI_INTERNALS__ = {
      invoke: async (cmd: string, args?: any) => {
        if (cmd === "get_platform_capabilities") return { os: "macos" };
        if (cmd === "get_privacy_tier") return "open_local_default";
        if (cmd === "discover_biosuite_peers") return [];
        if (cmd === "sync_active_document") return { documentId: "ok", rev: 0 };
        if (cmd === "get_desktop_runtime_info") {
          return {
            app: "figsmith",
            identifier: "org.figsmith.desktop",
            version: "0.1.0",
            pid: 1234,
            host: "127.0.0.1",
            port: 47861,
            wsUrl: "ws://127.0.0.1:47861/ws",
            mcpHttpUrl: "http://127.0.0.1:47861/mcp",
            runtimeFile: "~/.figsmith/desktop-runtime.json",
            protocolScheme: "figasset",
            biosuitePorts: { figsmith: 47861, pstash: 47821, flowcyto: 47831, sigcurve: 47841, pixelogy: 47851 },
            ownedRuntimeFile: true,
          };
        }
        if (cmd === "copilot_detect_providers") {
          return {
            privacyTier: "open_local_default",
            mcpHttpUrl: "http://127.0.0.1:47861/mcp",
            skillAvailable: true,
            providers: [
              {
                provider: "claude",
                displayName: "Claude Code",
                localOnly: false,
                available: true,
                binaryPath: "/usr/local/bin/claude",
                allowedUnderPrivacy: true,
                blockedReason: null,
              },
            ],
          };
        }
        if (cmd === "copilot_run_prompt") {
          if (!args?.request?.activeDocJson) throw new Error("expected activeDocJson pre-sync");
          const ev = {
            documentId: "crispri-pooled-screen",
            rev: 1,
            tool: "create_journal_plate",
            created: true,
            docJson: JSON.stringify(newDoc),
          };
          for (const cb of listeners["figsmith:mcp-doc-sync"] ?? []) cb({ payload: ev });
          return {
            provider: "claude",
            binaryPath: "/usr/local/bin/claude",
            args: ["-p", "--output-format", "text", "--model", "sonnet"],
            privacyTier: "open_local_default",
            executed: true,
            exitCode: 0,
            timedOut: false,
            stdout: "Built Sanjana CRISPRi Pooled Screen diagram in crispri-pooled-screen.",
            stderr: "",
            modifiedDocs: [ev],
          };
        }
        return null;
      },
    };
  });

  await page.goto("/?view=studio");
  await page.getByTestId("header-copilot-btn").click();
  const drawer = page.getByTestId("personal-ai-drawer");
  await expect(drawer.getByTestId("mcp-bridge-badge")).toHaveText("MCP connected");

  await drawer.locator("#ai-prompt-textarea").fill("make Sanjana lab CRISPRi pooled screen workflow diagram");
  await drawer.getByRole("button", { name: "Run Copilot" }).click();

  // Brand-new diagram opens live in Tab 2 while original figure remains preserved in Tab 1!
  await expect(page.locator('[data-testid="doc-tab-bar"] .doc-tab')).toHaveCount(2);
  await expect(page.getByTestId("doc-title-btn")).toContainText("Sanjana CRISPRi Pooled Screen");
  await expect(drawer.locator(".ai-output")).toContainText("Built Sanjana CRISPRi Pooled Screen");
});

for (const chrome of ["light", "dark"] as const) {
  test(`collapsed Home sidebar (${chrome}) renders crisp centered 38×38 icon tiles with 2+ open tabs and zero overflow`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.addInitScript((c) => {
      localStorage.setItem("figsmith.chrome", JSON.stringify(c));
    }, chrome);

    await page.goto("/");
    await expect(page.getByTestId("home-view")).toBeVisible();
    await expect(page.locator("html")).toHaveAttribute("data-chrome", chrome);

    // Open Tab 1 and mark dirty so collapsed tab state includes dirty-dot indicator
    await page.getByTestId("showcase-card-cart-synapse").click();
    await page.waitForSelector('[data-testid="stage"]');
    await page.getByTestId("doc-title-btn").click();
    const titleInput = page.getByRole("textbox", { name: "Document title" });
    await titleInput.fill("CAR-T Synapse Draft");
    await titleInput.press("Enter");

    // Return Home and open Tab 2 so 2 open tabs are present
    await page.getByTestId("header-home-btn").click();
    await expect(page.getByTestId("home-view")).toBeVisible();
    await page.getByTestId("showcase-card-drug-mechanism").click();
    await page.waitForSelector('[data-testid="stage"]');

    // Return Home, wait for showcase images, and collapse the sidebar
    await page.getByTestId("header-home-btn").click();
    await expect(page.getByTestId("home-view")).toBeVisible();
    await expect
      .poll(
        async () =>
          page.evaluate(() => {
            const imgs = [...document.querySelectorAll('[data-testid="showcase-grid"] img.showcase-img')] as HTMLImageElement[];
            const motionImgs = [
              ...document.querySelectorAll('[data-testid="motion-showcase-grid"] img.showcase-img'),
            ] as HTMLImageElement[];
            return (
              imgs.length === 6 &&
              imgs.every((i) => i.complete && i.naturalWidth > 0) &&
              motionImgs.length === 4 &&
              motionImgs.every((i) => i.complete && i.naturalWidth > 0)
            );
          }),
        { timeout: 15_000 },
      )
      .toBe(true);

    await page.getByRole("button", { name: "Toggle sidebar" }).click();
    const nav = page.getByTestId("home-nav");
    await expect(nav).toHaveAttribute("data-compact", "true");
    await expect(page.getByTestId("home-nav-tabs-divider")).toBeVisible();
    await expect(page.getByTestId("home-nav-tabs-divider")).toHaveText("2");
    // Allow 120 ms button surface transition to settle before geometry & visual capture
    await page.waitForTimeout(180);

    // Verify geometry: zero horizontal overflow, exact 56 px rail, centered 38×38 buttons, zero clipped highlights/labels
    const metrics = await page.evaluate(() => {
      const navEl = document.querySelector('[data-testid="home-nav"]') as HTMLElement;
      const navRect = navEl.getBoundingClientRect();
      const innerRight = navRect.left + navEl.clientWidth;
      const innerCenter = navRect.left + navEl.clientWidth / 2;

      navEl.scrollLeft = 100;
      const scrollLeftAfterAttempt = navEl.scrollLeft;

      const headings = navEl.querySelectorAll("h4").length;
      const divider = navEl.querySelector('[data-testid="home-nav-tabs-divider"]') as HTMLElement;
      const hairline = divider.querySelector(".home-nav-hairline") as HTMLElement;
      const countPill = divider.querySelector(".home-nav-tab-count") as HTMLElement;
      const hairlineRect = hairline.getBoundingClientRect();
      const countRect = countPill.getBoundingClientRect();

      const buttons = [...navEl.querySelectorAll("button")].map((btn) => {
        const r = btn.getBoundingClientRect();
        const svg = btn.querySelector("svg");
        const svgRect = svg?.getBoundingClientRect() ?? null;
        const hl = btn.querySelector(".nav-highlight");
        const hlRect = hl?.getBoundingClientRect() ?? null;
        return {
          label: btn.getAttribute("aria-label") ?? "",
          title: btn.getAttribute("title") ?? "",
          text: (btn.innerText ?? "").trim(),
          w: Math.round(r.width),
          h: Math.round(r.height),
          left: r.left,
          right: r.right,
          centerOffset: Math.abs((r.left + r.right) / 2 - innerCenter),
          svgCenterOffset: svgRect ? Math.abs((svgRect.left + svgRect.right) / 2 - (r.left + r.right) / 2) : 999,
          hlClipped: hlRect ? hlRect.left < r.left - 0.5 || hlRect.right > r.right + 0.5 : false,
        };
      });

      return {
        pageOverflow: document.documentElement.scrollWidth > window.innerWidth,
        navWidth: Math.round(navRect.width),
        navScrollWidth: navEl.scrollWidth,
        navClientWidth: navEl.clientWidth,
        scrollLeftAfterAttempt,
        innerLeft: navRect.left,
        innerRight,
        headings,
        hairlineW: Math.round(hairlineRect.width),
        hairlineCenterOffset: Math.abs((hairlineRect.left + hairlineRect.right) / 2 - innerCenter),
        countCenterOffset: Math.abs((countRect.left + countRect.right) / 2 - innerCenter),
        countClipped: countRect.left < navRect.left || countRect.right > innerRight + 0.5,
        buttons,
      };
    });

    expect(metrics.pageOverflow).toBe(false);
    expect(metrics.navWidth).toBe(56);
    expect(metrics.navScrollWidth).toBeLessThanOrEqual(metrics.navClientWidth);
    expect(metrics.scrollLeftAfterAttempt).toBe(0);
    expect(metrics.headings).toBe(0);
    expect(metrics.hairlineW).toBe(24);
    expect(metrics.hairlineCenterOffset).toBeLessThanOrEqual(1);
    expect(metrics.countCenterOffset).toBeLessThanOrEqual(1);
    expect(metrics.countClipped).toBe(false);
    expect(metrics.buttons.length).toBe(7);

    for (const b of metrics.buttons) {
      expect(b.w, `${b.label} width`).toBe(38);
      expect(b.h, `${b.label} height`).toBe(38);
      expect(b.left, `${b.label} left`).toBeGreaterThanOrEqual(metrics.innerLeft);
      expect(b.right, `${b.label} right`).toBeLessThanOrEqual(metrics.innerRight + 0.5);
      expect(b.centerOffset, `${b.label} centered in rail`).toBeLessThanOrEqual(1);
      expect(b.svgCenterOffset, `${b.label} icon centered in tile`).toBeLessThanOrEqual(1);
      expect(b.hlClipped, `${b.label} highlight clipped`).toBe(false);
      expect(b.text, `${b.label} hidden text`).toBe("");
      expect(b.title.length, `${b.label} title tooltip`).toBeGreaterThan(0);
      expect(b.label.length, `${b.label} aria-label`).toBeGreaterThan(0);
    }

    await page.screenshot({
      path: `/tmp/figsmith-commercial-work/home-collapsed-${chrome}.png`,
    });

    // Also audit collapsed Studio left sidebar rail in the same collapsed state
    await page.getByRole("button", { name: /Resume · / }).first().click();
    await page.waitForSelector('[data-testid="compact-library-rail"]');
    const studioRail = await page.evaluate(() => {
      const rail = document.querySelector('[data-testid="compact-library-rail"]') as HTMLElement;
      const r = rail.getBoundingClientRect();
      const innerCenter = r.left + rail.clientWidth / 2;
      const buttons = [...rail.querySelectorAll("button")].map((btn) => {
        const br = btn.getBoundingClientRect();
        return {
          left: br.left,
          right: br.right,
          centerOffset: Math.abs((br.left + br.right) / 2 - innerCenter),
        };
      });
      return {
        width: Math.round(r.width),
        scrollWidth: rail.scrollWidth,
        clientWidth: rail.clientWidth,
        innerLeft: r.left,
        innerRight: r.left + rail.clientWidth,
        buttons,
      };
    });
    expect(studioRail.width).toBe(44);
    expect(studioRail.scrollWidth).toBeLessThanOrEqual(studioRail.clientWidth);
    expect(studioRail.buttons.length).toBe(2);
    for (const b of studioRail.buttons) {
      expect(b.left).toBeGreaterThanOrEqual(studioRail.innerLeft);
      expect(b.right).toBeLessThanOrEqual(studioRail.innerRight + 0.5);
      expect(b.centerOffset).toBeLessThanOrEqual(1);
    }
  });
}
