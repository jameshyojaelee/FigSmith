// Command Palette (⌘K), Keyboard Shortcuts Sheet (?), and Toast notification.
import { Command as CommandIcon, Search, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { drawerRows } from "../audit/presentation";
import { searchIcons } from "../catalog/catalog";
import * as A from "../state/actions";
import { docStore, studio, useStudio } from "../state/studio";
import { COMMANDS, shortcutLabel } from "./commands";
import { useReport } from "./ReviewerSheet";

type Entry = { key: string; title: string; hint: string; shortcut?: string; disabled: string | null; run: () => void };

export function CommandPalette() {
  const open = useStudio((s) => s.paletteOpen);
  const zeroOnly = useStudio((s) => s.zeroOnly);
  const [q, setQ] = useState("");
  const [i, setI] = useState(0);
  const prevFocus = useRef<HTMLElement | null>(null);
  const report = useReport();

  useEffect(() => {
    if (open) {
      prevFocus.current = document.activeElement as HTMLElement;
      setQ("");
      setI(0);
    }
  }, [open]);

  const entries = useMemo<Entry[]>(() => {
    const needle = q.trim().toLowerCase();
    const cmd = COMMANDS.filter(
      (c) => !needle || c.title.toLowerCase().includes(needle) || c.group.toLowerCase().includes(needle),
    ).map((c) => ({
      key: c.id,
      title: c.title,
      hint: c.group,
      shortcut: shortcutLabel(c.keys),
      disabled: c.disabled?.() ?? null,
      run: c.run,
    }));
    const icons =
      needle.length >= 2
        ? searchIcons(needle, { zeroOnly, limit: 6 }).map(({ icon }) => ({
            key: `icon:${icon.id}`,
            title: `Place illustration: ${icon.title}`,
            hint: `${icon.source} · ${icon.spdx}`,
            disabled: null,
            run: () => {
              studio.set({ view: "studio", hasActiveDoc: true, motionDockOpen: false });
              A.placeIcon(icon);
            },
          }))
        : [];
    const findings = drawerRows(docStore.doc, report)
      .filter((r) => r.focus && (!needle || `${r.rule} ${r.code} ${r.title}`.toLowerCase().includes(needle) || needle.startsWith("fig")))
      .slice(0, 6)
      .map((r) => ({
        key: `f:${r.key}`,
        title: `Jump to ${r.rule} ${r.code}`,
        hint: `${r.title} · ${r.object}`,
        disabled: null,
        run: () => A.focusFinding(r.focus!.nodeIds, r.focus!.boundsMm),
      }));
    const wordStart = (t: string) => t.toLowerCase().split(/[\s:·/(-]+/).some((w) => w.startsWith(needle));
    const ranked = [...cmd].sort(
      (a, b) => Number(!!a.disabled) - Number(!!b.disabled) || Number(!wordStart(a.title)) - Number(!wordStart(b.title)),
    );
    return [...ranked, ...icons, ...findings].slice(0, 60);
  }, [q, zeroOnly, report]);

  if (!open) return null;
  const closeP = () => {
    studio.set({ paletteOpen: false });
    prevFocus.current?.focus?.();
  };
  const exec = (e: Entry) => {
    if (e.disabled) return;
    closeP();
    e.run();
  };

  return (
    <div className="curtain" onClick={closeP}>
      <div
        className="palette"
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
        data-modal-open="true"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="palette-input-row">
          <Search size={15} className="muted" />
          <input
            autoFocus
            value={q}
            placeholder="Search commands, shaded illustrations, journal presets, findings…"
            aria-label="Command search"
            aria-controls="palette-list"
            aria-activedescendant={entries[i] ? `pal-${i}` : undefined}
            onChange={(e) => {
              setQ(e.target.value);
              setI(0);
            }}
            onKeyDown={(e) => {
              e.stopPropagation();
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setI(Math.min(entries.length - 1, i + 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setI(Math.max(0, i - 1));
              } else if (e.key === "Enter" && entries[i]) {
                exec(entries[i]);
              } else if (e.key === "Escape") {
                closeP();
              }
            }}
          />
          <kbd>Esc</kbd>
        </div>
        <ul id="palette-list" role="listbox">
          {entries.map((e, k) => (
            <li
              key={e.key}
              id={`pal-${k}`}
              role="option"
              aria-selected={k === i}
              aria-disabled={!!e.disabled}
              onMouseEnter={() => setI(k)}
              onClick={() => exec(e)}
            >
              <span className="t">
                {e.title}
                {e.disabled && <span className="muted"> — {e.disabled}</span>}
              </span>
              <span className="muted" style={{ fontSize: 11, whiteSpace: "nowrap" }}>
                {e.hint}
              </span>
              {e.shortcut && <kbd>{e.shortcut}</kbd>}
            </li>
          ))}
          {entries.length === 0 && <li className="muted">No matching commands</li>}
        </ul>
      </div>
    </div>
  );
}

export function ShortcutsSheet() {
  const open = useStudio((s) => s.shortcutsOpen);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        studio.set({ shortcutsOpen: false });
      }
    };
    window.addEventListener("keydown", onKey, true);
    return () => window.removeEventListener("keydown", onKey, true);
  }, [open]);

  if (!open) return null;
  const withKeys = COMMANDS.filter((c) => c.keys);
  return (
    <div className="curtain" onClick={() => studio.set({ shortcutsOpen: false })}>
      <div
        className="palette"
        role="dialog"
        aria-modal="true"
        aria-label="Keyboard shortcuts"
        data-modal-open="true"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sheet-title">
          <CommandIcon size={15} />
          <h3>Keyboard shortcuts</h3>
          <button type="button" className="icon" aria-label="Close shortcuts" onClick={() => studio.set({ shortcutsOpen: false })}>
            <X size={16} />
          </button>
        </div>
        <ul>
          {withKeys.map((c) => (
            <li key={c.id}>
              <span className="t">{c.title}</span>
              <kbd>{shortcutLabel(c.keys)}</kbd>
            </li>
          ))}
          <li>
            <span className="t">Motion Studio: Play / Pause (when timeline open)</span>
            <kbd>Space</kbd>
          </li>
          <li>
            <span className="t">Motion Studio: Rewind to 0.0 s</span>
            <kbd>Home</kbd>
          </li>
          <li>
            <span className="t">Motion Studio: Step −1 / +1 frame</span>
            <kbd>, · .</kbd>
          </li>
          <li>
            <span className="t">Motion Studio: Jump to previous / next beat</span>
            <kbd>[ · ]</kbd>
          </li>
          <li>
            <span className="t">Nudge 0.1 mm · Shift 1 mm · Alt 0.01 mm</span>
            <kbd>Arrows</kbd>
          </li>
          <li>
            <span className="t">Pan canvas temporarily</span>
            <kbd>Space + Drag</kbd>
          </li>
          <li>
            <span className="t">Zoom at cursor</span>
            <kbd>Pinch · Ctrl-scroll</kbd>
          </li>
          <li>
            <span className="t">Inline text: italic / bold / super / sub</span>
            <kbd>
              {shortcutLabel("Mod+I")} {shortcutLabel("Mod+B")} {shortcutLabel("Mod+.")} {shortcutLabel("Mod+,")}
            </kbd>
          </li>
        </ul>
      </div>
    </div>
  );
}

export function Toast({ bottomOffset = 0, rightOffset = 0 }: { bottomOffset?: number; rightOffset?: number }) {
  const t = useStudio((s) => s.toast);
  if (!t) return null;
  return (
    <div
      className={`toast ${t.tone}`}
      role={t.tone === "error" ? "alert" : "status"}
      style={{
        bottom: `calc(var(--bottom) + ${bottomOffset}px + 10px)`,
        right: `${rightOffset + 14}px`,
      }}
    >
      {t.text}
    </div>
  );
}
