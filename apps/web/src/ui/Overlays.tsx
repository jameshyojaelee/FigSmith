// Command Palette (⌘K), Keyboard Shortcuts Sheet (?), Toast notification,
// and Pro Canvas SVG/HUD Overlays (Smart Guides, Alt-Hover mm Distances,
// Key-Object Double Outline, Isolation Mode Banner, Pro Vector Tool Previews).
import { Command as CommandIcon, Layers, Search, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { drawerRows } from "../audit/presentation";
import { searchIcons } from "../catalog/catalog";
import type { Point } from "../scene/types";
import * as A from "../state/actions";
import { docStore, studio, useStudio } from "../state/studio";
import { COMMANDS, shortcutLabel } from "./commands";
import { useReport } from "./ReviewerSheet";
import type { DistanceReadout, EqualSpacingGuide, SmartGuideLine } from "./smartGuides";
import type {
  FreeTransformPreviewGeometry,
  KnifePreviewGeometry,
  ScissorsHoverPreview,
  ShapeBuilderPreviewGeometry,
} from "./VectorToolEngine";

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

// =========================================================================================
// Pro Illustrator Canvas Overlays (Smart Guides, Alt-Hover Distances, Key-Object,
// Isolation Mode Breadcrumb Banner, and Scissors/Knife/Shape-Builder/Free-Transform)
// =========================================================================================

export function SmartGuidesOverlay({
  guides,
  equalSpacingGuides,
  toScreen,
}: {
  guides: readonly SmartGuideLine[];
  equalSpacingGuides: readonly EqualSpacingGuide[];
  toScreen: (p: Point) => [number, number];
}) {
  if (guides.length === 0 && equalSpacingGuides.length === 0) return null;

  return (
    <g className="smart-guides-overlay" data-testid="smart-guides-overlay">
      {guides.map((g, i) => {
        const p1 = g.axis === "x" ? toScreen([g.posMm, g.fromMm]) : toScreen([g.fromMm, g.posMm]);
        const p2 = g.axis === "x" ? toScreen([g.posMm, g.toMm]) : toScreen([g.toMm, g.posMm]);
        const stroke = g.kind === "guide" ? "#38BDF8" : g.kind === "margin" ? "#D99B43" : "#DE7454";
        return (
          <g key={`sg-${i}`}>
            <line x1={p1[0]} y1={p1[1]} x2={p2[0]} y2={p2[1]} stroke="#161513" strokeWidth={2.2} opacity={0.65} />
            <line
              x1={p1[0]}
              y1={p1[1]}
              x2={p2[0]}
              y2={p2[1]}
              stroke={stroke}
              strokeWidth={1.1}
              strokeDasharray={g.kind === "center" || g.kind === "margin" ? "4 3" : undefined}
            />
          </g>
        );
      })}

      {equalSpacingGuides.map((eq, i) => {
        const label = `${Number(eq.gapMm.toFixed(1))} mm`;
        return (
          <g key={`eq-${i}`} data-testid={`equal-spacing-guide-${i}`}>
            {eq.spans.map((sp, si) => {
              const a = eq.axis === "x" ? toScreen([sp.fromMm, sp.crossMm]) : toScreen([sp.crossMm, sp.fromMm]);
              const b = eq.axis === "x" ? toScreen([sp.toMm, sp.crossMm]) : toScreen([sp.crossMm, sp.toMm]);
              const mx = (a[0] + b[0]) / 2;
              const my = (a[1] + b[1]) / 2;
              const pillW = Math.max(36, label.length * 6 + 10);
              return (
                <g key={si}>
                  <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke="#DE7454" strokeWidth={1.25} />
                  {eq.axis === "x" ? (
                    <>
                      <line x1={a[0]} y1={a[1] - 4} x2={a[0]} y2={a[1] + 4} stroke="#DE7454" strokeWidth={1.25} />
                      <line x1={b[0]} y1={b[1] - 4} x2={b[0]} y2={b[1] + 4} stroke="#DE7454" strokeWidth={1.25} />
                    </>
                  ) : (
                    <>
                      <line x1={a[0] - 4} y1={a[1]} x2={a[0] + 4} y2={a[1]} stroke="#DE7454" strokeWidth={1.25} />
                      <line x1={b[0] - 4} y1={b[1]} x2={b[0] + 4} y2={b[1]} stroke="#DE7454" strokeWidth={1.25} />
                    </>
                  )}
                  <rect x={mx - pillW / 2} y={my - 8} width={pillW} height={16} rx={4} fill="#DE7454" />
                  <text
                    x={mx}
                    y={my + 3.5}
                    textAnchor="middle"
                    fontSize={9.5}
                    fontWeight={600}
                    fill="#FFFFFF"
                    style={{ fontFamily: "var(--mono)" }}
                  >
                    {label}
                  </text>
                </g>
              );
            })}
          </g>
        );
      })}
    </g>
  );
}

export function AltDistancesOverlay({
  distances,
  toScreen,
}: {
  distances: readonly DistanceReadout[];
  toScreen: (p: Point) => [number, number];
}) {
  if (distances.length === 0) return null;

  return (
    <g className="alt-distances-overlay" data-testid="alt-distances-overlay">
      {distances.map((d, i) => {
        const a = toScreen(d.fromMm);
        const b = toScreen(d.toMm);
        const mx = (a[0] + b[0]) / 2;
        const my = (a[1] + b[1]) / 2;
        const pillW = Math.max(40, d.label.length * 6.2 + 10);
        return (
          <g key={`altd-${i}`} data-testid={`alt-distance-${i}`}>
            <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke="#161513" strokeWidth={2.4} opacity={0.65} />
            <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} stroke="#E06C68" strokeWidth={1.25} />
            {d.axis === "x" ? (
              <>
                <line x1={a[0]} y1={a[1] - 4} x2={a[0]} y2={a[1] + 4} stroke="#E06C68" strokeWidth={1.25} />
                <line x1={b[0]} y1={b[1] - 4} x2={b[0]} y2={b[1] + 4} stroke="#E06C68" strokeWidth={1.25} />
              </>
            ) : (
              <>
                <line x1={a[0] - 4} y1={a[1]} x2={a[0] + 4} y2={a[1]} stroke="#E06C68" strokeWidth={1.25} />
                <line x1={b[0] - 4} y1={b[1]} x2={b[0] + 4} y2={b[1]} stroke="#E06C68" strokeWidth={1.25} />
              </>
            )}
            <rect x={mx - pillW / 2} y={my - 8.5} width={pillW} height={17} rx={4} fill="#E06C68" />
            <text
              x={mx}
              y={my + 3.5}
              textAnchor="middle"
              fontSize={9.5}
              fontWeight={600}
              fill="#FFFFFF"
              style={{ fontFamily: "var(--mono)" }}
            >
              {d.label}
            </text>
          </g>
        );
      })}
    </g>
  );
}

export function KeyObjectOutlineOverlay({
  pts,
  toScreen,
}: {
  pts: Point[] | null;
  toScreen: (p: Point) => [number, number];
}) {
  if (!pts || pts.length < 3) return null;
  const polyStr = pts.map((q) => toScreen(q).join(",")).join(" ");
  const [tx, ty] = toScreen(pts[0]);

  return (
    <g className="key-object-outline" data-testid="key-object-outline">
      <polygon points={polyStr} fill="none" stroke="#FFFFFF" strokeWidth={5.5} opacity={0.9} />
      <polygon points={polyStr} fill="none" stroke="var(--accent, #DE7454)" strokeWidth={3} />
      <polygon points={polyStr} fill="none" stroke="#161513" strokeWidth={0.9} strokeDasharray="3 2" />
      <g transform={`translate(${tx}, ${ty - 16})`}>
        <rect x={0} y={0} width={34} height={14} rx={3} fill="var(--accent, #DE7454)" />
        <text
          x={17}
          y={10.2}
          textAnchor="middle"
          fontSize={8.5}
          fontWeight={700}
          fill="#FFFFFF"
          style={{ fontFamily: "var(--mono)" }}
        >
          KEY
        </text>
      </g>
    </g>
  );
}

export function IsolationModeBanner({
  groupName,
  onExit,
}: {
  groupName: string;
  onExit: () => void;
}) {
  return (
    <div
      role="status"
      aria-label={`Isolation Mode: Editing Group ${groupName}`}
      data-testid="isolation-mode-banner"
      onPointerDown={(e) => e.stopPropagation()}
      style={{
        position: "absolute",
        top: 10,
        left: "50%",
        transform: "translateX(-50%)",
        zIndex: 18,
        display: "inline-flex",
        alignItems: "center",
        gap: 10,
        padding: "5px 10px 5px 12px",
        borderRadius: 99,
        background: "var(--panel)",
        border: "1px solid var(--accent-border)",
        boxShadow: "var(--shadow)",
        color: "var(--text)",
        fontSize: 12,
        fontWeight: 500,
      }}
    >
      <Layers size={13} style={{ color: "var(--accent-text)" }} />
      <span>
        Editing Group: <strong>{groupName}</strong>
      </span>
      <button
        type="button"
        className="secondary xs"
        data-testid="exit-isolation-btn"
        onClick={onExit}
      >
        Exit Isolation (Esc)
      </button>
    </div>
  );
}

export function ProVectorToolOverlay({
  scissors,
  knife,
  shapeBuilder,
  freeTransform,
  toScreen,
}: {
  scissors: ScissorsHoverPreview | null;
  knife: KnifePreviewGeometry | null;
  shapeBuilder: ShapeBuilderPreviewGeometry | null;
  freeTransform: FreeTransformPreviewGeometry | null;
  toScreen: (p: Point) => [number, number];
}) {
  return (
    <g className="pro-vector-tool-overlay" data-testid="pro-vector-tool-overlay">
      {scissors && (() => {
        const [sx, sy] = toScreen(scissors.point);
        return (
          <g data-testid="scissors-preview">
            <circle
              cx={sx}
              cy={sy}
              r={6.5}
              fill="none"
              stroke={scissors.atAnchor ? "#D99B43" : "#DE7454"}
              strokeWidth={1.6}
            />
            <circle cx={sx} cy={sy} r={2.8} fill="#FFFFFF" stroke="#DE7454" strokeWidth={1.3} />
          </g>
        );
      })()}

      {knife && knife.active && knife.points.length >= 2 && (
        <polyline
          data-testid="knife-preview"
          points={knife.points.map((pt) => toScreen(pt).join(",")).join(" ")}
          fill="none"
          stroke="#E06C68"
          strokeWidth={1.8}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={knife.straight ? "6 3" : "3 2"}
        />
      )}

      {shapeBuilder && shapeBuilder.active && shapeBuilder.points.length >= 1 && (
        <g data-testid="shape-builder-preview">
          {shapeBuilder.points.length >= 2 && (
            <polyline
              points={shapeBuilder.points.map((pt) => toScreen(pt).join(",")).join(" ")}
              fill="none"
              stroke={shapeBuilder.mode === "punch" ? "#E06C68" : "#DE7454"}
              strokeWidth={2.2}
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeDasharray={shapeBuilder.mode === "punch" ? "4 3" : undefined}
            />
          )}
          {(() => {
            const last = toScreen(shapeBuilder.points[shapeBuilder.points.length - 1]);
            return (
              <circle
                cx={last[0]}
                cy={last[1]}
                r={4.5}
                fill={shapeBuilder.mode === "punch" ? "#E06C68" : "#DE7454"}
                stroke="#FFFFFF"
                strokeWidth={1.4}
              />
            );
          })()}
        </g>
      )}

      {freeTransform && (
        <g data-testid="free-transform-preview">
          <polygon
            points={freeTransform.outline.map((pt) => toScreen(pt).join(",")).join(" ")}
            fill="none"
            stroke="#FFFFFF"
            strokeWidth={2.5}
            opacity={0.8}
          />
          <polygon
            points={freeTransform.outline.map((pt) => toScreen(pt).join(",")).join(" ")}
            fill="none"
            stroke="#DE7454"
            strokeWidth={1.35}
            strokeDasharray={freeTransform.mode === "skew" ? "4 2" : undefined}
          />
          {freeTransform.handles.map((h) => {
            const [hx, hy] = toScreen(h.point);
            const isCorner = h.id.length === 2;
            const isActive = freeTransform.handle === h.id;
            return (
              <rect
                key={h.id}
                x={hx - 4}
                y={hy - 4}
                width={8}
                height={8}
                rx={isCorner ? 1.5 : 4}
                fill={isActive ? "#DE7454" : "#FFFFFF"}
                stroke="#DE7454"
                strokeWidth={1.5}
              />
            );
          })}
        </g>
      )}
    </g>
  );
}
