// Shared camera (per window, never persisted into the scene).
import { useSyncExternalStore } from "react";
import { BASE_PX_PER_MM, MAX_ZOOM, MIN_ZOOM, type CameraState } from "../render/CanvasRenderer";

type VP = { camera: CameraState; cssW: number; cssH: number; pointerMm: [number, number] | null; fitMode: boolean; interacting: boolean };
let vp: VP = { camera: { cx: 91.5, cy: 67.5, zoom: 1 }, cssW: 800, cssH: 600, pointerMm: null, fitMode: true, interacting: false };
const listeners = new Set<() => void>();

export const viewport = {
  get: () => vp,
  set(patch: Partial<VP>) {
    vp = { ...vp, ...patch };
    if (patch.camera) vp.camera = { ...patch.camera, zoom: Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, patch.camera.zoom)) };
    listeners.forEach((l) => l());
  },
  subscribe(fn: () => void) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
  /** Fit the artboard with 24 px padding. */
  fit(widthMm: number, heightMm: number) {
    const pad = 24;
    const z = Math.min((vp.cssW - 2 * pad) / (widthMm * BASE_PX_PER_MM), (vp.cssH - 2 * pad) / (heightMm * BASE_PX_PER_MM));
    viewport.set({ camera: { cx: widthMm / 2, cy: heightMm / 2, zoom: Math.max(MIN_ZOOM, z) }, fitMode: true });
  },
  actual(widthMm: number, heightMm: number) {
    viewport.set({ camera: { cx: widthMm / 2, cy: heightMm / 2, zoom: 1 }, fitMode: false });
  },
  /** Anchor zoom at a screen point (CSS px relative to the stage). */
  zoomAt(factor: number, sx: number, sy: number) {
    const { camera: c, cssW, cssH } = vp;
    const nz = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, c.zoom * factor));
    const k0 = BASE_PX_PER_MM * c.zoom, k1 = BASE_PX_PER_MM * nz;
    const wx = (sx - cssW / 2) / k0 + c.cx, wy = (sy - cssH / 2) / k0 + c.cy;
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
