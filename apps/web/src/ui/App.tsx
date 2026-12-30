// V2 Bio for Humanity Shell (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §1–§2):
// Exact 3-row shell: 54 px Header · minmax(0,1fr) Workspace · 28 px Footer.
// Home view: 260 px HomeNav + centered HomeView (Hero + 6 live rendered Showcases).
// Studio view: 260 px full-height Left Library + Bench (42 px Canvas Ribbon over [Stage | 320 px Inspector]).
import { ChevronLeft, Menu, Share2, ShieldCheck, X } from "lucide-react";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { assets } from "../bridge/assets";
import {
  getOsiHost,
  initOsiMobileDocument,
  isOsiMobileHost,
  listenOsiEvent,
  osiPlatform,
} from "../bridge/osiHost";
import {
  detectExternalVectorApps,
  env,
  flushNativeAssetCache,
  getNativePrivacyPolicyStatus,
  getNativePrivacyTier,
  listenTauriEvent,
  macTauri,
  setNativePrivacyTier,
  syncNativeActiveDocument,
  updateNativeDocumentSensitivity,
  type DetectedVectorApp,
  type McpDocSyncEvent,
  type PrivacyTier,
  type UpdateProgressPayload,
} from "../bridge/platform";
import { playbackStore } from "../motion/playbackStore";
import { upgradeDraftDocument, upgradeDraftSvgString, type DraftUpgradeOptions, type DraftUpgradeResult } from "../interop/draftUpgrader";
import { OKABE_ITO_DATA_PALETTE, sha256HexString } from "../render/displayList";
import { encodeCanonical, mm3 } from "../scene/canonical";
import { insertEdits, uniqueId } from "../scene/factory";
import type { DataBoundPlotNode, DataPlotKind } from "../scene/types";
import * as A from "../state/actions";
import {
  applyMcpDocSync,
  closeTab,
  cycleTab,
  docStore,
  newBlankDocument,
  openDocInNewTab,
  openStudioMotionFigure,
  reopenClosedTab,
  runUpdateCheck,
  shouldSuppressUiMcpEcho,
  studio,
  toast,
  useDoc,
  useStudio,
} from "../state/studio";
import { BioSuiteSheet, CanvasRibbon, DocumentTabBar, Footer, Header } from "./Chrome";
import { COMMANDS, matches } from "./commands";
import { ExportHubDialog } from "./ExportHubDialog";
import { proposalBranchStore } from "./GhostDiffOverlay";
import { type GuideActionId } from "./guidebookContent";
import { GuidebookModal, type GuidebookTab } from "./GuidebookModal";
import { HomeNav, HomeView } from "./HomeView";
import { Inspector } from "./Inspector";
import { computeLayout, INSPECTOR_MAX_W, INSPECTOR_MIN_W, INSPECTOR_W, LEFT_MAX_W, LEFT_MIN_W, LEFT_W } from "./layout";
import { LeftDock, Rail } from "./LeftDock";
import { LibraryDialog } from "./LibraryDialog";
import { MotionDock } from "./MotionDock";
import { MotionExportDialog } from "./MotionExportDialog";
import { markOnboardingDone } from "./OnboardingChecklist";
import { CommandPalette, ShortcutsSheet, Toast } from "./Overlays";
import { PersonalAiDrawer } from "./PersonalAiDrawer";
import { PlateBuilderDialog } from "./PlateBuilderDialog";
import { Reviewer2DemoBanner } from "./Reviewer2DemoBanner";
import {
  auditReviewer2DemoDoc,
  buildFlawedReviewer2DemoDoc,
  commitReviewer2DemoAutoFix,
  REVIEWER2_DEMO_DOC_ID,
  shouldLaunchReviewer2Demo,
  summarizeReviewer2Audit,
} from "./Reviewer2DemoTour";
import { ReviewerSheet, useReportState } from "./ReviewerSheet";
import { richTooltipCoordinator, RichTooltipProvider } from "./RichTooltip";
import { isTyping, Stage } from "./Stage";
import { UpdateDialog } from "./UpdateDialog";

function formatUpgradeProposalLabel(res: DraftUpgradeResult): string {
  const drift = res.lockReport.maxDriftMm.toFixed(2);
  const lockStatus = res.lockReport.verifiedZeroDrift
    ? `${drift} mm DataCoordinateLock`
    : `${drift} mm drift warning`;
  return `Upgrade My Draft · ${res.chartjunkRemovedCount} chartjunk stripped · ${res.colorsRemappedCount} Okabe-Ito recolors · ${lockStatus}`;
}

/**
 * Run one-click "Upgrade My Draft" on the active Studio document and stage the result
 * into the V4 Ghost Visual Diff overlay (`ProposalBranch`) so the scientist can review
 * stripped chartjunk, Okabe-Ito recolors, and the 0.00 mm DataCoordinateLock badge before accepting.
 */
export function upgradeActiveDraft(opts?: DraftUpgradeOptions): DraftUpgradeResult | null {
  try {
    const doc = docStore.doc;
    const res = upgradeDraftDocument(doc, {
      preset: doc.journalPreset,
      applyOkabeIto: true,
      stripChartjunk: true,
      ...opts,
    });
    const label = formatUpgradeProposalLabel(res);
    studio.set({ view: "studio", hasActiveDoc: true });
    proposalBranchStore.setBranch({ ...res.proposal, label }, docStore.rev);
    toast(label);
    return res;
  } catch (err) {
    toast(`Upgrade My Draft failed: ${err instanceof Error ? err.message : String(err)}`, "error");
    return null;
  }
}

/**
 * Parse a raw draft SVG string (ggplot2 / matplotlib / Prism / Illustrator), open the base
 * draft in Studio, and immediately open the V4 Ghost Visual Diff overlay with DataCoordinateLock.
 */
export function upgradeDraftFromSvgString(
  svgText: string,
  filename?: string,
  opts?: DraftUpgradeOptions,
): DraftUpgradeResult | null {
  try {
    const res = upgradeDraftSvgString(svgText, filename, {
      applyOkabeIto: true,
      stripChartjunk: true,
      ...opts,
    });
    const cleanFile = filename ? filename.replace(/\.svg$/i, ".figsmith") : "Upgraded Draft.figsmith";
    openDocInNewTab(res.proposal.baseDoc, {
      fileName: cleanFile,
      saveState: "opened",
      mode: "plate",
      renderStyle: "editorial",
    });
    const label = formatUpgradeProposalLabel(res);
    proposalBranchStore.setBranch({ ...res.proposal, label }, docStore.rev);
    toast(label);
    return res;
  } catch (err) {
    toast(`Draft SVG upgrade failed: ${err instanceof Error ? err.message : String(err)}`, "error");
    return null;
  }
}

/**
 * Insert a publication-grade Okabe-Ito empirical `DataBoundPlotNode` onto the active canvas
 * and open the Data Plot Design Inspector.
 */
export function insertDataPlot(kind: DataPlotKind = "volcano"): DataBoundPlotNode {
  const doc = docStore.doc;
  const id = uniqueId(doc, "plot");
  const widthMm = Math.min(78, Math.max(46, mm3(doc.artboard.widthMm * 0.44)));
  const heightMm = Math.min(54, Math.max(36, mm3(doc.artboard.heightMm * 0.42)));
  const originX = mm3(Math.max(8, (doc.artboard.widthMm - widthMm) * 0.5));
  const originY = mm3(Math.max(8, (doc.artboard.heightMm - heightMm) * 0.5));

  const isScatter = kind === "scatter";
  const seedPayload = isScatter
    ? "x,y,group,label\n0.8,1.3,Control,\n1.6,2.2,Control,\n2.5,3.1,Control,\n3.4,3.8,Control,\n1.1,2.4,Treated,\n2.0,3.8,Treated,\n2.9,5.0,Treated,\n3.9,6.2,Treated,High responder"
    : "x,y,group,label\n-2.3,5.2,Downregulated,MYC\n-1.6,3.4,Downregulated,CCND1\n-0.4,0.8,Unchanged,\n0.2,0.5,Unchanged,\n0.5,1.1,Unchanged,\n1.8,4.1,Upregulated,CD274\n2.6,6.1,Upregulated,TP53";

  const node: DataBoundPlotNode = isScatter
    ? {
        id,
        name: "Empirical Scatter Plot",
        visible: true,
        locked: false,
        opacity: 1,
        creditIds: [],
        originMm: [originX, originY],
        rotationDeg: 0,
        scale: 1,
        type: "data_plot",
        widthMm,
        heightMm,
        plotKind: "scatter",
        title: "Response vs. Dose Biomarker",
        xLabel: "Expression (log2 TPM)",
        yLabel: "Cytotoxicity (%)",
        showIndividuals: true,
        showLegend: true,
        showTrend: true,
        series: [
          {
            id: "control",
            label: "Control",
            color: OKABE_ITO_DATA_PALETTE[0],
            shape: "circle",
            points: [
              { x: 0.8, y: 1.3 },
              { x: 1.6, y: 2.2 },
              { x: 2.5, y: 3.1 },
              { x: 3.4, y: 3.8 },
            ],
          },
          {
            id: "treated",
            label: "Treated",
            color: OKABE_ITO_DATA_PALETTE[1],
            shape: "square",
            points: [
              { x: 1.1, y: 2.4 },
              { x: 2.0, y: 3.8 },
              { x: 2.9, y: 5.0 },
              { x: 3.9, y: 6.2, label: "Responder", highlight: true },
            ],
          },
        ],
        sourceFile: "empirical-scatter.csv",
        sourceSha256: sha256HexString(seedPayload),
        fontSizePt: 7,
      }
    : {
        id,
        name: "Differential Expression Volcano",
        visible: true,
        locked: false,
        opacity: 1,
        creditIds: [],
        originMm: [originX, originY],
        rotationDeg: 0,
        scale: 1,
        type: "data_plot",
        widthMm,
        heightMm,
        plotKind: kind,
        title: "Differential Expression (Treated vs. Control)",
        xLabel: "log2 Fold Change",
        yLabel: "-log10(adj. P)",
        showIndividuals: true,
        showLegend: true,
        showTrend: false,
        series: [
          {
            id: "downregulated",
            label: "Down",
            color: OKABE_ITO_DATA_PALETTE[0],
            shape: "circle",
            points: [
              { x: -2.3, y: 5.2, label: "MYC", highlight: true },
              { x: -1.6, y: 3.4, label: "CCND1", highlight: true },
              { x: -1.3, y: 2.2 },
            ],
          },
          {
            id: "unchanged",
            label: "NS",
            color: "#94A3B8",
            shape: "circle",
            points: [
              { x: -0.6, y: 0.9 },
              { x: -0.2, y: 0.5 },
              { x: 0.3, y: 0.7 },
              { x: 0.7, y: 1.0 },
            ],
          },
          {
            id: "upregulated",
            label: "Up",
            color: OKABE_ITO_DATA_PALETTE[1],
            shape: "triangle",
            points: [
              { x: 1.4, y: 2.5 },
              { x: 1.8, y: 4.1, label: "CD274", highlight: true },
              { x: 2.6, y: 6.1, label: "TP53", highlight: true },
            ],
          },
        ],
        referenceLines: [
          { axis: "y", value: 1.3, label: "FDR 0.05", dashed: true, color: "#64748B" },
          { axis: "x", value: -1, dashed: true, color: "#94A3B8" },
          { axis: "x", value: 1, dashed: true, color: "#94A3B8" },
        ],
        sourceFile: "differential-expression.csv",
        sourceSha256: sha256HexString(seedPayload),
        fontSizePt: 7,
      };

  docStore.commit(insertEdits(doc, node), "Insert Data Plot");
  studio.set({ view: "studio", hasActiveDoc: true, selection: [node.id], inspectorTab: "design" });
  return node;
}

if (!COMMANDS.some((c) => c.id === "upgrade-draft")) {
  COMMANDS.push({
    id: "upgrade-draft",
    title: "Upgrade My Draft (Okabe-Ito + DataCoordinateLock)",
    group: "AI",
    disabled: () => (studio.get().hasActiveDoc ? null : "Open a figure first"),
    run: () => {
      upgradeActiveDraft();
    },
  });
}
if (!COMMANDS.some((c) => c.id === "insert-data-plot")) {
  COMMANDS.push({
    id: "insert-data-plot",
    title: "Insert Data-Bound Plot (Okabe-Ito)",
    group: "Insert",
    disabled: () => (studio.get().hasActiveDoc ? null : "Open a figure first"),
    run: () => {
      insertDataPlot("volcano");
    },
  });
}

function useWindowSize() {
  const [s, set] = useState({ w: window.innerWidth, h: window.innerHeight });
  useEffect(() => {
    const on = () => set({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);
  return s;
}

function ResizeSash({
  side,
  value,
  min,
  max,
  defaultWidth,
  onChange,
}: {
  side: "left" | "right";
  value: number;
  min: number;
  max: number;
  defaultWidth: number;
  onChange: (next: number) => void;
}) {
  const [dragging, setDragging] = useState(false);

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    const el = e.currentTarget;
    el.setPointerCapture(e.pointerId);
    const startX = e.clientX;
    const startW = value;
    setDragging(true);
    document.body.classList.add("resizing-col");

    const onMove = (ev: PointerEvent) => {
      const dx = ev.clientX - startX;
      const raw = side === "left" ? startW + dx : startW - dx;
      const clamped = Math.round(Math.max(min, Math.min(max, raw)));
      onChange(clamped);
    };

    const cleanup = () => {
      setDragging(false);
      document.body.classList.remove("resizing-col");
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", cleanup);
      window.removeEventListener("pointercancel", cleanup);
      try {
        el.releasePointerCapture(e.pointerId);
      } catch {
        /* ignore */
      }
    };

    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", cleanup);
    window.addEventListener("pointercancel", cleanup);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const step = e.shiftKey ? 24 : 8;
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      onChange(Math.max(min, Math.min(max, side === "left" ? value - step : value + step)));
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      onChange(Math.max(min, Math.min(max, side === "left" ? value + step : value - step)));
    } else if (e.key === "Home") {
      e.preventDefault();
      onChange(defaultWidth);
    }
  };

  return (
    <div
      role="separator"
      tabIndex={0}
      aria-orientation="vertical"
      aria-label={side === "left" ? "Resize left sidebar" : "Resize right inspector"}
      aria-valuemin={min}
      aria-valuemax={max}
      aria-valuenow={value}
      data-testid={side === "left" ? "left-resize-sash" : "right-resize-sash"}
      title="Drag to resize · Double-click to reset"
      className={`resize-sash ${side}-sash ${dragging ? "dragging" : ""}`}
      style={side === "left" ? { left: `${value - 4}px` } : undefined}
      onPointerDown={onPointerDown}
      onDoubleClick={() => onChange(defaultWidth)}
      onKeyDown={onKeyDown}
    />
  );
}

export function App() {
  const { w, h } = useWindowSize();
  const view = useStudio((s) => s.view);
  const hasActiveDoc = useStudio((s) => s.hasActiveDoc);
  const chrome = useStudio((s) => s.chrome);
  const osiMobile = isOsiMobileHost();
  const lastDrawToolRef = useRef<"pencil" | "pen" | "membrane" | "dna">("pencil");
  const activeTool = useStudio((s) => s.tool);
  useEffect(() => {
    if (activeTool === "pencil" || activeTool === "pen" || activeTool === "membrane" || activeTool === "dna") {
      lastDrawToolRef.current = activeTool;
    }
  }, [activeTool]);
  const leftCollapsed = useStudio((s) => s.leftCollapsed);
  const leftWidth = useStudio((s) => s.leftWidth);
  const browserOpen = useStudio((s) => s.browserOpen);
  const inspectorOpen = useStudio((s) => s.inspectorOpen);
  const inspectorHidden = useStudio((s) => s.inspectorHidden);
  const inspectorWidth = useStudio((s) => s.inspectorWidth);
  const aiDrawerOpen = useStudio((s) => s.aiDrawerOpen);
  const libraryOpen = useStudio((s) => s.libraryOpen);
  const plateBuilderOpen = useStudio((s) => s.plateBuilderOpen);
  const reviewerOpen = useStudio((s) => s.reviewerOpen);
  const biosuiteOpen = useStudio((s) => s.biosuiteOpen);
  const updateDialogOpen = useStudio((s) => s.updateDialogOpen);
  const motionDockOpen = useStudio((s) => s.motionDockOpen);
  const motionDockHeight = useStudio((s) => s.motionDockHeight);
  const motionExportOpen = useStudio((s) => s.motionExportOpen);
  const guidebookOpen = useStudio((s) => s.guidebookOpen);
  const guidebookChapter = useStudio((s) => s.guidebookChapter);
  const exportHubOpen = useStudio((s) => s.exportHubOpen);
  const exportHubTab = useStudio((s) => s.exportHubTab);
  const tabCount = useStudio((s) => s.tabs.length);
  const docSnap = useDoc();
  const { report, fromRust } = useReportState();
  const [detectedApps, setDetectedApps] = useState<DetectedVectorApp[]>([]);
  const [reviewer2DemoActive, setReviewer2DemoActive] = useState(() =>
    typeof window !== "undefined" && shouldLaunchReviewer2Demo(window.location.search),
  );
  const [reviewer2BeforeScore, setReviewer2BeforeScore] = useState<number | undefined>(() => {
    if (typeof window !== "undefined" && shouldLaunchReviewer2Demo(window.location.search)) {
      const a = auditReviewer2DemoDoc(
        docStore.doc.documentId === REVIEWER2_DEMO_DOC_ID ? docStore.doc : buildFlawedReviewer2DemoDoc(),
      );
      return a.effectiveScore ?? a.estimatedScore;
    }
    return undefined;
  });
  const reviewer2BootedRef = useRef(false);

  // Interactive `?demo=reviewer2` landing hook: ensures the flawed Nature 2-col figure is active
  // (studio.ts already boots directly into it with zero HomeView flash) and displays the 1-click pill.
  useEffect(() => {
    if (reviewer2BootedRef.current || typeof window === "undefined") return;
    if (!shouldLaunchReviewer2Demo(window.location.search)) return;
    reviewer2BootedRef.current = true;
    const flawed =
      docStore.doc.documentId === REVIEWER2_DEMO_DOC_ID
        ? docStore.doc
        : buildFlawedReviewer2DemoDoc();
    const initialAudit = auditReviewer2DemoDoc(flawed);
    setReviewer2BeforeScore(initialAudit.effectiveScore ?? initialAudit.estimatedScore);
    openDocInNewTab(flawed, {
      fileName: `${flawed.title}.figsmith`,
      saveState: "new",
      mode: "plate",
      renderStyle: "editorial",
      reuseIfSameDocId: true,
    });
    setReviewer2DemoActive(true);
  }, []);

  const reviewer2DemoAudit = useMemo(() => {
    if (!reviewer2DemoActive || docSnap.doc.documentId !== REVIEWER2_DEMO_DOC_ID) return null;
    if (fromRust && report.documentId === docSnap.doc.documentId && report.rev === docSnap.rev) {
      return summarizeReviewer2Audit(report);
    }
    return auditReviewer2DemoDoc(docSnap.doc, docSnap.rev);
  }, [reviewer2DemoActive, docSnap.doc, docSnap.rev, fromRust, report]);

  const handleReviewer2DemoAutoFix = () => {
    const res = commitReviewer2DemoAutoFix(docStore);
    if (res.ok) {
      toast(
        fromRust
          ? "Reviewer #2: Auto-fix applied · verifying with Rust auditor (⌘Z to undo)"
          : "Reviewer #2: Auto-fix applied · 0E 0W (⌘Z to undo)",
      );
    }
  };

  const handleReviewer2DemoReset = () => {
    const fresh = buildFlawedReviewer2DemoDoc();
    const initialAudit = auditReviewer2DemoDoc(fresh);
    setReviewer2BeforeScore(initialAudit.effectiveScore ?? initialAudit.estimatedScore);
    docStore.replace(fresh);
    studio.set({ selection: [] });
    toast("Reviewer #2 demo reset (4 flaws restored)");
  };

  useEffect(() => {
    if (!exportHubOpen) return;
    let cancelled = false;
    void detectExternalVectorApps().then((apps) => {
      if (!cancelled) setDetectedApps(apps);
    });
    return () => {
      cancelled = true;
    };
  }, [exportHubOpen]);

  const handleGuideAction = (actionId: GuideActionId) => {
    studio.set({ guidebookOpen: false });
    const ensureStudio = () => {
      if (!studio.get().hasActiveDoc || studio.get().view === "home") {
        newBlankDocument("pathway");
      } else {
        studio.set({ view: "studio", motionDockOpen: false });
      }
    };
    switch (actionId) {
      case "new-blank":
        newBlankDocument("plate");
        markOnboardingDone("start-plate");
        return;
      case "open-lnp-motion":
        markOnboardingDone("try-motion");
        void openStudioMotionFigure(
          "lnp_crispr_in_vivo_3d_motion",
          "In vivo LNP–CRISPR base editing",
          "templates/showcase_v2/lnp_crispr_in_vivo_3d_motion.figsmith",
          "pathway",
          { openMotionDock: true },
        );
        return;
      case "activate-pen":
        ensureStudio();
        studio.set({ tool: "pen" });
        return;
      case "activate-membrane":
        ensureStudio();
        studio.set({ tool: "membrane" });
        return;
      case "open-export-hub":
        ensureStudio();
        studio.set({ exportHubOpen: true, exportHubTab: "illustrator" });
        return;
      case "open-copilot":
        studio.set({ aiDrawerOpen: true });
        return;
      case "open-reviewer":
        ensureStudio();
        markOnboardingDone("run-reviewer");
        studio.set({ reviewerOpen: true, reviewerTab: "checks" });
        return;
      case "toggle-rulers":
        ensureStudio();
        studio.set({ showRulers: true });
        return;
      case "import-file":
        void A.openDocument();
        return;
    }
  };

  const layout = computeLayout(w, h, {
    macTauri,
    noticeHeights: tabCount >= 2 ? [32] : [],
    leftCollapsed,
    inspectorHidden: inspectorHidden && !aiDrawerOpen,
    leftWidth,
    inspectorWidth,
    motionDockOpen,
    motionDockHeight,
  });

  useEffect(() => {
    if (!motionDockOpen || !layout.motionDock.open) {
      playbackStore.pause();
    }
  }, [motionDockOpen, layout.motionDock.open]);

  const shellRef = useRef<HTMLDivElement>(null);
  const inspectorBodyRef = useRef<HTMLDivElement | null>(null);
  const savedScrollTop = useRef(0);

  useLayoutEffect(() => {
    const el = inspectorBodyRef.current;
    if (!el) return;
    if (aiDrawerOpen) savedScrollTop.current = el.scrollTop;
    else el.scrollTop = savedScrollTop.current;
  }, [aiDrawerOpen]);

  useEffect(() => {
    const el = shellRef.current as (HTMLDivElement & { inert?: boolean }) | null;
    if (!el) return;
    const isModal =
      libraryOpen ||
      plateBuilderOpen ||
      reviewerOpen ||
      biosuiteOpen ||
      updateDialogOpen ||
      motionExportOpen ||
      guidebookOpen ||
      exportHubOpen;
    el.inert = isModal;
    if (isModal) {
      el.setAttribute("aria-hidden", "true");
      richTooltipCoordinator.closeNow();
    } else {
      el.removeAttribute("aria-hidden");
    }
  }, [libraryOpen, plateBuilderOpen, reviewerOpen, biosuiteOpen, updateDialogOpen, motionExportOpen, guidebookOpen, exportHubOpen]);

  useEffect(() => {
    initOsiMobileDocument("figsmith");
    document.documentElement.dataset.chrome = chrome;
    document.documentElement.dataset.macTauri = String(macTauri);
  }, [chrome]);

  // R-18 Air-Gap boot synchronization (R13-FATAL-1): read authoritative Desktop policy & floor
  // without ever silently clobbering a persisted or locally-saved stricter tier back to open_local_default.
  useEffect(() => {
    const tierRank = (t: PrivacyTier): number =>
      t === "airgapped_local_only" ? 2 : t === "metrics_only_redaction" ? 1 : 0;
    let cancelled = false;
    void (async () => {
      const status = await getNativePrivacyPolicyStatus();
      if (cancelled) return;
      const localSaved = studio.get().privacyTier;
      if (status) {
        if (status.persisted || tierRank(status.tier) >= tierRank(localSaved)) {
          if (status.tier !== localSaved) studio.set({ privacyTier: status.tier });
        } else {
          // Rust started unpersisted at a weaker default than local preference: promote Rust to localSaved.
          try {
            const promoted = await setNativePrivacyTier(localSaved);
            if (!cancelled && promoted && promoted !== localSaved) {
              studio.set({ privacyTier: promoted });
            }
          } catch {
            // Keep stricter local tier on failure
          }
        }
        return;
      }
      const fallbackTier = await getNativePrivacyTier();
      if (!cancelled && fallbackTier && tierRank(fallbackTier) >= tierRank(localSaved)) {
        if (fallbackTier !== localSaved) studio.set({ privacyTier: fallbackTier });
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  // Open Science Infra iOS/iPadOS host lifecycle hooks:
  // - osi:memory-warning -> flush figasset:// cache + JS asset cache + preview buffers
  // - osi:handoff-received -> import inter-studio plot/image/structure onto active plate
  // - osi:open-file -> open vault file routed into FigSmith
  // - osi:pencil-double-tap -> toggle active drawing tool <-> select with haptic tick
  useEffect(() => {
    if (!osiMobile) return;
    const unlistenMem = listenOsiEvent<{ level?: string }>("osi:memory-warning", () => {
      void flushNativeAssetCache();
      const activeShas = new Set<string>();
      for (const src of Object.values(docStore.doc.provenance)) {
        for (const h of src.history) {
          if (h.media?.sha256) activeShas.add(h.media.sha256);
        }
      }
      assets.clearMemoryCache(activeShas);
      docStore.preview(null);
      const fig = (window as unknown as { __figsmith?: { renderer?: { cache?: { invalidate?: () => void } } } }).__figsmith;
      fig?.renderer?.cache?.invalidate?.();
    });
    const unlistenHandoff = listenOsiEvent<{ handoffId?: string }>("osi:handoff-received", (payload) => {
      if (payload?.handoffId) {
        void A.consumeIncomingOsiHandoff(payload.handoffId);
      }
    });
    const unlistenOpenFile = listenOsiEvent<{ path?: string; targetStudio?: string | null }>(
      "osi:open-file",
      (payload) => {
        if (!payload?.path) return;
        if (payload.targetStudio && payload.targetStudio !== "figsmith") return;
        void A.openOsiVaultFile(payload.path);
      },
    );
    const unlistenPencilTap = listenOsiEvent("osi:pencil-double-tap", () => {
      const cur = studio.get().tool;
      const next = cur === "select" ? lastDrawToolRef.current : "select";
      studio.set({ tool: next });
      void osiPlatform.triggerHaptic("selection");
    });

    const host = getOsiHost();
    if (host?.pendingHandoffId) {
      void A.consumeIncomingOsiHandoff(host.pendingHandoffId);
    } else if (host?.pendingOpenFile) {
      void A.openOsiVaultFile(host.pendingOpenFile);
    }

    return () => {
      unlistenMem();
      unlistenHandoff();
      unlistenOpenFile();
      unlistenPencilTap();
    };
  }, [osiMobile]);

  // Desktop-only: listen to native menu commands & signed updater download progress,
  // and run a quiet once-per-24h update check (hard-blocked in Rust under Air-Gapped mode).
  useEffect(() => {
    if (!env.isTauri || osiMobile) return;
    const unlistenMenu = listenTauriEvent<string>("figsmith:menu-action", (actionId) => {
      if (actionId === "app.check_updates") {
        void runUpdateCheck({ openDialog: true });
      } else if (actionId === "file.new") {
        newBlankDocument("pathway");
      } else if (actionId === "file.open") {
        void A.openDocument();
      } else if (actionId === "file.save") {
        void A.saveDocument(false);
      } else if (actionId === "file.save_as") {
        void A.saveDocument(true);
      } else if (actionId === "view.chrome_toggle") {
        studio.set({ chrome: studio.get().chrome === "dark" ? "light" : "dark" });
      }
    });
    const unlistenProgress = listenTauriEvent<UpdateProgressPayload>("figsmith:update-progress", (payload) => {
      studio.set({ updateProgress: payload });
    });
    const unlistenMcpDoc = listenTauriEvent<McpDocSyncEvent>("figsmith:mcp-doc-sync", (ev) => {
      applyMcpDocSync(ev);
    });
    let startupTimer: number | undefined;
    try {
      const autoCheck = window.localStorage.getItem("figsmith:auto-check-updates:v1") !== "false";
      const lastRaw = window.localStorage.getItem("figsmith:last-update-check-at:v1");
      const lastMs = lastRaw ? Number(lastRaw) : 0;
      const due = !Number.isFinite(lastMs) || Date.now() - lastMs >= 24 * 60 * 60 * 1000;
      if (autoCheck && due) {
        startupTimer = window.setTimeout(() => {
          try {
            window.localStorage.setItem("figsmith:last-update-check-at:v1", String(Date.now()));
          } catch {
            /* ignore storage limits */
          }
          void runUpdateCheck({ silent: true });
        }, 3500);
      }
    } catch {
      /* ignore storage errors */
    }
    return () => {
      if (startupTimer !== undefined) window.clearTimeout(startupTimer);
      unlistenMenu();
      unlistenProgress();
      unlistenMcpDoc();
    };
  }, []);

  // Keep the Desktop MCP Harness synchronized with the active Studio canvas so both
  // In-App Copilot and external CLI agents see the user's latest edits immediately.
  useEffect(() => {
    if (!env.isTauri || osiMobile || !studio.get().hasActiveDoc || shouldSuppressUiMcpEcho()) return;
    const timer = window.setTimeout(() => {
      if (shouldSuppressUiMcpEcho()) return;
      try {
        void syncNativeActiveDocument(encodeCanonical(docSnap.doc), docSnap.rev);
      } catch {
        /* ignore serialization errors */
      }
    }, 250);
    return () => window.clearTimeout(timer);
  }, [docSnap.rev, docSnap.doc]);

  useEffect(() => {
    const nodes = Object.values(docSnap.doc.nodes);
    const hasLinkedPanelNode = nodes.some((n) => n.type === "linked_panel");
    const hasRasterNode = Object.values(docSnap.doc.provenance).some((s) =>
      s.history.some((h) => h.media.mime === "image/png"),
    );
    // Include empirical V4 scientific nodes (data_plot, parametric_protein) & bound microplates (R13-FATAL-2)
    const hasUserTextOrBoundValues = nodes.some(
      (n) =>
        n.type === "text" ||
        n.type === "data_plot" ||
        n.type === "parametric_protein" ||
        (n.type === "microplate" && (Boolean(n.sourceId) || n.wells.some((w) => w.status === "ok"))),
    );
    void updateNativeDocumentSensitivity({
      hasRasterNode,
      hasLinkedPanelNode,
      hasUnknownMedia: false,
      hasUserTextOrBoundValues,
    });
  }, [docSnap.rev, docSnap.doc]);

  // Global keymap
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.isComposing || e.defaultPrevented) return;
      const st = studio.get();
      if (
        st.paletteOpen ||
        st.editingText ||
        st.libraryOpen ||
        st.plateBuilderOpen ||
        st.reviewerOpen ||
        st.biosuiteOpen ||
        st.updateDialogOpen ||
        st.motionExportOpen ||
        st.guidebookOpen ||
        st.exportHubOpen ||
        st.shortcutsOpen
      )
        return;
      if (document.querySelector('[data-modal-open], [data-picker-open="true"]')) return;
      const typing = isTyping(e);
      if (e.key === "Escape") {
        if (typing) return;
        if (st.isolatedGroupId !== null) {
          A.exitIsolationMode();
          return;
        }
        if (st.aiDrawerOpen) {
          studio.set({ aiDrawerOpen: false });
          requestAnimationFrame(() => document.getElementById("personal-ai-trigger")?.focus());
          return;
        }
        if (st.shortcutsOpen) return studio.set({ shortcutsOpen: false });
        if (st.browserOpen && layout.left.mode !== "browser") return studio.set({ browserOpen: false });
        studio.set({ selection: [], tool: "select", altDistances: [] });
        docStore.preview(null);
        return;
      }
      if (!typing && e.key === "?") {
        e.preventDefault();
        studio.set({ guidebookOpen: !st.guidebookOpen, guidebookChapter: null });
        return;
      }
      // Motion Studio timeline shortcuts when MotionDock is open and user is not typing
      if (!typing && st.view === "studio" && st.motionDockOpen && !e.metaKey && !e.ctrlKey && !e.altKey) {
        const motion = docStore.doc.motion;
        const hasMotionContent = Boolean(motion && (motion.beats.length > 0 || motion.tracks.length > 0));
        if (e.code === "Space" || e.key === " ") {
          e.preventDefault();
          if (hasMotionContent) playbackStore.togglePlay();
          return;
        }
        if (e.key === "Home" || (e.shiftKey && e.key === "0")) {
          e.preventDefault();
          playbackStore.stop();
          return;
        }
        if (e.key === "," && !e.shiftKey) {
          e.preventDefault();
          playbackStore.pause();
          playbackStore.stepFrame(-1);
          return;
        }
        if (e.key === "." && !e.shiftKey) {
          e.preventDefault();
          playbackStore.pause();
          playbackStore.stepFrame(1);
          return;
        }
        if ((e.key === "[" || e.key === "]") && !e.shiftKey && motion && motion.beats.length > 0) {
          e.preventDefault();
          const curT = playbackStore.getState().tSec;
          const starts = motion.beats.map((b) => b.startS).sort((a, b) => a - b);
          if (e.key === "[") {
            const prev = [...starts].reverse().find((s) => s < curT - 0.05) ?? starts[0];
            playbackStore.pause();
            playbackStore.seek(prev);
          } else {
            const next = starts.find((s) => s > curT + 0.05) ?? starts[starts.length - 1];
            playbackStore.pause();
            playbackStore.seek(next);
          }
          return;
        }
        if (e.key === "Backspace" || e.key === "Delete") {
          const inMotionDock = Boolean((e.target as HTMLElement | null)?.closest('[data-testid="motion-dock"]'));
          if (inMotionDock) {
            e.preventDefault();
            if (!motion) return;
            const refocusDock = () => {
              document.querySelector<HTMLElement>('[data-testid="motion-dock"]')?.focus({ preventScroll: true });
            };
            if (st.motionSelectedBeatId) {
              const delId = st.motionSelectedBeatId;
              const remaining = motion.beats.filter((b) => b.id !== delId);
              const cleanedTracks = motion.tracks
                .map((tr) => ({
                  ...tr,
                  actions: tr.actions.filter((a) => !(a.kind === "caption_type" && a.beatId === delId)),
                }))
                .filter((tr) => tr.actions.length > 0);
              const maxEnd = Math.max(
                1.0,
                ...remaining.map((b) => b.endS),
                ...cleanedTracks.flatMap((tr) => tr.actions.map((a) => a.startS + a.durationS)),
              );
              const nextDur =
                remaining.length > 0 || cleanedTracks.length > 0
                  ? Math.min(motion.durationS, Math.round(maxEnd * 1_000_000) / 1_000_000)
                  : motion.durationS;
              docStore.commit(
                [{ op: "motion", motion: { ...motion, durationS: nextDur, beats: remaining, tracks: cleanedTracks } }],
                "Delete beat",
              );
              studio.set({ motionSelectedBeatId: remaining[remaining.length - 1]?.id ?? null });
              refocusDock();
              return;
            }
            if (st.motionSelectedTrackNodeId) {
              const delNodeId = st.motionSelectedTrackNodeId;
              const nextTracks = motion.tracks.filter((tr) => tr.nodeId !== delNodeId);
              docStore.commit([{ op: "motion", motion: { ...motion, tracks: nextTracks } }], "Remove animation track");
              studio.set({
                motionSelectedTrackNodeId: null,
                selection: st.selection.filter((id) => id !== delNodeId),
              });
              refocusDock();
              return;
            }
            return;
          }
        }
      }
      // Multi-document tab shortcuts: ⌘T (new tab), ⌘⇧T (reopen closed), ⌘W (close tab), ⌘⇧]/[ (cycle)
      const mod = e.metaKey || e.ctrlKey;
      if (mod && !e.altKey) {
        const k = e.key.toLowerCase();
        if (k === "t" && e.shiftKey) {
          e.preventDefault();
          reopenClosedTab();
          return;
        }
        if (k === "t" && !e.shiftKey) {
          e.preventDefault();
          newBlankDocument("pathway");
          return;
        }
        if (k === "w" && !e.shiftKey && st.activeTabId && st.view === "studio") {
          e.preventDefault();
          closeTab(st.activeTabId);
          return;
        }
        if (
          e.shiftKey &&
          (e.key === "]" || e.key === "}") &&
          st.tabs.length >= 2 &&
          (st.view === "home" || st.selection.length === 0)
        ) {
          e.preventDefault();
          cycleTab(1);
          return;
        }
        if (
          e.shiftKey &&
          (e.key === "[" || e.key === "{") &&
          st.tabs.length >= 2 &&
          (st.view === "home" || st.selection.length === 0)
        ) {
          e.preventDefault();
          cycleTab(-1);
          return;
        }
      }
      for (const c of COMMANDS) {
        if (!c.keys) continue;
        const bare = !c.keys.includes("Mod");
        if (bare && (typing || st.view === "home")) continue;
        if (!bare && typing && !["palette", "save", "undo", "redo", "personal-ai"].includes(c.id)) continue;
        if (matches(e, c.keys)) {
          e.preventDefault();
          if (!c.disabled?.()) c.run();
          return;
        }
      }
      if (!typing && st.view === "studio" && e.key.startsWith("Arrow") && st.selection.length) {
        e.preventDefault();
        const step = e.shiftKey ? 1 : e.altKey ? 0.01 : 0.1;
        const dx = e.key === "ArrowLeft" ? -step : e.key === "ArrowRight" ? step : 0;
        const dy = e.key === "ArrowUp" ? -step : e.key === "ArrowDown" ? step : 0;
        A.nudge(mm3(dx), mm3(dy));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [layout.left.mode]);

  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => {
      if (docStore.dirty) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, []);

  const rightWidth = layout.inspector.mode === "dock" ? layout.inspector.width : 0;
  const benchCols = `minmax(0, 1fr) ${rightWidth}px`;
  const floatingLibraryInset = layout.left.mode === "rail" && browserOpen ? 268 : 0;
  const topRowExpr = osiMobile ? "calc(44px + env(safe-area-inset-top, 0px))" : `${layout.rows.header}px`;
  const bottomRowExpr = osiMobile ? "calc(28px + env(safe-area-inset-bottom, 0px))" : `${layout.rows.footer}px`;

  return (
    <RichTooltipProvider
      onOpenGuide={(chapter) => studio.set({ guidebookOpen: true, guidebookChapter: chapter })}
    >
      <div
        ref={shellRef}
        className={`studio ${chrome === "light" ? "light" : ""} ${osiMobile ? "osi-mobile-studio" : ""}`}
        data-chrome={chrome}
        data-tier={layout.tier}
        data-view={view}
        style={
          {
            "--top": topRowExpr,
            "--ribbon": `${layout.rows.ribbon}px`,
            "--bottom": bottomRowExpr,
            "--left": `${layout.left.width}px`,
            "--right": `${rightWidth}px`,
            "--motion-dock": `${view === "studio" && layout.motionDock.open ? layout.motionDock.height : 0}px`,
            gridTemplateRows: `${topRowExpr} minmax(0, 1fr) ${bottomRowExpr}`,
            gridTemplateColumns: "minmax(0, 1fr)",
          } as React.CSSProperties
        }
      >
        {osiMobile ? (
          <header className="osi-mobile-header" data-testid="osi-mobile-header">
            <div className="osi-mobile-header-left">
              <button
                type="button"
                className="osi-hub-btn"
                aria-label="Return to Open Science Infra Hub"
                data-testid="osi-return-hub-btn"
                onClick={() => {
                  void osiPlatform.triggerHaptic("light");
                  getOsiHost()?.returnToHub();
                }}
              >
                <ChevronLeft size={16} />
                <span>Hub</span>
              </button>
              <button
                type="button"
                className="icon osi-mobile-menu-btn"
                aria-label="Toggle library drawer"
                onClick={() => {
                  if (layout.left.mode === "browser") studio.set({ leftCollapsed: !leftCollapsed });
                  else studio.set({ browserOpen: !browserOpen });
                }}
              >
                <Menu size={16} />
              </button>
            </div>

            <div className="osi-mobile-header-title">
              <span className="osi-accent-dot" aria-hidden="true" />
              <strong>FigSmith</strong>
              {hasActiveDoc && docSnap.doc.title && (
                <span className="osi-mobile-doc-subtitle truncate">{docSnap.doc.title}</span>
              )}
            </div>

            <div className="osi-mobile-header-right">
              <button
                type="button"
                className={`osi-mobile-action-btn ${reviewerOpen ? "active" : ""}`}
                disabled={!(view === "studio" || hasActiveDoc)}
                aria-label="Reviewer #2"
                data-testid="osi-mobile-reviewer-btn"
                onClick={() => {
                  void osiPlatform.triggerHaptic("light");
                  markOnboardingDone("run-reviewer");
                  studio.set({ reviewerOpen: !reviewerOpen, reviewerTab: "checks" });
                }}
              >
                <ShieldCheck size={15} />
                <span>Review #2</span>
              </button>
              <button
                type="button"
                className="osi-mobile-action-btn primary"
                aria-label="Share or export figure"
                data-testid="osi-mobile-share-btn"
                onClick={() => {
                  void osiPlatform.triggerHaptic("light");
                  if (hasActiveDoc) studio.set({ exportHubOpen: true, exportHubTab: "journal" });
                  else void A.shareActiveDocumentMobile();
                }}
              >
                <Share2 size={15} />
                <span>Share</span>
              </button>
            </div>
          </header>
        ) : (
          <Header layout={layout} />
        )}

        {view === "home" ? (
          <div
            className="workspace-grid"
            style={{ gridTemplateColumns: `${layout.left.width > 0 ? layout.left.width : 0}px minmax(0, 1fr)` }}
            data-testid="home-workspace"
          >
            {layout.left.width > 0 ? <HomeNav compact={layout.left.mode === "rail"} /> : <div />}
            {layout.left.mode === "browser" && (
              <ResizeSash
                side="left"
                value={layout.left.width}
                min={LEFT_MIN_W}
                max={LEFT_MAX_W}
                defaultWidth={LEFT_W}
                onChange={(next) => studio.set({ leftWidth: next })}
              />
            )}
            <div className="home-stage-wrap">
              <HomeView />
              <PersonalAiDrawer mode="sheet" />
            </div>
          </div>
        ) : (
          <div
            className="workspace-grid"
            style={{ gridTemplateColumns: `${layout.left.width}px minmax(0, 1fr)` }}
            data-testid="studio-workspace"
          >
            {layout.left.mode === "browser" ? (
              <LeftDock />
            ) : layout.left.mode === "rail" ? (
              <Rail />
            ) : (
              <div />
            )}
            {layout.left.mode === "browser" && (
              <ResizeSash
                side="left"
                value={layout.left.width}
                min={LEFT_MIN_W}
                max={LEFT_MAX_W}
                defaultWidth={LEFT_W}
                onChange={(next) => studio.set({ leftWidth: next })}
              />
            )}

            <div
              className="bench"
              style={{
                gridTemplateColumns: benchCols,
                gridTemplateRows:
                  tabCount >= 2
                    ? `32px ${layout.rows.ribbon}px minmax(0, 1fr)`
                    : `${layout.rows.ribbon}px minmax(0, 1fr)`,
              }}
              data-testid="studio-bench"
            >
              {tabCount >= 2 && <DocumentTabBar />}
              <CanvasRibbon layout={layout} />

              <div className="stage-column">
                <Stage floatingLibraryInset={floatingLibraryInset} />
                {motionDockOpen && layout.motionDock.open && <MotionDock height={layout.motionDock.height} />}
              </div>

              {layout.inspector.mode === "dock" ? (
                <div className={rightWidth > 0 ? "right-track" : undefined}>
                  {rightWidth > 0 && (
                    <>
                      <ResizeSash
                        side="right"
                        value={rightWidth}
                        min={INSPECTOR_MIN_W}
                        max={INSPECTOR_MAX_W}
                        defaultWidth={INSPECTOR_W}
                        onChange={(next) => studio.set({ inspectorWidth: next })}
                      />
                      <div
                        style={{
                          display: aiDrawerOpen ? "none" : "flex",
                          flexDirection: "column",
                          height: "100%",
                          minHeight: 0,
                        }}
                      >
                        <Inspector bodyRef={inspectorBodyRef} />
                      </div>
                    </>
                  )}
                  <PersonalAiDrawer mode="dock" />
                </div>
              ) : (
                <div />
              )}

              {/* Floating library drawer when collapsed to rail or narrow */}
              {layout.left.mode !== "browser" && browserOpen && (
                <div
                  className="floating-browser"
                  style={{
                    left: 8,
                    top: tabCount >= 2 ? "calc(32px + var(--ribbon) + 8px)" : undefined,
                    width: layout.floatingBrowserWidth,
                  }}
                >
                  <LeftDock floating />
                </div>
              )}

              {/* Dismissible drawer sheet below 1000 px */}
              {layout.inspector.mode === "sheet" && <PersonalAiDrawer mode="sheet" />}
              {layout.inspector.mode === "sheet" && !aiDrawerOpen && inspectorOpen && (
                <div className="center-sheet" role="dialog" aria-label="Inspector">
                  <div className="ai-header">
                    <strong className="grow">Inspector</strong>
                    <button
                      type="button"
                      className="icon sm"
                      aria-label="Close inspector"
                      onClick={() => studio.set({ inspectorOpen: false })}
                    >
                      <X size={14} />
                    </button>
                  </div>
                  <div style={{ flex: 1, minHeight: 0 }}>
                    <Inspector bodyRef={inspectorBodyRef} />
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        <Footer />

        <CommandPalette />
        <ShortcutsSheet />
      </div>

      {/* Top-level modals, sheets & non-inert Toast mounted outside inert .studio shell */}
      {reviewer2DemoActive && reviewer2DemoAudit && view === "studio" && (
        <Reviewer2DemoBanner
          audit={reviewer2DemoAudit}
          beforeScore={reviewer2BeforeScore}
          onAutoFix={handleReviewer2DemoAutoFix}
          onReset={handleReviewer2DemoReset}
          onDismiss={() => setReviewer2DemoActive(false)}
          onInspectFindings={() => {
            markOnboardingDone("run-reviewer");
            studio.set({ reviewerOpen: true, reviewerTab: "checks" });
          }}
        />
      )}
      <Toast
        bottomOffset={view === "studio" && layout.motionDock.open ? layout.motionDock.height : 0}
        rightOffset={view === "studio" ? rightWidth : 0}
      />
      <ReviewerSheet />
      <BioSuiteSheet />
      <LibraryDialog />
      <PlateBuilderDialog />
      <UpdateDialog />
      <MotionExportDialog />
      <ExportHubDialog
        open={exportHubOpen}
        onClose={() => studio.set({ exportHubOpen: false })}
        doc={docSnap.doc}
        report={report}
        isDesktop={env.isTauri && !osiMobile}
        detectedApps={detectedApps}
        initialTab={exportHubTab}
        onExport={(req) => A.runExportRequest(req)}
        onCopyIllustrator={() => A.copyForIllustratorAction()}
        onOpenExternal={(app) => A.openInExternalVectorApp(app)}
        onOpenMotionExport={() => {
          playbackStore.pause();
          studio.set({ exportHubOpen: false, view: "studio", motionDockOpen: true, motionExportOpen: true });
        }}
        onOpenReviewer={() => {
          markOnboardingDone("run-reviewer");
          studio.set({ exportHubOpen: false, reviewerOpen: true, reviewerTab: "checks" });
        }}
      />
      <GuidebookModal
        open={guidebookOpen}
        initialChapter={(guidebookChapter as GuidebookTab | null) ?? undefined}
        onClose={() => studio.set({ guidebookOpen: false })}
        onAction={handleGuideAction}
      />
    </RichTooltipProvider>
  );
}
