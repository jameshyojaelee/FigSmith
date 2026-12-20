// Studio shell: 44 px toolbar · notice rows · [left | canvas | inspector] · 28 px status.
import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { getNativePrivacyTier, macTauri, updateNativeDocumentSensitivity } from "../bridge/platform";
import { mm3 } from "../scene/canonical";
import * as A from "../state/actions";
import { docStore, studio, useDoc, useStudio } from "../state/studio";
import { Notices, StatusBar, Toolbar } from "./Chrome";
import { COMMANDS, matches } from "./commands";
import { Inspector } from "./Inspector";
import { computeLayout } from "./layout";
import { LeftDock, Rail } from "./LeftDock";
import { CommandPalette, ShortcutsSheet, StartScreen, Toast } from "./Overlays";
import { PersonalAiDrawer } from "./PersonalAiDrawer";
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
  const docSnap = useDoc();
  const layout = computeLayout(w, h, { macTauri });

  useEffect(() => {
    document.documentElement.dataset.chrome = chrome;
    document.documentElement.dataset.macTauri = String(macTauri);
  }, [chrome]);

  // Hydrate server-side Desktop Privacy Tier & sync document sensitivity for R-18 enforcement.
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

  // Global keymap: composition → modal → focused editor → canvas.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.isComposing) return;
      const st = studio.get();
      if (st.paletteOpen || st.editingText) return;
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

  // Unsaved-changes guard on close (browser equivalent of Save / Discard / Cancel).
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

  const cols = `${layout.left.width}px minmax(0, 1fr) ${layout.inspector.mode === "dock" ? layout.inspector.width : 0}px`;
  return (
    <div className="studio" data-chrome={chrome} data-tier={layout.tier} style={{ gridTemplateRows: "44px auto minmax(0, 1fr) 28px", gridTemplateColumns: "minmax(0, 1fr)" }}>
      <Toolbar layout={layout} />
      <Notices />
      <div className="center-row" style={{ gridTemplateColumns: cols }} data-testid="center-row">
        {layout.left.mode === "browser" ? <LeftDock /> : layout.left.mode === "rail" ? <Rail /> : <div />}
        <Stage />
        {layout.inspector.mode === "dock" ? <Inspector /> : <div />}
        {layout.left.mode !== "browser" && browserOpen && (
          <div className="floating-browser" style={{ left: layout.left.width + 8, width: layout.left.mode === "none" ? `min(${layout.floatingBrowserWidth || 248}px, calc(100% - 16px))` : layout.floatingBrowserWidth }}>
            <LeftDock floating />
          </div>
        )}
      </div>
      <StatusBar />
      {layout.inspector.mode === "sheet" && inspectorOpen && (
        <div className="sheet" role="dialog" aria-label="Inspector">
          <div className="row" style={{ padding: "6px 8px", borderBottom: "1px solid var(--line)", marginTop: 0 }}>
            <b className="grow">Inspector</b>
            <button className="btn icon sm" aria-label="Close inspector" onClick={() => studio.set({ inspectorOpen: false })}><X size={14} /></button>
          </div>
          <div style={{ flex: 1, minHeight: 0 }}><Inspector /></div>
        </div>
      )}
      {layout.inspector.mode === "sheet" && !inspectorOpen && (
        <button className="btn outline sm" style={{ position: "fixed", right: 12, top: 52, zIndex: 40, background: "var(--panel)" }} onClick={() => studio.set({ inspectorOpen: true })}>Inspector</button>
      )}
      {layout.left.mode === "none" && !browserOpen && (
        <button className="btn outline sm" style={{ position: "fixed", left: 12, top: 52, zIndex: 40, background: "var(--panel)" }} onClick={() => studio.set({ browserOpen: true })}>Library</button>
      )}
      <PersonalAiDrawer />
      <CommandPalette />
      <ShortcutsSheet />
      <StartScreen />
      <Toast />
    </div>
  );
}
