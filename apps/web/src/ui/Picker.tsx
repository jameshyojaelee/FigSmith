// Accessible custom listbox Picker replacing all visible native <select> elements
// (docs/UI_CRAFT_REDESIGN.md §5). Portaled, viewport-clamped, typeahead, arrow/Home/End/Escape.
import { Check, ChevronDown } from "lucide-react";
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { createPortal } from "react-dom";

export type PickerOption<T extends string | number = string> = {
  value: T;
  label: string;
  searchText?: string;
  badge?: string;
  subtitle?: string;
  swatches?: readonly string[];
  disabled?: boolean;
};

type PickerProps<T extends string | number = string> = {
  id?: string;
  ariaLabel: string;
  value: T;
  options: readonly PickerOption<T>[];
  onChange: (value: T) => void;
  disabled?: boolean;
  className?: string;
  style?: CSSProperties;
  triggerTestId?: string;
  listTestId?: string;
  placeholder?: string;
  renderTriggerValue?: (opt: PickerOption<T> | undefined) => ReactNode;
  onHighlight?: (opt: PickerOption<T> | null) => void;
};

export function Picker<T extends string | number = string>({
  id,
  ariaLabel,
  value,
  options,
  onChange,
  disabled = false,
  className = "",
  style,
  triggerTestId,
  listTestId,
  placeholder = "Select…",
  renderTriggerValue,
  onHighlight,
}: PickerProps<T>) {
  const [open, setOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);
  const [pos, setPos] = useState<{ left: number; top: number; minWidth: number; maxHeight: number }>({
    left: 12,
    top: 12,
    minWidth: 160,
    maxHeight: 320,
  });
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const typeaheadRef = useRef<{ buf: string; timer: number }>({ buf: "", timer: 0 });
  const listId = useId();

  const selectedIdx = useMemo(() => Math.max(0, options.findIndex((o) => o.value === value)), [options, value]);
  const selectedOpt = options.find((o) => o.value === value);

  const openList = (initialIdx?: number) => {
    if (disabled || options.length === 0) return;
    const idx = initialIdx ?? selectedIdx;
    setActiveIdx(idx);
    setOpen(true);
    onHighlight?.(options[idx] ?? null);
  };

  const closeList = (restoreFocus = true) => {
    setOpen(false);
    onHighlight?.(null);
    if (restoreFocus) {
      requestAnimationFrame(() => triggerRef.current?.focus({ preventScroll: true }));
    }
  };

  const commitIdx = (idx: number) => {
    const opt = options[idx];
    if (!opt || opt.disabled) return;
    onChange(opt.value);
    closeList(true);
  };

  const moveActive = (next: number) => {
    if (!options.length) return;
    const clamped = Math.max(0, Math.min(options.length - 1, next));
    setActiveIdx(clamped);
    onHighlight?.(options[clamped] ?? null);
    const el = listRef.current?.querySelector<HTMLElement>(`[data-picker-idx="${clamped}"]`);
    el?.scrollIntoView({ block: "nearest" });
  };

  // Position and clamp the portaled listbox with 12 px viewport margin
  useLayoutEffect(() => {
    if (!open || !triggerRef.current) return;
    const update = () => {
      const tr = triggerRef.current;
      if (!tr) return;
      const rect = tr.getBoundingClientRect();
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const margin = 12;
      const minW = Math.min(Math.max(rect.width, 168), vw - margin * 2);
      const listEl = listRef.current;
      const listW = Math.max(minW, listEl?.offsetWidth ?? minW);
      const spaceBelow = vh - rect.bottom - margin - 4;
      const spaceAbove = rect.top - margin - 4;
      const openAbove = spaceBelow < 180 && spaceAbove > spaceBelow;
      const maxH = Math.min(320, Math.max(120, openAbove ? spaceAbove : spaceBelow));
      const actualH = Math.min(maxH, listEl?.scrollHeight ?? Math.min(maxH, options.length * 36 + 12));
      const left = Math.max(margin, Math.min(rect.left, vw - margin - listW));
      const top = openAbove ? Math.max(margin, rect.top - 4 - actualH) : Math.min(vh - margin - actualH, rect.bottom + 4);
      setPos({ left, top, minWidth: minW, maxHeight: maxH });
    };
    update();
    const raf = requestAnimationFrame(update);
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, true);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update, true);
    };
  }, [open, options.length]);

  // Focus listbox on open & scroll selected item into view
  useEffect(() => {
    if (!open) return;
    const listEl = listRef.current;
    listEl?.focus({ preventScroll: true });
    const selEl = listEl?.querySelector<HTMLElement>(`[data-picker-idx="${selectedIdx}"]`);
    selEl?.scrollIntoView({ block: "nearest" });
  }, [open, selectedIdx]);

  // Outside click closes cleanly
  useEffect(() => {
    if (!open) return;
    const onPointerDown = (e: PointerEvent) => {
      const target = e.target as Node | null;
      if (triggerRef.current?.contains(target) || listRef.current?.contains(target)) return;
      closeList(false);
    };
    window.addEventListener("pointerdown", onPointerDown, true);
    return () => window.removeEventListener("pointerdown", onPointerDown, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  // Clear highlight on unmount
  useEffect(() => {
    return () => {
      clearTimeout(typeaheadRef.current.timer);
      onHighlight?.(null);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleTypeahead = (ch: string) => {
    const ta = typeaheadRef.current;
    ta.buf = (ta.buf + ch).toLowerCase();
    clearTimeout(ta.timer);
    ta.timer = window.setTimeout(() => {
      ta.buf = "";
    }, 650);
    const start = open ? activeIdx : selectedIdx;
    for (let offset = 0; offset < options.length; offset++) {
      const idx = (start + offset) % options.length;
      const opt = options[idx];
      if (opt.disabled) continue;
      const hay = (opt.searchText ?? opt.label).toLowerCase();
      if (hay.startsWith(ta.buf) || (ta.buf.length >= 2 && hay.includes(ta.buf))) {
        if (open) moveActive(idx);
        else onChange(opt.value);
        return;
      }
    }
  };

  const onTriggerKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>) => {
    if (disabled) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      e.stopPropagation();
      openList(selectedIdx);
    } else if (e.key.length === 1 && !e.metaKey && !e.ctrlKey && !e.altKey) {
      e.preventDefault();
      e.stopPropagation();
      handleTypeahead(e.key);
    }
  };

  const onListKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    e.stopPropagation();
    if (e.key === "Escape") {
      e.preventDefault();
      closeList(true);
    } else if (e.key === "Tab") {
      closeList(false);
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      moveActive(activeIdx + 1);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      moveActive(activeIdx - 1);
    } else if (e.key === "Home") {
      e.preventDefault();
      moveActive(0);
    } else if (e.key === "End") {
      e.preventDefault();
      moveActive(options.length - 1);
    } else if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      commitIdx(activeIdx);
    } else if (e.key.length === 1 && !e.metaKey && !e.ctrlKey && !e.altKey) {
      e.preventDefault();
      handleTypeahead(e.key);
    }
  };

  return (
    <>
      <button
        ref={triggerRef}
        id={id}
        type="button"
        role="combobox"
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        data-testid={triggerTestId}
        disabled={disabled}
        className={`picker-trigger ${className}`.trim()}
        style={style}
        onClick={() => (open ? closeList(false) : openList(selectedIdx))}
        onKeyDown={onTriggerKeyDown}
      >
        <span className="picker-trigger-content">
          {renderTriggerValue ? (
            renderTriggerValue(selectedOpt)
          ) : selectedOpt ? (
            <>
              {selectedOpt.swatches && selectedOpt.swatches.length > 0 && (
                <span className="picker-swatches" aria-hidden>
                  {selectedOpt.swatches.map((hex, i) => (
                    <span key={i} className="swatch" style={{ background: hex }} />
                  ))}
                </span>
              )}
              <span className="picker-trigger-label">{selectedOpt.label}</span>
              {selectedOpt.badge && <span className="picker-badge">{selectedOpt.badge}</span>}
            </>
          ) : (
            <span className="hint">{placeholder}</span>
          )}
        </span>
        <ChevronDown size={14} className={`picker-chevron ${open ? "open" : ""}`} aria-hidden />
      </button>

      {open &&
        createPortal(
          <div
            ref={listRef}
            id={listId}
            role="listbox"
            tabIndex={-1}
            aria-label={ariaLabel}
            aria-activedescendant={`${listId}-opt-${activeIdx}`}
            data-picker-open="true"
            data-testid={listTestId}
            className="picker-listbox glass"
            style={{
              position: "fixed",
              left: pos.left,
              top: pos.top,
              minWidth: pos.minWidth,
              maxWidth: "min(360px, calc(100vw - 24px))",
              maxHeight: pos.maxHeight,
              zIndex: 96,
            }}
            onKeyDown={onListKeyDown}
            onMouseLeave={() => onHighlight?.(null)}
          >
            {options.map((opt, idx) => {
              const selected = opt.value === value;
              const active = idx === activeIdx;
              return (
                <button
                  key={String(opt.value)}
                  id={`${listId}-opt-${idx}`}
                  type="button"
                  role="option"
                  data-picker-idx={idx}
                  aria-selected={selected}
                  disabled={opt.disabled}
                  className={`picker-option ${active ? "active" : ""} ${selected ? "selected" : ""}`}
                  onMouseEnter={() => {
                    setActiveIdx(idx);
                    onHighlight?.(opt);
                  }}
                  onClick={() => commitIdx(idx)}
                >
                  <span className="picker-option-check" aria-hidden>
                    {selected ? <Check size={14} /> : null}
                  </span>
                  <span className="picker-option-body">
                    <span className="picker-option-main">
                      {opt.swatches && opt.swatches.length > 0 && (
                        <span className="picker-swatches" aria-hidden>
                          {opt.swatches.map((hex, i) => (
                            <span key={i} className="swatch" style={{ background: hex }} />
                          ))}
                        </span>
                      )}
                      <span className="picker-option-label">{opt.label}</span>
                      {opt.badge && <span className="picker-badge">{opt.badge}</span>}
                    </span>
                    {opt.subtitle && <span className="picker-option-sub">{opt.subtitle}</span>}
                  </span>
                </button>
              );
            })}
          </div>,
          document.body,
        )}
    </>
  );
}
