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
import { commit, exportFigure, openInExternalVectorApp, runExportRequest, saveDocument } from "../state/actions";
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
