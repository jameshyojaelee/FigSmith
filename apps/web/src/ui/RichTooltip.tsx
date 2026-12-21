// Figma / Blender / Linear-grade rich hover & keyboard-focus tooltip system for FigSmith.
// Styled in Editorial Terracotta & Warm Stone tokens (--panel, --rim, --text, --sub, --muted, --accent)
// with 320 ms initial warm-up, 0 ms instant sibling handoff within 400 ms, immediate :focus-visible
// accessibility, viewport collision flipping + clamping, and F1/? Field Guide deep-linking.

import {
  cloneElement,
  createContext,
  Fragment,
  isValidElement,
  useCallback,
  useContext,
  useEffect,
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useSyncExternalStore,
  type FocusEvent,
  type HTMLAttributes,
  type KeyboardEvent as ReactKeyboardEvent,
  type MouseEvent,
  type PointerEvent,
  type ReactElement,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import { formatTooltipShortcut, getTooltipEntry, type TooltipEntry } from "./tooltipCatalog";

export type TooltipPlacement = "top" | "bottom" | "left" | "right";

export interface RectLike {
  left: number;
  top: number;
  right: number;
  bottom: number;
  width: number;
  height: number;
}

export interface SizeLike {
  width: number;
  height: number;
}

export interface ViewportLike {
  width: number;
  height: number;
}

export interface TooltipPositionOptions {
  offset?: number;
  margin?: number;
  arrowPadding?: number;
}

export interface ComputedTooltipPosition {
  left: number;
  top: number;
  placement: TooltipPlacement;
  flipped: boolean;
  arrowOffset: number;
}

export const TOOLTIP_WARMUP_MS = 320;
export const TOOLTIP_HANDOFF_WINDOW_MS = 400;
export const TOOLTIP_CLOSE_GRACE_MS = 110;
export const DEFAULT_TOOLTIP_OFFSET = 8;
export const DEFAULT_TOOLTIP_MARGIN = 10;
export const DEFAULT_ARROW_PADDING = 14;

const STYLE_TAG_ID = "fs-rich-tip-styles";

/** Pure CSS classes for RichTooltip (injected once automatically; overridable in styles.css). */
export const RICH_TOOLTIP_CSS = `
.fs-rich-tip {
  position: fixed;
  z-index: 120;
  width: max-content;
  max-width: 288px;
  min-width: 176px;
  padding: 10px 12px;
  border-radius: 9px;
  background: var(--panel, #1E1C19);
  border: 1px solid var(--rim, rgba(244, 241, 234, 0.16));
  color: var(--text, #F4F1EA);
  font-family: var(--ui, -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Arial, sans-serif);
  font-size: 12px;
  line-height: 1.45;
  box-shadow: var(--shadow, 0 10px 28px rgba(10, 9, 7, 0.38));
  pointer-events: auto;
  user-select: none;
  -webkit-font-smoothing: antialiased;
  animation: fs-rich-tip-in 110ms cubic-bezier(0.2, 0.8, 0.2, 1);
}

.fs-rich-tip[data-handoff="true"] {
  animation: none;
}

@keyframes fs-rich-tip-in {
  from {
    opacity: 0;
    transform: translateY(2px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .fs-rich-tip {
    animation: none;
  }
}

.fs-rich-tip-arrow {
  position: absolute;
  width: 8px;
  height: 8px;
  background: var(--panel, #1E1C19);
  border-left: 1px solid var(--rim, rgba(244, 241, 234, 0.16));
  border-top: 1px solid var(--rim, rgba(244, 241, 234, 0.16));
  pointer-events: none;
}

.fs-rich-tip[data-placement="bottom"] .fs-rich-tip-arrow {
  top: -5px;
  transform: translateX(-50%) rotate(45deg);
}

.fs-rich-tip[data-placement="top"] .fs-rich-tip-arrow {
  bottom: -5px;
  transform: translateX(-50%) rotate(225deg);
}

.fs-rich-tip[data-placement="right"] .fs-rich-tip-arrow {
  left: -5px;
  transform: translateY(-50%) rotate(-45deg);
}

.fs-rich-tip[data-placement="left"] .fs-rich-tip-arrow {
  right: -5px;
  transform: translateY(-50%) rotate(135deg);
}

.fs-rich-tip-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.fs-rich-tip-title {
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: -0.01em;
  color: var(--text, #F4F1EA);
}

.fs-rich-tip-kbd {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--lift, #26231F);
  border: 1px solid var(--rim, rgba(244, 241, 234, 0.16));
  color: var(--sub, #C8C2B8);
  font-family: var(--mono, "JetBrains Mono", "SFMono-Regular", Menlo, Consolas, monospace);
  font-size: 10.5px;
  font-weight: 500;
  line-height: 1.5;
  white-space: nowrap;
}

.fs-rich-tip-summary {
  margin: 5px 0 0;
  color: var(--sub, #C8C2B8);
  font-size: 11.75px;
  line-height: 1.45;
}

.fs-rich-tip-howto {
  margin: 6px 0 0;
  padding-top: 6px;
  border-top: 1px solid var(--line, rgba(244, 241, 234, 0.09));
  color: var(--muted, #958F84);
  font-size: 11.25px;
  line-height: 1.42;
}

.fs-rich-tip-hint {
  margin: 5px 0 0;
  color: var(--muted, #958F84);
  font-size: 11px;
  font-style: italic;
  line-height: 1.4;
}

.fs-rich-tip-disabled {
  margin: 6px 0 0;
  padding: 4px 7px;
  border-radius: 5px;
  background: var(--accent-soft, rgba(222, 116, 84, 0.14));
  border: 1px solid var(--accent-border, rgba(222, 116, 84, 0.36));
  color: var(--accent-text, #E8876A);
  font-size: 11px;
  line-height: 1.38;
}

.fs-rich-tip-foot {
  margin-top: 7px;
  padding-top: 6px;
  border-top: 1px solid var(--line, rgba(244, 241, 234, 0.09));
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.fs-rich-tip-guide-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0;
  border: 0;
  background: transparent;
  color: var(--accent-text, var(--accent, #DE7454));
  font: inherit;
  font-size: 11.25px;
  font-weight: 500;
  cursor: pointer;
}

.fs-rich-tip-guide-btn:hover,
.fs-rich-tip-guide-btn:focus-visible {
  text-decoration: underline;
  outline: none;
}

.fs-rich-tip-guide-key {
  color: var(--muted, #958F84);
  font-family: var(--mono, "JetBrains Mono", "SFMono-Regular", Menlo, Consolas, monospace);
  font-size: 10px;
}

.fs-rich-tip-disabled-wrap {
  display: inline-flex;
  align-items: center;
}
`;

// =============================================================================
// 1. Pure Viewport-Safe Placement & Clamping Math
// =============================================================================

export function oppositePlacement(placement: TooltipPlacement): TooltipPlacement {
  switch (placement) {
    case "top":
      return "bottom";
    case "bottom":
      return "top";
    case "left":
      return "right";
    case "right":
      return "left";
  }
}

function clamp(v: number, min: number, max: number): number {
  if (max < min) return min;
  return Math.max(min, Math.min(max, v));
}

/**
 * Compute fixed viewport coordinates for a tooltip anchored to `anchor`.
 * Automatically flips to the opposite side on edge collision and clamps
 * cleanly inside `[margin, viewport - margin]` while keeping the arrow
 * pointing directly at the hovered anchor center.
 */
export function computeTooltipPosition(
  anchor: RectLike,
  tooltip: SizeLike,
  viewport: ViewportLike,
  preferred: TooltipPlacement = "bottom",
  options: TooltipPositionOptions = {},
): ComputedTooltipPosition {
  const offset = options.offset ?? DEFAULT_TOOLTIP_OFFSET;
  const margin = options.margin ?? DEFAULT_TOOLTIP_MARGIN;
  const arrowPadding = options.arrowPadding ?? DEFAULT_ARROW_PADDING;

  const avail: Record<TooltipPlacement, number> = {
    top: anchor.top - margin - offset,
    bottom: viewport.height - anchor.bottom - margin - offset,
    left: anchor.left - margin - offset,
    right: viewport.width - anchor.right - margin - offset,
  };

  const needed = (p: TooltipPlacement): number => (p === "top" || p === "bottom" ? tooltip.height : tooltip.width);

  let placement: TooltipPlacement = preferred;
  let flipped = false;

  if (avail[preferred] < needed(preferred)) {
    const opp = oppositePlacement(preferred);
    if (avail[opp] >= needed(opp) || avail[opp] > avail[preferred]) {
      placement = opp;
      flipped = true;
    }
  }

  const anchorCenterX = anchor.left + anchor.width / 2;
  const anchorCenterY = anchor.top + anchor.height / 2;

  let rawLeft = 0;
  let rawTop = 0;

  switch (placement) {
    case "top":
      rawLeft = anchorCenterX - tooltip.width / 2;
      rawTop = anchor.top - offset - tooltip.height;
      break;
    case "bottom":
      rawLeft = anchorCenterX - tooltip.width / 2;
      rawTop = anchor.bottom + offset;
      break;
    case "left":
      rawLeft = anchor.left - offset - tooltip.width;
      rawTop = anchorCenterY - tooltip.height / 2;
      break;
    case "right":
      rawLeft = anchor.right + offset;
      rawTop = anchorCenterY - tooltip.height / 2;
      break;
  }

  const maxLeft = Math.max(margin, viewport.width - margin - tooltip.width);
  const maxTop = Math.max(margin, viewport.height - margin - tooltip.height);

  const left = Math.round(clamp(rawLeft, margin, maxLeft));
  const top = Math.round(clamp(rawTop, margin, maxTop));

  const isVertical = placement === "top" || placement === "bottom";
  const span = isVertical ? tooltip.width : tooltip.height;
  const effectiveArrowPad = Math.min(arrowPadding, span / 2);
  const rawArrow = isVertical ? anchorCenterX - left : anchorCenterY - top;
  const arrowOffset = Math.round(clamp(rawArrow, effectiveArrowPad, Math.max(effectiveArrowPad, span - effectiveArrowPad)));

  return {
    left,
    top,
    placement,
    flipped,
    arrowOffset,
  };
}

// =============================================================================
// 2. Warm-Up & Instant Sibling Handoff State Machine
// =============================================================================

export interface OpenDelayInput {
  isAnyOpen: boolean;
  lastClosedAt: number | null;
  now: number;
  immediate?: boolean;
  warmUpMs?: number;
  handoffWindowMs?: number;
}

/**
 * Pure delay calculation for Figma-grade tooltip cadence:
 * - Keyboard `:focus-visible` or `immediate`: 0 ms
 * - Gliding directly from another open tooltip: 0 ms
 * - Entering another icon within 400 ms of closing the previous tooltip: 0 ms
 * - Cold first hover: 320 ms warm-up delay
 */
export function computeOpenDelayMs(input: OpenDelayInput): number {
  if (input.immediate) return 0;
  if (input.isAnyOpen) return 0;
  const handoffWindowMs = input.handoffWindowMs ?? TOOLTIP_HANDOFF_WINDOW_MS;
  if (input.lastClosedAt !== null && input.now - input.lastClosedAt >= 0 && input.now - input.lastClosedAt <= handoffWindowMs) {
    return 0;
  }
  return Math.max(0, input.warmUpMs ?? TOOLTIP_WARMUP_MS);
}

export interface ActiveTooltipState {
  ownerId: string;
  tooltipDomId: string;
  entry: TooltipEntry;
  anchorEl: HTMLElement;
  placement: TooltipPlacement;
  shortcutOverride?: string;
  disabledReason?: string;
  onOpenGuide?: (chapterId: string) => void;
  handoff: boolean;
}

export interface OpenTooltipRequest {
  ownerId: string;
  tooltipDomId: string;
  entry: TooltipEntry;
  anchorEl: HTMLElement;
  placement: TooltipPlacement;
  shortcutOverride?: string;
  disabledReason?: string;
  onOpenGuide?: (chapterId: string) => void;
  immediate?: boolean;
  warmUpMs?: number;
  handoffWindowMs?: number;
}

type TimerHandle = ReturnType<typeof setTimeout>;

export class RichTooltipCoordinator {
  private active: ActiveTooltipState | null = null;
  private lastClosedAt: number | null = null;
  private openTimer: TimerHandle | null = null;
  private closeTimer: TimerHandle | null = null;
  private pendingOwnerId: string | null = null;
  private listeners = new Set<() => void>();
  private readonly nowFn: () => number;

  constructor(nowFn: () => number = () => Date.now()) {
    this.nowFn = nowFn;
  }

  getSnapshot = (): ActiveTooltipState | null => this.active;

  subscribe = (listener: () => void): (() => void) => {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  };

  private emit(): void {
    for (const listener of this.listeners) {
      listener();
    }
  }

  private clearOpenTimer(): void {
    if (this.openTimer !== null) {
      clearTimeout(this.openTimer);
      this.openTimer = null;
    }
    this.pendingOwnerId = null;
  }

  private clearCloseTimer(): void {
    if (this.closeTimer !== null) {
      clearTimeout(this.closeTimer);
      this.closeTimer = null;
    }
  }

  requestOpen(req: OpenTooltipRequest): void {
    this.clearCloseTimer();
    const now = this.nowFn();
    const isAnyOpen = this.active !== null;
    const delay = computeOpenDelayMs({
      isAnyOpen,
      lastClosedAt: this.lastClosedAt,
      now,
      immediate: req.immediate,
      warmUpMs: req.warmUpMs,
      handoffWindowMs: req.handoffWindowMs,
    });
    const isHandoff = delay === 0 && (isAnyOpen || this.lastClosedAt !== null) && !req.immediate;

    const commit = () => {
      this.openTimer = null;
      this.pendingOwnerId = null;
      this.active = {
        ownerId: req.ownerId,
        tooltipDomId: req.tooltipDomId,
        entry: req.entry,
        anchorEl: req.anchorEl,
        placement: req.placement,
        shortcutOverride: req.shortcutOverride,
        disabledReason: req.disabledReason,
        onOpenGuide: req.onOpenGuide,
        handoff: isHandoff,
      };
      this.emit();
    };

    this.clearOpenTimer();
    if (delay === 0) {
      commit();
    } else {
      this.pendingOwnerId = req.ownerId;
      this.openTimer = setTimeout(commit, delay);
    }
  }

  cancelClose(): void {
    this.clearCloseTimer();
  }

  scheduleClose(ownerId?: string, graceMs = TOOLTIP_CLOSE_GRACE_MS): void {
    if (ownerId && this.pendingOwnerId === ownerId) {
      this.clearOpenTimer();
    }
    if (ownerId && this.active && this.active.ownerId !== ownerId) {
      return;
    }
    if (!this.active) return;

    this.clearCloseTimer();
    if (graceMs <= 0) {
      this.closeNow(ownerId);
      return;
    }
    this.closeTimer = setTimeout(() => {
      this.closeTimer = null;
      this.closeNow(ownerId);
    }, graceMs);
  }

  closeNow(ownerId?: string): void {
    if (ownerId && this.pendingOwnerId === ownerId) {
      this.clearOpenTimer();
    } else if (!ownerId) {
      this.clearOpenTimer();
    }

    this.clearCloseTimer();
    if (!this.active) return;
    if (ownerId && this.active.ownerId !== ownerId) return;

    this.active = null;
    this.lastClosedAt = this.nowFn();
    this.emit();
  }

  resetForTests(): void {
    this.clearOpenTimer();
    this.clearCloseTimer();
    this.active = null;
    this.lastClosedAt = null;
    this.emit();
  }
}

export const richTooltipCoordinator = new RichTooltipCoordinator();

// =============================================================================
// 3. Environment & Style Injection Helpers (SSR / Node Safe)
// =============================================================================

let stylesInjected = false;
let lastPointerDownAt = 0;
let pointerTrackerInstalled = false;

function isMacPlatform(): boolean {
  if (typeof navigator === "undefined") return true;
  const platform =
    (navigator as Navigator & { userAgentData?: { platform?: string } }).userAgentData?.platform ??
    navigator.platform ??
    navigator.userAgent ??
    "";
  return /mac|iphone|ipad|ipod/i.test(platform);
}

export function ensureRichTooltipStyles(): void {
  if (stylesInjected || typeof document === "undefined") return;
  if (document.getElementById(STYLE_TAG_ID)) {
    stylesInjected = true;
    return;
  }
  const style = document.createElement("style");
  style.id = STYLE_TAG_ID;
  style.textContent = RICH_TOOLTIP_CSS;
  document.head.appendChild(style);
  stylesInjected = true;
}

function ensurePointerTracker(): void {
  if (pointerTrackerInstalled || typeof window === "undefined") return;
  window.addEventListener(
    "pointerdown",
    () => {
      lastPointerDownAt = Date.now();
    },
    true,
  );
  pointerTrackerInstalled = true;
}

function isFocusVisible(el: HTMLElement): boolean {
  try {
    if (el.matches(":focus-visible")) return true;
  } catch {
    // Fallback below if :focus-visible selector is unsupported
  }
  return Date.now() - lastPointerDownAt > 250;
}

function isEditableElement(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable;
}

function resolveEntry(idOrEntry: string | TooltipEntry): TooltipEntry | undefined {
  return typeof idOrEntry === "string" ? getTooltipEntry(idOrEntry) : idOrEntry;
}

// =============================================================================
// 4. Context & Provider
// =============================================================================

interface RichTooltipContextValue {
  hasProvider: boolean;
  onOpenGuide?: (chapterId: string) => void;
  warmUpMs: number;
  handoffWindowMs: number;
}

const RichTooltipContext = createContext<RichTooltipContextValue>({
  hasProvider: false,
  onOpenGuide: undefined,
  warmUpMs: TOOLTIP_WARMUP_MS,
  handoffWindowMs: TOOLTIP_HANDOFF_WINDOW_MS,
});

export interface RichTooltipProviderProps {
  children: ReactNode;
  onOpenGuide?: (chapterId: string) => void;
  warmUpMs?: number;
  handoffWindowMs?: number;
}

/**
 * Optional root provider that supplies a default `onOpenGuide` handler and hosts a
 * single shared portal for all `<RichTooltip>` wrappers and `useRichTooltip()` hooks.
 */
export function RichTooltipProvider({
  children,
  onOpenGuide,
  warmUpMs = TOOLTIP_WARMUP_MS,
  handoffWindowMs = TOOLTIP_HANDOFF_WINDOW_MS,
}: RichTooltipProviderProps) {
  useEffect(() => {
    ensureRichTooltipStyles();
    ensurePointerTracker();
  }, []);

  const ctx = useMemo<RichTooltipContextValue>(
    () => ({ hasProvider: true, onOpenGuide, warmUpMs, handoffWindowMs }),
    [onOpenGuide, warmUpMs, handoffWindowMs],
  );

  return (
    <RichTooltipContext.Provider value={ctx}>
      {children}
      <RichTooltipPortalHost defaultOnOpenGuide={onOpenGuide} />
    </RichTooltipContext.Provider>
  );
}

// =============================================================================
// 5. Floating Tooltip Portal Surface
// =============================================================================

function RichTooltipPortalHost({
  defaultOnOpenGuide,
  ownerFilter,
}: {
  defaultOnOpenGuide?: (chapterId: string) => void;
  ownerFilter?: string;
}) {
  const active = useSyncExternalStore(
    richTooltipCoordinator.subscribe,
    richTooltipCoordinator.getSnapshot,
    () => null,
  );

  const tipRef = useRef<HTMLDivElement | null>(null);
  const posRef = useRef<ComputedTooltipPosition | null>(null);
  const shouldShow = active !== null && (!ownerFilter || active.ownerId === ownerFilter);
  const openGuide = active?.onOpenGuide ?? defaultOnOpenGuide;

  const reposition = useCallback(() => {
    const el = tipRef.current;
    if (!active || !el || typeof window === "undefined") return;
    if (!active.anchorEl.isConnected) {
      richTooltipCoordinator.closeNow(active.ownerId);
      return;
    }
    const anchorRect = active.anchorEl.getBoundingClientRect();
    const tipRect = el.getBoundingClientRect();
    const computed = computeTooltipPosition(
      anchorRect,
      { width: tipRect.width || 240, height: tipRect.height || 72 },
      { width: window.innerWidth, height: window.innerHeight },
      active.placement,
    );
    posRef.current = computed;
    el.style.left = `${computed.left}px`;
    el.style.top = `${computed.top}px`;
    el.dataset.placement = computed.placement;

    const arrowEl = el.querySelector<HTMLElement>(".fs-rich-tip-arrow");
    if (arrowEl) {
      if (computed.placement === "top" || computed.placement === "bottom") {
        arrowEl.style.left = `${computed.arrowOffset}px`;
        arrowEl.style.top = "";
      } else {
        arrowEl.style.top = `${computed.arrowOffset}px`;
        arrowEl.style.left = "";
      }
    }
  }, [active]);

  useLayoutEffect(() => {
    if (!shouldShow) return;
    ensureRichTooltipStyles();
    reposition();
  }, [shouldShow, reposition]);

  useEffect(() => {
    if (!shouldShow || !active || typeof window === "undefined") return;

    const onViewportChange = () => reposition();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        richTooltipCoordinator.closeNow();
        return;
      }
      const wantsGuide = e.key === "F1" || (e.key === "?" && !isEditableElement(e.target));
      if (wantsGuide && active.entry.guideSection && openGuide) {
        e.preventDefault();
        e.stopPropagation();
        const section = active.entry.guideSection;
        richTooltipCoordinator.closeNow();
        openGuide(section);
      }
    };

    window.addEventListener("resize", onViewportChange);
    window.addEventListener("scroll", onViewportChange, true);
    window.addEventListener("keydown", onKeyDown, true);
    return () => {
      window.removeEventListener("resize", onViewportChange);
      window.removeEventListener("scroll", onViewportChange, true);
      window.removeEventListener("keydown", onKeyDown, true);
    };
  }, [shouldShow, active, openGuide, reposition]);

  if (!shouldShow || !active || typeof document === "undefined") return null;

  const isMac = isMacPlatform();
  const rawShortcut = active.shortcutOverride ?? active.entry.shortcut;
  const formattedShortcut = rawShortcut ? formatTooltipShortcut(rawShortcut, isMac) : undefined;
  const guideSection = active.entry.guideSection;

  return createPortal(
    <div
      ref={tipRef}
      id={active.tooltipDomId}
      role="tooltip"
      className="fs-rich-tip"
      data-testid={`rich-tooltip-${active.entry.id}`}
      data-placement={active.placement}
      data-handoff={active.handoff ? "true" : "false"}
      style={{ left: posRef.current?.left ?? -9999, top: posRef.current?.top ?? -9999 }}
      onMouseEnter={() => richTooltipCoordinator.cancelClose()}
      onMouseLeave={() => richTooltipCoordinator.scheduleClose(active.ownerId)}
      onPointerDown={(e) => e.stopPropagation()}
    >
      <span className="fs-rich-tip-arrow" aria-hidden="true" />

      <div className="fs-rich-tip-head">
        <span className="fs-rich-tip-title">{active.entry.title}</span>
        {formattedShortcut && <kbd className="fs-rich-tip-kbd">{formattedShortcut}</kbd>}
      </div>

      <p className="fs-rich-tip-summary">{active.entry.summary}</p>

      {active.entry.howTo && <p className="fs-rich-tip-howto">{active.entry.howTo}</p>}

      {active.entry.illustratorHint && <p className="fs-rich-tip-hint">{active.entry.illustratorHint}</p>}

      {active.disabledReason && <div className="fs-rich-tip-disabled">{active.disabledReason}</div>}

      {guideSection && openGuide && (
        <div className="fs-rich-tip-foot">
          <button
            type="button"
            className="fs-rich-tip-guide-btn"
            onClick={(e) => {
              e.stopPropagation();
              richTooltipCoordinator.closeNow();
              openGuide(guideSection);
            }}
          >
            <span>Learn more →</span>
          </button>
          <span className="fs-rich-tip-guide-key" aria-hidden="true">
            F1
          </span>
        </div>
      )}
    </div>,
    document.body,
  );
}

// =============================================================================
// 6. Declarative <RichTooltip> Component Wrapper
// =============================================================================

export interface RichTooltipProps {
  /** Canonical ID in `TOOLTIP_CATALOG` (or alias). */
  id: string;
  /** Optional explicit entry override (takes precedence over catalog lookup). */
  entry?: TooltipEntry;
  /** Preferred side relative to the wrapped control. Defaults to `"bottom"`. */
  placement?: TooltipPlacement;
  /** Callback invoked when the user clicks "Learn more →" or presses F1 / ?. */
  onOpenGuide?: (chapterId: string) => void;
  /** Optional shortcut label override. */
  shortcut?: string;
  /** Suppress tooltip display entirely. */
  disabled?: boolean;
  /** Shown inside the tooltip to explain why a control is currently disabled. */
  disabledReason?: string;
  /** Override the default 320 ms cold hover warm-up delay. */
  openDelayMs?: number;
  /** Override the default 400 ms instant sibling handoff window. */
  handoffWindowMs?: number;
  /** Force a `<span className="fs-rich-tip-disabled-wrap">` wrapper instead of cloning. */
  wrapper?: boolean;
  children: ReactNode;
}

type CloneableProps = HTMLAttributes<HTMLElement> & {
  disabled?: boolean;
  "aria-describedby"?: string;
};

/**
 * Declarative wrapper that gives any FigSmith icon button Figma-grade hover &
 * `:focus-visible` explanations with zero layout impact.
 */
export function RichTooltip({
  id,
  entry: entryOverride,
  placement = "bottom",
  onOpenGuide,
  shortcut,
  disabled = false,
  disabledReason,
  openDelayMs,
  handoffWindowMs,
  wrapper = false,
  children,
}: RichTooltipProps) {
  const ctx = useContext(RichTooltipContext);
  const reactId = useId();
  const ownerId = `rt-${reactId}`;
  const tooltipDomId = `fs-tip-${reactId.replace(/:/g, "")}`;

  const entry = entryOverride ?? getTooltipEntry(id);
  const effectiveOnOpenGuide = onOpenGuide ?? ctx.onOpenGuide;
  const effectiveWarmUp = openDelayMs ?? ctx.warmUpMs;
  const effectiveHandoff = handoffWindowMs ?? ctx.handoffWindowMs;

  const active = useSyncExternalStore(
    richTooltipCoordinator.subscribe,
    richTooltipCoordinator.getSnapshot,
    () => null,
  );
  const isOpen = active?.ownerId === ownerId;

  useEffect(() => {
    ensureRichTooltipStyles();
    ensurePointerTracker();
    return () => {
      richTooltipCoordinator.closeNow(ownerId);
    };
  }, [ownerId]);

  useEffect(() => {
    if (disabled && isOpen) {
      richTooltipCoordinator.closeNow(ownerId);
    }
  }, [disabled, isOpen, ownerId]);

  const openFor = useCallback(
    (anchorEl: HTMLElement, immediate: boolean) => {
      if (disabled || !entry) return;
      richTooltipCoordinator.requestOpen({
        ownerId,
        tooltipDomId,
        entry,
        anchorEl,
        placement,
        shortcutOverride: shortcut,
        disabledReason,
        onOpenGuide: effectiveOnOpenGuide,
        immediate,
        warmUpMs: effectiveWarmUp,
        handoffWindowMs: effectiveHandoff,
      });
    },
    [
      disabled,
      entry,
      ownerId,
      tooltipDomId,
      placement,
      shortcut,
      disabledReason,
      effectiveOnOpenGuide,
      effectiveWarmUp,
      effectiveHandoff,
    ],
  );

  const handleMouseEnter = useCallback(
    (e: MouseEvent<HTMLElement>) => {
      openFor(e.currentTarget, false);
    },
    [openFor],
  );

  const handleMouseLeave = useCallback(() => {
    richTooltipCoordinator.scheduleClose(ownerId);
  }, [ownerId]);

  const handleFocus = useCallback(
    (e: FocusEvent<HTMLElement>) => {
      if (isFocusVisible(e.currentTarget)) {
        openFor(e.currentTarget, true);
      }
    },
    [openFor],
  );

  const handleBlur = useCallback(() => {
    richTooltipCoordinator.closeNow(ownerId);
  }, [ownerId]);

  const handlePointerDown = useCallback(() => {
    richTooltipCoordinator.closeNow(ownerId);
  }, [ownerId]);

  const handleKeyDown = useCallback(
    (e: ReactKeyboardEvent<HTMLElement>) => {
      if (e.key === "Escape" && isOpen) {
        richTooltipCoordinator.closeNow(ownerId);
      }
    },
    [isOpen, ownerId],
  );

  if (!entry || disabled) {
    return <>{children}</>;
  }

  const standaloneHost = !ctx.hasProvider ? (
    <RichTooltipPortalHost ownerFilter={ownerId} defaultOnOpenGuide={effectiveOnOpenGuide} />
  ) : null;

  const canClone = isValidElement<CloneableProps>(children) && children.type !== Fragment;
  const childDisabled = canClone ? Boolean((children as ReactElement<CloneableProps>).props.disabled) : false;

  if (!canClone || wrapper || childDisabled) {
    return (
      <>
        <span
          className="fs-rich-tip-disabled-wrap"
          aria-describedby={isOpen ? tooltipDomId : undefined}
          onMouseEnter={handleMouseEnter}
          onMouseLeave={handleMouseLeave}
          onFocus={handleFocus}
          onBlur={handleBlur}
          onPointerDown={handlePointerDown}
          onKeyDown={handleKeyDown}
        >
          {children}
        </span>
        {standaloneHost}
      </>
    );
  }

  const child = children as ReactElement<CloneableProps>;
  const prevDescribedBy = child.props["aria-describedby"];
  const mergedDescribedBy = isOpen
    ? prevDescribedBy
      ? `${prevDescribedBy} ${tooltipDomId}`
      : tooltipDomId
    : prevDescribedBy;

  const cloned = cloneElement(child, {
    "aria-describedby": mergedDescribedBy,
    onMouseEnter: (e: MouseEvent<HTMLElement>) => {
      child.props.onMouseEnter?.(e);
      handleMouseEnter(e);
    },
    onMouseLeave: (e: MouseEvent<HTMLElement>) => {
      child.props.onMouseLeave?.(e);
      handleMouseLeave();
    },
    onFocus: (e: FocusEvent<HTMLElement>) => {
      child.props.onFocus?.(e);
      handleFocus(e);
    },
    onBlur: (e: FocusEvent<HTMLElement>) => {
      child.props.onBlur?.(e);
      handleBlur();
    },
    onPointerDown: (e: PointerEvent<HTMLElement>) => {
      child.props.onPointerDown?.(e);
      handlePointerDown();
    },
    onKeyDown: (e: ReactKeyboardEvent<HTMLElement>) => {
      child.props.onKeyDown?.(e);
      handleKeyDown(e);
    },
  });

  return (
    <>
      {cloned}
      {standaloneHost}
    </>
  );
}

// =============================================================================
// 7. Imperative & Multi-Control Hook (`useRichTooltip`)
// =============================================================================

export interface RichTooltipBindOptions {
  placement?: TooltipPlacement;
  shortcut?: string;
  disabled?: boolean;
  disabledReason?: string;
  onOpenGuide?: (chapterId: string) => void;
  openDelayMs?: number;
  handoffWindowMs?: number;
}

export interface RichTooltipTriggerProps {
  "aria-describedby"?: string;
  onMouseEnter: (e: MouseEvent<HTMLElement>) => void;
  onMouseLeave: () => void;
  onFocus: (e: FocusEvent<HTMLElement>) => void;
  onBlur: () => void;
  onPointerDown: () => void;
  onKeyDown: (e: ReactKeyboardEvent<HTMLElement>) => void;
}

export interface RichTooltipController {
  /** Spread onto any toolbar button: `<button {...tip.bind("select", "bottom")}>`. */
  bind: (
    idOrEntry: string | TooltipEntry,
    placementOrOptions?: TooltipPlacement | RichTooltipBindOptions,
  ) => RichTooltipTriggerProps;
  /** Imperatively show a rich tooltip anchored to any element. */
  show: (
    anchorEl: HTMLElement,
    idOrEntry: string | TooltipEntry,
    placementOrOptions?: TooltipPlacement | (RichTooltipBindOptions & { immediate?: boolean }),
  ) => void;
  /** Hide the active tooltip (immediately or after a short grace period). */
  hide: (immediate?: boolean) => void;
  /** ID of the currently visible tooltip entry, if any. */
  activeId: string | null;
  /** Whether any tooltip owned by this hook is currently open. */
  isOpen: boolean;
}

export interface SingleRichTooltipHandle {
  triggerProps: RichTooltipTriggerProps;
  show: (anchorEl: HTMLElement, immediate?: boolean) => void;
  hide: (immediate?: boolean) => void;
  isOpen: boolean;
  tooltipId: string;
  entry: TooltipEntry | undefined;
}

export function useRichTooltip(): RichTooltipController;
export function useRichTooltip(
  idOrEntry: string | TooltipEntry,
  options?: TooltipPlacement | RichTooltipBindOptions,
): SingleRichTooltipHandle;
export function useRichTooltip(
  idOrEntry?: string | TooltipEntry,
  options?: TooltipPlacement | RichTooltipBindOptions,
): RichTooltipController | SingleRichTooltipHandle {
  const ctx = useContext(RichTooltipContext);
  const hookId = useId();
  const ownerPrefix = `rt-hook-${hookId}`;

  const active = useSyncExternalStore(
    richTooltipCoordinator.subscribe,
    richTooltipCoordinator.getSnapshot,
    () => null,
  );

  useEffect(() => {
    ensureRichTooltipStyles();
    ensurePointerTracker();
    return () => {
      const current = richTooltipCoordinator.getSnapshot();
      if (current && current.ownerId.startsWith(ownerPrefix)) {
        richTooltipCoordinator.closeNow(current.ownerId);
      }
    };
  }, [ownerPrefix]);

  const normalizeOpts = (
    placementOrOptions?: TooltipPlacement | (RichTooltipBindOptions & { immediate?: boolean }),
  ): RichTooltipBindOptions & { immediate?: boolean } =>
    typeof placementOrOptions === "string" ? { placement: placementOrOptions } : (placementOrOptions ?? {});

  const show = useCallback(
    (
      anchorEl: HTMLElement,
      target: string | TooltipEntry,
      placementOrOptions?: TooltipPlacement | (RichTooltipBindOptions & { immediate?: boolean }),
    ) => {
      const opts = normalizeOpts(placementOrOptions);
      if (opts.disabled) return;
      const resolved = resolveEntry(target);
      if (!resolved) return;
      const ownerId = `${ownerPrefix}:${resolved.id}`;
      const tooltipDomId = `fs-tip-${hookId.replace(/:/g, "")}-${resolved.id}`;
      richTooltipCoordinator.requestOpen({
        ownerId,
        tooltipDomId,
        entry: resolved,
        anchorEl,
        placement: opts.placement ?? "bottom",
        shortcutOverride: opts.shortcut,
        disabledReason: opts.disabledReason,
        onOpenGuide: opts.onOpenGuide ?? ctx.onOpenGuide,
        immediate: opts.immediate ?? false,
        warmUpMs: opts.openDelayMs ?? ctx.warmUpMs,
        handoffWindowMs: opts.handoffWindowMs ?? ctx.handoffWindowMs,
      });
    },
    [ownerPrefix, hookId, ctx.onOpenGuide, ctx.warmUpMs, ctx.handoffWindowMs],
  );

  const hide = useCallback(
    (immediate = true) => {
      const current = richTooltipCoordinator.getSnapshot();
      if (!current || !current.ownerId.startsWith(ownerPrefix)) return;
      if (immediate) richTooltipCoordinator.closeNow(current.ownerId);
      else richTooltipCoordinator.scheduleClose(current.ownerId);
    },
    [ownerPrefix],
  );

  const bind = useCallback(
    (
      target: string | TooltipEntry,
      placementOrOptions?: TooltipPlacement | RichTooltipBindOptions,
    ): RichTooltipTriggerProps => {
      const opts = normalizeOpts(placementOrOptions);
      const resolved = resolveEntry(target);
      const itemId = resolved?.id ?? (typeof target === "string" ? target : "custom");
      const ownerId = `${ownerPrefix}:${itemId}`;
      const tooltipDomId = `fs-tip-${hookId.replace(/:/g, "")}-${itemId}`;
      const itemOpen = active?.ownerId === ownerId;

      return {
        "aria-describedby": itemOpen ? tooltipDomId : undefined,
        onMouseEnter: (e) => show(e.currentTarget, target, { ...opts, immediate: false }),
        onMouseLeave: () => richTooltipCoordinator.scheduleClose(ownerId),
        onFocus: (e) => {
          if (isFocusVisible(e.currentTarget)) {
            show(e.currentTarget, target, { ...opts, immediate: true });
          }
        },
        onBlur: () => richTooltipCoordinator.closeNow(ownerId),
        onPointerDown: () => richTooltipCoordinator.closeNow(ownerId),
        onKeyDown: (e) => {
          if (e.key === "Escape" && itemOpen) {
            richTooltipCoordinator.closeNow(ownerId);
          }
        },
      };
    },
    [ownerPrefix, hookId, active?.ownerId, show],
  );

  if (idOrEntry !== undefined) {
    const resolved = resolveEntry(idOrEntry);
    const itemId = resolved?.id ?? (typeof idOrEntry === "string" ? idOrEntry : "custom");
    const ownerId = `${ownerPrefix}:${itemId}`;
    const tooltipId = `fs-tip-${hookId.replace(/:/g, "")}-${itemId}`;
    const opts = normalizeOpts(options);
    return {
      triggerProps: bind(idOrEntry, opts),
      show: (anchorEl: HTMLElement, immediate = false) => show(anchorEl, idOrEntry, { ...opts, immediate }),
      hide,
      isOpen: active?.ownerId === ownerId,
      tooltipId,
      entry: resolved,
    };
  }

  const isOwnedOpen = Boolean(active && active.ownerId.startsWith(ownerPrefix));
  return {
    bind,
    show,
    hide,
    activeId: isOwnedOpen && active ? active.entry.id : null,
    isOpen: isOwnedOpen,
  };
}
