// Expanded 1120×780 6-column LibraryDialog modal (docs/UI_CRAFT_REDESIGN.md §4).
// Shares query, category, zeroOnly license filter, and focused ID with LeftDock.
// Traps Tab, sets background inert, suspends canvas hotkeys, restores focus on Escape.
import { RefreshCw, Search, X } from "lucide-react";
import { useDeferredValue, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useWasmStatus, wasmRuntime } from "../bridge/engine";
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
  type IconCategoryId,
} from "../catalog/catalog";
import type { Hit } from "../bridge/rpcTypes";
import * as A from "../state/actions";
import { studio, useStudio } from "../state/studio";
import { CategoryGlyph } from "./CategoryGlyph";
import { Picker, type PickerOption } from "./Picker";
import { VirtualizedIconGrid } from "./VirtualizedIconGrid";

const LICENSE_OPTIONS: PickerOption<"all" | "zero">[] = [
  { value: "all", label: "All licenses", subtitle: "CC0, PD, MIT, CC BY 3.0 & 4.0" },
  { value: "zero", label: "Zero-Attribution (CC0 / PD)", subtitle: "No figure-legend credit required" },
];

export function LibraryDialog() {
  const open = useStudio((s) => s.libraryOpen);
  const q = useStudio((s) => s.iconQuery);
  const category = useStudio((s) => s.iconCategory);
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

  // Capture opener focus and focus search field on open
  useEffect(() => {
    if (!open) return;
    openerRef.current = document.activeElement as HTMLElement | null;
    requestAnimationFrame(() => searchRef.current?.focus({ preventScroll: true }));
  }, [open]);

  // Responsive column count: 6 columns at 1280/1440, reduces gracefully on narrow width or text scaling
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

  // Focus trap & Escape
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

  // Authoritative Rust WASM search over full installed pack (no 120 cap; discard stale responses by searchKey)
  useEffect(() => {
    if (!open) return;
    const trimmed = dq.trim();
    if (!trimmed || wasm.status !== "ready") {
      setWasmHits(null);
      return;
    }
    let cancelled = false;
    const limit = Math.max(4000, CATALOG.length, wasm.loadedIcons);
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

  const localItems = useMemo(
    () => searchIconsWithTotal(dq, { zeroOnly, category, excludeFailed: true }).items.map((r) => r.icon),
    [dq, zeroOnly, category, catalogVer, failedVer],
  );

  const results = useMemo(() => {
    const activeWasm = wasmHits && wasmHits.key === searchKey ? wasmHits.hits : null;
    return mergeLocalAndWasmHits(localItems, activeWasm, {
      zeroOnly,
      category,
      query: dq,
      excludeFailed: true,
    });
  }, [localItems, wasmHits, searchKey, zeroOnly, category, dq, failedVer]);

  const counts = useMemo(
    () => computeCategoryCounts(zeroOnly, true),
    [zeroOnly, catalogVer, failedVer],
  );

  if (!open) return null;

  const pendingCount = getPendingDecodeCount();
  const failedCount = getFailedIconIds().length;
  const effectiveCategory: IconCategoryId = dq.trim() && category === "featured" ? "all" : category;

  const handlePlace = (icon: CatalogIcon) => {
    if (A.placeIcon(icon)) {
      closeDialog(false);
      requestAnimationFrame(() => {
        document.querySelector<HTMLElement>('[data-testid="stage"]')?.focus({ preventScroll: true });
      });
    }
  };

  return (
    <>
      <div className="scrim" onClick={() => closeDialog(true)} />
      <div
        ref={dialogRef}
        className="modal library-dialog"
        role="dialog"
        aria-modal="true"
        aria-label="Full icon library"
        data-modal-open="true"
        data-testid="library-dialog"
      >
        <div className="lib-header">
          <label className="search lib-search">
            <Search size={15} aria-hidden />
            <input
              ref={searchRef}
              value={q}
              onChange={(e) => studio.set({ iconQuery: e.target.value })}
              placeholder={`Search ${counts.all.toLocaleString()} scientific vector icons…`}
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
                className="btn icon sm"
                aria-label="Clear library search"
                onClick={() => studio.set({ iconQuery: "" })}
              >
                <X size={13} />
              </button>
            )}
          </label>

          <span className="hint lib-count" data-testid="library-dialog-count">
            Showing <b>{results.length.toLocaleString()}</b> icons
            {pendingCount > 0 ? " · Loading…" : ""}
          </span>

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
            className="btn icon"
            aria-label="Close icon library"
            onClick={() => closeDialog(true)}
          >
            <X size={16} />
          </button>
        </div>

        <div className="lib-body">
          <nav className="lib-sidebar" aria-label="Icon categories">
            {ICON_CATEGORIES.map((cat) => {
              const active = effectiveCategory === cat.id;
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
                  <span className="grow">{cat.label}</span>
                  <span className="lib-cat-count">{counts[cat.id].toLocaleString()}</span>
                </button>
              );
            })}
          </nav>

          <div ref={resultsPaneRef} className="lib-results">
            {failedCount > 0 && (
              <div className="lib-status-bar">
                <span className="hint">{failedCount} icons unavailable to decode</span>
                <button type="button" className="btn sm outline" onClick={() => retryFailedIconSvgs()}>
                  <RefreshCw size={12} /> Retry
                </button>
              </div>
            )}
            {results.length === 0 ? (
              <div className="lib-empty">
                <div style={{ fontWeight: 600 }}>No matching icons</div>
                <div className="hint" style={{ marginTop: 4 }}>
                  {q ? `No results for “${q}” in ${ICON_CATEGORIES.find((c) => c.id === effectiveCategory)?.label ?? "All"}.` : "No icons match the current filter."}
                </div>
                <button
                  type="button"
                  className="btn outline sm"
                  style={{ marginTop: 10 }}
                  onClick={() => studio.set({ iconQuery: "", iconCategory: "all" })}
                >
                  Reset search &amp; category
                </button>
              </div>
            ) : (
              <VirtualizedIconGrid
                items={results}
                columns={cols}
                baseRowPitch={148}
                wellHeight={116}
                padX={20}
                gap={12}
                focusedId={focusedId}
                onFocusChange={(id) => studio.set({ iconFocusedId: id })}
                onPlace={handlePlace}
                ariaLabel="Full icon library results"
                testId="library-dialog-grid"
                enableDrag={false}
              />
            )}
          </div>
        </div>
      </div>
    </>
  );
}
