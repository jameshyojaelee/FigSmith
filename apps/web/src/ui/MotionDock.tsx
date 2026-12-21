// Collapsible Pixelogy-styled Motion Studio Timeline Dock (224 px default, resizable 190–320 px).
// Zero native <select> elements — all dropdowns use FigSmith's portaled <Picker> or portaled .menu popovers.
// Playhead needle updates directly via DOM ref in playbackStore.subscribeFrame (60 Hz during play, 0 Hz idle).
import {
  Camera,
  ChevronDown,
  Crop,
  Crosshair,
  Dna,
  Film,
  Focus,
  Frame,
  Minus,
  MoveUpRight,
  Pause,
  Play,
  Plus,
  Repeat,
  SkipBack,
  Sparkles,
  Square,
  Terminal,
  Trash2,
  Type,
  Wand2,
  Waves,
  X,
} from "lucide-react";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { playbackStore } from "../motion/playbackStore";
import { buildAnimatePrefillPrompt, createDefaultMotion, generateMotionRecipe } from "../motion/recipes";
import {
  MOTION_PRESETS,
  MOTION_PRESET_LIST,
  type Motion,
  type MotionAction,
  type MotionBackdrop,
  type MotionBeat,
  type MotionPreset,
  type MotionRecipeId,
  type NodeTrack,
} from "../motion/types";
import { compareUtf8 } from "../scene/canonical";
import { hasPose, parentMap, union, worldBounds } from "../scene/geometry";
import type { Box, FigSmithDocV1, Id, SceneNode } from "../scene/types";
import { docStore, openAnimateCopilot, studio, toast, toggleMotionDock, useDoc, useStudio } from "../state/studio";
import { MOTION_DOCK_H, MOTION_DOCK_MAX_H, MOTION_DOCK_MIN_H } from "./layout";
import { Picker, type PickerOption } from "./Picker";
import { RichTooltip } from "./RichTooltip";

const RECIPE_MENU: { id: MotionRecipeId; label: string; desc: string }[] = [
  { id: "pathway", label: "Pathway Walkthrough", desc: "Sequential stages + dashed-to-solid arrow draw-on" },
  { id: "panels", label: "Panel-by-Panel Reveal", desc: "Multi-panel log-zoom pan & terracotta spotlight tour" },
  { id: "spotlight", label: "Zoom Spotlight Tour", desc: "Spatial cluster focus rings with soft surrounding dim" },
  { id: "loop", label: "Looping Abstract", desc: "Seamless social loop ready from frame 0" },
];

const BACKDROPS: { id: MotionBackdrop; label: string; swatch: string }[] = [
  { id: "obsidian", label: "Obsidian Studio", swatch: "#161513" },
  { id: "paper", label: "Journal Paper", swatch: "#FFFFFF" },
  { id: "warm-desk", label: "Warm Desk", swatch: "#F5F1E8" },
];

const GUTTER_W = 162;
const LANE_RIGHT_PAD = 14;

function round3(v: number): number {
  return Math.round(v * 1000) / 1000;
}

function round6(v: number): number {
  return Math.round(v * 1_000_000) / 1_000_000;
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

function formatTimecode(sec: number): string {
  const s = Math.max(0, sec);
  const mins = Math.floor(s / 60);
  const rem = s - mins * 60;
  const whole = Math.floor(rem);
  const tenths = Math.floor((rem - whole) * 10 + 1e-6);
  return `${String(mins).padStart(2, "0")}:${String(whole).padStart(2, "0")}.${tenths}`;
}

function actionFamily(kind: MotionAction["kind"]): "enter" | "draw" | "focus" | "meta" {
  switch (kind) {
    case "draw_connector":
      return "draw";
    case "pulse_highlight":
    case "focus_spotlight":
      return "focus";
    case "camera_move":
    case "style_toggle":
    case "caption_type":
      return "meta";
    default:
      return "enter";
  }
}

function actionLabel(a: MotionAction): string {
  switch (a.kind) {
    case "fade_in":
      return "Fade In";
    case "fade_out":
      return "Fade Out";
    case "move_to":
      return "Move To";
    case "clip_reveal":
      return "Clip Reveal";
    case "scale_pop":
      return "Pop In";
    case "slide_in":
      return "Slide In";
    case "draw_connector":
      return "Draw Arrow";
    case "reveal":
      return "Reveal";
    case "pulse_highlight":
      return "Pulse";
    case "focus_spotlight":
      return "Spotlight";
    case "style_toggle":
      return a.to === "editorial" ? "Editorial" : "Studio 3D";
    case "caption_type":
      return "Caption";
    case "camera_move":
      return "Camera";
  }
}

function NodeGlyph({ node }: { node: SceneNode | undefined }) {
  if (!node) return <Square size={12} />;
  switch (node.type) {
    case "connector":
      return <MoveUpRight size={12} />;
    case "text":
      return <Type size={12} />;
    case "parametric_membrane":
      return <Waves size={12} />;
    case "parametric_dna":
      return <Dna size={12} />;
    case "group":
      return <Frame size={12} />;
    default:
      return <Sparkles size={12} />;
  }
}

function cameraForBox(doc: FigSmithDocV1, box: Box, preset: MotionPreset): [number, number, number] {
  const spec = MOTION_PRESETS[preset];
  const aspect = spec.widthPx / spec.heightPx;
  const artW = doc.artboard.widthMm;
  const artH = doc.artboard.heightMm;
  const artFitW = Math.max(artW, artH * aspect);
  const pad = Math.max(2, Math.min(artW, artH) * 0.06);
  const bw = Math.max(4, box.w + pad * 2);
  const bh = Math.max(4, box.h + pad * 2);
  const targetFitW = Math.max(bw, bh * aspect);
  const zoom = clamp(artFitW / targetFitW, 1.0, 8.0);
  const cx = clamp(box.x + box.w / 2, 0, artW);
  const cy = clamp(box.y + box.h / 2, 0, artH);
  return [round3(cx), round3(cy), round3(zoom)];
}

function sanitizePlain(s: string, maxLen: number): string {
  const clean = s.replace(/[\x00-\x1F\x7F]+/g, " ");
  const chars = [...clean];
  return chars.length <= maxLen ? clean : chars.slice(0, maxLen).join("");
}

function computeContentEndS(beats: MotionBeat[], tracks: NodeTrack[]): number {
  let maxEnd = 0;
  for (const b of beats) if (b.endS > maxEnd) maxEnd = b.endS;
  for (const tr of tracks) {
    for (const a of tr.actions) {
      const end = a.startS + a.durationS;
      if (end > maxEnd) maxEnd = end;
    }
  }
  return round6(maxEnd);
}

function removeBeatFromMotion(motion: Motion, beatId: Id): Motion {
  const beats = motion.beats.filter((b) => b.id !== beatId);
  const tracks = motion.tracks
    .map((tr) => ({
      ...tr,
      actions: tr.actions.filter((a) => !(a.kind === "caption_type" && a.beatId === beatId)),
    }))
    .filter((tr) => tr.actions.length > 0);
  const contentEnd = computeContentEndS(beats, tracks);
  const durationS = beats.length > 0 || tracks.length > 0 ? Math.max(1.0, Math.min(motion.durationS, contentEnd)) : motion.durationS;
  return { ...motion, durationS: round6(durationS), beats, tracks };
}

function sameIdSet(a: readonly Id[], b: readonly Id[]): boolean {
  if (a.length !== b.length) return false;
  const setA = new Set(a);
  return b.every((id) => setA.has(id));
}

function commitMotion(next: Motion | null, label: string): boolean {
  const res = docStore.commit([{ op: "motion", motion: next }], label);
  if (!res.ok) {
    toast(`Motion update rejected: ${res.error}`, "error");
    return false;
  }
  return true;
}

function DockResizeSash({
  height,
  onChange,
}: {
  height: number;
  onChange: (next: number) => void;
}) {
  const [dragging, setDragging] = useState(false);
  const cleanupRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    return () => {
      cleanupRef.current?.();
      cleanupRef.current = null;
    };
  }, []);

  const onPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    const el = e.currentTarget;
    el.setPointerCapture(e.pointerId);
    const startY = e.clientY;
    const startH = height;
    setDragging(true);
    document.body.classList.add("resizing-row");

    const onMove = (ev: PointerEvent) => {
      const dy = startY - ev.clientY;
      onChange(Math.round(clamp(startH + dy, MOTION_DOCK_MIN_H, MOTION_DOCK_MAX_H)));
    };
    const cleanup = () => {
      setDragging(false);
      document.body.classList.remove("resizing-row");
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", cleanup);
      window.removeEventListener("pointercancel", cleanup);
      cleanupRef.current = null;
      try {
        el.releasePointerCapture(e.pointerId);
      } catch {
        /* ignore */
      }
    };
    cleanupRef.current = cleanup;
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", cleanup);
    window.addEventListener("pointercancel", cleanup);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const step = e.shiftKey ? 24 : 8;
    if (e.key === "ArrowUp") {
      e.preventDefault();
      e.stopPropagation();
      onChange(clamp(height + step, MOTION_DOCK_MIN_H, MOTION_DOCK_MAX_H));
    } else if (e.key === "ArrowDown") {
      e.preventDefault();
      e.stopPropagation();
      onChange(clamp(height - step, MOTION_DOCK_MIN_H, MOTION_DOCK_MAX_H));
    } else if (e.key === "Home") {
      e.preventDefault();
      e.stopPropagation();
      onChange(MOTION_DOCK_H);
    }
  };

  return (
    <div
      role="separator"
      tabIndex={0}
      aria-orientation="horizontal"
      aria-label="Resize Motion Timeline Dock"
      aria-valuemin={MOTION_DOCK_MIN_H}
      aria-valuemax={MOTION_DOCK_MAX_H}
      aria-valuenow={height}
      data-testid="motion-resize-sash"
      title="Drag to resize timeline · Double-click to reset"
      className={`resize-sash-h ${dragging ? "dragging" : ""}`}
      onPointerDown={onPointerDown}
      onDoubleClick={() => onChange(MOTION_DOCK_H)}
      onKeyDown={onKeyDown}
    />
  );
}

type DragSpec =
  | { kind: "beat"; beatId: Id; edge: "move" | "left" | "right"; startX: number; laneW: number }
  | {
      kind: "action";
      nodeId: Id;
      actionIdx: number;
      edge: "move" | "left" | "right";
      startX: number;
      laneW: number;
    };

type DragOp = DragSpec & { orig: Motion };

export function MotionDock({ height }: { height: number }) {
  const docSnap = useDoc();
  const doc = docSnap.doc;
  const motion = doc.motion ?? null;
  const hasMotionContent = Boolean(motion && (motion.beats.length > 0 || motion.tracks.length > 0));
  const showFramingGuide = useStudio((s) => s.motionShowFramingGuide);
  const selectedBeatId = useStudio((s) => s.motionSelectedBeatId);
  const selectedTrackNodeId = useStudio((s) => s.motionSelectedTrackNodeId);
  const selection = useStudio((s) => s.selection);

  const [uiTick, setUiTick] = useState(0);
  const [showFrames, setShowFrames] = useState(false);
  const [recipeMenuOpen, setRecipeMenuOpen] = useState(false);
  const [recipeMenuPos, setRecipeMenuPos] = useState<{ left: number; bottom: number }>({ left: 16, bottom: 240 });
  const [timelineZoom, setTimelineZoom] = useState(1);
  const [dockWidth, setDockWidth] = useState(860);
  const [scrollViewportW, setScrollViewportW] = useState(860);
  const [draftPreset, setDraftPreset] = useState<MotionPreset>("tweet-16x9");
  const [draftBackdrop, setDraftBackdrop] = useState<MotionBackdrop>("obsidian");
  const [beatTitleDraft, setBeatTitleDraft] = useState<string>("");
  const [beatCaptionDraft, setBeatCaptionDraft] = useState<string>("");

  const dockRef = useRef<HTMLElement | null>(null);
  const recipeBtnRef = useRef<HTMLButtonElement | null>(null);
  const playheadRef = useRef<HTMLDivElement | null>(null);
  const rulerNeedleRef = useRef<HTMLDivElement | null>(null);
  const rulerRef = useRef<HTMLDivElement | null>(null);
  const laneScrollRef = useRef<HTMLDivElement | null>(null);
  const dragRef = useRef<DragOp | null>(null);
  const draftMotionRef = useRef<Motion | null>(null);
  const activeDragCleanupRef = useRef<(() => void) | null>(null);
  const skipBlurCommitRef = useRef(false);

  const activePreset: MotionPreset = motion?.preset ?? draftPreset;
  const activeBackdrop: MotionBackdrop = motion?.backdrop ?? draftBackdrop;
  const presetSpec = MOTION_PRESETS[activePreset];
  const durationS = motion?.durationS ?? presetSpec.defaultDurationS;
  const fps = presetSpec.fps;

  const compactToolbar = dockWidth < 830;
  const baseLanePx = Math.max(220, scrollViewportW - GUTTER_W - LANE_RIGHT_PAD);
  const laneWidthPx = Math.round(baseLanePx * timelineZoom);

  // Measure dock & timeline viewport width for responsive toolbar & pixel-locked zoom lanes
  useLayoutEffect(() => {
    const dockEl = dockRef.current;
    const scrollEl = laneScrollRef.current;
    const measure = () => {
      if (dockEl && dockEl.clientWidth > 0) setDockWidth(dockEl.clientWidth);
      if (scrollEl && scrollEl.clientWidth > 0) setScrollViewportW(scrollEl.clientWidth);
    };
    measure();
    const ro = new ResizeObserver(measure);
    if (dockEl) ro.observe(dockEl);
    if (scrollEl) ro.observe(scrollEl);
    return () => ro.disconnect();
  }, []);

  // Keep playbackStore synchronized with document motion parameters; pause immediately when motion disappears or dock unmounts!
  useEffect(() => {
    playbackStore.configure(durationS, fps, motion?.seamlessLoop ?? false);
  }, [durationS, fps, motion?.seamlessLoop]);

  useEffect(() => {
    if (!hasMotionContent) {
      playbackStore.pause();
    }
  }, [hasMotionContent]);

  useEffect(() => {
    return () => {
      playbackStore.pause();
      activeDragCleanupRef.current?.();
      activeDragCleanupRef.current = null;
      docStore.preview(null);
    };
  }, []);

  // Subscribe to throttled UI state (~15 Hz during play, immediate on pause/seek)
  useEffect(() => {
    return playbackStore.subscribeUi(() => setUiTick((n) => (n + 1) % 1e9));
  }, []);

  // Direct 60 Hz DOM playhead update (zero React re-renders!)
  const updatePlayheadDom = useCallback(
    (tSec: number) => {
      const pct = durationS > 0 ? clamp((tSec / durationS) * 100, 0, 100) : 0;
      const left = `${pct.toFixed(3)}%`;
      if (playheadRef.current) playheadRef.current.style.left = left;
      if (rulerNeedleRef.current) rulerNeedleRef.current.style.left = left;
    },
    [durationS],
  );

  useEffect(() => {
    updatePlayheadDom(playbackStore.getState().tSec);
    return playbackStore.subscribeFrame(updatePlayheadDom);
  }, [updatePlayheadDom, hasMotionContent, laneWidthPx]);

  // Portaled recipe popover positioning & outside-click/Escape dismiss
  useLayoutEffect(() => {
    if (!recipeMenuOpen || !recipeBtnRef.current) return;
    const updatePos = () => {
      const btn = recipeBtnRef.current;
      if (!btn) return;
      const rect = btn.getBoundingClientRect();
      const menuW = 280;
      const left = Math.max(12, Math.min(rect.left, window.innerWidth - menuW - 12));
      const bottom = Math.max(12, window.innerHeight - rect.top + 6);
      setRecipeMenuPos({ left, bottom });
    };
    updatePos();
    window.addEventListener("resize", updatePos);
    return () => window.removeEventListener("resize", updatePos);
  }, [recipeMenuOpen]);

  useEffect(() => {
    if (!recipeMenuOpen) return;
    const onDown = (e: PointerEvent) => {
      if (!(e.target as HTMLElement).closest("[data-recipe-menu], [data-recipe-trigger]")) setRecipeMenuOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        setRecipeMenuOpen(false);
      }
    };
    window.addEventListener("pointerdown", onDown, true);
    window.addEventListener("keydown", onKey, true);
    return () => {
      window.removeEventListener("pointerdown", onDown, true);
      window.removeEventListener("keydown", onKey, true);
    };
  }, [recipeMenuOpen]);

  // Read live playback snapshot for toolbar rendering (re-evaluates on uiTick)
  void uiTick;
  const pb = playbackStore.getState();
  const playing = pb.playing;
  const currentT = clamp(pb.tSec, 0, durationS);
  const currentFrame = Math.min(Math.max(0, Math.round(currentT * fps)), Math.max(0, Math.round(durationS * fps)));
  const totalFrames = Math.max(1, Math.round(durationS * fps));

  const presetOptions = useMemo<PickerOption<MotionPreset>[]>(
    () =>
      MOTION_PRESET_LIST.map((spec) => ({
        value: spec.preset,
        label: spec.label,
        badge: `${spec.widthPx}×${spec.heightPx}`,
        subtitle: `${spec.fps} fps · ${spec.defaultDurationS}s default`,
      })),
    [],
  );

  const selectedBeat = useMemo<MotionBeat | null>(
    () => (motion && selectedBeatId ? motion.beats.find((b) => b.id === selectedBeatId) ?? null : null),
    [motion, selectedBeatId],
  );

  // Sync draft fields ONLY from committed docStore.doc (never from live docSnap.preview!)
  const committedSelectedBeat = selectedBeatId
    ? docStore.doc.motion?.beats.find((b) => b.id === selectedBeatId) ?? null
    : null;

  useEffect(() => {
    if (docSnap.preview) return;
    setBeatTitleDraft(committedSelectedBeat?.title ?? "");
    setBeatCaptionDraft(committedSelectedBeat?.caption ?? "");
  }, [selectedBeatId, committedSelectedBeat?.title, committedSelectedBeat?.caption, docSnap.preview]);

  // Camera target options for selected beat editor
  const panels = useMemo(
    () =>
      Object.values(doc.nodes)
        .filter((n) => n.type === "group" && n.panel)
        .sort((a, b) =>
          compareUtf8(
            (a.type === "group" ? a.panel?.letter : "") ?? "",
            (b.type === "group" ? b.panel?.letter : "") ?? "",
          ),
        ),
    [doc.nodes],
  );

  const cameraTargetOptions = useMemo<PickerOption<string>[]>(() => {
    const opts: PickerOption<string>[] = [
      { value: "__fit__", label: "Fit Whole Figure", subtitle: "Full artboard contain framing" },
    ];
    for (const p of panels) {
      if (p.type === "group" && p.panel) {
        opts.push({ value: `panel:${p.id}`, label: `Panel ${p.panel.letter}`, subtitle: p.name });
      }
    }
    if (selection.length > 0) {
      opts.push({
        value: "__selection__",
        label: `Focus Selection (${selection.length})`,
        subtitle: "Frame currently selected objects",
      });
    }
    return opts;
  }, [panels, selection.length]);

  // --- Actions ---
  const applyRecipe = (recipeId: MotionRecipeId) => {
    playbackStore.pause();
    const generated = generateMotionRecipe(docStore.doc, recipeId, {
      preset: activePreset,
      backdrop: activeBackdrop,
      citation: docStore.doc.motion?.citation ?? null,
    });
    if (commitMotion(generated, `Auto-Animate: ${RECIPE_MENU.find((r) => r.id === recipeId)?.label ?? recipeId}`)) {
      playbackStore.configure(generated.durationS, MOTION_PRESETS[generated.preset].fps, generated.seamlessLoop);
      playbackStore.seek(0);
      studio.set({ motionSelectedBeatId: generated.beats[0]?.id ?? null, motionSelectedTrackNodeId: null });
      toast(
        `Applied ${RECIPE_MENU.find((r) => r.id === recipeId)?.label ?? recipeId} (${generated.beats.length} beats, ${generated.tracks.length} tracks).`,
      );
    }
    setRecipeMenuOpen(false);
  };

  const clearMotion = () => {
    playbackStore.stop();
    if (commitMotion(null, "Clear animation")) {
      studio.set({ motionSelectedBeatId: null, motionSelectedTrackNodeId: null });
      toast("Cleared animation timeline.");
    }
    setRecipeMenuOpen(false);
  };

  const changePreset = (nextPreset: MotionPreset) => {
    setDraftPreset(nextPreset);
    const nextSpec = MOTION_PRESETS[nextPreset];
    const base = docStore.doc.motion;
    if (!base) {
      setDraftBackdrop(nextSpec.defaultBackdrop);
      return;
    }
    commitMotion({ ...base, preset: nextPreset }, `Motion format: ${nextSpec.label}`);
  };

  const cycleBackdrop = () => {
    const idx = BACKDROPS.findIndex((b) => b.id === activeBackdrop);
    const nextBackdrop = BACKDROPS[(idx + 1) % BACKDROPS.length].id;
    setDraftBackdrop(nextBackdrop);
    const base = docStore.doc.motion;
    if (!base) return;
    commitMotion({ ...base, backdrop: nextBackdrop }, `Motion backdrop: ${nextBackdrop}`);
  };

  const toggleLoop = () => {
    const base = docStore.doc.motion;
    if (!base) {
      const created = createDefaultMotion(docStore.doc, activePreset);
      commitMotion({ ...created, backdrop: activeBackdrop, seamlessLoop: true }, "Enable motion loop");
      return;
    }
    const nextLoop = !base.seamlessLoop;
    commitMotion({ ...base, seamlessLoop: nextLoop }, nextLoop ? "Enable loop" : "Disable loop");
  };

  const addBeat = () => {
    playbackStore.pause();
    const base: Motion = docStore.doc.motion ?? {
      ...createDefaultMotion(docStore.doc, activePreset),
      backdrop: activeBackdrop,
      beats: [],
      tracks: [],
    };
    const sorted = [...base.beats].sort((a, b) => a.startS - b.startS);
    const lastEnd = sorted.length > 0 ? sorted[sorted.length - 1].endS : 0;
    if (120 - lastEnd < 0.25) {
      toast("Timeline reached the 120 s maximum duration.", "warn");
      return;
    }
    const startS = round6(lastEnd);
    const endS = round6(Math.min(120, startS + 3.0));
    const nextDurationS = round6(Math.max(base.durationS, endS));

    const existingIds = new Set(sorted.map((b) => b.id));
    let n = sorted.length + 1;
    let beatId = `beat-${n}`;
    while (existingIds.has(beatId)) {
      n++;
      beatId = `beat-${n}`;
    }

    const pm = parentMap(doc);
    let cam: [number, number, number] | null = null;
    let spotlight: MotionBeat["spotlight"] = null;
    const validSel = [...new Set(selection.filter((id) => Boolean(doc.nodes[id])))];
    if (validSel.length > 0) {
      let box: Box | null = null;
      for (const id of validSel) {
        const b = worldBounds(doc, id, pm);
        if (b) box = box ? union(box, b) : b;
      }
      if (box) cam = cameraForBox(doc, box, base.preset);
      spotlight = { nodeIds: validSel, dimOpacity: 0.28 };
    }

    const newBeat: MotionBeat = {
      id: beatId,
      title: `Beat ${n}`,
      caption: sanitizePlain(`Step ${n} · ${doc.title}`, 180),
      startS,
      endS,
      camera: cam,
      spotlight,
    };

    const next: Motion = {
      ...base,
      durationS: nextDurationS,
      beats: [...sorted, newBeat],
    };
    if (commitMotion(next, `Add ${newBeat.title}`)) {
      studio.set({ motionSelectedBeatId: newBeat.id, motionSelectedTrackNodeId: null });
      playbackStore.configure(next.durationS, MOTION_PRESETS[next.preset].fps, next.seamlessLoop);
      playbackStore.seek(newBeat.startS);
    }
  };

  const deleteSelectedBeat = () => {
    const base = docStore.doc.motion;
    if (!base || !selectedBeatId) return;
    const next = removeBeatFromMotion(base, selectedBeatId);
    if (commitMotion(next, "Delete beat")) {
      studio.set({ motionSelectedBeatId: next.beats[next.beats.length - 1]?.id ?? null });
      dockRef.current?.focus({ preventScroll: true });
    }
  };

  const previewSelectedBeat = (patch: Partial<MotionBeat>) => {
    const base = docStore.doc.motion;
    if (!base || !selectedBeatId) return;
    const nextBeats = base.beats.map((b) => (b.id === selectedBeatId ? { ...b, ...patch } : b));
    docStore.preview([{ op: "motion", motion: { ...base, beats: nextBeats } }]);
  };

  const updateSelectedBeat = (patch: Partial<MotionBeat>, label: string) => {
    const base = docStore.doc.motion;
    if (!base || !selectedBeatId) return;
    docStore.preview(null);
    const nextBeats = base.beats.map((b) => (b.id === selectedBeatId ? { ...b, ...patch } : b));
    commitMotion({ ...base, beats: nextBeats }, label);
  };

  const applyBeatCameraChoice = (choice: string) => {
    const base = docStore.doc.motion;
    if (!base || !selectedBeat) return;
    if (choice === "__fit__") {
      updateSelectedBeat({ camera: null }, "Set beat camera: Fit");
      return;
    }
    const pm = parentMap(doc);
    if (choice === "__selection__") {
      let box: Box | null = null;
      for (const id of selection) {
        const b = worldBounds(doc, id, pm);
        if (b) box = box ? union(box, b) : b;
      }
      if (box) updateSelectedBeat({ camera: cameraForBox(doc, box, base.preset) }, "Set beat camera: Selection");
      return;
    }
    if (choice.startsWith("panel:")) {
      const pid = choice.slice(6);
      const b = worldBounds(doc, pid, pm);
      if (b) updateSelectedBeat({ camera: cameraForBox(doc, b, base.preset) }, "Set beat camera: Panel");
    }
  };

  const toggleBeatSpotlight = () => {
    if (!selectedBeat) return;
    const validSel = [...new Set(selection.filter((id) => Boolean(doc.nodes[id])))];
    if (validSel.length > 0) {
      if (selectedBeat.spotlight && sameIdSet(selectedBeat.spotlight.nodeIds, validSel)) {
        updateSelectedBeat({ spotlight: null }, "Clear beat spotlight");
      } else {
        updateSelectedBeat({ spotlight: { nodeIds: validSel, dimOpacity: 0.26 } }, "Spotlight selected nodes");
      }
    } else if (selectedBeat.spotlight) {
      updateSelectedBeat({ spotlight: null }, "Clear beat spotlight");
    } else {
      toast("Select one or more objects on canvas to spotlight them in this beat.", "info");
    }
  };

  const addTrackForSelectedNode = () => {
    const nodeId = selection.find((id) => Boolean(doc.nodes[id]));
    if (!nodeId) return;
    const node = doc.nodes[nodeId];
    const base: Motion = docStore.doc.motion ?? {
      ...createDefaultMotion(docStore.doc, activePreset),
      backdrop: activeBackdrop,
      beats: [],
      tracks: [],
    };
    const desiredDur =
      node.type === "connector" || node.type === "parametric_membrane" || node.type === "parametric_dna" ? 0.9 : 0.7;
    const dur = round6(Math.max(0.1, Math.min(desiredDur, base.durationS)));
    const startS = round6(clamp(currentT, 0, Math.max(0, base.durationS - dur)));
    // Respect scale_bar transform ban in both Rust & TS validators (fade_in only, never scale_pop/slide_in!)
    const action: MotionAction =
      node.type === "connector"
        ? { kind: "draw_connector", startS, durationS: dur, easing: "ease_out" }
        : node.type === "parametric_membrane" || node.type === "parametric_dna"
          ? { kind: "reveal", startS, durationS: dur, easing: "ease_out" }
          : node.type === "scale_bar"
            ? { kind: "fade_in", startS, durationS: dur, easing: "ease_out" }
            : { kind: "scale_pop", fromScale: 0.85, startS, durationS: dur, easing: "spring" };

    const existing = base.tracks.find((tr) => tr.nodeId === nodeId);
    let nextTracks: NodeTrack[];
    if (existing) {
      const actions = [...existing.actions, action].sort((a, b) => a.startS - b.startS || compareUtf8(a.kind, b.kind));
      nextTracks = base.tracks.map((tr) => (tr.nodeId === nodeId ? { ...tr, actions } : tr));
    } else {
      nextTracks = [...base.tracks, { nodeId, actions: [action] }].sort((a, b) => compareUtf8(a.nodeId, b.nodeId));
    }
    if (commitMotion({ ...base, tracks: nextTracks }, `Animate ${node.name}`)) {
      studio.set({ motionSelectedTrackNodeId: nodeId });
    }
  };

  const deleteTrack = (nodeId: Id) => {
    const base = docStore.doc.motion;
    if (!base) return;
    const nextTracks = base.tracks.filter((tr) => tr.nodeId !== nodeId);
    if (commitMotion({ ...base, tracks: nextTracks }, "Remove animation track")) {
      const curSel = studio.get().selection;
      studio.set({
        motionSelectedTrackNodeId: selectedTrackNodeId === nodeId ? null : selectedTrackNodeId,
        selection: curSel.includes(nodeId) ? curSel.filter((id) => id !== nodeId) : curSel,
      });
      dockRef.current?.focus({ preventScroll: true });
    }
  };

  // --- Ruler Scrubbing ---
  const seekFromClientX = useCallback(
    (clientX: number) => {
      const el = rulerRef.current;
      if (!el || durationS <= 0) return;
      const rect = el.getBoundingClientRect();
      if (rect.width <= 0) return;
      const ratio = clamp((clientX - rect.left) / rect.width, 0, 1);
      playbackStore.seek(round3(ratio * durationS));
    },
    [durationS],
  );

  const onRulerPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0) return;
    e.preventDefault();
    dockRef.current?.focus({ preventScroll: true });
    const el = e.currentTarget;
    el.setPointerCapture(e.pointerId);
    playbackStore.pause();
    seekFromClientX(e.clientX);

    const onMove = (ev: PointerEvent) => seekFromClientX(ev.clientX);
    const cleanup = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", cleanup);
      window.removeEventListener("pointercancel", cleanup);
      activeDragCleanupRef.current = null;
      try {
        el.releasePointerCapture(e.pointerId);
      } catch {
        /* ignore */
      }
    };
    activeDragCleanupRef.current?.();
    activeDragCleanupRef.current = cleanup;
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", cleanup);
    window.addEventListener("pointercancel", cleanup);
  };

  // --- Pointer-capture Drag-to-Retime (Beats & Node Actions) ---
  // Focuses target FIRST so any active Beat Title/Caption input blurs & commits before reading `orig`!
  const startTimelineDrag = (e: React.PointerEvent<HTMLElement>, spec: DragSpec) => {
    if (e.button !== 0) return;
    e.preventDefault();
    e.stopPropagation();
    e.currentTarget.focus({ preventScroll: true });
    const orig = docStore.doc.motion;
    if (!orig) return;
    playbackStore.pause();
    const target = e.currentTarget;
    target.setPointerCapture(e.pointerId);
    dragRef.current = { ...spec, orig };
    draftMotionRef.current = null;
    let moved = false;

    const onMove = (ev: PointerEvent) => {
      const cur = dragRef.current;
      if (!cur || cur.laneW <= 0) return;
      if (!moved && Math.abs(ev.clientX - cur.startX) < 3) return;
      moved = true;
      const dtRaw = ((ev.clientX - cur.startX) / cur.laneW) * cur.orig.durationS;
      const snapStep = ev.altKey ? 0.02 : 0.1;
      const snapVal = (v: number) => round6(Math.round(v / snapStep) * snapStep);

      if (cur.kind === "beat") {
        const idx = cur.orig.beats.findIndex((b) => b.id === cur.beatId);
        if (idx < 0) return;
        const beat = cur.orig.beats[idx];
        const prevEnd = idx > 0 ? cur.orig.beats[idx - 1].endS : 0;
        const isLast = idx === cur.orig.beats.length - 1;
        const nextStart = !isLast ? cur.orig.beats[idx + 1].startS : 120;
        const minDur = 0.25;

        let newStart = beat.startS;
        let newEnd = beat.endS;
        let newDurationS = cur.orig.durationS;

        if (cur.edge === "move") {
          const span = round6(beat.endS - beat.startS);
          const maxStart = Math.max(prevEnd, round6((isLast ? cur.orig.durationS : nextStart) - span));
          newStart = clamp(snapVal(beat.startS + dtRaw), prevEnd, maxStart);
          newEnd = round6(Math.min(isLast ? cur.orig.durationS : nextStart, newStart + span));
        } else if (cur.edge === "left") {
          newStart = clamp(snapVal(beat.startS + dtRaw), prevEnd, round6(beat.endS - minDur));
        } else {
          // Right handle: allow last beat to extend durationS up to 120 s, OR shrink cleanly down to max track end
          const maxEnd = isLast ? 120 : nextStart;
          newEnd = clamp(snapVal(beat.endS + dtRaw), round6(beat.startS + minDur), maxEnd);
          if (isLast) {
            const maxTrackEnd = computeContentEndS([], cur.orig.tracks);
            newDurationS = round6(Math.max(1.0, newEnd, maxTrackEnd));
          } else if (newEnd > newDurationS) {
            newDurationS = newEnd;
          }
        }

        const nextBeats = cur.orig.beats.map((b, i) =>
          i === idx ? { ...b, startS: round6(newStart), endS: round6(newEnd) } : b,
        );
        const draft: Motion = { ...cur.orig, durationS: round6(newDurationS), beats: nextBeats };
        draftMotionRef.current = draft;
        docStore.preview([{ op: "motion", motion: draft }]);
      } else {
        const tr = cur.orig.tracks.find((t) => t.nodeId === cur.nodeId);
        if (!tr || !tr.actions[cur.actionIdx]) return;
        const act = tr.actions[cur.actionIdx];
        const maxAvail = Math.max(0.05, round6(cur.orig.durationS - act.startS));
        const minDur = Math.min(0.15, maxAvail);
        let newStart = act.startS;
        let newDur = act.durationS;

        if (cur.edge === "move") {
          newStart = clamp(snapVal(act.startS + dtRaw), 0, Math.max(0, round6(cur.orig.durationS - act.durationS)));
        } else if (cur.edge === "left") {
          const fixedEnd = round6(act.startS + act.durationS);
          newStart = clamp(snapVal(act.startS + dtRaw), 0, Math.max(0, round6(fixedEnd - minDur)));
          newDur = round6(fixedEnd - newStart);
        } else {
          newDur = clamp(snapVal(act.durationS + dtRaw), minDur, maxAvail);
        }

        const nextActions = tr.actions
          .map((a, i) => (i === cur.actionIdx ? { ...a, startS: round6(newStart), durationS: round6(newDur) } : a))
          .sort((a, b) => a.startS - b.startS || compareUtf8(a.kind, b.kind));
        const nextTracks = cur.orig.tracks.map((t) => (t.nodeId === cur.nodeId ? { ...t, actions: nextActions } : t));
        const draft: Motion = { ...cur.orig, tracks: nextTracks };
        draftMotionRef.current = draft;
        docStore.preview([{ op: "motion", motion: draft }]);
      }
    };

    const cleanup = (commitDraft: boolean) => {
      const draft = draftMotionRef.current;
      dragRef.current = null;
      draftMotionRef.current = null;
      activeDragCleanupRef.current = null;
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onCancel);
      try {
        target.releasePointerCapture(e.pointerId);
      } catch {
        /* ignore */
      }
      if (commitDraft && draft) {
        docStore.preview(null);
        commitMotion(draft, spec.kind === "beat" ? "Retime beat" : "Retime animation track");
      } else {
        docStore.preview(null);
      }
    };

    const onUp = () => cleanup(true);
    const onCancel = () => cleanup(false);

    activeDragCleanupRef.current?.();
    activeDragCleanupRef.current = () => cleanup(false);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onCancel);
  };

  // Ruler tick marks
  const ticks = useMemo(() => {
    const step = durationS <= 10 ? 1 : durationS <= 30 ? 2 : durationS <= 60 ? 5 : 10;
    const out: { sec: number; pct: number }[] = [];
    for (let s = 0; s <= durationS + 1e-6; s += step) {
      out.push({ sec: s, pct: (s / durationS) * 100 });
    }
    return out;
  }, [durationS]);

  const unannotatedSelId = useMemo(() => {
    if (!selection.length) return null;
    const tracked = new Set((motion?.tracks ?? []).map((t) => t.nodeId));
    return (
      selection.find(
        (id) => Boolean(doc.nodes[id]) && !tracked.has(id) && (hasPose(doc.nodes[id]) || doc.nodes[id].type === "connector"),
      ) ?? null
    );
  }, [selection, motion?.tracks, doc.nodes]);

  const backdropMeta = BACKDROPS.find((b) => b.id === activeBackdrop) ?? BACKDROPS[0];

  return (
    <section
      ref={dockRef}
      tabIndex={-1}
      className="motion-dock"
      data-testid="motion-dock"
      aria-label="Motion Studio Timeline"
      style={{ height: `${height}px` }}
    >
      <DockResizeSash height={height} onChange={(next) => studio.set({ motionDockHeight: next })} />

      {/* Top Transport & Action Bar (36 px, condenses cleanly on 1024..1366 px viewports) */}
      <div className={`motion-toolbar ${compactToolbar ? "compact" : ""}`} role="toolbar" aria-label="Motion transport and authoring">
        <div className="motion-cluster">
          <button
            type="button"
            className="icon xs"
            data-testid="motion-rewind-btn"
            aria-label="Rewind to start"
            title="Rewind to 0.0s (Home)"
            onClick={() => playbackStore.stop()}
          >
            <SkipBack size={13} />
          </button>
          <RichTooltip id="motion-play" placement="top" disabledReason={!hasMotionContent ? "Choose an Auto-Animate recipe or add a beat first" : undefined}>
            <button
              type="button"
              className={`icon xs motion-play-btn ${playing ? "active" : ""}`}
              data-testid="motion-play-btn"
              aria-label={playing ? "Pause animation" : "Play animation"}
              aria-pressed={playing}
              disabled={!hasMotionContent}
              onClick={() => playbackStore.togglePlay()}
            >
              {playing ? <Pause size={13} /> : <Play size={13} />}
            </button>
          </RichTooltip>
          <RichTooltip id="motion-timecode" placement="top">
            <button
              type="button"
              className="motion-timecode mono"
              data-testid="motion-timecode"
              onClick={() => setShowFrames((v) => !v)}
            >
              {showFrames
                ? `F ${String(currentFrame).padStart(3, "0")} / ${totalFrames}`
                : `${formatTimecode(currentT)} / ${formatTimecode(durationS)}`}
            </button>
          </RichTooltip>
          <RichTooltip id="motion-loop" placement="top">
            <button
              type="button"
              className={`icon xs ${motion?.seamlessLoop ? "active" : ""}`}
              data-testid="motion-loop-btn"
              aria-label="Toggle seamless loop"
              aria-pressed={Boolean(motion?.seamlessLoop)}
              onClick={toggleLoop}
            >
              <Repeat size={13} />
            </button>
          </RichTooltip>
        </div>

        <i className="divider" />

        <div className="motion-cluster">
          <Picker
            ariaLabel="Motion format preset"
            triggerTestId="motion-format-picker"
            value={activePreset}
            options={presetOptions}
            onChange={changePreset}
            className="motion-format-picker"
            renderTriggerValue={(opt) => (
              <span className="motion-picker-val">
                <span className="truncate">{opt?.label ?? presetSpec.label}</span>
              </span>
            )}
          />
          <RichTooltip id="motion-framing" placement="top">
            <button
              type="button"
              className={`icon xs ${showFramingGuide ? "active" : ""}`}
              data-testid="motion-framing-btn"
              aria-label="Toggle broadcast framing guide"
              aria-pressed={showFramingGuide}
              onClick={() => studio.set({ motionShowFramingGuide: !showFramingGuide })}
            >
              <Crop size={13} />
            </button>
          </RichTooltip>
          <RichTooltip id="motion-dark-slide" placement="top">
            <button
              type="button"
              className="motion-backdrop-btn xs"
              data-testid="motion-backdrop-btn"
              aria-label={`Motion backdrop: ${backdropMeta.label}`}
              onClick={cycleBackdrop}
            >
              <span className="swatch-mini" style={{ background: backdropMeta.swatch }} />
              {!compactToolbar && (
                <span className="motion-backdrop-label">
                  {backdropMeta.id === "warm-desk" ? "Desk" : backdropMeta.id === "paper" ? "Paper" : "Dark"}
                </span>
              )}
            </button>
          </RichTooltip>
        </div>

        <i className="divider" />

        <div className="motion-cluster motion-cluster-right">
          <RichTooltip id="motion-auto-animate" placement="top">
            <button
              ref={recipeBtnRef}
              type="button"
              className="secondary xs"
              data-recipe-trigger=""
              data-testid="motion-recipes-btn"
              aria-haspopup="menu"
              aria-expanded={recipeMenuOpen}
              onClick={() => setRecipeMenuOpen((o) => !o)}
            >
              <Wand2 size={12} />
              <span>{compactToolbar ? "Auto" : "Auto-Animate"}</span>
              <ChevronDown size={11} />
            </button>
          </RichTooltip>

          <RichTooltip id="motion-ai-animate" placement="top">
            <button
              type="button"
              className="secondary xs"
              data-testid="motion-ai-animate-btn"
              onClick={() => {
                const prefill = buildAnimatePrefillPrompt(docStore.doc, {
                  preset: activePreset,
                  durationS,
                  seamlessLoop: motion?.seamlessLoop ?? false,
                  backdrop: activeBackdrop,
                });
                openAnimateCopilot(prefill);
              }}
            >
              <Terminal size={12} />
              <span>{compactToolbar ? "AI…" : "AI Animate…"}</span>
            </button>
          </RichTooltip>

          <RichTooltip id="motion-export" placement="top">
            <button
              type="button"
              className="primary xs"
              data-testid="motion-export-btn"
              onClick={() => {
                playbackStore.pause();
                studio.set({ motionExportOpen: true });
              }}
            >
              <Film size={12} />
              <span>{compactToolbar ? "Export" : "Export Video…"}</span>
            </button>
          </RichTooltip>

          <button
            type="button"
            className="icon xs"
            data-testid="motion-close-btn"
            aria-label="Close Motion Studio Timeline"
            title="Close Motion Timeline"
            onClick={() => toggleMotionDock(false)}
          >
            <X size={13} />
          </button>
        </div>
      </div>

      {/* Portaled Auto-Animate Recipe Menu (never clips inside .stage-column on short viewports!) */}
      {recipeMenuOpen &&
        createPortal(
          <div
            className="menu"
            role="menu"
            aria-label="Auto-Animate recipes"
            data-recipe-menu=""
            style={{
              position: "fixed",
              top: "auto",
              right: "auto",
              left: recipeMenuPos.left,
              bottom: recipeMenuPos.bottom,
              width: 280,
              zIndex: 96,
            }}
          >
            <div className="menu-heading">Zero-AI Instant Recipes</div>
            {RECIPE_MENU.map((r) => (
              <button
                key={r.id}
                type="button"
                role="menuitem"
                data-testid={`recipe-${r.id}`}
                onClick={() => applyRecipe(r.id)}
              >
                <Sparkles size={13} />
                <div className="grow" style={{ minWidth: 0 }}>
                  <div style={{ fontWeight: 500, fontSize: 12 }}>{r.label}</div>
                  <small>{r.desc}</small>
                </div>
              </button>
            ))}
            <hr />
            <button
              type="button"
              role="menuitem"
              data-testid="recipe-clear"
              disabled={!motion}
              onClick={clearMotion}
            >
              <Trash2 size={13} />
              <span className="grow">Clear Animation</span>
            </button>
          </div>,
          document.body,
        )}

      {/* Inline Selected Beat Editor Strip (28 px, shown when a beat is selected) */}
      {selectedBeat && (
        <div className={`motion-beat-editor ${dockWidth < 500 ? "compact" : ""}`} data-testid="motion-beat-editor">
          <span className="tag accent mono">
            {selectedBeat.startS.toFixed(1)}s–{selectedBeat.endS.toFixed(1)}s
          </span>
          <input
            type="text"
            className="motion-inline-input title"
            aria-label="Beat title"
            data-testid="motion-beat-title-input"
            value={beatTitleDraft}
            maxLength={80}
            placeholder="Beat title…"
            onKeyDown={(e) => {
              e.stopPropagation();
              if (e.key === "Enter") (e.target as HTMLInputElement).blur();
              if (e.key === "Escape") {
                const committed = docStore.doc.motion?.beats.find((b) => b.id === selectedBeat.id);
                skipBlurCommitRef.current = true;
                docStore.preview(null);
                setBeatTitleDraft(committed?.title ?? "");
                (e.target as HTMLInputElement).blur();
              }
            }}
            onChange={(e) => {
              const clean = sanitizePlain(e.target.value, 80);
              setBeatTitleDraft(clean);
              previewSelectedBeat({ title: clean });
            }}
            onBlur={() => {
              if (skipBlurCommitRef.current) {
                skipBlurCommitRef.current = false;
                return;
              }
              const committed = docStore.doc.motion?.beats.find((b) => b.id === selectedBeat.id);
              const clean = sanitizePlain(beatTitleDraft, 80);
              if (committed && clean !== committed.title) updateSelectedBeat({ title: clean }, "Edit beat title");
              else docStore.preview(null);
            }}
          />
          <input
            type="text"
            className="motion-inline-input grow"
            aria-label="Beat caption"
            data-testid="motion-beat-caption-input"
            value={beatCaptionDraft}
            maxLength={180}
            placeholder="Lower-third scientific caption…"
            onKeyDown={(e) => {
              e.stopPropagation();
              if (e.key === "Enter") (e.target as HTMLInputElement).blur();
              if (e.key === "Escape") {
                const committed = docStore.doc.motion?.beats.find((b) => b.id === selectedBeat.id);
                skipBlurCommitRef.current = true;
                docStore.preview(null);
                setBeatCaptionDraft(committed?.caption ?? "");
                (e.target as HTMLInputElement).blur();
              }
            }}
            onChange={(e) => {
              const clean = sanitizePlain(e.target.value, 180);
              setBeatCaptionDraft(clean);
              previewSelectedBeat({ caption: clean });
            }}
            onBlur={() => {
              if (skipBlurCommitRef.current) {
                skipBlurCommitRef.current = false;
                return;
              }
              const committed = docStore.doc.motion?.beats.find((b) => b.id === selectedBeat.id);
              const clean = sanitizePlain(beatCaptionDraft, 180);
              if (committed && clean !== committed.caption) updateSelectedBeat({ caption: clean }, "Edit beat caption");
              else docStore.preview(null);
            }}
          />
          <Picker
            ariaLabel="Beat camera target"
            triggerTestId="motion-beat-camera-picker"
            value={selectedBeat.camera ? "__custom__" : "__fit__"}
            options={
              selectedBeat.camera
                ? [
                    { value: "__custom__", label: `Cam ${selectedBeat.camera[2].toFixed(1)}×` },
                    ...cameraTargetOptions,
                  ]
                : cameraTargetOptions
            }
            onChange={applyBeatCameraChoice}
            className="motion-cam-picker"
          />
          <button
            type="button"
            className={`secondary xs ${selectedBeat.spotlight ? "active" : ""}`}
            data-testid="motion-beat-spotlight-btn"
            title={
              selection.length > 0
                ? selectedBeat.spotlight && sameIdSet(selectedBeat.spotlight.nodeIds, selection)
                  ? "Clear beat spotlight"
                  : `Spotlight ${selection.length} selected object(s)`
                : selectedBeat.spotlight
                  ? "Clear spotlight"
                  : "Select canvas objects to spotlight"
            }
            onClick={toggleBeatSpotlight}
          >
            <Crosshair size={12} />
            {dockWidth >= 460 && (
              <span>{selectedBeat.spotlight ? `Spot (${selectedBeat.spotlight.nodeIds.length})` : "Spotlight"}</span>
            )}
          </button>
          <button
            type="button"
            className="icon xs motion-delete-btn"
            data-testid="motion-delete-beat-btn"
            aria-label="Delete selected beat"
            title="Delete selected beat"
            onClick={deleteSelectedBeat}
          >
            <Trash2 size={12} />
          </button>
        </div>
      )}

      {/* Unified Scrollable Timeline Grid (Sticky Ruler + Sticky Left Gutter + Pixel-Locked Lanes) */}
      <div className="motion-timeline">
        <div className="motion-tracks-wrap" ref={laneScrollRef}>
          <div className="motion-tracks-inner" style={{ width: `${GUTTER_W + laneWidthPx + LANE_RIGHT_PAD}px` }}>
            {/* Sticky Ruler Row (scrolls horizontally in lockstep with lanes!) */}
            <div className="motion-ruler-row">
              <div className="motion-gutter motion-gutter-head">
                <button
                  type="button"
                  className="secondary xs"
                  data-testid="motion-add-beat-btn"
                  title="Add a new narrative beat"
                  onClick={addBeat}
                >
                  <Plus size={11} />
                  <span>Beat</span>
                </button>
                <div className="motion-zoom-ctl" aria-label="Timeline zoom">
                  <button
                    type="button"
                    className="icon xs"
                    aria-label="Zoom out timeline"
                    disabled={timelineZoom <= 1}
                    onClick={() => setTimelineZoom((z) => Math.max(1, round3(z / 1.4)))}
                  >
                    <Minus size={10} />
                  </button>
                  <button
                    type="button"
                    className="motion-zoom-fit mono"
                    title="Fit full duration"
                    onClick={() => setTimelineZoom(1)}
                  >
                    {timelineZoom === 1 ? "Fit" : `${timelineZoom.toFixed(1)}×`}
                  </button>
                  <button
                    type="button"
                    className="icon xs"
                    aria-label="Zoom in timeline"
                    disabled={timelineZoom >= 4}
                    onClick={() => setTimelineZoom((z) => Math.min(4, round3(z * 1.4)))}
                  >
                    <Plus size={10} />
                  </button>
                </div>
              </div>

              <div
                ref={rulerRef}
                className="motion-ruler"
                data-testid="motion-ruler"
                style={{ width: `${laneWidthPx}px` }}
                onPointerDown={onRulerPointerDown}
              >
                {ticks.map((tk) => (
                  <div key={tk.sec} className="motion-tick" style={{ left: `${tk.pct}%` }}>
                    <span className="motion-tick-label mono">{tk.sec}s</span>
                  </div>
                ))}
                <div ref={rulerNeedleRef} className="motion-playhead-cap" aria-hidden="true" />
              </div>
            </div>

            {!hasMotionContent ? (
              <div className="motion-empty-state" data-testid="motion-empty-state" style={{ width: `${scrollViewportW}px` }}>
                <div className="motion-empty-copy">
                  <strong>Bring “{doc.title}” to life</strong>
                  <small>
                    Pick a 1-click zero-AI recipe, add beats manually, or use your own AI CLI subscription.
                  </small>
                </div>
                <div className="motion-empty-chips">
                  {RECIPE_MENU.map((r) => (
                    <button key={r.id} type="button" className="secondary xs" onClick={() => applyRecipe(r.id)}>
                      <Wand2 size={11} />
                      <span>{r.label}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="motion-lanes-body">
                {/* Playhead vertical line across all lanes (exact pixel width match to ruler!) */}
                <div className="motion-playhead-layer" aria-hidden="true">
                  <div className="motion-playhead-offset" style={{ width: `${laneWidthPx}px` }}>
                    <div ref={playheadRef} className="motion-playhead-line" data-testid="motion-playhead" />
                  </div>
                </div>

                {/* Pinned Beats & Camera Row */}
                <div className="motion-lane-row motion-beats-row">
                  <div className="motion-gutter">
                    <Camera size={12} className="muted" />
                    <span className="truncate">Beats &amp; Cam</span>
                    <span className="motion-count mono">{motion!.beats.length}</span>
                  </div>
                  <div className="motion-lane" style={{ width: `${laneWidthPx}px` }}>
                    {motion!.beats.map((beat, idx) => {
                      const leftPct = (beat.startS / durationS) * 100;
                      const widthPct = Math.max(1.5, ((beat.endS - beat.startS) / durationS) * 100);
                      const isSel = selectedBeatId === beat.id;
                      return (
                        <div
                          key={beat.id}
                          tabIndex={-1}
                          className={`motion-bar beat-bar ${isSel ? "selected" : ""}`}
                          data-testid="motion-beat-bar"
                          data-beat-id={beat.id}
                          style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                          title={`${beat.title} (${beat.startS.toFixed(1)}s–${beat.endS.toFixed(1)}s)${beat.caption ? ` — ${beat.caption}` : ""}`}
                          onPointerDown={(e) => {
                            studio.set({ motionSelectedBeatId: beat.id, motionSelectedTrackNodeId: null });
                            const laneEl = e.currentTarget.parentElement;
                            if (!laneEl) return;
                            startTimelineDrag(e, {
                              kind: "beat",
                              beatId: beat.id,
                              edge: "move",
                              startX: e.clientX,
                              laneW: laneEl.getBoundingClientRect().width,
                            });
                          }}
                        >
                          <div
                            tabIndex={-1}
                            className="motion-bar-handle left"
                            data-testid="motion-beat-handle-left"
                            onPointerDown={(e) => {
                              studio.set({ motionSelectedBeatId: beat.id, motionSelectedTrackNodeId: null });
                              const laneEl = e.currentTarget.parentElement?.parentElement;
                              if (!laneEl) return;
                              startTimelineDrag(e, {
                                kind: "beat",
                                beatId: beat.id,
                                edge: "left",
                                startX: e.clientX,
                                laneW: laneEl.getBoundingClientRect().width,
                              });
                            }}
                          />
                          <span className="motion-bar-label truncate">
                            <span className="mono opacity-70">{idx + 1}</span> {beat.title}
                          </span>
                          {beat.spotlight && <Focus size={10} className="motion-bar-icon accent" />}
                          <div
                            tabIndex={-1}
                            className="motion-bar-handle right"
                            data-testid="motion-beat-handle-right"
                            onPointerDown={(e) => {
                              studio.set({ motionSelectedBeatId: beat.id, motionSelectedTrackNodeId: null });
                              const laneEl = e.currentTarget.parentElement?.parentElement;
                              if (!laneEl) return;
                              startTimelineDrag(e, {
                                kind: "beat",
                                beatId: beat.id,
                                edge: "right",
                                startX: e.clientX,
                                laneW: laneEl.getBoundingClientRect().width,
                              });
                            }}
                          />
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Scrollable Node Keyframe Track Rows */}
                {motion!.tracks.map((track) => {
                  const node = doc.nodes[track.nodeId];
                  const isSel = selectedTrackNodeId === track.nodeId || selection.includes(track.nodeId);
                  return (
                    <div key={track.nodeId} className={`motion-lane-row ${isSel ? "selected" : ""}`}>
                      <div
                        tabIndex={-1}
                        className="motion-gutter motion-track-gutter"
                        data-testid="motion-track-gutter"
                        data-node-id={track.nodeId}
                        onPointerDown={(e) => {
                          e.currentTarget.focus({ preventScroll: true });
                        }}
                        onClick={() =>
                          studio.set({
                            selection: node ? [track.nodeId] : [],
                            motionSelectedTrackNodeId: track.nodeId,
                            motionSelectedBeatId: null,
                          })
                        }
                      >
                        <NodeGlyph node={node} />
                        <span className="truncate grow" title={node?.name ?? track.nodeId}>
                          {node?.name ?? track.nodeId}
                        </span>
                        <button
                          type="button"
                          className="icon xs motion-track-remove"
                          aria-label={`Remove track for ${node?.name ?? track.nodeId}`}
                          title="Remove track"
                          onClick={(e) => {
                            e.stopPropagation();
                            deleteTrack(track.nodeId);
                          }}
                        >
                          <X size={10} />
                        </button>
                      </div>
                      <div className="motion-lane" style={{ width: `${laneWidthPx}px` }}>
                        {track.actions.map((act, actionIdx) => {
                          const leftPct = (act.startS / durationS) * 100;
                          const widthPct = Math.max(1.5, (act.durationS / durationS) * 100);
                          const fam = actionFamily(act.kind);
                          return (
                            <div
                              key={`${track.nodeId}-${actionIdx}-${act.kind}`}
                              tabIndex={-1}
                              className={`motion-bar action-bar fam-${fam} ${isSel ? "selected" : ""}`}
                              data-testid="motion-track-bar"
                              data-node-id={track.nodeId}
                              style={{ left: `${leftPct}%`, width: `${widthPct}%` }}
                              title={`${actionLabel(act)} (${act.startS.toFixed(2)}s, ${act.durationS.toFixed(2)}s, ${act.easing})`}
                              onPointerDown={(e) => {
                                studio.set({
                                  selection: node ? [track.nodeId] : [],
                                  motionSelectedTrackNodeId: track.nodeId,
                                  motionSelectedBeatId: null,
                                });
                                const laneEl = e.currentTarget.parentElement;
                                if (!laneEl) return;
                                startTimelineDrag(e, {
                                  kind: "action",
                                  nodeId: track.nodeId,
                                  actionIdx,
                                  edge: "move",
                                  startX: e.clientX,
                                  laneW: laneEl.getBoundingClientRect().width,
                                });
                              }}
                            >
                              <div
                                tabIndex={-1}
                                className="motion-bar-handle left"
                                onPointerDown={(e) => {
                                  studio.set({
                                    selection: node ? [track.nodeId] : [],
                                    motionSelectedTrackNodeId: track.nodeId,
                                    motionSelectedBeatId: null,
                                  });
                                  const laneEl = e.currentTarget.parentElement?.parentElement;
                                  if (!laneEl) return;
                                  startTimelineDrag(e, {
                                    kind: "action",
                                    nodeId: track.nodeId,
                                    actionIdx,
                                    edge: "left",
                                    startX: e.clientX,
                                    laneW: laneEl.getBoundingClientRect().width,
                                  });
                                }}
                              />
                              <span className="motion-bar-label truncate">
                                {actionLabel(act)} <span className="mono opacity-70">{act.durationS.toFixed(1)}s</span>
                              </span>
                              <div
                                tabIndex={-1}
                                className="motion-bar-handle right"
                                onPointerDown={(e) => {
                                  studio.set({
                                    selection: node ? [track.nodeId] : [],
                                    motionSelectedTrackNodeId: track.nodeId,
                                    motionSelectedBeatId: null,
                                  });
                                  const laneEl = e.currentTarget.parentElement?.parentElement;
                                  if (!laneEl) return;
                                  startTimelineDrag(e, {
                                    kind: "action",
                                    nodeId: track.nodeId,
                                    actionIdx,
                                    edge: "right",
                                    startX: e.clientX,
                                    laneW: laneEl.getBoundingClientRect().width,
                                  });
                                }}
                              />
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  );
                })}

                {/* Quick +Track row when a canvas node is selected and doesn't yet have a track */}
                {unannotatedSelId && (
                  <div className="motion-lane-row motion-add-track-row">
                    <div className="motion-gutter">
                      <button
                        type="button"
                        className="secondary xs grow"
                        data-testid="motion-add-track-btn"
                        onClick={addTrackForSelectedNode}
                      >
                        <Plus size={11} />
                        <span className="truncate">Animate “{doc.nodes[unannotatedSelId]?.name ?? unannotatedSelId}”</span>
                      </button>
                    </div>
                    <div className="motion-lane" style={{ width: `${laneWidthPx}px` }} />
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
