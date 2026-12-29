// V2 Clean Unobstructed Artboard Well Stage (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §1–§4).
// CanvasToolDock & floating SelectionBar are retired: ONLY selection handles, active snap guides,
// ports, and empty-panel drop target frames appear on top of the paper.
import { useEffect, useMemo, useRef, useState } from "react";
import { assets } from "../bridge/assets";
import { engine, wasmRuntime } from "../bridge/engine";
import { osiPlatform } from "../bridge/osiHost";
import { creditFor, iconById } from "../catalog/catalog";
import { highChromaMask, proofPixels } from "../color/color";
import { recolorSpec } from "../color/recolor";
import { compileMotionPlan, evaluateMotion } from "../motion/evaluator";
import { playbackStore } from "../motion/playbackStore";
import { MOTION_PRESETS, type CompiledMotionPlan } from "../motion/types";
import { BASE_PX_PER_MM, CanvasRenderer, canvasMeasurer } from "../render/CanvasRenderer";
import { buildDisplayList } from "../render/displayList";
import { mm3, roundAway } from "../scene/canonical";
import { insertEdits, makeConnector, makeDna, makeMembrane, makePanel, makeText } from "../scene/factory";
import { hasPose, localBox, nodePorts, paintOrder, parentMap, parentWorld, setTextMeasurer, union, worldBounds } from "../scene/geometry";
import type { PathLikeNode } from "../scene/compoundOps";
import { JOURNAL_SPECS } from "../scene/registry";
import type { Box, Edit, Id, Point, SceneNode, VectorPathNode } from "../scene/types";
import { fitSmoothCubicPath, nearestPointOnCubic, splitCubicAt } from "../scene/vectorMath";
import {
  addArtboardGuide,
  applyKnifeCut,
  applyScissorsCut,
  applyShapeBuilderMerge,
  applyShapeBuilderPunch,
  breakApartSelectionAction,
  commit,
  commitVectorPath,
  copyForIllustratorAction,
  deleteSelection,
  duplicateSelection,
  enterIsolationMode,
  exitIsolationMode,
  importExternalSvg,
  isNodeEditableInScope,
  mediaFor,
  openFilePayload,
  pasteIllustratorSvg,
  placeIcon,
  removeArtboardGuide,
  setActiveArtboard,
  setKeyObject,
  updateArtboardGuide,
  updateNode,
} from "../state/actions";
import { commitProposalBranch } from "../state/ghostDiff";
import { computeAllArtboards } from "../state/proActions";
import { docStore, studio, toast, useDoc, useStudio, type Tool } from "../state/studio";
import { useViewport, viewport } from "../state/viewport";
import { hitTest, movedNode, nearestPort, panelAt, toLocal, worldOutline } from "./interaction";
import {
  AltDistancesOverlay,
  IsolationModeBanner,
  KeyObjectOutlineOverlay,
  ProVectorToolOverlay,
  SmartGuidesOverlay,
} from "./Overlays";
import { RulersOverlay, RULER_SIZE_PX } from "./RulersOverlay";
import { GhostDiffOverlay, GhostDiffSvgLayer, useProposalBranch } from "./GhostDiffOverlay";
import { createProteinNodeFromText, ProteinTrackballOverlay } from "./ProteinTrackballOverlay";
import { SpatialPromptOverlay, SpatialPromptSvgLayer, spatialScopeStore, useSpatialScope } from "./SpatialPromptOverlay";
import { computeSmartSnap, measureAltHoverDistances } from "./smartGuides";
import { TextEditor } from "./TextEditor";
import {
  applyStylePatch,
  nodeLocalToWorld,
  VectorToolEngine,
  type FreeTransformTarget,
  type SampleableNode,
  type ScissorsCutTarget,
  type VectorPathNodeSpec,
  type VectorToolAction,
  type VectorToolId,
} from "./VectorToolEngine";

function toVectorToolId(tool: Tool): VectorToolId | null {
  switch (tool) {
    case "direct-select":
      return "direct_select";
    case "pen":
      return "pen";
    case "pencil":
      return "pencil";
    case "eyedropper":
      return "eyedropper";
    case "polygon":
      return "shape_polygon";
    case "star":
      return "shape_star";
    case "bracket":
      return "shape_bracket";
    case "callout":
      return "shape_callout";
    case "scissors":
      return "scissors";
    case "knife":
      return "knife";
    case "shape-builder":
      return "shape_builder";
    case "free-transform":
      return "free_transform";
    default:
      return null;
  }
}

type Drag =
  | { kind: "move"; start: Point; ids: Id[]; moved: boolean; clickedHit?: Id; wasAlreadyMultiSelected?: boolean }
  | { kind: "pan"; last: [number, number] }
  | { kind: "marquee"; start: Point; now: Point; additive: boolean }
  | { kind: "lasso"; start: Point; now: Point; points: Point[] }
  | { kind: "resize"; id: Id; start: Point; box: Box; corner: number }
  | { kind: "rotate"; id: Id; center: Point; startAngle: number; startDeg: number }
  | { kind: "connect"; from: Id; fromPort: Id; start: Point; now: Point }
  | { kind: "draw"; tool: "membrane" | "dna" | "frame"; start: Point; now: Point; points: Point[]; isPen: boolean };

function buildCurvedSpineFromPoints(
  points: Point[],
  originLocal: Point,
  worldToLocalOffset: Point,
): import("../scene/types").Spine | null {
  if (points.length < 4) return null;
  const first = points[0];
  const last = points[points.length - 1];
  const dx = last[0] - first[0];
  const dy = last[1] - first[1];
  const chordLen = Math.hypot(dx, dy);
  if (chordLen < 4) return null;
  let maxDev = 0;
  for (let i = 1; i < points.length - 1; i++) {
    const px = points[i][0] - first[0];
    const py = points[i][1] - first[1];
    const dev = Math.abs(px * dy - py * dx) / chordLen;
    if (dev > maxDev) maxDev = dev;
  }
  if (maxDev < 2.0) return null;

  const anchors = fitSmoothCubicPath(points, { epsilonMm: 0.65 });
  if (anchors.length < 2) return null;

  const rel = (wx: number, wy: number): Point => [
    mm3(wx - worldToLocalOffset[0] - originLocal[0]),
    mm3(wy - worldToLocalOffset[1] - originLocal[1]),
  ];
  const start = rel(anchors[0].x, anchors[0].y);
  const segments: import("../scene/types").Spine["segments"] = [];
  for (let i = 0; i < anchors.length - 1; i++) {
    const a = anchors[i];
    const b = anchors[i + 1];
    segments.push({
      c1: rel(a.outX ?? a.x, a.outY ?? a.y),
      c2: rel(b.inX ?? b.x, b.inY ?? b.y),
      end: rel(b.x, b.y),
    });
  }
  return { start, segments, closed: false };
}

export function Stage({ floatingLibraryInset = 0 }: { floatingLibraryInset?: number }) {
  const host = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const proofRef = useRef<HTMLCanvasElement>(null);
  const rendererRef = useRef<CanvasRenderer | null>(null);
  const paintingMotionRef = useRef(false);
  const snapState = useDoc();
  const doc = snapState.doc;
  const tool = useStudio((s) => s.tool);
  const selection = useStudio((s) => s.selection);
  const showGrid = useStudio((s) => s.showGrid);
  const showRulers = useStudio((s) => s.showRulers);
  const snapEnabled = useStudio((s) => s.snapEnabled);
  const proof = useStudio((s) => s.proof);
  const cmykSoftProof = useStudio((s) => s.cmykSoftProof);
  const showOriginal = useStudio((s) => s.showOriginal);
  const keyObjectId = useStudio((s) => s.keyObjectId);
  const isolatedGroupId = useStudio((s) => s.isolatedGroupId);
  const activeArtboardId = useStudio((s) => s.activeArtboardId);
  const activeSmartGuides = useStudio((s) => s.activeSmartGuides);
  const activeEqualSpacingGuides = useStudio((s) => s.activeEqualSpacingGuides);
  const altDistances = useStudio((s) => s.altDistances);
  const editingText = useStudio((s) => s.editingText);
  const focusBox = useStudio((s) => s.focusBox);
  const motionDockOpen = useStudio((s) => s.motionDockOpen);
  const motionShowFramingGuide = useStudio((s) => s.motionShowFramingGuide);
  const proposalBranchState = useProposalBranch();
  const spatialScopeState = useSpatialScope();
  const camera = useViewport((v) => v.camera);
  const cssW = useViewport((v) => v.cssW);
  const cssH = useViewport((v) => v.cssH);
  const pointerMm = useViewport((v) => v.pointerMm);
  const [drag, setDrag] = useState<Drag | null>(null);
  const dragRef = useRef<Drag | null>(null);
  dragRef.current = drag;
  const [hover, setHover] = useState<Id | null>(null);
  const [space, setSpace] = useState(false);
  const [dropPanel, setDropPanel] = useState<Id | null>(null);
  const [frameTick, setFrameTick] = useState(0);
  const [, setVectorTick] = useState(0);
  const [penHoverPt, setPenHoverPt] = useState<Point | null>(null);
  const [touchMenu, setTouchMenu] = useState<{ x: number; y: number } | null>(null);
  const activeTouchesRef = useRef<Map<number, { x: number; y: number }>>(new Map());
  const pinchStateRef = useRef<{ dist: number; cx: number; cy: number } | null>(null);
  const pinchSettleTimerRef = useRef<number>(0);
  const activePenIdRef = useRef<number | null>(null);
  const longPressTimerRef = useRef<number>(0);
  const longPressOriginRef = useRef<{ x: number; y: number; pointerId: number } | null>(null);
  const lastGuideSnapKeyRef = useRef<string>("");

  const cancelLongPress = () => {
    if (longPressTimerRef.current) {
      window.clearTimeout(longPressTimerRef.current);
      longPressTimerRef.current = 0;
    }
    longPressOriginRef.current = null;
  };

  useEffect(() => () => {
    cancelLongPress();
    if (pinchSettleTimerRef.current) window.clearTimeout(pinchSettleTimerRef.current);
  }, []);
  const vectorEngineRef = useRef<VectorToolEngine | null>(null);
  if (!vectorEngineRef.current) {
    vectorEngineRef.current = new VectorToolEngine({
      defaultStroke: "#233044",
      defaultFill: null,
      defaultStrokePt: 1.0,
      math: {
        simplifyAndFitBezier: (pts, smoothing) => fitSmoothCubicPath(pts, { epsilonMm: 0.15 + smoothing * 0.85 }),
        splitCubicAt,
        nearestPointOnCubic,
      },
    });
  }
  const vectorToolId = toVectorToolId(tool);
  const [motionCam, setMotionCam] = useState<{ cx: number; cy: number; zoom: number } | null>(null);
  const [motionPlaying, setMotionPlaying] = useState(false);
  const [creditSlateVisible, setCreditSlateVisible] = useState(false);
  const motionCamRef = useRef<{ cx: number; cy: number; zoom: number } | null>(null);
  const creditSlateVisibleRef = useRef(false);
  const hasMotionContent = Boolean(doc.motion && (doc.motion.beats.length > 0 || doc.motion.tracks.length > 0));
  const hasActiveMotion = motionDockOpen && hasMotionContent;
  const effectiveCam = motionDockOpen && hasMotionContent && motionShowFramingGuide && motionCam ? motionCam : camera;
  const k = BASE_PX_PER_MM * effectiveCam.zoom;

  // Clean unobstructed well insets (zero bottom dock occlusion; only proof pill, rulers, or floating library drawer).
  useEffect(() => {
    const rulerInset = showRulers && !hasActiveMotion ? RULER_SIZE_PX : 0;
    viewport.setInsets(
      {
        left: floatingLibraryInset + rulerInset,
        right: 0,
        top: (proof !== "off" ? 42 : 0) + rulerInset,
        bottom: 0,
      },
      { widthMm: doc.artboard.widthMm, heightMm: doc.artboard.heightMm },
    );
  }, [floatingLibraryInset, proof, showRulers, hasActiveMotion, doc.artboard.widthMm, doc.artboard.heightMm]);

  // Keep VectorToolEngine synchronized with studio tool & active vector_path target
  useEffect(() => {
    const ve = vectorEngineRef.current;
    if (!ve) return;
    if (vectorToolId) {
      ve.setTool(vectorToolId);
    } else {
      ve.resetTransient();
    }
    const selNode = selection.length === 1 ? doc.nodes[selection[0]] : undefined;
    if (
      vectorToolId === "direct_select" &&
      selNode?.type === "vector_path" &&
      isNodeEditableInScope(doc, selNode.id, isolatedGroupId)
    ) {
      ve.setDirectSelectTarget(selNode as unknown as VectorPathNodeSpec);
    } else if (vectorToolId !== "direct_select" || !selNode || !isNodeEditableInScope(doc, selNode.id, isolatedGroupId)) {
      ve.setDirectSelectTarget(null);
    }
    setVectorTick((t) => (t + 1) % 1e9);
  }, [vectorToolId, selection, doc, isolatedGroupId]);

  // --- renderer lifecycle ---
  useEffect(() => {
    const r = new CanvasRenderer(canvasRef.current!);
    rendererRef.current = r;
    setTextMeasurer(canvasMeasurer());
    r.onFrame = () => {
      if (studio.get().proof !== "off" && !playbackStore.getState().playing) {
        setFrameTick((t) => (t + 1) % 1e9);
      }
      if (!paintingMotionRef.current && studio.get().motionDockOpen && docStore.view.motion) {
        paintMotionAt.current(playbackStore.getState().tSec);
      }
    };
    let mounted = false;
    const ro = new ResizeObserver(() => {
      const el = host.current;
      if (!el) return;
      const w = el.clientWidth;
      const h = el.clientHeight;
      if (w <= 0 || h <= 0) return;
      r.resize(w, h, window.devicePixelRatio || 1);
      viewport.set({ cssW: w, cssH: h });
      if (!mounted || viewport.get().fitMode) {
        mounted = true;
        viewport.fit(docStore.doc.artboard.widthMm, docStore.doc.artboard.heightMm);
      }
    });
    ro.observe(host.current!);
    (window as unknown as { __figsmith: unknown }).__figsmith = {
      renderer: r,
      cache: () => r.cache.stats(),
      doc: () => docStore.doc,
      rev: () => docStore.rev,
      sel: () => studio.get().selection,
      studio,
      docStore,
      playback: playbackStore,
      wasm: wasmRuntime,
    };
    return () => {
      ro.disconnect();
      r.dispose();
      rendererRef.current = null;
    };
  }, []);

  const [assetTick, setAssetTick] = useState(0);
  useEffect(() => {
    const off = assets.subscribe(() => setAssetTick((t) => t + 1));
    return () => void off();
  }, []);
  const renderStyle = useStudio((s) => s.renderStyle);

  const activeMotionPreset = doc.motion?.preset ?? "tweet-16x9";
  const motionPresetSpec = MOTION_PRESETS[activeMotionPreset];

  const compiledMotionPlan = useMemo<CompiledMotionPlan | null>(() => {
    if (!hasActiveMotion) return null;
    return compileMotionPlan(doc);
  }, [hasActiveMotion, doc]);

  const framingRect = useMemo(() => {
    if (!motionDockOpen || !motionShowFramingGuide || cssW <= 0 || cssH <= 0) return null;
    const aspect = motionPresetSpec.widthPx / motionPresetSpec.heightPx;
    const pad = 14;
    const availW = Math.max(80, cssW - pad * 2);
    const availH = Math.max(80, cssH - pad * 2);
    let w: number;
    let h: number;
    if (availW / availH > aspect) {
      h = availH;
      w = h * aspect;
    } else {
      w = availW;
      h = w / aspect;
    }
    const x = (cssW - w) / 2;
    const y = (cssH - h) / 2;
    const [mT, mR, mB, mL] = motionPresetSpec.safeMarginsPx;
    const sx = w / motionPresetSpec.widthPx;
    const sy = h / motionPresetSpec.heightPx;
    const aspectLabel =
      Math.abs(aspect - 16 / 9) < 0.02
        ? "16:9"
        : Math.abs(aspect - 1) < 0.02
          ? "1:1"
          : Math.abs(aspect - 9 / 16) < 0.02
            ? "9:16"
            : `${motionPresetSpec.widthPx}:${motionPresetSpec.heightPx}`;
    return {
      x,
      y,
      w,
      h,
      safeX: x + mL * sx,
      safeY: y + mT * sy,
      safeW: Math.max(0, w - (mL + mR) * sx),
      safeH: Math.max(0, h - (mT + mB) * sy),
      aspectLabel,
    };
  }, [motionDockOpen, motionShowFramingGuide, cssW, cssH, motionPresetSpec]);

  const planRef = useRef<CompiledMotionPlan | null>(compiledMotionPlan);
  planRef.current = compiledMotionPlan;
  const framingRectRef = useRef(framingRect);
  framingRectRef.current = framingRect;

  const paintMotionAt = useRef<(tSec: number) => void>(() => {});
  paintMotionAt.current = (tSec: number) => {
    const r = rendererRef.current;
    const d = docStore.view;
    if (!r || !d.motion) return;
    const spec = MOTION_PRESETS[d.motion.preset];
    const frame = evaluateMotion(d, tSec, {
      plan: planRef.current ?? undefined,
      aspectOverride: spec.widthPx / spec.heightPx,
    });
    const list = buildDisplayList(d, {
      recolor: recolorSpec,
      mediaFor,
      renderStyle: studio.get().renderStyle,
      motion: frame,
    });
    let cam = viewport.get().camera;
    const fr = framingRectRef.current;
    if (fr && fr.w > 16 && fr.h > 16 && frame.camera?.visibleBoxMm) {
      const vb = frame.camera.visibleBoxMm;
      if (vb.w > 0 && vb.h > 0) {
        const kNeed = Math.min(fr.w / vb.w, fr.h / vb.h);
        cam = {
          cx: vb.x + vb.w / 2,
          cy: vb.y + vb.h / 2,
          zoom: kNeed / BASE_PX_PER_MM,
        };
      }
    }
    motionCamRef.current = fr ? cam : null;
    if (!playbackStore.getState().playing) {
      setMotionCam((prev) =>
        fr
          ? prev &&
            Math.abs(prev.cx - cam.cx) < 1e-4 &&
            Math.abs(prev.cy - cam.cy) < 1e-4 &&
            Math.abs(prev.zoom - cam.zoom) < 1e-4
            ? prev
            : cam
          : prev === null
            ? null
            : null,
      );
    }
    const slateNow = Boolean(frame.creditSlate && frame.creditSlate.alpha > 0.05);
    if (slateNow !== creditSlateVisibleRef.current) {
      creditSlateVisibleRef.current = slateNow;
      setCreditSlateVisible(slateNow);
    }
    const vpRect = fr && fr.w > 16 && fr.h > 16 ? { x: fr.x, y: fr.y, w: fr.w, h: fr.h } : null;
    paintingMotionRef.current = true;
    try {
      r.paintImmediate(list, d.artboard, cam, frame, vpRect);
    } finally {
      paintingMotionRef.current = false;
    }
  };

  // Prewarm sprites lazily when MotionDock opens so 60fps playback never flashes
  useEffect(() => {
    const r = rendererRef.current;
    if (!r || !motionDockOpen) return;
    const ctrl = new AbortController();
    const staticList = engine.frame(doc, mediaFor, renderStyle);
    void r.prewarmSprites(staticList, Math.max(r.pxPerMm, BASE_PX_PER_MM), ctrl.signal).then(() => {
      if (!ctrl.signal.aborted && studio.get().motionDockOpen && docStore.view.motion) {
        paintMotionAt.current(playbackStore.getState().tSec);
      }
    });
    return () => {
      ctrl.abort();
    };
  }, [motionDockOpen, doc.documentId, renderStyle]);

  // Materialize live accepted GhostDiff After document for true dual-canvas curtain rendering (R15-FATAL-7)
  const ghostAfterDoc = useMemo(() => {
    const br = proposalBranchState.branch;
    if (!br) return null;
    try {
      return commitProposalBranch(br, { resolveCredit: creditFor }).doc;
    } catch {
      return br.proposedDoc;
    }
  }, [proposalBranchState.branch]);

  // Static vs paused motion frame rendering (strict 0 Hz idle!)
  useEffect(() => {
    const r = rendererRef.current;
    if (!r) return;
    if (hasActiveMotion) {
      r.setGhostDiffScene(null);
      paintMotionAt.current(playbackStore.getState().tSec);
    } else {
      motionCamRef.current = null;
      setMotionCam(null);
      if (creditSlateVisibleRef.current) {
        creditSlateVisibleRef.current = false;
        setCreditSlateVisible(false);
      }
      r.setAnimating(false);
      const activeBranch = proposalBranchState.branch;
      if (activeBranch && ghostAfterDoc) {
        r.setScene(
          engine.frame(activeBranch.baseDoc, mediaFor, renderStyle),
          activeBranch.baseDoc.artboard,
          activeBranch.baseDoc.artboards,
        );
        r.setGhostDiffScene({
          list: engine.frame(ghostAfterDoc, mediaFor, renderStyle),
          artboard: ghostAfterDoc.artboard,
          extraArtboards: ghostAfterDoc.artboards,
          splitPct: proposalBranchState.curtainPct,
          showCurtain: proposalBranchState.showCurtain,
        });
      } else {
        r.setGhostDiffScene(null);
        r.setScene(engine.frame(doc, mediaFor, renderStyle), doc.artboard, doc.artboards);
      }
    }
  }, [
    doc,
    assetTick,
    renderStyle,
    hasActiveMotion,
    compiledMotionPlan,
    framingRect,
    proposalBranchState.branch,
    proposalBranchState.curtainPct,
    proposalBranchState.showCurtain,
    ghostAfterDoc,
  ]);

  useEffect(() => {
    const r = rendererRef.current;
    if (!r) return;
    if (hasActiveMotion) {
      if (!framingRectRef.current) {
        paintMotionAt.current(playbackStore.getState().tSec);
      }
    } else {
      r.setCamera(camera, viewport.get().interacting);
    }
  }, [camera, hasActiveMotion]);

  // 60 Hz direct playback subscription (only active while MotionDock is open with non-empty doc.motion!)
  useEffect(() => {
    if (!hasActiveMotion) {
      playbackStore.pause();
      setMotionPlaying(false);
      return;
    }
    let wasPlaying = playbackStore.getState().playing;
    setMotionPlaying(wasPlaying);
    if (wasPlaying) rendererRef.current?.setAnimating(true);

    const unsubFrame = playbackStore.subscribeFrame((tSec) => {
      paintMotionAt.current(tSec);
    });
    const unsubUi = playbackStore.subscribeUi(() => {
      const nowPlaying = playbackStore.getState().playing;
      if (nowPlaying && !wasPlaying) {
        wasPlaying = true;
        setMotionPlaying(true);
        rendererRef.current?.setAnimating(true);
      } else if (!nowPlaying && wasPlaying) {
        wasPlaying = false;
        setMotionPlaying(false);
        rendererRef.current?.setAnimating(false);
        paintMotionAt.current(playbackStore.getState().tSec);
      }
    });
    return () => {
      unsubFrame();
      unsubUi();
      playbackStore.pause();
      setMotionPlaying(false);
      rendererRef.current?.setAnimating(false);
    };
  }, [hasActiveMotion]);

  const themeKey = doc.theme.paletteId + doc.documentId;
  useEffect(() => {
    rendererRef.current?.cache.invalidate();
    rendererRef.current?.invalidate();
  }, [themeKey]);
  useEffect(() => {
    if (viewport.get().fitMode) viewport.fit(doc.artboard.widthMm, doc.artboard.heightMm);
  }, [doc.artboard.widthMm, doc.artboard.heightMm, doc.documentId]);

  // --- Proof composite (paper bounds only; excluded from file/undo/export) ---
  useEffect(() => {
    const pc = proofRef.current;
    const r = rendererRef.current;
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

  // --- Wheel & pinch gestures (non-passive) ---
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
      if (gesture) return;
      const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? el.clientHeight : 1;
      markInteracting();
      if (e.ctrlKey) {
        const [sx, sy] = local(e);
        viewport.zoomAt(Math.exp(-0.01 * e.deltaY * unit), sx, sy);
      } else {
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

  // Clear Space hold-to-pan if MotionDock opens
  useEffect(() => {
    if (motionDockOpen) setSpace(false);
  }, [motionDockOpen]);

  // Space-pan + SVG clipboard paste (Space guarded when MotionDock is open so Space plays/pauses!)
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      const st = studio.get();
      if (
        isTyping(e) ||
        st.paletteOpen ||
        st.editingText ||
        st.libraryOpen ||
        st.plateBuilderOpen ||
        st.reviewerOpen ||
        st.biosuiteOpen ||
        st.updateDialogOpen ||
        st.motionExportOpen ||
        st.guidebookOpen ||
        st.exportHubOpen ||
        st.shortcutsOpen ||
        document.querySelector('[data-modal-open], [data-picker-open="true"]')
      ) {
        return;
      }
      if (e.key === "Escape" && (dragRef.current !== null || spatialScopeStore.get().lassoDrawMode)) {
        e.preventDefault();
        e.stopPropagation();
        setDrag(null);
        docStore.preview(null);
        if (spatialScopeStore.get().lassoDrawMode) {
          spatialScopeStore.setLassoDrawMode(false);
        }
        if (st.activeSmartGuides.length > 0 || st.activeEqualSpacingGuides.length > 0) {
          studio.set({ activeSmartGuides: [], activeEqualSpacingGuides: [] });
        }
        return;
      }
      const vt = toVectorToolId(st.tool);
      const ve = vectorEngineRef.current;
      if (vt && ve && ["Enter", "Escape", "Backspace", "Delete", "ArrowUp", "ArrowDown"].includes(e.key)) {
        const curK = BASE_PX_PER_MM * viewport.get().camera.zoom;
        const action = ve.onKeyDown(
          e.key,
          { shift: e.shiftKey, alt: e.altKey, meta: e.metaKey, ctrl: e.ctrlKey },
          { hitToleranceMm: 5 / curK },
        );
        if (action.kind !== "none") {
          e.preventDefault();
          e.stopPropagation();
          applyVectorActionRef.current(action);
          setVectorTick((t) => (t + 1) % 1e9);
          return;
        }
      }
      if (st.motionDockOpen) return;
      if (e.code === "Space") {
        const target = e.target as HTMLElement | null;
        if (
          target &&
          target.closest('button, a, summary, [role="button"], [role="tab"], [role="switch"], [role="menuitem"]')
        ) {
          return;
        }
        setSpace(true);
        e.preventDefault();
      }
    };
    const up = (e: KeyboardEvent) => {
      if (e.code === "Space") setSpace(false);
      if (e.key === "Alt" && studio.get().altDistances.length > 0) {
        studio.set({ altDistances: [] });
      }
    };
    const onPaste = (e: ClipboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.isContentEditable || target.tagName === "INPUT" || target.tagName === "TEXTAREA" || target.tagName === "SELECT")) return;
      const dt = e.clipboardData;
      if (!dt) return;
      const svgFile = [...dt.files].find((f) => f.type === "image/svg+xml" || /\.svg$/i.test(f.name));
      if (svgFile) {
        e.preventDefault();
        void svgFile.text().then((txt) => pasteIllustratorSvg(txt));
        return;
      }
      const svgMarkup = dt.getData("image/svg+xml");
      if (svgMarkup && /<svg\b/i.test(svgMarkup)) {
        e.preventDefault();
        void pasteIllustratorSvg(svgMarkup);
        return;
      }
      const plain = dt.getData("text/plain");
      if (plain && /<svg\b/i.test(plain) && /<\/svg\s*>/i.test(plain)) {
        e.preventDefault();
        void pasteIllustratorSvg(plain);
      }
    };
    window.addEventListener("keydown", down, true);
    window.addEventListener("keyup", up);
    window.addEventListener("paste", onPaste);
    return () => {
      window.removeEventListener("keydown", down, true);
      window.removeEventListener("keyup", up);
      window.removeEventListener("paste", onPaste);
    };
  }, []);

  const toWorld = (e: { clientX: number; clientY: number }): Point => {
    const r = host.current!.getBoundingClientRect();
    const st = studio.get();
    const c =
      st.motionDockOpen && docStore.view.motion && st.motionShowFramingGuide && motionCamRef.current
        ? motionCamRef.current
        : viewport.get().camera;
    const kk = BASE_PX_PER_MM * c.zoom;
    return [(e.clientX - r.left - cssW / 2) / kk + c.cx, (e.clientY - r.top - cssH / 2) / kk + c.cy];
  };
  const toScreen = (p: Point): [number, number] => [
    (p[0] - effectiveCam.cx) * k + cssW / 2,
    (p[1] - effectiveCam.cy) * k + cssH / 2,
  ];

  const applyVectorActionRef = useRef<(action: VectorToolAction) => void>(() => {});
  applyVectorActionRef.current = (action: VectorToolAction) => {
    const d = docStore.doc;
    if (action.kind === "commit_path") {
      const parent = panelAt(d, action.node.originMm);
      const localOrigin = toLocal(d, parent, action.node.originMm);
      commitVectorPath({ ...action.node, originMm: localOrigin }, parent);
      return;
    }
    if (action.kind === "update_path") {
      const existing = d.nodes[action.node.id];
      if (!existing || existing.type !== "vector_path" || !isNodeEditableInScope(d, action.node.id, studio.get().isolatedGroupId)) return;
      const updated: VectorPathNode = {
        ...existing,
        anchors: action.node.anchors.map((a) => ({
          x: mm3(a.x),
          y: mm3(a.y),
          ...(a.inX !== undefined && a.inY !== undefined ? { inX: mm3(a.inX), inY: mm3(a.inY) } : {}),
          ...(a.outX !== undefined && a.outY !== undefined ? { outX: mm3(a.outX), outY: mm3(a.outY) } : {}),
          ...(a.smooth !== undefined ? { smooth: a.smooth } : {}),
        })),
        closed: action.node.closed,
      };
      if (!action.commit) {
        docStore.preview([{ op: "put", node: updated }]);
      } else {
        docStore.preview(null);
        updateNode(updated, "Edit vector path");
      }
      return;
    }
    if (action.kind === "eyedropper_sample") {
      const sel = studio.get().selection;
      if (sel.length > 0) {
        const edits: Edit[] = [];
        for (const id of sel) {
          const target = d.nodes[id];
          if (!target || target.locked || target.id === action.patch.sourceNodeId) continue;
          const patched = applyStylePatch(target as unknown as SampleableNode, action.patch) as unknown as SceneNode;
          edits.push({ op: "put", node: patched });
        }
        if (edits.length > 0 && commit(edits, "Apply sampled style")) {
          toast(`Applied sampled style from ${action.patch.sourceNodeId}.`);
          return;
        }
      }
      const color = action.patch.fill ?? action.patch.stroke ?? action.patch.textColor ?? "style";
      toast(`Sampled ${color} from ${action.patch.sourceNodeId}. Select an object first to apply styles.`);
      return;
    }
    if (action.kind === "scissors_cut") {
      applyScissorsCut(action.nodeId, action.pointMm);
      return;
    }
    if (action.kind === "knife_cut") {
      applyKnifeCut(action.polylineMm);
      return;
    }
    if (action.kind === "shape_builder_merge") {
      applyShapeBuilderMerge(action.polylineMm);
      return;
    }
    if (action.kind === "shape_builder_punch") {
      applyShapeBuilderPunch(action.pointMm);
      return;
    }
    if (action.kind === "free_transform") {
      const existing = d.nodes[action.nodeId];
      if (!existing || !hasPose(existing) || !isNodeEditableInScope(d, action.nodeId, studio.get().isolatedGroupId)) return;
      const updated = {
        ...existing,
        originMm: action.patch.originMm,
        rotationDeg: action.patch.rotationDeg,
        scaleX: action.patch.scaleX,
        scaleY: action.patch.scaleY,
        ...(action.patch.skewXDeg !== undefined ? { skewXDeg: action.patch.skewXDeg } : {}),
        ...(action.patch.skewYDeg !== undefined ? { skewYDeg: action.patch.skewYDeg } : {}),
      } as SceneNode;
      if (!action.commit) {
        docStore.preview([{ op: "put", node: updated }]);
      } else {
        docStore.preview(null);
        updateNode(updated, "Free transform");
      }
      return;
    }
    if (action.kind === "cancel") {
      docStore.preview(null);
    }
  };

  const buildTransformTarget = (d: typeof docStore.doc, pmLocal?: ReturnType<typeof parentMap>): FreeTransformTarget | null => {
    const sel = studio.get().selection;
    if (sel.length !== 1) return null;
    const pmUse = pmLocal ?? parentMap(d);
    const n = d.nodes[sel[0]];
    if (!n || !hasPose(n) || !isNodeEditableInScope(d, n.id, studio.get().isolatedGroupId, pmUse)) return null;
    return {
      id: n.id,
      locked: n.locked,
      originMm: n.originMm,
      rotationDeg: n.rotationDeg,
      scale: n.scale,
      scaleX: n.scaleX,
      scaleY: n.scaleY,
      skewXDeg: n.skewXDeg,
      skewYDeg: n.skewYDeg,
      flipX: n.flipX,
      flipY: n.flipY,
      localBox: localBox(d, n),
      parentMatrix: parentWorld(d, n.id, pmUse),
    };
  };

  const makeVectorCtx = (d: typeof docStore.doc, worldPt: Point) => {
    const pmLocal = parentMap(d);
    const isoId = studio.get().isolatedGroupId;
    const sel = studio.get().selection;
    const selId = sel.length === 1 ? sel[0] : null;
    const targetNode =
      selId && d.nodes[selId]?.type === "vector_path" && isNodeEditableInScope(d, selId, isoId, pmLocal)
        ? (d.nodes[selId] as unknown as VectorPathNodeSpec)
        : null;
    const hid = hitTest(d, worldPt, 4 / k);
    const hoveredNode = hid ? ((d.nodes[hid] as unknown as SampleableNode) ?? null) : null;
    const cutTargets: ScissorsCutTarget[] = paintOrder(d)
      .filter((id) => isNodeEditableInScope(d, id, isoId, pmLocal))
      .map((id) => d.nodes[id])
      .filter((n): n is PathLikeNode => Boolean(n && (n.type === "vector_path" || n.type === "shape")))
      .map((n) => ({ ...n, parentMatrix: parentWorld(d, n.id, pmLocal) }));
    return {
      hitToleranceMm: 5 / k,
      targetPath: targetNode,
      hoveredNode,
      theme: d.theme,
      cutTargets,
      transformTarget: buildTransformTarget(d, pmLocal),
    };
  };

  const hitTestRespectingIsolation = (d: typeof docStore.doc, p: Point, tolMm: number): Id | null => {
    const isoId = studio.get().isolatedGroupId;
    if (!isoId || !d.nodes[isoId] || d.nodes[isoId].type !== "group") {
      return hitTest(d, p, tolMm);
    }
    const pmLocal = parentMap(d);
    const order = paintOrder(d).reverse();
    for (const id of order) {
      if (!isNodeEditableInScope(d, id, isoId, pmLocal)) continue;
      const n = d.nodes[id];
      if (!n || n.type === "scale_bar") continue;
      const wb = worldBounds(d, id, pmLocal);
      if (wb && p[0] >= wb.x - tolMm && p[0] <= wb.x + wb.w + tolMm && p[1] >= wb.y - tolMm && p[1] <= wb.y + wb.h + tolMm) {
        return id;
      }
    }
    return null;
  };

  const onPointerDown = (e: React.PointerEvent) => {
    // Apple Pencil palm rejection: ignore palm/finger touches while an Apple Pencil stroke is active
    if (e.pointerType === "touch" && activePenIdRef.current !== null) return;
    if (touchMenu) setTouchMenu(null);

    if (e.pointerType === "pen") {
      activePenIdRef.current = e.pointerId;
      setPenHoverPt(null);
      cancelLongPress();
    }

    // Unified 2-finger pinch-zoom & pan on millimeter artboards via Pointer Events
    if (e.pointerType === "touch") {
      activeTouchesRef.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
      (e.target as Element).setPointerCapture?.(e.pointerId);
      if (activeTouchesRef.current.size >= 2) {
        cancelLongPress();
        setDrag(null);
        docStore.preview(null);
        const pts = [...activeTouchesRef.current.values()];
        const a = pts[0];
        const b = pts[1];
        pinchStateRef.current = {
          dist: Math.max(1, Math.hypot(b.x - a.x, b.y - a.y)),
          cx: (a.x + b.x) / 2,
          cy: (a.y + b.y) / 2,
        };
        viewport.set({ interacting: true });
        return;
      }
    }

    if (e.button !== 0 && e.button !== 1) return;
    if (playbackStore.getState().playing) {
      playbackStore.pause();
      return;
    }
    (e.target as Element).setPointerCapture?.(e.pointerId);
    host.current?.focus({ preventScroll: true });
    const p = toWorld(e);
    if (tool === "hand" || space || e.button === 1) return setDrag({ kind: "pan", last: [e.clientX, e.clientY] });
    if (spatialScopeStore.get().lassoDrawMode) {
      return setDrag({ kind: "lasso", start: p, now: p, points: [p] });
    }
    const d = docStore.doc;
    if (vectorToolId && vectorEngineRef.current) {
      const ve = vectorEngineRef.current;
      if (vectorToolId === "direct_select") {
        const pmLocal = parentMap(d);
        const isoId = studio.get().isolatedGroupId;
        const curSel = studio.get().selection;
        const curNode = curSel.length === 1 ? d.nodes[curSel[0]] : undefined;
        const curEditable = Boolean(curNode && curNode.type === "vector_path" && isNodeEditableInScope(d, curNode.id, isoId, pmLocal));
        if (!curEditable) {
          const hid = hitTestRespectingIsolation(d, p, 4 / k);
          if (hid && isNodeEditableInScope(d, hid, isoId, pmLocal)) {
            if (d.nodes[hid]?.type === "vector_path") {
              studio.set({ selection: [hid] });
              ve.setDirectSelectTarget(d.nodes[hid] as unknown as VectorPathNodeSpec);
            } else {
              studio.set({ selection: [hid] });
              return;
            }
          } else {
            return;
          }
        }
      }
      const action = ve.onPointerDown(
        p,
        { shift: e.shiftKey, alt: e.altKey, meta: e.metaKey, ctrl: e.ctrlKey, detail: e.detail },
        makeVectorCtx(d, p),
      );
      applyVectorActionRef.current(action);
      setVectorTick((t) => (t + 1) % 1e9);
      return;
    }
    if (tool === "membrane" || tool === "dna" || tool === "frame") {
      return setDrag({
        kind: "draw",
        tool,
        start: p,
        now: p,
        points: [p],
        isPen: e.pointerType === "pen",
      });
    }
    if (tool === "text") {
      const parent = panelAt(d, p);
      const node = makeText(d, toLocal(d, parent, p), [{ text: "Label", bold: false, italic: false, baseline: "normal", ink: "#233044" }]);
      if (commit(insertEdits(d, node, parent), "Add text")) studio.set({ selection: [node.id], editingText: node.id, tool: "select" });
      return;
    }
    const hit = hitTestRespectingIsolation(d, p, (e.pointerType === "touch" ? 8 : 4) / k);
    if (tool === "connector") {
      if (!hit || !hasPose(d.nodes[hit]) || !isNodeEditableInScope(d, hit, studio.get().isolatedGroupId)) {
        return toast("Start a connector on an object's port.", "info");
      }
      const port = nearestPort(d, hit, p);
      if (port) setDrag({ kind: "connect", from: hit, fromPort: port.name, start: port.point, now: p });
      return;
    }

    // 500 ms stationary touch long-press opens floating touch selection menu
    if (e.pointerType === "touch" && activeTouchesRef.current.size === 1 && tool === "select") {
      cancelLongPress();
      const rect = host.current?.getBoundingClientRect();
      const menuX = rect ? e.clientX - rect.left : e.clientX;
      const menuY = rect ? e.clientY - rect.top : e.clientY;
      longPressOriginRef.current = { x: e.clientX, y: e.clientY, pointerId: e.pointerId };
      longPressTimerRef.current = window.setTimeout(() => {
        longPressTimerRef.current = 0;
        longPressOriginRef.current = null;
        if (activeTouchesRef.current.size !== 1) return;
        setDrag(null);
        docStore.preview(null);
        if (hit && !studio.get().selection.includes(hit)) {
          studio.set({ selection: [hit] });
        }
        void osiPlatform.triggerHaptic("medium");
        setTouchMenu({ x: menuX, y: menuY });
      }, 500);
    }

    if (!hit) {
      // Clicking outside isolated group exits isolation mode cleanly
      const isoId = studio.get().isolatedGroupId;
      if (isoId) {
        const isoBox = worldBounds(d, isoId);
        const insideIso =
          isoBox && p[0] >= isoBox.x && p[0] <= isoBox.x + isoBox.w && p[1] >= isoBox.y && p[1] <= isoBox.y + isoBox.h;
        if (!insideIso) {
          exitIsolationMode();
          return;
        }
      }
      // Clicking on any artboard selects it as the active artboard
      const clickedAb = computeAllArtboards(d).find(
        (abSpec) =>
          p[0] >= abSpec.originMm[0] &&
          p[0] <= abSpec.originMm[0] + abSpec.widthMm &&
          p[1] >= abSpec.originMm[1] &&
          p[1] <= abSpec.originMm[1] + abSpec.heightMm,
      );
      if (clickedAb && clickedAb.id !== studio.get().activeArtboardId) {
        setActiveArtboard(clickedAb.id);
      }
      if (!e.shiftKey) studio.set({ selection: [], altDistances: [] });
      return setDrag({ kind: "marquee", start: p, now: p, additive: e.shiftKey });
    }

    const prevSel = studio.get().selection;
    const wasAlreadyMultiSelected = prevSel.length >= 2 && prevSel.includes(hit) && !e.shiftKey;

    // Alt+click on an already-selected node immediately pins it as Key Object
    if (e.altKey && wasAlreadyMultiSelected) {
      setKeyObject(hit);
      return;
    }

    let sel = prevSel;
    if (e.shiftKey) sel = sel.includes(hit) ? sel.filter((x) => x !== hit) : [...sel, hit];
    else if (!sel.includes(hit)) sel = [hit];
    studio.set({ selection: sel, altDistances: [] });
    setDrag({
      kind: "move",
      start: p,
      ids: sel.filter((id) => !d.nodes[id]?.locked),
      moved: false,
      clickedHit: hit,
      wasAlreadyMultiSelected,
    });
  };

  const onDoubleClick = (e: React.MouseEvent) => {
    if (tool !== "select" || space) return;
    if (playbackStore.getState().playing) return;
    const d = docStore.doc;
    const p = toWorld(e);
    const hit = hitTestRespectingIsolation(d, p, 4 / k);
    if (!hit) return;
    const node = d.nodes[hit];
    if (!node || node.locked) return;
    if (!isNodeEditableInScope(d, hit, studio.get().isolatedGroupId)) return;
    setDrag(null);
    if (node.type === "text") {
      studio.set({ selection: [hit], editingText: hit });
      return;
    }
    if (node.type === "group") {
      enterIsolationMode(hit);
    }
  };

  const onPointerMove = (e: React.PointerEvent) => {
    if (e.pointerType === "touch" && activePenIdRef.current !== null) return;

    // 2-finger pinch-zoom & pan update
    if (e.pointerType === "touch" && activeTouchesRef.current.has(e.pointerId)) {
      activeTouchesRef.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (longPressOriginRef.current?.pointerId === e.pointerId) {
        if (Math.hypot(e.clientX - longPressOriginRef.current.x, e.clientY - longPressOriginRef.current.y) > 8) {
          cancelLongPress();
        }
      }
      if (pinchStateRef.current && activeTouchesRef.current.size >= 2) {
        const pts = [...activeTouchesRef.current.values()];
        const a = pts[0];
        const b = pts[1];
        const dist = Math.max(1, Math.hypot(b.x - a.x, b.y - a.y));
        const cx = (a.x + b.x) / 2;
        const cy = (a.y + b.y) / 2;
        const prev = pinchStateRef.current;
        const rect = host.current?.getBoundingClientRect();
        viewport.set({ interacting: true });
        viewport.panBy(cx - prev.cx, cy - prev.cy);
        if (rect) {
          viewport.zoomAt(dist / prev.dist, cx - rect.left, cy - rect.top);
        }
        pinchStateRef.current = { dist, cx, cy };
        if (pinchSettleTimerRef.current) window.clearTimeout(pinchSettleTimerRef.current);
        pinchSettleTimerRef.current = window.setTimeout(() => viewport.set({ interacting: false }), 90);
        return;
      }
    }

    const p = toWorld(e);
    viewport.set({ pointerMm: p });

    // Apple Pencil hover preview when hovering without pressing
    if (e.pointerType === "pen" && e.buttons === 0 && !drag) {
      setPenHoverPt(p);
    } else if (penHoverPt) {
      setPenHoverPt(null);
    }

    if (vectorToolId && vectorEngineRef.current && !drag) {
      const action = vectorEngineRef.current.onPointerMove(
        p,
        { shift: e.shiftKey, alt: e.altKey, meta: e.metaKey, ctrl: e.ctrlKey },
        makeVectorCtx(docStore.doc, p),
      );
      if (action.kind !== "none") applyVectorActionRef.current(action);
      setVectorTick((t) => (t + 1) % 1e9);
      return;
    }
    if (!drag) {
      const hoveredId = tool === "select" || tool === "connector" ? hitTestRespectingIsolation(docStore.doc, p, 4 / k) : null;
      if (tool === "select" || tool === "connector") setHover(hoveredId);
      const curSel = studio.get().selection;
      if (e.altKey && curSel.length > 0 && tool === "select") {
        const readouts = measureAltHoverDistances(docStore.doc, curSel, hoveredId);
        studio.set({ altDistances: readouts });
      } else if (studio.get().altDistances.length > 0) {
        studio.set({ altDistances: [] });
      }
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
      case "lasso": {
        const prevPt = drag.points[drag.points.length - 1];
        const minStepMm = 1.2 / Math.max(0.25, effectiveCam.zoom);
        const nextPoints =
          !prevPt || Math.hypot(p[0] - prevPt[0], p[1] - prevPt[1]) >= minStepMm
            ? [...drag.points, p]
            : drag.points;
        setDrag({ ...drag, now: p, points: nextPoints });
        return;
      }
      case "draw": {
        let nextPoints = drag.points;
        if (drag.tool === "membrane" || drag.tool === "dna") {
          const prevPt = drag.points[drag.points.length - 1];
          const minStepMm = 1.2 / Math.max(0.25, effectiveCam.zoom);
          if (!prevPt || Math.hypot(p[0] - prevPt[0], p[1] - prevPt[1]) >= minStepMm) {
            nextPoints = [...drag.points, p];
          }
        }
        setDrag({ ...drag, now: p, points: nextPoints });
        return;
      }
      case "connect": {
        setDrag({ ...drag, now: p });
        const ch = hitTestRespectingIsolation(d, p, 4 / k);
        setHover(ch && isNodeEditableInScope(d, ch, studio.get().isolatedGroupId, pm) ? ch : null);
        return;
      }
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
        if (box && snapEnabled && !(e.metaKey || e.ctrlKey)) {
          const activeAbId = studio.get().activeArtboardId;
          const activeAbSpec = activeAbId ? computeAllArtboards(d).find((abSpec) => abSpec.id === activeAbId) : undefined;
          const activeAbBox: Box | undefined = activeAbSpec
            ? { x: activeAbSpec.originMm[0], y: activeAbSpec.originMm[1], w: activeAbSpec.widthMm, h: activeAbSpec.heightMm }
            : undefined;
          const smart = computeSmartSnap(d, ids, dw, 4 / k, activeAbBox);
          dw = smart.snappedDeltaMm;
          const snapKey = smart.guides.map((x) => `${x.axis}:${x.posMm.toFixed(1)}`).sort().join("|");
          if (snapKey && snapKey !== lastGuideSnapKeyRef.current) {
            void osiPlatform.triggerHaptic("selection");
          }
          lastGuideSnapKeyRef.current = snapKey;
          studio.set({
            activeSmartGuides: smart.guides,
            activeEqualSpacingGuides: smart.equalSpacingGuides,
          });
        } else if (studio.get().activeSmartGuides.length > 0 || studio.get().activeEqualSpacingGuides.length > 0) {
          lastGuideSnapKeyRef.current = "";
          studio.set({ activeSmartGuides: [], activeEqualSpacingGuides: [] });
        }
        const edits: Edit[] = ids.map((id) => ({ op: "put", node: movedNode(d, d.nodes[id], dw, pm) }));
        docStore.preview(edits);
        if (!drag.moved) setDrag({ ...drag, moved: true });
        return;
      }
      case "resize": {
        const n = d.nodes[drag.id];
        if (!n || !hasPose(n)) return;
        const dx = p[0] - drag.start[0];
        const dy = p[1] - drag.start[1];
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
    if (e.pointerType === "pen" && activePenIdRef.current === e.pointerId) {
      activePenIdRef.current = null;
    }
    if (e.pointerType === "touch") {
      activeTouchesRef.current.delete(e.pointerId);
      cancelLongPress();
      if (pinchStateRef.current) {
        if (activeTouchesRef.current.size < 2) {
          pinchStateRef.current = null;
          viewport.set({ interacting: false });
        }
        return;
      }
    }
    lastGuideSnapKeyRef.current = "";

    const d = docStore.doc;
    const v = docStore.view;
    if (vectorToolId && vectorEngineRef.current && !drag) {
      const p = toWorld(e);
      const action = vectorEngineRef.current.onPointerUp(
        p,
        { shift: e.shiftKey, alt: e.altKey, meta: e.metaKey, ctrl: e.ctrlKey },
        makeVectorCtx(d, p),
      );
      applyVectorActionRef.current(action);
      setVectorTick((t) => (t + 1) % 1e9);
      return;
    }
    if (!drag) return;
    const p = toWorld(e);
    switch (drag.kind) {
      case "move":
      case "resize":
      case "rotate": {
        if (drag.kind === "move" && !drag.moved && drag.wasAlreadyMultiSelected && drag.clickedHit) {
          setKeyObject(drag.clickedHit);
          break;
        }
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
          const isoId = studio.get().isolatedGroupId;
          const hits = Object.keys(d.nodes).filter((id) => {
            if (!isNodeEditableInScope(d, id, isoId, pm)) return false;
            const n = d.nodes[id];
            if (n.type === "group" && !n.panel) return false;
            const nb = worldBounds(d, id, pm);
            const parentId = pm.get(id)?.parent ?? null;
            return (
              nb &&
              nb.x >= b.x &&
              nb.y >= b.y &&
              nb.x + nb.w <= b.x + b.w &&
              nb.y + nb.h <= b.y + b.h &&
              !(
                parentId &&
                parentId !== isoId &&
                isNodeEditableInScope(d, parentId, isoId, pm) &&
                d.nodes[parentId]?.type === "group" &&
                hitsParent(d, parentId, b)
              )
            );
          });
          studio.set({ selection: drag.additive ? [...new Set([...studio.get().selection, ...hits])] : hits });
        }
        break;
      }
      case "lasso": {
        const b = normBox(drag.start, drag.now);
        if (b.w * k > 4 || b.h * k > 4) {
          const region =
            !e.shiftKey && drag.points.length >= 8
              ? {
                  kind: "polygon" as const,
                  points: drag.points.map(([x, y]) => ({ x: mm3(x), y: mm3(y) })),
                  label: "Lasso Scope",
                }
              : {
                  kind: "rect" as const,
                  rect: { x: mm3(b.x), y: mm3(b.y), w: mm3(b.w), h: mm3(b.h) },
                  label: "Lasso Scope",
                };
          const policy = spatialScopeStore.setRegion(d, region);
          toast(
            `Scoped Copilot region: ${policy.editableNodeIds.length} editable, ${policy.lockedNodeIds.length} locked.`,
          );
        } else {
          spatialScopeStore.setLassoDrawMode(false);
        }
        break;
      }
      case "connect": {
        const pm = parentMap(d);
        const isoId = studio.get().isolatedGroupId;
        const rawTarget = hitTestRespectingIsolation(d, p, 4 / k);
        const target = rawTarget && isNodeEditableInScope(d, rawTarget, isoId, pm) ? rawTarget : null;
        if (target && target !== drag.from && hasPose(d.nodes[target])) {
          const pa = pm.get(drag.from)?.parent ?? null;
          const pb = pm.get(target)?.parent ?? null;
          if (pa !== pb) toast("Connector endpoints must share a parent (same panel or page).", "warn");
          else {
            const port = nearestPort(d, target, p)!;
            const node = makeConnector(
              d,
              { nodeId: drag.from, port: drag.fromPort },
              { nodeId: target, port: port.name },
              studio.get().connectorKind,
              "curve",
            );
            if (commit(insertEdits(d, node, pa), "Connect")) studio.set({ selection: [node.id], tool: "select" });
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
        } else if (drag.tool === "membrane") {
          const localOrigin = toLocal(d, parent, [drag.start[0], drag.start[1]]);
          const worldOffset: Point = [drag.start[0] - localOrigin[0], drag.start[1] - localOrigin[1]];
          const curved = buildCurvedSpineFromPoints([...drag.points, p], localOrigin, worldOffset);
          if (curved) {
            node = { ...makeMembrane(d, localOrigin, 80, 0), spine: curved };
          } else {
            node = makeMembrane(d, [o[0], mm3(o[1] - 6)], wide ? mm3(b.w) : 80, 6);
          }
        } else {
          const localOrigin = toLocal(d, parent, [drag.start[0], drag.start[1]]);
          const worldOffset: Point = [drag.start[0] - localOrigin[0], drag.start[1] - localOrigin[1]];
          const curved = buildCurvedSpineFromPoints([...drag.points, p], localOrigin, worldOffset);
          if (curved) {
            node = { ...makeDna(d, localOrigin, 50), spine: curved };
          } else {
            node = makeDna(d, o, wide ? mm3(b.w) : 50);
          }
        }
        if (commit(insertEdits(d, node, parent), `Add ${drag.tool}`)) {
          if (drag.isPen) void osiPlatform.triggerHaptic("light");
          studio.set({ selection: [node.id], tool: "select" });
        }
        break;
      }
    }
    setDrag(null);
    if (studio.get().activeSmartGuides.length > 0 || studio.get().activeEqualSpacingGuides.length > 0) {
      studio.set({ activeSmartGuides: [], activeEqualSpacingGuides: [] });
    }
  };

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
      const w = 16;
      const h = (w * icon.viewBox[1]) / icon.viewBox[0];
      placeIcon(icon, { origin: toLocal(d, parent, [p[0] - w / 2, p[1] - h / 2]), parent });
      return;
    }
    const droppedFiles = [...e.dataTransfer.files];
    if (droppedFiles.length > 0) {
      e.preventDefault();
      droppedFiles.forEach((file, idx) => {
        if (/\.(?:pdb|ent|cif|mmcif)$/i.test(file.name)) {
          if (file.size > 16_000_000) {
            toast("Structure file exceeds the 16 MB limit.", "error");
            return;
          }
          void file.text().then((txt) => {
            if (!txt.trim()) {
              toast("Structure file is empty.", "warn");
              return;
            }
            if (txt.length > 16_000_000) {
              toast("Structure file exceeds the 16 MB limit.", "error");
              return;
            }
            const curDoc = docStore.doc;
            const size = 48;
            const origin = toLocal(curDoc, parent, [p[0] - size / 2 + idx * 4, p[1] - size / 2 + idx * 4]);
            const proteinNode = createProteinNodeFromText(curDoc, txt, {
              fileName: file.name,
              originMm: origin,
              widthMm: size,
            });
            if (commit(insertEdits(curDoc, proteinNode, parent), `Drop protein ${file.name}`)) {
              studio.set({ selection: [proteinNode.id], tool: "select" });
              toast(`Loaded 3D protein “${proteinNode.name}”.`);
            }
          });
        } else if (file.type === "image/svg+xml" || /\.svg$/i.test(file.name)) {
          void file.text().then((txt) => pasteIllustratorSvg(txt).then((ok) => {
            if (!ok) {
              void importExternalSvg(txt, file.name, {
                origin: toLocal(docStore.doc, parent, [p[0] - 16 + idx * 4, p[1] - 16 + idx * 4]),
                parent,
              });
            }
          }));
        } else {
          void openFilePayload(file);
        }
      });
    }
  };

  const pm = useMemo(() => parentMap(doc), [doc]);
  const selOutlines = selection.map((id) => ({ id, pts: worldOutline(doc, id, pm) })).filter((x) => x.pts);
  const single = selection.length === 1 ? doc.nodes[selection[0]] : undefined;
  const singleBox = single && hasPose(single) ? worldBounds(doc, single.id, pm) : null;
  const resizable =
    single &&
    ["icon", "shape", "vector_path", "labware", "microplate", "linked_panel", "parametric_protein", "group"].includes(single.type) &&
    !single.locked &&
    !(single.type === "group" && !single.panel);
  const rotatable = single && hasPose(single) && !single.locked && !(single.type === "group" && single.panel);
  const showPorts = tool === "connector" || drag?.kind === "connect";
  const portNodes = showPorts
    ? ([hover, drag?.kind === "connect" ? drag.from : null].filter(Boolean) as Id[])
    : selection.filter((id) => doc.nodes[id]?.type === "icon");
  const cursor =
    tool === "hand" || space
      ? drag?.kind === "pan"
        ? "grabbing"
        : "grab"
      : spatialScopeState.lassoDrawMode
        ? "crosshair"
        : tool === "text"
          ? "text"
          : tool === "select"
            ? hover
              ? "move"
              : "default"
            : "crosshair";
  const editing = editingText ? doc.nodes[editingText] : undefined;

  const ab = doc.artboard;
  const allArtboards = useMemo(() => computeAllArtboards(doc), [doc]);
  const [pLeft, pTop] = toScreen([-ab.bleedMm, -ab.bleedMm]);
  const [zeroX, zeroY] = toScreen([0, 0]);
  const [endX, endY] = toScreen([ab.widthMm, ab.heightMm]);
  const isolatedGroup = isolatedGroupId ? doc.nodes[isolatedGroupId] : undefined;
  const isolatedBox = isolatedGroup?.type === "group" ? worldBounds(doc, isolatedGroup.id, pm) : null;
  const keyObjPts = keyObjectId && selection.includes(keyObjectId) ? worldOutline(doc, keyObjectId, pm) : null;
  const isCmykProof = (cmykSoftProof || proof === "cmyk") && !showOriginal;

  const edgeTicks = useMemo(() => {
    const W = ab.widthMm;
    const H = ab.heightMm;
    const show1 = k * 1 >= 6;
    const show5 = k * 5 >= 6;
    const step = show1 ? 1 : show5 ? 5 : 10;
    const majorStep = k * 10 >= 22 ? 10 : k * 20 >= 22 ? 20 : 50;
    let dPath = "";
    const labels: { x: number; y: number; text: string; axis: "x" | "y" }[] = [];

    const showXLabels = pTop >= 22;
    const showYLabels = pLeft >= 34;

    for (let x = 0; x <= W + 0.001; x += step) {
      const rx = Math.round(x);
      const sx = zeroX + x * k;
      if (sx < -12 || sx > cssW + 12) continue;
      const len = rx % 10 === 0 ? 7 : rx % 5 === 0 ? 4.5 : 2.5;
      dPath += `M${sx.toFixed(1)} ${(pTop - 2).toFixed(1)}v-${len}`;
      if (showXLabels && rx % majorStep === 0 && rx > 0 && rx < W - 2 && sx > 16 && sx < cssW - 16) {
        labels.push({ x: sx, y: pTop - 11, text: String(rx), axis: "x" });
      }
    }
    for (let y = 0; y <= H + 0.001; y += step) {
      const ry = Math.round(y);
      const sy = zeroY + y * k;
      if (sy < -12 || sy > cssH + 12) continue;
      const len = ry % 10 === 0 ? 7 : ry % 5 === 0 ? 4.5 : 2.5;
      dPath += `M${(pLeft - 2).toFixed(1)} ${sy.toFixed(1)}h-${len}`;
      if (showYLabels && ry % majorStep === 0 && ry > 0 && ry < H - 2 && sy > 12 && sy < cssH - 12) {
        labels.push({ x: pLeft - 11, y: sy + 3, text: String(ry), axis: "y" });
      }
    }
    return { dPath, labels };
  }, [ab.widthMm, ab.heightMm, k, zeroX, zeroY, pTop, pLeft, cssW, cssH]);

  const hideCanvasOverlays = hasActiveMotion && (motionPlaying || creditSlateVisible);
  const poly = (pts: Point[]) => pts.map((q) => toScreen(q).join(",")).join(" ");

  return (
    <div className="stage-shell">
      <div
        ref={host}
        className="stage"
        tabIndex={0}
        aria-label="Figure canvas"
        data-testid="stage"
        style={{ cursor, touchAction: "none" }}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        onDoubleClick={onDoubleClick}
        onPointerLeave={() => {
          viewport.set({ pointerMm: null });
          setPenHoverPt(null);
          if (studio.get().altDistances.length > 0) studio.set({ altDistances: [] });
        }}
        onDragOver={onDragOver}
        onDragLeave={() => setDropPanel(null)}
        onDrop={onDrop}
      >
        {!hasActiveMotion &&
          allArtboards.map((abSpec) => {
            const [abL, abT] = toScreen([abSpec.originMm[0] - abSpec.bleedMm, abSpec.originMm[1] - abSpec.bleedMm]);
            const [abR, abB] = toScreen([
              abSpec.originMm[0] + abSpec.widthMm + abSpec.bleedMm,
              abSpec.originMm[1] + abSpec.heightMm + abSpec.bleedMm,
            ]);
            const isActiveAb = (activeArtboardId ?? "primary") === abSpec.id;
            return (
              <div key={abSpec.id}>
                <div
                  className="paper-shadow"
                  aria-hidden="true"
                  style={{
                    left: abL,
                    top: abT,
                    width: Math.max(0, abR - abL),
                    height: Math.max(0, abB - abT),
                    outline: allArtboards.length > 1 && isActiveAb ? "1.5px solid var(--accent-border)" : undefined,
                  }}
                />
                {allArtboards.length > 1 && (
                  <button
                    type="button"
                    data-testid={`artboard-header-${abSpec.id}`}
                    onPointerDown={(e) => e.stopPropagation()}
                    onClick={() => setActiveArtboard(abSpec.id)}
                    style={{
                      position: "absolute",
                      left: abL,
                      top: Math.max(4, abT - 24),
                      zIndex: 4,
                      padding: "2px 7px",
                      fontSize: 10.5,
                      fontWeight: isActiveAb ? 600 : 500,
                      borderRadius: 4,
                      background: isActiveAb ? "var(--accent-soft)" : "var(--panel)",
                      border: `1px solid ${isActiveAb ? "var(--accent-border)" : "var(--line)"}`,
                      color: isActiveAb ? "var(--accent-text)" : "var(--muted)",
                    }}
                  >
                    {abSpec.name} · {abSpec.widthMm}×{abSpec.heightMm} mm
                  </button>
                )}
              </div>
            );
          })}
        <canvas
          ref={canvasRef}
          className="paint"
          style={isCmykProof ? { filter: "saturate(0.84) contrast(0.96)" } : undefined}
        />
        <canvas ref={proofRef} className="proof" aria-hidden="true" />
        <svg className="overlay" aria-hidden="true" style={{ pointerEvents: "none" }}>
          {/* Edge scale ticks outside paper (hidden when full draggable mm rulers are active) */}
          {!hasActiveMotion && !showRulers && (
            <g className="edge-rulers" data-testid="edge-rulers">
              <path d={edgeTicks.dPath} stroke="var(--muted)" strokeOpacity={0.38} strokeWidth={1} fill="none" />
              {edgeTicks.labels.map((lb, idx) => (
                <text
                  key={idx}
                  x={lb.x}
                  y={lb.y}
                  textAnchor={lb.axis === "x" ? "middle" : "end"}
                  fontSize={9}
                  fill="var(--muted)"
                  fillOpacity={0.55}
                  style={{ fontFamily: "var(--mono)", fontVariantNumeric: "tabular-nums" }}
                >
                  {lb.text}
                </text>
              ))}
            </g>
          )}

          {/* Optional in-paper millimeter grid */}
          {showGrid &&
            (() => {
              const W = ab.widthMm;
              const H = ab.heightMm;
              const lines = (step: number, skipMultiple?: number) => {
                let dd = "";
                for (let x = step; x < W; x += step) {
                  if (skipMultiple && x % skipMultiple === 0) continue;
                  const sx = zeroX + x * k;
                  dd += `M${sx.toFixed(1)} ${zeroY.toFixed(1)}V${endY.toFixed(1)}`;
                }
                for (let y = step; y < H; y += step) {
                  if (skipMultiple && y % skipMultiple === 0) continue;
                  const sy = zeroY + y * k;
                  dd += `M${zeroX.toFixed(1)} ${sy.toFixed(1)}H${endX.toFixed(1)}`;
                }
                return dd;
              };
              return (
                <g aria-hidden="true" data-testid="artboard-grid">
                  {k * 1 >= 6 && <path d={lines(1, 5)} stroke="#64748B" strokeOpacity={0.05} strokeWidth={0.5} fill="none" />}
                  {k * 5 >= 10 && <path d={lines(5, 10)} stroke="#64748B" strokeOpacity={0.08} strokeWidth={0.5} fill="none" />}
                  <path d={lines(10)} stroke="#64748B" strokeOpacity={0.14} strokeWidth={0.75} fill="none" />
                </g>
              );
            })()}

          {/* §4: Only empty active drop target panel frames get dashed outlines in Stage */}
          {Object.values(doc.nodes).map((n) => {
            if (n.type !== "group" || !n.panel) return null;
            const empty = n.children.length === 0;
            if (!empty && !selection.includes(n.id)) return null;
            const pts = worldOutline(doc, n.id, pm);
            if (!pts) return null;
            const [cx, cy] = toScreen([(pts[0][0] + pts[2][0]) / 2, (pts[0][1] + pts[2][1]) / 2]);
            return (
              <g key={`frame-${n.id}`}>
                <polygon
                  points={poly(pts)}
                  fill="none"
                  stroke="#94A3B8"
                  strokeWidth={1}
                  strokeDasharray={empty ? "3 4" : undefined}
                  opacity={empty ? 0.55 : 0.4}
                />
                {empty && k > 1.2 && (
                  <text
                    x={cx}
                    y={cy}
                    textAnchor="middle"
                    fontSize={11}
                    fill="#64748B"
                    style={{ fontFamily: "var(--ui)" }}
                  >
                    Drop an illustration or link a panel
                  </text>
                )}
              </g>
            );
          })}

          {dropPanel &&
            (() => {
              const pts = worldOutline(doc, dropPanel, pm);
              return pts ? (
                <polygon
                  points={poly(pts)}
                  fill="var(--accent-soft)"
                  stroke="var(--focus)"
                  strokeWidth={1.5}
                  strokeDasharray="6 4"
                />
              ) : null;
            })()}

          {!hideCanvasOverlays &&
            hover &&
            !selection.includes(hover) &&
            tool === "select" &&
            (() => {
              const pts = worldOutline(doc, hover, pm);
              return pts ? <polygon points={poly(pts)} fill="none" stroke="var(--focus)" strokeWidth={1} opacity={0.6} /> : null;
            })()}

          {!hideCanvasOverlays &&
            selOutlines.map(({ id, pts }) => (
              <g key={id}>
                <polygon points={poly(pts!)} fill="none" stroke="#FFFFFF" strokeWidth={2.5} opacity={0.85} />
                <polygon points={poly(pts!)} fill="none" stroke="var(--focus)" strokeWidth={1.25} />
              </g>
            ))}

          {/* Isolation Mode dim backdrop around non-member art */}
          {!hideCanvasOverlays && isolatedBox && (() => {
            const [ix0, iy0] = toScreen([isolatedBox.x - 1.5, isolatedBox.y - 1.5]);
            const [ix1, iy1] = toScreen([isolatedBox.x + isolatedBox.w + 1.5, isolatedBox.y + isolatedBox.h + 1.5]);
            const iw = Math.max(4, ix1 - ix0);
            const ih = Math.max(4, iy1 - iy0);
            return (
              <g className="isolation-dim-overlay" data-testid="isolation-dim-overlay">
                <rect x={0} y={0} width={cssW} height={Math.max(0, iy0)} fill="#161513" fillOpacity={0.36} />
                <rect x={0} y={iy1} width={cssW} height={Math.max(0, cssH - iy1)} fill="#161513" fillOpacity={0.36} />
                <rect x={0} y={iy0} width={Math.max(0, ix0)} height={ih} fill="#161513" fillOpacity={0.36} />
                <rect x={ix1} y={iy0} width={Math.max(0, cssW - ix1)} height={ih} fill="#161513" fillOpacity={0.36} />
                <rect x={ix0} y={iy0} width={iw} height={ih} fill="none" stroke="var(--accent)" strokeWidth={1.5} strokeDasharray="5 3" />
              </g>
            );
          })()}

          {/* Key-Object thicker double outline */}
          {!hideCanvasOverlays && keyObjPts && <KeyObjectOutlineOverlay pts={keyObjPts} toScreen={toScreen} />}

          {/* Live Smart Guides + Equal-Spacing Gap Pills */}
          <SmartGuidesOverlay
            guides={activeSmartGuides}
            equalSpacingGuides={activeEqualSpacingGuides}
            toScreen={toScreen}
          />

          {/* Alt-hover mm distance readouts */}
          <AltDistancesOverlay distances={altDistances} toScreen={toScreen} />

          {!hideCanvasOverlays &&
            portNodes.flatMap((id) =>
              nodePorts(doc, id, pm).map((p) => {
                const [x, y] = toScreen(p.point);
                const mid = p.name === "membrane_mid";
                return (
                  <rect
                    key={id + p.name}
                    x={x - 3.5}
                    y={y - 3.5}
                    width={7}
                    height={7}
                    rx={mid ? 3.5 : 1.5}
                    fill={mid ? "#D99B43" : "var(--accent)"}
                    stroke="#161513"
                    strokeWidth={1}
                  />
                );
              }),
            )}

          {drag?.kind === "connect" && (
            <line
              x1={toScreen(drag.start)[0]}
              y1={toScreen(drag.start)[1]}
              x2={toScreen(drag.now)[0]}
              y2={toScreen(drag.now)[1]}
              stroke="var(--focus)"
              strokeWidth={1.5}
              strokeDasharray="5 4"
            />
          )}

          {drag?.kind === "marquee" &&
            (() => {
              const b = normBox(drag.start, drag.now);
              const [x, y] = toScreen([b.x, b.y]);
              return (
                <rect
                  x={x}
                  y={y}
                  width={b.w * k}
                  height={b.h * k}
                  fill="var(--accent-soft)"
                  stroke="var(--focus)"
                  strokeDasharray="4 3"
                />
              );
            })()}

          {drag?.kind === "draw" &&
            ((drag.tool === "membrane" || drag.tool === "dna") && drag.points.length >= 3 ? (
              <polyline
                points={drag.points.map((pt) => toScreen(pt).join(",")).join(" ")}
                fill="none"
                stroke="var(--accent)"
                strokeWidth={2.2}
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeDasharray="5 3"
              />
            ) : (
              (() => {
                const b = normBox(drag.start, drag.now);
                const [x, y] = toScreen([b.x, b.y]);
                return (
                  <rect
                    x={x}
                    y={y}
                    width={b.w * k}
                    height={b.h * k}
                    fill="var(--accent-soft)"
                    stroke="var(--focus)"
                    strokeDasharray="4 3"
                  />
                );
              })()
            ))}

          {/* Apple Pencil Hover Crosshair */}
          {penHoverPt &&
            (() => {
              const [hx, hy] = toScreen(penHoverPt);
              return (
                <g className="pen-hover-reticle" opacity={0.8}>
                  <circle cx={hx} cy={hy} r={5} fill="none" stroke="var(--accent)" strokeWidth={1.25} />
                  <line x1={hx - 8} y1={hy} x2={hx + 8} y2={hy} stroke="var(--accent)" strokeWidth={0.9} />
                  <line x1={hx} y1={hy - 8} x2={hx} y2={hy + 8} stroke="var(--accent)" strokeWidth={0.9} />
                </g>
              );
            })()}

          {focusBox &&
            (() => {
              const [x, y] = toScreen([focusBox.x, focusBox.y]);
              return (
                <rect
                  x={x - 6}
                  y={y - 6}
                  width={focusBox.w * k + 12}
                  height={focusBox.h * k + 12}
                  rx={4}
                  fill="none"
                  stroke="var(--red)"
                  strokeWidth={2}
                  strokeDasharray="6 3"
                />
              );
            })()}

          {/* Live Vector Tool Previews (Pen Bézier, Pencil Freehand, Shape Drag, Direct Select Anchors/Handles) */}
          {!hideCanvasOverlays &&
            vectorEngineRef.current &&
            (() => {
              const ve = vectorEngineRef.current!;
              const pen = ve.getPenPreview();
              const pencil = ve.getPencilPreview();
              const shapePrev = ve.getShapePreview();
              const dsNode = vectorToolId === "direct_select" && single?.type === "vector_path" ? single : null;
              const selectedAnchorIdx = new Set(ve.getSelectedAnchorIndices());
              const cubicD = (seg: { p0: Point; c1: Point; c2: Point; p3: Point }) => {
                const a = toScreen(seg.p0);
                const c1 = toScreen(seg.c1);
                const c2 = toScreen(seg.c2);
                const b = toScreen(seg.p3);
                return `M${a[0]} ${a[1]} C${c1[0]} ${c1[1]} ${c2[0]} ${c2[1]} ${b[0]} ${b[1]}`;
              };
              return (
                <g className="vector-tool-overlay" data-testid="vector-tool-overlay">
                  {pen.active && (
                    <>
                      {pen.segments.map((seg, i) => (
                        <path key={`pseg-${i}`} d={cubicD(seg)} fill="none" stroke="var(--accent)" strokeWidth={1.6} />
                      ))}
                      {pen.rubberBand && (
                        <path
                          d={cubicD(pen.rubberBand)}
                          fill="none"
                          stroke="var(--accent)"
                          strokeWidth={1.25}
                          strokeDasharray="4 3"
                          opacity={0.85}
                        />
                      )}
                      {pen.handles.map((h) => {
                        const [ax, ay] = toScreen(h.anchor);
                        const inS = h.inHandle ? toScreen(h.inHandle) : null;
                        const outS = h.outHandle ? toScreen(h.outHandle) : null;
                        return (
                          <g key={`ph-${h.anchorIndex}`}>
                            {inS && (
                              <>
                                <line x1={ax} y1={ay} x2={inS[0]} y2={inS[1]} stroke="var(--secondary-accent)" strokeWidth={1} />
                                <circle cx={inS[0]} cy={inS[1]} r={3} fill="var(--panel)" stroke="var(--secondary-accent)" strokeWidth={1.2} />
                              </>
                            )}
                            {outS && (
                              <>
                                <line x1={ax} y1={ay} x2={outS[0]} y2={outS[1]} stroke="var(--secondary-accent)" strokeWidth={1} />
                                <circle cx={outS[0]} cy={outS[1]} r={3} fill="var(--panel)" stroke="var(--secondary-accent)" strokeWidth={1.2} />
                              </>
                            )}
                            <rect
                              x={ax - 3.5}
                              y={ay - 3.5}
                              width={7}
                              height={7}
                              rx={h.smooth ? 3.5 : 1}
                              fill={h.anchorIndex === 0 && pen.hoverCloseFirst ? "var(--accent)" : "#FFFFFF"}
                              stroke="var(--accent)"
                              strokeWidth={1.5}
                            />
                          </g>
                        );
                      })}
                    </>
                  )}
                  {pencil.active && pencil.points.length > 1 && (
                    <polyline
                      points={pencil.points.map((pt) => toScreen(pt).join(",")).join(" ")}
                      fill="none"
                      stroke="var(--accent)"
                      strokeWidth={1.6}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  )}
                  {shapePrev && shapePrev.active && shapePrev.anchors.length >= 2 && (
                    <polygon
                      points={shapePrev.anchors.map((a) => toScreen([a.x, a.y]).join(",")).join(" ")}
                      fill="var(--accent-soft)"
                      stroke="var(--accent)"
                      strokeWidth={1.5}
                      strokeDasharray={shapePrev.closed ? undefined : "4 3"}
                    />
                  )}
                  {dsNode &&
                    dsNode.anchors.map((a, idx) => {
                      const spec = dsNode as unknown as VectorPathNodeSpec;
                      const [ax, ay] = toScreen(nodeLocalToWorld(spec, [a.x, a.y]));
                      const inS = a.inX !== undefined && a.inY !== undefined ? toScreen(nodeLocalToWorld(spec, [a.inX, a.inY])) : null;
                      const outS = a.outX !== undefined && a.outY !== undefined ? toScreen(nodeLocalToWorld(spec, [a.outX, a.outY])) : null;
                      const selA = selectedAnchorIdx.has(idx);
                      return (
                        <g key={`ds-${idx}`}>
                          {inS && (
                            <>
                              <line x1={ax} y1={ay} x2={inS[0]} y2={inS[1]} stroke="var(--secondary-accent)" strokeWidth={1} />
                              <circle cx={inS[0]} cy={inS[1]} r={3} fill="#FFFFFF" stroke="var(--secondary-accent)" strokeWidth={1.25} />
                            </>
                          )}
                          {outS && (
                            <>
                              <line x1={ax} y1={ay} x2={outS[0]} y2={outS[1]} stroke="var(--secondary-accent)" strokeWidth={1} />
                              <circle cx={outS[0]} cy={outS[1]} r={3} fill="#FFFFFF" stroke="var(--secondary-accent)" strokeWidth={1.25} />
                            </>
                          )}
                          <rect
                            x={ax - 3.5}
                            y={ay - 3.5}
                            width={7}
                            height={7}
                            rx={a.smooth ? 3.5 : 1}
                            fill={selA ? "var(--accent)" : "#FFFFFF"}
                            stroke="var(--accent)"
                            strokeWidth={1.5}
                          />
                        </g>
                      );
                    })}
                  <ProVectorToolOverlay
                    scissors={ve.getScissorsPreview()}
                    knife={ve.getKnifePreview()}
                    shapeBuilder={ve.getShapeBuilderPreview()}
                    freeTransform={
                      vectorToolId === "free_transform" ? ve.getFreeTransformPreview(buildTransformTarget(doc, pm)) : null
                    }
                    toScreen={toScreen}
                  />
                </g>
              );
            })()}

          {/* Live Lasso-to-Prompt drag preview */}
          {!hideCanvasOverlays && drag?.kind === "lasso" && (
            drag.points.length >= 8 ? (
              <polygon
                data-testid="spatial-lasso-draft"
                points={poly(drag.points)}
                fill="#10B981"
                fillOpacity={0.12}
                stroke="#10B981"
                strokeWidth={1.75}
                strokeDasharray="6 3"
              />
            ) : (() => {
              const b = normBox(drag.start, drag.now);
              const [lx, ly] = toScreen([b.x, b.y]);
              return (
                <rect
                  data-testid="spatial-lasso-draft"
                  x={lx}
                  y={ly}
                  width={Math.max(2, b.w * k)}
                  height={Math.max(2, b.h * k)}
                  rx={4}
                  fill="#10B981"
                  fillOpacity={0.12}
                  stroke="#10B981"
                  strokeWidth={1.75}
                  strokeDasharray="6 3"
                />
              );
            })()
          )}

          {/* V4 Track B: Spatial Lasso-to-Prompt region, locked-node dimming & @copilot pins */}
          {!hideCanvasOverlays && (spatialScopeState.region || spatialScopeState.pins.length > 0) && (
            <SpatialPromptSvgLayer
              doc={doc}
              region={spatialScopeState.region}
              policy={spatialScopeState.policy}
              pins={spatialScopeState.pins}
              activePinId={spatialScopeState.activePinId}
              toScreen={toScreen}
              onSelectPin={(pinId) => spatialScopeStore.setActivePin(pinId)}
            />
          )}

          {/* V4 Track B: Shadow ProposalBranch Ghost Visual Diff halos, dashed removals, displacement arrows & curtain */}
          {!hideCanvasOverlays && proposalBranchState.branch && (
            <GhostDiffSvgLayer
              branch={proposalBranchState.branch}
              toScreen={toScreen}
              cssW={cssW}
              cssH={cssH}
              curtainPct={proposalBranchState.curtainPct}
              showCurtain={proposalBranchState.showCurtain}
            />
          )}

          {/* Broadcast Aspect-Ratio Framing Guide (matte + terracotta L-brackets + title-safe inner hairline) */}
          {framingRect && (
            <g className="motion-framing-guide" data-testid="motion-framing-guide">
              {/* Outer 4-rect matte */}
              <rect x={0} y={0} width={cssW} height={Math.max(0, framingRect.y)} fill="var(--well)" fillOpacity={0.58} />
              <rect
                x={0}
                y={framingRect.y + framingRect.h}
                width={cssW}
                height={Math.max(0, cssH - (framingRect.y + framingRect.h))}
                fill="var(--well)"
                fillOpacity={0.58}
              />
              <rect x={0} y={framingRect.y} width={Math.max(0, framingRect.x)} height={framingRect.h} fill="var(--well)" fillOpacity={0.58} />
              <rect
                x={framingRect.x + framingRect.w}
                y={framingRect.y}
                width={Math.max(0, cssW - (framingRect.x + framingRect.w))}
                height={framingRect.h}
                fill="var(--well)"
                fillOpacity={0.58}
              />

              {/* Broadcast frame border */}
              <rect
                x={framingRect.x}
                y={framingRect.y}
                width={framingRect.w}
                height={framingRect.h}
                fill="none"
                stroke="var(--rim)"
                strokeWidth={1}
              />

              {/* Safe-area dashed hairline */}
              <rect
                x={framingRect.safeX}
                y={framingRect.safeY}
                width={framingRect.safeW}
                height={framingRect.safeH}
                fill="none"
                stroke="var(--muted)"
                strokeOpacity={0.28}
                strokeWidth={1}
                strokeDasharray="4 4"
              />

              {/* 4 Terracotta L-shaped registration corner brackets */}
              <path
                d={[
                  `M${framingRect.x} ${framingRect.y + 12}V${framingRect.y}H${framingRect.x + 12}`,
                  `M${framingRect.x + framingRect.w - 12} ${framingRect.y}H${framingRect.x + framingRect.w}V${framingRect.y + 12}`,
                  `M${framingRect.x} ${framingRect.y + framingRect.h - 12}V${framingRect.y + framingRect.h}H${framingRect.x + 12}`,
                  `M${framingRect.x + framingRect.w - 12} ${framingRect.y + framingRect.h}H${framingRect.x + framingRect.w}V${framingRect.y + framingRect.h - 12}`,
                ].join(" ")}
                fill="none"
                stroke="var(--accent)"
                strokeWidth={2}
                strokeLinecap="square"
              />

              {/* Top-left monospace aspect/resolution pill */}
              <g transform={`translate(${framingRect.x + 8}, ${framingRect.y + 8})`}>
                <rect x={0} y={0} width={174} height={18} rx={4} fill="var(--panel)" fillOpacity={0.88} stroke="var(--rim)" strokeWidth={0.75} />
                <text
                  x={7}
                  y={12.5}
                  fontSize={9.5}
                  fill="var(--sub)"
                  style={{ fontFamily: "var(--mono)", fontVariantNumeric: "tabular-nums" }}
                >
                  {framingRect.aspectLabel} · {motionPresetSpec.widthPx}×{motionPresetSpec.heightPx} · {motionPresetSpec.fps}fps
                </text>
              </g>
            </g>
          )}
        </svg>

        {/* Resize & rotate handles (hidden cleanly during active playback or Credit Slate!) */}
        {!hideCanvasOverlays &&
          singleBox &&
          resizable &&
          !drag &&
          [0, 1, 2, 3].map((c) => {
            const pt: Point = [
              c === 0 || c === 3 ? singleBox.x : singleBox.x + singleBox.w,
              c < 2 ? singleBox.y : singleBox.y + singleBox.h,
            ];
            const [x, y] = toScreen(pt);
            return (
              <div
                key={c}
                role="slider"
                aria-label="Resize handle"
                style={{
                  position: "absolute",
                  left: x - 4.5,
                  top: y - 4.5,
                  width: 9,
                  height: 9,
                  background: "#FFFFFF",
                  border: "1.5px solid var(--focus)",
                  borderRadius: 2,
                  cursor: c % 2 === 0 ? "nwse-resize" : "nesw-resize",
                  zIndex: 3,
                }}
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
        {!hideCanvasOverlays &&
          singleBox &&
          rotatable &&
          !drag &&
          (() => {
            const [x, y] = toScreen([singleBox.x + singleBox.w / 2, singleBox.y]);
            return (
              <div
                role="slider"
                aria-label="Rotate handle"
                style={{
                  position: "absolute",
                  left: x - 5,
                  top: y - 24,
                  width: 10,
                  height: 10,
                  borderRadius: 99,
                  background: "var(--focus)",
                  border: "2px solid #FFFFFF",
                  cursor: "grab",
                  zIndex: 3,
                }}
                onPointerDown={(e) => {
                  e.stopPropagation();
                  (e.target as Element).setPointerCapture(e.pointerId);
                  const center: Point = [singleBox.x + singleBox.w / 2, singleBox.y + singleBox.h / 2];
                  const p = toWorld(e);
                  setDrag({
                    kind: "rotate",
                    id: single!.id,
                    center,
                    startAngle: (Math.atan2(p[1] - center[1], p[0] - center[0]) * 180) / Math.PI,
                    startDeg: (single as { rotationDeg: number }).rotationDeg,
                  });
                }}
                onPointerMove={onPointerMove}
                onPointerUp={onPointerUp}
              />
            );
          })()}

        {editing?.type === "text" && <TextEditor node={editing} toScreen={toScreen} pxPerMm={k} />}

        {/* Floating Touch Long-Press Selection Menu */}
        {touchMenu && (
          <div
            className="touch-context-menu"
            role="menu"
            aria-label="Selection actions"
            data-testid="touch-context-menu"
            style={{
              left: Math.max(8, Math.min(Math.max(8, cssW - 220), touchMenu.x - 100)),
              top: Math.max(8, Math.min(Math.max(8, cssH - 220), touchMenu.y - 54)),
            }}
            onPointerDown={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              role="menuitem"
              onClick={() => {
                setTouchMenu(null);
                void copyForIllustratorAction();
              }}
            >
              Copy Vector
            </button>
            {selection.length > 0 && (
              <>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setTouchMenu(null);
                    duplicateSelection();
                  }}
                >
                  Duplicate
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setTouchMenu(null);
                    void breakApartSelectionAction();
                  }}
                >
                  Break Apart
                </button>
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setTouchMenu(null);
                    studio.set({ inspectorOpen: true });
                  }}
                >
                  Inspector
                </button>
                <button
                  type="button"
                  role="menuitem"
                  className="danger"
                  onClick={() => {
                    setTouchMenu(null);
                    deleteSelection();
                  }}
                >
                  Delete
                </button>
              </>
            )}
            <button type="button" role="menuitem" onClick={() => setTouchMenu(null)}>
              Cancel
            </button>
          </div>
        )}

        {showRulers && !hasActiveMotion && (
          <RulersOverlay
            camera={effectiveCam}
            cssW={cssW}
            cssH={cssH}
            artboard={{ widthMm: doc.artboard.widthMm, heightMm: doc.artboard.heightMm }}
            pointerMm={pointerMm}
            guides={doc.artboard.guides ?? []}
            onAddGuide={addArtboardGuide}
            onUpdateGuide={updateArtboardGuide}
            onRemoveGuide={removeArtboardGuide}
          />
        )}

        {/* V4 Track A & B Interactive Overlays */}
        {!hideCanvasOverlays && <SpatialPromptOverlay doc={doc} />}
        {!hideCanvasOverlays && <GhostDiffOverlay />}
        {!hideCanvasOverlays && single?.type === "parametric_protein" && (
          <ProteinTrackballOverlay node={single} />
        )}
      </div>

      {isolatedGroup?.type === "group" && (
        <IsolationModeBanner groupName={isolatedGroup.name} onExit={exitIsolationMode} />
      )}
      {proof !== "off" && <ProofLabel />}
    </div>
  );
}

function ProofLabel() {
  const proof = useStudio((s) => s.proof);
  const names: Record<string, string> = {
    protanopia: "Protanopia",
    deuteranopia: "Deuteranopia",
    tritanopia: "Tritanopia",
    grayscale: "Grayscale",
    cmyk: "CMYK Soft-Proof · estimate",
  };
  return (
    <div className="proof-label" onPointerDown={(e) => e.stopPropagation()}>
      <strong>Proof: {names[proof]}</strong>
      <button
        type="button"
        className="secondary xs"
        onPointerDown={() => studio.set({ showOriginal: true })}
        onPointerUp={() => studio.set({ showOriginal: false })}
        onPointerLeave={() => studio.set({ showOriginal: false })}
      >
        Hold original
      </button>
      <button type="button" className="secondary xs" onClick={() => studio.set({ proof: "off" })}>
        Exit
      </button>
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
  const sx = w / (box.w || 1);
  const sy = h / (box.h || 1);
  switch (n.type) {
    case "icon":
      return { ...n, widthMm: mm3(Math.max(1, n.widthMm * Math.max(sx, sy))) };
    case "microplate":
      return { ...n, widthMm: mm3(Math.max(5, n.widthMm * sx)) };
    case "shape":
    case "labware":
      return { ...n, widthMm: mm3(Math.max(0.5, n.widthMm * sx)), heightMm: mm3(Math.max(0.5, n.heightMm * sy)) };
    case "vector_path":
      return {
        ...n,
        anchors: n.anchors.map((a) => ({
          ...a,
          x: mm3(a.x * sx),
          y: mm3(a.y * sy),
          ...(a.inX !== undefined && a.inY !== undefined ? { inX: mm3(a.inX * sx), inY: mm3(a.inY * sy) } : {}),
          ...(a.outX !== undefined && a.outY !== undefined ? { outX: mm3(a.outX * sx), outY: mm3(a.outY * sy) } : {}),
        })),
      };
    case "linked_panel": {
      const s = Math.max(sx, sy);
      return { ...n, widthMm: mm3(n.widthMm * s), heightMm: mm3(n.heightMm * s) };
    }
    case "parametric_protein": {
      const baseW = n.widthMm ?? 48;
      const baseH = n.heightMm ?? baseW;
      const s = Math.max(sx, sy);
      return { ...n, widthMm: mm3(Math.max(10, baseW * s)), heightMm: mm3(Math.max(10, baseH * s)) };
    }
    case "group":
      return n.panel
        ? {
            ...n,
            panel: {
              ...n.panel,
              frame: { ...n.panel.frame, w: mm3(Math.max(5, n.panel.frame.w * sx)), h: mm3(Math.max(5, n.panel.frame.h * sy)) },
            },
          }
        : n;
    default:
      return n;
  }
}
export function isTyping(e: KeyboardEvent): boolean {
  const t = e.target as HTMLElement | null;
  return !!t && (t.isContentEditable || t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT");
}
