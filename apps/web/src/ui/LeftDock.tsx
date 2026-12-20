// Left browser: Icons (900-icon pack-core-hero + Rust WASM search) · Brushes ·
// BioSuite (:47861 live peers) · Layers · Templates (all 30 curated V1.0 starter templates).
import {
  Boxes,
  Brush,
  ChevronDown,
  ChevronUp,
  Eye,
  EyeOff,
  FlaskConical,
  Layers,
  LayoutTemplate,
  Link2,
  Lock,
  RefreshCw,
  Search,
  ShieldCheck,
  Unlock,
  X,
} from "lucide-react";
import { useDeferredValue, useEffect, useMemo, useState } from "react";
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
import {
  iconById,
  iconUrl,
  LICENSE_LABEL,
  searchIconsWithTotal,
  useCatalogVersion,
  ZERO_ATTRIBUTION,
  type CatalogIcon,
} from "../catalog/catalog";
import { arcSpine, lineSpine } from "../scene/factory";
import type { ConnectorKind, Id, LabwareKind, Palette, PlateFormat, Preset, SceneNode } from "../scene/types";
import { JOURNAL_SPECS, PALETTE_LABEL, PRESET_LABEL } from "../scene/registry";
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
  defaultSlotsForLayout,
  PANEL_SLOT_LABELS,
  PLATE_LAYOUTS,
  type PanelSlotKind,
  type PlateLayoutId,
} from "../templates/plateGenerator";
import {
  loadCuratedTemplatesIndex,
  syntheticWells,
  TEMPLATES,
  type CuratedTemplateEntry,
} from "../templates/templates";
import { PathPreview } from "./PathPreview";

const TABS: { id: LeftTab; label: string; icon: React.ReactNode }[] = [
  { id: "icons", label: "Icons", icon: <Search size={14} /> },
  { id: "brushes", label: "Brushes", icon: <Brush size={14} /> },
  { id: "biosuite", label: "BioSuite", icon: <Link2 size={14} /> },
  { id: "layers", label: "Layers", icon: <Layers size={14} /> },
  { id: "templates", label: "Templates", icon: <LayoutTemplate size={14} /> },
];

export function LeftDock({ floating = false }: { floating?: boolean }) {
  const tab = useStudio((s) => s.leftTab);
  return (
    <div className="dock left" style={{ height: "100%" }} aria-label="Library">
      <div className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.id} role="tab" aria-selected={tab === t.id} title={t.label} onClick={() => studio.set({ leftTab: t.id })}>
            {t.icon}
            {floating ? null : <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{t.label}</span>}
          </button>
        ))}
        {floating && (
          <button aria-label="Close library" onClick={() => studio.set({ browserOpen: false })} style={{ flex: "0 0 28px" }}>
            <X size={14} />
          </button>
        )}
      </div>
      <div className="dock-body">
        {tab === "icons" && <IconBrowser />}
        {tab === "brushes" && <BrushPanel />}
        {tab === "biosuite" && <BioSuitePanel />}
        {tab === "layers" && <LayersPanel />}
        {tab === "templates" && <TemplatesPanel />}
      </div>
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
          className="btn icon"
          aria-pressed={open && tab === t.id}
          title={t.label}
          aria-label={t.label}
          onClick={() => studio.set({ leftTab: t.id, browserOpen: !(open && tab === t.id) })}
        >
          {t.icon}
        </button>
      ))}
    </div>
  );
}

// ---------------- Icons (900-icon pack-core-hero + Rust WASM search) ----------------
function IconBrowser() {
  const zeroOnly = useStudio((s) => s.zeroOnly);
  const catalogVer = useCatalogVersion();
  const wasm = useWasmStatus();
  const [q, setQ] = useState("");
  const dq = useDeferredValue(q);
  const [focus, setFocus] = useState<CatalogIcon | null>(null);
  const [wasmIcons, setWasmIcons] = useState<CatalogIcon[] | null>(null);

  // Instant local search over hydrated 900-icon catalog (pinned illustrations on empty query)
  const localSearch = useMemo(
    () => searchIconsWithTotal(dq, { zeroOnly, limit: 120 }),
    [dq, zeroOnly, catalogVer],
  );
  const localResults = useMemo(() => localSearch.items.map((r) => r.icon), [localSearch]);

  // Authoritative Rust WASM pack-core-hero.fspack search (wet-lab ontology & hidden brand synonyms)
  useEffect(() => {
    const trimmed = dq.trim();
    if (!trimmed || wasm.status !== "ready") {
      setWasmIcons(null);
      return;
    }
    let cancelled = false;
    void wasmRuntime
      .search(trimmed, zeroOnly, 120)
      .then((hits) => {
        if (cancelled) return;
        const resolved: CatalogIcon[] = [];
        const seen = new Set<string>();
        for (const h of hits) {
          if (seen.has(h.iconId)) continue;
          seen.add(h.iconId);
          const known = iconById(h.iconId);
          if (known) {
            resolved.push(known);
          } else {
            resolved.push({
              id: h.iconId,
              title: h.title,
              source: "pack-core-hero",
              sourceKey: "pack-core-hero",
              source_url: "https://github.com/jameshyojaelee/FigSmith",
              author: "FigSmith Core Pack",
              spdx: h.spdx,
              zero_attribution_eligible: ZERO_ATTRIBUTION.has(h.spdx),
              normalization_tier: h.tier,
              sha256_norm: "0".repeat(64),
              bytes: 0,
              viewBox: h.viewBox,
              ports: h.ports.map((name) => ({ name, x: h.viewBox[0] / 2, y: h.viewBox[1] / 2 })),
              category: null,
              ontology: [],
              aliases: [],
              modifications_history: [],
              notice: h.spdx,
              hasLocalSvgFile: false,
            });
          }
        }
        setWasmIcons(resolved.length > 0 ? resolved : null);
      })
      .catch(() => {
        if (!cancelled) setWasmIcons(null);
      });
    return () => {
      cancelled = true;
    };
  }, [dq, zeroOnly, wasm.status, catalogVer]);

  const results = wasmIcons ?? localResults;
  const totalCount = wasmIcons ? Math.max(wasmIcons.length, localSearch.total) : localSearch.total;
  const docSnap = useDoc();
  const nonEligible = useMemo(
    () =>
      Object.values(docSnap.doc.nodes).filter(
        (n) => n.type === "icon" && !docSnap.doc.attribution[(n as Extract<SceneNode, { type: "icon" }>).iconId]?.zero_attribution_eligible,
      ).length,
    [docSnap.doc],
  );

  return (
    <div>
      <div className="section" style={{ paddingBottom: 8 }}>
        <label className="search">
          <Search size={14} aria-hidden />
          <input
            id="icon-search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search icons…"
            aria-label="Search icons"
            onKeyDown={(e) => e.key === "Enter" && results[0] && A.placeIcon(results[0])}
          />
          {q && (
            <button className="btn icon sm" aria-label="Clear search" onClick={() => setQ("")}>
              <X size={12} />
            </button>
          )}
        </label>
        <div className="row" style={{ marginTop: 8 }}>
          <label className="check grow" title="Admit only CC0-1.0, PDM-1.0 and verified US-Gov-PD in search, templates and new insertions.">
            <input type="checkbox" checked={zeroOnly} onChange={(e) => studio.set({ zeroOnly: e.target.checked })} />
            <span>Zero-Attribution · CC0/PD only</span>
          </label>
        </div>
        {zeroOnly && nonEligible > 0 && (
          <div className="hint" style={{ marginTop: 6, color: "var(--review-ink)" }}>
            {nonEligible} placed icon{nonEligible === 1 ? "" : "s"} still require credit. A search filter never certifies the figure.{" "}
            <button className="btn sm" onClick={() => studio.set({ creditsOpen: true, inspectorOpen: true })}>
              Review
            </button>
          </div>
        )}
        <div className="hint" style={{ marginTop: 6 }} data-testid="icon-catalog-count">
          Showing {results.length} of {totalCount} icons
        </div>
      </div>
      {results.length === 0 ? (
        <div className="section hint">
          No results for “{q}”.{" "}
          <button
            className="btn sm outline"
            onClick={() => {
              setQ("");
              studio.set({ zeroOnly: false });
            }}
          >
            Clear filters
          </button>
          <div style={{ marginTop: 8 }}>
            Specialty packs (NIAID full, Reactome, SciDraw) are installed through FigSmith Desktop and verified by hash + signature before indexing.
          </div>
        </div>
      ) : (
        <div className="icon-grid" role="listbox" aria-label="Icon results">
          {results.map((icon) => (
            <button
              key={icon.id}
              className="icon-tile"
              role="option"
              aria-selected={focus?.id === icon.id}
              title={`${icon.title} · ${icon.source} · ${icon.spdx}`}
              draggable
              onDragStart={(e) => {
                e.dataTransfer.setData("application/x-figsmith-icon", icon.id);
                e.dataTransfer.effectAllowed = "copy";
              }}
              onFocus={() => setFocus(icon)}
              onMouseEnter={() => setFocus(icon)}
              onClick={() => A.placeIcon(icon)}
              onKeyDown={(e) => e.key === "Enter" && A.placeIcon(icon)}
            >
              <img src={iconUrl(icon.id)} alt="" loading="lazy" decoding="async" />
              <LicensePill spdx={icon.spdx} />
            </button>
          ))}
        </div>
      )}
      {focus && (
        <div className="section" aria-live="polite" style={{ position: "sticky", bottom: 0, background: "var(--panel)", borderTop: "1px solid var(--line)" }}>
          <div style={{ fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{focus.title}</div>
          <div className="hint">{focus.author} · {focus.source}</div>
          <div className="row" style={{ marginTop: 4, flexWrap: "wrap", gap: 4 }}>
            <LicensePill spdx={focus.spdx} />
            <span className="pill">{focus.normalization_tier}</span>
            <span className="pill">ports {focus.ports.map((p) => p.name).join(" ")}</span>
          </div>
        </div>
      )}
    </div>
  );
}

export function LicensePill({ spdx }: { spdx: CatalogIcon["spdx"] }) {
  const cls = spdx === "CC-BY-3.0" ? "pill by3" : ZERO_ATTRIBUTION.has(spdx) ? "pill zero" : "pill";
  return <span className={cls}>{LICENSE_LABEL[spdx]}</span>;
}

// ---------------- Bio-Brushes ----------------
function BrushPanel() {
  const theme = useDoc().doc.theme;
  const [format, setFormat] = useState<PlateFormat>(96);
  const [kind, setKind] = useState<ConnectorKind>(studio.get().connectorKind);
  const slot = (i: number) => theme.slots[i];
  const mem = useMemo(() => membranePaths({ spine: arcSpine(60, 7), thicknessMm: 4, headRadiusMm: 0.55, spacingMm: 1.3, docks: [] }, slot(0), "#CBD5E1"), [theme]);
  const dna = useMemo(() => dnaPaths(lineSpine(58), 12, 3, true, slot(1), slot(2)), [theme]);
  const plate = useMemo(() => platePaths(format, 54, syntheticWells(format, "#EFF6FF", slot(1)), (w) => w.fill ?? slot(0), theme.stroke), [format, theme]);
  const tip = (k: ConnectorKind): LocalPath[] => {
    const a: [number, number] = [4, 10],
      b: [number, number] = [52, 10];
    const line: LocalPath = { path: polyline([a, b]), fill: null, stroke: theme.stroke, strokePt: 3, dash: k === "transport" ? [3, 2] : undefined };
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
      <h3><Brush size={16} /> Parametric Bio-Brushes</h3>
      <div className="hint" style={{ marginBottom: 8 }}>Click to place at the camera center or into the selected panel. Shortcuts: M membrane, D DNA, L connector, F frame.</div>
      <button className="brush" onClick={() => A.addBrush("membrane")}>
        <PathPreview paths={mem} viewBox={[-2, -6, 64, 20]} width={72} height={26} />
        <div className="grow"><b>Lipid bilayer</b><div className="hint">Curved spine · receptor docking by membrane_mid port</div></div>
      </button>
      <button className="brush" onClick={() => A.addBrush("dna")}>
        <PathPreview paths={dna} viewBox={[-2, -5, 62, 10]} width={72} height={20} />
        <div className="grow"><b>B-DNA helix</b><div className="hint">130° minor-groove phase · 10.5 bp/turn</div></div>
      </button>
      <div className="brush" role="group" aria-label="Microplate">
        <PathPreview paths={plate} viewBox={[-1, -1, 56, 38]} width={72} height={48} />
        <div className="grow">
          <b>Microplate heatmap</b>
          <div className="row" style={{ marginTop: 4 }}>
            <select className="plain" aria-label="Plate format" value={format} onChange={(e) => setFormat(Number(e.target.value) as PlateFormat)} style={{ width: 84 }}>
              {(Object.keys(PLATE_GRID) as unknown as PlateFormat[]).map((f) => (
                <option key={f} value={f}>{f}-well</option>
              ))}
            </select>
            <button className="btn sm outline" onClick={() => A.addBrush("plate", { format })}>Place</button>
          </div>
          <div className="hint">Wells start explicit “missing”; bind SigCurve data in Desktop.</div>
        </div>
      </div>
      <h4>Labware</h4>
      <div className="grid3">
        {(["tube", "flask", "beaker", "syringe", "dish"] as LabwareKind[]).map((k) => {
          const w = k === "dish" ? 22 : 12,
            h = k === "dish" ? 8 : 18;
          const lw = labwarePaths(k, w, h, 0.55, slot(0), theme.stroke);
          return (
            <button key={k} className="brush" style={{ flexDirection: "column", marginTop: 0 }} onClick={() => A.addBrush(k)}>
              <PathPreview paths={lw.paths} clip={lw.clip} viewBox={[-1, -1, w + 2, h + 2]} width={40} height={34} />
              <span style={{ fontSize: 12, textTransform: "capitalize" }}>{k}</span>
            </button>
          );
        })}
      </div>
      <h4>SBGN connector</h4>
      <div className="grid2">
        {(["activation", "inhibition", "catalysis", "transport", "binding", "bidirectional"] as ConnectorKind[]).map((k) => (
          <button key={k} className="brush" style={{ marginTop: 0 }} aria-pressed={kind === k} onClick={() => { setKind(k); studio.set({ connectorKind: k, tool: "connector" }); }}>
            <PathPreview paths={tip(k)} viewBox={[0, 4, 58, 12]} width={52} height={12} />
            <span style={{ fontSize: 12, textTransform: "capitalize" }}>{k}</span>
          </button>
        ))}
      </div>
      <div className="hint" style={{ marginTop: 6 }}>
        Drag from a port to a port (L), or select two objects and <button className="btn sm outline" onClick={() => A.addBrush("connector")}>Connect</button>
      </div>
      <h4>Shapes, frames &amp; vector import</h4>
      <div className="grid2">
        <button className="btn outline" title="Insert Rectangle (R)" onClick={() => A.addBrush("rect")}>Rectangle (R)</button>
        <button className="btn outline" title="Insert Ellipse (O)" onClick={() => A.addBrush("ellipse")}>Ellipse (O)</button>
        <button className="btn outline" title="Insert Vector Line (⇧L)" onClick={() => A.addBrush("line")}>Line (⇧L)</button>
        <button className="btn outline" title="Import Illustrator / Artcraft / Inkscape SVG" onClick={() => void A.importSvgFile()}>Import SVG…</button>
        <button className="btn outline" onClick={() => A.addBrush("panel")}>Panel frame</button>
        <button className="btn outline" onClick={() => A.addBrush("text")}>Text label</button>
        <button className="btn outline" onClick={() => A.addBrush("scalebar")} title="Requires a selected image panel with µm/px calibration">Scale bar</button>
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
        {runtime && <span className="pill live" style={{ marginLeft: "auto" }}>:{runtime.port} Live</span>}
      </h3>
      <div className="hint" style={{ marginBottom: 8 }}>Live links keep source hashes and evidence. FigSmith never substitutes example data for a missing panel.</div>
      {SUITE.map((s) => {
        const peer = peers.find((p) => p.app === s.id);
        return (
          <div className="card" key={s.app}>
            <div className="row">
              <span className="dot" style={{ background: s.color }} />
              <b className="grow">{s.app}</b>
              <span className={`pill ${peer ? "live" : "err"}`} title={peer ? `PID ${peer.pid} · ${peer.wsUrl}` : fallbackReason}>
                {peer ? "Live" : runtime ? "Offline" : "Desktop only"}
              </span>
            </div>
            <div className="hint" style={{ marginTop: 4 }}>{s.kind} · 127.0.0.1:{s.port}</div>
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
        <div className="hint" style={{ marginTop: 4 }}>Explicit file grant. Fits inside the selected panel frame without stretching; bytes stay outside the .figsmith JSON.</div>
        <div className="row" style={{ marginTop: 8 }}>
          <label className="field grow" title="Optional calibration enables scale bars and FIG-009 checks">
            <span className="k">µm/px</span>
            <input inputMode="decimal" value={um} placeholder="none" onChange={(e) => setUm(e.target.value)} aria-label="Calibration micrometers per pixel" />
          </label>
          <button className="btn outline" onClick={() => void A.linkLocalImage(Number(um) > 0 ? Number(um) : null)}>Link PNG…</button>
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
            <button key={n.id} className="finding" onClick={() => studio.set({ selection: [n.id] })}>
              <Boxes size={14} />
              <div style={{ minWidth: 0 }}>
                <div style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{n.name}</div>
                <div className="meta">{src?.selector.app}/{src?.selector.kind} · sha256 {ev?.media.sha256.slice(0, 10)}…</div>
              </div>
              <span className={`pill ${st === "cached" ? "live" : "err"}`} style={{ textTransform: "capitalize" }}>{st}</span>
            </button>
          );
        })
      )}
      <button className="btn outline" style={{ marginTop: 8, width: "100%" }} onClick={() => setRefresh(A.refreshLinkedPanels())}>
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
            className="grow"
            style={{ textAlign: "left", color: n.visible ? "var(--ink)" : "var(--muted)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}
            onClick={(e) => studio.set({ selection: e.shiftKey ? [...selection, id] : [id] })}
          >
            {n.type === "group" && n.panel ? `Panel ${n.panel.letter}` : n.name}
            <span className="hint"> · {n.type.replace("parametric_", "")}</span>
          </button>
          <button className="btn icon sm" aria-label={n.visible ? "Hide" : "Show"} onClick={() => A.commit([{ op: "put", node: { ...n, visible: !n.visible } }], n.visible ? "Hide" : "Show")}>
            {n.visible ? <Eye size={13} /> : <EyeOff size={13} />}
          </button>
          <button className="btn icon sm" aria-label={n.locked ? "Unlock" : "Lock"} onClick={() => A.commit([{ op: "put", node: { ...n, locked: !n.locked } }], n.locked ? "Unlock" : "Lock")}>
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
                  <button className="btn icon sm" aria-label="Move backward" onClick={() => move(li, i, -1)}><ChevronUp size={12} /></button>
                  <button className="btn icon sm" aria-label="Move forward" onClick={() => move(li, i, 1)}><ChevronDown size={12} /></button>
                </div>
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

// ---------------- Templates (All 30 Curated V1.0 Templates + 3 Quick Examples) ----------------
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
      <PlateGeneratorCard />
      <h3 style={{ marginTop: 12 }}>
        <LayoutTemplate size={16} /> Starter templates
        {curated.length > 0 && <span className="pill live" style={{ marginLeft: "auto" }}>{curated.length} curated</span>}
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
                    <span key={app} className="pill live">{app}</span>
                  ))}
                </div>
                <button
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
          <div className="hint" style={{ marginTop: 2 }}>{t.blurb}</div>
          <div className="row" style={{ marginTop: 6, flexWrap: "wrap", gap: 4 }}>
            <span className="pill">{t.mode}</span>
            <span className="pill">{t.preset}</span>
            {credits.map((c) => <LicensePill key={c.id} spdx={c.spdx} />)}
          </div>
          <button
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

/** 1-Click "Generate Journal Figure Plate" Builder across all 16 mainstream journals & 8 topologies. */
function PlateGeneratorCard() {
  const [preset, setPreset] = useState<Preset>("cell-2col");
  const [layout, setLayout] = useState<PlateLayoutId>("hero-left-2");
  const [populated, setPopulated] = useState(true);
  const [palette, setPalette] = useState<Palette>("editorial");
  const [slots, setSlots] = useState<PanelSlotKind[]>(() => defaultSlotsForLayout("hero-left-2", true));

  const spec = JOURNAL_SPECS[preset];
  const allPresets = Object.keys(JOURNAL_SPECS) as Preset[];
  const allPalettes = Object.keys(PALETTE_LABEL) as Palette[];

  const onChangeLayout = (nextLayout: PlateLayoutId) => {
    setLayout(nextLayout);
    setSlots(defaultSlotsForLayout(nextLayout, populated));
  };
  const onChangePopulated = (nextPop: boolean) => {
    setPopulated(nextPop);
    setSlots(defaultSlotsForLayout(layout, nextPop));
  };

  return (
    <div className="card" id="plate-generator-card" data-testid="plate-generator" style={{ marginTop: 0 }}>
      <div className="row" style={{ marginTop: 0 }}>
        <b className="grow" style={{ fontSize: 13 }}>Generate Journal Figure Plate</b>
        <span className="pill live">16 journals</span>
      </div>
      <div className="hint" style={{ marginTop: 3 }}>
        Exact journal width, badge case/pt &amp; font floor — passes Reviewer #2 in 1 click.
      </div>

      <label className="label" htmlFor="pg-journal" style={{ display: "block", marginTop: 8, marginBottom: 3 }}>Journal preset</label>
      <select
        id="pg-journal"
        className="plain"
        aria-label="Generator journal preset"
        value={preset}
        onChange={(e) => setPreset(e.target.value as Preset)}
      >
        {allPresets.map((p) => (
          <option key={p} value={p}>{PRESET_LABEL[p]}</option>
        ))}
      </select>
      <div className="hint" style={{ marginTop: 4 }} data-testid="pg-spec-summary">
        {spec.widthMm} mm wide · safe ≤ {spec.safeHeightMm} mm · badges {spec.labelCase === "upper" ? "A, B, C" : "a, b, c"} {spec.labelPt} pt · min {spec.minFontPt} pt
      </div>

      <label className="label" htmlFor="pg-layout" style={{ display: "block", marginTop: 8, marginBottom: 3 }}>Multi-panel layout</label>
      <select
        id="pg-layout"
        className="plain"
        aria-label="Generator panel layout"
        value={layout}
        onChange={(e) => onChangeLayout(e.target.value as PlateLayoutId)}
      >
        {PLATE_LAYOUTS.map((l) => (
          <option key={l.id} value={l.id}>{l.label}</option>
        ))}
      </select>

      <label className="label" htmlFor="pg-palette" style={{ display: "block", marginTop: 8, marginBottom: 3 }}>Color theme</label>
      <select
        id="pg-palette"
        className="plain"
        aria-label="Generator color theme"
        value={palette}
        onChange={(e) => setPalette(e.target.value as Palette)}
      >
        {allPalettes.map((p) => (
          <option key={p} value={p}>{PALETTE_LABEL[p]}</option>
        ))}
      </select>

      <div className="seg" role="radiogroup" aria-label="Panel content mode" style={{ marginTop: 8 }}>
        <button
          role="radio"
          aria-checked={populated}
          aria-pressed={populated}
          style={{ flex: 1, justifyContent: "center", fontSize: 11 }}
          onClick={() => onChangePopulated(true)}
        >
          Populated Starters
        </button>
        <button
          role="radio"
          aria-checked={!populated}
          aria-pressed={!populated}
          style={{ flex: 1, justifyContent: "center", fontSize: 11 }}
          onClick={() => onChangePopulated(false)}
        >
          Clean Drop Frames
        </button>
      </div>

      {populated && (
        <details style={{ marginTop: 8 }}>
          <summary className="hint" style={{ cursor: "pointer" }}>Customize {slots.length} panel slots</summary>
          <div style={{ marginTop: 6, display: "flex", flexDirection: "column", gap: 4 }}>
            {slots.map((slot, idx) => (
              <div className="row" key={idx} style={{ marginTop: 0, gap: 6 }}>
                <span className="pill" style={{ minWidth: 24, textAlign: "center" }}>
                  {spec.labelCase === "upper" ? String.fromCharCode(65 + idx) : String.fromCharCode(97 + idx)}
                </span>
                <select
                  className="plain grow"
                  aria-label={`Panel ${idx + 1} slot`}
                  value={slot}
                  onChange={(e) =>
                    setSlots((prev) => prev.map((v, i) => (i === idx ? (e.target.value as PanelSlotKind) : v)))
                  }
                >
                  {(Object.keys(PANEL_SLOT_LABELS) as PanelSlotKind[]).map((k) => (
                    <option key={k} value={k}>{PANEL_SLOT_LABELS[k]}</option>
                  ))}
                </select>
              </div>
            ))}
          </div>
        </details>
      )}

      <button
        className="btn primary sm"
        data-testid="pg-generate-btn"
        style={{ width: "100%", marginTop: 10, justifyContent: "center" }}
        onClick={() => A.generateAndApplyPlate({ preset, layout, populated, slots, palette })}
      >
        Generate Journal Plate
      </button>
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
