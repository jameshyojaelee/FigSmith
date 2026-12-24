import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const io = vi.hoisted(() => ({ saveFile: vi.fn(), handoff: vi.fn(), onboarding: vi.fn() }));

vi.mock("../bridge/platform", async (original) => ({
  ...(await original<typeof import("../bridge/platform")>()),
  saveFile: io.saveFile,
  handoffSvgToExternalApp: io.handoff,
}));
vi.mock("../ui/OnboardingChecklist", async (original) => ({
  ...(await original<typeof import("../ui/OnboardingChecklist")>()),
  markOnboardingDone: io.onboarding,
}));

import { wasmRuntime } from "../bridge/engine";
import { emptyDoc, insertEdits, makeShape } from "../scene/factory";
import { commit, exportFigure, openInExternalVectorApp, readTiffXResolutionDpi, runExportRequest, saveDocument } from "../state/actions";
import { docStore, openDocInNewTab, studio } from "../state/studio";
import { exportFeedback } from "../ui/ExportHubDialog";

let tab = 0;

/** A new unsaved figure holding three plain rectangles. */
beforeEach(() => {
  vi.clearAllMocks();
  openDocInNewTab(emptyDoc(`boxes-${++tab}`, "nature-2col", 120, "Boxes"), { fileName: "boxes.figsmith", saveState: "new" });
  for (const x of [10, 50, 90]) {
    commit(insertEdits(docStore.doc, makeShape(docStore.doc, [x, 20], "rect", 30, 15), null), "Add box");
  }
  expect(Object.values(docStore.doc.nodes).filter((n) => n.type === "shape")).toHaveLength(3);
  expect(docStore.dirty).toBe(true);
  vi.spyOn(wasmRuntime, "savePortable").mockResolvedValue(new Uint8Array([80, 75]));
});
afterEach(() => vi.restoreAllMocks());

const project = ["figsmith", "figsmithz"] as const;

describe("project save outcomes", () => {
  it.each(project)("reports a cancelled .%s save as cancelled and keeps the draft unsaved", async (format) => {
    io.saveFile.mockResolvedValue({ kind: "cancelled" });
    expect(await runExportRequest({ format })).toEqual({ status: "cancelled" });
    expect(docStore.dirty).toBe(true);
    expect(io.onboarding).not.toHaveBeenCalled();
  });

  it.each(project)("reports a .%s write error, including the plain strings the desktop shell rejects with", async (format) => {
    for (const reason of [new Error("Disk is full"), "Disk is full"]) {
      io.saveFile.mockRejectedValue(reason);
      const out = await runExportRequest({ format });
      expect(out).toEqual({ status: "failed", message: expect.stringContaining("Disk is full") });
      expect(studio.get().toast).toMatchObject({ tone: "error", text: expect.stringContaining("Disk is full") });
    }
    expect(docStore.dirty).toBe(true);
    expect(io.onboarding).not.toHaveBeenCalled();
  });

  it("reports a bundle that could not be built without opening a save dialog", async () => {
    vi.mocked(wasmRuntime.savePortable).mockRejectedValue(new Error("Bundle failed"));
    expect(await runExportRequest({ format: "figsmithz" })).toMatchObject({ status: "failed" });
    expect(io.saveFile).not.toHaveBeenCalled();
  });

  it.each(project)("keeps a .%s browser download distinct from a confirmed save", async (format) => {
    io.saveFile.mockResolvedValue({ kind: "download", name: `boxes.${format}` });
    expect(await runExportRequest({ format })).toEqual({
      status: "downloaded",
      message: expect.stringContaining(`boxes.${format}`),
    });
    expect(docStore.dirty).toBe(true);
  });

  it("marks the draft saved only after a confirmed .figsmith write", async () => {
    io.saveFile.mockResolvedValue({ kind: "disk", name: "boxes.figsmithz", handle: null });
    expect(await runExportRequest({ format: "figsmithz" })).toEqual({ status: "done" });
    expect(docStore.dirty).toBe(true);
    io.saveFile.mockResolvedValue({ kind: "disk", name: "boxes.figsmith", handle: null });
    expect(await saveDocument()).toEqual({ status: "done" });
    expect(docStore.dirty).toBe(false);
  });
});

describe("external app launch outcomes", () => {
  const reply = { appId: "inkscape", displayName: "Inkscape", svgPath: "/tmp/boxes.svg", byteLen: 1 };

  it("reports a rejected launch and a launch the shell did not confirm", async () => {
    io.handoff.mockRejectedValueOnce("App did not start");
    expect(await openInExternalVectorApp("inkscape")).toEqual({
      status: "failed",
      message: "Could not launch inkscape: App did not start",
    });
    io.handoff.mockResolvedValueOnce({ ...reply, launched: false });
    expect(await openInExternalVectorApp("inkscape")).toMatchObject({ status: "failed" });
    expect(io.onboarding).not.toHaveBeenCalled();
  });

  it("reports success only for a confirmed launch", async () => {
    io.handoff.mockResolvedValue({ ...reply, launched: true });
    expect(await openInExternalVectorApp("inkscape")).toEqual({ status: "done" });
  });

  it("does not claim the app opened when the figure was exported as a file instead", async () => {
    io.handoff.mockResolvedValue(null);
    io.saveFile.mockResolvedValueOnce({ kind: "cancelled" });
    expect(await openInExternalVectorApp("inkscape")).toEqual({ status: "cancelled" });
    io.saveFile.mockResolvedValueOnce({ kind: "disk", name: "boxes.ai.svg", handle: null });
    expect(await openInExternalVectorApp("inkscape")).toMatchObject({ status: "downloaded" });
  });
});

describe("Export Hub feedback", () => {
  it("separates a cancelled figure export from a failed one", async () => {
    io.saveFile.mockResolvedValueOnce({ kind: "cancelled" });
    expect(await exportFigure("svg")).toEqual({ status: "cancelled" });
    io.saveFile.mockRejectedValueOnce(new Error("Disk is full"));
    expect(await exportFigure("svg")).toEqual({ status: "failed", message: "Export failed: Disk is full" });
  });

  it("shows the success text only for a finished action", () => {
    expect(exportFeedback({ status: "done" }, "Saved.")).toEqual({ kind: "ok", text: "Saved." });
    expect(exportFeedback({ status: "cancelled" }, "Saved.")).toBeNull();
    expect(exportFeedback({ status: "downloaded", message: "Requested." }, "Saved.")).toEqual({ kind: "info", text: "Requested." });
    expect(exportFeedback({ status: "failed", message: "Full." }, "Saved.")).toEqual({ kind: "error", text: "Full." });
  });
});

function makeMinimalTiffWithDpi(dpi: number, totalBytes = 64): Uint8Array {
  const buf = new Uint8Array(Math.max(totalBytes, 32));
  const dv = new DataView(buf.buffer);
  // Little-endian TIFF header "II*\0" + IFD0 offset = 8
  buf[0] = 0x49;
  buf[1] = 0x49;
  dv.setUint16(2, 42, true);
  dv.setUint32(4, 8, true);
  // 1 IFD entry: tag 282 (XResolution), type 5 (RATIONAL), count 1, offset 24
  dv.setUint16(8, 1, true);
  dv.setUint16(10, 282, true);
  dv.setUint16(12, 5, true);
  dv.setUint32(14, 1, true);
  dv.setUint32(18, 24, true);
  dv.setUint32(22, 0, true);
  // RATIONAL dpi / 1 at offset 24
  dv.setUint32(24, dpi, true);
  dv.setUint32(28, 1, true);
  return buf;
}

describe("PLOS-PACE TIFF DPI defaults and step-down (Issue #3)", () => {
  it("starts TIFF export at 600 DPI from runExportRequest and default exportFigure('tiff')", async () => {
    openDocInNewTab(emptyDoc("plos-1", "plos-pace", 120, "PLOS Figure"), {
      fileName: "plos.figsmith",
      saveState: "new",
    });
    const exportSpy = vi.spyOn(wasmRuntime, "exportFigure").mockResolvedValue({
      bytes: makeMinimalTiffWithDpi(600, 20_000),
      report: {} as never,
    });
    io.saveFile.mockResolvedValue({ kind: "disk", name: "plos.tif", handle: null });

    expect(await runExportRequest({ format: "tiff", maxMb: 10 })).toEqual({ status: "done" });
    expect(exportSpy).toHaveBeenCalledWith(
      expect.objectContaining({ journalPreset: "plos-pace" }),
      { format: "tiff", dpi: 600 },
      true,
    );
    expect(studio.get().toast?.text).toContain("600 DPI");

    exportSpy.mockClear();
    expect(await exportFigure("tiff")).toEqual({ status: "done" });
    expect(exportSpy).toHaveBeenCalledWith(expect.anything(), { format: "tiff", dpi: 600 }, true);

    // Explicit 300 DPI command-palette request must still be honored.
    exportSpy.mockClear();
    exportSpy.mockResolvedValueOnce({ bytes: makeMinimalTiffWithDpi(300, 12_000), report: {} as never });
    expect(await exportFigure("tiff", 300)).toEqual({ status: "done" });
    expect(exportSpy).toHaveBeenCalledWith(expect.anything(), { format: "tiff", dpi: 300 }, true);
    expect(studio.get().toast?.text).toContain("300 DPI");
  });

  it("steps down 600 -> 450 -> 300 DPI when maxMb is exceeded and reports actual TIFF DPI", async () => {
    const exportSpy = vi
      .spyOn(wasmRuntime, "exportFigure")
      .mockResolvedValueOnce({ bytes: makeMinimalTiffWithDpi(600, 12_000_000), report: {} as never })
      .mockResolvedValueOnce({ bytes: makeMinimalTiffWithDpi(450, 7_500_000), report: {} as never });
    io.saveFile.mockResolvedValue({ kind: "disk", name: "boxes.tif", handle: null });

    expect(await runExportRequest({ format: "tiff", dpi: 600, maxMb: 10 })).toEqual({ status: "done" });
    expect(exportSpy.mock.calls.map((c) => c[1])).toEqual([
      { format: "tiff", dpi: 600 },
      { format: "tiff", dpi: 450 },
    ]);
    expect(readTiffXResolutionDpi(makeMinimalTiffWithDpi(450))).toBe(450);
    expect(studio.get().toast?.text).toContain("450 DPI");
  });
});
