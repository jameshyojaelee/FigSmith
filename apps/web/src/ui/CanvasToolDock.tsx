// Floating bottom glass CanvasToolDock (docs/UI_CRAFT_REDESIGN.md §3).
// Mounted outside stage gesture listeners so clicks, wheel & drags never start canvas edits.
import {
  ChevronUp,
  Circle,
  Dna,
  Frame,
  Grid3x3,
  Hand,
  Maximize2,
  Minus,
  MoreHorizontal,
  MousePointer2,
  Plus,
  Shapes,
  Spline,
  Square,
  Type,
  Waves,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import * as A from "../state/actions";
import { studio, useDoc, useStudio, type Tool } from "../state/studio";
import { useViewport, viewport } from "../state/viewport";
import { COMMANDS, shortcutLabel } from "./commands";

function sc(id: string): string {
  return shortcutLabel(COMMANDS.find((c) => c.id === id)?.keys);
}

type ToolDef = {
  id: Tool;
  label: string;
  shortcut: string;
  icon: ReactNode;
};

const PRIMARY_TOOLS: ToolDef[] = [
  { id: "select", label: "Select", shortcut: "V", icon: <MousePointer2 size={18} strokeWidth={1.75} /> },
  { id: "hand", label: "Hand", shortcut: "H", icon: <Hand size={18} strokeWidth={1.75} /> },
  { id: "text", label: "Text", shortcut: "T", icon: <Type size={18} strokeWidth={1.75} /> },
  { id: "connector", label: "Connector", shortcut: "L / C", icon: <Spline size={18} strokeWidth={1.75} /> },
  { id: "membrane", label: "Membrane", shortcut: "M", icon: <Waves size={18} strokeWidth={1.75} /> },
  { id: "dna", label: "B-DNA", shortcut: "D", icon: <Dna size={18} strokeWidth={1.75} /> },
];

export function CanvasToolDock() {
  const tool = useStudio((s) => s.tool);
  const showGrid = useStudio((s) => s.showGrid);
  const doc = useDoc().doc;
  const zoom = useViewport((v) => v.camera.zoom);
  const cssW = useViewport((v) => v.cssW);
  const cssH = useViewport((v) => v.cssH);
  const insets = useViewport((v) => v.insets);

  const [popover, setPopover] = useState<null | "shapes" | "zoom" | "more">(null);
  const [tip, setTip] = useState<{ label: string; shortcut?: string; x: number } | null>(null);
  const hoverTimer = useRef<number>(0);
  const dockRef = useRef<HTMLDivElement>(null);

  const usableW = Math.max(0, cssW - insets.left - insets.right);
  const centerX = insets.left + usableW / 2;
  const foldZoom = usableW > 0 && usableW < 525;
  const foldTools = usableW > 0 && usableW < 340;

  useEffect(() => {
    if (!popover) return;
    const onDown = (e: PointerEvent) => {
      if (!dockRef.current?.contains(e.target as Node)) setPopover(null);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPopover(null);
    };
    window.addEventListener("pointerdown", onDown, true);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("pointerdown", onDown, true);
      window.removeEventListener("keydown", onKey);
    };
  }, [popover]);

  useEffect(() => () => clearTimeout(hoverTimer.current), []);

  const showTip = (el: HTMLElement, label: string, shortcut: string | undefined, immediate: boolean) => {
    clearTimeout(hoverTimer.current);
    const show = () => {
      const dockRect = dockRef.current?.getBoundingClientRect();
      const btnRect = el.getBoundingClientRect();
      if (!dockRect) return;
      setTip({ label, shortcut, x: btnRect.left - dockRect.left + btnRect.width / 2 });
    };
    if (immediate) show();
    else hoverTimer.current = window.setTimeout(show, 350);
  };

  const hideTip = () => {
    clearTimeout(hoverTimer.current);
    setTip(null);
  };

  const zoomPct = Math.round(zoom * 100);
  const visibleTools = foldTools ? PRIMARY_TOOLS.slice(0, 3) : PRIMARY_TOOLS;
  const hiddenTools = foldTools ? PRIMARY_TOOLS.slice(3) : [];
  const shapesActive = tool === "frame";

  return (
    <div
      ref={dockRef}
      className="tool-dock glass"
      role="toolbar"
      aria-label="Canvas tools"
      data-testid="canvas-tool-dock"
      style={{
        left: `${centerX}px`,
        maxWidth: Math.max(200, usableW - 16),
      }}
      onPointerDown={(e) => e.stopPropagation()}
      onWheel={(e) => e.stopPropagation()}
    >
      {visibleTools.map((t) => (
        <button
          key={t.id}
          type="button"
          className={`dock-tool ${tool === t.id ? "active" : ""}`}
          aria-label={t.label}
          aria-pressed={tool === t.id}
          data-testid={`tool-${t.id}`}
          onClick={() => {
            studio.set({ tool: t.id });
            setPopover(null);
          }}
          onMouseEnter={(e) => showTip(e.currentTarget, t.label, t.shortcut, false)}
          onMouseLeave={hideTip}
          onFocus={(e) => showTip(e.currentTarget, t.label, t.shortcut, true)}
          onBlur={hideTip}
        >
          {t.icon}
        </button>
      ))}

      {foldTools && (
        <div className="dock-anchor">
          <button
            type="button"
            className={`dock-tool ${hiddenTools.some((t) => t.id === tool) ? "active" : ""}`}
            aria-label="More drawing tools"
            aria-haspopup="menu"
            aria-expanded={popover === "more"}
            onClick={() => setPopover(popover === "more" ? null : "more")}
          >
            <MoreHorizontal size={18} strokeWidth={1.75} />
          </button>
          {popover === "more" && (
            <div className="dock-popover glass" role="menu" aria-label="More drawing tools">
              {hiddenTools.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  role="menuitemradio"
                  aria-checked={tool === t.id}
                  onClick={() => {
                    studio.set({ tool: t.id });
                    setPopover(null);
                  }}
                >
                  {t.icon}
                  <span className="grow">{t.label}</span>
                  <span className="kbd">{t.shortcut}</span>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Shapes dropdown (Rectangle R, Ellipse O, Line ⇧L immediate insert; Panel Frame F persistent draw) */}
      <div className="dock-anchor">
        <button
          type="button"
          className={`dock-tool dock-tool-split ${shapesActive ? "active" : ""}`}
          aria-label="Shapes"
          aria-haspopup="menu"
          aria-expanded={popover === "shapes"}
          aria-pressed={shapesActive}
          data-testid="tool-shapes"
          onClick={() => {
            hideTip();
            setPopover(popover === "shapes" ? null : "shapes");
          }}
          onMouseEnter={(e) => showTip(e.currentTarget, "Shapes & Frame", "R · O · ⇧L · F", false)}
          onMouseLeave={hideTip}
          onFocus={(e) => showTip(e.currentTarget, "Shapes & Frame", "R · O · ⇧L · F", true)}
          onBlur={hideTip}
        >
          <Shapes size={17} strokeWidth={1.75} />
          <ChevronUp size={10} className="dock-caret" aria-hidden />
        </button>
        {popover === "shapes" && (
          <div className="dock-popover glass" role="menu" aria-label="Shapes" data-testid="shapes-popover">
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                A.addBrush("rect");
                setPopover(null);
              }}
            >
              <Square size={15} strokeWidth={1.75} />
              <span className="grow">Rectangle</span>
              <span className="kbd">R</span>
            </button>
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                A.addBrush("ellipse");
                setPopover(null);
              }}
            >
              <Circle size={15} strokeWidth={1.75} />
              <span className="grow">Ellipse</span>
              <span className="kbd">O</span>
            </button>
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                A.addBrush("line");
                setPopover(null);
              }}
            >
              <Minus size={15} strokeWidth={1.75} />
              <span className="grow">Line</span>
              <span className="kbd">{sc("add-line") || "⇧L"}</span>
            </button>
            <hr />
            <button
              type="button"
              role="menuitemradio"
              aria-checked={tool === "frame"}
              onClick={() => {
                studio.set({ tool: "frame" });
                setPopover(null);
              }}
            >
              <Frame size={15} strokeWidth={1.75} />
              <span className="grow">Panel Frame</span>
              <span className="kbd">F</span>
            </button>
          </div>
        )}
      </div>

      <span className="dock-divider" aria-hidden />

      {foldZoom ? (
        <div className="dock-anchor">
          <button
            type="button"
            className="dock-zoom-pct"
            aria-label={`Zoom ${zoomPct}% — open zoom controls`}
            aria-haspopup="menu"
            aria-expanded={popover === "zoom"}
            onClick={() => setPopover(popover === "zoom" ? null : "zoom")}
          >
            {zoomPct}%
          </button>
          {popover === "zoom" && (
            <div className="dock-popover glass" role="menu" aria-label="Zoom controls" style={{ right: 0, left: "auto" }}>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  viewport.zoomAt(1.25, cssW / 2, cssH / 2);
                  setPopover(null);
                }}
              >
                <Plus size={15} />
                <span className="grow">Zoom in</span>
                <span className="kbd">{sc("zoom-in")}</span>
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  viewport.zoomAt(0.8, cssW / 2, cssH / 2);
                  setPopover(null);
                }}
              >
                <Minus size={15} />
                <span className="grow">Zoom out</span>
                <span className="kbd">{sc("zoom-out")}</span>
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  viewport.actual(doc.artboard.widthMm, doc.artboard.heightMm);
                  setPopover(null);
                }}
              >
                <span className="grow">100% print size</span>
                <span className="kbd">{sc("actual")}</span>
              </button>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  viewport.fit(doc.artboard.widthMm, doc.artboard.heightMm);
                  setPopover(null);
                }}
              >
                <Maximize2 size={14} />
                <span className="grow">Fit page</span>
                <span className="kbd">{sc("fit")}</span>
              </button>
              <hr />
              <button
                type="button"
                role="menuitemcheckbox"
                aria-checked={showGrid}
                onClick={() => {
                  studio.set({ showGrid: !showGrid });
                  setPopover(null);
                }}
              >
                <Grid3x3 size={14} />
                <span className="grow">Millimeter grid</span>
                <span className="hint">{showGrid ? "On" : "Off"}</span>
              </button>
            </div>
          )}
        </div>
      ) : (
        <>
          <button
            type="button"
            className="dock-zoom-btn"
            aria-label="Zoom out"
            onClick={() => viewport.zoomAt(0.8, cssW / 2, cssH / 2)}
            onMouseEnter={(e) => showTip(e.currentTarget, "Zoom out", sc("zoom-out"), false)}
            onMouseLeave={hideTip}
            onFocus={(e) => showTip(e.currentTarget, "Zoom out", sc("zoom-out"), true)}
            onBlur={hideTip}
          >
            <Minus size={15} strokeWidth={1.75} />
          </button>
          <button
            type="button"
            className="dock-zoom-pct"
            aria-label={`Zoom ${zoomPct}%, click for 100% print size`}
            data-testid="zoom-pct-btn"
            onClick={() => viewport.actual(doc.artboard.widthMm, doc.artboard.heightMm)}
            onMouseEnter={(e) => showTip(e.currentTarget, "100% print size", sc("actual"), false)}
            onMouseLeave={hideTip}
            onFocus={(e) => showTip(e.currentTarget, "100% print size", sc("actual"), true)}
            onBlur={hideTip}
          >
            {zoomPct}%
          </button>
          <button
            type="button"
            className="dock-zoom-btn"
            aria-label="Zoom in"
            onClick={() => viewport.zoomAt(1.25, cssW / 2, cssH / 2)}
            onMouseEnter={(e) => showTip(e.currentTarget, "Zoom in", sc("zoom-in"), false)}
            onMouseLeave={hideTip}
            onFocus={(e) => showTip(e.currentTarget, "Zoom in", sc("zoom-in"), true)}
            onBlur={hideTip}
          >
            <Plus size={15} strokeWidth={1.75} />
          </button>
          <button
            type="button"
            className="dock-zoom-btn"
            aria-label="Fit"
            onClick={() => viewport.fit(doc.artboard.widthMm, doc.artboard.heightMm)}
            onMouseEnter={(e) => showTip(e.currentTarget, "Zoom to Fit", sc("fit"), false)}
            onMouseLeave={hideTip}
            onFocus={(e) => showTip(e.currentTarget, "Zoom to Fit", sc("fit"), true)}
            onBlur={hideTip}
          >
            <Maximize2 size={14} strokeWidth={1.75} />
          </button>
          <button
            type="button"
            className={`dock-zoom-btn ${showGrid ? "active-subtle" : ""}`}
            aria-label="Grid"
            aria-pressed={showGrid}
            onClick={() => studio.set({ showGrid: !showGrid })}
            onMouseEnter={(e) => showTip(e.currentTarget, "Millimeter grid", undefined, false)}
            onMouseLeave={hideTip}
            onFocus={(e) => showTip(e.currentTarget, "Millimeter grid", undefined, true)}
            onBlur={hideTip}
          >
            <Grid3x3 size={15} strokeWidth={1.75} />
          </button>
        </>
      )}

      {tip && !popover && (
        <div className="dock-tooltip glass" role="tooltip" style={{ left: tip.x }}>
          <span>{tip.label}</span>
          {tip.shortcut && <span className="kbd">{tip.shortcut}</span>}
        </div>
      )}
    </div>
  );
}
