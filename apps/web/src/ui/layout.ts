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
export const LEFT_MIN_W = 200;
export const LEFT_MAX_W = 520;
export const BROWSER_W = LEFT_W;
export const RAIL_W = 44;
export const INSPECTOR_W = 320;
export const INSPECTOR_MIN_W = 240;
export const INSPECTOR_MAX_W = 560;
export const MIN_CANVAS_W = 320;
export const MAC_TITLEBAR_INSET = 78;
export const MOTION_DOCK_H = 224;
export const MOTION_DOCK_MIN_H = 190;
export const MOTION_DOCK_MAX_H = 320;
export const MIN_STAGE_H = 220;

export type Tier = "full" | "rail" | "sheet" | "compact" | "tiny";

export type StudioLayout = {
  tier: Tier;
  width: number;
  height: number;
  left: { mode: "browser" | "rail" | "none"; width: number };
  /** Floating 260 px browser drawer when left rail is collapsed. */
  floatingBrowserWidth: number;
  inspector: { mode: "dock" | "sheet"; width: number };
  motionDock: { open: boolean; height: number };
  canvas: { x: number; y: number; width: number; height: number };
  rows: { header: number; toolbar: number; ribbon: number; notices: number; center: number; status: number; footer: number };
  titlebarInset: number;
  header: { condenseLabels: boolean; showTitle: boolean };
  ribbon: { modeMenu: boolean; collapseSecondary: boolean; compact: boolean };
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
    leftWidth?: number;
    inspectorWidth?: number;
    motionDockOpen?: boolean;
    motionDockHeight?: number;
  } = {},
): StudioLayout {
  const w = Math.max(0, Math.floor(width));
  const h = Math.max(0, Math.floor(height));

  // Breakpoints (§2):
  // >= 1200 px: full resizable library (default 260 px) + docked resizable inspector (default 320 px)
  // 1000..1199 px: 44 px rail + docked resizable inspector, condensed header labels
  // < 1000 px: 44 px rail (or none < 640 px) + dismissible inspector drawer sheet
  const tier: Tier =
    w >= 1200 ? "full" : w >= 1000 ? "rail" : w >= 640 ? "sheet" : w >= 480 ? "compact" : "tiny";

  const wantInsp = opts.inspectorHidden
    ? 0
    : Math.round(Math.max(INSPECTOR_MIN_W, Math.min(INSPECTOR_MAX_W, opts.inspectorWidth ?? INSPECTOR_W)));

  const leftMaxForViewport = Math.max(LEFT_MIN_W, Math.min(LEFT_MAX_W, w - wantInsp - MIN_CANVAS_W));
  const wantLeft = Math.round(Math.max(LEFT_MIN_W, Math.min(leftMaxForViewport, opts.leftWidth ?? LEFT_W)));

  const left =
    tier === "full" && !opts.leftCollapsed
      ? { mode: "browser" as const, width: wantLeft }
      : tier === "full" || tier === "rail" || tier === "sheet"
        ? { mode: "rail" as const, width: RAIL_W }
        : { mode: "none" as const, width: 0 };

  const inspMaxForViewport = Math.max(INSPECTOR_MIN_W, Math.min(INSPECTOR_MAX_W, w - left.width - MIN_CANVAS_W));
  const clampedInsp = opts.inspectorHidden ? 0 : Math.min(wantInsp, inspMaxForViewport);

  const inspector =
    tier === "full" || tier === "rail"
      ? { mode: "dock" as const, width: clampedInsp }
      : { mode: "sheet" as const, width: 0 };

  const notices = (opts.noticeHeights ?? []).reduce((a, b) => a + Math.max(0, b), 0);
  const workspaceH = Math.max(0, h - HEADER_H - FOOTER_H - notices);
  const fullCanvasH = Math.max(0, workspaceH - RIBBON_H);
  const wantDockH = Math.round(
    Math.max(MOTION_DOCK_MIN_H, Math.min(MOTION_DOCK_MAX_H, opts.motionDockHeight ?? MOTION_DOCK_H)),
  );
  const dockH = opts.motionDockOpen ? Math.min(wantDockH, Math.max(0, fullCanvasH - MIN_STAGE_H)) : 0;
  const canvasH = Math.max(0, fullCanvasH - dockH);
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
    motionDock: {
      open: Boolean(opts.motionDockOpen) && dockH > 0,
      height: dockH,
    },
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
      modeMenu: Math.max(0, w - left.width) < 1140,
      collapseSecondary: Math.max(0, w - left.width) < 1040,
      compact: Math.max(0, w - left.width) < 920,
    },
  };
}
