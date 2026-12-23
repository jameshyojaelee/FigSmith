import { describe, expect, it } from "vitest";
import { resolveCalibrationUmPerPx } from "../state/actions";

describe("P0-FS-6 resolveCalibrationUmPerPx", () => {
  it("prefers umPerExportedPx over native um_per_px / pixelSizeUm for downsized rasters", () => {
    const res = resolveCalibrationUmPerPx({
      um_per_px: 0.325,
      pixelSizeUm: 0.325,
      umPerExportedPx: 0.65,
    });
    expect(res).toEqual({
      umPerPx: 0.65,
      source: "umPerExportedPx",
      conflictWarning: null,
    });
  });

  it("reads canonical um_per_px and legacy pixelSizeUm / umPerPx when consistent", () => {
    expect(resolveCalibrationUmPerPx({ um_per_px: 0.25 })).toEqual({
      umPerPx: 0.25,
      source: "um_per_px",
      conflictWarning: null,
    });
    expect(resolveCalibrationUmPerPx({ pixelSizeUm: 0.5 })).toEqual({
      umPerPx: 0.5,
      source: "pixelSizeUm",
      conflictWarning: null,
    });
    expect(resolveCalibrationUmPerPx({ um_per_px: 0.5, pixelSizeUm: 0.502 })).toEqual({
      umPerPx: 0.5,
      source: "um_per_px",
      conflictWarning: null,
    });
  });

  it("refuses conflicting calibration keys (>1% mismatch) instead of picking silently", () => {
    const res = resolveCalibrationUmPerPx({ um_per_px: 0.5, pixelSizeUm: 1.0 });
    expect(res.umPerPx).toBeNull();
    expect(res.source).toBe("conflict");
    expect(res.conflictWarning).toContain("Conflicting calibration metadata");
  });

  it("never fabricates 1.0 when uncalibrated or invalid", () => {
    expect(resolveCalibrationUmPerPx(undefined)).toEqual({
      umPerPx: null,
      source: "uncalibrated",
      conflictWarning: null,
    });
    expect(resolveCalibrationUmPerPx({ pixelSizeUm: 0, um_per_px: -2 })).toEqual({
      umPerPx: null,
      source: "uncalibrated",
      conflictWarning: null,
    });
  });
});
