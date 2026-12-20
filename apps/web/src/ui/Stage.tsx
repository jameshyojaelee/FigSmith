// Hybrid Tri-Layer stage: Layer 2 Canvas2D painter + Layer 3 thin SVG/DOM overlay.
// Canvas alone owns non-passive wheel and WebKit gesture listeners (§4).
import { useEffect, useMemo, useRef, useState } from "react";
import { assets } from "../bridge/assets";
import { engine, wasmRuntime } from "../bridge/engine";
import { iconById } from "../catalog/catalog";
import { highChromaMask, proofPixels } from "../color/color";
import { BASE_PX_PER_MM, CanvasRenderer, canvasMeasurer } from "../render/CanvasRenderer";
import { mm3, roundAway } from "../scene/canonical";
import { insertEdits, makeConnector, makeDna, makeMembrane, makePanel, makeText } from "../scene/factory";
import { hasPose, nodePorts, parentMap, setTextMeasurer, union, worldBounds } from "../scene/geometry";
import { JOURNAL_SPECS } from "../scene/registry";
import type { Box, Edit, Id, Point, SceneNode } from "../scene/types";
import { commit, importExternalSvg, mediaFor, placeIcon } from "../state/actions";
import { docStore, studio, toast, useDoc, useStudio } from "../state/studio";
import { useViewport, viewport } from "../state/viewport";
import { hitTest, movedNode, nearestPort, panelAt, snap, toLocal, worldOutline, type Guide } from "./interaction";
import { TextEditor } from "./TextEditor";

type Drag =
  | { kind: "move"; start: Point; ids: Id[]; moved: boolean }
  | { kind: "pan"; last: [number, number] }
  | { kind: "marquee"; start: Point; now: Point; additive: boolean }
  | { kind: "resize"; id: Id; start: Point; box: Box; corner: number }
  | { kind: "rotate"; id: Id; center: Point; startAngle: number; startDeg: number }
  | { kind: "connect"; from: Id; fromPort: Id; start: Point; now: Point }
  | { kind: "draw"; tool: "membrane" | "dna" | "frame"; start: Point; now: Point };

const HINTS: Record<string, string> = {
  plate: "Plate mode · pick a journal width in the Inspector, then drop a plot or icon into a lettered cell.",
  pathway: "Pathway mode · press M and drag to place a membrane, dock a receptor by its port, then L to connect a target.",
  workflow: "Workflow mode · place a plate or tube from Brushes and connect two steps with L.",
};

export function Stage() {
  const host = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const proofRef = useRef<HTMLCanvasElement>(null);
  const rendererRef = useRef<CanvasRenderer | null>(null);
  const snapState = useDoc();
  const doc = snapState.doc;
  const tool = useStudio((s) => s.tool);
  const selection = useStudio((s) => s.selection);
  const mode = useStudio((s) => s.mode);
  const showGrid = useStudio((s) => s.showGrid);
  const proof = useStudio((s) => s.proof);
  const showOriginal = useStudio((s) => s.showOriginal);
  const editingText = useStudio((s) => s.editingText);
  const focusBox = useStudio((s) => s.focusBox);
  const camera = useViewport((v) => v.camera);
  const cssW = useViewport((v) => v.cssW);
  const cssH = useViewport((v) => v.cssH);
  const [drag, setDrag] = useState<Drag | null>(null);
  const [guides, setGuides] = useState<Guide[]>([]);
  const [hover, setHover] = useState<Id | null>(null);
  const [space, setSpace] = useState(false);
  const [dropPanel, setDropPanel] = useState<Id | null>(null);
  const [hintSeen, setHintSeen] = useState<Record<string, boolean>>({});
  const [frameTick, setFrameTick] = useState(0);
  const k = BASE_PX_PER_MM * camera.zoom;

  // --- renderer lifecycle ---
  useEffect(() => {
    const r = new CanvasRenderer(canvasRef.current!);
    rendererRef.current = r;
    setTextMeasurer(canvasMeasurer());
    r.onFrame = () => setFrameTick((t) => (t + 1) % 1e9);
    const ro = new ResizeObserver(() => {
      const el = host.current!;
      const w = el.clientWidth, h = el.clientHeight;
      r.resize(w, h, window.devicePixelRatio || 1);
      const first = viewport.get().cssW === 800 && viewport.get().cssH === 600;
      viewport.set({ cssW: w, cssH: h });
      if (first || viewport.get().fitMode) viewport.fit(docStore.doc.artboard.widthMm, docStore.doc.artboard.heightMm);
    });
    ro.observe(host.current!);
    (window as unknown as { __figsmith: unknown }).__figsmith = {
      renderer: r,
      cache: () => r.cache.stats(),
      doc: () => docStore.doc,
      rev: () => docStore.rev,
      sel: () => studio.get().selection,
      wasm: wasmRuntime,
    };
    return () => {
      ro.disconnect();
      r.dispose();
      rendererRef.current = null;
    };
  }, []);

  // Display list follows the view (preview or committed) and local media availability.
  const [assetTick, setAssetTick] = useState(0);
  useEffect(() => { const off = assets.subscribe(() => setAssetTick((t) => t + 1)); return () => void off(); }, []);
  useEffect(() => {
    const r = rendererRef.current;
    if (!r) return;
    r.setScene(engine.frame(doc, mediaFor), doc.artboard);
  }, [doc, assetTick]);
  useEffect(() => {
    rendererRef.current?.setCamera(camera, viewport.get().interacting);
  }, [camera]);
  // Theme or document change supersedes every in-flight decode (cacheEpoch).
  const themeKey = doc.theme.paletteId + doc.documentId;
  useEffect(() => {
    rendererRef.current?.cache.invalidate();
    rendererRef.current?.invalidate();
  }, [themeKey]);
  // Refit when artboard dimensions change in fit mode.
  useEffect(() => {
    if (viewport.get().fitMode) viewport.fit(doc.artboard.widthMm, doc.artboard.heightMm);
  }, [doc.artboard.widthMm, doc.artboard.heightMm, doc.documentId]);

  // --- Proof composite (paper bounds only; excluded from file/undo/export) ---
  useEffect(() => {
    const pc = proofRef.current, r = rendererRef.current;
    if (!pc || !r) return;
    const ctx = pc.getContext("2d")!;
    pc.width = canvasRef.current!.width;
    pc.height = canvasRef.current!.height;
    ctx.clearRect(0, 0, pc.width, pc.height);
    if (proof === "off" || showOriginal) return;
    const paper = r.readPaper();
    if (!paper) return;
    const { data, x, y } = paper;
    if (proof === "cmyk") {
      const mask = highChromaMask(data.data, data.width, data.height);
      const out = ctx.createImageData(data.width, data.height);
      for (let py = 0; py < data.height; py++) {
        for (let px = 0; px < data.width; px++) {
          const i = py * data.width + px;
          if (!mask[i]) continue;
          const stripe = Math.floor((px + py) / (6 * (window.devicePixelRatio || 1))) % 2;
          const on = (px + py) % Math.round(6 * (window.devicePixelRatio || 1)) < (window.devicePixelRatio || 1);
          if (!on) continue;
          const v = stripe ? 255 : 0;
          out.data.set([v, v, v, 128], i * 4);
        }
      }
      ctx.putImageData(out, x, y);
    } else {
      proofPixels(proof, data.data);
      ctx.putImageData(data, x, y);
    }
  }, [proof, showOriginal, frameTick]);

  // --- Gestures: wheel + WebKit GestureEvent, de-duplicated (non-passive) ---
  useEffect(() => {
    const el = host.current!;
    let gesture: { startZoom: number } | null = null;
    let settle = 0;
    const markInteracting = () => {
      viewport.set({ interacting: true });
      clearTimeout(settle);
      settle = window.setTimeout(() => viewport.set({ interacting: false }), 80);
    };
    const local = (e: { clientX: number; clientY: number }) => {
      const r = el.getBoundingClientRect();
      return [e.clientX - r.left, e.clientY - r.top] as const;
    };
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      if (gesture) return; // WebKit gesture stream owns pinch; drop concurrent ctrl-wheel
      const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? el.clientHeight : 1;
      markInteracting();
      if (e.ctrlKey) {
        const [sx, sy] = local(e);
        viewport.zoomAt(Math.exp(-0.01 * e.deltaY * unit), sx, sy);
      } else {
        // Native momentum arrives as further wheel events; no JS inertia on top.
        viewport.panBy(-e.deltaX * unit, -e.deltaY * unit);
      }
    };
    type GE = Event & { scale: number; clientX: number; clientY: number };
    const onGStart = (e: Event) => {
      e.preventDefault();
      gesture = { startZoom: viewport.get().camera.zoom };
    };
    const onGChange = (e: Event) => {
      e.preventDefault();
      if (!gesture) return;
      const ge = e as GE;
      const [sx, sy] = local(ge);
      markInteracting();
      const target = gesture.startZoom * ge.scale;
      viewport.zoomAt(target / viewport.get().camera.zoom, sx, sy);
    };
    const onGEnd = (e: Event) => {
      e.preventDefault();
      gesture = null;
    };
    const clear = () => (gesture = null);
    el.addEventListener("wheel", onWheel, { passive: false });
    el.addEventListener("gesturestart", onGStart, { passive: false });
    el.addEventListener("gesturechange", onGChange, { passive: false });
    el.addEventListener("gestureend", onGEnd, { passive: false });
    window.addEventListener("blur", clear);
    return () => {
      el.removeEventListener("wheel", onWheel);
      el.removeEventListener("gesturestart", onGStart);
      el.removeEventListener("gesturechange", onGChange);
      el.removeEventListener("gestureend", onGEnd);
      window.removeEventListener("blur", clear);
    };
  }, []);

  // Space-drag pans; paste SVG markup/files directly from Illustrator, Artcraft, or Inkscape clipboard.
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (e.code === "Space" && !isTyping(e)) {
        setSpace(true);
        e.preventDefault();
      }
    };
    const up = (e: KeyboardEvent) => e.code === "Space" && setSpace(false);
    const onPaste = (e: ClipboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.isContentEditable || target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT")) return;
      const dt = e.clipboardData;
      if (!dt) return;
      const svgFile = [...dt.files].find((f) => f.type === "image/svg+xml" || /\.svg$/i.test(f.name));
      if (svgFile) {
        e.preventDefault();
        void svgFile.text().then((txt) => importExternalSvg(txt, svgFile.name));
        return;
      }
      const svgMarkup = dt.getData("image/svg+xml");
      if (svgMarkup && /<svg\b/i.test(svgMarkup)) {
        e.preventDefault();
        void importExternalSvg(svgMarkup, "Pasted Vector SVG");
        return;
      }
      const plain = dt.getData("text/plain");
      if (plain && /<svg\b/i.test(plain) && /<\/svg\s*>/i.test(plain)) {
        e.preventDefault();
        void importExternalSvg(plain, "Pasted Vector SVG");
      }
    };
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    window.addEventListener("paste", onPaste);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("paste", onPaste);
    };
  }, []);

  const toWorld = (e: { clientX: number; clientY: number }): Point => {
    const r = host.current!.getBoundingClientRect();
    const c = viewport.get().camera;
    return [(e.clientX - r.left - cssW / 2) / k + c.cx, (e.clientY - r.top - cssH / 2) / k + c.cy];
  };
  const toScreen = (p: Point): [number, number] => [(p[0] - camera.cx) * k + cssW / 2, (p[1] - camera.cy) * k + cssH / 2];

  const onPointerDown = (e: React.PointerEvent) => {
    if (e.button !== 0 && e.button !== 1) return;
    (e.target as Element).setPointerCapture?.(e.pointerId);
    host.current?.focus({ preventScroll: true });
    const p = toWorld(e);
    if (tool === "hand" || space || e.button === 1) return setDrag({ kind: "pan", last: [e.clientX, e.clientY] });
    const d = docStore.doc;
    if (tool === "membrane" || tool === "dna" || tool === "frame") return setDrag({ kind: "draw", tool, start: p, now: p });
    if (tool === "text") {
      const parent = panelAt(d, p);
      const node = makeText(d, toLocal(d, parent, p), [{ text: "Label", bold: false, italic: false, baseline: "normal", ink: "#000000" }]);
      if (commit(insertEdits(d, node, parent), "Add text")) studio.set({ selection: [node.id], editingText: node.id, tool: "select" });
      return;
    }
    const hit = hitTest(d, p, 4 / k);
    if (tool === "connector") {
      if (!hit || !hasPose(d.nodes[hit])) return toast("Start a connector on an object's port.", "info");
      const port = nearestPort(d, hit, p);
      if (port) setDrag({ kind: "connect", from: hit, fromPort: port.name, start: port.point, now: p });
      return;
    }
    if (!hit) {
      if (!e.shiftKey) studio.set({ selection: [] });
      return setDrag({ kind: "marquee", start: p, now: p, additive: e.shiftKey });
    }
    let sel = studio.get().selection;
    if (e.shiftKey) sel = sel.includes(hit) ? sel.filter((x) => x !== hit) : [...sel, hit];
    else if (!sel.includes(hit)) sel = [hit];
    studio.set({ selection: sel });
    if (e.detail === 2 && d.nodes[hit]?.type === "text") return studio.set({ editingText: hit });
    setDrag({ kind: "move", start: p, ids: sel.filter((id) => !d.nodes[id]?.locked), moved: false });
  };

  const onPointerMove = (e: React.PointerEvent) => {
    const p = toWorld(e);
    viewport.set({ pointerMm: p });
    if (!drag) {
      if (tool === "select" || tool === "connector") setHover(hitTest(docStore.doc, p, 4 / k));
      return;
    }
    const d = docStore.doc;
    const pm = parentMap(d);
    switch (drag.kind) {
      case "pan":
        viewport.panBy(e.clientX - drag.last[0], e.clientY - drag.last[1]);
        setDrag({ ...drag, last: [e.clientX, e.clientY] });
        return;
      case "marquee":
        setDrag({ ...drag, now: p });
        return;
      case "draw":
        setDrag({ ...drag, now: p });
        return;
      case "connect":
        setDrag({ ...drag, now: p });
        setHover(hitTest(d, p, 4 / k));
        return;
      case "move": {
        let dw: Point = [p[0] - drag.start[0], p[1] - drag.start[1]];
        if (!drag.moved && Math.hypot(dw[0], dw[1]) * k < 3) return;
        const docked = new Set(Object.values(d.nodes).flatMap((n) => (n.type === "parametric_membrane" ? n.docks.map((x) => x.iconId) : [])));
        const ids = drag.ids.filter((id) => !docked.has(id) && hasPose(d.nodes[id]));
        let box: Box | null = null;
        for (const id of ids) {
          const b = worldBounds(d, id, pm);
          if (b) box = box ? union(box, b) : b;
        }
        let g: Guide[] = [];
        if (box && !(e.metaKey || e.ctrlKey)) {
          const s = snap(d, { ...box, x: box.x + dw[0], y: box.y + dw[1] }, new Set(ids), 4 / k, pm);
          dw = [dw[0] + s.dx, dw[1] + s.dy];
          g = s.guides;
        }
        setGuides(g);
        const edits: Edit[] = ids.map((id) => ({ op: "put", node: movedNode(d, d.nodes[id], dw, pm) }));
        docStore.preview(edits);
        if (!drag.moved) setDrag({ ...drag, moved: true });
        return;
      }
      case "resize": {
        const n = d.nodes[drag.id];
        if (!n || !hasPose(n)) return;
        const dx = p[0] - drag.start[0], dy = p[1] - drag.start[1];
        const w = Math.max(1, drag.box.w + (drag.corner === 1 || drag.corner === 2 ? dx : -dx));
        const h = Math.max(1, drag.box.h + (drag.corner >= 2 ? dy : -dy));
        docStore.preview([{ op: "put", node: resized(n, w, h, drag.box) }]);
        return;
      }
      case "rotate": {
        const n = d.nodes[drag.id];
        if (!n || !hasPose(n)) return;
        const a = (Math.atan2(p[1] - drag.center[1], p[0] - drag.center[0]) * 180) / Math.PI;
        let deg = drag.startDeg + (a - drag.startAngle);
        if (e.shiftKey) deg = Math.round(deg / 15) * 15;
        deg = roundAway(((((deg + 180) % 360) + 360) % 360) - 180, 3);
        docStore.preview([{ op: "put", node: { ...n, rotationDeg: deg >= 180 ? deg - 360 : deg } as SceneNode }]);
        return;
      }
    }
  };

  const onPointerUp = (e: React.PointerEvent) => {
    const d = docStore.doc;
    const v = docStore.view;
    if (!drag) return;
    const p = toWorld(e);
    switch (drag.kind) {
      case "move":
      case "resize":
      case "rotate": {
        if (v !== d) {
          const changed = Object.keys(v.nodes).filter((id) => v.nodes[id] !== d.nodes[id]);
          const edits: Edit[] = changed.map((id) => ({ op: "put", node: v.nodes[id] }));
          docStore.preview(null);
          commit(edits, drag.kind === "move" ? "Move" : drag.kind === "resize" ? "Resize" : "Rotate");
        }
        break;
      }
      case "marquee": {
        const b = normBox(drag.start, drag.now);
        if (b.w * k > 3 || b.h * k > 3) {
          const pm = parentMap(d);
          const hits = Object.keys(d.nodes).filter((id) => {
            const n = d.nodes[id];
            if (n.type === "group" && !n.panel) return false;
            const nb = worldBounds(d, id, pm);
            return nb && nb.x >= b.x && nb.y >= b.y && nb.x + nb.w <= b.x + b.w && nb.y + nb.h <= b.y + b.h && !(pm.get(id)?.parent && d.nodes[pm.get(id)!.parent!]?.type === "group" && hitsParent(d, pm.get(id)!.parent!, b));
          });
          studio.set({ selection: drag.additive ? [...new Set([...studio.get().selection, ...hits])] : hits });
        }
        break;
      }
      case "connect": {
        const target = hitTest(d, p, 4 / k);
        if (target && target !== drag.from && hasPose(d.nodes[target])) {
          const pm = parentMap(d);
          const pa = pm.get(drag.from)?.parent ?? null, pb = pm.get(target)?.parent ?? null;
          if (pa !== pb) toast("Connector endpoints must share a parent (same panel or page).", "warn");
          else {
            const port = nearestPort(d, target, p)!;
            const node = makeConnector(d, { nodeId: drag.from, port: drag.fromPort }, { nodeId: target, port: port.name }, studio.get().connectorKind);
            if (commit(insertEdits(d, node, pa), "Connect")) studio.set({ selection: [node.id] });
          }
        }
        break;
      }
      case "draw": {
        const b = normBox(drag.start, drag.now);
        const parent = drag.tool === "frame" ? null : panelAt(d, drag.start);
        const o = toLocal(d, parent, [b.x, b.y]);
        const wide = b.w * k > 8;
        let node: SceneNode;
        if (drag.tool === "frame") {
          const spec = JOURNAL_SPECS[d.journalPreset];
          const count = Object.values(d.nodes).filter((n) => n.type === "group" && n.panel).length;
          const letter = spec.labelCase === "upper" ? String.fromCharCode(65 + count) : String.fromCharCode(97 + count);
          node = makePanel(d, o, wide ? b.w : 60, wide ? Math.max(10, b.h) : 45, letter);
        } else if (drag.tool === "membrane") node = makeMembrane(d, [o[0], mm3(o[1] - 6)], wide ? mm3(b.w) : 80, 6);
        else node = makeDna(d, o, wide ? mm3(b.w) : 50);
        if (commit(insertEdits(d, node, parent), `Add ${drag.tool}`)) studio.set({ selection: [node.id], tool: "select" });
        break;
      }
    }
    setDrag(null);
    setGuides([]);
  };

  // --- DnD from the library or external .svg files (Illustrator / Artcraft / Inkscape) ---
  const onDragOver = (e: React.DragEvent) => {
    const hasIcon = e.dataTransfer.types.includes("application/x-figsmith-icon");
    const hasFiles = e.dataTransfer.types.includes("Files");
    if (!hasIcon && !hasFiles) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "copy";
    setDropPanel(panelAt(docStore.doc, toWorld(e)));
  };
  const onDrop = (e: React.DragEvent) => {
    const id = e.dataTransfer.getData("application/x-figsmith-icon");
    setDropPanel(null);
    const d = docStore.doc;
    const p = toWorld(e);
    const parent = panelAt(d, p);
    if (id) {
      e.preventDefault();
      const icon = iconById(id);
      if (!icon) return;
      const w = 16, h = (w * icon.viewBox[1]) / icon.viewBox[0];
      placeIcon(icon, { origin: toLocal(d, parent, [p[0] - w / 2, p[1] - h / 2]), parent });
      return;
    }
    const svgFiles = [...e.dataTransfer.files].filter((f) => f.type === "image/svg+xml" || /\.svg$/i.test(f.name));
    if (svgFiles.length > 0) {
      e.preventDefault();
      svgFiles.forEach((file, idx) => {
        void file.text().then((txt) =>
          importExternalSvg(txt, file.name, {
            origin: toLocal(docStore.doc, parent, [p[0] - 16 + idx * 4, p[1] - 16 + idx * 4]),
            parent,
          }),
        );
      });
    }
  };

  // --- Overlay geometry ---
  const pm = useMemo(() => parentMap(doc), [doc]);
  const selOutlines = selection.map((id) => ({ id, pts: worldOutline(doc, id, pm) })).filter((x) => x.pts);
  const single = selection.length === 1 ? doc.nodes[selection[0]] : undefined;
  const singleBox = single && hasPose(single) ? worldBounds(doc, single.id, pm) : null;
  const resizable = single && ["icon", "shape", "labware", "microplate", "linked_panel", "group"].includes(single.type) && !single.locked && !(single.type === "group" && !single.panel);
  const rotatable = single && hasPose(single) && !single.locked && !(single.type === "group" && single.panel);
  const showPorts = tool === "connector" || drag?.kind === "connect";
  const portNodes = showPorts ? [hover, drag?.kind === "connect" ? drag.from : null].filter(Boolean) as Id[] : selection.filter((id) => doc.nodes[id]?.type === "icon");
  const cursor = tool === "hand" || space ? (drag?.kind === "pan" ? "grabbing" : "grab") : tool === "text" ? "text" : tool === "select" ? (hover ? "move" : "default") : "crosshair";
  const editing = editingText ? doc.nodes[editingText] : undefined;

  const poly = (pts: Point[]) => pts.map((q) => toScreen(q).join(",")).join(" ");

  return (
    <div
      ref={host}
      className="stage"
      tabIndex={0}
      aria-label="Figure canvas"
      data-testid="stage"
      style={{ cursor }}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerLeave={() => viewport.set({ pointerMm: null })}
      onDragOver={onDragOver}
      onDragLeave={() => setDropPanel(null)}
      onDrop={onDrop}
    >
      <canvas ref={canvasRef} className="paint" />
      <canvas ref={proofRef} className="proof" aria-hidden />
      <svg className="overlay" aria-hidden style={{ pointerEvents: "none" }}>
        {/* Millimeter grid (default OFF for populated examples; non-duplicated 1/5/10 mm lines when toggled ON). */}
        {showGrid && (() => {
          const W = doc.artboard.widthMm, H = doc.artboard.heightMm;
          const lines = (step: number, skipMultiple?: number) => {
            let dd = "";
            for (let x = step; x < W; x += step) {
              if (skipMultiple && x % skipMultiple === 0) continue;
              const [sx, sy] = toScreen([x, 0]);
              dd += `M${sx.toFixed(1)} ${sy.toFixed(1)}V${toScreen([x, H])[1].toFixed(1)}`;
            }
            for (let y = step; y < H; y += step) {
              if (skipMultiple && y % skipMultiple === 0) continue;
              const [sx, sy] = toScreen([0, y]);
              dd += `M${sx.toFixed(1)} ${sy.toFixed(1)}H${toScreen([W, y])[0].toFixed(1)}`;
            }
            return dd;
          };
          return (
            <g aria-hidden data-testid="artboard-grid">
              {k * 1 >= 6 && <path d={lines(1, 5)} stroke="#64748B" strokeOpacity={0.04} strokeWidth={0.5} fill="none" />}
              {k * 5 >= 10 && <path d={lines(5, 10)} stroke="#64748B" strokeOpacity={0.07} strokeWidth={0.5} fill="none" />}
              <path d={lines(10)} stroke="#64748B" strokeOpacity={0.12} strokeWidth={0.75} fill="none" />
            </g>
          );
        })()}
        {/* Panel frame guides (overlay only, never exported) */}
        {Object.values(doc.nodes).map((n) => {
          if (n.type !== "group" || !n.panel) return null;
          const pts = worldOutline(doc, n.id, pm);
          if (!pts) return null;
          const empty = n.children.length === 0;
          const [cx, cy] = toScreen([(pts[0][0] + pts[2][0]) / 2, (pts[0][1] + pts[2][1]) / 2]);
          return (
            <g key={`frame-${n.id}`}>
              <polygon points={poly(pts)} fill="none" stroke="#94A3B8" strokeWidth={1} strokeDasharray="3 4" opacity={0.55} />
              {empty && k > 1.2 && (
                <text x={cx} y={cy} textAnchor="middle" fontSize={12} fill="#64748B" style={{ fontFamily: "-apple-system, system-ui, sans-serif" }}>
                  Drop an icon or link a BioSuite panel
                </text>
              )}
            </g>
          );
        })}
        {dropPanel && (() => {
          const pts = worldOutline(doc, dropPanel, pm);
          return pts ? <polygon points={poly(pts)} fill="rgba(52,211,153,0.10)" stroke="var(--accent)" strokeWidth={2} strokeDasharray="6 4" /> : null;
        })()}
        {hover && !selection.includes(hover) && tool === "select" && (() => {
          const pts = worldOutline(doc, hover, pm);
          return pts ? <polygon points={poly(pts)} fill="none" stroke="var(--live-ink)" strokeWidth={1} opacity={0.7} /> : null;
        })()}
        {selOutlines.map(({ id, pts }) => (
          <g key={id}>
            <polygon points={poly(pts!)} fill="none" stroke="#FFFFFF" strokeWidth={3} opacity={0.9} />
            <polygon points={poly(pts!)} fill="none" stroke="#10B981" strokeWidth={1.25} />
          </g>
        ))}
        {guides.map((g, i) =>
          g.axis === "x" ? (
            <g key={i}>
              <line x1={toScreen([g.at, g.from])[0]} y1={toScreen([g.at, g.from])[1]} x2={toScreen([g.at, g.to])[0]} y2={toScreen([g.at, g.to])[1]} stroke="#0B1220" strokeWidth={3} />
              <line x1={toScreen([g.at, g.from])[0]} y1={toScreen([g.at, g.from])[1]} x2={toScreen([g.at, g.to])[0]} y2={toScreen([g.at, g.to])[1]} stroke="#22D3EE" strokeWidth={1} />
            </g>
          ) : (
            <g key={i}>
              <line x1={toScreen([g.from, g.at])[0]} y1={toScreen([g.from, g.at])[1]} x2={toScreen([g.to, g.at])[0]} y2={toScreen([g.to, g.at])[1]} stroke="#0B1220" strokeWidth={3} />
              <line x1={toScreen([g.from, g.at])[0]} y1={toScreen([g.from, g.at])[1]} x2={toScreen([g.to, g.at])[0]} y2={toScreen([g.to, g.at])[1]} stroke="#22D3EE" strokeWidth={1} />
            </g>
          ),
        )}
        {portNodes.flatMap((id) =>
          nodePorts(doc, id, pm).map((p) => {
            const [x, y] = toScreen(p.point);
            const mid = p.name === "membrane_mid";
            return <rect key={id + p.name} x={x - 4} y={y - 4} width={8} height={8} rx={mid ? 4 : 1.5} fill={mid ? "#F59E0B" : "#22D3EE"} stroke="#0B1220" strokeWidth={1} />;
          }),
        )}
        {drag?.kind === "connect" && <line x1={toScreen(drag.start)[0]} y1={toScreen(drag.start)[1]} x2={toScreen(drag.now)[0]} y2={toScreen(drag.now)[1]} stroke="#22D3EE" strokeWidth={1.5} strokeDasharray="5 4" />}
        {(drag?.kind === "marquee" || drag?.kind === "draw") && (() => {
          const b = normBox(drag.start, drag.now);
          const [x, y] = toScreen([b.x, b.y]);
          return <rect x={x} y={y} width={b.w * k} height={b.h * k} fill="rgba(103,232,249,0.08)" stroke="#22D3EE" strokeDasharray="4 3" />;
        })()}
        {focusBox && (() => {
          const [x, y] = toScreen([focusBox.x, focusBox.y]);
          return <rect x={x - 6} y={y - 6} width={focusBox.w * k + 12} height={focusBox.h * k + 12} rx={6} fill="none" stroke="#F43F5E" strokeWidth={2} strokeDasharray="6 3" />;
        })()}
      </svg>
      {/* Handles are real DOM targets (pointer-enabled). */}
      {singleBox && resizable && !drag && [0, 1, 2, 3].map((c) => {
        const pt: Point = [c === 0 || c === 3 ? singleBox.x : singleBox.x + singleBox.w, c < 2 ? singleBox.y : singleBox.y + singleBox.h];
        const [x, y] = toScreen(pt);
        return (
          <div
            key={c}
            role="slider"
            aria-label="Resize handle"
            style={{ position: "absolute", left: x - 5, top: y - 5, width: 10, height: 10, background: "#fff", border: "1.5px solid #10B981", borderRadius: 2, cursor: c % 2 === 0 ? "nwse-resize" : "nesw-resize", zIndex: 3 }}
            onPointerDown={(e) => {
              e.stopPropagation();
              (e.target as Element).setPointerCapture(e.pointerId);
              setDrag({ kind: "resize", id: single!.id, start: toWorld(e), box: singleBox, corner: c });
            }}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerUp}
          />
        );
      })}
      {singleBox && rotatable && !drag && (() => {
        const [x, y] = toScreen([singleBox.x + singleBox.w / 2, singleBox.y]);
        return (
          <div
            role="slider"
            aria-label="Rotate handle"
            style={{ position: "absolute", left: x - 6, top: y - 30, width: 12, height: 12, borderRadius: 99, background: "#10B981", border: "2px solid #fff", cursor: "grab", zIndex: 3 }}
            onPointerDown={(e) => {
              e.stopPropagation();
              (e.target as Element).setPointerCapture(e.pointerId);
              const center: Point = [singleBox.x + singleBox.w / 2, singleBox.y + singleBox.h / 2];
              const p = toWorld(e);
              setDrag({ kind: "rotate", id: single!.id, center, startAngle: (Math.atan2(p[1] - center[1], p[0] - center[0]) * 180) / Math.PI, startDeg: (single as { rotationDeg: number }).rotationDeg });
            }}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerUp}
          />
        );
      })()}
      {editing?.type === "text" && <TextEditor node={editing} toScreen={toScreen} pxPerMm={k} />}
      {proof !== "off" && <ProofLabel />}
      {!hintSeen[mode] && <div className="mode-hint" role="status"><div style={{ display: "flex", gap: 8, alignItems: "flex-start" }}><span className="grow">{HINTS[mode]}</span><button className="btn sm" onClick={() => setHintSeen({ ...hintSeen, [mode]: true })}>Skip</button></div></div>}
      <div className="zoom-ctl" onPointerDown={(e) => e.stopPropagation()}>
        <button className="btn sm" aria-pressed={showGrid} onClick={() => studio.set({ showGrid: !showGrid })} title="Toggle millimeter grid">Grid</button>
        <button className="btn sm" onClick={() => viewport.zoomAt(0.8, cssW / 2, cssH / 2)} aria-label="Zoom out">−</button>
        <button className="btn sm" onClick={() => viewport.fit(doc.artboard.widthMm, doc.artboard.heightMm)} title="Fit (Mod+0)">Fit</button>
        <button className="btn sm" onClick={() => viewport.actual(doc.artboard.widthMm, doc.artboard.heightMm)} title="Print size (Mod+1)">100%</button>
        <button className="btn sm" onClick={() => viewport.zoomAt(1.25, cssW / 2, cssH / 2)} aria-label="Zoom in">+</button>
      </div>
    </div>
  );
}

function ProofLabel() {
  const proof = useStudio((s) => s.proof);
  const names: Record<string, string> = { protanopia: "Protanopia", deuteranopia: "Deuteranopia", tritanopia: "Tritanopia", grayscale: "Grayscale", cmyk: "CMYK Soft-Proof · estimate" };
  return (
    <div className="proof-label" onPointerDown={(e) => e.stopPropagation()}>
      <b>Proof: {names[proof]}</b>
      {proof === "cmyk" && <span className="hint">High RGB chroma. No printer profile applied.</span>}
      <button className="btn sm outline" onPointerDown={() => studio.set({ showOriginal: true })} onPointerUp={() => studio.set({ showOriginal: false })} onPointerLeave={() => studio.set({ showOriginal: false })}>Show original</button>
      <button className="btn sm" onClick={() => studio.set({ proof: "off" })}>Exit proof</button>
    </div>
  );
}

function normBox(a: Point, b: Point): Box {
  return { x: Math.min(a[0], b[0]), y: Math.min(a[1], b[1]), w: Math.abs(a[0] - b[0]), h: Math.abs(a[1] - b[1]) };
}
function hitsParent(d: typeof docStore.doc, parent: Id, b: Box) {
  const pb = worldBounds(d, parent);
  return !!pb && pb.x >= b.x && pb.y >= b.y && pb.x + pb.w <= b.x + b.w && pb.y + pb.h <= b.y + b.h;
}
function resized(n: SceneNode, w: number, h: number, box: Box): SceneNode {
  const sx = w / (box.w || 1), sy = h / (box.h || 1);
  switch (n.type) {
    case "icon":
      return { ...n, widthMm: mm3(Math.max(1, n.widthMm * Math.max(sx, sy))) };
    case "microplate":
      return { ...n, widthMm: mm3(Math.max(5, n.widthMm * sx)) };
    case "shape":
    case "labware":
      return { ...n, widthMm: mm3(Math.max(0.5, n.widthMm * sx)), heightMm: mm3(Math.max(0.5, n.heightMm * sy)) };
    case "linked_panel": {
      const s = Math.max(sx, sy); // never stretch scientific pixels
      return { ...n, widthMm: mm3(n.widthMm * s), heightMm: mm3(n.heightMm * s) };
    }
    case "group":
      return n.panel ? { ...n, panel: { ...n.panel, frame: { ...n.panel.frame, w: mm3(Math.max(5, n.panel.frame.w * sx)), h: mm3(Math.max(5, n.panel.frame.h * sy)) } } } : n;
    default:
      return n;
  }
}
export function isTyping(e: KeyboardEvent): boolean {
  const t = e.target as HTMLElement | null;
  return !!t && (t.isContentEditable || t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT");
}
