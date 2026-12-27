// Expanded min(1120px, 92vw) × 84vh 6-column LibraryDialog (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §5).
// Shares query, category, zeroOnly license filter, and focused ID with LeftDock.
// Pure shaded biomedical art only; Escape closes and restores focus cleanly.
import { RefreshCw, Search, X } from "lucide-react";
import { useDeferredValue, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useWasmStatus, wasmRuntime } from "../bridge/engine";
import type { Hit } from "../bridge/rpcTypes";
import {
  CATALOG,
  computeCategoryCounts,
  getFailedIconIds,
  getPendingDecodeCount,
  ICON_CATEGORIES,
  mergeLocalAndWasmHits,
  retryFailedIconSvgs,
  searchIconsWithTotal,
  useCatalogVersion,
  useFailedIconVersion,
  useSvgHydrationVersion,
  type CatalogIcon,
} from "../catalog/catalog";
import * as A from "../state/actions";
import { studio, useStudio } from "../state/studio";
import { CategoryGlyph } from "./CategoryGlyph";
import { Picker, type PickerOption } from "./Picker";
import { VirtualizedIconGrid } from "./VirtualizedIconGrid";

const LICENSE_OPTIONS: PickerOption<"all" | "zero">[] = [
  {
    value: "all",
    label: "All approved licenses",
    subtitle: "NIH BioArt (PD/CC0 & HRA CC BY 4.0), Servier (CC BY 3.0), FigSmith Studio & Editorial (CC0)",
  },
  { value: "zero", label: "Zero-Attribution (CC0 / PD)", subtitle: "No figure-legend credit required" },
];

export function LibraryDialog() {
  const open = useStudio((s) => s.libraryOpen);
  const q = useStudio((s) => s.iconQuery);
  const category = useStudio((s) => s.iconCategory);
  const iconStyle = useStudio((s) => s.iconStyle);
  const zeroOnly = useStudio((s) => s.zeroOnly);
  const focusedId = useStudio((s) => s.iconFocusedId);

  const dq = useDeferredValue(q);
  const catalogVer = useCatalogVersion();
  const failedVer = useFailedIconVersion();
  useSvgHydrationVersion();
  const wasm = useWasmStatus();

  const [wasmHits, setWasmHits] = useState<{ key: string; hits: Hit[] } | null>(null);
  const [cols, setCols] = useState(6);

  const openerRef = useRef<HTMLElement | null>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const resultsPaneRef = useRef<HTMLDivElement>(null);

  const searchKey = `${dq.trim()}|${zeroOnly}|${catalogVer}`;

  useEffect(() => {
    if (!open) return;
    openerRef.current = document.activeElement as HTMLElement | null;
    requestAnimationFrame(() => searchRef.current?.focus({ preventScroll: true }));
  }, [open]);

  useLayoutEffect(() => {
    if (!open || !resultsPaneRef.current) return;
    const el = resultsPaneRef.current;
    const measure = () => {
      const w = el.clientWidth;
      const rootPx = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
      const scale = Math.max(1, rootPx / 16);
      const targetMin = 128 * scale;
      const maxCols = Math.min(6, Math.max(2, Math.floor((w - 28) / targetMin)));
      setCols(maxCols);
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [open]);

  const closeDialog = (restoreOpener = true) => {
    studio.set({ libraryOpen: false });
    if (restoreOpener) {
      requestAnimationFrame(() => openerRef.current?.focus?.({ preventScroll: true }));
    }
  };

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (document.querySelector('[data-picker-open="true"]')) return;
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        closeDialog(true);
        return;
      }
      if (e.key === "Tab" && dialogRef.current) {
        const focusables = [
          ...dialogRef.current.querySelectorAll<HTMLElement>(
            'button:not([disabled]):not([tabindex="-1"]), input:not([disabled]), [tabindex="0"]',
          ),
        ];
        if (!focusables.length) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  useEffect(() => {
    if (!open) return;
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
  }, [open, dq, zeroOnly, wasm.status, wasm.loadedIcons, searchKey]);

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

  if (!open) return null;

  const pendingCount = getPendingDecodeCount();
  const failedCount = getFailedIconIds().length;

  const handlePlace = (icon: CatalogIcon) => {
    if (A.placeIcon(icon)) {
      closeDialog(false);
      requestAnimationFrame(() => {
        document.querySelector<HTMLElement>('[data-testid="stage"]')?.focus({ preventScroll: true });
      });
    }
  };

  return (
    <div className="curtain" onClick={() => closeDialog(true)}>
      <div
        ref={dialogRef}
        className="modal library-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="Full medical illustration library"
        data-modal-open="true"
        data-testid="library-dialog"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="lib-header">
          <label className="lib-search-field lib-search">
            <Search size={15} aria-hidden="true" />
            <input
              ref={searchRef}
              value={q}
              onChange={(e) => studio.set({ iconQuery: e.target.value })}
              placeholder={`Search ${counts.all.toLocaleString()} shaded medical illustrations…`}
              aria-label="Search full icon library"
              onKeyDown={(e) => {
                e.stopPropagation();
                if (e.key === "Enter" && results[0]) {
                  e.preventDefault();
                  handlePlace(results[0]);
                } else if (e.key === "Escape") {
                  e.preventDefault();
                  closeDialog(true);
                }
              }}
            />
            {q && (
              <button
                type="button"
                className="icon xs"
                aria-label="Clear library search"
                onClick={() => studio.set({ iconQuery: "" })}
              >
                <X size={13} />
              </button>
            )}
          </label>

          <span className="mono muted lib-count" data-testid="library-dialog-count">
            Showing <strong style={{ color: "var(--text)" }}>{displayTotal.toLocaleString()}</strong> illustrations
            {pendingCount > 0 ? " · Loading…" : ""}
          </span>

          <div className="segment" role="group" aria-label="Library illustration style" style={{ width: 210, flex: "none" }}>
            {(
              [
                ["all", "All"],
                ["editorial", "Editorial"],
                ["studio", "Studio 3D"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                className={iconStyle === id ? "active" : ""}
                onClick={() => studio.set({ iconStyle: id })}
              >
                {label}
              </button>
            ))}
          </div>

          <div style={{ width: 224, flex: "none" }}>
            <Picker
              ariaLabel="Library license filter"
              triggerTestId="library-license-picker"
              value={zeroOnly ? "zero" : "all"}
              options={LICENSE_OPTIONS}
              onChange={(val) => studio.set({ zeroOnly: val === "zero" })}
            />
          </div>

          <button
            type="button"
            className="icon"
            aria-label="Close icon library"
            onClick={() => closeDialog(true)}
          >
            <X size={16} />
          </button>
        </div>

        <div className="lib-body">
          <nav className="lib-sidebar" aria-label="Icon categories">
            {ICON_CATEGORIES.map((cat) => {
              const active = category === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  className={`lib-cat-btn ${active ? "active" : ""}`}
                  aria-current={active ? "true" : undefined}
                  data-testid={`lib-cat-${cat.id}`}
                  onClick={() => studio.set({ iconCategory: cat.id })}
                >
                  <CategoryGlyph id={cat.id} size={14} />
                  <span className="grow truncate">{cat.label}</span>
                  <span className="lib-cat-count mono">{counts[cat.id].toLocaleString()}</span>
                </button>
              );
            })}
          </nav>

          <div ref={resultsPaneRef} className="lib-results">
            {failedCount > 0 && (
              <div className="lib-status-bar">
                <small>{failedCount} illustrations unavailable to decode</small>
                <button type="button" className="secondary sm" onClick={() => retryFailedIconSvgs()}>
                  <RefreshCw size={12} /> Retry
                </button>
              </div>
            )}
            {results.length === 0 ? (
              <div className="lib-empty">
                <strong>No matching illustrations</strong>
                <small style={{ marginTop: 4 }}>
                  {q
                    ? `No results for “${q}” in ${ICON_CATEGORIES.find((c) => c.id === category)?.label ?? "All"}.`
                    : "No shaded illustrations match the current filter."}
                </small>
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
                columns={cols}
                baseRowPitch={144}
                wellHeight={114}
                padX={18}
                gap={10}
                focusedId={focusedId}
                onFocusChange={(id) => studio.set({ iconFocusedId: id })}
                onPlace={handlePlace}
                ariaLabel="Full medical illustration library results"
                testId="library-dialog-grid"
                enableDrag={false}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
