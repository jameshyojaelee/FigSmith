// Studio shell: 46 px toolbar · notice rows · [left | stage | right (Inspector / Personal AI)] · 28 px status.
import { X } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { getNativePrivacyTier, macTauri, updateNativeDocumentSensitivity } from "../bridge/platform";
import { mm3 } from "../scene/canonical";
import * as A from "../state/actions";
import { docStore, studio, useDoc, useStudio } from "../state/studio";
import { Notices, StatusBar, Toolbar } from "./Chrome";
import { COMMANDS, matches } from "./commands";
import { Inspector } from "./Inspector";
import { computeLayout } from "./layout";
import { LeftDock, Rail } from "./LeftDock";
import { LibraryDialog } from "./LibraryDialog";
import { CommandPalette, ShortcutsSheet, StartScreen, Toast } from "./Overlays";
import { PersonalAiDrawer } from "./PersonalAiDrawer";
import { PlateBuilderDialog } from "./PlateBuilderDialog";
import { isTyping, Stage } from "./Stage";

function useWindowSize() {
  const [s, set] = useState({ w: window.innerWidth, h: window.innerHeight });
  useEffect(() => {
    const on = () => set({ w: window.innerWidth, h: window.innerHeight });
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);
  return s;
}

export function App() {
  const { w, h } = useWindowSize();
  const chrome = useStudio((s) => s.chrome);
  const browserOpen = useStudio((s) => s.browserOpen);
  const inspectorOpen = useStudio((s) => s.inspectorOpen);
  const aiDrawerOpen = useStudio((s) => s.aiDrawerOpen);
  const libraryOpen = useStudio((s) => s.libraryOpen);
  const plateBuilderOpen = useStudio((s) => s.plateBuilderOpen);
  const docSnap = useDoc();
  const layout = computeLayout(w, h, { macTauri });

  const shellRef = useRef<HTMLDivElement>(null);
  const inspectorBodyRef = useRef<HTMLDivElement | null>(null);
  const savedScrollTop = useRef(0);

  // Retain Inspector scroll position across Personal AI swap in the right track (§2)
  useLayoutEffect(() => {
    const el = inspectorBodyRef.current;
    if (!el) return;
    if (aiDrawerOpen) {
      savedScrollTop.current = el.scrollTop;
    } else {
      el.scrollTop = savedScrollTop.current;
    }
  }, [aiDrawerOpen]);

  // Make background shell inert while full-screen modal dialogs are open (§4, §5)
  useEffect(() => {
    const el = shellRef.current as (HTMLDivElement & { inert?: boolean }) | null;
    if (!el) return;
    const isModal = libraryOpen || plateBuilderOpen;
    el.inert = isModal;
    if (isModal) el.setAttribute("aria-hidden", "true");
    else el.removeAttribute("aria-hidden");
  }, [libraryOpen, plateBuilderOpen]);

  useEffect(() => {
    document.documentElement.dataset.chrome = chrome;
    document.documentElement.dataset.macTauri = String(macTauri);
  }, [chrome]);

  useEffect(() => {
    void getNativePrivacyTier().then((t) => {
      if (t) studio.set({ privacyTier: t });
    });
  }, []);
  useEffect(() => {
    const nodes = Object.values(docSnap.doc.nodes);
    const hasLinkedPanelNode = nodes.some((n) => n.type === "linked_panel");
    const hasRasterNode = Object.values(docSnap.doc.provenance).some((s) =>
      s.history.some((h) => h.media.mime === "image/png"),
    );
    const hasUserTextOrBoundValues = nodes.some(
      (n) => n.type === "text" || (n.type === "microplate" && n.wells.some((w) => w.status === "ok")),
    );
    void updateNativeDocumentSensitivity({
      hasRasterNode,
      hasLinkedPanelNode,
      hasUnknownMedia: false,
      hasUserTextOrBoundValues,
    });
  }, [docSnap.rev, docSnap.doc]);

  // Global keymap: composition -> open modal/picker -> focused editor -> canvas.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.isComposing) return;
      const st = studio.get();
      if (st.paletteOpen || st.editingText || st.libraryOpen || st.plateBuilderOpen) return;
      if (document.querySelector('[data-picker-open="true"]')) return;
      const typing = isTyping(e);
      if (e.key === "Escape") {
        if (st.aiDrawerOpen) {
          studio.set({ aiDrawerOpen: false });
          requestAnimationFrame(() => document.getElementById("personal-ai-trigger")?.focus());
          return;
        }
        if (st.shortcutsOpen) return studio.set({ shortcutsOpen: false });
        if (st.browserOpen && layout.left.mode !== "browser") return studio.set({ browserOpen: false });
        studio.set({ selection: [], tool: "select" });
        docStore.preview(null);
        return;
      }
      for (const c of COMMANDS) {
        if (!c.keys) continue;
        const bare = !c.keys.includes("Mod");
        if (bare && typing) continue;
        if (!bare && typing && !["palette", "save", "undo", "redo"].includes(c.id)) continue;
        if (matches(e, c.keys)) {
          e.preventDefault();
          if (!c.disabled?.()) c.run();
          return;
        }
      }
      if (!typing && e.key.startsWith("Arrow") && st.selection.length) {
        e.preventDefault();
        const step = e.shiftKey ? 1 : e.altKey ? 0.01 : 0.1;
        const dx = e.key === "ArrowLeft" ? -step : e.key === "ArrowRight" ? step : 0;
        const dy = e.key === "ArrowUp" ? -step : e.key === "ArrowDown" ? step : 0;
        A.nudge(mm3(dx), mm3(dy));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [layout.left.mode]);

  useEffect(() => {
    const h = (e: BeforeUnloadEvent) => {
      if (docStore.dirty) {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", h);
    return () => window.removeEventListener("beforeunload", h);
  }, []);

  const rightWidth = layout.inspector.mode === "dock" ? layout.inspector.width : 0;
  const cols = `${layout.left.width}px minmax(0, 1fr) ${rightWidth}px`;
  const floatingLibraryInset = layout.left.mode === "rail" && browserOpen ? 264 : 0;

  return (
    <>
      <div
        ref={shellRef}
        className="studio"
        data-chrome={chrome}
        data-tier={layout.tier}
        style={
          {
            "--bar-h": `${layout.rows.toolbar}px`,
            "--status-h": `${layout.rows.status}px`,
            gridTemplateRows: `${layout.rows.toolbar}px auto minmax(0, 1fr) ${layout.rows.status}px`,
            gridTemplateColumns: "minmax(0, 1fr)",
          } as React.CSSProperties
        }
      >
        <Toolbar layout={layout} />
        <Notices />
        <div className="center-row" style={{ gridTemplateColumns: cols }} data-testid="center-row">
          {layout.left.mode === "browser" ? <LeftDock /> : layout.left.mode === "rail" ? <Rail /> : <div />}

          <Stage floatingLibraryInset={floatingLibraryInset} />

          {/* Right dock track (>= 1080 px): swaps cleanly between Inspector and Personal AI with zero stage overlap */}
          {layout.inspector.mode === "dock" ? (
            <div className="right-track">
              <div
                style={{
                  display: aiDrawerOpen ? "none" : "flex",
                  flexDirection: "column",
                  height: "100%",
                  minHeight: 0,
                }}
              >
                <Inspector bodyRef={inspectorBodyRef} />
              </div>
              {aiDrawerOpen && <PersonalAiDrawer mode="dock" />}
            </div>
          ) : (
            <div />
          )}

          {/* Floating library drawer at rail / narrow tiers */}
          {layout.left.mode !== "browser" && browserOpen && (
            <div
              className="floating-browser"
              style={{
                left: layout.left.width + 8,
                width:
                  layout.left.mode === "none"
                    ? `min(${layout.floatingBrowserWidth || 248}px, calc(100% - 16px))`
                    : layout.floatingBrowserWidth,
              }}
            >
              <LeftDock floating />
            </div>
          )}

          {/* Single sheet inside center-row below 1080 px (Personal AI takes priority over Inspector; never two sheets) */}
          {layout.inspector.mode === "sheet" && aiDrawerOpen && <PersonalAiDrawer mode="sheet" />}
          {layout.inspector.mode === "sheet" && !aiDrawerOpen && inspectorOpen && (
            <div className="center-sheet" role="dialog" aria-label="Inspector">
              <div className="ai-header">
                <b className="grow">Inspector</b>
                <button
                  type="button"
                  className="btn icon sm"
                  aria-label="Close inspector"
                  onClick={() => studio.set({ inspectorOpen: false })}
                >
                  <X size={14} />
                </button>
              </div>
              <div style={{ flex: 1, minHeight: 0 }}>
                <Inspector bodyRef={inspectorBodyRef} />
              </div>
            </div>
          )}
        </div>

        <StatusBar compact={w < 940} />

        {layout.inspector.mode === "sheet" && !inspectorOpen && !aiDrawerOpen && (
          <button
            type="button"
            className="btn outline sm"
            style={{ position: "fixed", right: 12, top: layout.rows.toolbar + 8, zIndex: 40, background: "var(--panel)" }}
            onClick={() => studio.set({ inspectorOpen: true })}
          >
            Inspector
          </button>
        )}
        {layout.left.mode === "none" && !browserOpen && (
          <button
            type="button"
            className="btn outline sm"
            style={{ position: "fixed", left: 12, top: layout.rows.toolbar + 8, zIndex: 40, background: "var(--panel)" }}
            onClick={() => studio.set({ browserOpen: true })}
          >
            Library
          </button>
        )}

        <CommandPalette />
        <ShortcutsSheet />
        <StartScreen />
        <Toast />
      </div>

      {/* Top-level full-window modals mounted outside inert .studio shell */}
      <LibraryDialog />
      <PlateBuilderDialog />
    </>
  );
}
