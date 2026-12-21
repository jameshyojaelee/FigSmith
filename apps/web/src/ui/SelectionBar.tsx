// Contextual floating SelectionBar hovering 10 px above selected canvas object(s)
// (docs/UI_CRAFT_REDESIGN.md §3). Clamps inside usable stage edges, flips below if blocked,
// falls back into an Inspector row if neither side fits, hides during gestures or text editing.
import {
  AlignCenterHorizontal,
  AlignCenterVertical,
  AlignEndHorizontal,
  AlignEndVertical,
  AlignHorizontalSpaceAround,
  AlignStartHorizontal,
  AlignStartVertical,
  AlignVerticalSpaceAround,
  ArrowDownToLine,
  ArrowUpToLine,
  ChevronDown,
  Copy,
  Group,
  PackageCheck,
  Palette,
  Scissors,
  Trash2,
  Ungroup,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { BASE_PX_PER_MM } from "../render/CanvasRenderer";
import { canBreakApart, canEmbedSelection, describeBreakApart } from "../scene/breakApart";
import { hasPose, parentMap, union, worldBounds } from "../scene/geometry";
import type { Box, FigSmithDocV1, GroupNode, IconNode, Id, SceneNode } from "../scene/types";
import * as A from "../state/actions";
import { studio, useDoc, useStudio } from "../state/studio";
import { useViewport } from "../state/viewport";
import { RichTooltip } from "./RichTooltip";

export type SelectionCapabilities = {
  nodes: SceneNode[];
  dupReason: string | null;
  isUngroup: boolean;
  groupReason: string | null;
  orderReason: string | null;
  hasIcons: boolean;
  iconStyleLabel: "Studio" | "Original" | "Mixed";
  iconStyleTarget: "studio" | "original";
  iconStyleReason: string | null;
  alignReason: string | null;
  distributeReason: string | null;
  deleteReason: string | null;
  canBreakApart: boolean;
  breakApartLabel: string;
  canEmbed: boolean;
  canEmbedVectors: boolean;
  embedLabel: string;
};

export function computeSelectionCapabilities(doc: FigSmithDocV1, selection: Id[]): SelectionCapabilities {
  const nodes = selection.map((id) => doc.nodes[id]).filter(Boolean) as SceneNode[];
  const pm = parentMap(doc);

  const duplicable = nodes.some((n) => hasPose(n) && n.type !== "group" && n.type !== "linked_panel");
  const dupReason = duplicable ? null : "Panels and linked images cannot be duplicated directly";

  const unlockedNonPanelGroups = nodes.filter(
    (n): n is GroupNode => n.type === "group" && n.panel === null && !n.locked,
  );
  const isUngroup = unlockedNonPanelGroups.length > 0;

  let groupReason: string | null = null;
  if (!isUngroup) {
    const groupable = nodes.filter((n) => !n.locked && !(n.type === "group" && n.panel !== null));
    if (groupable.length < 2) {
      groupReason = "Select 2+ unlocked non-panel objects to group";
    } else {
      const m0 = pm.get(groupable[0].id);
      const same = !!m0 && groupable.every((n) => pm.get(n.id)?.parent === m0.parent && pm.get(n.id)?.layer === m0.layer);
      if (!same) groupReason = "Grouped objects must share the same parent or panel";
    }
  }

  let orderReason: string | null = null;
  const unlocked = nodes.filter((n) => !n.locked);
  if (unlocked.length === 0) {
    orderReason = "Selected objects are locked";
  } else {
    const m0 = pm.get(unlocked[0].id);
    const sameParent =
      !!m0 && unlocked.every((n) => pm.get(n.id)?.parent === m0.parent && pm.get(n.id)?.layer === m0.layer);
    if (!sameParent) orderReason = "Reordering requires same-parent siblings";
  }

  const iconNodes = nodes.filter((n): n is IconNode => n.type === "icon");
  const hasIcons = iconNodes.length > 0;
  const editableIcons = iconNodes.filter((n) => !n.locked && !A.isProtectedVerbatimIcon(doc, n));
  let iconStyleLabel: "Studio" | "Original" | "Mixed" = "Studio";
  if (iconNodes.length > 0) {
    const styles = new Set(iconNodes.map((n) => n.style));
    iconStyleLabel = styles.size > 1 ? "Mixed" : styles.has("original") ? "Original" : "Studio";
  }
  const iconStyleTarget: "studio" | "original" = iconStyleLabel === "Studio" ? "original" : "studio";
  const iconStyleReason = !hasIcons
    ? null
    : editableIcons.length === 0
      ? "Protected verbatim or locked artwork cannot be recolored"
      : null;

  const alignable = nodes.filter((n) => hasPose(n) && !n.locked);
  let alignReason: string | null = null;
  if (alignable.length < 2) {
    alignReason = "Select 2+ unlocked objects to align";
  } else {
    const p0 = pm.get(alignable[0].id)?.parent;
    if (!alignable.every((n) => pm.get(n.id)?.parent === p0)) {
      alignReason = "Alignment requires same-parent siblings";
    }
  }
  const distributeReason = alignReason ?? (alignable.length < 3 ? "Select 3+ objects to distribute" : null);

  const deleteReason = unlocked.length === 0 ? "Selected objects are locked" : null;

  const breakCap = describeBreakApart(doc, selection);
  const embedCap = canEmbedSelection(doc, selection);

  return {
    nodes,
    dupReason,
    isUngroup,
    groupReason,
    orderReason,
    hasIcons,
    iconStyleLabel,
    iconStyleTarget,
    iconStyleReason,
    alignReason,
    distributeReason,
    deleteReason,
    canBreakApart: canBreakApart(doc, selection),
    breakApartLabel: breakCap.label,
    canEmbed: embedCap.canEmbed,
    canEmbedVectors: embedCap.canEmbedVectors,
    embedLabel: embedCap.label,
  };
}

function ActionButtons({
  caps,
  compact = false,
  popoverSide = "below",
}: {
  caps: SelectionCapabilities;
  compact?: boolean;
  popoverSide?: "above" | "below";
}) {
  const [alignOpen, setAlignOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!alignOpen) return;
    const onDown = (e: PointerEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setAlignOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setAlignOpen(false);
    };
    window.addEventListener("pointerdown", onDown, true);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("pointerdown", onDown, true);
      window.removeEventListener("keydown", onKey);
    };
  }, [alignOpen]);

  const btnCls = compact ? "sel-btn compact" : "sel-btn";

  return (
    <div ref={rootRef} className={`sel-actions ${compact ? "compact" : ""}`}>
      <RichTooltip id="duplicate" placement="top" disabledReason={caps.dupReason ?? undefined}>
        <button
          type="button"
          className={btnCls}
          disabled={!!caps.dupReason}
          aria-label={caps.dupReason ? `Duplicate (${caps.dupReason})` : "Duplicate"}
          onClick={() => A.duplicateSelection()}
        >
          <Copy size={15} strokeWidth={1.75} />
        </button>
      </RichTooltip>

      <RichTooltip id={caps.isUngroup ? "ungroup" : "group"} placement="top" disabledReason={caps.groupReason ?? undefined}>
        <button
          type="button"
          className={btnCls}
          disabled={!!caps.groupReason}
          aria-label={
            caps.groupReason
              ? `${caps.isUngroup ? "Ungroup" : "Group"} (${caps.groupReason})`
              : caps.isUngroup
                ? "Ungroup"
                : "Group"
          }
          onClick={() => (caps.isUngroup ? A.ungroupSelection() : A.groupSelection())}
        >
          {caps.isUngroup ? <Ungroup size={15} strokeWidth={1.75} /> : <Group size={15} strokeWidth={1.75} />}
        </button>
      </RichTooltip>

      <RichTooltip id="bring-front" placement="top" disabledReason={caps.orderReason ?? undefined}>
        <button
          type="button"
          className={btnCls}
          disabled={!!caps.orderReason}
          aria-label={caps.orderReason ? `Bring to Front (${caps.orderReason})` : "Bring to Front"}
          onClick={() => void A.arrangeSelection("front")}
        >
          <ArrowUpToLine size={15} strokeWidth={1.75} />
        </button>
      </RichTooltip>

      <RichTooltip id="send-back" placement="top" disabledReason={caps.orderReason ?? undefined}>
        <button
          type="button"
          className={btnCls}
          disabled={!!caps.orderReason}
          aria-label={caps.orderReason ? `Send to Back (${caps.orderReason})` : "Send to Back"}
          onClick={() => void A.arrangeSelection("back")}
        >
          <ArrowDownToLine size={15} strokeWidth={1.75} />
        </button>
      </RichTooltip>

      {caps.hasIcons && (
        <RichTooltip id="icon-style-toggle" placement="top" disabledReason={caps.iconStyleReason ?? undefined}>
          <button
            type="button"
            className={`${btnCls} sel-btn-text`}
            disabled={!!caps.iconStyleReason}
            aria-label={
              caps.iconStyleReason
                ? `Icon style ${caps.iconStyleLabel} (${caps.iconStyleReason})`
                : `Icon style: ${caps.iconStyleLabel}`
            }
            onClick={() => A.setIconStyle(caps.iconStyleTarget, "selection")}
          >
            <Palette size={14} strokeWidth={1.75} />
            <span>{caps.iconStyleLabel}</span>
          </button>
        </RichTooltip>
      )}

      {caps.canBreakApart && (
        <RichTooltip id="break-apart" placement="top">
          <button
            type="button"
            className={`${btnCls} sel-btn-text`}
            data-testid="sel-break-apart"
            aria-label={caps.breakApartLabel}
            onClick={() => void A.breakApartSelectionAction()}
          >
            <Scissors size={14} strokeWidth={1.75} />
            <span>Break Apart</span>
          </button>
        </RichTooltip>
      )}

      {caps.canEmbed && (
        <RichTooltip id="embed-panel" placement="top">
          <button
            type="button"
            className={`${btnCls} sel-btn-text`}
            data-testid="sel-embed-panel"
            aria-label={caps.embedLabel}
            onClick={() => void A.embedSelectionAction(caps.canEmbedVectors ? "vectors" : "raster")}
          >
            <PackageCheck size={14} strokeWidth={1.75} />
            <span>Embed</span>
          </button>
        </RichTooltip>
      )}

      <div className="dock-anchor">
        <button
          type="button"
          className={`${btnCls} sel-btn-split`}
          disabled={!!caps.alignReason}
          aria-haspopup="menu"
          aria-expanded={alignOpen}
          title={caps.alignReason ?? "Align & distribute"}
          aria-label={caps.alignReason ? `Align (${caps.alignReason})` : "Align"}
          onClick={() => setAlignOpen((v) => !v)}
        >
          <AlignStartVertical size={15} strokeWidth={1.75} />
          <ChevronDown size={11} aria-hidden />
        </button>
        {alignOpen && (
          <div
            className={`dock-popover glass sel-align-menu ${popoverSide === "below" ? "below" : ""}`}
            role="menu"
            aria-label="Align and distribute"
          >
            {(
              [
                ["left", "Align Left", <AlignStartVertical size={14} />],
                ["center-x", "Align Center Horizontally", <AlignCenterVertical size={14} />],
                ["right", "Align Right", <AlignEndVertical size={14} />],
                ["top", "Align Top", <AlignStartHorizontal size={14} />],
                ["center-y", "Align Middle Vertically", <AlignCenterHorizontal size={14} />],
                ["bottom", "Align Bottom", <AlignEndHorizontal size={14} />],
              ] as const
            ).map(([action, label, ico]) => (
              <button
                key={action}
                type="button"
                role="menuitem"
                onClick={() => {
                  A.alignSelection(action);
                  setAlignOpen(false);
                }}
              >
                {ico}
                <span>{label}</span>
              </button>
            ))}
            <hr />
            <button
              type="button"
              role="menuitem"
              disabled={!!caps.distributeReason}
              title={caps.distributeReason ?? "Distribute Horizontally"}
              onClick={() => {
                A.alignSelection("distribute-h");
                setAlignOpen(false);
              }}
            >
              <AlignHorizontalSpaceAround size={14} />
              <span>Distribute Horizontally</span>
            </button>
            <button
              type="button"
              role="menuitem"
              disabled={!!caps.distributeReason}
              title={caps.distributeReason ?? "Distribute Vertically"}
              onClick={() => {
                A.alignSelection("distribute-v");
                setAlignOpen(false);
              }}
            >
              <AlignVerticalSpaceAround size={14} />
              <span>Distribute Vertically</span>
            </button>
          </div>
        )}
      </div>

      <span className="sel-divider" aria-hidden />

      <RichTooltip id="delete" placement="top" disabledReason={caps.deleteReason ?? undefined}>
        <button
          type="button"
          className={`${btnCls} danger`}
          disabled={!!caps.deleteReason}
          aria-label={caps.deleteReason ? `Delete (${caps.deleteReason})` : "Delete"}
          onClick={() => A.deleteSelection()}
        >
          <Trash2 size={15} strokeWidth={1.75} />
        </button>
      </RichTooltip>
    </div>
  );
}

/** Fallback row rendered inside the right Inspector if neither above nor below fits on the stage. */
export function SelectionActionsRow() {
  const doc = useDoc().doc;
  const selection = useStudio((s) => s.selection);
  const docked = useStudio((s) => s.selectionBarDockedInInspector);
  const caps = useMemo(() => computeSelectionCapabilities(doc, selection), [doc, selection]);
  if (!docked || caps.nodes.length === 0) return null;
  return (
    <div className="section" data-testid="selection-bar-inspector-fallback">
      <h4>Quick actions</h4>
      <ActionButtons caps={caps} compact popoverSide="below" />
    </div>
  );
}

export function SelectionBar({ dragging }: { dragging: boolean }) {
  const doc = useDoc().doc;
  const selection = useStudio((s) => s.selection);
  const editingText = useStudio((s) => s.editingText);
  const proof = useStudio((s) => s.proof);
  const camera = useViewport((v) => v.camera);
  const cssW = useViewport((v) => v.cssW);
  const cssH = useViewport((v) => v.cssH);
  const insets = useViewport((v) => v.insets);

  const barRef = useRef<HTMLDivElement>(null);
  const wasVisibleRef = useRef(false);
  const [animateEntry, setAnimateEntry] = useState(false);

  const caps = useMemo(() => computeSelectionCapabilities(doc, selection), [doc, selection]);

  const placement = useMemo(() => {
    if (dragging || editingText || caps.nodes.length === 0 || cssW <= 0 || cssH <= 0) {
      return { visible: false as const, dockedFallback: false };
    }
    const pm = parentMap(doc);
    let bounds: Box | null = null;
    for (const n of caps.nodes) {
      const b = worldBounds(doc, n.id, pm);
      if (b) bounds = bounds ? union(bounds, b) : b;
    }
    if (!bounds) return { visible: false as const, dockedFallback: false };

    const k = BASE_PX_PER_MM * camera.zoom;
    const x0 = (bounds.x - camera.cx) * k + cssW / 2;
    const y0 = (bounds.y - camera.cy) * k + cssH / 2;
    const x1 = (bounds.x + bounds.w - camera.cx) * k + cssW / 2;
    const y1 = (bounds.y + bounds.h - camera.cy) * k + cssH / 2;

    // Offscreen selection: hide cleanly
    if (x1 < insets.left || x0 > cssW - insets.right || y1 < 0 || y0 > cssH) {
      return { visible: false as const, dockedFallback: false };
    }

    const single = caps.nodes.length === 1 ? caps.nodes[0] : null;
    const hasRotateHandle = Boolean(single && hasPose(single) && !single.locked && !(single.type === "group" && single.panel));
    const handleTopClearance = hasRotateHandle ? 30 : 6;

    const barH = 40;
    const barW =
      244 +
      (caps.hasIcons ? 74 : 0) +
      (caps.canBreakApart ? 96 : 0) +
      (caps.canEmbed ? 72 : 0);
    const pad = 12;
    const usableLeft = insets.left + pad;
    const usableRight = cssW - insets.right - pad;
    const usableTop = (proof !== "off" ? 52 : 0) + pad;
    const usableBottom = cssH - Math.max(insets.bottom, 80) - pad;

    if (usableRight - usableLeft < 180 || usableBottom - usableTop < barH) {
      return { visible: false as const, dockedFallback: true };
    }

    const aboveY = y0 - handleTopClearance - 10 - barH;
    const belowY = y1 + 10;

    let top: number | null = null;
    let popoverSide: "above" | "below" = "below";
    if (aboveY >= usableTop && aboveY + barH <= usableBottom) {
      top = aboveY;
      popoverSide = "below";
    } else if (belowY >= usableTop && belowY + barH <= usableBottom) {
      top = belowY;
      popoverSide = "above";
    } else {
      // Neither side fits cleanly without covering selection or colliding with dock/proof
      return { visible: false as const, dockedFallback: true };
    }

    const rawCenter = (x0 + x1) / 2;
    const left = Math.max(usableLeft, Math.min(rawCenter - barW / 2, usableRight - barW));

    return { visible: true as const, dockedFallback: false, left, top, popoverSide };
  }, [dragging, editingText, caps, doc, camera, cssW, cssH, insets, proof]);

  // Report inspector fallback state cleanly without render-time side effects
  useEffect(() => {
    const cur = studio.get().selectionBarDockedInInspector;
    if (cur !== placement.dockedFallback) {
      studio.set({ selectionBarDockedInInspector: placement.dockedFallback });
    }
  }, [placement.dockedFallback]);

  // Animate first entry only
  useEffect(() => {
    if (placement.visible && !wasVisibleRef.current) {
      setAnimateEntry(true);
    } else if (!placement.visible) {
      setAnimateEntry(false);
    }
    wasVisibleRef.current = placement.visible;
  }, [placement.visible]);

  if (!placement.visible) return null;

  return (
    <div
      ref={barRef}
      className={`selection-bar glass ${animateEntry ? "enter" : ""}`}
      role="toolbar"
      aria-label="Selection actions"
      data-testid="selection-bar"
      style={{ left: placement.left, top: placement.top }}
      onPointerDown={(e) => e.stopPropagation()}
      onWheel={(e) => e.stopPropagation()}
    >
      <ActionButtons caps={caps} popoverSide={placement.popoverSide} />
    </div>
  );
}
