import { expect, test, type Page } from "@playwright/test";

type Picker = "save" | "cancel";

async function boot(page: Page, picker: Picker | "none") {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript((mode) => {
    const w = window as any;
    w.__picker = mode;
    w.__saved = [];
    if (mode === "none") {
      delete w.showSaveFilePicker;
      return;
    }
    w.showSaveFilePicker = async (opts: { suggestedName: string }) => {
      if (w.__picker === "cancel") throw new DOMException("Cancelled", "AbortError");
      return {
        name: opts.suggestedName,
        getFile: async () => new File([], opts.suggestedName),
        createWritable: async () => ({
          write: async (b: Blob) => void w.__saved.push({ name: opts.suggestedName, size: b.size }),
          close: async () => undefined,
        }),
      };
    };
  }, picker);
  await drawRectangles(page);
}

/** Replaces the desktop shell so saves and launches can be made to cancel or fail. */
async function bootDesktop(page: Page, replies: Record<string, { value?: unknown; error?: string }>) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript((r) => {
    const w = window as any;
    w.__replies = {
      get_platform_capabilities: { value: {} },
      detect_external_vector_apps: {
        value: [
          { id: "illustrator", displayName: "Adobe Illustrator", installed: true },
          { id: "inkscape", displayName: "Inkscape", installed: true },
          { id: "affinity", displayName: "Affinity Designer", installed: true },
        ],
      },
      ...r,
    };
    w.__TAURI_INTERNALS__ = {
      invoke: async (cmd: string) => {
        const reply = w.__replies[cmd];
        if (!reply) throw new Error(`No reply for ${cmd}`);
        if (reply.error) throw reply.error; // Tauri rejects with the plain Err(String)
        return reply.value;
      },
    };
  }, replies);
  await drawRectangles(page);
}

async function drawRectangles(page: Page) {
  await page.goto("/?view=studio");
  await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0);
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1;
    },
    null,
    { timeout: 45_000 },
  );
  await page.getByTestId("header-new-tab-btn").click();
  const rects = () =>
    page.evaluate(
      () => Object.values((window as any).__figsmith.doc().nodes).filter((n: any) => n.type === "shape" && n.kind === "rect").length,
    );
  const box = (await page.getByTestId("stage").boundingBox())!;
  for (let i = 0; i < 3; i++) {
    await page.keyboard.press("r");
    const x = box.x + 220 + i * 150;
    await page.mouse.move(x, box.y + 300);
    await page.mouse.down();
    await page.mouse.move(x + 90, box.y + 360, { steps: 4 });
    await page.mouse.up();
    await expect.poll(rects).toBe(i + 1);
  }
  await expect(unsaved(page)).not.toHaveCount(0);
}

const unsaved = (page: Page) => page.getByLabel("Unsaved changes");
const hub = (page: Page) => page.getByTestId("export-hub-dialog");
const feedback = (page: Page) => hub(page).getByTestId("export-hub-feedback");

async function openTab(page: Page, tab: "archive" | "illustrator") {
  await page.getByTestId("ribbon-export-btn").click();
  await hub(page).getByTestId(`export-hub-tab-${tab}`).click();
}

/** Click, then wait for the action to finish so an absent banner is a real result. */
async function run(page: Page, testId: string) {
  const btn = hub(page).getByTestId(testId);
  await btn.click();
  await expect(btn).toBeEnabled({ timeout: 20_000 });
  await expect(btn.locator(".spin")).toHaveCount(0);
}

test("cancelled project saves show no result and keep the drawing unsaved", async ({ page }) => {
  await boot(page, "cancel");
  await openTab(page, "archive");
  for (const id of ["export-btn-figsmith", "export-btn-figsmithz"]) {
    await run(page, id);
    await expect(feedback(page)).toHaveCount(0);
  }
  await expect(unsaved(page)).not.toHaveCount(0);

  // The same dialog still reports a real save, and a later cancel clears it.
  await page.evaluate(() => { (window as any).__picker = "save"; });
  await run(page, "export-btn-figsmithz");
  await expect(feedback(page)).toHaveAttribute("data-kind", "ok");
  await expect(unsaved(page)).not.toHaveCount(0);
  await run(page, "export-btn-figsmith");
  await expect(feedback(page)).toHaveText("Saved canonical .figsmith scene.");
  await expect(unsaved(page)).toHaveCount(0);
  expect(await page.evaluate(() => (window as any).__saved.length)).toBe(2);
  await page.evaluate(() => { (window as any).__picker = "cancel"; });
  await run(page, "export-btn-figsmithz");
  await expect(feedback(page)).toHaveCount(0);
});

test("browser downloads are not reported as confirmed project saves", async ({ page }) => {
  await boot(page, "none");
  await openTab(page, "archive");
  for (const ext of ["figsmith", "figsmithz"]) {
    const download = page.waitForEvent("download");
    await run(page, `export-btn-${ext}`);
    expect((await download).suggestedFilename()).toMatch(new RegExp(`\\.${ext}$`));
    await expect(feedback(page)).toHaveAttribute("data-kind", "info");
    await expect(feedback(page)).toContainText("Download requested");
  }
  await expect(unsaved(page)).not.toHaveCount(0);
});

test("failed desktop saves and launches show the error instead of success", async ({ page }) => {
  await bootDesktop(page, {
    save_export_file: { error: "Disk is full" },
    interop_handoff_svg_to_external_app: { error: "App did not start" },
  });
  await openTab(page, "archive");
  for (const id of ["export-btn-figsmith", "export-btn-figsmithz"]) {
    await run(page, id);
    await expect(feedback(page)).toHaveAttribute("data-kind", "error");
    await expect(feedback(page)).toContainText("Disk is full");
  }
  await expect(unsaved(page)).not.toHaveCount(0);

  await hub(page).getByTestId("export-hub-tab-illustrator").click();
  for (const app of ["illustrator", "inkscape", "affinity"]) {
    await run(page, `export-btn-open-${app}`);
    await expect(feedback(page)).toHaveAttribute("data-kind", "error");
    await expect(feedback(page)).toContainText("App did not start");
  }

  await page.evaluate(() => {
    (window as any).__replies.interop_handoff_svg_to_external_app = {
      value: { appId: "inkscape", displayName: "Inkscape", svgPath: "/tmp/boxes.svg", byteLen: 1, launched: true },
    };
  });
  await run(page, "export-btn-open-inkscape");
  await expect(feedback(page)).toHaveText("Opened figure in Inkscape.");
});
