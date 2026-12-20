// Shared camera (per window, never persisted into the scene).
// Usable-rect aware fit: compensates for floating bottom dock (80 px), open floating library (264 px),
// and proof banner so the paper always centers cleanly in the unobscured stage region (§3).
import { useSyncExternalStore } from "react";
import { BASE_PX_PER_MM, MAX_ZOOM, MIN_ZOOM, type CameraState } from "../render/CanvasRenderer";

export type StageInsets = { left: number; right: number; top: number; bottom: number };

type VP = {
  camera: CameraState;
  cssW: number;
  cssH: number;
  insets: StageInsets;
  pointerMm: [number, number] | null;
  fitMode: boolean;
  interacting: boolean;
};

const DEFAULT_INSETS: StageInsets = { left: 0, right: 0, top: 0, bottom: 80 };

let vp: VP = {
  camera: { cx: 91.5, cy: 67.5, zoom: 1 },
  cssW: 800,
  cssH: 600,
  insets: { ...DEFAULT_INSETS },
  pointerMm: null,
  fitMode: true,
  interacting: false,
};
const listeners = new Set<() => void>();

export const viewport = {
  get: () => vp,
  set(patch: Partial<VP>) {
    vp = { ...vp, ...patch };
    if (patch.camera) {
      vp.camera = { ...patch.camera, zoom: Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, patch.camera.zoom)) };
    }
    listeners.forEach((l) => l());
  },
  subscribe(fn: () => void) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
  /** Update usable-rect insets and refit ONLY when currently in Fit mode. */
  setInsets(next: Partial<StageInsets>, docSize?: { widthMm: number; heightMm: number }) {
    const merged: StageInsets = {
      left: next.left ?? vp.insets.left,
      right: next.right ?? vp.insets.right,
      top: next.top ?? vp.insets.top,
      bottom: next.bottom ?? vp.insets.bottom,
    };
    if (
      merged.left === vp.insets.left &&
      merged.right === vp.insets.right &&
      merged.top === vp.insets.top &&
      merged.bottom === vp.insets.bottom
    ) {
      return;
    }
    if (vp.fitMode && docSize) {
      viewport.fit(docSize.widthMm, docSize.heightMm, merged);
    } else {
      viewport.set({ insets: merged });
    }
  },
  /** Fit the artboard with 24 px padding inside the unobscured stage rect, shifting camera center by (fullCenter - usableCenter) / k. */
  fit(widthMm: number, heightMm: number, customInsets?: Partial<StageInsets>) {
    const insets: StageInsets = customInsets
      ? {
          left: customInsets.left ?? vp.insets.left,
          right: customInsets.right ?? vp.insets.right,
          top: customInsets.top ?? vp.insets.top,
          bottom: customInsets.bottom ?? vp.insets.bottom,
        }
      : vp.insets;
    const pad = 24;
    const usableW = Math.max(64, vp.cssW - insets.left - insets.right);
    const usableH = Math.max(64, vp.cssH - insets.top - insets.bottom);
    const rawZ = Math.min(
      Math.max(16, usableW - 2 * pad) / (widthMm * BASE_PX_PER_MM),
      Math.max(16, usableH - 2 * pad) / (heightMm * BASE_PX_PER_MM),
    );
    const zoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, rawZ));
    const k = BASE_PX_PER_MM * zoom;
    const fullCenterX = vp.cssW / 2;
    const fullCenterY = vp.cssH / 2;
    const usableCenterX = insets.left + usableW / 2;
    const usableCenterY = insets.top + usableH / 2;
    const cx = widthMm / 2 + (fullCenterX - usableCenterX) / k;
    const cy = heightMm / 2 + (fullCenterY - usableCenterY) / k;
    viewport.set({ camera: { cx, cy, zoom }, fitMode: true, insets });
  },
  actual(widthMm: number, heightMm: number) {
    const { insets, cssW, cssH } = vp;
    const k = BASE_PX_PER_MM;
    const usableW = Math.max(64, cssW - insets.left - insets.right);
    const usableH = Math.max(64, cssH - insets.top - insets.bottom);
    const cx = widthMm / 2 + (cssW / 2 - (insets.left + usableW / 2)) / k;
    const cy = heightMm / 2 + (cssH / 2 - (insets.top + usableH / 2)) / k;
    viewport.set({ camera: { cx, cy, zoom: 1 }, fitMode: false });
  },
  /** Anchor zoom at a screen point (CSS px relative to the stage). */
  zoomAt(factor: number, sx: number, sy: number) {
    const { camera: c, cssW, cssH } = vp;
    const nz = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, c.zoom * factor));
    const k0 = BASE_PX_PER_MM * c.zoom,
      k1 = BASE_PX_PER_MM * nz;
    const wx = (sx - cssW / 2) / k0 + c.cx,
      wy = (sy - cssH / 2) / k0 + c.cy;
    viewport.set({ camera: { cx: wx - (sx - cssW / 2) / k1, cy: wy - (sy - cssH / 2) / k1, zoom: nz }, fitMode: false });
  },
  panBy(dxCss: number, dyCss: number) {
    const k = BASE_PX_PER_MM * vp.camera.zoom;
    viewport.set({ camera: { ...vp.camera, cx: vp.camera.cx - dxCss / k, cy: vp.camera.cy - dyCss / k }, fitMode: false });
  },
};

export function useViewport<T>(sel: (v: VP) => T): T {
  return useSyncExternalStore(viewport.subscribe, () => sel(vp));
}
