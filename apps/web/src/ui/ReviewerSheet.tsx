// Unified 400 px Reviewer #2 Sheet with Checks | Credits tabs (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §2).
// Bound to one shared report hook keyed on (documentId, rev, preset, target).
// Never displays an old pass after edits; shows neutral "Checking…" or "Incomplete" when pending/incomplete.
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  ClipboardCopy,
  Clock3,
  Info,
  Scale,
  ShieldCheck,
  Wrench,
  X,
} from "lucide-react";
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { creditsInUse, drawerRows, gateLabel, legendCredits } from "../audit/presentation";
import { assets } from "../bridge/assets";
import { engine, useWasmStatus, wasmRuntime } from "../bridge/engine";
import { LICENSE_LABEL, ZERO_ATTRIBUTION } from "../catalog/catalog";
import type { License, Report } from "../scene/types";
import * as A from "../state/actions";
import { docStore, studio, useDoc, useStudio } from "../state/studio";

export type ReportState = {
  report: Report;
  fromRust: boolean;
  checking: boolean;
  auditError?: string | null;
};

export function useReportState(): ReportState {
  const snap = useDoc();
  const target = useStudio((s) => s.target);
  const wasm = useWasmStatus();
  const syncReport = useMemo(
    () => engine.audit(docStore.doc, snap.rev, target, { hasMedia: (s) => assets.has(s) }),
    [snap.rev, snap.doc, target],
  );
  const [rustAudit, setRustAudit] = useState<{ key: string; report: Report } | null>(null);
  const [auditFailure, setAuditFailure] = useState<{ key: string; error: string } | null>(null);
  const auditKey = `${snap.doc.documentId}:${snap.rev}:${snap.doc.journalPreset}:${target.format}:${target.dpi ?? "null"}`;

  useEffect(() => {
    if (wasm.status !== "ready") return;
    let cancelled = false;
    void wasmRuntime
      .audit(docStore.doc, target)
      .then((rep) => {
        if (!cancelled) {
          setAuditFailure(null);
          setRustAudit({ key: auditKey, report: { ...rep, rev: snap.rev } });
        }
      })
      .catch((err) => {
        if (!cancelled) {
          const msg = (err as Error)?.message ?? String(err);
          console.warn("[FigSmith Reviewer #2] WASM audit fallback:", msg);
          setAuditFailure({ key: auditKey, error: msg });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [auditKey, wasm.status, snap.doc, snap.rev, target]);

  const fromRust = Boolean(rustAudit && rustAudit.key === auditKey);
  const failed = Boolean(auditFailure && auditFailure.key === auditKey);
  const checking = wasm.status === "ready" && !fromRust && !failed;
  return {
    report: fromRust ? rustAudit!.report : syncReport,
    fromRust,
    checking,
    auditError: failed ? auditFailure!.error : null,
  };
}

export function useReport(): Report {
  return useReportState().report;
}

export function LicenseTag({ spdx }: { spdx: License }) {
  const cls = spdx === "CC-BY-3.0" ? "tag amber" : ZERO_ATTRIBUTION.has(spdx) ? "tag green" : "tag";
  return <span className={cls}>{LICENSE_LABEL[spdx]}</span>;
}

function ScoreRing({ report, checking }: { report: Report; checking: boolean }) {
  const score = checking ? null : report.score;
  const isPass = !checking && score === 100 && report.status === "pass";
  const dashOffset = score === null ? 100 : Math.max(0, Math.min(100, 100 - score));
  const arcStroke =
    score === null
      ? "transparent"
      : isPass
        ? "var(--green)"
        : report.status === "blocked"
          ? "var(--red)"
          : "var(--amber)";

  return (
    <svg
      width={40}
      height={40}
      viewBox="0 0 40 40"
      className="score-ring"
      data-testid="reviewer-score-ring"
      role="img"
      aria-label={
        checking
          ? "Checking preflight"
          : score === null
            ? "Score unavailable — some checks incomplete"
            : `Preflight score ${score} out of 100`
      }
    >
      <circle cx={20} cy={20} r={17} fill="none" stroke="var(--rim)" strokeWidth={3} />
      {score !== null && (
        <circle
          cx={20}
          cy={20}
          r={17}
          fill="none"
          stroke={arcStroke}
          strokeWidth={3}
          strokeLinecap="round"
          pathLength={100}
          strokeDasharray={100}
          strokeDashoffset={dashOffset}
          transform="rotate(-90 20 20)"
        />
      )}
      <text
        x={20}
        y={20}
        dy="0.35em"
        textAnchor="middle"
        fontSize={12}
        fontWeight={600}
        fill={score === null ? "var(--muted)" : "var(--text)"}
        style={{ fontFamily: "var(--mono)", fontVariantNumeric: "tabular-nums" }}
      >
        {checking ? "…" : score === null ? "—" : score}
      </text>
    </svg>
  );
}

export function ReviewerSheet() {
  const open = useStudio((s) => s.reviewerOpen);
  const tab = useStudio((s) => s.reviewerTab);
  const { report, fromRust, checking } = useReportState();
  const d = useDoc().doc;
  const rows = drawerRows(d, report);
  const credits = creditsInUse(d);
  const openerRef = useRef<HTMLElement | null>(null);
  const sheetRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    openerRef.current = document.activeElement as HTMLElement | null;
    requestAnimationFrame(() => sheetRef.current?.focus({ preventScroll: true }));
  }, [open]);

  const close = () => {
    studio.set({ reviewerOpen: false });
    requestAnimationFrame(() => openerRef.current?.focus?.({ preventScroll: true }));
  };

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        close();
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  if (!open) return null;

  const icon = (sev: string) =>
    sev === "error" ? (
      <AlertCircle size={14} className="danger" aria-label="Error" />
    ) : sev === "warning" ? (
      <AlertTriangle size={14} className="amber" aria-label="Warning" />
    ) : sev === "incomplete" ? (
      <Clock3 size={14} className="muted" aria-label="Incomplete" />
    ) : (
      <Info size={14} className="muted" aria-label="Info" />
    );

  const incompleteCount = report.checks.filter((c) => c.status === "incomplete").length;
  const onlyTranslucentContrast =
    fromRust &&
    report.status === "incomplete" &&
    report.errors.length === 0 &&
    report.warnings.length === 0 &&
    incompleteCount > 0 &&
    report.checks.every((c) => c.status !== "incomplete" || (c.rule === "FIG-008" && c.reason === "unsupported"));
  const summaryLabel = onlyTranslucentContrast
    ? "0 errors · contrast check skipped on translucent fill"
    : gateLabel(report);

  return (
    <div className="curtain drawer" onClick={close}>
      <div
        ref={sheetRef}
        tabIndex={-1}
        className="sheet reviewer-sheet"
        role="dialog"
        aria-modal="true"
        aria-label="Reviewer #2"
        data-modal-open="true"
        data-testid="reviewer"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sheet-title">
          <ShieldCheck size={16} />
          <h3>Reviewer #2</h3>
          {fromRust && (
            <span className="tag" title="Shaped with bundled Arimo + STIX Two Math in Rust WASM">
              Rust WASM
            </span>
          )}
          <button type="button" className="icon" aria-label="Close Reviewer #2" onClick={close}>
            <X size={16} />
          </button>
        </div>

        <div className="tabs" role="tablist" aria-label="Reviewer sections">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "checks"}
            className={tab === "checks" ? "active" : ""}
            onClick={() => studio.set({ reviewerTab: "checks" })}
          >
            Checks
            <span className="mono muted" style={{ fontSize: 10 }}>
              {report.errors.length}E·{report.warnings.length}W
            </span>
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "credits"}
            className={tab === "credits" ? "active" : ""}
            onClick={() => studio.set({ reviewerTab: "credits" })}
          >
            Credits
            <span className="mono muted" style={{ fontSize: 10 }}>
              {credits.length}
            </span>
          </button>
        </div>

        <div className="sheet-body scroll">
          {tab === "checks" ? (
            <div className="stack">
              <div className="reviewer-summary gate" role="status">
                <ScoreRing report={report} checking={checking} />
                <div className="grow" style={{ minWidth: 0 }}>
                  <div className="reviewer-gate-line">
                    {checking ? (
                      <>
                        <Clock3 size={14} className="muted" />
                        <span>Checking…</span>
                      </>
                    ) : report.status === "pass" ? (
                      <>
                        <CheckCircle2 size={14} className="green" />
                        <span>{gateLabel(report)}</span>
                      </>
                    ) : report.status === "blocked" ? (
                      <>
                        <AlertCircle size={14} className="danger" />
                        <span>{gateLabel(report)}</span>
                      </>
                    ) : (
                      <>
                        <AlertTriangle size={14} className="amber" />
                        <span>{summaryLabel}</span>
                      </>
                    )}
                  </div>
                  <small className="mono">
                    {report.preset} · {report.target.format.toUpperCase()}
                    {report.target.dpi ? ` ${report.target.dpi} DPI` : ""} · rev {report.rev}
                  </small>
                </div>
              </div>

              {rows.length === 0 ? (
                <div className="card">
                  <div className="row" style={{ justifyContent: "flex-start" }}>
                    <CheckCircle2 size={15} className="green" />
                    <strong>All evaluated journal checks passed</strong>
                  </div>
                  <small style={{ marginTop: 4 }}>
                    Zero errors and zero warnings for {report.preset} ({report.target.format.toUpperCase()}).
                  </small>
                </div>
              ) : (
                <div className="stack" style={{ gap: 6 }}>
                  {rows.map((r) => (
                    <div
                      key={r.key}
                      className="finding"
                      role="button"
                      tabIndex={0}
                      onClick={() => {
                        if (r.focus) {
                          A.focusFinding(r.focus.nodeIds, r.focus.boundsMm);
                          close();
                        }
                      }}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && r.focus) {
                          A.focusFinding(r.focus.nodeIds, r.focus.boundsMm);
                          close();
                        }
                      }}
                    >
                      {icon(r.severity)}
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontSize: 12, fontWeight: 600 }}>
                          {r.rule} · {r.code}
                        </div>
                        <small className="truncate">
                          {r.title} · {r.object}
                        </small>
                        <small className="mono">
                          {fromRust && r.rule === "FIG-008" && r.severity === "incomplete"
                            ? "Text over semi-transparent backdrop skipped in auto-contrast check"
                            : r.observed}
                          {r.threshold !== "—" ? ` (limit ${r.threshold})` : ""}
                        </small>
                      </div>
                      {r.fixId ? (
                        <button
                          type="button"
                          className="secondary sm"
                          title={r.fixLabel ?? undefined}
                          onClick={(e) => {
                            e.stopPropagation();
                            const f = [...report.errors, ...report.warnings, ...report.info].find(
                              (x) => x.fix?.id === r.fixId,
                            );
                            if (f) A.applyFix(report, f);
                          }}
                        >
                          <Wrench size={12} /> Fix
                        </button>
                      ) : (
                        <span />
                      )}
                    </div>
                  ))}
                </div>
              )}

              <details className="qc-details">
                <summary>All {report.checks.length} checks (evaluated checks only)</summary>
                <div className="checks-grid">
                  {report.checks.map((c) => (
                    <Fragment key={c.rule}>
                      <span className="mono">{c.rule}</span>
                      <span className={c.status === "incomplete" ? "amber" : "muted"}>
                        {c.status}
                        {c.reason ? ` · ${c.reason}` : ""}
                      </span>
                    </Fragment>
                  ))}
                </div>
              </details>
            </div>
          ) : (
            <div className="stack" id="credits">
              <div className="row">
                <span className="row" style={{ gap: 6 }}>
                  <Scale size={14} />
                  <strong>Placed artwork credits</strong>
                </span>
                <span className="tag">{credits.length}</span>
              </div>
              {credits.length === 0 ? (
                <div className="card">
                  <small>No placed artwork requires external attribution in this document.</small>
                </div>
              ) : (
                <>
                  <div className="stack" style={{ gap: 8 }}>
                    {credits.map((c) => (
                      <div key={c.id} className="card">
                        <div className="row" style={{ marginBottom: 4 }}>
                          <strong className="truncate grow" style={{ fontSize: 12 }}>
                            {c.title}
                          </strong>
                          <LicenseTag spdx={c.spdx} />
                        </div>
                        <small>
                          {c.author} · {c.source}
                        </small>
                        {c.source_url && (
                          <small className="mono truncate" title={c.source_url}>
                            {c.source_url}
                          </small>
                        )}
                        {c.modifications_history.length > 0 && (
                          <small style={{ marginTop: 3 }}>
                            History: {c.modifications_history.join(" → ")}
                          </small>
                        )}
                      </div>
                    ))}
                  </div>
                  <div className="card">
                    <h4 style={{ marginBottom: 6 }}>Figure-legend credit text</h4>
                    <p style={{ fontSize: 12, margin: 0 }}>{legendCredits(d)}</p>
                  </div>
                  <div className="grid2">
                    <button type="button" className="secondary" onClick={() => void A.copyCredits("legend")}>
                      <ClipboardCopy size={13} /> Copy legend
                    </button>
                    <button type="button" className="secondary" onClick={() => void A.copyCredits("ledger")}>
                      <ClipboardCopy size={13} /> Methods ledger
                    </button>
                  </div>
                  <small>
                    Required notices are embedded inside exported SVG metadata and written to a companion ATTRIBUTION.md file.
                  </small>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
