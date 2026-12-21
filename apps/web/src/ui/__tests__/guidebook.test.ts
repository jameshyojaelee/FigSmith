import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { GuidebookModal } from "../GuidebookModal";
import {
  ALL_SHORTCUT_GROUPS,
  GUIDE_CHAPTERS,
  GUIDE_CHAPTER_IDS,
  ILLUSTRATOR_CHEATSHEET,
  getChapterById,
  searchAllShortcuts,
  searchGuideChapters,
  searchIllustratorCheatsheet,
  type GuideActionId,
} from "../guidebookContent";
import {
  ONBOARDING_STEPS,
  ONBOARDING_STORAGE_KEY,
  OnboardingChecklist,
  dismissOnboarding,
  markOnboardingDone,
  readOnboardingState,
  resetOnboarding,
  restoreOnboarding,
  subscribeOnboarding,
  toggleOnboardingStep,
  type StorageLike,
} from "../OnboardingChecklist";

function createMemoryStorage(): StorageLike & { store: Map<string, string> } {
  const store = new Map<string, string>();
  return {
    store,
    getItem(key: string) {
      return store.get(key) ?? null;
    },
    setItem(key: string, value: string) {
      store.set(key, value);
    },
    removeItem(key: string) {
      store.delete(key);
    },
  };
}

describe("guidebookContent — 9 chapters & stable IDs", () => {
  const EXPECTED_IDS = [
    "quickstart",
    "vector-editing",
    "bio-primitives",
    "styles-licenses",
    "illustrator-interop",
    "data-formats",
    "byo-ai",
    "motion-studio",
    "reviewer-export",
  ] as const;

  const VALID_ACTION_IDS = new Set<GuideActionId>([
    "new-blank",
    "open-lnp-motion",
    "activate-pen",
    "activate-membrane",
    "open-export-hub",
    "open-copilot",
    "open-reviewer",
    "toggle-rulers",
    "import-file",
  ]);

  it("exposes all 9 required chapter IDs in exact order", () => {
    expect(GUIDE_CHAPTER_IDS).toEqual(EXPECTED_IDS);
    expect(GUIDE_CHAPTERS.map((c) => c.id)).toEqual(EXPECTED_IDS);
    expect(GUIDE_CHAPTERS.map((c) => c.number)).toEqual([
      "01",
      "02",
      "03",
      "04",
      "05",
      "06",
      "07",
      "08",
      "09",
    ]);
  });

  it("gives every chapter complete steps, tips, shortcuts, unique SVG kind, and valid actions", () => {
    const illustrationKinds = new Set<string>();
    const coveredActions = new Set<GuideActionId>();

    for (const chapter of GUIDE_CHAPTERS) {
      expect(chapter.title.length).toBeGreaterThan(10);
      expect(chapter.subtitle.length).toBeGreaterThan(20);
      expect(chapter.steps.length).toBeGreaterThanOrEqual(4);
      expect(chapter.proTips.length).toBeGreaterThanOrEqual(2);
      expect(chapter.shortcuts.length).toBeGreaterThanOrEqual(2);
      expect(VALID_ACTION_IDS.has(chapter.action.actionId)).toBe(true);
      coveredActions.add(chapter.action.actionId);
      if (chapter.secondaryAction) {
        expect(VALID_ACTION_IDS.has(chapter.secondaryAction.actionId)).toBe(true);
        coveredActions.add(chapter.secondaryAction.actionId);
      }
      illustrationKinds.add(chapter.illustrationKind);
    }

    expect(illustrationKinds.size).toBe(9);
    expect(coveredActions.size).toBe(VALID_ACTION_IDS.size);
  });

  it("resolves chapters by ID and falls back to quickstart", () => {
    expect(getChapterById("motion-studio").id).toBe("motion-studio");
    expect(getChapterById("nonexistent").id).toBe("quickstart");
    expect(getChapterById(undefined).id).toBe("quickstart");
  });
});

describe("guidebookContent — instant search filtering", () => {
  it("returns all 9 chapters on empty or whitespace query", () => {
    expect(searchGuideChapters("")).toHaveLength(9);
    expect(searchGuideChapters("   ")).toHaveLength(9);
  });

  it("finds targeted chapters for scientific workflow terms", () => {
    expect(searchGuideChapters("Illustrator").some((c) => c.id === "illustrator-interop")).toBe(true);
    expect(searchGuideChapters("CSV plots").some((c) => c.id === "data-formats")).toBe(true);
    expect(searchGuideChapters("EPS").some((c) => c.id === "data-formats")).toBe(true);
    expect(searchGuideChapters("EPS").some((c) => c.id === "reviewer-export")).toBe(true);
    expect(searchGuideChapters("130° B-DNA").map((c) => c.id)).toContain("bio-primitives");
    expect(searchGuideChapters("Ollama privacy").map((c) => c.id)).toContain("byo-ai");
    expect(searchGuideChapters("pathfinder").map((c) => c.id)).toContain("vector-editing");
    expect(searchGuideChapters("CC0 zero-attribution").map((c) => c.id)).toContain("styles-licenses");
    expect(searchGuideChapters("MP4 WebP").map((c) => c.id)).toContain("motion-studio");
  });

  it("returns empty array when no chapter matches all tokens", () => {
    expect(searchGuideChapters("quantum-unicorn-xyz-404")).toHaveLength(0);
  });
});

describe("guidebookContent — Adobe Illustrator cheatsheet & shortcuts", () => {
  it("includes every required Illustrator shortcut and Pathfinder equivalent", () => {
    const shortcuts = ILLUSTRATOR_CHEATSHEET.map((r) => r.figsmithShortcut);
    const allText = ILLUSTRATOR_CHEATSHEET.map(
      (r) => `${r.illustratorShortcut} ${r.illustratorFeature} ${r.figsmithShortcut} ${r.figsmithFeature}`,
    ).join(" | ");

    for (const requiredKey of ["V", "A", "P", "B", "I", "T", "R", "O", "⌘G", "⌘⇧G", "⌘D", "⌘R", "⌘⇧C"]) {
      expect(shortcuts).toContain(requiredKey);
    }

    expect(allText).toContain("Unite");
    expect(allText).toContain("Subtract");
    expect(allText).toContain("Intersect");
    expect(allText).toContain("Exclude");
  });

  it("filters Illustrator cheatsheet by category and query", () => {
    const pathfinderRows = searchIllustratorCheatsheet("", "pathfinder");
    expect(pathfinderRows.length).toBeGreaterThanOrEqual(3);
    expect(pathfinderRows.every((r) => r.category === "pathfinder")).toBe(true);

    const copyRows = searchIllustratorCheatsheet("⌘⇧C");
    expect(copyRows.some((r) => r.id === "ai-copy-svg")).toBe(true);
  });

  it("exposes structured shortcut groups and supports search", () => {
    expect(ALL_SHORTCUT_GROUPS.length).toBeGreaterThanOrEqual(5);
    const motionHits = searchAllShortcuts("Motion Studio");
    expect(motionHits.some((g) => g.id === "motion")).toBe(true);
    expect(searchAllShortcuts("nonexistent-shortcut-999")).toHaveLength(0);
  });
});

describe("OnboardingChecklist — localStorage persistence helpers", () => {
  it("uses exact storage key figsmith.onboarding.v1 and defines 5 ordered steps", () => {
    expect(ONBOARDING_STORAGE_KEY).toBe("figsmith.onboarding.v1");
    expect(ONBOARDING_STEPS.map((s) => s.index)).toEqual(["01", "02", "03", "04", "05"]);
  });

  it("persists markOnboardingDone idempotently and notifies subscribers", () => {
    const storage = createMemoryStorage();
    let notifications = 0;
    const unsubscribe = subscribeOnboarding(() => {
      notifications += 1;
    });

    expect(readOnboardingState(storage)).toEqual({
      completed: [],
      dismissed: false,
      collapsed: false,
    });

    const s1 = markOnboardingDone("start-plate", storage);
    expect(s1.completed).toEqual(["start-plate"]);
    expect(notifications).toBe(1);

    // Marking the same milestone twice is a no-op
    const s2 = markOnboardingDone("start-plate", storage);
    expect(s2.completed).toEqual(["start-plate"]);
    expect(notifications).toBe(1);

    markOnboardingDone("run-reviewer", storage);
    expect(readOnboardingState(storage).completed).toEqual(["start-plate", "run-reviewer"]);
    expect(JSON.parse(storage.getItem(ONBOARDING_STORAGE_KEY)!).completed).toEqual([
      "start-plate",
      "run-reviewer",
    ]);

    unsubscribe();
  });

  it("supports toggle, dismiss, restore, reset, and handles corrupted JSON safely", () => {
    const storage = createMemoryStorage();

    toggleOnboardingStep("try-motion", storage);
    expect(readOnboardingState(storage).completed).toEqual(["try-motion"]);

    toggleOnboardingStep("try-motion", storage);
    expect(readOnboardingState(storage).completed).toEqual([]);

    dismissOnboarding(storage);
    expect(readOnboardingState(storage).dismissed).toBe(true);

    restoreOnboarding(storage);
    expect(readOnboardingState(storage).dismissed).toBe(false);

    markOnboardingDone("export-or-copy", storage);
    resetOnboarding(storage);
    expect(readOnboardingState(storage)).toEqual({
      completed: [],
      dismissed: false,
      collapsed: false,
    });

    // Corrupted JSON falls back cleanly
    storage.setItem(ONBOARDING_STORAGE_KEY, "{not-valid-json");
    expect(readOnboardingState(storage)).toEqual({
      completed: [],
      dismissed: false,
      collapsed: false,
    });

    // Unknown step IDs are sanitized out
    storage.setItem(
      ONBOARDING_STORAGE_KEY,
      JSON.stringify({ completed: ["draw-vector-bio", "fake-step", "draw-vector-bio"], dismissed: false }),
    );
    expect(readOnboardingState(storage).completed).toEqual(["draw-vector-bio"]);
  });
});

describe("GuidebookModal & OnboardingChecklist — SSR render smoke checks", () => {
  it("renders all 9 chapters, Illustrator cheatsheet, and All Shortcuts cleanly", () => {
    const noop = () => {};
    expect(
      renderToStaticMarkup(
        createElement(GuidebookModal, { open: false, onClose: noop, onAction: noop }),
      ),
    ).toBe("");

    for (const id of GUIDE_CHAPTER_IDS) {
      const html = renderToStaticMarkup(
        createElement(GuidebookModal, { open: true, initialChapter: id, onClose: noop, onAction: noop }),
      );
      expect(html).toContain("FigSmith Field Guide");
      expect(html).toContain("Try it now");
      expect(html).toContain("<svg");
    }

    const aiHtml = renderToStaticMarkup(
      createElement(GuidebookModal, {
        open: true,
        initialChapter: "illustrator-cheatsheet",
        onClose: noop,
        onAction: noop,
      }),
    );
    expect(aiHtml).toContain("Coming from Adobe Illustrator?");
    expect(aiHtml).toContain("⌘⇧C");

    const shortcutsHtml = renderToStaticMarkup(
      createElement(GuidebookModal, {
        open: true,
        initialChapter: "all-shortcuts",
        onClose: noop,
        onAction: noop,
      }),
    );
    expect(shortcutsHtml).toContain("All FigSmith Shortcuts");
  });

  it("renders OnboardingChecklist with all 5 milestones and Open Field Guide button", () => {
    const html = renderToStaticMarkup(
      createElement(OnboardingChecklist, { onAction: () => {}, onOpenGuide: () => {} }),
    );
    expect(html).toContain("Getting Started with FigSmith");
    expect(html).toContain("Open Field Guide");
    expect(html).toContain("Dismiss");
    for (const step of ONBOARDING_STEPS) {
      expect(html).toContain(step.index);
    }
  });
});
