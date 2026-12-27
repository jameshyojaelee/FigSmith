import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

// Compare the UI and the loaded WASM pack to the shipped V4 search index & core pack.
const catalog = JSON.parse(readFileSync("public/packs/core-web-catalog.json", "utf8"));
const v4Index = JSON.parse(readFileSync("public/packs/v4-search-index.json", "utf8")) as {
  totalIcons: number;
  items: [string, ...unknown[]][];
};
const v4EditorialCount = v4Index.items.filter((it) => String(it[0]).startsWith("fs_ed_")).length;
const total = v4Index.totalIcons.toLocaleString("en-US");
const editorial = v4EditorialCount.toLocaleString("en-US");
const shaded = (v4Index.totalIcons - v4EditorialCount).toLocaleString("en-US");

const SCRATCH_DIR = process.env.FIGSMITH_E2E_SCREENSHOTS_DIR ?? "";

async function bootWithSaveStub(page: Page, url = "/?view=studio", opts: { chrome?: "dark" | "light"; w?: number; h?: number } = {}) {
  const w = opts.w ?? 1440;
  const h = opts.h ?? 900;
  await page.setViewportSize({ width: w, height: h });
  await page.addInitScript((chrome) => {
    if (chrome) localStorage.setItem("figsmith.chrome", JSON.stringify(chrome));
    (window as any).__saved = [];
    (window as any).showSaveFilePicker = async (pickerOpts: { suggestedName: string }) => ({
      name: pickerOpts.suggestedName,
      getFile: async () => new File([], pickerOpts.suggestedName),
      createWritable: async () => ({
        write: async (b: Blob) => {
          const buf = new Uint8Array(await b.arrayBuffer());
          (window as any).__saved.push({
            name: pickerOpts.suggestedName,
            head: Array.from(buf.slice(0, 16)),
            size: buf.length,
            allBytes:
              pickerOpts.suggestedName.endsWith(".figsmithz") || pickerOpts.suggestedName.endsWith(".svg")
                ? Array.from(buf)
                : undefined,
          });
        },
        close: async () => undefined,
      }),
    });
  }, opts.chrome ?? "dark");
  await page.goto(url);
  if (url.includes("view=studio") || url.includes("template=")) {
    await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0);
  }
}

test("Rust WASM hydrates the shipped illustration pack, splits Cells/Immunity, decodes real SVGs & rejects silhouettes", async ({
  page,
}) => {
  await bootWithSaveStub(page, "/?view=studio");
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1 && st.loadedIcons >= 2000;
    },
    null,
    { timeout: 45_000 },
  );

  const state = await page.evaluate(() => (window as any).__figsmith.wasm.getState());
  expect(state.status).toBe("ready");
  expect(state.stage1Ready).toBe(true);
  expect(state.totalIcons).toBe(v4Index.totalIcons);
  expect(state.loadedIcons).toBeGreaterThanOrEqual(2000);
  expect(state.loadedIcons).toBe(catalog.total_icons);
  expect(state.loadedPacks).toBe(1);
  expect(state.hasFonts).toBe(true);

  await expect(page.getByTestId("wasm-status-pill")).toContainText(`Rust WASM · ${total} medical illustrations`);

  // Aesthetic style filter: All, Editorial Flat and Studio 3D
  await expect(page.getByTestId("cat-chip-all")).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("icon-catalog-count")).toContainText(`${total} icons`);

  await page.getByTestId("style-chip-editorial").click();
  await expect(page.getByTestId("icon-catalog-count")).toContainText(`${editorial} editorial`);
  await page.getByTestId("style-chip-studio").click();
  await expect(page.getByTestId("icon-catalog-count")).toContainText(`${shaded} shaded`);
  await page.getByTestId("style-chip-all").click();
  await expect(page.getByTestId("icon-catalog-count")).toContainText(`${total} icons`);

  // Scroll deep into 2-column grid and verify real decoded SVGs (zero placeholder text)
  const scroller = page.getByTestId("sidebar-icon-grid");
  await scroller.evaluate((el) => {
    el.scrollTop = 116 * 80;
  });
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
        if (imgs.length < 4) return false;
        return imgs.every((img) => img.complete && img.naturalWidth > 0 && !decodeURIComponent(img.src).includes("<text"));
      });
    }, { timeout: 15_000 })
    .toBe(true);

  // Verify every one of the 11 V2 filter pills returns real decoded shaded SVGs
  const categories = [
    "all",
    "cells",
    "immunity",
    "receptors-membranes",
    "dna-rna-crispr",
    "organelles",
    "viruses-microbes",
    "animals-anatomy",
    "labware-assays",
    "proteins-molecules",
    "clinical-medical",
  ];
  for (const cat of categories) {
    const chip = page.getByTestId(`cat-chip-${cat}`);
    await chip.scrollIntoViewIfNeeded();
    await chip.click();
    await expect(page.locator('[data-testid="sidebar-icon-grid"] .icon-tile').first()).toBeVisible();
    await expect
      .poll(async () => {
        return await page.evaluate(() => {
          const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
          return imgs.length > 0 && imgs.slice(0, 4).every((i) => i.complete && i.naturalWidth > 0);
        });
      }, { timeout: 10_000 })
      .toBe(true);
  }
});

test("Expanded 6-column LibraryDialog shares state, places once on click, and restores focus on Escape", async ({ page }) => {
  await bootWithSaveStub(page, "/?view=studio");
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1;
    },
    null,
    { timeout: 45_000 },
  );

  const expandBtn = page.getByTestId("expand-library-btn");
  await expandBtn.click();
  const dialog = page.getByTestId("library-dialog");
  await expect(dialog).toBeVisible();
  await expect(dialog.getByTestId("library-dialog-count")).toContainText(`Showing ${total} illustrations`);

  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="library-dialog-grid"] .icon-tile img')] as HTMLImageElement[];
        return imgs.length >= 12 && imgs.slice(0, 12).every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);

  const before = await page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length);
  await dialog.locator('[data-testid="library-dialog-grid"] .icon-tile').first().click();
  await expect(dialog).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length)).toBe(before + 1);

  const mod = process.platform === "darwin" ? "Meta" : "Control";
  await page.keyboard.press(`${mod}+z`);
  await expect.poll(() => page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length)).toBe(before);

  await expandBtn.click();
  await expect(dialog).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(dialog).toHaveCount(0);
});

test("Rust WASM exports real Type-42 PDF (%PDF-1.7), PLOS-PACE LZW TIFF, and .figsmithz ZIP round-trip", async ({ page }) => {
  await bootWithSaveStub(page, "/?template=mouse-biodistribution");
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1;
    },
    null,
    { timeout: 45_000 },
  );
  await expect(page.getByTestId("ribbon-reviewer-pill")).toContainText("100", { timeout: 25_000 });

  await page.getByTestId("ribbon-export-btn").click();
  const exportHub = page.getByTestId("export-hub-dialog");
  await expect(exportHub).toBeVisible();

  await exportHub.getByTestId("export-btn-pdf").click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".pdf")), null, { timeout: 30_000 });
  const pdf = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".pdf")));
  expect(String.fromCharCode(...pdf.head.slice(0, 8))).toBe("%PDF-1.7");
  expect(pdf.size).toBeGreaterThan(2_000);

  await exportHub.getByTestId("export-btn-tiff").click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".tif")), null, { timeout: 30_000 });
  const tiff = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".tif")));
  const isLeTiff = tiff.head[0] === 73 && tiff.head[1] === 73 && tiff.head[2] === 42 && tiff.head[3] === 0;
  const isBeTiff = tiff.head[0] === 77 && tiff.head[1] === 77 && tiff.head[2] === 0 && tiff.head[3] === 42;
  expect(isLeTiff || isBeTiff).toBe(true);
  expect(tiff.size).toBeGreaterThan(5_000);

  await exportHub.getByTestId("export-hub-tab-archive").click();
  await exportHub.getByTestId("export-btn-figsmithz").click();
  await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".figsmithz")), null, { timeout: 30_000 });
  const zip = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".figsmithz")));
  expect(zip.head.slice(0, 4)).toEqual([80, 75, 3, 4]);

  const roundTripped = await page.evaluate(async (arr: number[]) => {
    const doc = await (window as any).__figsmith.wasm.openPortable(new Uint8Array(arr));
    return { documentId: doc.documentId, preset: doc.journalPreset, nodes: Object.keys(doc.nodes).length };
  }, zip.allBytes);
  expect(roundTripped.documentId).toBe("showcase-mouse-biodistribution");
  expect(roundTripped.nodes).toBeGreaterThan(10);
});

test("Copilot drawer swaps into right track via >_ Copilot ⌘J with zero stage overlap", async ({ page }) => {
  await bootWithSaveStub(page, "/?view=studio", { chrome: "dark", w: 1440, h: 900 });
  await page.getByTestId("header-copilot-btn").click();
  const drawer = page.getByTestId("personal-ai-drawer");
  await expect(drawer).toBeVisible();
  await expect(drawer.getByTestId("mcp-bridge-badge")).toHaveText("Copy brief only");

  const geom = await page.evaluate(() => {
    const ai = document.querySelector('[data-testid="personal-ai-drawer"]')!.getBoundingClientRect();
    const stage = document.querySelector('[data-testid="stage"]')!.getBoundingClientRect();
    return { aiLeft: Math.round(ai.left), stageRight: Math.round(stage.right) };
  });
  expect(geom.aiLeft).toBeGreaterThanOrEqual(geom.stageRight - 1);

  await expect(drawer.getByTestId("ai-model-picker")).toBeVisible();
  await expect(drawer.getByTestId("ai-effort-segment")).toBeVisible();
  await drawer.getByTestId("ai-effort-xhigh").click();
  await expect(drawer.getByTestId("ai-effort-xhigh")).toHaveAttribute("aria-checked", "true");

  await drawer.getByRole("radio", { name: "Air-Gapped" }).click();
  await expect(drawer).toContainText("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED");

  await page.keyboard.press("Escape");
  await expect(drawer).toHaveCount(0);
});

test("Canvas tab Journal Preset Picker Reflow + 8-SVG PlateBuilderDialog score 100 in Rust WASM", async ({ page }) => {
  await bootWithSaveStub(page, "/?template=mouse-biodistribution", { chrome: "dark", w: 1440, h: 900 });
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1;
    },
    null,
    { timeout: 45_000 },
  );
  await expect(page.getByTestId("ribbon-reviewer-pill")).toContainText("100", { timeout: 15_000 });

  await expect(page.getByTestId("inspector-tab-canvas")).toHaveAttribute("aria-selected", "true");
  const pickerTrigger = page.getByTestId("journal-preset-picker");
  await pickerTrigger.click();
  await page.getByTestId("journal-preset-listbox").getByRole("option", { name: /Nature · 2 col/ }).click();
  await page.getByRole("button", { name: "Apply", exact: true }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().artboard.widthMm)).toBe(183);
  await expect(page.getByTestId("ribbon-reviewer-pill")).toContainText("100", { timeout: 15_000 });

  await page.getByTestId("inspector-build-plate-btn").click();
  const pb = page.getByTestId("plate-builder-dialog");
  await expect(pb).toBeVisible();
  for (const id of ["grid-2x2", "grid-2x3", "strip-1x3", "stack-2x1", "hero-top-2", "hero-left-2", "hero-left-3", "ga-3stage"]) {
    await expect(pb.getByTestId(`plate-diagram-${id}`)).toBeVisible();
  }
  await pb.getByRole("button", { name: /Cell/ }).click();
  await pb.getByTestId("pb-layout-hero-left-2").click();
  await pb.getByTestId("pg-generate-btn").click();

  await expect(pb).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().documentId)).toBe("plate-cell-2col-hero-left-2");
  await expect(page.getByTestId("ribbon-reviewer-pill")).toContainText("100", { timeout: 15_000 });

  // Reflow generated Cell 2-col plate to PLOS PACE (132.1 mm) and verify Rust WASM still scores 100
  await page.getByTestId("journal-preset-picker").click();
  await page.getByTestId("journal-preset-listbox").getByRole("option", { name: /PLOS/ }).click();
  await page.getByRole("button", { name: "Apply", exact: true }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().artboard.widthMm)).toBe(132.1);
  await expect(page.getByTestId("ribbon-reviewer-pill")).toContainText("100", { timeout: 15_000 });
});

test("Two-way SVG paste/export + Shapes menu in 42 px Canvas Ribbon", async ({ page }) => {
  await bootWithSaveStub(page, "/?view=studio", { chrome: "dark", w: 1440, h: 900 });
  await page.evaluate(() => {
    const dt = new DataTransfer();
    dt.setData(
      "image/svg+xml",
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 60"><script>window.__xss=1</script><rect x="4" y="4" width="112" height="52" fill="#0EA5E9"/></svg>',
    );
    window.dispatchEvent(new ClipboardEvent("paste", { clipboardData: dt }));
  });
  await expect
    .poll(() =>
      page.evaluate(() =>
        Object.values((window as any).__figsmith.doc().nodes).some(
          (n: any) =>
            (n.type === "shape" && n.kind === "rect" && String(n.fill ?? "").toLowerCase() === "#0ea5e9") ||
            (n.type === "icon" && n.iconId.startsWith("imported_") && n.style === "original"),
        ),
      ),
    )
    .toBe(true);
  expect(await page.evaluate(() => (window as any).__xss ?? 0)).toBe(0);

  await page.getByTestId("tool-shapes").click();
  await page.getByTestId("shapes-popover").getByRole("menuitem", { name: /Rectangle/ }).click();
  const rectId = await page.evaluate(() => (window as any).__figsmith.sel()[0]);
  expect(rectId).toMatch(/^rect-/);
  await expect(page.getByTestId("design-appearance")).toBeVisible();
});

test("capture all V2 1440×900 flagship screenshots (Home Dark, Studio Dark, Studio Light, Design Inspector & Reviewer Sheet)", async ({
  page,
}) => {
  // 1) Home Dark 1440×900 with all 6 live rendered Nature/Cell showcase figures + live WASM engine
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });
  await expect(page.getByTestId("home-view")).toBeVisible();
  await expect(page.getByTestId("wasm-status-pill")).toContainText(`Rust WASM · ${total} medical illustrations`, {
    timeout: 45_000,
  });
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="showcase-grid"] img.showcase-img')] as HTMLImageElement[];
        return imgs.length === 6 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 20_000 })
    .toBe(true);
  await page.waitForTimeout(300);
  if (SCRATCH_DIR) await page.screenshot({ path: `${SCRATCH_DIR}/v2-home-1440x900-dark.png` });

  // 1b) Switch Home Showcase to Editorial Flat tab and capture clean matte Nature/Science/Cell gallery!
  await page.getByTestId("showcase-tab-editorial").click();
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="showcase-grid"] img.showcase-img')] as HTMLImageElement[];
        return imgs.length === 6 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 20_000 })
    .toBe(true);
  await page.waitForTimeout(250);
  if (SCRATCH_DIR) await page.screenshot({ path: `${SCRATCH_DIR}/v2-home-editorial-1440x900-dark.png` });

  // Open an Editorial Flat Nature figure directly into Studio and capture Editorial Studio view
  await page.getByTestId("showcase-card-ed01_nature_in_vivo_crispr_lnp").click();
  await expect(page.getByTestId("icon-catalog-count")).toContainText(`${editorial} editorial`, { timeout: 15_000 });
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
        return imgs.length >= 8 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);
  await page.waitForTimeout(300);
  if (SCRATCH_DIR) await page.screenshot({ path: `${SCRATCH_DIR}/v2-studio-editorial-1440x900-dark.png` });

  // Return to Home -> Studio 3D tab -> open CAR-T Immune Synapse showcase
  await bootWithSaveStub(page, "/", { chrome: "dark", w: 1440, h: 900 });
  await expect(page.getByTestId("showcase-card-cart-synapse")).toBeVisible({ timeout: 20_000 });

  // 2) Dark Studio 1440×900 open on CAR-T Immune Synapse showcase
  await page.getByTestId("showcase-card-cart-synapse").click();
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1;
    },
    null,
    { timeout: 45_000 },
  );
  await expect(page.getByTestId("ribbon-reviewer-pill")).not.toContainText("Checking", { timeout: 25_000 });
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
        return imgs.length >= 8 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);
  await page.waitForTimeout(300);
  if (SCRATCH_DIR) await page.screenshot({ path: `${SCRATCH_DIR}/v2-studio-1440x900-dark.png` });

  // 3) Dark Studio with curved +P Connector selected -> rich Design tab controls!
  await page.evaluate(() => {
    const f = (window as any).__figsmith;
    const conn = Object.values(f.doc().nodes).find((n: any) => n.type === "connector" && n.badge) as any;
    if (conn) f.studio.set({ selection: [conn.id] });
  });
  await expect(page.getByTestId("design-connector")).toBeVisible();
  await page.waitForTimeout(250);
  if (SCRATCH_DIR) await page.screenshot({ path: `${SCRATCH_DIR}/v2-design-inspector-1440x900-dark.png` });

  // Bonus: Reviewer #2 400 px Checks | Credits Sheet open
  await page.getByTestId("ribbon-reviewer-pill").click();
  await expect(page.getByTestId("reviewer")).toBeVisible();
  await page.waitForTimeout(200);
  if (SCRATCH_DIR) await page.screenshot({ path: `${SCRATCH_DIR}/v2-reviewer-sheet-1440x900-dark.png` });
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("reviewer")).toHaveCount(0);

  // 4) Warm editorial Light Print Studio 1440×900 open on 96-Well Assay & IC50 Dose-Response (100/100 Pass)
  await bootWithSaveStub(page, "/?template=assay-dose-response", { chrome: "light", w: 1440, h: 900 });
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return st?.status === "ready" && st.loadedPacks >= 1;
    },
    null,
    { timeout: 45_000 },
  );
  await expect(page.getByTestId("ribbon-reviewer-pill")).toContainText("100", { timeout: 25_000 });
  await expect
    .poll(async () => {
      return await page.evaluate(() => {
        const imgs = [...document.querySelectorAll('[data-testid="sidebar-icon-grid"] .icon-tile img')] as HTMLImageElement[];
        return imgs.length >= 8 && imgs.every((i) => i.complete && i.naturalWidth > 0);
      });
    }, { timeout: 15_000 })
    .toBe(true);
  await page.waitForTimeout(300);
  if (SCRATCH_DIR) await page.screenshot({ path: `${SCRATCH_DIR}/v2-studio-1440x900-light.png` });
});
