import { describe, expect, it } from "vitest";
import { computeLayout } from "../ui/layout";

describe("studio layout budget (DESIGN_SYSTEM_AND_UX §2)", () => {
  it("1280×720: 48 rail + 932 canvas + 300 inspector; 44 + 648 + 28 rows", () => {
    const l = computeLayout(1280, 720);
    expect(l.left).toEqual({ mode: "rail", width: 48 });
    expect(l.canvas).toEqual({ width: 932, height: 648 });
    expect(l.inspector).toEqual({ mode: "dock", width: 300 });
    expect(l.left.width + l.canvas.width + l.inspector.width).toBe(1280);
    expect(l.rows.toolbar + l.rows.center + l.rows.status).toBe(720);
    expect(l.floatingBrowserWidth).toBe(248);
  });
  it("1440×900: 248 browser + 852 canvas + 340 inspector; 44 + 828 + 28 rows", () => {
    const l = computeLayout(1440, 900);
    expect(l.left).toEqual({ mode: "browser", width: 248 });
    expect(l.canvas).toEqual({ width: 852, height: 828 });
    expect(l.inspector).toEqual({ mode: "dock", width: 340 });
    expect(l.left.width + l.canvas.width + l.inspector.width).toBe(1440);
  });
  it("never allocates more columns than the viewport (zero horizontal overflow)", () => {
    for (let w = 320; w <= 2560; w += 7) {
      const l = computeLayout(w, 800, { noticeHeights: [32, 32] });
      expect(l.left.width + l.canvas.width + l.inspector.width).toBeLessThanOrEqual(w);
      expect(l.canvas.width).toBeGreaterThanOrEqual(0);
    }
  });
  it("subtracts measured notice rows from the center row only", () => {
    const l = computeLayout(1440, 900, { noticeHeights: [32, 40] });
    expect(l.rows.center).toBe(900 - 44 - 28 - 72);
  });
  it("reserves the 78 px traffic-light inset only inside Tauri on macOS", () => {
    expect(computeLayout(1280, 720, { macTauri: true }).titlebarInset).toBe(78);
    expect(computeLayout(1280, 720).titlebarInset).toBe(0);
  });
  it("inspector becomes a sheet below 1080 and rail disappears below 760", () => {
    expect(computeLayout(1000, 700).inspector.mode).toBe("sheet");
    expect(computeLayout(700, 700).left.mode).toBe("none");
  });
});
