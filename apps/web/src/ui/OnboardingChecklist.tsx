// Non-intrusive, dismissible SaaS Getting-Started checklist persisted in localStorage.
// Exported `markOnboardingDone(stepId)` lets real studio actions auto-check milestones.
import { ArrowRight, BookOpen, Check, ChevronDown, ChevronUp, X } from "lucide-react";
import { useEffect, useState } from "react";
import type { GuideActionId, GuideChapterId } from "./guidebookContent";

export const ONBOARDING_STORAGE_KEY = "figsmith.onboarding.v1";

export type OnboardingStepId =
  | "start-plate"
  | "draw-vector-bio"
  | "try-motion"
  | "run-reviewer"
  | "export-or-copy";

export interface OnboardingStep {
  id: OnboardingStepId;
  index: string;
  title: string;
  hint: string;
  actionId: GuideActionId;
  guideChapter: GuideChapterId;
}

export const ONBOARDING_STEPS: readonly OnboardingStep[] = [
  {
    id: "start-plate",
    index: "01",
    title: "Start from a journal plate or template",
    hint: "Lock exact Nature, Cell, or Science mm dimensions from minute one.",
    actionId: "new-blank",
    guideChapter: "quickstart",
  },
  {
    id: "draw-vector-bio",
    index: "02",
    title: "Draw with Pen (P), Membrane (M), or B-DNA (D)",
    hint: "Sketch cubic Bézier paths, phospholipid bilayers, or 130° helices.",
    actionId: "activate-membrane",
    guideChapter: "bio-primitives",
  },
  {
    id: "try-motion",
    index: "03",
    title: "Try Motion Studio (Space to play a 16s showcase)",
    hint: "Preview the 4-beat LNP-mRNA video abstract timeline.",
    actionId: "open-lnp-motion",
    guideChapter: "motion-studio",
  },
  {
    id: "run-reviewer",
    index: "04",
    title: "Run Reviewer #2 preflight (100 PASS)",
    hint: "Verify print fonts, 300/600 DPI, CVD separation, and credits.",
    actionId: "open-reviewer",
    guideChapter: "reviewer-export",
  },
  {
    id: "export-or-copy",
    index: "05",
    title: "Export PDF/PPTX/EPS or Copy to Illustrator (⌘⇧C)",
    hint: "Deliver print-ready files or round-trip at 72 pt/in mm scale.",
    actionId: "open-export-hub",
    guideChapter: "illustrator-interop",
  },
] as const;

export interface OnboardingState {
  completed: OnboardingStepId[];
  dismissed: boolean;
  collapsed: boolean;
}

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem?(key: string): void;
}

const VALID_STEP_IDS = new Set<string>(ONBOARDING_STEPS.map((s) => s.id));
const listeners = new Set<() => void>();

function defaultStorage(): StorageLike | null {
  try {
    if (typeof globalThis !== "undefined" && "localStorage" in globalThis && globalThis.localStorage) {
      return globalThis.localStorage;
    }
  } catch {
    // Safari private mode / restricted iframe
  }
  return null;
}

function emptyState(): OnboardingState {
  return { completed: [], dismissed: false, collapsed: false };
}

function notifyListeners(): void {
  for (const fn of listeners) {
    try {
      fn();
    } catch {
      // Isolate listener failures
    }
  }
}

export function subscribeOnboarding(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function readOnboardingState(storage: StorageLike | null = defaultStorage()): OnboardingState {
  if (!storage) return emptyState();
  try {
    const raw = storage.getItem(ONBOARDING_STORAGE_KEY);
    if (!raw) return emptyState();
    const parsed = JSON.parse(raw) as Partial<OnboardingState> | null;
    if (!parsed || typeof parsed !== "object") return emptyState();
    const completed = Array.isArray(parsed.completed)
      ? Array.from(
          new Set(
            parsed.completed.filter(
              (id): id is OnboardingStepId => typeof id === "string" && VALID_STEP_IDS.has(id),
            ),
          ),
        )
      : [];
    return {
      completed,
      dismissed: Boolean(parsed.dismissed),
      collapsed: Boolean(parsed.collapsed),
    };
  } catch {
    return emptyState();
  }
}

export function writeOnboardingState(
  state: OnboardingState,
  storage: StorageLike | null = defaultStorage(),
): OnboardingState {
  const clean: OnboardingState = {
    completed: Array.from(new Set(state.completed.filter((id) => VALID_STEP_IDS.has(id)))),
    dismissed: Boolean(state.dismissed),
    collapsed: Boolean(state.collapsed),
  };
  if (storage) {
    try {
      storage.setItem(ONBOARDING_STORAGE_KEY, JSON.stringify(clean));
    } catch {
      // Ignore storage quota / private mode write failures
    }
  }
  notifyListeners();
  return clean;
}

export function markOnboardingDone(
  stepId: OnboardingStepId,
  storage: StorageLike | null = defaultStorage(),
): OnboardingState {
  const current = readOnboardingState(storage);
  if (current.completed.includes(stepId)) {
    return current;
  }
  return writeOnboardingState(
    { ...current, completed: [...current.completed, stepId] },
    storage,
  );
}

export function toggleOnboardingStep(
  stepId: OnboardingStepId,
  storage: StorageLike | null = defaultStorage(),
): OnboardingState {
  const current = readOnboardingState(storage);
  const exists = current.completed.includes(stepId);
  const completed = exists
    ? current.completed.filter((id) => id !== stepId)
    : [...current.completed, stepId];
  return writeOnboardingState({ ...current, completed }, storage);
}

export function dismissOnboarding(
  storage: StorageLike | null = defaultStorage(),
): OnboardingState {
  const current = readOnboardingState(storage);
  return writeOnboardingState({ ...current, dismissed: true }, storage);
}

export function restoreOnboarding(
  storage: StorageLike | null = defaultStorage(),
): OnboardingState {
  const current = readOnboardingState(storage);
  return writeOnboardingState({ ...current, dismissed: false, collapsed: false }, storage);
}

export function resetOnboarding(
  storage: StorageLike | null = defaultStorage(),
): OnboardingState {
  return writeOnboardingState(emptyState(), storage);
}

export interface OnboardingChecklistProps {
  onAction: (actionId: GuideActionId) => void;
  onOpenGuide: (chapter?: GuideChapterId) => void;
  forceVisible?: boolean;
}

export function OnboardingChecklist({
  onAction,
  onOpenGuide,
  forceVisible = false,
}: OnboardingChecklistProps) {
  const [state, setState] = useState<OnboardingState>(() => readOnboardingState());

  useEffect(() => {
    const sync = () => setState(readOnboardingState());
    const unsub = subscribeOnboarding(sync);
    const onStorage = (e: StorageEvent) => {
      if (e.key === ONBOARDING_STORAGE_KEY) sync();
    };
    window.addEventListener("storage", onStorage);
    return () => {
      unsub();
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  if (state.dismissed && !forceVisible) return null;

  const doneCount = state.completed.length;
  const totalCount = ONBOARDING_STEPS.length;
  const pct = Math.round((doneCount / totalCount) * 100);
  const allDone = doneCount >= totalCount;

  const toggleCollapsed = () => {
    setState(writeOnboardingState({ ...state, collapsed: !state.collapsed }));
  };

  return (
    <section
      aria-label="Getting started checklist"
      style={{
        background: "var(--panel)",
        border: "1px solid var(--rim)",
        borderRadius: 10,
        overflow: "hidden",
        boxShadow: "0 2px 10px rgba(10, 9, 7, 0.14)",
      }}
    >
      {/* Compact Header Strip */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 12,
          padding: "10px 14px",
          background: "var(--lift)",
          borderBottom: state.collapsed ? "none" : "1px solid var(--line)",
          flexWrap: "wrap",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0, flex: "1 1 240px" }}>
          <strong style={{ fontSize: 13, color: "var(--text)" }}>
            {allDone ? "Studio Fundamentals Complete" : "Getting Started with FigSmith"}
          </strong>
          <span
            style={{
              fontFamily: "var(--mono)",
              fontSize: 10.5,
              color: allDone ? "var(--green)" : "var(--accent-text)",
              background: allDone ? "rgba(82, 163, 134, 0.14)" : "var(--accent-soft)",
              border: allDone
                ? "1px solid rgba(82, 163, 134, 0.35)"
                : "1px solid var(--accent-border)",
              borderRadius: 99,
              padding: "1px 8px",
            }}
          >
            {doneCount}/{totalCount}
          </span>
          {/* Warm Terracotta Progress Track */}
          <div
            role="progressbar"
            aria-valuenow={doneCount}
            aria-valuemin={0}
            aria-valuemax={totalCount}
            aria-label="Onboarding progress"
            style={{
              flex: "0 1 132px",
              height: 6,
              borderRadius: 99,
              background: "var(--well)",
              border: "1px solid var(--line)",
              overflow: "hidden",
            }}
          >
            <div
              style={{
                width: `${pct}%`,
                height: "100%",
                background: allDone ? "var(--green)" : "var(--accent)",
                borderRadius: 99,
                transition: "width 180ms ease",
              }}
            />
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <button
            type="button"
            onClick={() => onOpenGuide("quickstart")}
            style={{
              fontSize: 11.5,
              padding: "4px 9px",
              borderRadius: 6,
              border: "1px solid var(--rim)",
              background: "var(--panel)",
              color: "var(--text)",
            }}
          >
            <BookOpen size={12} style={{ color: "var(--accent-text)" }} />
            Open Field Guide
          </button>
          <button
            type="button"
            aria-label={state.collapsed ? "Expand getting started checklist" : "Collapse getting started checklist"}
            aria-expanded={!state.collapsed}
            onClick={toggleCollapsed}
            style={{
              padding: "4px 6px",
              borderRadius: 6,
              color: "var(--muted)",
            }}
          >
            {state.collapsed ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
          </button>
          <button
            type="button"
            aria-label="Dismiss getting started checklist"
            onClick={() => setState(dismissOnboarding())}
            style={{
              padding: "4px 7px",
              borderRadius: 6,
              fontSize: 11.5,
              color: "var(--muted)",
            }}
          >
            <X size={13} />
            Dismiss
          </button>
        </div>
      </div>

      {/* Collapsible 5-Milestone Strip */}
      {!state.collapsed && (
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            padding: "6px 10px 10px",
            gap: 4,
          }}
        >
          {ONBOARDING_STEPS.map((step) => {
            const done = state.completed.includes(step.id);
            return (
              <div
                key={step.id}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 10,
                  padding: "7px 8px",
                  borderRadius: 7,
                  background: done ? "transparent" : "var(--well)",
                  border: "1px solid var(--line)",
                  opacity: done ? 0.72 : 1,
                }}
              >
                <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
                  <button
                    type="button"
                    aria-label={`${done ? "Mark incomplete" : "Mark complete"}: ${step.title}`}
                    aria-pressed={done}
                    onClick={() => setState(toggleOnboardingStep(step.id))}
                    style={{
                      width: 24,
                      height: 24,
                      padding: 0,
                      borderRadius: 6,
                      flexShrink: 0,
                      fontFamily: "var(--mono)",
                      fontSize: 10,
                      fontWeight: 600,
                      background: done ? "var(--green)" : "var(--panel)",
                      color: done ? "#FFFFFF" : "var(--accent-text)",
                      border: done ? "1px solid var(--green)" : "1px solid var(--accent-border)",
                    }}
                  >
                    {done ? <Check size={13} /> : step.index}
                  </button>
                  <div style={{ minWidth: 0 }}>
                    <div
                      style={{
                        fontSize: 12.5,
                        fontWeight: 500,
                        color: done ? "var(--muted)" : "var(--text)",
                        textDecoration: done ? "line-through" : "none",
                      }}
                    >
                      {step.title}
                    </div>
                    <div
                      className="truncate"
                      style={{ fontSize: 11, color: "var(--muted)" }}
                    >
                      {step.hint}
                    </div>
                  </div>
                </div>

                <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
                  <button
                    type="button"
                    onClick={() => onAction(step.actionId)}
                    style={{
                      padding: "4px 9px",
                      fontSize: 11.5,
                      fontWeight: 600,
                      borderRadius: 6,
                      background: done ? "var(--lift)" : "var(--accent-soft)",
                      color: done ? "var(--sub)" : "var(--accent-text)",
                      border: done ? "1px solid var(--line)" : "1px solid var(--accent-border)",
                    }}
                  >
                    Try
                    <ArrowRight size={11} />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
