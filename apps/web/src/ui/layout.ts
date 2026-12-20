// Window/density budget (docs/UI_CRAFT_REDESIGN.md §2). Pure function so the
// exact dock rectangles are unit-testable; the shell's CSS grid consumes it.

export const TOOLBAR_H = 46;
export const STATUS_H = 28;
export const NOTICE_MIN_H = 32;
export const RAIL_W = 48;
export const BROWSER_W = 248;
export const MAC_TITLEBAR_INSET = 78;

export type Tier = "full" | "rail" | "sheet" | "compact" | "tiny";

export type StudioLayout = {
  tier: Tier;
  width: number;
  height: number;
  left: { mode: "browser" | "rail" | "none"; width: number };
  /** Floating 248 px browser that overlays the canvas (rail tiers). */
  floatingBrowserWidth: number;
  inspector: { mode: "dock" | "sheet"; width: number };
  canvas: { width: number; height: number };
  rows: { toolbar: number; notices: number; center: number; status: number };
  titlebarInset: number;
  /** Toolbar progressive collapse: title → Undo/Redo into More → single mode menu. */
  toolbar: { showTitle: boolean; showUndoRedo: boolean; showLabels: boolean; modeMenu: boolean; oneMenu: boolean };
};

export function computeLayout(
  width: number,
  height: number,
  opts: { noticeHeights?: number[]; macTauri?: boolean } = {},
): StudioLayout {
  const w = Math.max(0, Math.floor(width));
  const h = Math.max(0, Math.floor(height));
  const tier: Tier = w >= 1400 ? "full" : w >= 1080 ? "rail" : w >= 760 ? "sheet" : w >= 480 ? "compact" : "tiny";
  const left =
    tier === "full"
      ? { mode: "browser" as const, width: BROWSER_W }
      : tier === "rail" || tier === "sheet"
        ? { mode: "rail" as const, width: RAIL_W }
        : { mode: "none" as const, width: 0 };
  const inspector =
    tier === "full"
      ? { mode: "dock" as const, width: 340 }
      : tier === "rail"
        ? { mode: "dock" as const, width: 300 }
        : { mode: "sheet" as const, width: 0 };
  const notices = (opts.noticeHeights ?? []).reduce((a, b) => a + Math.max(0, b), 0);
  const center = Math.max(0, h - TOOLBAR_H - STATUS_H - notices);
  const inset = opts.macTauri ? MAC_TITLEBAR_INSET : 0;
  const avail = w - inset;
  return {
    tier,
    width: w,
    height: h,
    left,
    floatingBrowserWidth: left.mode === "rail" ? Math.min(BROWSER_W, Math.max(0, w - RAIL_W - 16)) : 0,
    inspector,
    canvas: { width: Math.max(0, w - left.width - inspector.width), height: center },
    rows: { toolbar: TOOLBAR_H, notices, center, status: STATUS_H },
    titlebarInset: inset,
    toolbar: {
      showTitle: avail >= 1040,
      showUndoRedo: w >= 980,
      showLabels: avail >= 1000,
      modeMenu: w < 860,
      oneMenu: w < 480,
    },
  };
}
