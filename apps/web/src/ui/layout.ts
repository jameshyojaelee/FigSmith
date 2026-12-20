// V2 Bio for Humanity shell geometry budget (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §1–§2).
// Pure deterministic calculation so exact panel rectangles are unit-testable.
// Root: 54 px header · minmax(0,1fr) workspace · 28 px footer.
// Workspace: 260 px full-height left library · bench (42 px canvas ribbon over [canvas well | 320 px inspector]).
// At 1440×900: unobstructed canvas well is 860×776 at (260, 96).

export const HEADER_H = 54;
export const TOOLBAR_H = HEADER_H; // alias for compatibility
export const RIBBON_H = 42;
export const FOOTER_H = 28;
export const STATUS_H = FOOTER_H;
export const NOTICE_MIN_H = 32;
export const LEFT_W = 260;
export const BROWSER_W = LEFT_W;
export const RAIL_W = 44;
export const INSPECTOR_W = 320;
export const MAC_TITLEBAR_INSET = 78;

export type Tier = "full" | "rail" | "sheet" | "compact" | "tiny";

export type StudioLayout = {
  tier: Tier;
  width: number;
  height: number;
  left: { mode: "browser" | "rail" | "none"; width: number };
  /** Floating 260 px browser drawer when left rail is collapsed. */
  floatingBrowserWidth: number;
  inspector: { mode: "dock" | "sheet"; width: number };
  canvas: { x: number; y: number; width: number; height: number };
  rows: { header: number; toolbar: number; ribbon: number; notices: number; center: number; status: number; footer: number };
  titlebarInset: number;
  header: { condenseLabels: boolean; showTitle: boolean };
  ribbon: { modeMenu: boolean; collapseSecondary: boolean };
};

export function computeLayout(
  width: number,
  height: number,
  opts: {
    noticeHeights?: number[];
    macTauri?: boolean;
    fullscreen?: boolean;
    leftCollapsed?: boolean;
    inspectorHidden?: boolean;
  } = {},
): StudioLayout {
  const w = Math.max(0, Math.floor(width));
  const h = Math.max(0, Math.floor(height));

  // Breakpoints (§2):
  // >= 1200 px: full 260 px library + 320 px docked inspector
  // 1000..1199 px: 44 px rail + 320 px docked inspector, condensed header labels
  // < 1000 px: 44 px rail (or none < 640 px) + dismissible inspector drawer sheet
  const tier: Tier =
    w >= 1200 ? "full" : w >= 1000 ? "rail" : w >= 640 ? "sheet" : w >= 480 ? "compact" : "tiny";

  const left =
    tier === "full" && !opts.leftCollapsed
      ? { mode: "browser" as const, width: LEFT_W }
      : tier === "full" || tier === "rail" || tier === "sheet"
        ? { mode: "rail" as const, width: RAIL_W }
        : { mode: "none" as const, width: 0 };

  const inspector =
    tier === "full" || tier === "rail"
      ? { mode: "dock" as const, width: opts.inspectorHidden ? 0 : INSPECTOR_W }
      : { mode: "sheet" as const, width: 0 };

  const notices = (opts.noticeHeights ?? []).reduce((a, b) => a + Math.max(0, b), 0);
  const workspaceH = Math.max(0, h - HEADER_H - FOOTER_H - notices);
  const canvasH = Math.max(0, workspaceH - RIBBON_H);
  const canvasW = Math.max(0, w - left.width - inspector.width);
  const inset = opts.macTauri && !opts.fullscreen ? MAC_TITLEBAR_INSET : 0;

  return {
    tier,
    width: w,
    height: h,
    left,
    floatingBrowserWidth:
      left.mode === "rail"
        ? Math.min(LEFT_W, Math.max(0, w - RAIL_W - 16))
        : left.mode === "none"
          ? Math.min(LEFT_W, Math.max(0, w - 16))
          : 0,
    inspector,
    canvas: {
      x: left.width,
      y: HEADER_H + notices + RIBBON_H,
      width: canvasW,
      height: canvasH,
    },
    rows: {
      header: HEADER_H,
      toolbar: HEADER_H,
      ribbon: RIBBON_H,
      notices,
      center: workspaceH,
      status: FOOTER_H,
      footer: FOOTER_H,
    },
    titlebarInset: inset,
    header: {
      condenseLabels: w < 1200,
      showTitle: w - inset >= 920,
    },
    ribbon: {
      modeMenu: w < 1040,
      collapseSecondary: w < 900,
    },
  };
}
