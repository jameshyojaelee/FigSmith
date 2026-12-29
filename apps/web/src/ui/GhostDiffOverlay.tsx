// Shadow ProposalBranch Ghost Visual Diff Overlay & Before/After Swipe Curtain (Track B1).
// Draws green added halos, red dashed removed ghosts, displacement arrows, a draggable
// Before/After swipe curtain, and dependency-closed per-hunk Accept/Reject controls committing
// in 1 atomic Undo step via `docStore.commit`.
import { Check, ChevronDown, ChevronRight, Columns2, GitCompare, Undo2, X } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  acceptShadowProposal,
  discardShadowProposal,
  syncNativeActiveDocument,
} from "../bridge/platform";
import { creditFor } from "../catalog/catalog";
import { encodeCanonical } from "../scene/canonical";
import type { FigSmithDocV1, Point } from "../scene/types";
import {
  buildGhostOverlayItems,
  commitProposalBranch,
  createProposalBranch,
  toggleBranchHunk,
  type ApplyHunksResult,
  type GhostHunk,
  type GhostOverlayItem,
  type PropertyDiff,
  type ProposalBranch,
} from "../state/ghostDiff";
import { docStore, toast } from "../state/studio";

export type ProposalBranchUiState = {
  branch: ProposalBranch | null;
  baseRev: number | null;
  shadowProposalId: string | null;
  curtainPct: number;
  showCurtain: boolean;
};

let branchState: ProposalBranchUiState = {
  branch: null,
  baseRev: null,
  shadowProposalId: null,
  curtainPct: 50,
  showCurtain: true,
};

const branchListeners = new Set<() => void>();
function notifyBranch() {
  branchListeners.forEach((fn) => fn());
}

// Auto-clear any open proposal branch when the user switches documents/tabs
let lastTrackedGhostDocId = docStore.doc.documentId;
docStore.subscribe(() => {
  const curDocId = docStore.doc.documentId;
  if (curDocId !== lastTrackedGhostDocId) {
    lastTrackedGhostDocId = curDocId;
    if (branchState.branch && branchState.branch.baseDoc.documentId !== curDocId) {
      const staleShadowId = branchState.shadowProposalId;
      docStore.preview(null);
      branchState = { ...branchState, branch: null, baseRev: null, shadowProposalId: null };
      if (staleShadowId) void discardShadowProposal(staleShadowId);
      notifyBranch();
    }
  }
});

export const proposalBranchStore = {
  get: (): ProposalBranchUiState => branchState,
  subscribe(fn: () => void): () => void {
    branchListeners.add(fn);
    return () => branchListeners.delete(fn);
  },
  openProposal(
    baseDoc: FigSmithDocV1,
    proposedDoc: FigSmithDocV1,
    meta: { id?: string; label?: string; baseRev?: number; shadowProposalId?: string | null } = {},
  ): ProposalBranch {
    const prevShadowId = branchState.shadowProposalId;
    if (prevShadowId && prevShadowId !== meta.shadowProposalId) {
      void discardShadowProposal(prevShadowId);
    }
    const branch = createProposalBranch(baseDoc, proposedDoc, meta);
    const baseRev =
      meta.baseRev !== undefined
        ? meta.baseRev
        : docStore.doc.documentId === baseDoc.documentId
          ? docStore.rev
          : null;
    branchState = {
      branch,
      baseRev,
      shadowProposalId: meta.shadowProposalId ?? null,
      curtainPct: 50,
      showCurtain: true,
    };
    notifyBranch();
    return branch;
  },
  setBranch(branch: ProposalBranch | null, baseRev?: number | null, shadowProposalId?: string | null): void {
    branchState = {
      ...branchState,
      branch,
      baseRev:
        branch === null
          ? null
          : baseRev !== undefined
            ? baseRev
            : docStore.doc.documentId === branch.baseDoc.documentId
              ? docStore.rev
              : null,
      shadowProposalId: branch === null ? null : shadowProposalId !== undefined ? shadowProposalId : branchState.shadowProposalId,
    };
    notifyBranch();
  },
  toggleHunk(hunkId: string, accept: boolean): ProposalBranch | null {
    if (!branchState.branch) return null;
    const next = toggleBranchHunk(branchState.branch, hunkId, accept);
    branchState = { ...branchState, branch: next };
    notifyBranch();
    return next;
  },
  acceptAll(): ProposalBranch | null {
    if (!branchState.branch) return null;
    const next = createProposalBranch(branchState.branch.baseDoc, branchState.branch.proposedDoc, {
      id: branchState.branch.id,
      label: branchState.branch.label,
    });
    branchState = { ...branchState, branch: next };
    notifyBranch();
    return next;
  },
  rejectAll(): ProposalBranch | null {
    if (!branchState.branch) return null;
    let cur = branchState.branch;
    for (const h of cur.report.hunks) {
      cur = toggleBranchHunk(cur, h.id, false);
    }
    branchState = { ...branchState, branch: cur };
    notifyBranch();
    return cur;
  },
  setCurtainPct(pct: number): void {
    const clamped = Math.max(0, Math.min(100, Number.isFinite(pct) ? pct : 50));
    branchState = { ...branchState, curtainPct: clamped };
    notifyBranch();
  },
  setShowCurtain(showCurtain: boolean): void {
    branchState = { ...branchState, showCurtain };
    notifyBranch();
  },
  commitActiveBranch(): ApplyHunksResult | null {
    const active = branchState.branch;
    if (!active) return null;
    const shadowProposalId = branchState.shadowProposalId;
    if (docStore.doc.documentId !== active.baseDoc.documentId) {
      toast(
        "Ghost Diff belongs to another document — switched tabs before committing. Proposal was not applied.",
        "error",
      );
      return null;
    }
    if (branchState.baseRev !== null && docStore.rev !== branchState.baseRev) {
      toast(
        `Canvas changed since this Ghost Diff was created (rev ${branchState.baseRev} → ${docStore.rev}). Discard and re-run to avoid clobbering newer edits.`,
        "error",
      );
      return null;
    }
    const result = commitProposalBranch(active, { resolveCredit: creditFor });
    if (result.appliedCount > 0) {
      const label = `Accept ${result.appliedCount} Copilot diff ${result.appliedCount === 1 ? "hunk" : "hunks"}`;
      const hasCreditOverride = active.acceptedHunkIds.some((id) => id.startsWith("modify-credits:"));
      // Prefer atomic editBatch commit when editBatch captures the full diff; fall back cleanly to commitReplace
      const committed =
        result.editBatch.length > 0 && !hasCreditOverride
          ? docStore.commit(result.editBatch, label, branchState.baseRev ?? docStore.rev)
          : docStore.commitReplace(result.doc, label);
      if (!committed.ok) {
        const fallback = docStore.commitReplace(result.doc, label);
        if (!fallback.ok) {
          toast(`Could not apply Ghost Diff: ${fallback.error}`, "error");
          return null;
        }
      }
      try {
        void syncNativeActiveDocument(encodeCanonical(docStore.doc), docStore.rev);
      } catch {
        /* ignore sync errors */
      }
      if (shadowProposalId) void acceptShadowProposal(shadowProposalId);
      toast(
        `Applied ${result.appliedCount} ${result.appliedCount === 1 ? "hunk" : "hunks"} in 1 atomic Undo step.`,
      );
    } else {
      if (shadowProposalId) void discardShadowProposal(shadowProposalId);
      toast("No diff hunks selected — canvas unchanged.");
    }
    docStore.preview(null);
    branchState = { ...branchState, branch: null, baseRev: null, shadowProposalId: null };
    notifyBranch();
    return result;
  },
  discardBranch(): void {
    docStore.preview(null);
    const shadowProposalId = branchState.shadowProposalId;
    if (shadowProposalId) {
      void discardShadowProposal(shadowProposalId);
    }
    if (!branchState.branch && !shadowProposalId) return;
    branchState = { ...branchState, branch: null, baseRev: null, shadowProposalId: null };
    notifyBranch();
  },
};

export function useProposalBranch(): ProposalBranchUiState {
  return useSyncExternalStore(
    proposalBranchStore.subscribe,
    proposalBranchStore.get,
    proposalBranchStore.get,
  );
}

/** Pure helper returning overlay items + counts for a ProposalBranch (used by SVG layer & tests). */
export function summarizeGhostDiffOverlay(branch: ProposalBranch): {
  items: GhostOverlayItem[];
  acceptedCount: number;
  totalCount: number;
  addedCount: number;
  removedCount: number;
  modifiedCount: number;
  otherCount: number;
} {
  const items = buildGhostOverlayItems(
    branch.baseDoc,
    branch.proposedDoc,
    branch.report,
    branch.acceptedHunkIds,
  );
  const nodeTotal =
    branch.report.summary.addedNodes +
    branch.report.summary.removedNodes +
    branch.report.summary.modifiedNodes;
  return {
    items,
    acceptedCount: branch.acceptedHunkIds.length,
    totalCount: branch.report.hunks.length,
    addedCount: branch.report.summary.addedNodes,
    removedCount: branch.report.summary.removedNodes,
    modifiedCount: branch.report.summary.modifiedNodes,
    otherCount: Math.max(0, branch.report.hunks.length - nodeTotal),
  };
}

function getHunkPropertyDiffs(hunk: GhostHunk): PropertyDiff[] {
  if ("propertyDiffs" in hunk && Array.isArray(hunk.propertyDiffs)) {
    return hunk.propertyDiffs;
  }
  return [];
}

function formatDiffVal(v: unknown): string {
  if (v === undefined) return "∅";
  if (v === null) return "null";
  if (typeof v === "string") return v.length > 28 ? `"${v.slice(0, 25)}…"` : `"${v}"`;
  if (typeof v === "number" || typeof v === "boolean") return String(v);
  try {
    const s = JSON.stringify(v);
    return s.length > 34 ? `${s.slice(0, 31)}…` : s;
  } catch {
    return String(v);
  }
}

/** SVG overlay layer mounted inside Stage's `<svg>` for ghost halos, dashed removals, arrows & curtain clip. */
export function GhostDiffSvgLayer({
  branch,
  toScreen,
  cssW,
  cssH,
  curtainPct,
  showCurtain,
  onCurtainChange,
}: {
  branch: ProposalBranch;
  toScreen: (p: Point) => [number, number];
  cssW: number;
  cssH: number;
  curtainPct: number;
  showCurtain: boolean;
  onCurtainChange?: (pct: number) => void;
}) {
  const { items } = summarizeGhostDiffOverlay(branch);
  const splitX = (Math.max(0, Math.min(100, curtainPct)) / 100) * Math.max(1, cssW);
  const beforeClipId = `fs-ghost-before-${branch.id.replace(/[^A-Za-z0-9_-]/g, "_")}`;
  const afterClipId = `fs-ghost-after-${branch.id.replace(/[^A-Za-z0-9_-]/g, "_")}`;
  const draggingCurtainRef = useRef(false);

  const updateCurtainFromEvent = (e: React.PointerEvent<SVGGElement>) => {
    const svg = e.currentTarget.ownerSVGElement;
    if (!svg) return;
    const rect = svg.getBoundingClientRect();
    const pct = ((e.clientX - rect.left) / Math.max(1, rect.width)) * 100;
    const clamped = Math.max(0, Math.min(100, pct));
    if (onCurtainChange) onCurtainChange(clamped);
    else proposalBranchStore.setCurtainPct(clamped);
  };

  return (
    <g className="ghost-diff-svg-layer" data-testid="ghost-diff-svg-layer">
      <defs>
        {/* Before (`baseDoc`) = LEFT 0..splitX; After (`proposedDoc`) = RIGHT splitX..cssW */}
        <clipPath id={beforeClipId}>
          <rect x={0} y={0} width={showCurtain ? splitX : cssW} height={cssH} />
        </clipPath>
        <clipPath id={afterClipId}>
          <rect x={showCurtain ? splitX : 0} y={0} width={showCurtain ? Math.max(0, cssW - splitX) : cssW} height={cssH} />
        </clipPath>
        <marker
          id="fs-ghost-arrow"
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="6"
          markerHeight="6"
          orient="auto-start-reverse"
        >
          <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#3B82F6" />
        </marker>
      </defs>

      {/* Removed ghosts & original positions (Before side of swipe curtain) */}
      <g clipPath={showCurtain ? `url(#${beforeClipId})` : undefined}>
        {items.map((item) => {
          if (item.kind === "removed") {
            const [x0, y0] = toScreen([item.boundsMm.x, item.boundsMm.y]);
            const [x1, y1] = toScreen([item.boundsMm.x + item.boundsMm.w, item.boundsMm.y + item.boundsMm.h]);
            return (
              <g key={`rm-${item.hunkId}`} opacity={item.accepted ? 0.92 : 0.32} data-testid={`ghost-removed-${item.nodeId}`}>
                <rect
                  x={x0 - 2}
                  y={y0 - 2}
                  width={Math.max(6, x1 - x0 + 4)}
                  height={Math.max(6, y1 - y0 + 4)}
                  rx={3}
                  fill={item.style.fillHex}
                  fillOpacity={item.style.fillOpacity}
                  stroke={item.style.strokeHex}
                  strokeWidth={1.6}
                  strokeDasharray="5 3"
                />
                <text
                  x={x0}
                  y={Math.max(12, y0 - 5)}
                  fontSize={10}
                  fontWeight={600}
                  fill="#EF4444"
                  style={{ fontFamily: "var(--mono)" }}
                >
                  − {item.nodeId}
                </text>
              </g>
            );
          }
          if (item.kind === "displaced" || item.kind === "modified") {
            const [bx0, by0] = toScreen([item.baseBoundsMm.x, item.baseBoundsMm.y]);
            const [bx1, by1] = toScreen([
              item.baseBoundsMm.x + item.baseBoundsMm.w,
              item.baseBoundsMm.y + item.baseBoundsMm.h,
            ]);
            return (
              <rect
                key={`base-${item.hunkId}`}
                x={bx0 - 1.5}
                y={by0 - 1.5}
                width={Math.max(6, bx1 - bx0 + 3)}
                height={Math.max(6, by1 - by0 + 3)}
                rx={3}
                fill="none"
                stroke={item.style.strokeHex}
                strokeOpacity={item.accepted ? 0.55 : 0.2}
                strokeWidth={1.2}
                strokeDasharray="3 3"
              />
            );
          }
          return null;
        })}
      </g>

      {/* Added green halos & proposed positions (After side of swipe curtain) */}
      <g clipPath={showCurtain ? `url(#${afterClipId})` : undefined}>
        {items.map((item) => {
          if (item.kind === "added") {
            const [x0, y0] = toScreen([item.boundsMm.x, item.boundsMm.y]);
            const [x1, y1] = toScreen([item.boundsMm.x + item.boundsMm.w, item.boundsMm.y + item.boundsMm.h]);
            return (
              <g key={`add-${item.hunkId}`} opacity={item.accepted ? 0.95 : 0.3} data-testid={`ghost-added-${item.nodeId}`}>
                <rect
                  x={x0 - 3}
                  y={y0 - 3}
                  width={Math.max(6, x1 - x0 + 6)}
                  height={Math.max(6, y1 - y0 + 6)}
                  rx={4}
                  fill={item.style.fillHex}
                  fillOpacity={item.style.fillOpacity}
                  stroke={item.style.strokeHex}
                  strokeWidth={1.75}
                />
                <text
                  x={x0}
                  y={Math.max(12, y0 - 6)}
                  fontSize={10}
                  fontWeight={600}
                  fill="#10B981"
                  style={{ fontFamily: "var(--mono)" }}
                >
                  + {item.nodeId}
                </text>
              </g>
            );
          }
          if (item.kind === "displaced" || item.kind === "modified") {
            const [px0, py0] = toScreen([item.proposedBoundsMm.x, item.proposedBoundsMm.y]);
            const [px1, py1] = toScreen([
              item.proposedBoundsMm.x + item.proposedBoundsMm.w,
              item.proposedBoundsMm.y + item.proposedBoundsMm.h,
            ]);
            return (
              <rect
                key={`prop-${item.hunkId}`}
                x={px0 - 2}
                y={py0 - 2}
                width={Math.max(6, px1 - px0 + 4)}
                height={Math.max(6, py1 - py0 + 4)}
                rx={3}
                fill={item.style.fillHex}
                fillOpacity={item.accepted ? item.style.fillOpacity : 0.03}
                stroke={item.style.strokeHex}
                strokeWidth={1.5}
              />
            );
          }
          return null;
        })}
      </g>

      {/* Displacement arrows always span across Before -> After cleanly */}
      {items.map((item) => {
        if (item.kind !== "displaced") return null;
        const [x0, y0] = toScreen(item.baseCenterMm);
        const [x1, y1] = toScreen(item.proposedCenterMm);
        const mx = (x0 + x1) * 0.5;
        const my = (y0 + y1) * 0.5;
        return (
          <g key={`disp-${item.hunkId}`} opacity={item.accepted ? 0.95 : 0.3} data-testid={`ghost-displaced-${item.nodeId}`}>
            <line
              x1={x0}
              y1={y0}
              x2={x1}
              y2={y1}
              stroke="#3B82F6"
              strokeWidth={1.75}
              markerEnd="url(#fs-ghost-arrow)"
            />
            <circle cx={x0} cy={y0} r={3} fill="#FFFFFF" stroke="#3B82F6" strokeWidth={1.4} />
            <text
              x={mx + 4}
              y={my - 4}
              fontSize={9.5}
              fontWeight={600}
              fill="#3B82F6"
              style={{ fontFamily: "var(--mono)" }}
            >
              Δ{item.displacementMm.distanceMm.toFixed(1)}mm
            </text>
          </g>
        );
      })}

      {/* Before / After Swipe Curtain divider line with draggable handle */}
      {showCurtain && (
        <g
          data-testid="ghost-curtain-divider"
          style={{ pointerEvents: "auto", cursor: "ew-resize" }}
          onPointerDown={(e) => {
            e.stopPropagation();
            e.preventDefault();
            draggingCurtainRef.current = true;
            e.currentTarget.setPointerCapture?.(e.pointerId);
            updateCurtainFromEvent(e);
          }}
          onPointerMove={(e) => {
            if (!draggingCurtainRef.current) return;
            e.stopPropagation();
            updateCurtainFromEvent(e);
          }}
          onPointerUp={(e) => {
            if (!draggingCurtainRef.current) return;
            e.stopPropagation();
            draggingCurtainRef.current = false;
            try {
              e.currentTarget.releasePointerCapture?.(e.pointerId);
            } catch {
              /* ignore */
            }
          }}
          onPointerCancel={(e) => {
            draggingCurtainRef.current = false;
            try {
              e.currentTarget.releasePointerCapture?.(e.pointerId);
            } catch {
              /* ignore */
            }
          }}
        >
          {/* Invisible hit-strip for effortless curtain dragging */}
          <rect x={splitX - 10} y={0} width={20} height={Math.max(1, cssH)} fill="transparent" />
          <line x1={splitX} y1={0} x2={splitX} y2={cssH} stroke="var(--accent)" strokeWidth={1.75} strokeDasharray="6 4" />
          {/* Center draggable grab pill */}
          <rect
            x={splitX - 7}
            y={Math.max(36, cssH * 0.5 - 16)}
            width={14}
            height={32}
            rx={7}
            fill="var(--panel)"
            stroke="var(--accent)"
            strokeWidth={1.5}
          />
          <line
            x1={splitX - 2}
            y1={Math.max(36, cssH * 0.5 - 16) + 9}
            x2={splitX - 2}
            y2={Math.max(36, cssH * 0.5 - 16) + 23}
            stroke="var(--accent)"
            strokeWidth={1.2}
          />
          <line
            x1={splitX + 2}
            y1={Math.max(36, cssH * 0.5 - 16) + 9}
            x2={splitX + 2}
            y2={Math.max(36, cssH * 0.5 - 16) + 23}
            stroke="var(--accent)"
            strokeWidth={1.2}
          />
          {/* Left badge = BEFORE (0..splitX) */}
          <rect x={Math.max(8, splitX - 66)} y={10} width={58} height={20} rx={4} fill="var(--panel)" stroke="var(--rim)" />
          <text
            x={Math.max(8, splitX - 66) + 29}
            y={23}
            textAnchor="middle"
            fontSize={10}
            fontWeight={600}
            fill="var(--sub)"
            style={{ fontFamily: "var(--mono)" }}
          >
            BEFORE
          </text>
          {/* Right badge = AFTER (splitX..cssW) */}
          <rect x={Math.min(Math.max(8, cssW - 66), splitX + 8)} y={10} width={58} height={20} rx={4} fill="var(--panel)" stroke="var(--accent)" />
          <text
            x={Math.min(Math.max(8, cssW - 66), splitX + 8) + 29}
            y={23}
            textAnchor="middle"
            fontSize={10}
            fontWeight={600}
            fill="var(--accent)"
            style={{ fontFamily: "var(--mono)" }}
          >
            AFTER
          </text>
        </g>
      )}
    </g>
  );
}

export interface GhostDiffOverlayProps {
  branch?: ProposalBranch | null;
  curtainPct?: number;
  showCurtain?: boolean;
  onToggleHunk?: (hunkId: string, accept: boolean) => void;
  onCommit?: () => void;
  onDiscard?: () => void;
  onCurtainChange?: (pct: number) => void;
  onToggleCurtain?: (show: boolean) => void;
}

/** Floating interactive Ghost Diff Review HUD with per-hunk Accept/Reject, Swipe Curtain slider & 1-Undo Commit. */
export function GhostDiffOverlay(props: GhostDiffOverlayProps = {}) {
  const storeState = useProposalBranch();
  const branch = props.branch !== undefined ? props.branch : storeState.branch;
  const curtainPct = props.curtainPct ?? storeState.curtainPct;
  const showCurtain = props.showCurtain ?? storeState.showCurtain;
  const [expandedHunks, setExpandedHunks] = useState<Record<string, boolean>>({});
  const onDiscardRef = useRef(props.onDiscard);
  onDiscardRef.current = props.onDiscard;

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || !branch) return;
      const target = e.target as HTMLElement | null;
      if (target && (target.isContentEditable || target.tagName === "INPUT" || target.tagName === "TEXTAREA")) {
        return;
      }
      e.preventDefault();
      e.stopPropagation();
      docStore.preview(null);
      if (onDiscardRef.current) onDiscardRef.current();
      else proposalBranchStore.discardBranch();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      docStore.preview(null);
    };
  }, [branch]);

  if (!branch) return null;

  const summary = summarizeGhostDiffOverlay(branch);
  const acceptedSet = new Set(branch.acceptedHunkIds);
  const autoIncludedSet = new Set(branch.resolution.autoIncludedIds);
  const autoExcludedSet = new Set(branch.resolution.autoExcludedIds);

  const handleToggle = (hunkId: string, nextAccept: boolean) => {
    if (props.onToggleHunk) props.onToggleHunk(hunkId, nextAccept);
    else proposalBranchStore.toggleHunk(hunkId, nextAccept);
  };
  const handleCommit = () => {
    if (props.onCommit) props.onCommit();
    else proposalBranchStore.commitActiveBranch();
  };
  const handleDiscard = () => {
    if (props.onDiscard) props.onDiscard();
    else proposalBranchStore.discardBranch();
  };
  const handleCurtainPct = (pct: number) => {
    if (props.onCurtainChange) props.onCurtainChange(pct);
    else proposalBranchStore.setCurtainPct(pct);
  };
  const handleToggleCurtain = () => {
    if (props.onToggleCurtain) props.onToggleCurtain(!showCurtain);
    else proposalBranchStore.setShowCurtain(!showCurtain);
  };

  return (
    <aside
      role="region"
      aria-label="Ghost Diff Proposal Review"
      data-testid="ghost-diff-overlay"
      onPointerDown={(e) => e.stopPropagation()}
      style={{
        position: "absolute",
        left: "50%",
        bottom: 14,
        transform: "translateX(-50%)",
        zIndex: 24,
        width: "min(92%, 680px)",
        background: "var(--panel)",
        color: "var(--text)",
        border: "1px solid var(--rim)",
        borderRadius: 12,
        boxShadow: "var(--shadow)",
        padding: "10px 12px",
        display: "flex",
        flexDirection: "column",
        gap: 8,
        fontFamily: "var(--ui)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
        <GitCompare size={14} style={{ color: "var(--accent)" }} aria-hidden="true" />
        <strong style={{ fontSize: 12.5 }}>{branch.label}</strong>
        <span className="tag" style={{ fontFamily: "var(--mono)", fontSize: 11 }}>
          +{summary.addedCount} · −{summary.removedCount} · ~{summary.modifiedCount}
          {summary.otherCount > 0 ? ` · ⚙${summary.otherCount}` : ""}
        </span>
        <span style={{ fontSize: 11, color: "var(--muted)", fontFamily: "var(--mono)" }}>
          {summary.acceptedCount}/{summary.totalCount} selected
        </span>
        <div style={{ flex: 1 }} />
        <button
          type="button"
          className={`secondary xs ${showCurtain ? "active" : ""}`}
          data-testid="ghost-diff-curtain-toggle"
          aria-pressed={showCurtain}
          onClick={handleToggleCurtain}
        >
          <Columns2 size={11} />
          Swipe Curtain
        </button>
        <button
          type="button"
          className="secondary xs"
          data-testid="ghost-diff-discard-btn"
          onClick={handleDiscard}
        >
          <X size={11} />
          Discard
        </button>
        <button
          type="button"
          className="primary xs"
          data-testid="ghost-diff-commit-btn"
          onClick={handleCommit}
        >
          <Check size={11} />
          Commit ({summary.acceptedCount}) · 1 Undo
        </button>
      </div>

      {showCurtain && (
        <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 11 }}>
          <span className="mono muted">Before</span>
          <input
            type="range"
            min={0}
            max={100}
            value={Math.round(curtainPct)}
            aria-label="Before and After swipe curtain position"
            data-testid="ghost-diff-curtain-slider"
            onChange={(e) => handleCurtainPct(Number(e.target.value))}
            style={{ flex: 1, accentColor: "var(--accent)" }}
          />
          <span className="mono muted">After ({Math.round(curtainPct)}%)</span>
        </div>
      )}

      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 4,
          maxHeight: 132,
          overflowY: "auto",
          paddingRight: 2,
        }}
        data-testid="ghost-diff-hunk-list"
      >
        {branch.report.hunks.map((hunk) => {
          const accepted = acceptedSet.has(hunk.id);
          const autoIn = autoIncludedSet.has(hunk.id);
          const autoOut = autoExcludedSet.has(hunk.id);
          const propDiffs = getHunkPropertyDiffs(hunk);
          const isExpanded = Boolean(expandedHunks[hunk.id]);
          const badgeColor =
            hunk.kind === "AddNode"
              ? "#10B981"
              : hunk.kind === "RemoveNode"
                ? "#EF4444"
                : hunk.kind === "ModifyNode"
                  ? "#3B82F6"
                  : "#F59E0B";
          return (
            <div
              key={hunk.id}
              data-testid={`ghost-hunk-row-${hunk.id}`}
              style={{
                display: "flex",
                flexDirection: "column",
                gap: 4,
                padding: "4px 8px",
                borderRadius: 6,
                border: "1px solid var(--line)",
                background: accepted ? "var(--lift)" : "transparent",
                opacity: accepted ? 1 : 0.65,
                fontSize: 11.5,
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span
                  style={{
                    width: 7,
                    height: 7,
                    borderRadius: 99,
                    background: badgeColor,
                    flexShrink: 0,
                  }}
                />
                {propDiffs.length > 0 && (
                  <button
                    type="button"
                    className="secondary xs"
                    aria-expanded={isExpanded}
                    aria-label={`Toggle property diffs for ${hunk.label}`}
                    data-testid={`ghost-hunk-expand-${hunk.id}`}
                    onClick={() => setExpandedHunks((prev) => ({ ...prev, [hunk.id]: !prev[hunk.id] }))}
                    style={{ padding: "1px 4px", minWidth: 0 }}
                  >
                    {isExpanded ? <ChevronDown size={10} /> : <ChevronRight size={10} />}
                    <span className="mono" style={{ fontSize: 9.5 }}>{propDiffs.length}</span>
                  </button>
                )}
                <span className="truncate" style={{ flex: 1 }} title={hunk.label}>
                  {hunk.label}
                </span>
                {autoIn && (
                  <span className="tag" style={{ fontSize: 10 }} title={branch.resolution.reasons[hunk.id]}>
                    auto-dep
                  </span>
                )}
                {autoOut && (
                  <span className="tag" style={{ fontSize: 10 }} title={branch.resolution.reasons[hunk.id]}>
                    dep-excluded
                  </span>
                )}
                <div style={{ display: "flex", gap: 4 }}>
                  <button
                    type="button"
                    className={accepted ? "primary xs" : "secondary xs"}
                    data-testid={`ghost-hunk-accept-${hunk.id}`}
                    aria-pressed={accepted}
                    onClick={() => handleToggle(hunk.id, true)}
                  >
                    <Check size={10} />
                    Accept
                  </button>
                  <button
                    type="button"
                    className={!accepted ? "secondary xs active" : "secondary xs"}
                    data-testid={`ghost-hunk-reject-${hunk.id}`}
                    aria-pressed={!accepted}
                    onClick={() => handleToggle(hunk.id, false)}
                  >
                    <Undo2 size={10} />
                    Reject
                  </button>
                </div>
              </div>
              {propDiffs.length > 0 && isExpanded && (
                <div
                  data-testid={`ghost-hunk-diffs-${hunk.id}`}
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 2,
                    paddingLeft: 18,
                    fontSize: 10.5,
                    fontFamily: "var(--mono)",
                    color: "var(--muted)",
                  }}
                >
                  {propDiffs.slice(0, 8).map((pd) => (
                    <div key={pd.property} className="truncate">
                      <span style={{ color: "var(--text)" }}>{pd.property}:</span>{" "}
                      <span>{formatDiffVal(pd.before)}</span> → <span style={{ color: "var(--accent)" }}>{formatDiffVal(pd.after)}</span>
                    </div>
                  ))}
                  {propDiffs.length > 8 && (
                    <div>+{propDiffs.length - 8} more property change(s)</div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </aside>
  );
}
