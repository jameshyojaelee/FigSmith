// Unified "Export & Handoff Hub" Modal (Editorial Terracotta & Warm Stone).
// Replaces scattered single-format export buttons with one crisp, scannable 4-tab modal:
//   1. Journal Submission (Type-42 PDF, Clean SVG, EPS Level 2 w/ CMYK, PNG, PLOS-PACE TIFF)
//   2. Adobe Illustrator & Vector Tools (1-click 72-pt/in clipboard, .ai.svg, native launch, round-trip guide)
//   3. Slides, Talks & LaTeX (PPTX, High-DPI JPEG, Static WebP, LaTeX \includegraphics snippet)
//   4. Project Archive & Animation (.figsmith, .figsmithz, Motion Studio jump)
// Zero native <select> elements; zero neon green/cyan chrome.
import {
  AlertTriangle,
  Archive,
  ArrowRight,
  BookOpen,
  Check,
  CheckCircle2,
  ClipboardCopy,
  Download,
  ExternalLink,
  FileCode2,
  FileImage,
  FileSpreadsheet,
  FileText,
  Film,
  Layers,
  Loader2,
  Monitor,
  PenTool,
  Presentation,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { buildAttributionMarkdown, ccBy3Banner, creditsInUse, gateLabel, isZeroAttributionSpdx } from "../audit/presentation";
import { engine } from "../bridge/engine";
import { copyText, downloadBlob, modKey, saveFile } from "../bridge/platform";
import { auditDocumentCmykGamut } from "../color/cmyk";
import { exportArtboardSvg } from "../render/exportFigure";
import { JOURNAL_SPECS, PRESET_LABEL } from "../scene/registry";
import type { FigSmithDocV1, Hex, Id, Report } from "../scene/types";
import * as A from "../state/actions";
import { computeAllArtboards } from "../state/proActions";
import { studio, useStudio } from "../state/studio";
import { Picker, type PickerOption } from "./Picker";

export type ExportHubTab = "journal" | "illustrator" | "slides" | "archive";

export type ExternalVectorAppId = "illustrator" | "inkscape" | "affinity";

export interface DetectedVectorApp {
  id: ExternalVectorAppId;
  displayName: string;
  version?: string | null;
  bundlePath?: string | null;
  installed: boolean;
}

export type ExportRequest =
  | { format: "pdf"; outlineText: boolean }
  | { format: "svg" }
  | { format: "eps"; cmyk: boolean }
  | { format: "png"; dpi: 300 | 600; transparent: boolean }
  | { format: "tiff"; dpi?: 300 | 450 | 600; maxMb?: number }
  | { format: "illustrator-svg" }
  | { format: "pptx" }
  | { format: "jpeg"; dpi: 300 | 600; quality: number }
  | { format: "webp"; dpi: 300 | 600; quality: number }
  | { format: "figsmith" }
  | { format: "figsmithz" };

/**
 * How an export ended. Only "done" may be shown as a success. "downloaded" means the
 * browser was asked for the file but cannot confirm that it reached the disk.
 */
export type ExportOutcome =
  | { status: "done" }
  | { status: "downloaded"; message: string }
  | { status: "cancelled" }
  | { status: "failed"; message: string };

export type ExportFeedback = { kind: "ok" | "info" | "error"; text: string };

/** Banner for a finished export, or null when the user cancelled it. */
export function exportFeedback(outcome: ExportOutcome, doneText: string): ExportFeedback | null {
  switch (outcome.status) {
    case "done":
      return { kind: "ok", text: doneText };
    case "downloaded":
      return { kind: "info", text: outcome.message };
    case "cancelled":
      return null;
    case "failed":
      return { kind: "error", text: outcome.message };
  }
}

const FEEDBACK_COLOR: Record<ExportFeedback["kind"], string> = {
  ok: "var(--green)",
  info: "var(--amber)",
  error: "var(--red)",
};

export interface ExportHubDialogProps {
  open: boolean;
  onClose: () => void;
  doc: FigSmithDocV1;
  report: Report;
  isDesktop: boolean;
  detectedApps: DetectedVectorApp[];
  onExport: (req: ExportRequest) => Promise<ExportOutcome>;
  onCopyIllustrator: () => void | Promise<boolean | void>;
  onOpenExternal: (app: ExternalVectorAppId) => Promise<ExportOutcome>;
  onOpenMotionExport: () => void;
  onOpenReviewer: () => void;
  /** Optional initial active tab when opening the hub. */
  initialTab?: ExportHubTab;
}

interface TabDef {
  id: ExportHubTab;
  label: string;
  shortLabel: string;
  icon: typeof BookOpen;
}

const TABS: TabDef[] = [
  { id: "journal", label: "Journal Submission", shortLabel: "Journal", icon: BookOpen },
  { id: "illustrator", label: "Illustrator & Vector", shortLabel: "Illustrator", icon: PenTool },
  { id: "slides", label: "Slides, Talks & LaTeX", shortLabel: "Slides & LaTeX", icon: Presentation },
  { id: "archive", label: "Archive & Animation", shortLabel: "Archive", icon: Archive },
];

const EXTERNAL_APP_CATALOG: {
  id: ExternalVectorAppId;
  defaultName: string;
  tagline: string;
}[] = [
  {
    id: "illustrator",
    defaultName: "Adobe Illustrator",
    tagline: "Opens 72 pt/in SVG at exact physical mm scale with live layers & text",
  },
  {
    id: "inkscape",
    defaultName: "Inkscape",
    tagline: "Free open-source SVG editor — preserves FigSmith layer hierarchy",
  },
  {
    id: "affinity",
    defaultName: "Affinity Designer",
    tagline: "Precision vector polish with preserved physical artboard dimensions",
  },
];

function slugifyFileStem(title: string): string {
  const cleaned = title
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 48);
  return cleaned || "figure";
}

function formatMm(mm: number): string {
  return Number.isInteger(mm) ? String(mm) : Number(mm.toFixed(1)).toString();
}

function escapeLatexText(raw: string): string {
  return raw
    .replace(/\\/g, "\\textbackslash{}")
    .replace(/([&%$#_{}])/g, "\\$1")
    .replace(/~/g, "\\textasciitilde{}")
    .replace(/\^/g, "\\textasciicircum{}");
}

/** Generate a publication-ready LaTeX figure environment tailored to the active journal preset. */
export function buildLatexSnippet(doc: FigSmithDocV1): string {
  const stem = slugifyFileStem(doc.title);
  const widthMm = formatMm(doc.artboard.widthMm);
  const presetLabel = PRESET_LABEL[doc.journalPreset] ?? doc.journalPreset;
  const titleEscaped = escapeLatexText(doc.title.trim() || "Untitled Figure");
  const panelLetters = Object.values(doc.nodes)
    .filter((n): n is Extract<FigSmithDocV1["nodes"][string], { type: "group" }> => n.type === "group" && n.panel !== null)
    .map((n) => n.panel!.letter)
    .sort();
  const panelScaffold =
    panelLetters.length > 0
      ? ` (${panelLetters.join("–")}) Describe each panel concisely here.`
      : " Concise summary of experimental findings and statistical annotations.";

  return [
    `% FigSmith export · ${presetLabel} (${widthMm} × ${formatMm(doc.artboard.heightMm)} mm)`,
    "\\begin{figure}[t]",
    "  \\centering",
    `  \\includegraphics[width=${widthMm}mm]{figures/${stem}.pdf}`,
    `  \\caption{\\textbf{${titleEscaped}.}${panelScaffold}}`,
    `  \\label{fig:${stem}}`,
    "\\end{figure}",
  ].join("\n");
}

function computePixels(mm: number, dpi: number): number {
  return Math.max(1, Math.round((mm / 25.4) * dpi));
}

export function ExportHubDialog({
  open,
  onClose,
  doc,
  report,
  isDesktop,
  detectedApps,
  onExport,
  onCopyIllustrator,
  onOpenExternal,
  onOpenMotionExport,
  onOpenReviewer,
  initialTab = "journal",
}: ExportHubDialogProps) {
  const [activeTab, setActiveTab] = useState<ExportHubTab>(initialTab);

  // Format option state
  const [pdfOutlineText, setPdfOutlineText] = useState(false);
  const [epsCmyk, setEpsCmyk] = useState(false);
  const [pngDpi, setPngDpi] = useState<300 | 600>(600);
  const [pngTransparent, setPngTransparent] = useState(false);
  const [rasterSlideDpi, setRasterSlideDpi] = useState<300 | 600>(300);
  const [jpegQuality, setJpegQuality] = useState(92);
  const [webpQuality, setWebpQuality] = useState(90);
  /** Secondary artboard for Clean SVG export; null is the primary artboard. */
  const [selectedArtboardId, setSelectedArtboardId] = useState<Id | null>(null);
  const cmykSoftProof = useStudio((s) => s.cmykSoftProof || s.proof === "cmyk");

  // Action feedback state
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [copiedIllustrator, setCopiedIllustrator] = useState(false);
  const [copiedLatex, setCopiedLatex] = useState(false);
  const [feedback, setFeedback] = useState<ExportFeedback | null>(null);

  const prevFocusRef = useRef<HTMLElement | null>(null);
  const tabButtonRefs = useRef<Record<ExportHubTab, HTMLButtonElement | null>>({
    journal: null,
    illustrator: null,
    slides: null,
    archive: null,
  });

  // Reset transient feedback & move keyboard focus into the dialog whenever the modal opens
  useEffect(() => {
    if (!open) return;
    prevFocusRef.current = document.activeElement as HTMLElement | null;
    setActiveTab(initialTab);
    setFeedback(null);
    setCopiedIllustrator(false);
    setCopiedLatex(false);
    requestAnimationFrame(() => tabButtonRefs.current[initialTab]?.focus({ preventScroll: true }));
  }, [open, initialTab]);

  // Escape closes cleanly when no action is actively running
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busyKey) {
        e.preventDefault();
        e.stopPropagation();
        onClose();
        requestAnimationFrame(() => prevFocusRef.current?.focus?.({ preventScroll: true }));
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [open, busyKey, onClose]);

  const credits = useMemo(() => creditsInUse(doc), [doc]);
  const attributedCredits = useMemo(
    () => credits.filter((c) => !isZeroAttributionSpdx(c.spdx)),
    [credits],
  );
  const ccBy3 = useMemo(() => ccBy3Banner(doc), [doc]);
  const latexSnippet = useMemo(() => buildLatexSnippet(doc), [doc]);
  const cmykFindings = useMemo(() => auditDocumentCmykGamut(doc), [doc]);
  const allArtboards = useMemo(() => computeAllArtboards(doc), [doc]);
  const hasSecondaryArtboards = (doc.artboards?.length ?? 0) > 0;
  // Resolved on every render, so an artboard deleted meanwhile can never be exported.
  const secondaryArtboard = doc.artboards?.find((ab) => ab.id === selectedArtboardId) ?? null;
  const artboardPickerOptions = useMemo<PickerOption<string>[]>(
    () =>
      allArtboards.map((ab) => ({
        value: ab.id,
        label: ab.id === "primary" ? `${ab.name} (Primary)` : ab.name,
        badge: `${ab.widthMm}×${ab.heightMm} mm`,
      })),
    [allArtboards],
  );

  // Artboard IDs repeat across documents ("artboard-2"), so a new document always starts at primary.
  useEffect(() => setSelectedArtboardId(null), [doc.documentId]);
  useEffect(() => {
    if (selectedArtboardId !== null && !doc.artboards?.some((ab) => ab.id === selectedArtboardId)) {
      setSelectedArtboardId(null);
    }
  }, [doc.artboards, selectedArtboardId]);

  const exportCleanSvg = async (): Promise<ExportOutcome> => {
    if (!secondaryArtboard) return onExport({ format: "svg" });
    const list = engine.frame(doc, A.mediaFor, studio.get().renderStyle);
    const svgText = await exportArtboardSvg(doc, list, secondaryArtboard.id);
    const stem = slugifyFileStem(`${doc.title || "figure"}-${secondaryArtboard.name}`);
    const attributionMarkdown = buildAttributionMarkdown(doc, doc.title || "figure");
    const saved = await saveFile(new Blob([svgText], { type: "image/svg+xml" }), `${stem}.svg`, "svg", null, {
      attributionMarkdown,
    });
    if (saved.kind === "cancelled") return { status: "cancelled" };
    // Same rule as the primary export: native saves write the credits next to the figure,
    // browser saves cannot, so the credits go to Downloads.
    if (attributionMarkdown && (saved.kind === "download" || saved.handle)) {
      downloadBlob(new Blob([attributionMarkdown], { type: "text/markdown" }), `${saved.name}.ATTRIBUTION.md`);
    }
    return saved.kind === "disk"
      ? { status: "done" }
      : {
          status: "downloaded",
          message: `Downloaded ${saved.name} (${secondaryArtboard.widthMm}×${secondaryArtboard.heightMm} mm).`,
        };
  };
  const cleanSvgDoneText = secondaryArtboard ? `Exported ${secondaryArtboard.name} as SVG.` : "Exported Clean SVG.";

  const handleHarmonizeCmyk = () => {
    if (cmykFindings.length === 0) return;
    const map: Record<Hex, Hex> = {};
    for (const f of cmykFindings) {
      map[f.hex] = f.proofHex;
    }
    if (A.globalRecolor(map, undefined, "Snap Out-of-Gamut Colors to CMYK")) {
      setFeedback({ kind: "ok", text: `Snapped ${cmykFindings.length} out-of-gamut color(s) into coated-CMYK press gamut.` });
    }
  };

  const detectedById = useMemo(() => {
    const map = new Map<ExternalVectorAppId, DetectedVectorApp>();
    for (const app of detectedApps) {
      map.set(app.id, app);
    }
    return map;
  }, [detectedApps]);

  if (!open) return null;

  const spec = JOURNAL_SPECS[doc.journalPreset];
  const presetLabel = PRESET_LABEL[doc.journalPreset] ?? doc.journalPreset;
  const widthMmStr = formatMm(doc.artboard.widthMm);
  const heightMmStr = formatMm(doc.artboard.heightMm);
  const pngW = computePixels(doc.artboard.widthMm, pngDpi);
  const pngH = computePixels(doc.artboard.heightMm, pngDpi);
  const slideW = computePixels(doc.artboard.widthMm, rasterSlideDpi);
  const slideH = computePixels(doc.artboard.heightMm, rasterSlideDpi);
  const isBusy = busyKey !== null;
  // PDF, EPS, PNG, and TIFF can only draw the primary artboard.
  const primaryOnlyBlocked = secondaryArtboard !== null;
  const primaryOnlyTitle = primaryOnlyBlocked
    ? "Exports the primary artboard only. Set SVG Artboard back to primary to use this format."
    : undefined;

  const runAction = async (key: string, label: string, fn: () => Promise<ExportOutcome>) => {
    if (isBusy) return;
    setBusyKey(key);
    setFeedback(null);
    try {
      setFeedback(exportFeedback(await fn(), label));
    } catch (err) {
      const msg = (err as Error)?.message || String(err);
      setFeedback({ kind: "error", text: msg });
    } finally {
      setBusyKey(null);
    }
  };

  const handleCopyIllustrator = async () => {
    if (isBusy) return;
    setBusyKey("copy-illustrator");
    setFeedback(null);
    try {
      const res = await onCopyIllustrator();
      if (res === false) {
        setFeedback({ kind: "error", text: "Clipboard write was denied by the browser." });
      } else {
        setCopiedIllustrator(true);
        setFeedback({
          kind: "ok",
          text: `Copied 72 pt/in exact-mm SVG — press ${modKey}V in Adobe Illustrator.`,
        });
        window.setTimeout(() => setCopiedIllustrator(false), 3200);
      }
    } catch (err) {
      const msg = (err as Error)?.message || String(err);
      setFeedback({ kind: "error", text: msg });
    } finally {
      setBusyKey(null);
    }
  };

  const handleCopyLatex = async () => {
    const ok = await copyText(latexSnippet);
    if (ok) {
      setCopiedLatex(true);
      setFeedback({ kind: "ok", text: "Copied LaTeX \\includegraphics snippet to clipboard." });
      window.setTimeout(() => setCopiedLatex(false), 2600);
    } else {
      setFeedback({ kind: "error", text: "Could not access clipboard — copy directly from the preview box." });
    }
  };

  const handleTabKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const idx = TABS.findIndex((t) => t.id === activeTab);
    if (e.key === "ArrowRight") {
      e.preventDefault();
      const next = TABS[(idx + 1) % TABS.length].id;
      setActiveTab(next);
      tabButtonRefs.current[next]?.focus();
    } else if (e.key === "ArrowLeft") {
      e.preventDefault();
      const prev = TABS[(idx - 1 + TABS.length) % TABS.length].id;
      setActiveTab(prev);
      tabButtonRefs.current[prev]?.focus();
    }
  };

  const isPass = report.status === "pass" && report.score === 100;
  const isBlocked = report.status === "blocked" || report.errors.length > 0;
  const reviewerBannerBg = isPass
    ? "color-mix(in srgb, var(--green) 9%, var(--lift))"
    : isBlocked
      ? "color-mix(in srgb, var(--red) 10%, var(--lift))"
      : "color-mix(in srgb, var(--amber) 10%, var(--lift))";
  const reviewerBannerBorder = isPass
    ? "color-mix(in srgb, var(--green) 28%, transparent)"
    : isBlocked
      ? "color-mix(in srgb, var(--red) 32%, transparent)"
      : "color-mix(in srgb, var(--amber) 30%, transparent)";

  // Determine which external apps to show (always Illustrator & Inkscape; include Affinity if detected or desktop)
  const visibleExternalApps = EXTERNAL_APP_CATALOG.filter((entry) => {
    if (entry.id === "illustrator" || entry.id === "inkscape") return true;
    return Boolean(detectedById.get(entry.id)?.installed);
  });

  const handleClose = () => {
    if (!isBusy) {
      onClose();
      requestAnimationFrame(() => prevFocusRef.current?.focus?.({ preventScroll: true }));
    }
  };

  return (
    <div className="curtain" onClick={handleClose}>
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label="Export & Handoff Hub"
        data-modal-open="true"
        data-testid="export-hub-dialog"
        style={{
          width: "min(760px, 95vw)",
          maxHeight: "90dvh",
          background: "var(--panel)",
          border: "1px solid var(--rim)",
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div className="sheet-title" style={{ padding: "14px 18px" }}>
          <span
            style={{
              width: 28,
              height: 28,
              borderRadius: 6,
              display: "grid",
              placeItems: "center",
              background: "var(--accent-soft)",
              border: "1px solid var(--accent-border)",
              color: "var(--accent-text)",
              flex: "none",
            }}
          >
            <Download size={15} />
          </span>
          <div style={{ minWidth: 0 }}>
            <h3 style={{ fontSize: 15, lineHeight: 1.25 }}>Export &amp; Handoff Hub</h3>
            <small className="muted" style={{ display: "block", marginTop: 1 }}>
              {doc.title || "Untitled Figure"} ·{" "}
              <span className="mono">
                {widthMmStr} × {heightMmStr} mm
              </span>{" "}
              · {presetLabel}
            </small>
          </div>
          <button
            type="button"
            className="icon sm"
            aria-label="Close Export & Handoff Hub"
            data-testid="export-hub-close"
            disabled={isBusy}
            onClick={handleClose}
          >
            <X size={15} />
          </button>
        </div>

        {/* 4-Tab Bar */}
        <div
          role="tablist"
          aria-label="Export categories"
          data-testid="export-hub-tabs"
          onKeyDown={handleTabKeyDown}
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(4, minmax(0, 1fr))",
            gap: 4,
            padding: "8px 18px",
            background: "var(--well)",
            borderBottom: "1px solid var(--line)",
            flex: "none",
          }}
        >
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                ref={(el) => {
                  tabButtonRefs.current[tab.id] = el;
                }}
                type="button"
                role="tab"
                id={`export-tab-${tab.id}`}
                aria-selected={active}
                aria-controls={`export-panel-${tab.id}`}
                tabIndex={active ? 0 : -1}
                data-testid={`export-hub-tab-${tab.id}`}
                onClick={() => setActiveTab(tab.id)}
                style={{
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: 6,
                  padding: "7px 10px",
                  borderRadius: 6,
                  fontSize: 12,
                  fontWeight: active ? 600 : 500,
                  cursor: "pointer",
                  border: active ? "1px solid var(--accent-border)" : "1px solid transparent",
                  background: active ? "var(--accent-soft)" : "transparent",
                  color: active ? "var(--accent-text)" : "var(--sub)",
                  transition: "background 120ms ease, color 120ms ease, border-color 120ms ease",
                  whiteSpace: "nowrap",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                }}
              >
                <Icon size={13} style={{ flex: "none" }} />
                <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {/* Modal Body */}
        <div className="modal-body scroll stack" style={{ gap: 12, padding: "16px 18px" }}>
          {/* ==================== TAB 1: JOURNAL SUBMISSION ==================== */}
          {activeTab === "journal" && (
            <div
              role="tabpanel"
              id="export-panel-journal"
              aria-labelledby="export-tab-journal"
              data-testid="export-hub-panel-journal"
              className="stack"
              style={{ gap: 12 }}
            >
              {/* Reviewer #2 Readiness + Attribution Ledger Banner */}
              <div
                className="card"
                data-testid="export-hub-reviewer-banner"
                style={{
                  background: reviewerBannerBg,
                  borderColor: reviewerBannerBorder,
                  padding: "11px 13px",
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                }}
              >
                <div className="row" style={{ gap: 10, justifyContent: "space-between", flexWrap: "wrap" }}>
                  <div className="row" style={{ gap: 8, minWidth: 0 }}>
                    {isPass ? (
                      <CheckCircle2 size={16} style={{ color: "var(--green)", flex: "none" }} />
                    ) : (
                      <AlertTriangle
                        size={16}
                        style={{ color: isBlocked ? "var(--red)" : "var(--amber)", flex: "none" }}
                      />
                    )}
                    <div style={{ minWidth: 0 }}>
                      <div className="row" style={{ gap: 6, justifyContent: "flex-start" }}>
                        <strong style={{ fontSize: 12.5 }}>Reviewer #2 Preflight</strong>
                        {isPass ? (
                          <span className="tag green mono" data-testid="export-hub-reviewer-status">
                            ✓ 100 PASS
                          </span>
                        ) : (
                          <span
                            className={`tag ${isBlocked ? "danger" : "amber"} mono`}
                            data-testid="export-hub-reviewer-status"
                          >
                            {report.score !== null ? `${report.score}/100 · ` : ""}
                            {gateLabel(report)}
                          </span>
                        )}
                      </div>
                      <small className="muted" style={{ display: "block", marginTop: 2 }}>
                        {isPass
                          ? `Ready for submission to ${presetLabel} (${spec?.minFontPt ?? 5} pt floor, vector fonts & CVD checked).`
                          : isBlocked
                            ? `${report.errors.length} blocking journal issue${report.errors.length === 1 ? "" : "s"} detected — review and auto-fix before submission.`
                            : `${report.warnings.length} advisory check${report.warnings.length === 1 ? "" : "s"} noted for ${presetLabel}.`}
                      </small>
                    </div>
                  </div>
                  <button
                    type="button"
                    className={isBlocked ? "primary sm" : "secondary sm"}
                    data-testid="export-hub-open-reviewer"
                    onClick={onOpenReviewer}
                  >
                    {isBlocked
                      ? `Fix ${report.errors.length} Issue${report.errors.length === 1 ? "" : "s"}`
                      : "Inspect Report"}
                    <ArrowRight size={12} />
                  </button>
                </div>

                {/* Attribution Ledger Line */}
                <div
                  data-testid="export-hub-attribution-summary"
                  style={{
                    borderTop: "1px solid var(--line)",
                    paddingTop: 7,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 8,
                    flexWrap: "wrap",
                  }}
                >
                  <div className="row" style={{ gap: 6, flexWrap: "wrap" }}>
                    <ShieldCheck
                      size={13}
                      style={{ color: attributedCredits.length === 0 ? "var(--green)" : "var(--secondary-accent)" }}
                    />
                    {attributedCredits.length === 0 ? (
                      <>
                        <span className="tag green">CC0 · Zero Attribution</span>
                        <small className="muted">
                          {credits.length === 0
                            ? "Original vector artwork — no third-party credit file required."
                            : `All ${credits.length} placed icon${credits.length === 1 ? "" : "s"} are CC0 / Public Domain.`}
                        </small>
                      </>
                    ) : (
                      <>
                        <span className="tag">
                          {attributedCredits.length} Attributed Asset{attributedCredits.length === 1 ? "" : "s"}
                        </span>
                        {ccBy3.show && (
                          <span className="tag amber">CC-BY-3.0 Strict ({ccBy3.count})</span>
                        )}
                        <small className="muted">
                          {isDesktop ? "Credits saved alongside the figure." : "Credits download separately."}
                        </small>
                      </>
                    )}
                  </div>
                </div>
              </div>

              {/* CMYK Press Gamut Check Banner */}
              <div
                className="card"
                data-testid="export-hub-cmyk-banner"
                style={{
                  padding: "10px 12px",
                  background:
                    cmykFindings.length === 0
                      ? "color-mix(in srgb, var(--green) 8%, var(--lift))"
                      : "color-mix(in srgb, var(--amber) 10%, var(--lift))",
                  borderColor:
                    cmykFindings.length === 0
                      ? "color-mix(in srgb, var(--green) 26%, transparent)"
                      : "color-mix(in srgb, var(--amber) 32%, transparent)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 8,
                }}
              >
                <div className="row" style={{ gap: 8, justifyContent: "space-between", flexWrap: "wrap" }}>
                  <div className="row" style={{ gap: 7, minWidth: 0 }}>
                    {cmykFindings.length === 0 ? (
                      <CheckCircle2 size={15} style={{ color: "var(--green)", flex: "none" }} />
                    ) : (
                      <AlertTriangle size={15} style={{ color: "var(--amber)", flex: "none" }} />
                    )}
                    <div style={{ minWidth: 0 }}>
                      <div className="row" style={{ gap: 6, justifyContent: "flex-start" }}>
                        <strong style={{ fontSize: 12 }}>CMYK Press Gamut Check</strong>
                        {cmykFindings.length === 0 ? (
                          <span className="tag green" data-testid="cmyk-gamut-status">
                            All colors in CMYK gamut
                          </span>
                        ) : (
                          <span className="tag amber" data-testid="cmyk-gamut-status">
                            {cmykFindings.length} out-of-gamut color{cmykFindings.length === 1 ? "" : "s"}
                          </span>
                        )}
                      </div>
                      {cmykFindings.length > 0 && (
                        <div className="row" style={{ gap: 4, justifyContent: "flex-start", marginTop: 4, flexWrap: "wrap" }}>
                          {cmykFindings.slice(0, 6).map((f) => (
                            <span
                              key={f.hex}
                              className="tag mono"
                              title={`${f.hex} → ${f.proofHex} (ΔE ${f.deltaE.toFixed(2)})`}
                              style={{ display: "inline-flex", alignItems: "center", gap: 4 }}
                            >
                              <span
                                style={{
                                  width: 8,
                                  height: 8,
                                  borderRadius: 2,
                                  background: f.hex,
                                  border: "1px solid var(--rim)",
                                }}
                              />
                              {f.hex}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                  <div className="row" style={{ gap: 6 }}>
                    <button
                      type="button"
                      className={`secondary xs ${cmykSoftProof ? "active" : ""}`}
                      data-testid="export-hub-cmyk-proof-toggle"
                      onClick={() => A.toggleCmykSoftProof()}
                    >
                      CMYK Soft-Proof: {cmykSoftProof ? "On" : "Off"}
                    </button>
                    {cmykFindings.length > 0 && (
                      <button
                        type="button"
                        className="primary xs"
                        data-testid="export-hub-cmyk-harmonize-btn"
                        disabled={isBusy}
                        onClick={handleHarmonizeCmyk}
                      >
                        Harmonize / Soft-Proof
                      </button>
                    )}
                  </div>
                </div>
              </div>

              {/* Multi-Artboard Selector (shown when document defines secondary artboards) */}
              {hasSecondaryArtboards && (
                <div
                  className="card row"
                  data-testid="export-hub-artboard-selector"
                  style={{ padding: "9px 12px", gap: 10, flexWrap: "wrap" }}
                >
                  <div style={{ minWidth: 120 }}>
                    <strong style={{ fontSize: 12 }}>SVG Artboard:</strong>
                    <small className="muted" style={{ display: "block" }}>
                      {allArtboards.length} artboards in document
                    </small>
                  </div>
                  <div className="grow" style={{ minWidth: 180 }}>
                    <Picker
                      ariaLabel="SVG artboard"
                      triggerTestId="export-artboard-picker"
                      value={secondaryArtboard?.id ?? "primary"}
                      options={artboardPickerOptions}
                      disabled={isBusy}
                      onChange={(id) => setSelectedArtboardId(id === "primary" ? null : id)}
                    />
                  </div>
                  <span className="tag" data-testid="export-artboard-scope-badge">
                    Applies to Clean SVG export
                  </span>
                  {secondaryArtboard && (
                    <button
                      type="button"
                      className="secondary sm"
                      data-testid="export-btn-selected-artboard-svg"
                      disabled={isBusy}
                      onClick={() =>
                        void runAction("artboard-svg", cleanSvgDoneText, exportCleanSvg)
                      }
                    >
                      {busyKey === "artboard-svg" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                      Export Artboard SVG
                    </button>
                  )}
                  {secondaryArtboard && (
                    <small className="muted" data-testid="export-artboard-scope-note" style={{ flexBasis: "100%" }}>
                      PDF, EPS, PNG, and TIFF are off while a secondary artboard is selected. The Illustrator and Slides tabs
                      always use the primary artboard.
                    </small>
                  )}
                </div>
              )}

              {/* 1. Type-42 PDF */}
              <div className="card" data-testid="export-card-pdf" style={{ display: "flex", flexDirection: "column", gap: 9 }}>
                <div className="row" style={{ justifyContent: "space-between", gap: 12, alignItems: "flex-start" }}>
                  <div style={{ minWidth: 0 }}>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <FileText size={14} style={{ color: "var(--accent-text)" }} />
                      <strong>Type-42 PDF (.pdf)</strong>
                      <span className="tag accent">Recommended</span>
                      <span className="tag">Arimo &amp; STIX Bundled</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 3 }}>
                      Press-ready vector PDF at exact physical mm with live editable text (100% embedded SIL OFL fonts).
                    </small>
                  </div>
                  <button
                    type="button"
                    className="primary sm"
                    data-testid="export-btn-pdf"
                    disabled={isBusy || primaryOnlyBlocked}
                    title={primaryOnlyTitle}
                    onClick={() =>
                      void runAction(
                        "pdf",
                        `Exported Type-42 PDF${pdfOutlineText ? " (outlined text)" : ""}.`,
                        () => onExport({ format: "pdf", outlineText: pdfOutlineText }),
                      )
                    }
                  >
                    {busyKey === "pdf" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                    Export PDF
                  </button>
                </div>
                <div
                  style={{
                    borderTop: "1px solid var(--line)",
                    paddingTop: 7,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 10,
                  }}
                >
                  <button
                    type="button"
                    role="switch"
                    aria-checked={pdfOutlineText}
                    data-testid="export-pdf-outline-toggle"
                    className="toggle-switch"
                    disabled={isBusy}
                    onClick={() => setPdfOutlineText((v) => !v)}
                    style={{ width: "100%", padding: 0 }}
                  >
                    <span className="grow" style={{ textAlign: "left" }}>
                      <span style={{ fontSize: 12, color: "var(--sub)", fontWeight: 500 }}>
                        Outline text as vector paths
                      </span>
                      <small className="muted" style={{ display: "block" }}>
                        Enable only if a legacy journal portal rejects embedded font subsets
                      </small>
                    </span>
                    <span className="switch-track">
                      <i />
                    </span>
                  </button>
                </div>
              </div>

              {/* 2. Clean SVG + 3. EPS Level 2 (compact 2-column row) */}
              <div className="grid2" style={{ gap: 10 }}>
                <div className="card" data-testid="export-card-svg" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 10 }}>
                  <div>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <Layers size={14} style={{ color: "var(--secondary-accent)" }} />
                      <strong>Clean SVG (.svg)</strong>
                      <span className="tag">Named Layers</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 4 }}>
                      Standards-compliant vector SVG in physical <code className="mono">mm</code> with clean layer groups and zero bloat.
                    </small>
                  </div>
                  <div className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                    <span className="mono muted" style={{ fontSize: 11 }}>
                      {secondaryArtboard
                        ? `${secondaryArtboard.name} · ${formatMm(secondaryArtboard.widthMm)}×${formatMm(secondaryArtboard.heightMm)} mm`
                        : `${widthMmStr}×${heightMmStr} mm`}
                    </span>
                    <button
                      type="button"
                      className="secondary sm"
                      data-testid="export-btn-svg"
                      disabled={isBusy}
                      onClick={() =>
                        void runAction("svg", cleanSvgDoneText, exportCleanSvg)
                      }
                    >
                      {busyKey === "svg" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                      Export SVG
                    </button>
                  </div>
                </div>

                <div className="card" data-testid="export-card-eps" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 9 }}>
                  <div>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <FileCode2 size={14} style={{ color: "var(--accent-text)" }} />
                      <strong>EPS Level 2 (.eps)</strong>
                      <span className="tag">PNAS · Elsevier · Springer</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 4 }}>
                      Encapsulated PostScript Level 2 vector file for traditional print typesetting workflows.
                    </small>
                  </div>
                  <div style={{ borderTop: "1px solid var(--line)", paddingTop: 7, display: "flex", flexDirection: "column", gap: 8 }}>
                    <button
                      type="button"
                      role="switch"
                      aria-checked={epsCmyk}
                      data-testid="export-eps-cmyk-toggle"
                      className="toggle-switch"
                      disabled={isBusy}
                      onClick={() => setEpsCmyk((v) => !v)}
                      style={{ width: "100%", padding: 0 }}
                    >
                      <span className="grow" style={{ textAlign: "left", fontSize: 12, color: "var(--sub)" }}>
                        <strong>CMYK Print Colors</strong>
                      </span>
                      <span className="switch-track">
                        <i />
                      </span>
                    </button>
                    <div className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                      <span className="mono muted" style={{ fontSize: 11 }}>
                        {epsCmyk ? "DeviceCMYK" : "DeviceRGB"}
                      </span>
                      <button
                        type="button"
                        className="secondary sm"
                        data-testid="export-btn-eps"
                        disabled={isBusy || primaryOnlyBlocked}
                        title={primaryOnlyTitle}
                        onClick={() =>
                          void runAction(
                            "eps",
                            `Exported EPS Level 2 (${epsCmyk ? "CMYK" : "RGB"}).`,
                            () => onExport({ format: "eps", cmyk: epsCmyk }),
                          )
                        }
                      >
                        {busyKey === "eps" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                        Export EPS
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* 4. 600 DPI PNG + 5. PLOS-PACE TIFF */}
              <div className="grid2" style={{ gap: 10 }}>
                <div className="card" data-testid="export-card-png" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 9 }}>
                  <div>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <FileImage size={14} style={{ color: "var(--secondary-accent)" }} />
                      <strong>{pngDpi} DPI PNG (.png)</strong>
                      <span className="tag mono">
                        {pngW}×{pngH} px
                      </span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 4 }}>
                      Lossless raster export with crisp subpixel-aligned typography.
                    </small>
                  </div>
                  <div className="stack" style={{ gap: 7 }}>
                    <div className="row" style={{ gap: 6 }}>
                      <div className="segment grow" role="radiogroup" aria-label="PNG DPI" data-testid="export-png-dpi">
                        {([300, 600] as const).map((dpi) => (
                          <button
                            key={dpi}
                            type="button"
                            role="radio"
                            aria-checked={pngDpi === dpi}
                            className={pngDpi === dpi ? "active" : ""}
                            disabled={isBusy}
                            onClick={() => setPngDpi(dpi)}
                          >
                            {dpi} DPI
                          </button>
                        ))}
                      </div>
                      <div className="segment grow" role="radiogroup" aria-label="PNG Background" data-testid="export-png-bg">
                        <button
                          type="button"
                          role="radio"
                          aria-checked={!pngTransparent}
                          className={!pngTransparent ? "active" : ""}
                          disabled={isBusy}
                          onClick={() => setPngTransparent(false)}
                        >
                          White
                        </button>
                        <button
                          type="button"
                          role="radio"
                          aria-checked={pngTransparent}
                          className={pngTransparent ? "active" : ""}
                          disabled={isBusy}
                          onClick={() => setPngTransparent(true)}
                        >
                          Transparent
                        </button>
                      </div>
                    </div>
                    <div className="row" style={{ justifyContent: "flex-end" }}>
                      <button
                        type="button"
                        className="secondary sm"
                        data-testid="export-btn-png"
                        disabled={isBusy || primaryOnlyBlocked}
                        title={primaryOnlyTitle}
                        onClick={() =>
                          void runAction(
                            "png",
                            `Exported ${pngDpi} DPI PNG (${pngTransparent ? "transparent" : "white"} background).`,
                            () => onExport({ format: "png", dpi: pngDpi, transparent: pngTransparent }),
                          )
                        }
                      >
                        {busyKey === "png" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                        Export PNG
                      </button>
                    </div>
                  </div>
                </div>

                <div className="card" data-testid="export-card-tiff" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 10 }}>
                  <div>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <FileSpreadsheet size={14} style={{ color: "var(--green)" }} />
                      <strong>PLOS-PACE TIFF (.tif)</strong>
                      <span className="tag green">≤ 10 MB Auto</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 4 }}>
                      Flat RGB8 LZW-compressed TIFF (zero alpha channel). Automatically steps DPI down between 600 → 300 DPI to stay strictly under 10 MB.
                    </small>
                  </div>
                  <div className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                    <span className="mono muted" style={{ fontSize: 11 }}>
                      RGB8 · LZW · No Alpha
                    </span>
                    <button
                      type="button"
                      className="secondary sm"
                      data-testid="export-btn-tiff"
                      disabled={isBusy || primaryOnlyBlocked}
                      title={primaryOnlyTitle}
                      onClick={() =>
                        void runAction("tiff", "Exported PLOS-PACE LZW TIFF (≤ 10 MB).", () =>
                          onExport({ format: "tiff", dpi: 600, maxMb: 10 }),
                        )
                      }
                    >
                      {busyKey === "tiff" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                      Export TIFF
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ==================== TAB 2: ILLUSTRATOR & VECTOR TOOLS ==================== */}
          {activeTab === "illustrator" && (
            <div
              role="tabpanel"
              id="export-panel-illustrator"
              aria-labelledby="export-tab-illustrator"
              data-testid="export-hub-panel-illustrator"
              className="stack"
              style={{ gap: 12 }}
            >
              {/* Primary 1-Click Copy + Download .ai.svg */}
              <div
                className="card"
                style={{
                  background: "var(--accent-soft)",
                  borderColor: "var(--accent-border)",
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                }}
              >
                <div className="row" style={{ justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
                  <div style={{ minWidth: 0, flex: "1 1 260px" }}>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start" }}>
                      <PenTool size={15} style={{ color: "var(--accent-text)" }} />
                      <strong>Copy for Adobe Illustrator</strong>
                      <span className="tag accent mono">{modKey}⇧C</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 3 }}>
                      Copies a 72 pt/in exact-mm SVG straight to your clipboard — press{" "}
                      <strong className="mono">{modKey}V</strong> in Illustrator with live layers, editable text, and 100.0% physical scale.
                    </small>
                  </div>
                  <button
                    type="button"
                    className="primary sm"
                    data-testid="export-btn-copy-illustrator"
                    disabled={isBusy}
                    onClick={() => void handleCopyIllustrator()}
                  >
                    {busyKey === "copy-illustrator" ? (
                      <Loader2 size={13} className="spin" />
                    ) : copiedIllustrator ? (
                      <Check size={13} />
                    ) : (
                      <ClipboardCopy size={13} />
                    )}
                    {copiedIllustrator ? "Copied — Paste with ⌘V!" : `Copy for Illustrator (${modKey}⇧C)`}
                  </button>
                </div>
              </div>

              {/* Download Illustrator-Ready SVG (.ai.svg) */}
              <div className="card" data-testid="export-card-ai-svg">
                <div className="row" style={{ justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
                  <div style={{ minWidth: 0, flex: "1 1 260px" }}>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <Layers size={14} style={{ color: "var(--secondary-accent)" }} />
                      <strong>Illustrator-Ready SVG (.ai.svg)</strong>
                      <span className="tag">72 pt/in Exact Scale</span>
                      <span className="tag green">Round-Trip Metadata</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 3 }}>
                      Saves with Illustrator&apos;s native 72 pt/in coordinate space, top-level{" "}
                      <code className="mono">&lt;g id&gt;</code> layers, and embedded{" "}
                      <code className="mono">figsmith-roundtrip</code> metadata so edits re-import cleanly back into FigSmith.
                    </small>
                  </div>
                  <button
                    type="button"
                    className="secondary sm"
                    data-testid="export-btn-ai-svg"
                    disabled={isBusy}
                    onClick={() =>
                      void runAction("illustrator-svg", "Downloaded Illustrator-ready .ai.svg.", () =>
                        onExport({ format: "illustrator-svg" }),
                      )
                    }
                  >
                    {busyKey === "illustrator-svg" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                    Download .ai.svg
                  </button>
                </div>
              </div>

              {/* Direct Native App Handoff */}
              <div className="card stack" style={{ gap: 9 }} data-testid="export-card-native-handoff">
                <div className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                  <div className="row" style={{ gap: 6 }}>
                    <Monitor size={14} style={{ color: "var(--text)" }} />
                    <strong>Open Directly in External Vector App</strong>
                  </div>
                  <span className={`tag ${isDesktop ? "green" : ""}`}>
                    {isDesktop ? "Desktop Native Handoff" : "Web Studio Mode"}
                  </span>
                </div>

                {!isDesktop && (
                  <small className="muted" data-testid="export-hub-web-handoff-hint">
                    Direct 1-click app launch is enabled in <strong>FigSmith Desktop</strong>. In the browser, click{" "}
                    <strong>Copy for Illustrator ({modKey}⇧C)</strong> and paste with <strong>{modKey}V</strong>, or drag the downloaded{" "}
                    <code className="mono">.ai.svg</code> onto Adobe Illustrator or Inkscape.
                  </small>
                )}

                <div className="stack" style={{ gap: 7 }}>
                  {visibleExternalApps.map((entry) => {
                    const detected = detectedById.get(entry.id);
                    const installed = Boolean(isDesktop && detected?.installed);
                    const displayName = detected?.displayName || entry.defaultName;
                    const busy = busyKey === `open-${entry.id}`;
                    return (
                      <div
                        key={entry.id}
                        data-testid={`export-external-row-${entry.id}`}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          gap: 10,
                          padding: "8px 10px",
                          borderRadius: 5,
                          background: "var(--panel)",
                          border: "1px solid var(--line)",
                        }}
                      >
                        <div style={{ minWidth: 0 }}>
                          <div className="row" style={{ gap: 6, justifyContent: "flex-start" }}>
                            <strong style={{ fontSize: 12.5 }}>{displayName}</strong>
                            {detected?.version && <span className="tag mono">{detected.version}</span>}
                            {isDesktop ? (
                              <span className={`tag ${installed ? "green" : ""}`}>
                                {installed ? "Detected" : "Not Installed"}
                              </span>
                            ) : (
                              <span className="tag">Desktop Only</span>
                            )}
                          </div>
                          <small className="muted" style={{ display: "block", marginTop: 2 }}>
                            {entry.tagline}
                          </small>
                        </div>
                        <button
                          type="button"
                          className={installed ? "secondary sm" : "ghost sm"}
                          data-testid={`export-btn-open-${entry.id}`}
                          disabled={!installed || isBusy}
                          title={
                            !isDesktop
                              ? "Use Copy for Illustrator or Download .ai.svg on Web; install FigSmith Desktop for 1-click launch"
                              : !installed
                                ? `${displayName} was not found in standard system application folders`
                                : `Open ${doc.title || "figure"} directly in ${displayName}`
                          }
                          onClick={() =>
                            void runAction(`open-${entry.id}`, `Opened figure in ${displayName}.`, () =>
                              onOpenExternal(entry.id),
                            )
                          }
                        >
                          {busy ? <Loader2 size={12} className="spin" /> : <ExternalLink size={12} />}
                          Open in {entry.id === "illustrator" ? "Illustrator" : entry.id === "inkscape" ? "Inkscape" : "Affinity"}
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* 3-Step Visual Mini-Guide: Lossless FigSmith <-> Illustrator Round-Trip */}
              <div className="card stack" style={{ gap: 8 }} data-testid="export-hub-roundtrip-guide">
                <div className="row" style={{ gap: 6, justifyContent: "flex-start" }}>
                  <Sparkles size={13} style={{ color: "var(--accent-text)" }} />
                  <strong style={{ fontSize: 12 }}>Lossless FigSmith ↔ Illustrator Round-Trip</strong>
                </div>
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
                    gap: 8,
                  }}
                >
                  {[
                    {
                      step: "1",
                      title: "Send at 72 pt/in",
                      body: "Copy (⌘⇧C), download .ai.svg, or click Open — artboard arrives at 100.0% physical mm.",
                    },
                    {
                      step: "2",
                      title: "Polish Vectors",
                      body: "Refine Bezier curves, kerning, or custom effects inside Illustrator's preserved layer stack.",
                    },
                    {
                      step: "3",
                      title: "Drop Back In",
                      body: "Save as SVG and drop onto FigSmith — embedded metadata restores journal preset & provenance.",
                    },
                  ].map((item) => (
                    <div
                      key={item.step}
                      style={{
                        padding: "8px 9px",
                        borderRadius: 5,
                        background: "var(--panel)",
                        border: "1px solid var(--line)",
                      }}
                    >
                      <div className="row" style={{ gap: 6, justifyContent: "flex-start", marginBottom: 4 }}>
                        <span
                          className="mono"
                          style={{
                            width: 18,
                            height: 18,
                            borderRadius: 99,
                            display: "grid",
                            placeItems: "center",
                            fontSize: 10.5,
                            fontWeight: 700,
                            background: "var(--accent-soft)",
                            color: "var(--accent-text)",
                            border: "1px solid var(--accent-border)",
                            flex: "none",
                          }}
                        >
                          {item.step}
                        </span>
                        <strong style={{ fontSize: 11.5 }}>{item.title}</strong>
                      </div>
                      <small className="muted" style={{ display: "block", lineHeight: 1.4 }}>
                        {item.body}
                      </small>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* ==================== TAB 3: SLIDES, TALKS & LATEX ==================== */}
          {activeTab === "slides" && (
            <div
              role="tabpanel"
              id="export-panel-slides"
              aria-labelledby="export-tab-slides"
              data-testid="export-hub-panel-slides"
              className="stack"
              style={{ gap: 12 }}
            >
              {/* PowerPoint (.pptx) */}
              <div className="card" data-testid="export-card-pptx">
                <div className="row" style={{ justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
                  <div style={{ minWidth: 0, flex: "1 1 280px" }}>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <Presentation size={15} style={{ color: "var(--accent-text)" }} />
                      <strong>PowerPoint Slide (.pptx)</strong>
                      <span className="tag accent">16:9 Vector + PNG</span>
                      <span className="tag">PowerPoint · Keynote · Google Slides</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 4 }}>
                      Generates a crisp 16:9 presentation slide with a natively editable vector SVG, 300 DPI PNG fallback for older viewers, and figure attribution automatically placed in Speaker Notes.
                    </small>
                  </div>
                  <button
                    type="button"
                    className="primary sm"
                    data-testid="export-btn-pptx"
                    disabled={isBusy}
                    onClick={() =>
                      void runAction("pptx", "Exported 16:9 PowerPoint (.pptx) with vector SVG & speaker notes.", () =>
                        onExport({ format: "pptx" }),
                      )
                    }
                  >
                    {busyKey === "pptx" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                    Export PPTX
                  </button>
                </div>
              </div>

              {/* High-DPI JPEG & Static WebP */}
              <div className="card stack" style={{ gap: 10 }} data-testid="export-card-slides-raster">
                <div className="row" style={{ justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
                  <div className="row" style={{ gap: 6 }}>
                    <FileImage size={14} style={{ color: "var(--secondary-accent)" }} />
                    <strong>High-DPI JPEG &amp; Static WebP</strong>
                    <span className="tag mono">
                      {slideW}×{slideH} px
                    </span>
                  </div>
                  <div
                    className="segment"
                    role="radiogroup"
                    aria-label="JPEG and WebP DPI"
                    data-testid="export-slide-dpi"
                    style={{ width: 152 }}
                  >
                    {([300, 600] as const).map((dpi) => (
                      <button
                        key={dpi}
                        type="button"
                        role="radio"
                        aria-checked={rasterSlideDpi === dpi}
                        className={rasterSlideDpi === dpi ? "active" : ""}
                        disabled={isBusy}
                        onClick={() => setRasterSlideDpi(dpi)}
                      >
                        {dpi} DPI
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid2" style={{ gap: 10 }}>
                  {/* JPEG */}
                  <div
                    style={{
                      padding: "10px 11px",
                      borderRadius: 5,
                      background: "var(--panel)",
                      border: "1px solid var(--line)",
                      display: "flex",
                      flexDirection: "column",
                      gap: 8,
                    }}
                  >
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <strong>High-DPI JPEG (.jpg)</strong>
                      <span className="mono muted" style={{ fontSize: 11 }}>
                        Quality {jpegQuality}%
                      </span>
                    </div>
                    <input
                      type="range"
                      aria-label="JPEG quality percentage"
                      data-testid="export-jpeg-quality"
                      min={70}
                      max={100}
                      step={1}
                      value={jpegQuality}
                      disabled={isBusy}
                      onChange={(e) => setJpegQuality(Number(e.target.value))}
                    />
                    <div className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                      <small className="muted">Compact for decks &amp; grants</small>
                      <button
                        type="button"
                        className="secondary sm"
                        data-testid="export-btn-jpeg"
                        disabled={isBusy}
                        onClick={() =>
                          void runAction(
                            "jpeg",
                            `Exported ${rasterSlideDpi} DPI JPEG (${jpegQuality}% quality).`,
                            () => onExport({ format: "jpeg", dpi: rasterSlideDpi, quality: jpegQuality }),
                          )
                        }
                      >
                        {busyKey === "jpeg" ? <Loader2 size={12} className="spin" /> : <Download size={12} />}
                        Export JPEG
                      </button>
                    </div>
                  </div>

                  {/* WebP */}
                  <div
                    style={{
                      padding: "10px 11px",
                      borderRadius: 5,
                      background: "var(--panel)",
                      border: "1px solid var(--line)",
                      display: "flex",
                      flexDirection: "column",
                      gap: 8,
                    }}
                  >
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <strong>Static WebP (.webp)</strong>
                      <span className="mono muted" style={{ fontSize: 11 }}>
                        Quality {webpQuality}%
                      </span>
                    </div>
                    <input
                      type="range"
                      aria-label="WebP quality percentage"
                      data-testid="export-webp-quality"
                      min={70}
                      max={100}
                      step={1}
                      value={webpQuality}
                      disabled={isBusy}
                      onChange={(e) => setWebpQuality(Number(e.target.value))}
                    />
                    <div className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                      <small className="muted">Crisp for web &amp; GitHub</small>
                      <button
                        type="button"
                        className="secondary sm"
                        data-testid="export-btn-webp"
                        disabled={isBusy}
                        onClick={() =>
                          void runAction(
                            "webp",
                            `Exported ${rasterSlideDpi} DPI Static WebP (${webpQuality}% quality).`,
                            () => onExport({ format: "webp", dpi: rasterSlideDpi, quality: webpQuality }),
                          )
                        }
                      >
                        {busyKey === "webp" ? <Loader2 size={12} className="spin" /> : <Download size={12} />}
                        Export WebP
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              {/* LaTeX \includegraphics Snippet */}
              <div className="card stack" style={{ gap: 8 }} data-testid="export-card-latex">
                <div className="row" style={{ justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
                  <div>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start" }}>
                      <FileCode2 size={14} style={{ color: "var(--accent-text)" }} />
                      <strong>LaTeX \includegraphics Snippet</strong>
                      <span className="tag mono">width={widthMmStr}mm</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 2 }}>
                      Matches your exact physical journal width with a ready-to-edit <code className="mono">\caption&#123;&#125;</code> scaffold.
                    </small>
                  </div>
                  <button
                    type="button"
                    className="secondary sm"
                    data-testid="export-btn-copy-latex"
                    onClick={() => void handleCopyLatex()}
                  >
                    {copiedLatex ? <Check size={12} /> : <ClipboardCopy size={12} />}
                    {copiedLatex ? "Copied Snippet!" : "Copy LaTeX Snippet"}
                  </button>
                </div>
                <pre
                  data-testid="export-latex-preview"
                  className="mono"
                  style={{
                    margin: 0,
                    padding: "10px 12px",
                    borderRadius: 5,
                    background: "var(--well)",
                    border: "1px solid var(--line)",
                    color: "var(--sub)",
                    fontSize: 11.5,
                    lineHeight: 1.5,
                    overflowX: "auto",
                    userSelect: "all",
                  }}
                >
                  {latexSnippet}
                </pre>
              </div>
            </div>
          )}

          {/* ==================== TAB 4: PROJECT ARCHIVE & ANIMATION ==================== */}
          {activeTab === "archive" && (
            <div
              role="tabpanel"
              id="export-panel-archive"
              aria-labelledby="export-tab-archive"
              data-testid="export-hub-panel-archive"
              className="stack"
              style={{ gap: 12 }}
            >
              <div className="grid2" style={{ gap: 10 }}>
                {/* .figsmith canonical JSON */}
                <div
                  className="card"
                  data-testid="export-card-figsmith"
                  style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 10 }}
                >
                  <div>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <FileCode2 size={14} style={{ color: "var(--secondary-accent)" }} />
                      <strong>Canonical Scene (.figsmith)</strong>
                      <span className="tag">Git-Diffable JSON</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 4 }}>
                      Deterministic, canonicalized scene JSON ideal for version control, code review, and reproducible manuscript repositories.
                    </small>
                  </div>
                  <div className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                    <span className="mono muted" style={{ fontSize: 11 }}>
                      {Object.keys(doc.nodes).length} nodes · {doc.layers.length} layers
                    </span>
                    <button
                      type="button"
                      className="secondary sm"
                      data-testid="export-btn-figsmith"
                      disabled={isBusy}
                      onClick={() =>
                        void runAction("figsmith", "Saved canonical .figsmith scene.", () =>
                          onExport({ format: "figsmith" }),
                        )
                      }
                    >
                      {busyKey === "figsmith" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                      Save .figsmith
                    </button>
                  </div>
                </div>

                {/* .figsmithz portable archive */}
                <div
                  className="card"
                  data-testid="export-card-figsmithz"
                  style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 10 }}
                >
                  <div>
                    <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                      <Archive size={14} style={{ color: "var(--accent-text)" }} />
                      <strong>Portable Archive (.figsmithz)</strong>
                      <span className="tag accent">Self-Contained</span>
                    </div>
                    <small className="muted" style={{ display: "block", marginTop: 4 }}>
                      Single portable ZIP archive bundling the canonical scene, embedded SVG icons, linked media snapshots, and SHA-256 provenance ledger.
                    </small>
                  </div>
                  <div className="row" style={{ justifyContent: "space-between", gap: 8 }}>
                    <span className="mono muted" style={{ fontSize: 11 }}>
                      {Object.keys(doc.provenance).length} linked source{Object.keys(doc.provenance).length === 1 ? "" : "s"}
                    </span>
                    <button
                      type="button"
                      className="primary sm"
                      data-testid="export-btn-figsmithz"
                      disabled={isBusy}
                      onClick={() =>
                        void runAction("figsmithz", "Saved self-contained .figsmithz archive.", () =>
                          onExport({ format: "figsmithz" }),
                        )
                      }
                    >
                      {busyKey === "figsmithz" ? <Loader2 size={13} className="spin" /> : <Download size={13} />}
                      Save .figsmithz
                    </button>
                  </div>
                </div>
              </div>

              {/* Motion Studio Export Quick Jump */}
              <div
                className="card"
                data-testid="export-card-motion-jump"
                style={{
                  background: "var(--accent-soft)",
                  borderColor: "var(--accent-border)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 14,
                  flexWrap: "wrap",
                }}
              >
                <div style={{ minWidth: 0, flex: "1 1 280px" }}>
                  <div className="row" style={{ gap: 6, justifyContent: "flex-start", flexWrap: "wrap" }}>
                    <Film size={15} style={{ color: "var(--accent-text)" }} />
                    <strong>Motion Studio Video &amp; Animation</strong>
                    <span className="tag">MP4 · WebP · GIF · WebM</span>
                  </div>
                  <small className="muted" style={{ display: "block", marginTop: 4 }}>
                    {doc.motion
                      ? `Timeline authored (${doc.motion.durationS.toFixed(1)} s · ${doc.motion.beats.length} beat${doc.motion.beats.length === 1 ? "" : "s"}). Export frame-exact animated figures for talks, journals & social posts.`
                      : "Turn this figure into an animated pathway walkthrough with frame-exact BT.709 H.264 MP4, WebP, GIF, or WebM export."}
                  </small>
                </div>
                <button
                  type="button"
                  className="primary sm"
                  data-testid="export-btn-open-motion"
                  disabled={isBusy}
                  onClick={onOpenMotionExport}
                >
                  Open Motion Studio Export (MP4 / WebP / GIF / WebM) →
                </button>
              </div>
            </div>
          )}

          {/* Inline Status / Feedback Banner */}
          {feedback && (
            <div
              role="status"
              data-testid="export-hub-feedback"
              data-kind={feedback.kind}
              className="card row"
              style={{
                gap: 8,
                justifyContent: "flex-start",
                padding: "9px 12px",
                background: `color-mix(in srgb, ${FEEDBACK_COLOR[feedback.kind]} 10%, var(--lift))`,
                borderColor: `color-mix(in srgb, ${FEEDBACK_COLOR[feedback.kind]} 30%, transparent)`,
              }}
            >
              {feedback.kind === "ok" ? (
                <CheckCircle2 size={14} style={{ color: "var(--green)", flex: "none" }} />
              ) : feedback.kind === "info" ? (
                <Download size={14} style={{ color: "var(--amber)", flex: "none" }} />
              ) : (
                <AlertTriangle size={14} style={{ color: "var(--red)", flex: "none" }} />
              )}
              <small style={{ color: "var(--text)" }}>{feedback.text}</small>
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="modal-footer" style={{ justifyContent: "space-between" }}>
          <small className="muted">
            {attributedCredits.length === 0
              ? "100% local export · Zero telemetry"
              : isDesktop ? "Companion .ATTRIBUTION.md saved with figure exports" : "Check Downloads for .ATTRIBUTION.md"}
          </small>
          {!isDesktop && attributedCredits.length > 0 && (
            <button
              type="button"
              className="secondary sm"
              disabled={isBusy}
              onClick={() => {
                const name = doc.title || "figure";
                const md = buildAttributionMarkdown(doc, name);
                if (md) downloadBlob(new Blob([md], { type: "text/markdown" }), `${name}.ATTRIBUTION.md`);
              }}
            >
              <Download size={13} /> Download credits
            </button>
          )}
          <button
            type="button"
            className="secondary sm"
            data-testid="export-hub-done"
            disabled={isBusy}
            onClick={handleClose}
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}
