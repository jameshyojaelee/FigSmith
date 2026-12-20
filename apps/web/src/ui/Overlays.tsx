// Command Palette (Mod+K), Shortcuts & Mode Help sheet (Mod+/), start screen, toast.
import { FileUp, LayoutTemplate, Microscope, Network, Workflow } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { drawerRows } from "../audit/presentation";
import { searchIcons } from "../catalog/catalog";
import { PRESET_LABEL } from "../scene/registry";
import * as A from "../state/actions";
import { docStore, newBlankDocument, openTemplate, studio, useStudio } from "../state/studio";
import { TEMPLATES, type StudioMode } from "../templates/templates";
import { COMMANDS, shortcutLabel } from "./commands";
import { useReport } from "./Inspector";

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
            title: `Place icon: ${icon.title}`,
            hint: `${icon.source} · ${icon.spdx}`,
            disabled: null,
            run: () => A.placeIcon(icon),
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
    <>
      <div className="scrim" onClick={closeP} />
      <div className="palette glass" role="dialog" aria-label="Command palette" data-modal-open="true">
        <input
          autoFocus
          value={q}
          placeholder="Search commands, icons, journal presets, preflight findings…"
          aria-label="Command search"
          aria-controls="palette-list"
          aria-activedescendant={entries[i] ? `pal-${i}` : undefined}
          onChange={(e) => {
            setQ(e.target.value);
            setI(0);
          }}
          onKeyDown={(e) => {
            e.stopPropagation();
            if (e.key === "ArrowDown") (e.preventDefault(), setI(Math.min(entries.length - 1, i + 1)));
            else if (e.key === "ArrowUp") (e.preventDefault(), setI(Math.max(0, i - 1)));
            else if (e.key === "Enter" && entries[i]) exec(entries[i]);
            else if (e.key === "Escape") closeP();
          }}
        />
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
                {e.disabled && <span className="hint"> — {e.disabled}</span>}
              </span>
              <span className="hint" style={{ whiteSpace: "nowrap" }}>
                {e.hint}
              </span>
              {e.shortcut && <span className="kbd">{e.shortcut}</span>}
            </li>
          ))}
          {entries.length === 0 && <li className="hint">No matches</li>}
        </ul>
      </div>
    </>
  );
}

const MODE_HINTS = [
  { mode: "Plate", text: "Pick a journal width in the Inspector or Build Plate, then drop plots or icons into lettered cells." },
  { mode: "Pathway", text: "Press M and drag to place a membrane, dock a receptor by its port, then L to connect a target." },
  { mode: "Workflow", text: "Place a plate or tube from Brushes and connect steps with L." },
];

export function ShortcutsSheet() {
  const open = useStudio((s) => s.shortcutsOpen);
  if (!open) return null;
  const withKeys = COMMANDS.filter((c) => c.keys);
  return (
    <>
      <div className="scrim" onClick={() => studio.set({ shortcutsOpen: false })} />
      <div
        className="palette glass"
        role="dialog"
        aria-label="Keyboard shortcuts"
        data-modal-open="true"
        onKeyDown={(e) => e.key === "Escape" && studio.set({ shortcutsOpen: false })}
      >
        <div style={{ padding: "12px 16px", borderBottom: "1px solid var(--line)", fontWeight: 600 }}>
          Keyboard shortcuts &amp; Studio modes
        </div>
        <ul>
          {MODE_HINTS.map((h) => (
            <li key={h.mode} style={{ alignItems: "flex-start" }}>
              <span className="pill" style={{ marginTop: 1 }}>
                {h.mode}
              </span>
              <span className="hint" style={{ flex: 1 }}>
                {h.text}
              </span>
            </li>
          ))}
          {withKeys.map((c) => (
            <li key={c.id}>
              <span className="t">{c.title}</span>
              <span className="kbd">{shortcutLabel(c.keys)}</span>
            </li>
          ))}
          <li>
            <span className="t">Nudge 0.1 mm · Shift 1 mm · Option/Alt 0.01 mm</span>
            <span className="kbd">Arrows</span>
          </li>
          <li>
            <span className="t">Pan</span>
            <span className="kbd">Space-drag · two-finger scroll</span>
          </li>
          <li>
            <span className="t">Zoom at pointer</span>
            <span className="kbd">Pinch · Ctrl-scroll</span>
          </li>
          <li>
            <span className="t">Text: italic / bold / super / sub</span>
            <span className="kbd">
              {shortcutLabel("Mod+I")} {shortcutLabel("Mod+B")} {shortcutLabel("Mod+.")} {shortcutLabel("Mod+,")}
            </span>
          </li>
        </ul>
      </div>
    </>
  );
}

export function StartScreen() {
  const started = useStudio((s) => s.started);
  if (started) return null;
  const modes: { id: StudioMode; title: string; icon: React.ReactNode; body: string; example: string }[] = [
    {
      id: "plate",
      title: "Manuscript Multi-Panel Plate",
      icon: <Microscope size={18} />,
      body: "Nature two-column 183 mm with journal millimeter grids, lettered panels and BioSuite drop frames.",
      example: "nature-multipanel",
    },
    {
      id: "pathway",
      title: "Pathway & Mechanism",
      icon: <Network size={18} />,
      body: "Curved lipid bilayer with receptor docking, 130° B-DNA and SBGN activation / inhibition arrows.",
      example: "cart-tcr",
    },
    {
      id: "workflow",
      title: "Workflow & Graphical Abstract",
      icon: <Workflow size={18} />,
      body: "Timelines, labware and microplates at Cell 1200×1200 or Elsevier 1328×531 px.",
      example: "crispr-timeline",
    },
  ];
  return (
    <div className="start" role="dialog" aria-label="Start" data-modal-open="true">
      <div className="start-card">
        <div className="row" style={{ marginTop: 0 }}>
          <span className="mark-dot" style={{ width: 28, height: 28, fontSize: 15 }}>
            F
          </span>
          <div className="grow">
            <div style={{ fontSize: 20, fontWeight: 700, lineHeight: "26px" }}>FigSmith Studio</div>
            <div className="hint">Local-first scientific figures at final printed size. No account, no upload.</div>
          </div>
        </div>
        <div className="suite" style={{ marginTop: 10 }}>
          {[
            ["pStash", "#A78BFA"],
            ["FlowCyto", "#38BDF8"],
            ["SigCurve", "#60A5FA"],
            ["Pixelogy", "#F59E0B"],
            ["FigSmith", "#34D399"],
          ].map(([n, c]) => (
            <span key={n}>
              <span className="dot" style={{ background: c }} />
              {n}
            </span>
          ))}
        </div>
        <div className="mode-cards">
          {modes.map((m) => (
            <div key={m.id} className="mode-card">
              <div className="row" style={{ marginTop: 0, fontWeight: 600 }}>
                {m.icon}
                {m.title}
              </div>
              <div className="hint grow">{m.body}</div>
              <div className="row" style={{ flexWrap: "wrap" }}>
                <button type="button" className="btn primary sm" onClick={() => newBlankDocument(m.id)}>
                  New
                </button>
                <button
                  type="button"
                  className="btn outline sm"
                  onClick={() => {
                    studio.set({ started: true });
                    void A.openDocument();
                  }}
                >
                  <FileUp size={13} /> Open
                </button>
                <button type="button" className="btn outline sm" onClick={() => openTemplate(m.example)}>
                  <LayoutTemplate size={13} /> Try example
                </button>
              </div>
            </div>
          ))}
        </div>
        <div className="hint" style={{ marginTop: 14 }}>
          Examples are labeled synthetic documents. Presets: {PRESET_LABEL["nature-2col"]}, {PRESET_LABEL["cell-graphical-abstract"]},{" "}
          {PRESET_LABEL["elsevier-graphical-abstract"]}. {TEMPLATES.length} starter templates.
          <button type="button" className="btn sm" style={{ marginLeft: 8 }} onClick={() => studio.set({ started: true })}>
            Continue with current example
          </button>
        </div>
      </div>
    </div>
  );
}

export function Toast() {
  const t = useStudio((s) => s.toast);
  if (!t) return null;
  return (
    <div className={`toast glass ${t.tone}`} role={t.tone === "error" ? "alert" : "status"}>
      {t.text}
    </div>
  );
}
