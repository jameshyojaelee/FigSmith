// Floating bottom glass CanvasToolDock (docs/UI_CRAFT_REDESIGN.md §3).
// Mounted outside stage gesture listeners so clicks, wheel & drags never start canvas edits.
import {
  Braces,
  ChevronUp,
  Circle,
  Combine,
  Dna,
  Frame,
  Grid3x3,
  Hand,
  Hexagon,
  Maximize2,
  MessageSquare,
  Minus,
  MoreHorizontal,
  MousePointer,
  MousePointer2,
  MoveDiagonal,
  Pencil,
  PenTool,
  Pipette,
  Plus,
  Ruler,
  Scissors,
  Shapes,
  Slice,
  Spline,
  Square,
  Star,
  Type,
  Waves,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import * as A from "../state/actions";
import { studio, useDoc, useStudio, type Tool } from "../state/studio";
import { useViewport, viewport } from "../state/viewport";
import { COMMANDS, shortcutLabel } from "./commands";
import { RichTooltip } from "./RichTooltip";

function sc(id: string): string {
  return shortcutLabel(COMMANDS.find((c) => c.id === id)?.keys);
}

type ToolDef = {
  id: Tool;
  tooltipId: string;
  label: string;
  shortcut: string;
  icon: ReactNode;
};

const PRIMARY_TOOLS: ToolDef[] = [
  { id: "select", tooltipId: "select", label: "Select", shortcut: "V", icon: <MousePointer2 size={18} strokeWidth={1.75} /> },
  { id: "direct-select", tooltipId: "direct-select", label: "Direct Select", shortcut: "A", icon: <MousePointer size={17} strokeWidth={1.75} /> },
  { id: "hand", tooltipId: "hand", label: "Hand", shortcut: "H", icon: <Hand size={18} strokeWidth={1.75} /> },
  { id: "pen", tooltipId: "pen", label: "Pen", shortcut: "P", icon: <PenTool size={17} strokeWidth={1.75} /> },
  { id: "pencil", tooltipId: "pencil", label: "Pencil", shortcut: "B", icon: <Pencil size={17} strokeWidth={1.75} /> },
  { id: "scissors", tooltipId: "scissors", label: "Scissors", shortcut: "⇧C", icon: <Scissors size={17} strokeWidth={1.75} /> },
  { id: "knife", tooltipId: "knife", label: "Knife", shortcut: "⇧K", icon: <Slice size={17} strokeWidth={1.75} /> },
  { id: "shape-builder", tooltipId: "shape-builder", label: "Shape Builder", shortcut: "⇧M", icon: <Combine size={17} strokeWidth={1.75} /> },
  { id: "free-transform", tooltipId: "free-transform", label: "Free Transform", shortcut: "E", icon: <MoveDiagonal size={17} strokeWidth={1.75} /> },
  { id: "text", tooltipId: "text", label: "Text", shortcut: "T", icon: <Type size={18} strokeWidth={1.75} /> },
  { id: "connector", tooltipId: "connector", label: "Connector", shortcut: "L / C", icon: <Spline size={18} strokeWidth={1.75} /> },
  { id: "membrane", tooltipId: "membrane", label: "Membrane", shortcut: "M", icon: <Waves size={18} strokeWidth={1.75} /> },
  { id: "dna", tooltipId: "dna", label: "B-DNA", shortcut: "D", icon: <Dna size={18} strokeWidth={1.75} /> },
  { id: "eyedropper", tooltipId: "eyedropper", label: "Eyedropper", shortcut: "I", icon: <Pipette size={17} strokeWidth={1.75} /> },
];

export function CanvasToolDock() {
  const tool = useStudio((s) => s.tool);
  const showGrid = useStudio((s) => s.showGrid);
  const showRulers = useStudio((s) => s.showRulers);
  const doc = useDoc().doc;
  const zoom = useViewport((v) => v.camera.zoom);
  const cssW = useViewport((v) => v.cssW);
  const cssH = useViewport((v) => v.cssH);
  const insets = useViewport((v) => v.insets);

  const [popover, setPopover] = useState<null | "shapes" | "zoom" | "more">(null);
  const dockRef = useRef<HTMLDivElement>(null);

  const usableW = Math.max(0, cssW - insets.left - insets.right);
  const centerX = insets.left + usableW / 2;
  const foldZoom = usableW > 0 && usableW < 640;
  const foldTools = usableW > 0 && usableW < 460;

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

  const zoomPct = Math.round(zoom * 100);
  const visibleTools = foldTools ? PRIMARY_TOOLS.slice(0, 5) : PRIMARY_TOOLS;
  const hiddenTools = foldTools ? PRIMARY_TOOLS.slice(5) : [];
  const shapesActive = ["frame", "polygon", "star", "bracket", "callout"].includes(tool);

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
        <RichTooltip key={t.id} id={t.tooltipId} placement="top">
          <button
            type="button"
            className={`dock-tool ${tool === t.id ? "active" : ""}`}
            aria-label={t.label}
            aria-pressed={tool === t.id}
            data-testid={`tool-${t.id}`}
            onClick={() => {
              studio.set({ tool: t.id });
              setPopover(null);
            }}
          >
            {t.icon}
          </button>
        </RichTooltip>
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

      {/* Shapes dropdown (Rectangle, Ellipse, Line, Polygon, Star, Bracket, Callout, Panel Frame) */}
      <div className="dock-anchor">
        <RichTooltip id="shapes" placement="top">
          <button
            type="button"
            className={`dock-tool dock-tool-split ${shapesActive ? "active" : ""}`}
            aria-label="Shapes"
            aria-haspopup="menu"
            aria-expanded={popover === "shapes"}
            aria-pressed={shapesActive}
            data-testid="tool-shapes"
            onClick={() => setPopover(popover === "shapes" ? null : "shapes")}
          >
            <Shapes size={17} strokeWidth={1.75} />
            <ChevronUp size={10} className="dock-caret" aria-hidden />
          </button>
        </RichTooltip>
        {popover === "shapes" && (
          <div className="dock-popover glass" role="menu" aria-label="Shapes" data-testid="shapes-popover">
            <button type="button" role="menuitem" onClick={() => { A.addBrush("rect"); setPopover(null); }}>
              <Square size={15} strokeWidth={1.75} />
              <span className="grow">Rectangle</span>
              <span className="kbd">R</span>
            </button>
            <button type="button" role="menuitem" onClick={() => { A.addBrush("ellipse"); setPopover(null); }}>
              <Circle size={15} strokeWidth={1.75} />
              <span className="grow">Ellipse</span>
              <span className="kbd">O</span>
            </button>
            <button type="button" role="menuitem" onClick={() => { A.addBrush("line"); setPopover(null); }}>
              <Minus size={15} strokeWidth={1.75} />
              <span className="grow">Line</span>
              <span className="kbd">{sc("add-line") || "⇧L"}</span>
            </button>
            <button type="button" role="menuitemradio" aria-checked={tool === "polygon"} onClick={() => { studio.set({ tool: "polygon" }); setPopover(null); }}>
              <Hexagon size={15} strokeWidth={1.75} />
              <span className="grow">Polygon</span>
            </button>
            <button type="button" role="menuitemradio" aria-checked={tool === "star"} onClick={() => { studio.set({ tool: "star" }); setPopover(null); }}>
              <Star size={15} strokeWidth={1.75} />
              <span className="grow">Star</span>
            </button>
            <button type="button" role="menuitemradio" aria-checked={tool === "bracket"} onClick={() => { studio.set({ tool: "bracket" }); setPopover(null); }}>
              <Braces size={15} strokeWidth={1.75} />
              <span className="grow">Bracket</span>
            </button>
            <button type="button" role="menuitemradio" aria-checked={tool === "callout"} onClick={() => { studio.set({ tool: "callout" }); setPopover(null); }}>
              <MessageSquare size={15} strokeWidth={1.75} />
              <span className="grow">Callout</span>
            </button>
            <hr />
            <button type="button" role="menuitemradio" aria-checked={tool === "frame"} onClick={() => { studio.set({ tool: "frame" }); setPopover(null); }}>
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
              <button type="button" role="menuitem" onClick={() => { viewport.zoomAt(1.25, cssW / 2, cssH / 2); setPopover(null); }}>
                <Plus size={15} />
                <span className="grow">Zoom in</span>
                <span className="kbd">{sc("zoom-in")}</span>
              </button>
              <button type="button" role="menuitem" onClick={() => { viewport.zoomAt(0.8, cssW / 2, cssH / 2); setPopover(null); }}>
                <Minus size={15} />
                <span className="grow">Zoom out</span>
                <span className="kbd">{sc("zoom-out")}</span>
              </button>
              <button type="button" role="menuitem" onClick={() => { viewport.actual(doc.artboard.widthMm, doc.artboard.heightMm); setPopover(null); }}>
                <span className="grow">100% print size</span>
                <span className="kbd">{sc("actual")}</span>
              </button>
              <button type="button" role="menuitem" onClick={() => { viewport.fit(doc.artboard.widthMm, doc.artboard.heightMm); setPopover(null); }}>
                <Maximize2 size={14} />
                <span className="grow">Fit page</span>
                <span className="kbd">{sc("fit")}</span>
              </button>
              <hr />
              <button type="button" role="menuitemcheckbox" aria-checked={showRulers} onClick={() => { studio.set({ showRulers: !showRulers }); setPopover(null); }}>
                <Ruler size={14} />
                <span className="grow">Millimeter rulers</span>
                <span className="kbd">{sc("toggle-rulers")}</span>
              </button>
              <button type="button" role="menuitemcheckbox" aria-checked={showGrid} onClick={() => { studio.set({ showGrid: !showGrid }); setPopover(null); }}>
                <Grid3x3 size={14} />
                <span className="grow">Millimeter grid</span>
                <span className="hint">{showGrid ? "On" : "Off"}</span>
              </button>
            </div>
          )}
        </div>
      ) : (
        <>
          <RichTooltip id="zoom-out" placement="top">
            <button type="button" className="dock-zoom-btn" aria-label="Zoom out" onClick={() => viewport.zoomAt(0.8, cssW / 2, cssH / 2)}>
              <Minus size={15} strokeWidth={1.75} />
            </button>
          </RichTooltip>
          <RichTooltip id="zoom-100" placement="top">
            <button type="button" className="dock-zoom-pct" aria-label={`Zoom ${zoomPct}%, click for 100% print size`} data-testid="zoom-pct-btn" onClick={() => viewport.actual(doc.artboard.widthMm, doc.artboard.heightMm)}>
              {zoomPct}%
            </button>
          </RichTooltip>
          <RichTooltip id="zoom-in" placement="top">
            <button type="button" className="dock-zoom-btn" aria-label="Zoom in" onClick={() => viewport.zoomAt(1.25, cssW / 2, cssH / 2)}>
              <Plus size={15} strokeWidth={1.75} />
            </button>
          </RichTooltip>
          <RichTooltip id="zoom-fit" placement="top">
            <button type="button" className="dock-zoom-btn" aria-label="Fit" onClick={() => viewport.fit(doc.artboard.widthMm, doc.artboard.heightMm)}>
              <Maximize2 size={14} strokeWidth={1.75} />
            </button>
          </RichTooltip>
          <RichTooltip id="rulers-toggle" placement="top">
            <button type="button" className={`dock-zoom-btn ${showRulers ? "active-subtle" : ""}`} aria-label="Rulers" aria-pressed={showRulers} onClick={() => studio.set({ showRulers: !showRulers })}>
              <Ruler size={15} strokeWidth={1.75} />
            </button>
          </RichTooltip>
          <RichTooltip id="grid-toggle" placement="top">
            <button type="button" className={`dock-zoom-btn ${showGrid ? "active-subtle" : ""}`} aria-label="Grid" aria-pressed={showGrid} onClick={() => studio.set({ showGrid: !showGrid })}>
              <Grid3x3 size={15} strokeWidth={1.75} />
            </button>
          </RichTooltip>
        </>
      )}
    </div>
  );
}
