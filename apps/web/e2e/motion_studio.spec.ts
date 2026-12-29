import { expect, test, type Page } from "@playwright/test";
import path from "node:path";

const mod = process.platform === "darwin" ? "Meta" : "Control";
const SHOT_DIR = process.env.FIGSMITH_MOTION_SCREENSHOTS_DIR ?? "";

async function bootMotion(page: Page, chrome: "dark" | "light") {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript((c) => {
    localStorage.setItem("figsmith.chrome", JSON.stringify(c));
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
            ascii: opts.suggestedName.endsWith(".zip")
              ? new TextDecoder("latin1").decode(buf)
              : null,
            size: buf.length,
          });
        },
        close: async () => undefined,
      }),
    });
  }, chrome);
  await page.goto("/");
  await expect(page.getByTestId("showcase-card-cart-synapse")).toBeVisible();
  await page.getByTestId("showcase-card-cart-synapse").click();
  await page.waitForSelector('[data-testid="stage"]');
  await page.waitForFunction(() => (window as any).__figsmith?.renderer?.stats.frames > 0);
  // Wait for WASM Stage-2a pack hydration to settle so async onPackReady repaints cannot flake 0 Hz idle checks
  await page.waitForFunction(
    () => {
      const st = (window as any).__figsmith?.wasm?.getState();
      return (st?.status === "ready" && st.loadedPacks >= 1) || st?.status === "fallback";
    },
    null,
    { timeout: 45_000 },
  );
  await expect(page.locator("html")).toHaveAttribute("data-chrome", chrome);
}

async function waitForRendererIdle(page: Page): Promise<void> {
  let prev = -1;
  await expect
    .poll(
      async () => {
        const st = await page.evaluate(() => {
          const f = (window as any).__figsmith;
          const c = f.cache();
          return { frames: f.renderer.stats.frames, busy: c.inFlight > 0 || c.queued > 0 };
        });
        const settled = !st.busy && st.frames === prev;
        prev = st.frames;
        return settled;
      },
      { intervals: [150, 150, 150, 150], timeout: 5_000 },
    )
    .toBe(true);
}

async function sampleCanvasDigest(page: Page): Promise<string> {
  return await page.evaluate(() => {
    const c = document.querySelector("canvas.paint") as HTMLCanvasElement;
    const ctx = c.getContext("2d")!;
    const w = c.width;
    const h = c.height;
    const img = ctx.getImageData(0, 0, w, h).data;
    let h1 = 2166136261 >>> 0;
    let h2 = 0x9e3779b9 >>> 0;
    let nonEmpty = 0;
    for (let gy = 1; gy <= 16; gy++) {
      const y = Math.min(h - 1, Math.floor((gy / 17) * h));
      for (let gx = 1; gx <= 24; gx++) {
        const x = Math.min(w - 1, Math.floor((gx / 25) * w));
        const idx = (y * w + x) * 4;
        const r = img[idx];
        const g = img[idx + 1];
        const b = img[idx + 2];
        const a = img[idx + 3];
        if (a > 0) nonEmpty++;
        h1 = Math.imul(h1 ^ ((r << 16) | (g << 8) | b), 16777619) >>> 0;
        h2 = Math.imul(h2 ^ ((a << 24) | (b << 16) | (r << 8) | g), 2246822519) >>> 0;
      }
    }
    return `${nonEmpty}:${h1.toString(16)}:${h2.toString(16)}`;
  });
}

async function countVisibleNativeSelects(page: Page): Promise<number> {
  return await page.evaluate(() =>
    [...document.querySelectorAll("select")].filter((el) => {
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    }).length,
  );
}

for (const chrome of ["dark", "light"] as const) {
  test(`Motion Studio (${chrome}): 0 Hz baseline, Auto-Animate, scrub, inline beat edits, Backspace track safety, Undo-during-play 0 Hz, Copilot handoff, GIF/WebP/PNG-ZIP export & restore`, async ({
    page,
  }) => {
    await bootMotion(page, chrome);

    // 1. Static baseline: dock unmounted, exact 860×776 stage, 0 Hz idle, 0 native selects
    await expect(page.getByTestId("motion-dock")).toHaveCount(0);
    const stage0 = await page.getByTestId("stage").boundingBox();
    expect(Math.round(stage0!.width)).toBe(860);
    expect(Math.round(stage0!.height)).toBe(776);
    expect(await countVisibleNativeSelects(page)).toBe(0);

    await waitForRendererIdle(page);
    const idleStart = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
    await page.waitForTimeout(450);
    const idleEnd = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
    expect(idleEnd - idleStart).toBe(0);

    // 2. Toggle Animate dock
    await page.getByTestId("ribbon-animate-btn").click();
    const dock = page.getByTestId("motion-dock");
    await expect(dock).toBeVisible();
    const dockBox = (await dock.boundingBox())!;
    expect(dockBox.height).toBeGreaterThanOrEqual(210);
    expect(dockBox.height).toBeLessThanOrEqual(240);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    expect(await countVisibleNativeSelects(page)).toBe(0);
    await expect(page.getByTestId("motion-framing-guide")).toBeVisible();

    // 3. 1-Click Auto-Animate + Undo/Redo + Undo-during-playback strict 0 Hz idle check (C2)
    await page.getByTestId("motion-recipes-btn").click();
    await page.getByTestId("recipe-pathway").click();
    await expect(page.getByTestId("motion-beat-bar").first()).toBeVisible();
    const beatCount = await page.getByTestId("motion-beat-bar").count();
    const trackCount = await page.getByTestId("motion-track-bar").count();
    expect(beatCount).toBeGreaterThanOrEqual(3);
    expect(trackCount).toBeGreaterThan(0);

    // Start playback, then press Undo to remove motion -> playback MUST pause cleanly (0 Hz!)
    await page.getByTestId("stage").focus();
    await page.keyboard.press("Space");
    await expect.poll(() => page.evaluate(() => (window as any).__figsmith.playback.getState().playing)).toBe(true);
    await page.keyboard.press(`${mod}+z`);
    await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().motion ?? null)).toBeNull();
    await expect.poll(() => page.evaluate(() => (window as any).__figsmith.playback.getState().playing)).toBe(false);
    await waitForRendererIdle(page);
    const undoIdle0 = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
    await page.waitForTimeout(350);
    const undoIdle1 = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
    expect(undoIdle1 - undoIdle0).toBe(0);

    // Redo restores motion cleanly
    await page.keyboard.press(`${mod}+Shift+z`);
    await expect
      .poll(() => page.evaluate(() => (window as any).__figsmith.doc().motion?.beats?.length ?? 0))
      .toBeGreaterThanOrEqual(3);

    // 4. Inline Beat Title & Caption edits MUST commit on Enter/Blur and restore on Escape (C1)
    const titleInput = page.getByTestId("motion-beat-title-input");
    const captionInput = page.getByTestId("motion-beat-caption-input");
    await expect(titleInput).toBeVisible();
    await expect(titleInput).not.toHaveValue("");
    const origTitle = await titleInput.inputValue();
    await titleInput.fill("Receptor Docking");
    await titleInput.press("Enter");
    await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().motion.beats[0].title)).toBe("Receptor Docking");

    await captionInput.fill("CAR scFv binds tumor antigen across the synapse");
    await captionInput.press("Enter");
    await expect
      .poll(() => page.evaluate(() => (window as any).__figsmith.doc().motion.beats[0].caption))
      .toBe("CAR scFv binds tumor antigen across the synapse");

    // Escape discards draft & restores committed value
    await titleInput.fill("Should Revert");
    await titleInput.press("Escape");
    await expect(titleInput).toHaveValue("Receptor Docking");
    expect(await page.evaluate(() => (window as any).__figsmith.doc().motion.beats[0].title)).toBe("Receptor Docking");
    expect(origTitle.length).toBeGreaterThan(0);

    // 5. Scrub & live render verification (0%, 50%, 96% credit slate — all 3 distinct!)
    const ruler = page.getByTestId("motion-ruler");
    const rb = (await ruler.boundingBox())!;
    const clickRulerAt = async (frac: number) => {
      await page.mouse.click(rb.x + Math.max(2, Math.min(rb.width - 2, rb.width * frac)), rb.y + rb.height / 2);
      await waitForRendererIdle(page);
    };

    await clickRulerAt(0.01);
    const d0 = await sampleCanvasDigest(page);
    await clickRulerAt(0.5);
    const d50 = await sampleCanvasDigest(page);
    if (SHOT_DIR) {
      await page.screenshot({ path: path.join(SHOT_DIR, `motion_dock_${chrome}_mid.png`) });
    }
    await clickRulerAt(0.96);
    const d96 = await sampleCanvasDigest(page);
    expect(d0).not.toBe(d50);
    expect(d50).not.toBe(d96);

    // 6. Play/Pause via Space + strict 0 Hz idle return
    await clickRulerAt(0.02);
    const tcBefore = await page.getByTestId("motion-timecode").innerText();
    const framesBeforePlay = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
    await page.getByTestId("stage").focus();
    await page.keyboard.press("Space");
    await expect.poll(() => page.getByTestId("motion-timecode").innerText()).not.toBe(tcBefore);
    const framesDuring = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
    expect(framesDuring).toBeGreaterThan(framesBeforePlay);

    await page.keyboard.press("Space");
    await expect.poll(() => page.evaluate(() => (window as any).__figsmith.playback.getState().playing)).toBe(false);
    await waitForRendererIdle(page);
    const fPause0 = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
    await page.waitForTimeout(450);
    const fPause1 = await page.evaluate(() => (window as any).__figsmith.renderer.stats.frames);
    expect(fPause1 - fPause0).toBe(0);

    // 7. Clicking a track in MotionDock and pressing Backspace TWICE removes tracks ONLY and NEVER deletes scene nodes (C2/C3!)
    const nodeCountBefore = await page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length);
    const tracksBefore = await page.evaluate(() => (window as any).__figsmith.doc().motion.tracks.length);
    const firstTrackNodeId = await page.getByTestId("motion-track-gutter").first().getAttribute("data-node-id");
    await page.getByTestId("motion-track-gutter").first().click();
    await page.keyboard.press("Backspace");
    await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().motion.tracks.length)).toBe(tracksBefore - 1);
    // Press Backspace a 2nd time immediately (focus MUST stay in MotionDock, NOT fall through to canvas delete!)
    await page.keyboard.press("Backspace");
    await page.waitForTimeout(100);
    const nodeCountAfter = await page.evaluate(() => Object.keys((window as any).__figsmith.doc().nodes).length);
    expect(nodeCountAfter).toBe(nodeCountBefore);
    expect(await page.evaluate((id) => Boolean((window as any).__figsmith.doc().nodes[id!]), firstTrackNodeId)).toBe(true);
    // Restore removed track via Undo
    await page.keyboard.press(`${mod}+z`);
    await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().motion.tracks.length)).toBe(tracksBefore);

    // 8. Add Beat, drag-to-retime right handle, and Delete Beat (verifying durationS trims back cleanly!)
    const bBefore = await page.getByTestId("motion-beat-bar").count();
    await page.getByTestId("motion-add-beat-btn").click();
    await expect(page.getByTestId("motion-beat-bar")).toHaveCount(bBefore + 1);

    const endBefore = await page.evaluate(() => {
      const beats = (window as any).__figsmith.doc().motion.beats;
      return beats[beats.length - 1].endS;
    });
    const lastRightHandle = page.getByTestId("motion-beat-handle-right").last();
    const hb = (await lastRightHandle.boundingBox())!;
    await page.mouse.move(hb.x + hb.width / 2, hb.y + hb.height / 2);
    await page.mouse.down();
    await page.mouse.move(hb.x + hb.width / 2 + 45, hb.y + hb.height / 2, { steps: 6 });
    await page.mouse.up();
    const endAfter = await page.evaluate(() => {
      const beats = (window as any).__figsmith.doc().motion.beats;
      return beats[beats.length - 1].endS;
    });
    expect(endAfter).toBeGreaterThan(endBefore);

    await page.getByTestId("motion-delete-beat-btn").click();
    await expect(page.getByTestId("motion-beat-bar")).toHaveCount(bBefore);
    // Duration trims back from extended dead tail!
    await expect.poll(() => page.evaluate(() => (window as any).__figsmith.doc().motion.durationS)).toBeLessThan(endAfter);

    // 9. Copilot Animate Mode handoff + scroll-reachability check (C1!)
    await page.getByTestId("motion-ai-animate-btn").click();
    const drawer = page.getByTestId("personal-ai-drawer");
    await expect(drawer).toBeVisible();
    await expect(drawer.getByTestId("ai-mode-animate")).toHaveAttribute("aria-selected", "true");
    await expect(drawer.getByTestId("ai-byoa-subtitle")).toContainText("$0 FigSmith AI fees");
    const prefilled = await drawer.locator("#ai-prompt-textarea").inputValue();
    expect(prefilled.trim().length).toBeGreaterThan(20);
    expect(await countVisibleNativeSelects(page)).toBe(0);
    // Verify .ai-dock stays strictly constrained to .right-track and Auto CTA is reachable via .dock-body scroll
    const drawerGeom = await page.evaluate(() => {
      const dockEl = document.querySelector('[data-testid="personal-ai-drawer"]') as HTMLElement;
      const trackEl = document.querySelector(".right-track") as HTMLElement;
      const bodyEl = dockEl.querySelector(".dock-body") as HTMLElement;
      return {
        dockH: Math.round(dockEl.getBoundingClientRect().height),
        trackH: Math.round(trackEl.getBoundingClientRect().height),
        scrollable: bodyEl.scrollHeight >= bodyEl.clientHeight,
      };
    });
    expect(drawerGeom.dockH).toBeLessThanOrEqual(drawerGeom.trackH + 1);
    expect(drawerGeom.scrollable).toBe(true);
    const autoBtn = drawer.getByTestId("ai-animate-zero-ai-btn");
    await autoBtn.scrollIntoViewIfNeeded();
    await expect(autoBtn).toBeVisible();
    const autoBox = (await autoBtn.boundingBox())!;
    expect(autoBox.y + autoBox.height).toBeLessThanOrEqual(900 - 28 + 2);
    if (SHOT_DIR && chrome === "dark") {
      await page.screenshot({ path: path.join(SHOT_DIR, `motion_copilot_animate_${chrome}.png`) });
    }
    await page.keyboard.press("Escape");
    await expect(drawer).toHaveCount(0);

    // 10. Export Animated Video dialog: verify <3s CC-BY block, locked CC-BY switch, and valid GIF89a + WebP + PNG-ZIP export!
    await page.evaluate(() => {
      const f = (window as any).__figsmith;
      const d = f.doc();
      const m = d.motion;
      const tooShortMotion = {
        ...m,
        durationS: 1.0,
        seamlessLoop: false,
        beats: m.beats.slice(0, 1).map((b: any) => ({ ...b, startS: 0, endS: 1.0 })),
        tracks: m.tracks.slice(0, 4).map((tr: any) => ({
          ...tr,
          actions: tr.actions.slice(0, 1).map((a: any) => ({ ...a, startS: 0, durationS: 0.6 })),
        })),
      };
      f.docStore.commit([{ op: "motion", motion: tooShortMotion }], "Shorten clip below 3s CC-BY floor");
    });

    await page.getByTestId("motion-export-btn").click();
    const dlg = page.getByTestId("motion-export-dialog");
    await expect(dlg).toBeVisible();
    await expect(dlg.getByTestId("motion-encoder-badge")).toBeVisible();
    expect(await countVisibleNativeSelects(page)).toBe(0);

    // Verify blocking error banner when non-looping CC-BY video is < 3.0s
    await expect(dlg.getByTestId("motion-export-validation-errors")).toBeVisible();
    await expect(dlg.getByTestId("motion-export-run-btn")).toBeDisabled();

    // Update to valid 3.0s seamlessLoop (meets >= 3.0s mandatory CC-BY attribution floor -> fast 45-frame 15fps export)
    await page.evaluate(() => {
      const f = (window as any).__figsmith;
      const d = f.doc();
      const m = d.motion;
      const validLoopMotion = {
        ...m,
        durationS: 3.0,
        seamlessLoop: true,
        beats: m.beats.slice(0, 1).map((b: any) => ({ ...b, startS: 0, endS: 3.0, camera: null })),
        tracks: m.tracks.slice(0, 4).map((tr: any) => ({
          ...tr,
          actions: [{ kind: "pulse_highlight", strength: 0.5, startS: 0.2, durationS: 1.2, easing: "ease_in_out" }],
        })),
      };
      f.docStore.commit([{ op: "motion", motion: validLoopMotion }], "Valid 3s seamless loop for export");
    });
    await expect(dlg.getByTestId("motion-export-validation-errors")).toHaveCount(0);
    await expect(dlg.getByTestId("motion-export-run-btn")).toBeEnabled();

    // Verify mandatory CC-BY Credit Slate is locked ON with full contrast (opacity === 1, green track!)
    const creditSwitch = dlg.getByTestId("export-credit-slate-toggle");
    await expect(creditSwitch).toHaveAttribute("aria-checked", "true");
    await expect(dlg.getByTestId("export-credit-locked-badge")).toContainText("Required · Locked ON");
    const creditStyle = await creditSwitch.evaluate((el) => {
      const track = el.querySelector(".switch-track") as HTMLElement;
      return {
        opacity: Number(getComputedStyle(el).opacity),
        trackBg: getComputedStyle(track).backgroundColor,
      };
    });
    expect(creditStyle.opacity).toBe(1);
    const rgbMatch = creditStyle.trackBg.match(/\d+/g)?.map(Number) ?? [0, 0, 0];
    expect(rgbMatch[1]).toBeGreaterThan(rgbMatch[0]); // green channel dominates (var(--green))

    // 10a. Export GIF89a
    await dlg.getByTestId("export-format-gif").click();
    await dlg.getByTestId("export-quality-draft").click();
    await dlg.getByTestId("export-preset-picker").click();
    await page.getByRole("option", { name: /Square 1:1/ }).click();
    await dlg.getByTestId("export-fps-15").click();
    if (SHOT_DIR) {
      await page.screenshot({ path: path.join(SHOT_DIR, `motion_export_${chrome}.png`) });
    }
    await dlg.getByTestId("motion-export-run-btn").click();

    await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".gif")), null, {
      timeout: 30_000,
    });
    const gif = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".gif")));
    expect(String.fromCharCode(...gif.bytes.slice(0, 6))).toBe("GIF89a");
    expect(gif.size).toBeGreaterThan(1024);
    await expect(dlg.getByTestId("motion-export-complete")).toBeVisible();

    // 10b. On dark run, also verify Animated WebP (RIFF...WEBPVP8X) and PNG-ZIP (PK + encode_mp4.sh + ATTRIBUTION.md)
    if (chrome === "dark") {
      await dlg.getByTestId("export-format-webp").click();
      await dlg.getByTestId("motion-export-run-btn").click();
      await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".webp")), null, {
        timeout: 30_000,
      });
      const webp = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".webp")));
      expect(String.fromCharCode(...webp.bytes.slice(0, 4))).toBe("RIFF");
      expect(String.fromCharCode(...webp.bytes.slice(8, 16))).toBe("WEBPVP8X");

      await dlg.getByTestId("export-format-png-zip").click();
      await dlg.getByTestId("export-fps-15").click();
      await dlg.getByTestId("motion-export-run-btn").click();
      await page.waitForFunction(() => (window as any).__saved.some((s: any) => s.name.endsWith(".zip")), null, {
        timeout: 30_000,
      });
      const zip = await page.evaluate(() => (window as any).__saved.find((s: any) => s.name.endsWith(".zip")));
      expect(zip.bytes.slice(0, 4)).toEqual([80, 75, 3, 4]);
      expect(zip.ascii).toContain("encode_mp4.sh");
      expect(zip.ascii).toContain("ATTRIBUTION.md");
    }

    await page.keyboard.press("Escape");
    await expect(dlg).toHaveCount(0);

    // 11. Narrow desktop width check (1240×800 & 900×700 in Manuscript Plate mode): zero CanvasRibbon & MotionDock overflow (H1!)
    await page.evaluate(() => (window as any).__figsmith.studio.set({ mode: "plate" }));
    for (const [vw, vh] of [
      [1240, 800],
      [900, 700],
    ] as const) {
      await page.setViewportSize({ width: vw, height: vh });
      await expect
        .poll(() =>
          page.evaluate(() => {
            const ribbon = document.querySelector('[data-testid="canvas-ribbon"]') as HTMLElement;
            const inspToggle = document.querySelector('[data-testid="ribbon-inspector-toggle"]')!.getBoundingClientRect();
            return {
              docOk: document.documentElement.scrollWidth <= window.innerWidth,
              ribbonOk: ribbon.scrollWidth <= ribbon.clientWidth + 1,
              inspVisible: inspToggle.right <= window.innerWidth + 1,
            };
          }),
        )
        .toEqual({ docOk: true, ribbonOk: true, inspVisible: true });
    }
    await page.setViewportSize({ width: 1240, height: 800 });
    await expect
      .poll(async () => {
        const expBtnBox = await page.getByTestId("motion-export-btn").boundingBox();
        const dockNarrowBox = await page.getByTestId("motion-dock").boundingBox();
        if (!expBtnBox || !dockNarrowBox) return false;
        return expBtnBox.x + expBtnBox.width <= dockNarrowBox.x + dockNarrowBox.width + 1;
      })
      .toBe(true);

    // Restore 1440×900, close dock, and verify exact 860×776 unobstructed stage is restored
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.getByTestId("ribbon-animate-btn").click();
    await expect(page.getByTestId("motion-dock")).toHaveCount(0);
    await expect
      .poll(async () => {
        const b = await page.getByTestId("stage").boundingBox();
        return b ? `${Math.round(b.width)}x${Math.round(b.height)}` : "";
      })
      .toBe("860x776");
  });
}
