// Pixelogy-crafted Home / Workspace view (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §2).
// Left navigation (Home, Recent files, AI Studio, Resume) + centered min(1060px, 88%) well.
// Hero panel with 14 px corner crop marks, 8/40 px side ruler ticks, live cropped bilayer art,
// drop .figsmith/.svg support, and 3x2 Showcase gallery rendered through the real studio SVG renderer.
import {
  ArrowRight,
  BookOpen,
  Clock3,
  Cpu,
  FilePlus2,
  FileText,
  FolderOpen,
  House,
  LayoutGrid,
  Play,
  Plug,
  Settings2,
  X,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { membraneRenderOps, type LocalOp, type LocalPath, type RichPaint } from "../bio/primitives";
import { useWasmStatus } from "../bridge/engine";
import { getApprovedCatalogCount, hydrateWebCatalog, isFullCatalogHydrated, useCatalogVersion } from "../catalog/catalog";
import { recolorSpec } from "../color/recolor";
import { buildDisplayList } from "../render/displayList";
import { exportSvg } from "../render/exportFigure";
import { parseStrict } from "../scene/canonical";
import { arcSpine } from "../scene/factory";
import type { Cmd } from "../scene/types";
import { validateDoc } from "../scene/validate";
import * as A from "../state/actions";
import {
  closeTab,
  docStore,
  newBlankDocument,
  openEditorialFigure,
  openRecentDoc,
  openShowcase,
  resumeDocument,
  studio,
  switchTab,
  useStudio,
} from "../state/studio";
import { SHOWCASE_STARTERS, type ShowcaseStarter } from "../templates/templates";

export type EditorialShowcaseItem = {
  id: string;
  title: string;
  subtitle: string;
  presetLabel: string;
  sizeLabel: string;
  file: string;
};

const EDITORIAL_SHOWCASES: readonly EditorialShowcaseItem[] = [
  {
    id: "ed01_nature_in_vivo_crispr_lnp",
    title: "In vivo LNP–CRISPR base editing",
    subtitle: "Flat Nature Reviews schematic · delivery, editing & safety readouts",
    presetLabel: "Nature 2-col",
    sizeLabel: "183 × 116 mm",
    file: "templates/editorial_v2/ed01_nature_in_vivo_crispr_lnp.figsmith",
  },
  {
    id: "ed02_nature_car_t_solid_tumor",
    title: "CAR-T infiltration & checkpoint blockade",
    subtitle: "Flat Nature Reviews TME schematic · cytolysis & tumor volume",
    presetLabel: "Nature 2-col",
    sizeLabel: "183 × 114 mm",
    file: "templates/editorial_v2/ed02_nature_car_t_solid_tumor.figsmith",
  },
  {
    id: "ed03_science_single_cell_multiome",
    title: "Single-cell multiome & spatial organoids",
    subtitle: "Flat Science workflow · synthetic UMAP clusters & volcano plot",
    presetLabel: "Science 3-col",
    sizeLabel: "184 × 112 mm",
    file: "templates/editorial_v2/ed03_science_single_cell_multiome.figsmith",
  },
  {
    id: "ed04_cell_protac_ubiquitin_degradation",
    title: "PROTAC ternary complex & degradation",
    subtitle: "Flat Cell catalytic cycle · hook-effect & washout recovery",
    presetLabel: "Cell 2-col",
    sizeLabel: "174 × 112 mm",
    file: "templates/editorial_v2/ed04_cell_protac_ubiquitin_degradation.figsmith",
  },
  {
    id: "ed05_nature_neurovascular_microglia",
    title: "Blood–brain barrier & synaptic pruning",
    subtitle: "Flat Nature Reviews neurovascular section · puncta & cytokines",
    presetLabel: "Nature 2-col",
    sizeLabel: "183 × 114 mm",
    file: "templates/editorial_v2/ed05_nature_neurovascular_microglia.figsmith",
  },
  {
    id: "ed06_cell_clinical_biomarker_trial",
    title: "Translational biomarker & clinical trial",
    subtitle: "Flat Cell protocol timeline · Kaplan–Meier & paired trajectories",
    presetLabel: "Cell 2-col",
    sizeLabel: "174 × 110 mm",
    file: "templates/editorial_v2/ed06_cell_clinical_biomarker_trial.figsmith",
  },
];

// Cache live rendered SVG data URLs per showcase ID so Home reopens instantaneously.
const showcaseSvgCache = new Map<string, string>();

function cmdToD(cmds: Cmd[]): string {
  return cmds
    .map((c) => (c[0] === "Z" ? "Z" : c[0] + c.slice(1).map((v) => Number((v as number).toFixed(2))).join(" ")))
    .join("");
}

/** Subtle live-generated 3D phospholipid bilayer detail rendered from bio/primitives.ts, fading into the panel. */
function BilayerHeroGraphic() {
  const { defs, elements } = useMemo(() => {
    const spine = arcSpine(96, 18);
    const ops: LocalOp[] = membraneRenderOps(
      { spine, thicknessMm: 9.5, headRadiusMm: 1.05, spacingMm: 2.35, docks: [] },
      "#4B93B2",
      "#8CA9BC",
    );
    const dList: React.ReactNode[] = [];
    const eList: React.ReactNode[] = [];
    let gradIdx = 0;
    let clipIdx = 0;

    const emitPaint = (p: RichPaint | null | undefined, fallback: string | null): string => {
      if (!p) return fallback ?? "none";
      if (p.kind === "radial") {
        const id = `hero-rg-${++gradIdx}`;
        dList.push(
          <radialGradient
            key={id}
            id={id}
            gradientUnits="userSpaceOnUse"
            cx={p.cx}
            cy={p.cy}
            r={Math.max(0.01, p.r)}
            fx={p.fx ?? p.cx}
            fy={p.fy ?? p.cy}
          >
            {p.stops.map((s, idx) => (
              <stop key={idx} offset={`${s.offset * 100}%`} stopColor={s.color} stopOpacity={s.opacity ?? 1} />
            ))}
          </radialGradient>,
        );
        return `url(#${id})`;
      }
      return fallback ?? "none";
    };

    const renderPath = (p: LocalPath, key: string) => (
      <path
        key={key}
        d={cmdToD(p.path)}
        fill={emitPaint(p.fillPaint, p.fill)}
        fillOpacity={p.fillOpacity}
        stroke={p.stroke ?? "none"}
        strokeWidth={p.stroke ? p.strokePt * 0.35 : 0}
        strokeOpacity={p.strokeOpacity}
        strokeLinecap={p.strokeCap ?? "round"}
      />
    );

    ops.forEach((op, i) => {
      if (op.kind === "path") {
        eList.push(renderPath(op.path, `p-${i}`));
      } else if (op.kind === "clip") {
        const cid = `hero-clip-${++clipIdx}`;
        dList.push(
          <clipPath key={cid} id={cid}>
            <path d={cmdToD(op.clipCmds)} />
          </clipPath>,
        );
        eList.push(
          <g key={`c-${i}`} clipPath={`url(#${cid})`}>
            {op.paths.map((pp, j) => renderPath(pp, `c-${i}-${j}`))}
          </g>,
        );
      }
    });
    return { defs: dList, elements: eList };
  }, []);

  return (
    <div className="hero-art" aria-hidden="true">
      <svg viewBox="0 -14 96 44" preserveAspectRatio="xMidYMid slice">
        <defs>{defs}</defs>
        <g transform="rotate(-11 48 10) scale(1.18)" opacity="0.88">
          {elements}
        </g>
      </svg>
    </div>
  );
}

function ShowcaseCard({ starter }: { starter: ShowcaseStarter }) {
  const [svgUrl, setSvgUrl] = useState<string | null>(() => showcaseSvgCache.get(starter.id) ?? null);
  const catalogVer = useCatalogVersion();

  useEffect(() => {
    let active = true;
    if (showcaseSvgCache.has(starter.id)) {
      setSvgUrl(showcaseSvgCache.get(starter.id)!);
      return;
    }
    void (async () => {
      await hydrateWebCatalog();
      try {
        await document.fonts?.ready;
      } catch {
        /* ignore in headless edge cases */
      }
      const doc = starter.build();
      const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
      const svg = await exportSvg(doc, list);
      if (!active) return;
      const url = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
      showcaseSvgCache.set(starter.id, url);
      setSvgUrl(url);
    })();
    return () => {
      active = false;
    };
  }, [starter, catalogVer]);

  return (
    <button
      type="button"
      className="showcase-card"
      data-testid={`showcase-card-${starter.id}`}
      onClick={() => openShowcase(starter.id)}
      title={`${starter.title} — ${starter.subtitle}`}
    >
      <div className="showcase-cover">
        {svgUrl ? (
          <img
            src={svgUrl}
            alt={starter.title}
            className="showcase-img"
            draggable={false}
          />
        ) : (
          <div className="asset-shimmer" aria-hidden="true" />
        )}
      </div>
      <div className="showcase-caption">
        <strong className="truncate">{starter.title}</strong>
        <div className="showcase-meta-row">
          <small className="mono truncate">
            {starter.presetLabel} · {starter.sizeLabel}
          </small>
          <span className="showcase-cue">Use a copy</span>
        </div>
      </div>
    </button>
  );
}

function EditorialShowcaseCard({ item }: { item: EditorialShowcaseItem }) {
  const [svgUrl, setSvgUrl] = useState<string | null>(() => showcaseSvgCache.get(item.id) ?? null);
  const catalogVer = useCatalogVersion();

  useEffect(() => {
    let active = true;
    if (showcaseSvgCache.has(item.id)) {
      setSvgUrl(showcaseSvgCache.get(item.id)!);
      return;
    }
    void (async () => {
      try {
        await hydrateWebCatalog();
        try {
          await document.fonts?.ready;
        } catch {
          /* ignore */
        }
        const base = import.meta.env?.BASE_URL ?? "./";
        const resp = await fetch(`${base}${item.file}`);
        if (!resp.ok) return;
        const doc = validateDoc(parseStrict(await resp.text()));
        const list = buildDisplayList(doc, {
          recolor: recolorSpec,
          mediaFor: () => null,
          renderStyle: "editorial",
        });
        const svg = await exportSvg(doc, list);
        if (!active) return;
        const url = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
        showcaseSvgCache.set(item.id, url);
        setSvgUrl(url);
      } catch {
        /* ignore preview fetch failure */
      }
    })();
    return () => {
      active = false;
    };
  }, [item, catalogVer]);

  return (
    <button
      type="button"
      className="showcase-card"
      data-testid={`showcase-card-${item.id}`}
      onClick={() => void openEditorialFigure(item.id, item.title, item.file)}
      title={`${item.title} — ${item.subtitle}`}
    >
      <div className="showcase-cover">
        {svgUrl ? (
          <img src={svgUrl} alt={item.title} className="showcase-img" draggable={false} />
        ) : (
          <div className="asset-shimmer" aria-hidden="true" />
        )}
      </div>
      <div className="showcase-caption">
        <strong className="truncate">{item.title}</strong>
        <div className="showcase-meta-row">
          <small className="mono truncate">
            {item.presetLabel} · {item.sizeLabel}
          </small>
          <span className="showcase-cue">Use a copy</span>
        </div>
      </div>
    </button>
  );
}

export function HomeNav({ compact = false }: { compact?: boolean }) {
  const homeSection = useStudio((s) => s.homeSection);
  const tabs = useStudio((s) => s.tabs);
  const activeTabId = useStudio((s) => s.activeTabId);
  const aiOpen = useStudio((s) => s.aiDrawerOpen);

  const item = (
    key: string,
    Icon: typeof House,
    label: string,
    onClick: () => void,
    active = false,
    after?: React.ReactNode,
  ) => (
    <button
      key={key}
      type="button"
      title={label}
      aria-label={label}
      className={active ? "current" : ""}
      onClick={onClick}
    >
      {active && <i className="nav-highlight" aria-hidden="true" />}
      <Icon size={17} strokeWidth={1.8} />
      {!compact && <span className="truncate">{label}</span>}
      {!compact && after}
    </button>
  );

  return (
    <nav className="home-nav" aria-label="Workspace navigation">
      {item("home", House, "Home", () => studio.set({ homeSection: "home" }), homeSection === "home")}
      {item("recent", Clock3, "Recent files", () => studio.set({ homeSection: "recent" }), homeSection === "recent")}
      {item("ai", Plug, "AI Studio", () => studio.set({ aiDrawerOpen: !aiOpen }), aiOpen)}
      {tabs.length > 0 && (
        <>
          <h4>{tabs.length === 1 ? "Session" : `Open tabs (${tabs.length})`}</h4>
          <div className="home-open-tabs" data-testid="home-open-tabs">
            {tabs.map((tab) => (
              <div key={tab.tabId} className={`home-tab-row ${tab.tabId === activeTabId ? "active" : ""}`}>
                <button
                  type="button"
                  title={`Resume ${tab.title}${tab.dirty ? " · Unsaved changes" : ""}`}
                  aria-label={`Resume · ${tab.title}`}
                  className="home-tab-open"
                  onClick={() => switchTab(tab.tabId)}
                >
                  <Play size={14} strokeWidth={1.8} />
                  {!compact && <span className="truncate">{tab.title}</span>}
                  {!compact && tab.dirty && <i className="dirty-dot" aria-label="Unsaved changes" />}
                </button>
                {!compact && (
                  <button
                    type="button"
                    className="home-tab-close"
                    aria-label={`Close ${tab.title}`}
                    title={`Close ${tab.title}`}
                    onClick={() => closeTab(tab.tabId)}
                  >
                    <X size={12} />
                  </button>
                )}
              </div>
            ))}
          </div>
        </>
      )}
      <div className="grow" />
      {item("guides", BookOpen, "Shortcuts & help", () => studio.set({ shortcutsOpen: true }), false, <kbd>?</kbd>)}
      {item("plate", Settings2, "Build Journal Plate", () => studio.set({ plateBuilderOpen: true }))}
    </nav>
  );
}

export function HomeView() {
  const homeSection = useStudio((s) => s.homeSection);
  const recentDocs = useStudio((s) => s.recentDocs);
  const hasActiveDoc = useStudio((s) => s.hasActiveDoc);
  const wasm = useWasmStatus();
  useCatalogVersion();
  const [draggingFile, setDraggingFile] = useState(false);
  const [showcaseTab, setShowcaseTab] = useState<"studio" | "editorial">("studio");

  const approvedCount = getApprovedCatalogCount();
  const hydrated = isFullCatalogHydrated();
  const engineLabel =
    wasm.status === "ready"
      ? `Rust WASM · ${approvedCount.toLocaleString()} medical illustrations`
      : hydrated
        ? `Local workspace · ${approvedCount.toLocaleString()} medical illustrations`
        : "Loading engine…";

  const onDropFile = (e: React.DragEvent) => {
    e.preventDefault();
    setDraggingFile(false);
    const file = e.dataTransfer.files?.[0];
    if (file) void A.openFilePayload(file);
  };

  return (
    <main className="home-well" data-testid="home-view">
      <div className="home-start">
        {homeSection === "recent" ? (
          <>
            <div className="home-heading workspace-title">
              <h1>Recent files</h1>
              <button type="button" className="secondary" onClick={() => studio.set({ homeSection: "home" })}>
                Back to Workspace <ArrowRight size={13} />
              </button>
            </div>
            {recentDocs.length === 0 ? (
              <div className="card" style={{ padding: 24 }}>
                <strong>No recent documents yet</strong>
                <p style={{ marginTop: 6 }}>
                  Open one of the six live Showcase figures or create a blank figure to start your local history.
                </p>
                <div className="launch" style={{ marginTop: 14 }}>
                  <button type="button" className="primary" onClick={() => newBlankDocument("pathway")}>
                    <FilePlus2 size={15} /> New Blank Figure
                  </button>
                  <button type="button" className="secondary" onClick={() => void A.openDocument()}>
                    <FolderOpen size={15} /> Open File
                  </button>
                </div>
              </div>
            ) : (
              <div className="recent-list">
                {recentDocs.map((entry) => (
                  <button
                    key={entry.id}
                    type="button"
                    className="recent-row"
                    onClick={() => openRecentDoc(entry)}
                  >
                    <FileText size={16} />
                    <div className="grow" style={{ minWidth: 0 }}>
                      <strong className="truncate">{entry.title}</strong>
                      <small className="mono">
                        {entry.preset} · {entry.widthMm} × {entry.heightMm} mm ·{" "}
                        {new Date(entry.updatedAt).toLocaleString()}
                      </small>
                    </div>
                    <span className="tag">Open</span>
                  </button>
                ))}
              </div>
            )}
          </>
        ) : (
          <>
            <div className="home-heading workspace-title">
              <h1>Workspace</h1>
              <span className="mono muted">
                Vector mm · Arimo &amp; STIX · Rust WASM · Local-first
              </span>
            </div>

            <section
              className={`hero-plate ${draggingFile ? "drop-active" : ""}`}
              data-testid="home-hero"
              onDragOver={(e) => {
                if (e.dataTransfer.types.includes("Files")) {
                  e.preventDefault();
                  setDraggingFile(true);
                }
              }}
              onDragLeave={() => setDraggingFile(false)}
              onDrop={onDropFile}
            >
              <span className="hero-ruler" aria-hidden="true" />
              <div className="hero-copy">
                <h2>Create a publication figure</h2>
                <p>
                  Nature · Science · Cell · PNAS · eLife · PLOS · Drop <code>.figsmith</code> or <code>.svg</code> here
                </p>
                <div className="hero-launch">
                  <button
                    type="button"
                    className="primary"
                    data-testid="home-new-blank"
                    onClick={() => newBlankDocument("pathway")}
                  >
                    <FilePlus2 size={15} />
                    New Blank Figure
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    data-testid="home-build-plate"
                    onClick={() => studio.set({ plateBuilderOpen: true })}
                  >
                    <LayoutGrid size={15} />
                    Build Journal Plate
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    data-testid="home-open-file"
                    onClick={() => void A.openDocument()}
                  >
                    <FolderOpen size={15} />
                    Import SVG / Open File <kbd>⌘O</kbd>
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    data-testid="home-connect-ai"
                    onClick={() => studio.set({ aiDrawerOpen: true })}
                  >
                    <Plug size={15} />
                    Connect AI
                  </button>
                </div>
              </div>
              <BilayerHeroGraphic />
            </section>

            <div className="home-heading">
              <div className="row" style={{ gap: 10 }}>
                <h2>Showcase</h2>
                <div className="segment" role="tablist" aria-label="Showcase style" data-testid="showcase-style-tabs" style={{ width: "auto" }}>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={showcaseTab === "studio"}
                    data-testid="showcase-tab-studio"
                    className={showcaseTab === "studio" ? "active" : ""}
                    onClick={() => setShowcaseTab("studio")}
                  >
                    Studio 3D
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={showcaseTab === "editorial"}
                    data-testid="showcase-tab-editorial"
                    className={showcaseTab === "editorial" ? "active" : ""}
                    onClick={() => setShowcaseTab("editorial")}
                  >
                    Editorial Flat
                  </button>
                </div>
                {hasActiveDoc && (
                  <button type="button" className="secondary sm" onClick={resumeDocument}>
                    <Play size={12} /> Resume {docStore.doc.title}
                  </button>
                )}
              </div>
              <small className="engine-status mono" data-testid="home-engine-status">
                <Cpu size={13} />
                {engineLabel}
              </small>
            </div>

            <div className="showcase-grid" data-testid="showcase-grid">
              {showcaseTab === "editorial"
                ? EDITORIAL_SHOWCASES.map((item) => <EditorialShowcaseCard key={item.id} item={item} />)
                : SHOWCASE_STARTERS.map((s) => <ShowcaseCard key={s.id} starter={s} />)}
            </div>
          </>
        )}
      </div>
    </main>
  );
}
