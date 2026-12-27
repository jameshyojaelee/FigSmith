// Spatial Lasso-to-Prompt Region Highlight, Locked-Node Dimming & @copilot Comment Pins (Track B1).
// Bridges `apps/web/src/state/spatialScope.ts` (`LassoRegion`, `ScopedRunPolicy`, `CanvasCommentPin`)
// with Stage.tsx and PersonalAiDrawer.tsx.
import { Check, Lasso, Lock, MessageSquare, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useSyncExternalStore } from "react";
import { parentMap, worldBounds } from "../scene/geometry";
import type { Box, FigSmithDocV1, Id, Point } from "../scene/types";
import {
  buildCommentPinPromptEnvelope,
  buildScopedRunPolicy,
  createCommentPin,
  createLassoFromCommentPin,
  setCommentPinResolved,
  type CanvasCommentPin,
  type CreateCommentPinInput,
  type LassoRegion,
  type ScopedRunPolicy,
  type ScopedRunPolicyOptions,
} from "../state/spatialScope";
import { docStore, studio } from "../state/studio";

export type SpatialScopeUiState = {
  region: LassoRegion | null;
  policy: ScopedRunPolicy | null;
  pins: CanvasCommentPin[];
  activePinId: Id | null;
  lassoDrawMode: boolean;
};

let scopeState: SpatialScopeUiState = {
  region: null,
  policy: null,
  pins: [],
  activePinId: null,
  lassoDrawMode: false,
};

const scopeListeners = new Set<() => void>();
function notifyScope() {
  scopeListeners.forEach((fn) => fn());
}

// Auto-clear spatial scope on document switch (clearAll) or document revision change (clear stale policy/region)
let lastScopeDocId = docStore.doc.documentId;
let lastScopeRev = docStore.rev;
docStore.subscribe(() => {
  const curDocId = docStore.doc.documentId;
  const curRev = docStore.rev;
  if (curDocId !== lastScopeDocId) {
    lastScopeDocId = curDocId;
    lastScopeRev = curRev;
    if (
      scopeState.region ||
      scopeState.policy ||
      scopeState.pins.length > 0 ||
      scopeState.activePinId ||
      scopeState.lassoDrawMode
    ) {
      scopeState = { region: null, policy: null, pins: [], activePinId: null, lassoDrawMode: false };
      notifyScope();
    }
  } else if (curRev !== lastScopeRev) {
    lastScopeRev = curRev;
    if (scopeState.region || scopeState.policy || scopeState.lassoDrawMode) {
      scopeState = { ...scopeState, region: null, policy: null, lassoDrawMode: false };
      notifyScope();
    }
  }
});

export const spatialScopeStore = {
  get: (): SpatialScopeUiState => scopeState,
  subscribe(fn: () => void): () => void {
    scopeListeners.add(fn);
    return () => scopeListeners.delete(fn);
  },
  setRegion(
    doc: FigSmithDocV1,
    region: LassoRegion,
    options?: ScopedRunPolicyOptions,
  ): ScopedRunPolicy {
    const policy = buildScopedRunPolicy(doc, region, options);
    scopeState = { ...scopeState, region, policy, lassoDrawMode: false };
    notifyScope();
    return policy;
  },
  refreshPolicy(doc: FigSmithDocV1): ScopedRunPolicy | null {
    if (!scopeState.region) return null;
    const policy = buildScopedRunPolicy(doc, scopeState.region);
    scopeState = { ...scopeState, policy };
    notifyScope();
    return policy;
  },
  clearRegion(): void {
    if (!scopeState.region && !scopeState.policy) return;
    scopeState = { ...scopeState, region: null, policy: null };
    notifyScope();
  },
  setLassoDrawMode(lassoDrawMode: boolean): void {
    scopeState = { ...scopeState, lassoDrawMode };
    notifyScope();
  },
  addPin(input: CreateCommentPinInput): CanvasCommentPin {
    const pin = createCommentPin(input);
    scopeState = {
      ...scopeState,
      pins: [...scopeState.pins.filter((p) => p.id !== pin.id), pin],
      activePinId: pin.id,
    };
    notifyScope();
    return pin;
  },
  togglePinResolved(pinId: Id): void {
    scopeState = {
      ...scopeState,
      pins: scopeState.pins.map((p) =>
        p.id === pinId ? setCommentPinResolved(p, !p.resolved) : p,
      ),
    };
    notifyScope();
  },
  removePin(pinId: Id): void {
    scopeState = {
      ...scopeState,
      pins: scopeState.pins.filter((p) => p.id !== pinId),
      activePinId: scopeState.activePinId === pinId ? null : scopeState.activePinId,
    };
    notifyScope();
  },
  setActivePin(activePinId: Id | null): void {
    scopeState = { ...scopeState, activePinId };
    notifyScope();
  },
  clearAll(): void {
    scopeState = { region: null, policy: null, pins: [], activePinId: null, lassoDrawMode: false };
    notifyScope();
  },
  scopeToPinAndOpenCopilot(doc: FigSmithDocV1, pin: CanvasCommentPin, padMm = 10): string {
    const region = createLassoFromCommentPin(doc, pin, padMm);
    const policy = buildScopedRunPolicy(doc, region);
    scopeState = { ...scopeState, region, policy, activePinId: pin.id };
    notifyScope();
    const env = buildCommentPinPromptEnvelope(doc, pin, padMm);
    studio.set({ aiDrawerOpen: true, aiDrawerMode: "build" });
    return env.promptText;
  },
};

export function useSpatialScope(): SpatialScopeUiState {
  return useSyncExternalStore(spatialScopeStore.subscribe, spatialScopeStore.get);
}

/** Pure helper returning locked node boxes and region summary for rendering & unit tests. */
export function buildSpatialOverlayGeometry(
  doc: FigSmithDocV1,
  policy: ScopedRunPolicy | null,
): {
  lockedBoxes: Array<{ id: Id; bounds: Box }>;
  editableBoxes: Array<{ id: Id; bounds: Box }>;
} {
  if (!policy) return { lockedBoxes: [], editableBoxes: [] };
  const pm = parentMap(doc);
  const lockedBoxes: Array<{ id: Id; bounds: Box }> = [];
  const editableBoxes: Array<{ id: Id; bounds: Box }> = [];
  for (const id of policy.lockedNodeIds) {
    const b = worldBounds(doc, id, pm);
    if (b && b.w > 0 && b.h > 0) lockedBoxes.push({ id, bounds: b });
  }
  for (const id of policy.editableNodeIds) {
    const b = worldBounds(doc, id, pm);
    if (b && b.w > 0 && b.h > 0) editableBoxes.push({ id, bounds: b });
  }
  return { lockedBoxes, editableBoxes };
}

/** SVG overlay layer mounted inside Stage's `<svg>` for lasso boundary, locked-node dimming, and pin anchors. */
export function SpatialPromptSvgLayer({
  doc,
  region,
  policy,
  pins,
  activePinId,
  toScreen,
  onSelectPin,
}: {
  doc: FigSmithDocV1;
  region: LassoRegion | null;
  policy: ScopedRunPolicy | null;
  pins: readonly CanvasCommentPin[];
  activePinId: Id | null;
  toScreen: (p: Point) => [number, number];
  onSelectPin?: (pinId: Id) => void;
}) {
  if (!region && pins.length === 0) return null;
  const { lockedBoxes } = buildSpatialOverlayGeometry(doc, policy);

  return (
    <g className="spatial-prompt-svg-layer" data-testid="spatial-prompt-svg-layer">
      {/* Locked-node dimming masks for nodes outside ScopedRunPolicy */}
      {lockedBoxes.map(({ id, bounds }) => {
        const [x0, y0] = toScreen([bounds.x, bounds.y]);
        const [x1, y1] = toScreen([bounds.x + bounds.w, bounds.y + bounds.h]);
        return (
          <g key={`lock-${id}`} data-testid={`spatial-locked-node-${id}`}>
            <rect
              x={x0 - 1}
              y={y0 - 1}
              width={Math.max(4, x1 - x0 + 2)}
              height={Math.max(4, y1 - y0 + 2)}
              rx={3}
              fill="#0F172A"
              fillOpacity={0.34}
              stroke="#64748B"
              strokeOpacity={0.45}
              strokeWidth={1}
              strokeDasharray="2 3"
            />
          </g>
        );
      })}

      {/* Active Lasso-to-Prompt region boundary */}
      {region &&
        (region.kind === "rect" ? (
          (() => {
            const [x0, y0] = toScreen([region.rect.x, region.rect.y]);
            const [x1, y1] = toScreen([region.rect.x + region.rect.w, region.rect.y + region.rect.h]);
            const rx = Math.min(x0, x1);
            const ry = Math.min(y0, y1);
            const rw = Math.abs(x1 - x0);
            const rh = Math.abs(y1 - y0);
            return (
              <g data-testid="spatial-lasso-rect">
                <rect
                  x={rx}
                  y={ry}
                  width={Math.max(4, rw)}
                  height={Math.max(4, rh)}
                  rx={5}
                  fill="#10B981"
                  fillOpacity={0.08}
                  stroke="#10B981"
                  strokeWidth={1.75}
                  strokeDasharray="6 3"
                />
                <text
                  x={rx + 4}
                  y={Math.max(12, ry - 6)}
                  fontSize={10}
                  fontWeight={600}
                  fill="#10B981"
                  style={{ fontFamily: "var(--mono)" }}
                >
                  {region.label || "Scoped Region"}
                  {policy ? ` · ${policy.editableNodeIds.length} editable / ${policy.lockedNodeIds.length} locked` : ""}
                </text>
              </g>
            );
          })()
        ) : (
          (() => {
            const ptsStr = region.points.map((pt) => toScreen([pt.x, pt.y]).join(",")).join(" ");
            const anchor = region.points[0] ? toScreen([region.points[0].x, region.points[0].y]) : [10, 16];
            return (
              <g data-testid="spatial-lasso-polygon">
                <polygon
                  points={ptsStr}
                  fill="#10B981"
                  fillOpacity={0.09}
                  stroke="#10B981"
                  strokeWidth={1.75}
                  strokeDasharray="6 3"
                />
                <text
                  x={anchor[0] + 4}
                  y={Math.max(12, anchor[1] - 6)}
                  fontSize={10}
                  fontWeight={600}
                  fill="#10B981"
                  style={{ fontFamily: "var(--mono)" }}
                >
                  {region.label || "Polygon Lasso"}
                  {policy ? ` · ${policy.editableNodeIds.length} editable / ${policy.lockedNodeIds.length} locked` : ""}
                </text>
              </g>
            );
          })()
        ))}

      {/* Canvas-anchored @copilot & review comment pins */}
      {pins.map((pin) => {
        const [sx, sy] = toScreen([pin.xMm, pin.yMm]);
        const active = pin.id === activePinId;
        const fill = pin.resolved ? "#64748B" : pin.mentionsCopilot ? "var(--accent)" : "#3B82F6";
        return (
          <g
            key={`pin-${pin.id}`}
            data-testid={`spatial-comment-pin-${pin.id}`}
            style={{ pointerEvents: "auto", cursor: "pointer" }}
            onClick={(e) => {
              e.stopPropagation();
              onSelectPin?.(pin.id);
            }}
          >
            <circle
              cx={sx}
              cy={sy}
              r={active ? 10 : 8}
              fill={fill}
              stroke="#FFFFFF"
              strokeWidth={active ? 2.2 : 1.5}
              opacity={pin.resolved ? 0.65 : 1}
            />
            <text
              x={sx}
              y={sy + 3.5}
              textAnchor="middle"
              fontSize={9}
              fontWeight={700}
              fill="#FFFFFF"
              style={{ fontFamily: "var(--mono)" }}
            >
              {pin.resolved ? "✓" : pin.mentionsCopilot ? "@" : "#"}
            </text>
          </g>
        );
      })}
    </g>
  );
}

export interface SpatialPromptOverlayProps {
  doc: FigSmithDocV1;
  region?: LassoRegion | null;
  policy?: ScopedRunPolicy | null;
  pins?: readonly CanvasCommentPin[];
  activePinId?: Id | null;
  onClearRegion?: () => void;
  onAskCopilot?: (promptText?: string) => void;
}

/** Floating Spatial Scope HUD badge + active @copilot comment pin popover. */
export function SpatialPromptOverlay(props: SpatialPromptOverlayProps) {
  const storeState = useSpatialScope();
  const region = props.region !== undefined ? props.region : storeState.region;
  const policy = props.policy !== undefined ? props.policy : storeState.policy;
  const pins = props.pins ?? storeState.pins;
  const activePinId = props.activePinId !== undefined ? props.activePinId : storeState.activePinId;
  const activePin = activePinId ? pins.find((p) => p.id === activePinId) ?? null : null;
  const onClearRef = useRef(props.onClearRegion);
  onClearRef.current = props.onClearRegion;

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      const target = e.target as HTMLElement | null;
      if (target && (target.isContentEditable || target.tagName === "INPUT" || target.tagName === "TEXTAREA")) {
        return;
      }
      const cur = spatialScopeStore.get();
      if (cur.lassoDrawMode) {
        e.preventDefault();
        docStore.preview(null);
        spatialScopeStore.setLassoDrawMode(false);
      } else if (activePinId) {
        e.preventDefault();
        docStore.preview(null);
        spatialScopeStore.setActivePin(null);
      } else if (region) {
        e.preventDefault();
        docStore.preview(null);
        if (onClearRef.current) onClearRef.current();
        else spatialScopeStore.clearRegion();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      docStore.preview(null);
    };
  }, [activePinId, region]);

  if (!region && !activePin && pins.length === 0) return null;

  const clearRegion = () => {
    if (props.onClearRegion) props.onClearRegion();
    else spatialScopeStore.clearRegion();
  };

  return (
    <div
      className="spatial-prompt-hud"
      data-testid="spatial-prompt-overlay"
      onPointerDown={(e) => e.stopPropagation()}
      style={{
        position: "absolute",
        top: 12,
        left: 12,
        zIndex: 22,
        display: "flex",
        flexDirection: "column",
        gap: 8,
        maxWidth: 340,
        fontFamily: "var(--ui)",
      }}
    >
      {region && policy && (
        <div
          role="region"
          aria-label="Spatial Scope Lock"
          data-testid="spatial-scope-pill"
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            padding: "7px 10px",
            borderRadius: 10,
            background: "var(--panel)",
            border: "1px solid rgba(16, 185, 129, 0.45)",
            boxShadow: "var(--shadow)",
            fontSize: 11.5,
          }}
        >
          <Lasso size={13} style={{ color: "#10B981", flexShrink: 0 }} />
          <div style={{ display: "flex", flexDirection: "column", gap: 2, minWidth: 0, flex: 1 }}>
            <strong className="truncate">{region.label || "Lasso-to-Prompt Scope"}</strong>
            <span className="mono muted" style={{ fontSize: 10.5 }}>
              {policy.editableNodeIds.length} editable · <Lock size={9} style={{ display: "inline" }} />{" "}
              {policy.lockedNodeIds.length} locked
            </span>
          </div>
          <button
            type="button"
            className="primary xs"
            data-testid="spatial-scope-copilot-btn"
            onClick={() => {
              if (props.onAskCopilot) props.onAskCopilot();
              else studio.set({ aiDrawerOpen: true, aiDrawerMode: "build" });
            }}
          >
            <Sparkles size={11} />
            Copilot
          </button>
          <button
            type="button"
            className="icon xs"
            aria-label="Clear spatial scope"
            data-testid="spatial-scope-clear-btn"
            onClick={clearRegion}
          >
            <X size={12} />
          </button>
        </div>
      )}

      {activePin && (
        <div
          role="region"
          aria-label="Canvas comment pin"
          data-testid="spatial-comment-pin-card"
          style={{
            display: "flex",
            flexDirection: "column",
            gap: 6,
            padding: "9px 11px",
            borderRadius: 10,
            background: "var(--panel)",
            border: "1px solid var(--rim)",
            boxShadow: "var(--shadow)",
            fontSize: 11.5,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <MessageSquare size={12} style={{ color: activePin.mentionsCopilot ? "var(--accent)" : "var(--sub)" }} />
            <strong>{activePin.author}</strong>
            {activePin.mentionsCopilot && (
              <span className="tag" style={{ fontSize: 10 }}>
                @copilot
              </span>
            )}
            {activePin.ruleCode && (
              <span className="tag mono" style={{ fontSize: 10 }}>
                {activePin.ruleCode}
              </span>
            )}
            <div style={{ flex: 1 }} />
            <button
              type="button"
              className="icon xs"
              aria-label="Close pin card"
              onClick={() => spatialScopeStore.setActivePin(null)}
            >
              <X size={11} />
            </button>
          </div>
          <p style={{ margin: 0, lineHeight: 1.4, color: "var(--text)" }}>{activePin.text}</p>
          <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <button
              type="button"
              className="primary xs"
              data-testid="spatial-pin-ask-copilot-btn"
              onClick={() => {
                const text = spatialScopeStore.scopeToPinAndOpenCopilot(props.doc, activePin);
                props.onAskCopilot?.(text);
              }}
            >
              <Sparkles size={10} />
              Scope &amp; Ask Copilot
            </button>
            <button
              type="button"
              className="secondary xs"
              data-testid="spatial-pin-resolve-btn"
              onClick={() => spatialScopeStore.togglePinResolved(activePin.id)}
            >
              <Check size={10} />
              {activePin.resolved ? "Reopen" : "Resolve"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
