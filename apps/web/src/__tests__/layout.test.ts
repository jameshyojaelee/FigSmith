import { describe, expect, it } from "vitest";
import { computeLayout, FOOTER_H, HEADER_H, INSPECTOR_W, LEFT_W, RAIL_W, RIBBON_H } from "../ui/layout";

describe("FigSmith V2 Bio for Humanity shell layout budget (FIGSMITH_V2_PIXELOLOGY_CRAFT §1–§2)", () => {
  it("1440×900: 260 library + 860×776 unobstructed canvas well at (260,96) + 320 inspector; 54 + 42 + 776 + 28", () => {
    const l = computeLayout(1440, 900);
    expect(HEADER_H).toBe(54);
    expect(RIBBON_H).toBe(42);
    expect(FOOTER_H).toBe(28);
    expect(l.left).toEqual({ mode: "browser", width: LEFT_W });
    expect(l.inspector).toEqual({ mode: "dock", width: INSPECTOR_W });
    expect(l.canvas).toEqual({ x: 260, y: 96, width: 860, height: 776 });
    expect(l.left.width + l.canvas.width + l.inspector.width).toBe(1440);
    expect(l.rows.header + l.rows.ribbon + l.canvas.height + l.rows.footer).toBe(900);
  });

  it("1024×768: 44 px collapsed rail + 660×644 canvas + 320 inspector, condensed header labels", () => {
    const l = computeLayout(1024, 768);
    expect(l.left).toEqual({ mode: "rail", width: RAIL_W });
    expect(l.inspector).toEqual({ mode: "dock", width: INSPECTOR_W });
    expect(l.canvas).toEqual({ x: 44, y: 96, width: 660, height: 644 });
    expect(l.header.condenseLabels).toBe(true);
    expect(l.ribbon.modeMenu).toBe(true);
  });

  it("never allocates more columns than the viewport (zero horizontal overflow)", () => {
    for (let w = 320; w <= 2560; w += 7) {
      const l = computeLayout(w, 800, { noticeHeights: [32] });
      expect(l.left.width + l.canvas.width + l.inspector.width).toBeLessThanOrEqual(w);
      expect(l.canvas.width).toBeGreaterThanOrEqual(0);
    }
  });

  it("reserves the 78 px traffic-light inset only in windowed Tauri on macOS, retaining 54 px header height", () => {
    const mac = computeLayout(1440, 900, { macTauri: true });
    expect(mac.titlebarInset).toBe(78);
    expect(mac.rows.header).toBe(54);
    expect(computeLayout(1440, 900, { macTauri: true, fullscreen: true }).titlebarInset).toBe(0);
    expect(computeLayout(1440, 900).titlebarInset).toBe(0);
  });

  it("supports sidebar collapse toggle and inspector toggle at desktop widths", () => {
    const collapsed = computeLayout(1440, 900, { leftCollapsed: true, inspectorHidden: true });
    expect(collapsed.left).toEqual({ mode: "rail", width: RAIL_W });
    expect(collapsed.inspector).toEqual({ mode: "dock", width: 0 });
    expect(collapsed.canvas.width).toBe(1440 - RAIL_W);
  });

  it("switches inspector to dismissible drawer sheet below 1000 px", () => {
    const l = computeLayout(960, 720);
    expect(l.inspector).toEqual({ mode: "sheet", width: 0 });
    expect(l.left).toEqual({ mode: "rail", width: RAIL_W });
    expect(computeLayout(600, 700).left).toEqual({ mode: "none", width: 0 });
    expect(computeLayout(860, 700).ribbon.collapseSecondary).toBe(true);
  });
});
