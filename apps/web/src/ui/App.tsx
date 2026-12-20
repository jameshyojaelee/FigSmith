// V2 Bio for Humanity Shell (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §1–§2):
// Exact 3-row shell: 54 px Header · minmax(0,1fr) Workspace · 28 px Footer.
// Home view: 260 px HomeNav + centered HomeView (Hero + 6 live rendered Showcases).
// Studio view: 260 px full-height Left Library + Bench (42 px Canvas Ribbon over [Stage | 320 px Inspector]).
import { X } from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { getNativePrivacyTier, macTauri, updateNativeDocumentSensitivity } from "../bridge/platform";
import { mm3 } from "../scene/canonical";
import * as A from "../state/actions";
import { docStore, studio, useDoc, useStudio } from "../state/studio";
import { BioSuiteSheet, CanvasRibbon, Footer, Header } from "./Chrome";
import { COMMANDS, matches } from "./commands";
import { HomeNav, HomeView } from "./HomeView";
import { Inspector } from "./Inspector";
import { computeLayout } from "./layout";
import { LeftDock, Rail } from "./LeftDock";
import { LibraryDialog } from "./LibraryDialog";
import { CommandPalette, ShortcutsSheet, Toast } from "./Overlays";
import { PersonalAiDrawer } from "./PersonalAiDrawer";
import { PlateBuilderDialog } from "./PlateBuilderDialog";
import { ReviewerSheet } from "./ReviewerSheet";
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
  const view = useStudio((s) => s.view);
  const chrome = useStudio((s) => s.chrome);
  const leftCollapsed = useStudio((s) => s.leftCollapsed);
  const browserOpen = useStudio((s) => s.browserOpen);
  const inspectorOpen = useStudio((s) => s.inspectorOpen);
  const inspectorHidden = useStudio((s) => s.inspectorHidden);
  const aiDrawerOpen = useStudio((s) => s.aiDrawerOpen);
  const libraryOpen = useStudio((s) => s.libraryOpen);
  const plateBuilderOpen = useStudio((s) => s.plateBuilderOpen);
  const reviewerOpen = useStudio((s) => s.reviewerOpen);
  const biosuiteOpen = useStudio((s) => s.biosuiteOpen);
  const docSnap = useDoc();

  const layout = computeLayout(w, h, {
    macTauri,
    leftCollapsed,
    inspectorHidden: inspectorHidden && !aiDrawerOpen,
  });

  const shellRef = useRef<HTMLDivElement>(null);
  const inspectorBodyRef = useRef<HTMLDivElement | null>(null);
  const savedScrollTop = useRef(0);

  useLayoutEffect(() => {
    const el = inspectorBodyRef.current;
    if (!el) return;
    if (aiDrawerOpen) savedScrollTop.current = el.scrollTop;
    else el.scrollTop = savedScrollTop.current;
  }, [aiDrawerOpen]);

  useEffect(() => {
    const el = shellRef.current as (HTMLDivElement & { inert?: boolean }) | null;
    if (!el) return;
    const isModal = libraryOpen || plateBuilderOpen || reviewerOpen || biosuiteOpen;
    el.inert = isModal;
    if (isModal) el.setAttribute("aria-hidden", "true");
    else el.removeAttribute("aria-hidden");
  }, [libraryOpen, plateBuilderOpen, reviewerOpen, biosuiteOpen]);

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

  // Global keymap
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.isComposing) return;
      const st = studio.get();
      if (st.paletteOpen || st.editingText || st.libraryOpen || st.plateBuilderOpen || st.reviewerOpen || st.biosuiteOpen) return;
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
      if (!typing && e.key === "?") {
        e.preventDefault();
        studio.set({ shortcutsOpen: !st.shortcutsOpen });
        return;
      }
      for (const c of COMMANDS) {
        if (!c.keys) continue;
        const bare = !c.keys.includes("Mod");
        if (bare && (typing || st.view === "home")) continue;
        if (!bare && typing && !["palette", "save", "undo", "redo", "personal-ai"].includes(c.id)) continue;
        if (matches(e, c.keys)) {
          e.preventDefault();
          if (!c.disabled?.()) c.run();
          return;
        }
      }
      if (!typing && st.view === "studio" && e.key.startsWith("Arrow") && st.selection.length) {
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

  const rightWidth = layout.inspector.mode === "dock" ? (aiDrawerOpen ? 320 : layout.inspector.width) : 0;
  const benchCols = `minmax(0, 1fr) ${rightWidth}px`;
  const floatingLibraryInset = layout.left.mode === "rail" && browserOpen ? 268 : 0;

  return (
    <>
      <div
        ref={shellRef}
        className={`studio ${chrome === "light" ? "light" : ""}`}
        data-chrome={chrome}
        data-tier={layout.tier}
        data-view={view}
        style={
          {
            "--top": `${layout.rows.header}px`,
            "--ribbon": `${layout.rows.ribbon}px`,
            "--bottom": `${layout.rows.footer}px`,
            "--left": `${layout.left.width}px`,
            "--right": `${rightWidth}px`,
            gridTemplateRows: `${layout.rows.header}px minmax(0, 1fr) ${layout.rows.footer}px`,
            gridTemplateColumns: "minmax(0, 1fr)",
          } as React.CSSProperties
        }
      >
        <Header layout={layout} />

        {view === "home" ? (
          <div
            className="workspace-grid"
            style={{ gridTemplateColumns: `${layout.left.width > 0 ? layout.left.width : 0}px minmax(0, 1fr)` }}
            data-testid="home-workspace"
          >
            {layout.left.width > 0 ? <HomeNav compact={layout.left.mode === "rail"} /> : <div />}
            <div className="home-stage-wrap">
              <HomeView />
              {aiDrawerOpen && <PersonalAiDrawer mode="sheet" />}
            </div>
          </div>
        ) : (
          <div
            className="workspace-grid"
            style={{ gridTemplateColumns: `${layout.left.width}px minmax(0, 1fr)` }}
            data-testid="studio-workspace"
          >
            {layout.left.mode === "browser" ? (
              <LeftDock />
            ) : layout.left.mode === "rail" ? (
              <Rail />
            ) : (
              <div />
            )}

            <div
              className="bench"
              style={{
                gridTemplateColumns: benchCols,
                gridTemplateRows: `${layout.rows.ribbon}px minmax(0, 1fr)`,
              }}
              data-testid="studio-bench"
            >
              <CanvasRibbon layout={layout} />

              <Stage floatingLibraryInset={floatingLibraryInset} />

              {layout.inspector.mode === "dock" && rightWidth > 0 ? (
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

              {/* Floating library drawer when collapsed to rail or narrow */}
              {layout.left.mode !== "browser" && browserOpen && (
                <div
                  className="floating-browser"
                  style={{
                    left: 8,
                    width: layout.floatingBrowserWidth,
                  }}
                >
                  <LeftDock floating />
                </div>
              )}

              {/* Dismissible drawer sheet below 1000 px */}
              {layout.inspector.mode === "sheet" && aiDrawerOpen && <PersonalAiDrawer mode="sheet" />}
              {layout.inspector.mode === "sheet" && !aiDrawerOpen && inspectorOpen && (
                <div className="center-sheet" role="dialog" aria-label="Inspector">
                  <div className="ai-header">
                    <strong className="grow">Inspector</strong>
                    <button
                      type="button"
                      className="icon sm"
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
          </div>
        )}

        <Footer />

        <CommandPalette />
        <ShortcutsSheet />
        <Toast />
      </div>

      {/* Top-level modals & sheets mounted outside inert .studio shell */}
      <ReviewerSheet />
      <BioSuiteSheet />
      <LibraryDialog />
      <PlateBuilderDialog />
    </>
  );
}
