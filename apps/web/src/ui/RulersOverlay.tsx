// Millimeter Rulers & Draggable Guides overlay for the FigSmith Studio viewport.
// Styled strictly in Editorial Terracotta & Warm Stone CSS variables.
import { useMemo, useRef, useState } from "react";
import { osiPlatform } from "../bridge/osiHost";

export const RULER_SIZE_PX = 20;
export const RULER_BASE_PX_PER_MM = 96 / 25.4;

export interface GuideLine {
  id: string;
  axis: "x" | "y";
  posMm: number;
}

export interface RulerCamera {
  cx: number;
  cy: number;
  zoom: number;
}

export interface RulerInterval {
  minorMm: number;
  majorMm: number;
  labelMm: number;
}

export interface RulerTick {
  mm: number;
  px: number;
  kind: "major" | "mid" | "minor";
  label?: string;
}

export interface GuideSnapResult {
  snappedMm: number;
  deltaMm: number;
  guide: GuideLine | null;
}

export interface RulersOverlayProps {
  camera: RulerCamera;
  cssW: number;
  cssH: number;
  artboard: { widthMm: number; heightMm: number };
  pointerMm: [number, number] | null;
  guides: readonly GuideLine[];
  onAddGuide?: (guide: GuideLine) => void;
  onUpdateGuide?: (id: string, posMm: number) => void;
  onRemoveGuide?: (id: string) => void;
  showGuides?: boolean;
  visible?: boolean;
  unitLabel?: string;
}

function roundMm(v: number): number {
  const r = Math.round(v * 100) / 100;
  return Object.is(r, -0) ? 0 : r;
}

/** Adaptive millimeter tick intervals (1 / 5 / 10 / 25 / 50 mm) based on zoom scale. */
export function chooseRulerInterval(pxPerMm: number): RulerInterval {
  if (pxPerMm >= 34) {
    return { minorMm: 0.2, majorMm: 1, labelMm: 1 };
  }
  if (pxPerMm >= 8) {
    return { minorMm: 1, majorMm: 5, labelMm: 5 };
  }
  if (pxPerMm >= 3.2) {
    return { minorMm: 1, majorMm: 10, labelMm: 10 };
  }
  if (pxPerMm >= 1.35) {
    return { minorMm: 5, majorMm: 25, labelMm: 25 };
  }
  return { minorMm: 10, majorMm: 50, labelMm: 50 };
}

export function worldToScreenCoord(mm: number, centerMm: number, pxPerMm: number, cssSize: number): number {
  return (mm - centerMm) * pxPerMm + cssSize / 2;
}

export function screenToWorldCoord(px: number, centerMm: number, pxPerMm: number, cssSize: number): number {
  return (px - cssSize / 2) / pxPerMm + centerMm;
}

/** Compute visible millimeter ticks for either the horizontal ('x') or vertical ('y') ruler. */
export function computeRulerTicks(
  axis: "x" | "y",
  camera: RulerCamera,
  cssSize: number,
  rulerOffsetPx = RULER_SIZE_PX,
): RulerTick[] {
  const pxPerMm = RULER_BASE_PX_PER_MM * Math.max(0.01, camera.zoom);
  const { minorMm, majorMm, labelMm } = chooseRulerInterval(pxPerMm);
  const center = axis === "x" ? camera.cx : camera.cy;

  const minMm = screenToWorldCoord(rulerOffsetPx, center, pxPerMm, cssSize);
  const maxMm = screenToWorldCoord(cssSize, center, pxPerMm, cssSize);
  const startIdx = Math.floor(minMm / minorMm);
  const endIdx = Math.ceil(maxMm / minorMm);

  const majorStepCount = Math.max(1, Math.round(majorMm / minorMm));
  const halfStepCount = majorStepCount >= 2 && majorStepCount % 2 === 0 ? majorStepCount / 2 : -1;
  const ticks: RulerTick[] = [];

  for (let i = startIdx; i <= endIdx; i++) {
    const mm = roundMm(i * minorMm);
    const px = worldToScreenCoord(mm, center, pxPerMm, cssSize);
    if (px < rulerOffsetPx - 1 || px > cssSize + 1) continue;
    const modMajor = ((i % majorStepCount) + majorStepCount) % majorStepCount;
    const isMajor = modMajor === 0;
    const isMid = !isMajor && halfStepCount > 0 && modMajor === halfStepCount;
    const tick: RulerTick = {
      mm,
      px,
      kind: isMajor ? "major" : isMid ? "mid" : "minor",
    };
    if (isMajor && Math.abs(mm % labelMm) < 1e-4) {
      tick.label = Number.isInteger(mm) ? String(mm) : mm.toFixed(1);
    }
    ticks.push(tick);
  }
  return ticks;
}

/**
 * Snap a millimeter coordinate to the nearest guide within `thresholdMm`.
 * Pass `axis` to filter a combined guides array, or omit `axis` when passing pre-filtered guides.
 */
export function snapToGuides(
  valMm: number,
  guides: readonly GuideLine[],
  thresholdMm: number,
  axis?: "x" | "y",
): GuideSnapResult {
  let bestGuide: GuideLine | null = null;
  let bestAbs = thresholdMm;

  for (const g of guides) {
    if (axis && g.axis !== axis) continue;
    const d = Math.abs(g.posMm - valMm);
    if (d <= bestAbs) {
      bestAbs = d;
      bestGuide = g;
    }
  }

  if (!bestGuide) {
    return { snappedMm: valMm, deltaMm: 0, guide: null };
  }
  return {
    snappedMm: bestGuide.posMm,
    deltaMm: roundMm(bestGuide.posMm - valMm),
    guide: bestGuide,
  };
}

type GuideDragState =
  | { kind: "new"; axis: "x" | "y"; posMm: number; screenPx: number }
  | { kind: "move"; id: string; axis: "x" | "y"; posMm: number; screenPx: number };

let guideSeq = 0;

export function RulersOverlay({
  camera,
  cssW,
  cssH,
  artboard,
  pointerMm,
  guides,
  onAddGuide,
  onUpdateGuide,
  onRemoveGuide,
  showGuides = true,
  visible = true,
  unitLabel = "mm",
}: RulersOverlayProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [dragging, setDragging] = useState<GuideDragState | null>(null);
  const [hoveredGuideId, setHoveredGuideId] = useState<string | null>(null);

  const pxPerMm = RULER_BASE_PX_PER_MM * Math.max(0.01, camera.zoom);

  const xTicks = useMemo(
    () => (visible && cssW > RULER_SIZE_PX ? computeRulerTicks("x", camera, cssW, RULER_SIZE_PX) : []),
    [visible, camera, cssW],
  );
  const yTicks = useMemo(
    () => (visible && cssH > RULER_SIZE_PX ? computeRulerTicks("y", camera, cssH, RULER_SIZE_PX) : []),
    [visible, camera, cssH],
  );

  if (!visible || cssW <= RULER_SIZE_PX || cssH <= RULER_SIZE_PX) return null;

  const abLeftPx = worldToScreenCoord(0, camera.cx, pxPerMm, cssW);
  const abRightPx = worldToScreenCoord(artboard.widthMm, camera.cx, pxPerMm, cssW);
  const abTopPx = worldToScreenCoord(0, camera.cy, pxPerMm, cssH);
  const abBottomPx = worldToScreenCoord(artboard.heightMm, camera.cy, pxPerMm, cssH);

  const cursorXPx = pointerMm ? worldToScreenCoord(pointerMm[0], camera.cx, pxPerMm, cssW) : null;
  const cursorYPx = pointerMm ? worldToScreenCoord(pointerMm[1], camera.cy, pxPerMm, cssH) : null;

  const clientToLocal = (e: { clientX: number; clientY: number }): [number, number] => {
    const rect = hostRef.current?.getBoundingClientRect();
    if (!rect) return [e.clientX, e.clientY];
    return [e.clientX - rect.left, e.clientY - rect.top];
  };

  const startNewGuide = (axis: "x" | "y") => (e: React.PointerEvent) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    (e.currentTarget as Element).setPointerCapture?.(e.pointerId);
    const [lx, ly] = clientToLocal(e);
    const px = axis === "x" ? lx : ly;
    const posMm = roundMm(
      axis === "x"
        ? screenToWorldCoord(lx, camera.cx, pxPerMm, cssW)
        : screenToWorldCoord(ly, camera.cy, pxPerMm, cssH),
    );
    setDragging({ kind: "new", axis, posMm, screenPx: px });
  };

  const startMoveGuide = (g: GuideLine) => (e: React.PointerEvent) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    (e.currentTarget as Element).setPointerCapture?.(e.pointerId);
    const [lx, ly] = clientToLocal(e);
    const px = g.axis === "x" ? lx : ly;
    setDragging({ kind: "move", id: g.id, axis: g.axis, posMm: g.posMm, screenPx: px });
  };

  const handleDragMove = (e: React.PointerEvent) => {
    if (!dragging) return;
    e.preventDefault();
    e.stopPropagation();
    const [lx, ly] = clientToLocal(e);
    const px = dragging.axis === "x" ? lx : ly;
    let posMm =
      dragging.axis === "x"
        ? screenToWorldCoord(lx, camera.cx, pxPerMm, cssW)
        : screenToWorldCoord(ly, camera.cy, pxPerMm, cssH);
    if (e.shiftKey) {
      posMm = Math.round(posMm);
    }
    const rounded = roundMm(posMm);
    setDragging({ ...dragging, posMm: rounded, screenPx: px });
    if (dragging.kind === "move") {
      onUpdateGuide?.(dragging.id, rounded);
    }
  };

  const handleDragEnd = (e: React.PointerEvent) => {
    if (!dragging) return;
    e.preventDefault();
    e.stopPropagation();
    const d = dragging;
    setDragging(null);

    if (d.kind === "new") {
      // Only create if dragged out of the ruler bar onto the canvas well
      if (d.screenPx >= RULER_SIZE_PX) {
        onAddGuide?.({
          id: `guide_${Date.now().toString(36)}_${++guideSeq}`,
          axis: d.axis,
          posMm: d.posMm,
        });
        void osiPlatform.triggerHaptic("light");
      }
    } else if (d.screenPx < RULER_SIZE_PX) {
      // Dragging an existing guide back into its ruler deletes it (Illustrator ergonomics)
      onRemoveGuide?.(d.id);
      void osiPlatform.triggerHaptic("light");
    }
  };

  return (
    <div
      ref={hostRef}
      data-testid="rulers-overlay"
      style={{
        position: "absolute",
        inset: 0,
        pointerEvents: dragging ? "auto" : "none",
        zIndex: 5,
        userSelect: "none",
        overflow: "hidden",
      }}
      onPointerMove={handleDragMove}
      onPointerUp={handleDragEnd}
      onPointerCancel={() => setDragging(null)}
    >
      {/* Existing & Live Guides */}
      {showGuides && (
        <div
          data-testid="guides-layer"
          style={{
            position: "absolute",
            left: RULER_SIZE_PX,
            top: RULER_SIZE_PX,
            right: 0,
            bottom: 0,
            pointerEvents: "none",
            overflow: "hidden",
          }}
        >
          {guides.map((g) => {
            const isVertical = g.axis === "x";
            const px = isVertical
              ? worldToScreenCoord(g.posMm, camera.cx, pxPerMm, cssW) - RULER_SIZE_PX
              : worldToScreenCoord(g.posMm, camera.cy, pxPerMm, cssH) - RULER_SIZE_PX;
            const isActive =
              hoveredGuideId === g.id || (dragging?.kind === "move" && dragging.id === g.id);
            const lineColor = isActive ? "var(--accent)" : "var(--secondary-accent)";
            return (
              <div
                key={g.id}
                role="slider"
                aria-label={`${isVertical ? "Vertical" : "Horizontal"} guide at ${g.posMm} mm`}
                aria-valuenow={g.posMm}
                data-testid={`guide-${g.id}`}
                data-guide-axis={g.axis}
                title={`${isVertical ? "X" : "Y"}: ${g.posMm.toFixed(1)} mm — drag to move, double-click to remove`}
                style={
                  isVertical
                    ? {
                        position: "absolute",
                        left: px - 3,
                        top: 0,
                        bottom: 0,
                        width: 7,
                        cursor: "ew-resize",
                        pointerEvents: "auto",
                        touchAction: "none",
                      }
                    : {
                        position: "absolute",
                        top: px - 3,
                        left: 0,
                        right: 0,
                        height: 7,
                        cursor: "ns-resize",
                        pointerEvents: "auto",
                        touchAction: "none",
                      }
                }
                onPointerEnter={() => setHoveredGuideId(g.id)}
                onPointerLeave={() => setHoveredGuideId((cur) => (cur === g.id ? null : cur))}
                onPointerDown={startMoveGuide(g)}
                onDoubleClick={(e) => {
                  e.stopPropagation();
                  onRemoveGuide?.(g.id);
                }}
              >
                <div
                  style={
                    isVertical
                      ? {
                          position: "absolute",
                          left: 3,
                          top: 0,
                          bottom: 0,
                          width: 1,
                          background: lineColor,
                          opacity: isActive ? 0.95 : 0.72,
                        }
                      : {
                          position: "absolute",
                          top: 3,
                          left: 0,
                          right: 0,
                          height: 1,
                          background: lineColor,
                          opacity: isActive ? 0.95 : 0.72,
                        }
                  }
                />
              </div>
            );
          })}

          {/* Live preview guide when dragging a new guide from a ruler */}
          {dragging?.kind === "new" && dragging.screenPx >= RULER_SIZE_PX && (
            <div
              data-testid="guide-drag-preview"
              style={
                dragging.axis === "x"
                  ? {
                      position: "absolute",
                      left: dragging.screenPx - RULER_SIZE_PX,
                      top: 0,
                      bottom: 0,
                      borderLeft: "1px dashed var(--accent)",
                      pointerEvents: "none",
                    }
                  : {
                      position: "absolute",
                      top: dragging.screenPx - RULER_SIZE_PX,
                      left: 0,
                      right: 0,
                      borderTop: "1px dashed var(--accent)",
                      pointerEvents: "none",
                    }
              }
            >
              <span
                style={{
                  position: "absolute",
                  left: dragging.axis === "x" ? 6 : 10,
                  top: dragging.axis === "x" ? 8 : 6,
                  padding: "1px 6px",
                  borderRadius: 4,
                  background: "var(--panel)",
                  border: "1px solid var(--accent)",
                  color: "var(--text)",
                  fontFamily: "var(--mono)",
                  fontSize: 10,
                  whiteSpace: "nowrap",
                }}
              >
                {dragging.axis === "x" ? "X" : "Y"}: {dragging.posMm.toFixed(1)} {unitLabel}
              </span>
            </div>
          )}
        </div>
      )}

      {/* Top-left 20x20 corner unit badge */}
      <div
        data-testid="ruler-corner"
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          width: RULER_SIZE_PX,
          height: RULER_SIZE_PX,
          background: "var(--panel)",
          borderRight: "1px solid var(--line)",
          borderBottom: "1px solid var(--line)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: "var(--mono)",
          fontSize: 8.5,
          letterSpacing: "-0.02em",
          color: "var(--muted)",
          pointerEvents: "auto",
        }}
        title="Ruler units: millimeters (drag from rulers to pull guides)"
      >
        {unitLabel}
      </div>

      {/* Top Horizontal Ruler (drag down to pull a horizontal Y guide) */}
      <div
        data-testid="ruler-top"
        title="Drag downward to create a horizontal guide"
        style={{
          position: "absolute",
          left: RULER_SIZE_PX,
          top: 0,
          width: cssW - RULER_SIZE_PX,
          height: RULER_SIZE_PX,
          background: "var(--panel)",
          borderBottom: "1px solid var(--line)",
          cursor: "ns-resize",
          pointerEvents: "auto",
          touchAction: "none",
          overflow: "hidden",
        }}
        onPointerDown={startNewGuide("y")}
      >
        <svg
          width={cssW - RULER_SIZE_PX}
          height={RULER_SIZE_PX}
          style={{ display: "block" }}
          aria-hidden="true"
        >
          {/* Artboard X span subtle highlight */}
          <rect
            x={Math.max(0, abLeftPx - RULER_SIZE_PX)}
            y={0}
            width={Math.max(0, abRightPx - Math.max(RULER_SIZE_PX, abLeftPx))}
            height={RULER_SIZE_PX}
            fill="var(--accent-soft)"
            opacity={0.45}
          />
          {xTicks.map((t) => {
            const x = t.px - RULER_SIZE_PX;
            const len = t.kind === "major" ? 10 : t.kind === "mid" ? 6 : 3.5;
            return (
              <g key={`x_${t.mm}`}>
                <line
                  x1={x}
                  y1={RULER_SIZE_PX - len}
                  x2={x}
                  y2={RULER_SIZE_PX}
                  stroke={t.kind === "major" ? "var(--muted)" : "var(--line)"}
                  strokeWidth={1}
                />
                {t.label !== undefined && (
                  <text
                    x={x + 2.5}
                    y={9.5}
                    fill="var(--muted)"
                    fontSize={8.5}
                    fontFamily="var(--mono)"
                  >
                    {t.label}
                  </text>
                )}
              </g>
            );
          })}
          {/* Live Terracotta cursor tick marker */}
          {cursorXPx !== null && cursorXPx >= RULER_SIZE_PX && cursorXPx <= cssW && (
            <line
              data-testid="ruler-cursor-x"
              x1={cursorXPx - RULER_SIZE_PX}
              y1={0}
              x2={cursorXPx - RULER_SIZE_PX}
              y2={RULER_SIZE_PX}
              stroke="var(--accent)"
              strokeWidth={1.5}
            />
          )}
        </svg>
      </div>

      {/* Left Vertical Ruler (drag right to pull a vertical X guide) */}
      <div
        data-testid="ruler-left"
        title="Drag right to create a vertical guide"
        style={{
          position: "absolute",
          left: 0,
          top: RULER_SIZE_PX,
          width: RULER_SIZE_PX,
          height: cssH - RULER_SIZE_PX,
          background: "var(--panel)",
          borderRight: "1px solid var(--line)",
          cursor: "ew-resize",
          pointerEvents: "auto",
          touchAction: "none",
          overflow: "hidden",
        }}
        onPointerDown={startNewGuide("x")}
      >
        <svg
          width={RULER_SIZE_PX}
          height={cssH - RULER_SIZE_PX}
          style={{ display: "block" }}
          aria-hidden="true"
        >
          {/* Artboard Y span subtle highlight */}
          <rect
            x={0}
            y={Math.max(0, abTopPx - RULER_SIZE_PX)}
            width={RULER_SIZE_PX}
            height={Math.max(0, abBottomPx - Math.max(RULER_SIZE_PX, abTopPx))}
            fill="var(--accent-soft)"
            opacity={0.45}
          />
          {yTicks.map((t) => {
            const y = t.px - RULER_SIZE_PX;
            const len = t.kind === "major" ? 10 : t.kind === "mid" ? 6 : 3.5;
            return (
              <g key={`y_${t.mm}`}>
                <line
                  x1={RULER_SIZE_PX - len}
                  y1={y}
                  x2={RULER_SIZE_PX}
                  y2={y}
                  stroke={t.kind === "major" ? "var(--muted)" : "var(--line)"}
                  strokeWidth={1}
                />
                {t.label !== undefined && (
                  <text
                    x={8.5}
                    y={y + 2.5}
                    fill="var(--muted)"
                    fontSize={8.5}
                    fontFamily="var(--mono)"
                    transform={`rotate(-90 8.5 ${y + 2.5})`}
                    textAnchor="end"
                  >
                    {t.label}
                  </text>
                )}
              </g>
            );
          })}
          {/* Live Terracotta cursor tick marker */}
          {cursorYPx !== null && cursorYPx >= RULER_SIZE_PX && cursorYPx <= cssH && (
            <line
              data-testid="ruler-cursor-y"
              x1={0}
              y1={cursorYPx - RULER_SIZE_PX}
              x2={RULER_SIZE_PX}
              y2={cursorYPx - RULER_SIZE_PX}
              stroke="var(--accent)"
              strokeWidth={1.5}
            />
          )}
        </svg>
      </div>
    </div>
  );
}
