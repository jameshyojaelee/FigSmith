// FigSmith Motion Studio — Frozen Wire Schema & Engine Types (V1).
// Wire types match MOTION_CONTRACT.md byte-for-byte with Rust `figsmith-core/src/motion.rs`.
import type { Box, Credit, Hex, Id } from "../scene/types";

export type MotionPreset =
  | "tweet-16x9"
  | "social-square-1x1"
  | "reel-9x16"
  | "journal-abstract-16x9"
  | "talk-slide-16x9";

export type MotionBackdrop = "paper" | "obsidian" | "warm-desk";

export type MotionEasing = "linear" | "ease_out" | "ease_in_out" | "spring";

export type ClipRevealDirection =
  | "left_to_right"
  | "right_to_left"
  | "bottom_to_top"
  | "top_to_bottom";

export type ClipRevealState = {
  direction: ClipRevealDirection;
  progress: number; // [0, 1]
};

export type MotionCitation = {
  title: string | null;
  doi: string | null;
};

export type MotionSpotlight = {
  nodeIds: Id[];
  dimOpacity: number; // [0.1, 1.0]
};

export type MotionBeat = {
  id: Id;
  title: string;      // <= 80 Unicode scalars
  caption: string;    // <= 180 Unicode scalars
  startS: number;     // >= 0, < endS, <= durationS
  endS: number;       // > startS, <= durationS
  camera: [number, number, number] | null; // [centerXmm, centerYmm, zoom] (zoom 1.0..8.0)
  spotlight: MotionSpotlight | null;
};

export type MotionTiming = {
  startS: number;
  durationS: number;
  easing: MotionEasing;
};

export type MotionAction = MotionTiming & (
  | { kind: "reveal" }
  | { kind: "fade_in"; staggerS?: number }
  | { kind: "fade_out"; toOpacity?: number; scaleEnd?: number; holdEnd?: boolean; staggerS?: number }
  | {
      kind: "move_to";
      dxMm: number;
      dyMm: number;
      fromDxMm?: number;
      fromDyMm?: number;
      arcMm?: number;
      holdEnd?: boolean;
      staggerS?: number;
    }
  | { kind: "clip_reveal"; direction?: ClipRevealDirection; staggerS?: number }
  | { kind: "draw_connector" }
  | { kind: "scale_pop"; fromScale: number; staggerS?: number }
  | { kind: "slide_in"; offsetMm: [number, number] }
  | { kind: "pulse_highlight"; strength: number; staggerS?: number }
  | { kind: "focus_spotlight"; dimOpacity: number }
  | { kind: "style_toggle"; to: "editorial" | "studio" }
  | { kind: "caption_type"; beatId: Id }
  | { kind: "camera_move"; camera: [number, number, number] }
);

export type NodeTrack = {
  nodeId: Id;
  actions: MotionAction[];
};

export type Motion = {
  version: 1;
  preset: MotionPreset;
  durationS: number;        // 1.0..120.0
  seamlessLoop: boolean;
  backdrop: MotionBackdrop; // "paper" | "obsidian" | "warm-desk"
  citation: MotionCitation | null;
  beats: MotionBeat[];
  tracks: NodeTrack[];
};

export type MotionPresetSpec = {
  preset: MotionPreset;
  label: string;
  widthPx: number;
  heightPx: number;
  fps: 30 | 60;
  defaultDurationS: number;
  defaultBackdrop: MotionBackdrop;
  safeMarginsPx: [number, number, number, number]; // [T, R, B, L]
  aspect: number;
};

export const MOTION_PRESETS: Record<MotionPreset, MotionPresetSpec> = {
  "tweet-16x9": {
    preset: "tweet-16x9",
    label: "Paper Tweet Thread 16:9",
    widthPx: 1920,
    heightPx: 1080,
    fps: 30,
    defaultDurationS: 15,
    defaultBackdrop: "obsidian",
    safeMarginsPx: [64, 96, 108, 96],
    aspect: 1920 / 1080,
  },
  "social-square-1x1": {
    preset: "social-square-1x1",
    label: "Square 1:1",
    widthPx: 1080,
    heightPx: 1080,
    fps: 30,
    defaultDurationS: 15,
    defaultBackdrop: "obsidian",
    safeMarginsPx: [72, 72, 108, 72],
    aspect: 1,
  },
  "reel-9x16": {
    preset: "reel-9x16",
    label: "Vertical Reel 9:16",
    widthPx: 1080,
    heightPx: 1920,
    fps: 30,
    defaultDurationS: 20,
    defaultBackdrop: "obsidian",
    safeMarginsPx: [180, 144, 320, 72],
    aspect: 1080 / 1920,
  },
  "journal-abstract-16x9": {
    preset: "journal-abstract-16x9",
    label: "Journal Video Abstract",
    widthPx: 1920,
    heightPx: 1080,
    fps: 30,
    defaultDurationS: 30,
    defaultBackdrop: "paper",
    safeMarginsPx: [108, 192, 108, 192],
    aspect: 1920 / 1080,
  },
  "talk-slide-16x9": {
    preset: "talk-slide-16x9",
    label: "Talk Slide Walkthrough",
    widthPx: 1920,
    heightPx: 1080,
    fps: 30,
    defaultDurationS: 20,
    defaultBackdrop: "obsidian",
    safeMarginsPx: [54, 96, 54, 96],
    aspect: 1920 / 1080,
  },
};

export const MOTION_PRESET_LIST: readonly MotionPresetSpec[] = [
  MOTION_PRESETS["tweet-16x9"],
  MOTION_PRESETS["social-square-1x1"],
  MOTION_PRESETS["reel-9x16"],
  MOTION_PRESETS["journal-abstract-16x9"],
  MOTION_PRESETS["talk-slide-16x9"],
];

export type MotionRecipeId = "pathway" | "panels" | "spotlight" | "loop";

export type MotionRecipeSpec = {
  id: MotionRecipeId;
  label: string;
  description: string;
};

export const MOTION_RECIPES: readonly MotionRecipeSpec[] = [
  {
    id: "pathway",
    label: "Pathway Walkthrough",
    description: "Topological left-to-right reveal with dashed-to-solid connector draw-on",
  },
  {
    id: "panels",
    label: "Panel-by-Panel Reveal",
    description: "Multi-panel camera walkthrough with smooth log-zoom pans",
  },
  {
    id: "spotlight",
    label: "Zoom Spotlight Tour",
    description: "Highlights key visual hubs with terracotta focus rings and dimmed surroundings",
  },
  {
    id: "loop",
    label: "Looping Abstract",
    description: "Seamless loop keeping all art visible with rhythmic highlight pulses",
  },
];

// ---- Desktop Tauri IPC & Copilot Animate Types ----

export type CopilotMotionBrief = {
  preset: MotionPreset;
  durationS: number;
  seamlessLoop: boolean;
  backdrop: MotionBackdrop;
  paperTitle?: string | null;
  doi?: string | null;
  keyFinding?: string | null;
};

export type MotionExportCapabilities = {
  ffmpegAvailable: boolean;
  ffmpegPath: string | null;
  ffmpegVersion: string | null;
  encoders: { h264: boolean; webp: boolean; gif: boolean; webm: boolean };
};

export type MotionExportStartRequest = {
  format: "mp4" | "webp" | "gif" | "webm";
  width: number;
  height: number;
  fps: number;
  totalFrames: number;
  quality: "draft" | "publication" | "master";
  loopMode: boolean;
  suggestedName: string;
};

export type MotionExportSession = {
  sessionId: string;
  targetPath: string;
};

export type MotionExportFinishResult = {
  path: string;
  byteLen: number;
  durationMs: number;
  attributionPath?: string | null;
};

// ---- Pure Evaluator & Renderer State Types ----

export type HighlightRingState = {
  intensity: number; // [0, 1]
  color: Hex;
  phase: number;     // radians
};

export type NodeMotionState = {
  visible: boolean;
  opacity: number;               // final effective opacity [0, 1] (after dimFactor)
  dimFactor: number;             // [0.1, 1.0] spotlight dim applied to this node (1.0 on group containers)
  labelDimFactor: number;        // [0.1, 1.0] dim factor for panel letter label on non-spotlighted panel groups
  translateMm: [number, number]; // world-mm translation delta
  translateXMm: number;          // world-mm cumulative X translation delta
  translateYMm: number;          // world-mm cumulative Y translation delta
  scale: number;                 // center-pivot scale multiplier
  rotationDeg: number;           // center-pivot rotation delta
  revealProgress: number;        // [0, 1] left-to-right clip reveal fraction
  clipRect?: ClipRevealState;    // directional axis-aligned clip reveal state
  drawProgress: number;          // [0, 1] connector/spine draw progress
  drawMode: "none" | "dashed-to-solid" | "stroke-reveal" | "spine-grow";
  dashMorph: number;             // [0, 1] 0=dashed guide, 1=solid stroke
  tipScale: number;              // [0, ~1.05] spring scale for connector arrowheads
  highlightRing: HighlightRingState | null;
  styleOverride: "editorial" | "studio" | null;
  worldBoxMm: Box | null;        // animated world-mm bounds for HUD focus rings
};

export type EvaluatedCamera = {
  centerMm: [number, number];
  zoom: number;        // fit-relative zoom (1.0 = whole artboard fits output aspect)
  visibleBoxMm: Box;   // exact world-mm rectangle filling the output viewport
};

export type EvaluatedCaption = {
  beatId: Id;
  beatIndex: number;   // 0-based
  beatCount: number;
  title: string;
  text: string;        // currently visible (possibly typed) caption text
  fullText: string;    // complete caption text for beat
  alpha: number;       // [0, 1]
  slideYPx: number;    // vertical entrance slide in 1080p reference px
  typingProgress: number; // [0, 1]
};

export type EvaluatedCreditSlate = {
  alpha: number;       // [0, 1]
  title: string;
  doi: string | null;
  ccByLines: string[]; // grouped/formatted CC-BY attribution notices
  cc0Count: number;
  legendText: string;
  footer: string;
};

export type PersistentAttributionBar = {
  lines: string[];       // deduplicated CC-BY source/author/license/modification entries
  compactLine: string;   // single-line combined summary of all required CC-BY sources
  cc0Count: number;
};

export type EvaluatedFrame = {
  tSec: number;
  durationS: number;
  normalizedT: number; // [0, 1]
  preset: MotionPresetSpec;
  backdrop: MotionBackdrop;
  isLightSurface: boolean;
  renderStyleOverride: "editorial" | "studio" | null;
  nodes: Map<Id, NodeMotionState>;
  camera: EvaluatedCamera;
  activeBeatId: Id | null;
  activeBeatIndex: number; // -1 when none
  caption: EvaluatedCaption | null;
  creditSlate: EvaluatedCreditSlate | null;
  persistentAttribution: PersistentAttributionBar | null;
  citationFooter: { title: string | null; doi: string | null; alpha: number } | null;
};

export type CompiledCreditInfo = {
  required: Credit[];
  totalCount: number;
  cc0Count: number;
  legendLine: string;
  ccByLines: string[];
};

export type CompiledBeat = {
  beat: MotionBeat;
  index: number;
  spotlightSet: Set<Id>;
  spotlightAncestors: Set<Id>;
  cameraCenterMm: [number, number];
  cameraZoom: number;
};

export type CompiledMotionPlan = {
  documentId: Id;
  preset: MotionPresetSpec;
  durationS: number;
  seamlessLoop: boolean;
  backdrop: MotionBackdrop;
  citation: MotionCitation | null;
  baseWorldBounds: Map<Id, Box>;
  descendants: Map<Id, Id[]>;
  ancestors: Map<Id, Id[]>;
  beats: CompiledBeat[];
  tracksByNode: Map<Id, MotionAction[]>;
  globalActions: { nodeId: Id; action: MotionAction }[];
  credits: CompiledCreditInfo;
  hasCreditSlate: boolean;
  creditSlateStartS: number;
  creditSlateDurationS: number;
};

// ---- Video Exporter Types ----

export type ExportVideoFormat = "mp4" | "webp" | "gif" | "webm" | "png-zip";

export type VideoExportQuality = "draft" | "publication" | "master";

export type VideoExportConfig = {
  format: ExportVideoFormat;
  preset: MotionPreset;
  fps: 15 | 24 | 30 | 60;
  quality: VideoExportQuality;
  includeCreditSlate: boolean;
};

export type ExportBackend =
  | "desktop-ffmpeg"
  | "webcodecs-mp4"
  | "webcodecs-webm"
  | "mediarecorder"
  | "pure-webp"
  | "pure-gif"
  | "png-zip";

export type ExportProgress = {
  phase: "preparing" | "rendering" | "encoding" | "finalizing" | "done";
  frame: number;
  totalFrames: number;
  pct: number;
  etaSec: number | null;
  backend: ExportBackend;
};

export type MediaLookup = (sourceId: Id) => { sha256: string } | null;

// ---- Validation Report ----

export type MotionValidationIssue = {
  severity: "error" | "warning";
  code: string;
  message: string;
  pointer: string;
};

export type MotionValidationReport = {
  valid: boolean;
  frameCount: number;
  durationS: number;
  creditCount: number;
  issues: MotionValidationIssue[];
};
