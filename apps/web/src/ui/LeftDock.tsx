// Left browser: BioRender-beating Icons (3,500-icon virtualized catalog + 11 visual categories
// + Expand Full Icon Library modal) · Brushes · BioSuite · Layers · Templates (30 curated + Build Plate).
import {
  Boxes,
  Brush,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  Eye,
  EyeOff,
  FlaskConical,
  Layers,
  LayoutGrid,
  LayoutTemplate,
  Link2,
  Lock,
  Maximize2,
  RefreshCw,
  Search,
  ShieldCheck,
  Unlock,
  X,
} from "lucide-react";
import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import {
  arrowHead,
  barHead,
  circle,
  dnaPaths,
  labwarePaths,
  membranePaths,
  PLATE_GRID,
  platePaths,
  polyline,
  type LocalPath,
} from "../bio/primitives";
import { assets } from "../bridge/assets";
import { useWasmStatus, wasmRuntime } from "../bridge/engine";
import {
  discoverNativeBioSuitePeers,
  env,
  getDesktopRuntimeInfo,
  type DesktopRuntimeInfo,
  type VerifiedBioSuitePeer,
} from "../bridge/platform";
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
import { arcSpine, lineSpine } from "../scene/factory";
import type { ConnectorKind, Id, LabwareKind, PlateFormat, SceneNode } from "../scene/types";
import * as A from "../state/actions";
import {
  docStore,
  openCuratedTemplate,
  openTemplate,
  studio,
  useDoc,
  useStudio,
  type LeftTab,
} from "../state/studio";
import {
  loadCuratedTemplatesIndex,
  syntheticWells,
  TEMPLATES,
  type CuratedTemplateEntry,
} from "../templates/templates";
import { CategoryGlyph } from "./CategoryGlyph";
import { COMMANDS, shortcutLabel } from "./commands";
import { PathPreview } from "./PathPreview";
import { Picker, type PickerOption } from "./Picker";
import { VirtualizedIconGrid } from "./VirtualizedIconGrid";

const TABS: { id: LeftTab; label: string; icon: React.ReactNode }[] = [
  { id: "icons", label: "Icons", icon: <Search size={15} strokeWidth={1.75} /> },
  { id: "brushes", label: "Brushes", icon: <Brush size={15} strokeWidth={1.75} /> },
  { id: "biosuite", label: "BioSuite", icon: <Link2 size={15} strokeWidth={1.75} /> },
  { id: "layers", label: "Layers", icon: <Layers size={15} strokeWidth={1.75} /> },
  { id: "templates", label: "Templates", icon: <LayoutTemplate size={15} strokeWidth={1.75} /> },
];

export function LeftDock({ floating = false }: { floating?: boolean }) {
  const tab = useStudio((s) => s.leftTab);
  return (
    <div className="dock left" style={{ height: "100%" }} aria-label="Library">
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            title={t.label}
            onClick={() => studio.set({ leftTab: t.id })}
          >
            {t.icon}
            {floating ? null : (
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{t.label}</span>
            )}
          </button>
        ))}
        {floating && (
          <button
            type="button"
            aria-label="Close library"
            onClick={() => studio.set({ browserOpen: false })}
            style={{ flex: "0 0 28px" }}
          >
            <X size={14} />
          </button>
        )}
      </div>
      {tab === "icons" ? (
        <IconBrowser />
      ) : (
        <div className="dock-body">
          {tab === "brushes" && <BrushPanel />}
          {tab === "biosuite" && <BioSuitePanel />}
          {tab === "layers" && <LayersPanel />}
          {tab === "templates" && <TemplatesPanel />}
        </div>
      )}
    </div>
  );
}

export function Rail() {
  const tab = useStudio((s) => s.leftTab);
  const open = useStudio((s) => s.browserOpen);
  return (
    <div className="dock left rail" aria-label="Library rail">
      {TABS.map((t) => (
        <button
          key={t.id}
          type="button"
          className={`rail-btn ${t.id === "icons" ? "with-caption" : ""}`}
          aria-pressed={open && tab === t.id}
          title={t.label}
          aria-label={t.label}
          onClick={() => studio.set({ leftTab: t.id, browserOpen: !(open && tab === t.id) })}
        >
          {t.icon}
          {t.id === "icons" && <span className="rail-caption">Icons</span>}
        </button>
      ))}
      <span className="rail-sep" aria-hidden />
      <button
        type="button"
        className="rail-btn"
        title="Expand Full Icon Library (⌘⇧I)"
        aria-label="Expand Full Icon Library"
        data-testid="rail-expand-library-btn"
        onClick={() => studio.set({ libraryOpen: true })}
      >
        <Maximize2 size={15} strokeWidth={1.75} />
      </button>
    </div>
  );
}

// ---------------- BioRender-Beating Virtualized Icon Browser ----------------
function IconBrowser() {
  const q = useStudio((s) => s.iconQuery);
  const category = useStudio((s) => s.iconCategory);
  const zeroOnly = useStudio((s) => s.zeroOnly);
  const focusedId = useStudio((s) => s.iconFocusedId);

  const dq = useDeferredValue(q);
  const catalogVer = useCatalogVersion();
  const failedVer = useFailedIconVersion();
  useSvgHydrationVersion();
  const wasm = useWasmStatus();
  const docSnap = useDoc();

  const [wasmHits, setWasmHits] = useState<{ key: string; hits: Hit[] } | null>(null);
  const chipsRef = useRef<HTMLDivElement>(null);
  const [chipScrollState, setChipScrollState] = useState({ left: false, right: true });

  const searchKey = `${dq.trim()}|${zeroOnly}|${catalogVer}`;

  // Authoritative Rust WASM search over full installed pack (zero 120 cap!)
  useEffect(() => {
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
  }, [dq, zeroOnly, wasm.status, wasm.loadedIcons, searchKey]);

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

  const nonEligible = useMemo(
    () =>
      Object.values(docSnap.doc.nodes).filter(
        (n) =>
          n.type === "icon" &&
          !docSnap.doc.attribution[(n as Extract<SceneNode, { type: "icon" }>).iconId]?.zero_attribution_eligible,
      ).length,
    [docSnap.doc],
  );

  const updateChipArrows = () => {
    const el = chipsRef.current;
    if (!el) return;
    setChipScrollState({
      left: el.scrollLeft > 4,
      right: el.scrollLeft + el.clientWidth < el.scrollWidth - 4,
    });
  };

  useEffect(() => {
    updateChipArrows();
    const el = chipsRef.current;
    if (!el) return;
    const ro = new ResizeObserver(updateChipArrows);
    ro.observe(el);
    return () => ro.disconnect();
  }, [catalogVer]);

  const scrollChipsBy = (delta: number) => {
    chipsRef.current?.scrollBy({ left: delta, behavior: "smooth" });
  };

  const handleChipKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>, idx: number) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft" && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    const nextIdx =
      e.key === "ArrowRight"
        ? Math.min(ICON_CATEGORIES.length - 1, idx + 1)
        : e.key === "ArrowLeft"
          ? Math.max(0, idx - 1)
          : e.key === "Home"
            ? 0
            : ICON_CATEGORIES.length - 1;
    const nextCat = ICON_CATEGORIES[nextIdx];
    studio.set({ iconCategory: nextCat.id });
    const btn = chipsRef.current?.querySelector<HTMLButtonElement>(`[data-chip-idx="${nextIdx}"]`);
    btn?.focus();
    btn?.scrollIntoView({ inline: "nearest", block: "nearest" });
  };

  const effectiveCategory: IconCategoryId = dq.trim() && category === "featured" ? "all" : category;
  const pendingCount = getPendingDecodeCount();
  const failedCount = getFailedIconIds().length;
  const findKey = shortcutLabel(COMMANDS.find((c) => c.id === "find-icon")?.keys);

  return (
    <div className="icon-browser">
      {/* Pinned controls header */}
      <div className="icon-browser-head">
        <label className="search">
          <Search size={14} aria-hidden />
          <input
            id="icon-search"
            value={q}
            onChange={(e) => studio.set({ iconQuery: e.target.value })}
            placeholder="Search icons…"
            aria-label="Search icons"
            onKeyDown={(e) => {
              if (e.key === "Enter" && results[0]) {
                e.preventDefault();
                A.placeIcon(results[0]);
              }
            }}
          />
          {q ? (
            <button
              type="button"
              className="btn icon sm"
              aria-label="Clear search"
              onClick={() => studio.set({ iconQuery: "" })}
            >
              <X size={12} />
            </button>
          ) : (
            findKey && <span className="kbd">{findKey}</span>
          )}
        </label>

        <button
          type="button"
          className="btn outline expand-lib-btn"
          data-testid="expand-library-btn"
          onClick={() => studio.set({ libraryOpen: true })}
        >
          <Maximize2 size={13} strokeWidth={1.75} />
          <span>Expand Full Icon Library</span>
        </button>

        {/* Horizontal scrollable 11 visual biology category chips */}
        <div className="chip-strip-wrap">
          {chipScrollState.left && (
            <button
              type="button"
              className="chip-scroll-btn left"
              aria-label="Scroll categories left"
              onClick={() => scrollChipsBy(-140)}
            >
              <ChevronLeft size={13} />
            </button>
          )}
          <div
            ref={chipsRef}
            className="chip-strip"
            role="tablist"
            aria-label="Icon categories"
            data-testid="icon-category-chips"
            onScroll={updateChipArrows}
          >
            {ICON_CATEGORIES.map((cat, idx) => {
              const active = effectiveCategory === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  data-chip-idx={idx}
                  data-testid={`cat-chip-${cat.id}`}
                  className={`cat-chip ${active ? "active" : ""}`}
                  onClick={() => studio.set({ iconCategory: cat.id })}
                  onFocus={(e) => e.currentTarget.scrollIntoView({ inline: "nearest", block: "nearest" })}
                  onKeyDown={(e) => handleChipKeyDown(e, idx)}
                >
                  <CategoryGlyph id={cat.id} size={12} />
                  <span>{cat.shortLabel}</span>
                  {cat.id === "all" && <span className="cat-chip-count">{counts.all.toLocaleString()}</span>}
                </button>
              );
            })}
          </div>
          {chipScrollState.right && (
            <button
              type="button"
              className="chip-scroll-btn right"
              aria-label="Scroll categories right"
              onClick={() => scrollChipsBy(140)}
            >
              <ChevronRight size={13} />
            </button>
          )}
        </div>

        <div className="row" style={{ marginTop: 8 }}>
          <label
            className="check grow"
            style={{ fontSize: 12 }}
            title="Admit only CC0-1.0, PDM-1.0 and verified US-Gov-PD in search, templates and new insertions."
          >
            <input
              type="checkbox"
              checked={zeroOnly}
              onChange={(e) => studio.set({ zeroOnly: e.target.checked })}
            />
            <span>Zero-Attribution · CC0/PD only</span>
          </label>
        </div>

        {zeroOnly && nonEligible > 0 && (
          <div className="hint" style={{ marginTop: 6, color: "var(--review-ink)" }}>
            {nonEligible} placed icon{nonEligible === 1 ? "" : "s"} still require credit. A search filter never certifies the
            figure.{" "}
            <button
              type="button"
              className="btn sm"
              onClick={() => studio.set({ creditsOpen: true, inspectorOpen: true, aiDrawerOpen: false })}
            >
              Review
            </button>
          </div>
        )}

        <div className="icon-meta-row">
          <span className="hint" data-testid="icon-catalog-count">
            Showing {results.length.toLocaleString()} {effectiveCategory === "featured" && !dq.trim() ? `featured · ${counts.all.toLocaleString()} total` : "icons"}
          </span>
          {pendingCount > 0 && (
            <span className="hint" data-testid="icon-decoding-status">
              Loading…
            </span>
          )}
        </div>

        {failedCount > 0 && (
          <div className="row" style={{ marginTop: 4 }}>
            <span className="hint grow">{failedCount} unavailable</span>
            <button type="button" className="btn sm outline" onClick={() => retryFailedIconSvgs()}>
              <RefreshCw size={11} /> Retry
            </button>
          </div>
        )}
      </div>

      {/* Virtualized 3-column results (96 px row pitch, 68 px wells, zero 120 cap) */}
      {results.length === 0 ? (
        <div className="section hint">
          No results{q ? ` for “${q}”` : ""}.{" "}
          <button
            type="button"
            className="btn sm outline"
            onClick={() => studio.set({ iconQuery: "", iconCategory: "all" })}
          >
            Clear search
          </button>
          <div style={{ marginTop: 8 }}>
            Specialty packs (NIAID full, Reactome, SciDraw) are installed through FigSmith Desktop and verified by hash +
            signature before indexing.
          </div>
        </div>
      ) : (
        <VirtualizedIconGrid
          items={results}
          columns={3}
          baseRowPitch={96}
          wellHeight={68}
          padX={10}
          gap={8}
          focusedId={focusedId}
          onFocusChange={(id) => studio.set({ iconFocusedId: id })}
          onPlace={(icon) => A.placeIcon(icon)}
          ariaLabel="Icon results"
          testId="sidebar-icon-grid"
          enableDrag
        />
      )}
    </div>
  );
}

export function LicensePill({ spdx }: { spdx: CatalogIcon["spdx"] }) {
  const cls = spdx === "CC-BY-3.0" ? "pill by3" : ZERO_ATTRIBUTION.has(spdx) ? "pill zero" : "pill";
  return <span className={cls}>{LICENSE_LABEL[spdx]}</span>;
}

// ---------------- Bio-Brushes ----------------
const PLATE_FORMAT_OPTIONS: PickerOption<PlateFormat>[] = (Object.keys(PLATE_GRID) as unknown as PlateFormat[]).map(
  (f) => ({
    value: Number(f) as PlateFormat,
    label: `${f}-well`,
  }),
);

function BrushPanel() {
  const theme = useDoc().doc.theme;
  const [format, setFormat] = useState<PlateFormat>(96);
  const [kind, setKind] = useState<ConnectorKind>(studio.get().connectorKind);
  const slot = (i: number) => theme.slots[i];
  const mem = useMemo(
    () => membranePaths({ spine: arcSpine(60, 7), thicknessMm: 4, headRadiusMm: 0.55, spacingMm: 1.3, docks: [] }, slot(0), "#CBD5E1"),
    [theme],
  );
  const dna = useMemo(() => dnaPaths(lineSpine(58), 12, 3, true, slot(1), slot(2)), [theme]);
  const plate = useMemo(
    () => platePaths(format, 54, syntheticWells(format, "#EFF6FF", slot(1)), (w) => w.fill ?? slot(0), theme.stroke),
    [format, theme],
  );
  const tip = (k: ConnectorKind): LocalPath[] => {
    const a: [number, number] = [4, 10],
      b: [number, number] = [52, 10];
    const line: LocalPath = {
      path: polyline([a, b]),
      fill: null,
      stroke: theme.stroke,
      strokePt: 3,
      dash: k === "transport" ? [3, 2] : undefined,
    };
    const head: LocalPath[] =
      k === "inhibition"
        ? [{ path: barHead(b, a, 7), fill: null, stroke: theme.stroke, strokePt: 4 }]
        : k === "catalysis"
          ? [{ path: circle(b[0], b[1], 2.6), fill: "#fff", stroke: theme.stroke, strokePt: 2.5 }]
          : k === "binding"
            ? []
            : k === "bidirectional"
              ? [
                  { path: arrowHead(b, a, 6), fill: theme.stroke, stroke: null, strokePt: 0 },
                  { path: arrowHead(a, b, 6), fill: theme.stroke, stroke: null, strokePt: 0 },
                ]
              : [{ path: arrowHead(b, a, 6), fill: theme.stroke, stroke: null, strokePt: 0 }];
    return [line, ...head];
  };
  return (
    <div className="section">
      <h3>
        <Brush size={16} /> Parametric Bio-Brushes
      </h3>
      <div className="hint" style={{ marginBottom: 8 }}>
        Click to place at the camera center or into the selected panel. Shortcuts: M membrane, D DNA, L connector, F frame.
      </div>
      <button type="button" className="brush" onClick={() => A.addBrush("membrane")}>
        <PathPreview paths={mem} viewBox={[-2, -6, 64, 20]} width={72} height={26} />
        <div className="grow">
          <b>Lipid bilayer</b>
          <div className="hint">Curved spine · receptor docking by membrane_mid port</div>
        </div>
      </button>
      <button type="button" className="brush" onClick={() => A.addBrush("dna")}>
        <PathPreview paths={dna} viewBox={[-2, -5, 62, 10]} width={72} height={20} />
        <div className="grow">
          <b>B-DNA helix</b>
          <div className="hint">130° minor-groove phase · 10.5 bp/turn</div>
        </div>
      </button>
      <div className="brush" role="group" aria-label="Microplate">
        <PathPreview paths={plate} viewBox={[-1, -1, 56, 38]} width={68} height={46} />
        <div className="grow">
          <b>Microplate heatmap</b>
          <div className="row" style={{ marginTop: 4 }}>
            <div style={{ width: 92 }}>
              <Picker ariaLabel="Plate format" value={format} options={PLATE_FORMAT_OPTIONS} onChange={setFormat} />
            </div>
            <button type="button" className="btn sm outline" onClick={() => A.addBrush("plate", { format })}>
              Place
            </button>
          </div>
          <div className="hint" style={{ marginTop: 4 }}>
            Wells start explicit “missing”; bind SigCurve data in Desktop.
          </div>
        </div>
      </div>
      <h4>Labware</h4>
      <div className="grid3">
        {(["tube", "flask", "beaker", "syringe", "dish"] as LabwareKind[]).map((k) => {
          const w = k === "dish" ? 22 : 12,
            h = k === "dish" ? 8 : 18;
          const lw = labwarePaths(k, w, h, 0.55, slot(0), theme.stroke);
          return (
            <button
              key={k}
              type="button"
              className="brush"
              style={{ flexDirection: "column", marginTop: 0 }}
              onClick={() => A.addBrush(k)}
            >
              <PathPreview paths={lw.paths} clip={lw.clip} viewBox={[-1, -1, w + 2, h + 2]} width={40} height={34} />
              <span style={{ fontSize: 12, textTransform: "capitalize" }}>{k}</span>
            </button>
          );
        })}
      </div>
      <h4>SBGN connector</h4>
      <div className="grid2">
        {(["activation", "inhibition", "catalysis", "transport", "binding", "bidirectional"] as ConnectorKind[]).map((k) => (
          <button
            key={k}
            type="button"
            className="brush"
            style={{ marginTop: 0 }}
            aria-pressed={kind === k}
            onClick={() => {
              setKind(k);
              studio.set({ connectorKind: k, tool: "connector" });
            }}
          >
            <PathPreview paths={tip(k)} viewBox={[0, 4, 58, 12]} width={52} height={12} />
            <span style={{ fontSize: 12, textTransform: "capitalize" }}>{k}</span>
          </button>
        ))}
      </div>
      <div className="hint" style={{ marginTop: 6 }}>
        Drag from a port to a port (L), or select two objects and{" "}
        <button type="button" className="btn sm outline" onClick={() => A.addBrush("connector")}>
          Connect
        </button>
      </div>
      <h4>Shapes, frames &amp; vector import</h4>
      <div className="grid2">
        <button type="button" className="btn outline" title="Insert Rectangle (R)" onClick={() => A.addBrush("rect")}>
          Rectangle (R)
        </button>
        <button type="button" className="btn outline" title="Insert Ellipse (O)" onClick={() => A.addBrush("ellipse")}>
          Ellipse (O)
        </button>
        <button type="button" className="btn outline" title="Insert Vector Line (⇧L)" onClick={() => A.addBrush("line")}>
          Line (⇧L)
        </button>
        <button
          type="button"
          className="btn outline"
          title="Import Illustrator / Artcraft / Inkscape SVG"
          onClick={() => void A.importSvgFile()}
        >
          Import SVG…
        </button>
        <button type="button" className="btn outline" onClick={() => A.addBrush("panel")}>
          Panel frame
        </button>
        <button type="button" className="btn outline" onClick={() => A.addBrush("text")}>
          Text label
        </button>
        <button
          type="button"
          className="btn outline"
          onClick={() => A.addBrush("scalebar")}
          title="Requires a selected image panel with µm/px calibration"
        >
          Scale bar
        </button>
      </div>
    </div>
  );
}

// ---------------- BioSuite (:47861 live peer discovery in Desktop) ----------------
const SUITE = [
  { id: "pstash", app: "pStash", color: "#A78BFA", kind: "Plasmid & sequence maps", port: 47821 },
  { id: "flowcyto", app: "FlowCyto", color: "#38BDF8", kind: "Gating plots", port: 47831 },
  { id: "sigcurve", app: "SigCurve", color: "#60A5FA", kind: "Dose-response plots & plate values", port: 47841 },
  { id: "pixelogy", app: "Pixelogy", color: "#F59E0B", kind: "Microscopy panels with calibration", port: 47851 },
];

function BioSuitePanel() {
  const docSnap = useDoc();
  const d = docSnap.doc;
  const [um, setUm] = useState("");
  const [refresh, setRefresh] = useState<{ nodeId: Id; state: string }[] | null>(null);
  const [runtime, setRuntime] = useState<DesktopRuntimeInfo | null>(null);
  const [peers, setPeers] = useState<VerifiedBioSuitePeer[]>([]);

  useEffect(() => {
    let cancelled = false;
    void Promise.all([getDesktopRuntimeInfo(), discoverNativeBioSuitePeers()]).then(([rt, found]) => {
      if (cancelled) return;
      setRuntime(rt);
      setPeers(found);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const linked = Object.values(d.nodes).filter((n) => n.type === "linked_panel" || (n.type === "microplate" && n.sourceId));
  const fallbackReason = runtime
    ? "Peer not running locally"
    : env.isTauri
      ? "Desktop loopback bridge (:47861) initializing"
      : "Browsers cannot hold the loopback bearer token; open in FigSmith Desktop";

  return (
    <div className="section">
      <h3>
        <FlaskConical size={16} /> BioSuite panels
        {runtime && (
          <span className="pill live" style={{ marginLeft: "auto" }}>
            :{runtime.port} Live
          </span>
        )}
      </h3>
      <div className="hint" style={{ marginBottom: 8 }}>
        Live links keep source hashes and evidence. FigSmith never substitutes example data for a missing panel.
      </div>
      {SUITE.map((s) => {
        const peer = peers.find((p) => p.app === s.id);
        return (
          <div className="card" key={s.app}>
            <div className="row">
              <span className="dot" style={{ background: s.color }} />
              <b className="grow">{s.app}</b>
              <span
                className={`pill ${peer ? "live" : "err"}`}
                title={peer ? `PID ${peer.pid} · ${peer.wsUrl}` : fallbackReason}
              >
                {peer ? "Live" : runtime ? "Offline" : "Desktop only"}
              </span>
            </div>
            <div className="hint" style={{ marginTop: 4 }}>
              {s.kind} · 127.0.0.1:{s.port}
            </div>
            <div className="hint" style={{ marginTop: 2 }}>
              {peer ? `Connected (PID ${peer.pid})` : `${fallbackReason}.`}
            </div>
          </div>
        );
      })}
      <div className="card">
        <div className="row">
          <span className="dot" style={{ background: "#34D399" }} />
          <b className="grow">Local image (PNG)</b>
          <span className="pill live">Available</span>
        </div>
        <div className="hint" style={{ marginTop: 4 }}>
          Explicit file grant. Fits inside the selected panel frame without stretching; bytes stay outside the .figsmith JSON.
        </div>
        <div className="row" style={{ marginTop: 8 }}>
          <label className="field grow" title="Optional calibration enables scale bars and FIG-009 checks">
            <span className="k">µm/px</span>
            <input
              inputMode="decimal"
              value={um}
              placeholder="none"
              onChange={(e) => setUm(e.target.value)}
              aria-label="Calibration micrometers per pixel"
            />
          </label>
          <button type="button" className="btn outline" onClick={() => void A.linkLocalImage(Number(um) > 0 ? Number(um) : null)}>
            Link PNG…
          </button>
        </div>
      </div>
      <h4>In this figure</h4>
      {linked.length === 0 ? (
        <div className="hint">No linked panels yet. Select a lettered frame, then link a panel into it.</div>
      ) : (
        linked.map((n) => {
          const src = d.provenance[(n as { sourceId: string }).sourceId];
          const ev = src?.history.at(-1);
          const ok = ev && (ev.media.mime === "application/json" || assets.has(ev.media.sha256));
          const st = refresh?.find((r) => r.nodeId === n.id)?.state ?? (ok ? "cached" : "missing");
          return (
            <button key={n.id} type="button" className="finding" onClick={() => studio.set({ selection: [n.id] })}>
              <Boxes size={14} />
              <div style={{ minWidth: 0 }}>
                <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{n.name}</div>
                <div className="meta">
                  {src?.selector.app}/{src?.selector.kind} · sha256 {ev?.media.sha256.slice(0, 10)}…
                </div>
              </div>
              <span className={`pill ${st === "cached" ? "live" : "err"}`} style={{ textTransform: "capitalize" }}>
                {st}
              </span>
            </button>
          );
        })
      )}
      <button type="button" className="btn outline" style={{ marginTop: 8, width: "100%" }} onClick={() => setRefresh(A.refreshLinkedPanels())}>
        <RefreshCw size={14} /> Refresh All linked panels
      </button>
    </div>
  );
}

// ---------------- Layers ----------------
function LayersPanel() {
  const d = useDoc().doc;
  const selection = useStudio((s) => s.selection);
  const row = (id: Id, depth: number): React.ReactNode => {
    const n = d.nodes[id];
    if (!n) return null;
    const sel = selection.includes(id);
    return (
      <div key={id}>
        <div
          className="row"
          style={{
            paddingLeft: 8 + depth * 14,
            height: 28,
            marginTop: 0,
            background: sel ? "var(--lift)" : undefined,
            boxShadow: sel ? "inset 3px 0 0 var(--action-ink)" : undefined,
          }}
        >
          <button
            type="button"
            className="grow"
            style={{
              textAlign: "left",
              color: n.visible ? "var(--ink)" : "var(--muted)",
              overflow: "hidden",
              textOverflow: "ellipsis",
              whiteSpace: "nowrap",
            }}
            onClick={(e) => studio.set({ selection: e.shiftKey ? [...selection, id] : [id] })}
          >
            {n.type === "group" && n.panel ? `Panel ${n.panel.letter}` : n.name}
            <span className="hint"> · {n.type.replace("parametric_", "")}</span>
          </button>
          <button
            type="button"
            className="btn icon sm"
            aria-label={n.visible ? "Hide" : "Show"}
            onClick={() => A.commit([{ op: "put", node: { ...n, visible: !n.visible } }], n.visible ? "Hide" : "Show")}
          >
            {n.visible ? <Eye size={13} /> : <EyeOff size={13} />}
          </button>
          <button
            type="button"
            className="btn icon sm"
            aria-label={n.locked ? "Unlock" : "Lock"}
            onClick={() => A.commit([{ op: "put", node: { ...n, locked: !n.locked } }], n.locked ? "Unlock" : "Lock")}
          >
            {n.locked ? <Lock size={13} /> : <Unlock size={13} />}
          </button>
        </div>
        {n.type === "group" && n.children.map((c) => row(c, depth + 1))}
      </div>
    );
  };
  const move = (layerIdx: number, i: number, dir: -1 | 1) => {
    const layers = d.layers.map((l) => ({ ...l, roots: [...l.roots] }));
    const r = layers[layerIdx].roots;
    const j = i + dir;
    if (j < 0 || j >= r.length) return;
    [r[i], r[j]] = [r[j], r[i]];
    A.commit([{ op: "layers", layers }], "Reorder");
  };
  return (
    <div>
      {d.layers.map((l, li) => (
        <div key={l.id} className="section" style={{ padding: "8px 0" }}>
          <div className="row" style={{ padding: "0 12px" }}>
            <b className="grow">{l.name}</b>
            <span className="hint">{l.roots.length} items · back → front</span>
          </div>
          {l.roots.map((r, i) => (
            <div key={r} style={{ position: "relative" }}>
              {row(r, 0)}
              {selection.includes(r) && (
                <div style={{ position: "absolute", right: 64, top: 2, display: "flex" }}>
                  <button type="button" className="btn icon sm" aria-label="Move backward" onClick={() => move(li, i, -1)}>
                    <ChevronUp size={12} />
                  </button>
                  <button type="button" className="btn icon sm" aria-label="Move forward" onClick={() => move(li, i, 1)}>
                    <ChevronDown size={12} />
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

// ---------------- Templates (30 Curated + Build Plate Dialog Launcher) ----------------
function TemplatesPanel() {
  const zeroOnly = useStudio((s) => s.zeroOnly);
  const [filter, setFilter] = useState<"all" | "manuscript-plate" | "pathway" | "workflow-abstract">("all");
  const [curated, setCurated] = useState<CuratedTemplateEntry[]>([]);

  useEffect(() => {
    let cancelled = false;
    void loadCuratedTemplatesIndex().then((idx) => {
      if (!cancelled && idx) setCurated(idx.templates);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const filteredCurated = useMemo(
    () =>
      curated.filter((t) => {
        if (filter !== "all" && t.mode !== filter) return false;
        if (zeroOnly && !t.zeroAttributionEligible) return false;
        return true;
      }),
    [curated, filter, zeroOnly],
  );

  const quickPreviews = useMemo(
    () =>
      TEMPLATES.map((t) => {
        const doc = t.build();
        const credits = Object.values(doc.attribution);
        return { t, credits, blocked: zeroOnly && credits.some((c) => !c.zero_attribution_eligible) };
      }),
    [zeroOnly],
  );

  return (
    <div className="section">
      {/* Compact launcher opening the shared 640 px visual PlateBuilderDialog */}
      <div className="card" data-testid="plate-builder-launcher" style={{ marginTop: 0 }}>
        <div className="row" style={{ marginTop: 0 }}>
          <LayoutGrid size={15} style={{ color: "var(--action-ink)" }} />
          <b className="grow" style={{ fontSize: 13 }}>
            Visual Plate Builder
          </b>
          <span className="pill live">16 journals</span>
        </div>
        <div className="hint" style={{ marginTop: 4 }}>
          Choose from 8 schematic layouts with live journal proportions &amp; badge styling.
        </div>
        <button
          type="button"
          className="btn primary sm"
          data-testid="open-plate-builder-btn"
          style={{ width: "100%", marginTop: 8, justifyContent: "center" }}
          onClick={() => studio.set({ plateBuilderOpen: true })}
        >
          Build Journal Plate…
        </button>
      </div>

      <h3 style={{ marginTop: 14 }}>
        <LayoutTemplate size={15} /> Starter templates
        {curated.length > 0 && (
          <span className="pill live" style={{ marginLeft: "auto" }}>
            {curated.length} curated
          </span>
        )}
      </h3>
      <div className="hint" style={{ marginBottom: 8 }}>
        1-click publication-ready Nature, Science, Cell, Pathway &amp; Workflow templates using verified pack-core-hero icons.
      </div>

      {curated.length > 0 && (
        <>
          <div className="seg" role="tablist" aria-label="Template mode filter" style={{ marginBottom: 8 }}>
            {(
              [
                ["all", "All"],
                ["manuscript-plate", "Plates"],
                ["pathway", "Pathways"],
                ["workflow-abstract", "Workflow"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={filter === id}
                aria-pressed={filter === id}
                style={{ flex: 1, justifyContent: "center", fontSize: 11, padding: "0 4px" }}
                onClick={() => setFilter(id)}
              >
                {label}
              </button>
            ))}
          </div>
          <div data-testid="curated-templates-list">
            {filteredCurated.map((entry) => (
              <div className="card" key={entry.documentId} data-testid="curated-template-card">
                <div style={{ fontWeight: 600, fontSize: 12 }}>{entry.title}</div>
                <div className="row" style={{ marginTop: 4, flexWrap: "wrap", gap: 4 }}>
                  <span className="pill">{entry.journalPreset}</span>
                  <span className="pill">{entry.nodeCount} nodes</span>
                  {entry.zeroAttributionEligible && <span className="pill zero">CC0/PD</span>}
                  {entry.hasCcBy3Warning && <span className="pill by3">CC BY 3.0</span>}
                  {entry.linkedApps.map((app) => (
                    <span key={app} className="pill live">
                      {app}
                    </span>
                  ))}
                </div>
                <button
                  type="button"
                  className="btn primary sm"
                  style={{ marginTop: 8 }}
                  onClick={() => void openCuratedTemplate(entry)}
                >
                  <ShieldCheck size={13} /> Open template
                </button>
              </div>
            ))}
          </div>
        </>
      )}

      <h4 style={{ marginTop: 12 }}>Quick synthetic examples</h4>
      {quickPreviews.map(({ t, credits, blocked }) => (
        <div className="card" key={t.id}>
          <div style={{ fontWeight: 600 }}>{t.title}</div>
          <div className="hint" style={{ marginTop: 2 }}>
            {t.blurb}
          </div>
          <div className="row" style={{ marginTop: 6, flexWrap: "wrap", gap: 4 }}>
            <span className="pill">{t.mode}</span>
            <span className="pill">{t.preset}</span>
            {credits.map((c) => (
              <LicensePill key={c.id} spdx={c.spdx} />
            ))}
          </div>
          <button
            type="button"
            className="btn outline sm"
            style={{ marginTop: 8 }}
            disabled={blocked}
            title={blocked ? "Contains attribution-required assets; Zero-Attribution mode is on" : undefined}
            onClick={() => openTemplateSafely(t.id)}
          >
            <ShieldCheck size={13} /> Open example
          </button>
        </div>
      ))}
    </div>
  );
}

/** One document per window: never silently replace unsaved edits. */
export function openTemplateSafely(id: string) {
  if (docStore.dirty) {
    window.open(`${location.pathname}?template=${encodeURIComponent(id)}`, "_blank", "noopener");
    return;
  }
  openTemplate(id);
}
