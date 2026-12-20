// Virtualized row-based icon grid shared by LeftDock sidebar (3 cols, 96 px pitch)
// and LibraryDialog (6 cols, 148 px pitch) — docs/UI_CRAFT_REDESIGN.md §4.
// Fixed row pitch, 3 overscan rows each side, pinned focused row, batched 24-item WASM SVG hydration,
// Arrow/Home/End keyboard navigation, hover/focus 264 px AssetPreview, and place-once button activation.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import {
  iconSvgUrl,
  LICENSE_LABEL,
  needsLightWell,
  requestIconSvgs,
  useSvgHydrationVersion,
  ZERO_ATTRIBUTION,
  type CatalogIcon,
} from "../catalog/catalog";
import { AssetPreview, type PreviewAnchor } from "./AssetPreview";

type VirtualizedIconGridProps = {
  items: readonly CatalogIcon[];
  columns: number;
  baseRowPitch: number;
  wellHeight: number;
  padX: number;
  gap: number;
  focusedId: string | null;
  onFocusChange: (id: string | null) => void;
  onPlace: (icon: CatalogIcon) => void;
  ariaLabel?: string;
  testId?: string;
  enableDrag?: boolean;
};

const OVERSCAN = 3;

function licenseDotClass(spdx: CatalogIcon["spdx"]): string {
  if (ZERO_ATTRIBUTION.has(spdx)) return "zero";
  if (spdx === "CC-BY-3.0") return "by3";
  return "other";
}

export function VirtualizedIconGrid({
  items,
  columns,
  baseRowPitch,
  wellHeight,
  padX,
  gap,
  focusedId,
  onFocusChange,
  onPlace,
  ariaLabel = "Icon results",
  testId = "icon-grid",
  enableDrag = true,
}: VirtualizedIconGridProps) {
  useSvgHydrationVersion();
  const scrollRef = useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportH, setViewportH] = useState(480);
  const [fontScale, setFontScale] = useState(1);
  const [preview, setPreview] = useState<PreviewAnchor | null>(null);
  const hoverOpenTimer = useRef<number>(0);
  const hoverCloseTimer = useRef<number>(0);
  const overPreviewRef = useRef(false);

  // Recalculate row pitch on font scaling / resize
  useLayoutEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const measure = () => {
      setViewportH(el.clientHeight || 480);
      const rootPx = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
      setFontScale(Math.max(1, rootPx / 16));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    return () => {
      clearTimeout(hoverOpenTimer.current);
      clearTimeout(hoverCloseTimer.current);
    };
  }, []);

  // Dismiss preview on Escape globally
  useEffect(() => {
    if (!preview) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPreview(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [preview]);

  const cols = Math.max(1, columns);
  const rowPitch = Math.round(baseRowPitch * fontScale);
  const scaledWellH = Math.round(wellHeight * fontScale);
  const totalRows = Math.ceil(items.length / cols);
  const totalHeight = totalRows * rowPitch;

  const focusedIdx = useMemo(
    () => (focusedId ? items.findIndex((x) => x.id === focusedId) : -1),
    [items, focusedId],
  );
  const focusedRow = focusedIdx >= 0 ? Math.floor(focusedIdx / cols) : -1;

  const firstVisible = Math.floor(scrollTop / rowPitch);
  const lastVisible = Math.floor((scrollTop + viewportH) / rowPitch);
  const startRow = Math.max(0, firstVisible - OVERSCAN);
  const endRow = Math.min(totalRows - 1, lastVisible + OVERSCAN);

  const visibleRowIndices = useMemo(() => {
    const rows: number[] = [];
    for (let r = startRow; r <= endRow; r++) rows.push(r);
    // Pin focused row so keyboard focus is never dropped during virtualization
    if (focusedRow >= 0 && focusedRow < totalRows && !rows.includes(focusedRow)) {
      rows.push(focusedRow);
      rows.sort((a, b) => a - b);
    }
    return rows;
  }, [startRow, endRow, focusedRow, totalRows]);

  // Batch-hydrate real SVGs for visible + overscan items via Rust WASM
  const visibleIdsKey = useMemo(() => {
    const ids: string[] = [];
    for (const r of visibleRowIndices) {
      const base = r * cols;
      for (let c = 0; c < cols && base + c < items.length; c++) {
        ids.push(items[base + c].id);
      }
    }
    return ids;
  }, [visibleRowIndices, cols, items]);

  useEffect(() => {
    if (visibleIdsKey.length > 0) {
      requestIconSvgs(visibleIdsKey);
    }
  }, [visibleIdsKey]);

  const scheduleHoverOpen = useCallback((icon: CatalogIcon, el: HTMLElement) => {
    clearTimeout(hoverCloseTimer.current);
    clearTimeout(hoverOpenTimer.current);
    hoverOpenTimer.current = window.setTimeout(() => {
      if (!el.isConnected) return;
      setPreview({ icon, rect: el.getBoundingClientRect() });
    }, 250);
  }, []);

  const scheduleHoverClose = useCallback(() => {
    clearTimeout(hoverOpenTimer.current);
    clearTimeout(hoverCloseTimer.current);
    hoverCloseTimer.current = window.setTimeout(() => {
      if (!overPreviewRef.current) setPreview(null);
    }, 120);
  }, []);

  const dismissPreviewNow = useCallback(() => {
    clearTimeout(hoverOpenTimer.current);
    clearTimeout(hoverCloseTimer.current);
    overPreviewRef.current = false;
    setPreview(null);
  }, []);

  const focusIndex = useCallback(
    (nextIdx: number) => {
      if (!items.length) return;
      const clamped = Math.max(0, Math.min(items.length - 1, nextIdx));
      const target = items[clamped];
      onFocusChange(target.id);
      const targetRow = Math.floor(clamped / cols);
      const scroller = scrollRef.current;
      if (scroller) {
        const rowTop = targetRow * rowPitch;
        const rowBottom = rowTop + rowPitch;
        if (rowTop < scroller.scrollTop) {
          scroller.scrollTop = rowTop;
          setScrollTop(rowTop);
        } else if (rowBottom > scroller.scrollTop + scroller.clientHeight) {
          const nextScroll = Math.max(0, rowBottom - scroller.clientHeight);
          scroller.scrollTop = nextScroll;
          setScrollTop(nextScroll);
        }
      }
      // Focus recycled node after virtualized row mounts
      requestAnimationFrame(() => {
        const node = scrollRef.current?.querySelector<HTMLButtonElement>(`[data-icon-index="${clamped}"]`);
        node?.focus({ preventScroll: true });
      });
    },
    [items, cols, rowPitch, onFocusChange],
  );

  const handleTileKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    // Native button activation handles Enter and Space (place once — NO duplicate Enter handler!).
    switch (e.key) {
      case "ArrowRight":
        e.preventDefault();
        focusIndex(idx + 1);
        break;
      case "ArrowLeft":
        e.preventDefault();
        focusIndex(idx - 1);
        break;
      case "ArrowDown":
        e.preventDefault();
        focusIndex(idx + cols);
        break;
      case "ArrowUp":
        e.preventDefault();
        focusIndex(idx - cols);
        break;
      case "Home":
        e.preventDefault();
        focusIndex(0);
        break;
      case "End":
        e.preventDefault();
        focusIndex(items.length - 1);
        break;
      case "Escape":
        dismissPreviewNow();
        break;
    }
  };

  return (
    <div
      ref={scrollRef}
      className="vgrid-scroll"
      data-testid={testId}
      onScroll={(e) => {
        setScrollTop(e.currentTarget.scrollTop);
        if (preview) dismissPreviewNow();
      }}
    >
      <div
        className="vgrid-spacer"
        role="listbox"
        aria-label={ariaLabel}
        style={{ height: totalHeight + 8, position: "relative" }}
      >
        {visibleRowIndices.map((rowIdx) => {
          const start = rowIdx * cols;
          const rowItems = items.slice(start, start + cols);
          return (
            <div
              key={rowIdx}
              className="vgrid-row"
              style={{
                position: "absolute",
                top: rowIdx * rowPitch,
                left: 0,
                right: 0,
                height: rowPitch,
                padding: `0 ${padX}px`,
                display: "grid",
                gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))`,
                gap: `${gap}px`,
              }}
            >
              {rowItems.map((icon, colOffset) => {
                const idx = start + colOffset;
                const src = iconSvgUrl(icon.id);
                const lightWell = needsLightWell(icon);
                const isFocused = focusedId === icon.id || (focusedId === null && idx === 0);
                const dotCls = licenseDotClass(icon.spdx);
                return (
                  <button
                    key={icon.id}
                    type="button"
                    role="option"
                    aria-selected={focusedId === icon.id}
                    aria-label={`${icon.title} · ${LICENSE_LABEL[icon.spdx]}`}
                    data-icon-id={icon.id}
                    data-icon-index={idx}
                    tabIndex={isFocused ? 0 : -1}
                    className="icon-tile"
                    draggable={enableDrag}
                    onDragStart={(e) => {
                      dismissPreviewNow();
                      e.dataTransfer.setData("application/x-figsmith-icon", icon.id);
                      e.dataTransfer.effectAllowed = "copy";
                    }}
                    onMouseEnter={(e) => scheduleHoverOpen(icon, e.currentTarget)}
                    onMouseLeave={scheduleHoverClose}
                    onFocus={(e) => {
                      onFocusChange(icon.id);
                      clearTimeout(hoverOpenTimer.current);
                      clearTimeout(hoverCloseTimer.current);
                      setPreview({ icon, rect: e.currentTarget.getBoundingClientRect() });
                    }}
                    onBlur={scheduleHoverClose}
                    onClick={() => {
                      dismissPreviewNow();
                      onPlace(icon);
                    }}
                    onKeyDown={(e) => handleTileKeyDown(e, idx)}
                  >
                    <span
                      className={`icon-well ${lightWell ? "light-well" : ""}`}
                      style={{ height: scaledWellH }}
                    >
                      {src ? (
                        <img src={src} alt="" decoding="async" draggable={false} />
                      ) : (
                        <span className="asset-shimmer" aria-hidden />
                      )}
                      <span
                        className={`license-dot ${dotCls}`}
                        aria-hidden
                        title={LICENSE_LABEL[icon.spdx]}
                      />
                    </span>
                    <span className="icon-caption">{icon.title}</span>
                  </button>
                );
              })}
            </div>
          );
        })}
      </div>

      <AssetPreview
        anchor={preview}
        onPointerEnter={() => {
          overPreviewRef.current = true;
          clearTimeout(hoverCloseTimer.current);
        }}
        onPointerLeave={() => {
          overPreviewRef.current = false;
          scheduleHoverClose();
        }}
      />
    </div>
  );
}
