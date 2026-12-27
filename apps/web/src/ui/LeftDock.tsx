// V2 Pure Shaded Medical Illustration Left Library (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §5).
// 260 px rail, 12 px inset, 32 px search field, 8 px gap to two horizontally scrollable rows of
// 24 px filter pills (All, Cells, Immunity, Receptors, DNA & RNA, Organelles / Microbes, Animals & Organs,
// Labware, Molecules, Clinical), 2-column 114×90 neutral stage tiles (#23201C dark / #F4F1EA light),
// pinned Expand Full Library button, and 44 px collapsed rail.
import { Bookmark, ChevronDown, ChevronRight, LayoutGrid, Maximize2, Plus, RefreshCw, Search, ShieldCheck, Trash2, X } from "lucide-react";
import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { useWasmStatus, wasmRuntime } from "../bridge/engine";
import type { Hit } from "../bridge/rpcTypes";
import {
  CATALOG,
  computeCategoryCounts,
  getFailedIconIds,
  getPendingDecodeCount,
  ICON_CATEGORIES,
  LICENSE_LABEL,
  mergeLocalAndWasmHits,
  retryFailedIconSvgs,
  searchIconsWithTotal,
  useCatalogVersion,
  useFailedIconVersion,
  useSvgHydrationVersion,
  ZERO_ATTRIBUTION,
  type CatalogIcon,
  type IconCategoryId,
} from "../catalog/catalog";
import { PRESET_LABEL } from "../scene/registry";
import type { Preset } from "../scene/types";
import * as A from "../state/actions";
import { computeAllArtboards } from "../state/proActions";
import { studio, useDoc, useStudio } from "../state/studio";
import { viewport } from "../state/viewport";
import { COMMANDS, shortcutLabel } from "./commands";
import { Picker, type PickerOption } from "./Picker";
import { RichTooltip } from "./RichTooltip";
import { VirtualizedIconGrid } from "./VirtualizedIconGrid";

const ARTBOARD_PRESET_OPTIONS: PickerOption<Preset>[] = [
  { value: "nature-2col", label: PRESET_LABEL["nature-2col"] ?? "Nature 2-col" },
  { value: "nature-1col", label: PRESET_LABEL["nature-1col"] ?? "Nature 1-col" },
  { value: "cell-2col", label: PRESET_LABEL["cell-2col"] ?? "Cell 2-col" },
  { value: "science-2col", label: PRESET_LABEL["science-2col"] ?? "Science 2-col" },
  { value: "cell-graphical-abstract", label: PRESET_LABEL["cell-graphical-abstract"] ?? "Graphical Abstract" },
  { value: "nih-r01", label: PRESET_LABEL["nih-r01"] ?? "NIH R01" },
];

export function LeftDock({ floating = false }: { floating?: boolean }) {
  const q = useStudio((s) => s.iconQuery);
  const category = useStudio((s) => s.iconCategory);
  const iconStyle = useStudio((s) => s.iconStyle);
  const zeroOnly = useStudio((s) => s.zeroOnly);
  const focusedId = useStudio((s) => s.iconFocusedId);
  const leftWidth = useStudio((s) => s.leftWidth);
  const activeArtboardId = useStudio((s) => s.activeArtboardId);
  const doc = useDoc().doc;
  const gridCols = floating ? 2 : leftWidth >= 440 ? 4 : leftWidth >= 340 ? 3 : 2;
  const symbolsList = useMemo(() => Object.values(doc.symbols ?? {}), [doc.symbols]);
  const artboardsList = useMemo(() => computeAllArtboards(doc), [doc]);
  const [symbolsOpen, setSymbolsOpen] = useState(symbolsList.length > 0);
  const [artboardsOpen, setArtboardsOpen] = useState(artboardsList.length > 1);
  const [newAbPreset, setNewAbPreset] = useState<Preset>("nature-1col");

  const dq = useDeferredValue(q);
  const catalogVer = useCatalogVersion();
  const failedVer = useFailedIconVersion();
  useSvgHydrationVersion();
  const wasm = useWasmStatus();

  const [wasmHits, setWasmHits] = useState<{ key: string; hits: Hit[] } | null>(null);
  const searchKey = `${dq.trim()}|${zeroOnly}|${catalogVer}`;

  useEffect(() => {
    const trimmed = dq.trim();
    if (!trimmed || wasm.status !== "ready") {
      setWasmHits(null);
      return;
    }
    let cancelled = false;
    const limit = Math.max(2500, CATALOG.length, wasm.loadedIcons);
    void wasmRuntime
      .search(trimmed, zeroOnly, limit)
      .then((hits) => {
        if (!cancelled) setWasmHits({ key: searchKey, hits });
      })
      .catch(() => {
        if (!cancelled) setWasmHits(null);
      });
    return () => {
      cancelled = true;
    };
  }, [dq, zeroOnly, wasm.status, wasm.loadedIcons, searchKey]);

  const localSearch = useMemo(
    () => searchIconsWithTotal(dq, { zeroOnly, category, style: iconStyle, excludeFailed: true }),
    [dq, zeroOnly, category, iconStyle, catalogVer, failedVer],
  );
  const localItems = useMemo(() => localSearch.items.map((r) => r.icon), [localSearch]);

  const activeWasm = wasmHits && wasmHits.key === searchKey ? wasmHits.hits : null;
  const results = useMemo(() => {
    return mergeLocalAndWasmHits(localItems, activeWasm, {
      zeroOnly,
      category,
      style: iconStyle,
      query: dq,
      excludeFailed: true,
    });
  }, [localItems, activeWasm, zeroOnly, category, iconStyle, dq, failedVer]);

  const displayTotal = activeWasm && activeWasm.length > 0 ? results.length : localSearch.total;

  const counts = useMemo(
    () => computeCategoryCounts(zeroOnly, true, iconStyle),
    [zeroOnly, iconStyle, catalogVer, failedVer],
  );

  const pendingCount = getPendingDecodeCount();
  const failedCount = getFailedIconIds().length;
  const findKey = shortcutLabel(COMMANDS.find((c) => c.id === "find-icon")?.keys);
  const isFiltered = Boolean(q.trim() || category !== "all" || iconStyle !== "all" || zeroOnly);

  return (
    <div className="dock left library-rail" aria-label="Medical illustration library" data-testid="left-library">
      <div className="lib-rail-head">
        <div className="row" style={{ gap: 6, marginBottom: 8 }}>
          <label className="lib-search-field grow">
            <Search size={14} aria-hidden="true" />
            <input
              id="icon-search"
              value={q}
              onChange={(e) => studio.set({ iconQuery: e.target.value })}
              placeholder="Search medical art…"
              aria-label="Search icons"
              onKeyDown={(e) => {
                if (e.key === "Enter" && results[0]) {
                  e.preventDefault();
                  A.placeIcon(results[0]);
                } else if (e.key === "Escape") {
                  e.preventDefault();
                  e.stopPropagation();
                  if (q) studio.set({ iconQuery: "" });
                  else (e.currentTarget as HTMLInputElement).blur();
                }
              }}
            />
            {q ? (
              <button
                type="button"
                className="icon xs"
                aria-label="Clear search"
                onClick={() => studio.set({ iconQuery: "" })}
              >
                <X size={12} />
              </button>
            ) : (
              findKey && <kbd>{findKey}</kbd>
            )}
          </label>
          {floating && (
            <button
              type="button"
              className="icon"
              aria-label="Close library"
              onClick={() => studio.set({ browserOpen: false })}
            >
              <X size={15} />
            </button>
          )}
        </div>

        {/* Aesthetic style filter: All | Editorial Flat | Studio 3D */}
        <div className="segment" role="group" aria-label="Illustration style" data-testid="icon-style-filter" style={{ marginBottom: 6 }}>
          {(
            [
              ["all", "All", "style-all"],
              ["editorial", "Editorial", "style-editorial"],
              ["studio", "Studio 3D", "style-studio"],
            ] as const
          ).map(([id, label, tipId]) => (
            <RichTooltip key={id} id={tipId} placement="bottom">
              <button
                type="button"
                data-testid={`style-chip-${id}`}
                className={iconStyle === id ? "active" : ""}
                onClick={() => studio.set({ iconStyle: id })}
              >
                {label}
              </button>
            </RichTooltip>
          ))}
        </div>

        {/* Wrapped category filter pills — all 11 categories stay visible and reflow cleanly at any sidebar width */}
        <div className="pill-rows" role="tablist" aria-label="Biology categories" data-testid="icon-category-chips">
          {ICON_CATEGORIES.map((cat) => {
            const active = category === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                role="tab"
                aria-selected={active}
                data-testid={`cat-chip-${cat.id}`}
                className={`filter-pill ${active ? "active" : ""}`}
                onClick={() => studio.set({ iconCategory: cat.id })}
              >
                {cat.shortLabel}
              </button>
            );
          })}
        </div>

        <div className="lib-meta-bar">
          <span className="mono muted" data-testid="icon-catalog-count">
            {displayTotal.toLocaleString()}{" "}
            {category === "all" && !q.trim()
              ? iconStyle === "editorial"
                ? "editorial"
                : iconStyle === "studio"
                  ? "shaded"
                  : "icons"
              : `of ${counts.all.toLocaleString()}`}
            {pendingCount > 0 ? " · …" : ""}
          </span>
          <div className="row" style={{ gap: 4 }}>
            <RichTooltip id="cc0-only" placement="bottom">
              <button
                type="button"
                className={`cc0-toggle ${zeroOnly ? "active" : ""}`}
                aria-pressed={zeroOnly}
                aria-label="Zero-Attribution · CC0/PD only"
                onClick={() => studio.set({ zeroOnly: !zeroOnly })}
              >
                <ShieldCheck size={11} />
                <span>CC0/PD</span>
              </button>
            </RichTooltip>
            {isFiltered && (
              <button
                type="button"
                className="clear-filters-btn"
                onClick={() => studio.set({ iconQuery: "", iconCategory: "all", iconStyle: "all", zeroOnly: false })}
              >
                Clear
              </button>
            )}
          </div>
        </div>

        {failedCount > 0 && (
          <div className="row" style={{ marginTop: 6 }}>
            <small className="grow">{failedCount} unavailable</small>
            <button type="button" className="secondary sm" onClick={() => retryFailedIconSvgs()}>
              <RefreshCw size={11} /> Retry
            </button>
          </div>
        )}
      </div>

      {/* 2-column spacious 114×90 neutral tile grid */}
      {results.length === 0 ? (
        <div className="lib-rail-empty">
          <small>No shaded artwork matches{q ? ` “${q}”` : " current filters"}.</small>
          <button
            type="button"
            className="secondary sm"
            style={{ marginTop: 10 }}
            onClick={() => studio.set({ iconQuery: "", iconCategory: "all", zeroOnly: false })}
          >
            Clear filters
          </button>
        </div>
      ) : (
        <VirtualizedIconGrid
          items={results}
          columns={gridCols}
          baseRowPitch={116}
          wellHeight={90}
          padX={12}
          gap={8}
          focusedId={focusedId}
          onFocusChange={(id) => studio.set({ iconFocusedId: id })}
          onPlace={(icon) => A.placeIcon(icon)}
          ariaLabel="Medical illustrations"
          testId="sidebar-icon-grid"
          enableDrag
        />
      )}

      {/* Collapsible Symbols & Multi-Artboards Pro Sections */}
      <div
        style={{
          borderTop: "1px solid var(--line)",
          padding: "6px 10px",
          display: "flex",
          flexDirection: "column",
          gap: 6,
          flex: "none",
          maxHeight: 220,
          overflowY: "auto",
        }}
      >
        {/* Symbols Section */}
        <div data-testid="left-symbols-section">
          <button
            type="button"
            className="row"
            style={{ width: "100%", padding: "3px 2px", fontSize: 11.5 }}
            aria-expanded={symbolsOpen}
            data-testid="toggle-symbols-section"
            onClick={() => setSymbolsOpen((v) => !v)}
          >
            <span className="row" style={{ gap: 5, justifyContent: "flex-start" }}>
              {symbolsOpen ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
              <Bookmark size={12} style={{ color: "var(--accent-text)" }} />
              <strong>Symbols</strong>
            </span>
            <span className="tag mono">{symbolsList.length}</span>
          </button>
          {symbolsOpen && (
            <div className="stack" style={{ gap: 4, marginTop: 5 }}>
              {symbolsList.length === 0 ? (
                <small className="muted" style={{ fontSize: 10.5 }}>
                  Select artwork and click Create Symbol in Inspector.
                </small>
              ) : (
                symbolsList.map((sym) => (
                  <div
                    key={sym.id}
                    data-testid={`symbol-item-${sym.id}`}
                    className="row"
                    style={{
                      padding: "4px 6px",
                      borderRadius: 5,
                      background: "var(--lift)",
                      border: "1px solid var(--line)",
                      gap: 6,
                    }}
                  >
                    <div className="grow" style={{ minWidth: 0 }}>
                      <div className="truncate" style={{ fontSize: 11.5, fontWeight: 500 }}>
                        {sym.name}
                      </div>
                      <small className="mono muted" style={{ fontSize: 9.5 }}>
                        {sym.widthMm}×{sym.heightMm} mm
                      </small>
                    </div>
                    <button
                      type="button"
                      className="secondary xs"
                      data-testid={`place-symbol-${sym.id}`}
                      onClick={() => A.placeSymbolInstance(sym.id)}
                    >
                      <Plus size={11} /> Place
                    </button>
                  </div>
                ))
              )}
            </div>
          )}
        </div>

        {/* Artboards Section */}
        <div data-testid="left-artboards-section" style={{ borderTop: "1px solid var(--line)", paddingTop: 5 }}>
          <button
            type="button"
            className="row"
            style={{ width: "100%", padding: "3px 2px", fontSize: 11.5 }}
            aria-expanded={artboardsOpen}
            data-testid="toggle-artboards-section"
            onClick={() => setArtboardsOpen((v) => !v)}
          >
            <span className="row" style={{ gap: 5, justifyContent: "flex-start" }}>
              {artboardsOpen ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
              <LayoutGrid size={12} style={{ color: "var(--secondary-accent)" }} />
              <strong>Artboards</strong>
            </span>
            <span className="tag mono">{artboardsList.length}</span>
          </button>
          {artboardsOpen && (
            <div className="stack" style={{ gap: 5, marginTop: 5 }}>
              {artboardsList.map((ab) => {
                const isActive = (activeArtboardId ?? "primary") === ab.id;
                return (
                  <div
                    key={ab.id}
                    data-testid={`artboard-item-${ab.id}`}
                    className="row"
                    style={{
                      padding: "4px 6px",
                      borderRadius: 5,
                      background: isActive ? "var(--accent-soft)" : "var(--lift)",
                      border: `1px solid ${isActive ? "var(--accent-border)" : "var(--line)"}`,
                      gap: 5,
                    }}
                  >
                    <button
                      type="button"
                      className="grow"
                      style={{
                        justifyContent: "flex-start",
                        padding: 0,
                        textAlign: "left",
                        flexDirection: "column",
                        alignItems: "flex-start",
                        gap: 1,
                      }}
                      onClick={() => {
                        A.setActiveArtboard(ab.id);
                        const cam = viewport.get().camera;
                        viewport.set({
                          camera: {
                            ...cam,
                            cx: ab.originMm[0] + ab.widthMm / 2,
                            cy: ab.originMm[1] + ab.heightMm / 2,
                          },
                          fitMode: false,
                        });
                      }}
                    >
                      <span className="truncate" style={{ fontSize: 11.5, fontWeight: isActive ? 600 : 500, maxWidth: "100%" }}>
                        {ab.name}
                      </span>
                      <small className="mono muted" style={{ fontSize: 9.5 }}>
                        {ab.widthMm}×{ab.heightMm} mm
                      </small>
                    </button>
                    {ab.id !== "primary" && (
                      <button
                        type="button"
                        className="icon xs"
                        aria-label={`Delete artboard ${ab.name}`}
                        data-testid={`delete-artboard-${ab.id}`}
                        onClick={() => A.removeSecondaryArtboard(ab.id)}
                      >
                        <Trash2 size={11} />
                      </button>
                    )}
                  </div>
                );
              })}

              <div className="row" style={{ gap: 4, marginTop: 2 }}>
                <div className="grow">
                  <Picker
                    ariaLabel="New artboard preset"
                    triggerTestId="add-artboard-preset-picker"
                    value={newAbPreset}
                    options={ARTBOARD_PRESET_OPTIONS}
                    onChange={setNewAbPreset}
                  />
                </div>
                <button
                  type="button"
                  className="secondary xs"
                  data-testid="add-artboard-btn"
                  onClick={() => A.addSecondaryArtboard(newAbPreset)}
                >
                  <Plus size={11} /> Add
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Pinned Expand Full Library footer */}
      <div className="lib-rail-foot">
        <RichTooltip id="expand-library" placement="top">
          <button
            type="button"
            className="secondary expand-lib-btn"
            data-testid="expand-library-btn"
            onClick={() => studio.set({ libraryOpen: true })}
          >
            <Maximize2 size={13} />
            <span>Expand Full Library</span>
          </button>
        </RichTooltip>
      </div>
    </div>
  );
}

export function Rail() {
  const open = useStudio((s) => s.browserOpen);
  return (
    <div className="dock left compact-rail" aria-label="Library rail" data-testid="compact-library-rail">
      <RichTooltip id="toggle-sidebar" placement="right">
        <button
          type="button"
          className={`icon ${open ? "active" : ""}`}
          aria-pressed={open}
          aria-label="Open illustration library"
          onClick={() => studio.set({ browserOpen: !open })}
        >
          <Search size={16} />
        </button>
      </RichTooltip>
      <RichTooltip id="expand-library" placement="right">
        <button
          type="button"
          className="icon"
          aria-label="Expand Full Library"
          data-testid="rail-expand-library-btn"
          onClick={() => studio.set({ libraryOpen: true })}
        >
          <Maximize2 size={16} />
        </button>
      </RichTooltip>
    </div>
  );
}

export function LicensePill({ spdx }: { spdx: CatalogIcon["spdx"] }) {
  const cls = spdx === "CC-BY-3.0" ? "tag amber" : ZERO_ATTRIBUTION.has(spdx) ? "tag green" : "tag";
  return <span className={cls}>{LICENSE_LABEL[spdx]}</span>;
}

export type { IconCategoryId };
