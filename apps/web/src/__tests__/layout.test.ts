import { describe, expect, it } from "vitest";
import {
  computeLayout,
  FOOTER_H,
  HEADER_H,
  INSPECTOR_W,
  LEFT_W,
  MOTION_DOCK_H,
  MOTION_DOCK_MAX_H,
  MOTION_DOCK_MIN_H,
  RAIL_W,
  RIBBON_H,
} from "../ui/layout";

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

  it("preserves exact 860×776 stage when MotionDock is closed and subtracts dock height cleanly when open", () => {
    const closed = computeLayout(1440, 900, { motionDockOpen: false });
    expect(closed.canvas).toEqual({ x: 260, y: 96, width: 860, height: 776 });
    expect(closed.motionDock).toEqual({ open: false, height: 0 });

    const open = computeLayout(1440, 900, { motionDockOpen: true });
    expect(open.motionDock).toEqual({ open: true, height: MOTION_DOCK_H });
    expect(open.canvas).toEqual({ x: 260, y: 96, width: 860, height: 776 - MOTION_DOCK_H });
    expect(open.canvas.height).toBe(552);
    expect(open.rows.header + open.rows.ribbon + open.canvas.height + open.motionDock.height + open.rows.footer).toBe(900);

    // Clamps custom dock heights to [190, 320]
    expect(computeLayout(1440, 900, { motionDockOpen: true, motionDockHeight: 90 }).motionDock.height).toBe(MOTION_DOCK_MIN_H);
    expect(computeLayout(1440, 900, { motionDockOpen: true, motionDockHeight: 500 }).motionDock.height).toBe(MOTION_DOCK_MAX_H);

    // Zero overflow across widths 320..2560 when dock is open
    for (let w = 320; w <= 2560; w += 17) {
      const l = computeLayout(w, 800, { motionDockOpen: true });
      expect(l.left.width + l.canvas.width + l.inspector.width).toBeLessThanOrEqual(w);
      expect(l.canvas.width).toBeGreaterThanOrEqual(0);
      expect(l.canvas.height).toBeGreaterThanOrEqual(220);
    }

    // Bench-width ribbon condensation across narrow desktop viewports (1366..800px)
    const w1366 = computeLayout(1366, 768);
    expect(w1366.ribbon.modeMenu).toBe(true);
    const mid = computeLayout(1240, 800);
    expect(mid.left.width).toBe(LEFT_W);
    expect(mid.ribbon.modeMenu).toBe(true);
    expect(mid.ribbon.collapseSecondary).toBe(true);
    expect(computeLayout(900, 700).ribbon.compact).toBe(true);
    expect(computeLayout(800, 700).ribbon.compact).toBe(true);

    // Multi-tab 32px tab bar notice reduces stage height cleanly with MotionDock open
    const multi = computeLayout(1440, 900, { noticeHeights: [32], motionDockOpen: true });
    expect(multi.canvas.height).toBe(520);
    expect(multi.rows.header + multi.rows.notices + multi.rows.ribbon + multi.canvas.height + multi.motionDock.height + multi.rows.footer).toBe(900);
  });
});
