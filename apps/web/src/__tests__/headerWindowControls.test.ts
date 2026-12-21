import { describe, expect, it, vi } from "vitest";
import chromeSource from "../ui/Chrome.tsx?raw";
import {
  createHeaderWindowController,
  HEADER_MAXIMIZE_DEBOUNCE_MS,
  HEADER_NO_DRAG_SELECTOR,
  type HeaderPointerEventLike,
} from "../ui/Chrome";

function makeTarget(interactive: boolean): EventTarget {
  return {
    closest: (selector: string) => {
      expect(selector).toBe(HEADER_NO_DRAG_SELECTOR);
      return interactive ? ({} as Element) : null;
    },
  } as unknown as EventTarget;
}

function makeTextNodeTarget(parentInteractive: boolean): EventTarget {
  return {
    parentElement: {
      closest: () => (parentInteractive ? ({} as Element) : null),
    },
  } as unknown as EventTarget;
}

describe("macOS header drag & double-click zoom regression guards", () => {
  it("removes data-tauri-drag-region from Chrome.tsx so Tauri drag.js cannot dual-dispatch internal_toggle_maximize", () => {
    // Ensure no JSX attribute `data-tauri-drag-region` remains anywhere in Chrome.tsx
    expect(chromeSource).not.toMatch(/data-tauri-drag-region\s*=/);
    expect(chromeSource).not.toMatch(/<[^>]*data-tauri-drag-region/);
  });

  it("deduplicates duplicate/rapid double-click zoom triggers within the 400 ms macOS zoom window", () => {
    let clock = 1_000;
    const startDragging = vi.fn();
    const toggleMaximize = vi.fn();
    const controller = createHeaderWindowController(
      () => ({ startDragging, toggleMaximize }),
      () => clock,
    );

    const headerTarget = makeTarget(false);
    const preventA = vi.fn();
    const preventB = vi.fn();
    const preventC = vi.fn();

    // First double-click fires toggleMaximize once
    expect(
      controller.onDoubleClick({
        button: 0,
        detail: 2,
        target: headerTarget,
        preventDefault: preventA,
      }),
    ).toBe(true);
    expect(toggleMaximize).toHaveBeenCalledTimes(1);
    expect(preventA).toHaveBeenCalledTimes(1);

    // Duplicate event 15 ms later (e.g. overlapping/re-dispatched double-click) MUST be suppressed
    clock += 15;
    expect(
      controller.onDoubleClick({
        button: 0,
        detail: 2,
        target: headerTarget,
        preventDefault: preventB,
      }),
    ).toBe(false);
    expect(toggleMaximize).toHaveBeenCalledTimes(1);
    expect(preventB).not.toHaveBeenCalled();

    // Still suppressed at 399 ms (just inside HEADER_MAXIMIZE_DEBOUNCE_MS = 400 ms)
    clock = 1_000 + HEADER_MAXIMIZE_DEBOUNCE_MS - 1;
    expect(
      controller.onDoubleClick({
        button: 0,
        detail: 2,
        target: headerTarget,
        preventDefault: preventC,
      }),
    ).toBe(false);
    expect(toggleMaximize).toHaveBeenCalledTimes(1);

    // Allowed again at >= 400 ms
    clock = 1_000 + HEADER_MAXIMIZE_DEBOUNCE_MS;
    expect(
      controller.onDoubleClick({
        button: 0,
        detail: 2,
        target: headerTarget,
        preventDefault: preventC,
      }),
    ).toBe(true);
    expect(toggleMaximize).toHaveBeenCalledTimes(2);
    expect(preventC).toHaveBeenCalledTimes(1);
  });

  it("never calls startDragging() on detail >= 2 (2nd click of a double-click), non-left click, or Ctrl+Click", () => {
    const startDragging = vi.fn();
    const toggleMaximize = vi.fn();
    const controller = createHeaderWindowController(
      () => ({ startDragging, toggleMaximize }),
      () => 5_000,
    );
    const headerTarget = makeTarget(false);

    // Full realistic macOS double-click sequence:
    // 1) mousedown detail=1 -> drags if held
    expect(controller.onMouseDown({ button: 0, detail: 1, target: headerTarget })).toBe(true);
    expect(startDragging).toHaveBeenCalledTimes(1);

    // 2) mousedown detail=2 -> MUST NOT call startDragging()
    expect(controller.onMouseDown({ button: 0, detail: 2, target: headerTarget })).toBe(false);
    expect(controller.onMouseDown({ button: 0, detail: 3, target: headerTarget })).toBe(false);
    expect(startDragging).toHaveBeenCalledTimes(1);

    // Right/middle clicks and macOS Ctrl+Click must never drag or maximize
    expect(controller.onMouseDown({ button: 2, detail: 1, target: headerTarget })).toBe(false);
    expect(controller.onMouseDown({ button: 1, detail: 1, target: headerTarget })).toBe(false);
    expect(controller.onMouseDown({ button: 0, detail: 1, ctrlKey: true, target: headerTarget })).toBe(false);
    expect(controller.onDoubleClick({ button: 2, detail: 2, target: headerTarget })).toBe(false);
    expect(controller.onDoubleClick({ button: 0, detail: 2, ctrlKey: true, target: headerTarget })).toBe(false);
    expect(startDragging).toHaveBeenCalledTimes(1);
    expect(toggleMaximize).not.toHaveBeenCalled();

    // 3) dblclick -> invokes toggleMaximize() strictly once
    expect(controller.onDoubleClick({ button: 0, detail: 2, target: headerTarget })).toBe(true);
    expect(toggleMaximize).toHaveBeenCalledTimes(1);
  });

  it("ignores interactive controls and covers required selector tags/roles, while allowing non-interactive text nodes", () => {
    const startDragging = vi.fn();
    const toggleMaximize = vi.fn();
    const controller = createHeaderWindowController(
      () => ({ startDragging, toggleMaximize }),
      () => 10_000,
    );

    const interactiveTarget = makeTarget(true);
    const interactiveEvent: HeaderPointerEventLike = { button: 0, detail: 1, target: interactiveTarget };
    expect(controller.onMouseDown(interactiveEvent)).toBe(false);
    expect(controller.onDoubleClick({ button: 0, detail: 2, target: interactiveTarget })).toBe(false);
    expect(controller.onMouseDown({ button: 0, detail: 1, target: null })).toBe(false);
    expect(controller.onDoubleClick({ button: 0, detail: 2, target: makeTextNodeTarget(true) })).toBe(false);
    expect(startDragging).not.toHaveBeenCalled();
    expect(toggleMaximize).not.toHaveBeenCalled();

    // Non-interactive text node inside header resolves via parentElement
    expect(controller.onDoubleClick({ button: 0, detail: 2, target: makeTextNodeTarget(false) })).toBe(true);
    expect(toggleMaximize).toHaveBeenCalledTimes(1);

    // Selector includes all required interactive controls
    for (const token of [
      "button",
      "a",
      "input",
      "select",
      "textarea",
      '[role="button"]',
      '[role="tab"]',
      "[contenteditable]",
    ]) {
      expect(HEADER_NO_DRAG_SELECTOR).toContain(token);
    }
  });
});
