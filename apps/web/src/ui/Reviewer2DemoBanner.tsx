// Crisp floating onboarding pill for `?demo=reviewer2` interactive landing tour (Track C2).
// Styled strictly with FigSmith design tokens (`--panel`, `--rim`, `--accent`, `--green`, `--red`, etc.),
// zero native `<select>`, accessible buttons, and clear Before -> 1-Click Fix -> 100/100 Pass state.

import { ArrowRight, Check, RotateCcw, ShieldAlert, ShieldCheck, Sparkles, X } from "lucide-react";
import {
  REVIEWER2_DEMO_FLAWS,
  type Reviewer2DemoAuditSummary,
} from "./Reviewer2DemoTour";

export interface Reviewer2DemoBannerProps {
  /** Live Reviewer #2 audit summary for the active demo figure. */
  audit: Reviewer2DemoAuditSummary;
  /** Optional baseline score shown in the progression pill once fixed (defaults to 58). */
  beforeScore?: number | null;
  /** Invoked when the user triggers the 1-Click Reviewer #2 Fix action. */
  onAutoFix: () => void;
  /** Invoked when the user clicks Reset Demo to restore the 4 intentional flaws. */
  onReset: () => void;
  /** Invoked when the user dismisses the floating tour pill. */
  onDismiss: () => void;
  /** Optional handler to open the Reviewer #2 drawer when a rule chip is clicked. */
  onInspectFindings?: () => void;
}

export function Reviewer2DemoBanner({
  audit,
  beforeScore,
  onAutoFix,
  onReset,
  onDismiss,
  onInspectFindings,
}: Reviewer2DemoBannerProps) {
  const isPass = audit.isCleanPass;
  const isIncompleteClean = !isPass && audit.statusLabel === "Incomplete" && audit.errorCount === 0 && audit.warningCount === 0;
  const failingSet = new Set<string>(audit.failingRules);
  const initialScore = beforeScore ?? (isPass || isIncompleteClean ? 58 : audit.effectiveScore ?? audit.estimatedScore);
  const blockedScoreText =
    audit.effectiveScore !== null
      ? `${audit.effectiveScore}/100 · ${audit.errorCount}E ${audit.warningCount}W`
      : `${audit.errorCount}E ${audit.warningCount}W`;

  return (
    <aside
      role="region"
      aria-label="Reviewer #2 interactive preflight demo"
      data-testid="reviewer2-demo-banner"
      style={{
        position: "fixed",
        left: "50%",
        bottom: 44,
        transform: "translateX(-50%)",
        zIndex: 60,
        maxWidth: "min(96vw, 880px)",
        background: "var(--panel)",
        color: "var(--text)",
        border: isPass
          ? "1px solid rgba(82, 163, 134, 0.45)"
          : "1px solid var(--rim)",
        borderRadius: 14,
        boxShadow: "var(--shadow)",
        padding: "10px 14px",
        display: "flex",
        flexDirection: "column",
        gap: 8,
        fontFamily: "var(--ui)",
      }}
    >
      {/* Primary progression pill row */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 10,
          flexWrap: "wrap",
        }}
      >
        {/* Status badge + progression trail */}
        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <span
            data-testid="reviewer2-demo-status-pill"
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 6,
              padding: "3px 9px",
              borderRadius: 999,
              fontSize: 11.5,
              fontWeight: 600,
              fontFamily: "var(--mono)",
              background: isPass
                ? "rgba(82, 163, 134, 0.14)"
                : "rgba(224, 108, 104, 0.14)",
              color: isPass ? "var(--green)" : "var(--red)",
              border: isPass
                ? "1px solid rgba(82, 163, 134, 0.38)"
                : "1px solid rgba(224, 108, 104, 0.38)",
            }}
          >
            {isPass ? <ShieldCheck size={13} aria-hidden="true" /> : <ShieldAlert size={13} aria-hidden="true" />}
            {isPass
              ? `100/100 Pass · 0E 0W`
              : isIncompleteClean
                ? `Incomplete (TS fallback) · 0E 0W`
                : `Before: Blocked (${blockedScoreText})`}
          </span>

          <ArrowRight size={13} style={{ color: "var(--muted)", flexShrink: 0 }} aria-hidden="true" />

          {!isPass && !isIncompleteClean ? (
            <>
              <button
                type="button"
                data-testid="reviewer2-demo-autofix"
                onClick={onAutoFix}
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 6,
                  padding: "5px 12px",
                  borderRadius: 8,
                  border: "1px solid var(--accent-border)",
                  background: "var(--accent)",
                  color: "#FFFFFF",
                  fontSize: 12,
                  fontWeight: 600,
                  cursor: "pointer",
                  lineHeight: 1.2,
                }}
              >
                <Sparkles size={13} aria-hidden="true" />
                1-Click Reviewer #2 Fix
              </button>

              <ArrowRight size={13} style={{ color: "var(--muted)", flexShrink: 0 }} aria-hidden="true" />

              <span
                style={{
                  fontSize: 11.5,
                  fontFamily: "var(--mono)",
                  color: "var(--green)",
                  fontWeight: 600,
                }}
              >
                100/100 Pass
              </span>
            </>
          ) : (
            <span
              data-testid="reviewer2-demo-pass-summary"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 6,
                fontSize: 12,
                color: "var(--sub)",
              }}
            >
              <span>
                {isPass ? (
                  <>
                    Fixed from <strong style={{ fontFamily: "var(--mono)", color: "var(--text)" }}>{initialScore}/100</strong>{" "}
                    in 1 undoable step (<kbd>⌘Z</kbd>)
                  </>
                ) : (
                  <>
                    0E · 0W locally — waiting on Rust WASM auditor for {audit.incompleteRules.join(", ") || "full verification"} (<kbd>⌘Z</kbd> to undo)
                  </>
                )}
              </span>
            </span>
          )}
        </div>

        {/* Utility controls: Reset Demo & Dismiss */}
        <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <button
            type="button"
            data-testid="reviewer2-demo-reset"
            onClick={onReset}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 5,
              padding: "4px 9px",
              borderRadius: 7,
              border: "1px solid var(--rim)",
              background: "var(--lift)",
              color: "var(--text)",
              fontSize: 11.5,
              fontWeight: 500,
              cursor: "pointer",
            }}
          >
            <RotateCcw size={12} aria-hidden="true" />
            Reset Demo
          </button>

          <button
            type="button"
            data-testid="reviewer2-demo-dismiss"
            aria-label="Dismiss Reviewer #2 demo banner"
            onClick={onDismiss}
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 4,
              padding: "4px 8px",
              borderRadius: 7,
              border: "1px solid var(--line)",
              background: "transparent",
              color: "var(--muted)",
              fontSize: 11.5,
              cursor: "pointer",
            }}
          >
            <X size={13} aria-hidden="true" />
            Dismiss
          </button>
        </div>
      </div>

      {/* Compact 4-flaw live checklist row */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 6,
          flexWrap: "wrap",
          paddingTop: 6,
          borderTop: "1px solid var(--line)",
        }}
      >
        {REVIEWER2_DEMO_FLAWS.map((flaw) => {
          const active = failingSet.has(flaw.rule);
          const chipStyle = {
            display: "inline-flex",
            alignItems: "center",
            gap: 5,
            padding: "2px 8px",
            borderRadius: 6,
            fontSize: 11,
            background: active ? "var(--well)" : "rgba(82, 163, 134, 0.10)",
            border: active
              ? "1px solid var(--line)"
              : "1px solid rgba(82, 163, 134, 0.30)",
            color: active ? "var(--sub)" : "var(--green)",
            cursor: onInspectFindings ? "pointer" : "default",
          } as const;

          const content = (
            <>
              {!active && <Check size={11} aria-hidden="true" />}
              <span style={{ fontFamily: "var(--mono)", fontWeight: 600 }}>{flaw.rule}</span>
              <span>{flaw.shortLabel}</span>
            </>
          );

          return onInspectFindings ? (
            <button
              key={flaw.rule}
              type="button"
              onClick={onInspectFindings}
              title={flaw.summary}
              style={chipStyle}
            >
              {content}
            </button>
          ) : (
            <span key={flaw.rule} title={flaw.summary} style={chipStyle}>
              {content}
            </span>
          );
        })}
      </div>
    </aside>
  );
}
