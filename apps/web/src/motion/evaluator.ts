// Pure deterministic FigSmith Motion evaluator, plan compiler, and local validator.
// Zero side effects, zero mutation of FigSmithDocV1.
import { creditsInUse, isCreditModified, isZeroAttributionSpdx, legendCredits } from "../audit/presentation";
import { compareUtf8 } from "../scene/canonical";
import { parentMap, worldBounds } from "../scene/geometry";
import type { Box, FigSmithDocV1, Hex, Id } from "../scene/types";
import { clamp, clamp01, easeOut, evalEasing, lerp, quartOut, smootherstep, smoothstep, spring } from "./easing";
import {
  MOTION_PRESETS,
  type ClipRevealDirection,
  type ClipRevealState,
  type CompiledBeat,
  type CompiledCreditInfo,
  type CompiledMotionPlan,
  type EvaluatedCamera,
  type EvaluatedCaption,
  type EvaluatedCreditSlate,
  type EvaluatedFrame,
  type Motion,
  type MotionAction,
  type MotionEasing,
  type MotionPresetSpec,
  type MotionValidationIssue,
  type MotionValidationReport,
  type NodeMotionState,
  type PersistentAttributionBar,
} from "./types";

const ENTRANCE_KINDS = new Set<MotionAction["kind"]>([
  "reveal",
  "clip_reveal",
  "fade_in",
  "draw_connector",
  "scale_pop",
  "slide_in",
]);

const VALID_CLIP_DIRECTIONS = new Set<ClipRevealDirection>([
  "left_to_right",
  "right_to_left",
  "bottom_to_top",
  "top_to_bottom",
]);

const MAX_MOVE_TO_MM = 500;
const MAX_STAGGER_S = 30;

function actionStaggerS(act: MotionAction): number | undefined {
  switch (act.kind) {
    case "fade_in":
    case "fade_out":
    case "move_to":
    case "clip_reveal":
    case "scale_pop":
    case "pulse_highlight":
      return act.staggerS;
    default:
      return undefined;
  }
}

const CREDIT_SLATE_FOOTER = "Assembled with FigSmith (MIT) · Open BioSuite";

const graphemeSegmenter: { segment(input: string): Iterable<{ segment: string }> } | null =
  typeof Intl !== "undefined" && typeof (Intl as unknown as { Segmenter?: unknown }).Segmenter === "function"
    ? new (Intl as unknown as { Segmenter: new (loc?: string, opts?: { granularity: string }) => { segment(s: string): Iterable<{ segment: string }> } }).Segmenter(
        undefined,
        { granularity: "grapheme" },
      )
    : null;

export function splitGraphemes(text: string): string[] {
  if (!text) return [];
  if (graphemeSegmenter) {
    const out: string[] = [];
    for (const part of graphemeSegmenter.segment(text)) out.push(part.segment);
    return out;
  }
  return [...text];
}

function shortSourceUrl(url: string): string {
  if (!url) return "";
  try {
    const u = new URL(url);
    return u.hostname.replace(/^www\./, "");
  } catch {
    return url.length > 36 ? url.slice(0, 35) + "…" : url;
  }
}

function buildCreditInfo(doc: FigSmithDocV1): CompiledCreditInfo {
  const all = creditsInUse(doc);
  // Authoritative check strictly from SPDX license (never trust persisted zero_attribution_eligible flag)
  const required = all.filter((c) => !isZeroAttributionSpdx(c.spdx));
  const cc0Count = all.length - required.length;
  const legendLine = legendCredits(doc);
  // Place SPDX license & modification flag BEFORE source/URL so mandatory CC-BY terms
  // are never truncated off on narrow viewports (full URLs remain in legendLine & .ATTRIBUTION.md).
  const ccByLines = required.map((c) => {
    const spdx = c.spdx.replace("CC-BY-", "CC BY ");
    const mod = isCreditModified(c) ? " · modified" : "";
    const host = shortSourceUrl(c.source_url);
    const src = host ? `${c.source} (${host})` : c.source;
    return `“${c.title}” — ${c.author} · ${spdx}${mod} · ${src}`;
  });
  return {
    required,
    totalCount: all.length,
    cc0Count,
    legendLine,
    ccByLines,
  };
}

function buildPersistentAttribution(credits: CompiledCreditInfo): PersistentAttributionBar | null {
  if (credits.required.length === 0) return null;
  const groups = new Map<string, { author: string; source: string; spdx: string; modified: boolean; titles: string[] }>();
  for (const c of credits.required) {
    const spdx = c.spdx.replace("CC-BY-", "CC BY ");
    const key = `${c.author}|${c.source}|${spdx}`;
    const existing = groups.get(key);
    const mod = isCreditModified(c);
    if (existing) {
      existing.modified = existing.modified || mod;
      if (!existing.titles.includes(c.title)) existing.titles.push(c.title);
    } else {
      groups.set(key, {
        author: c.author,
        source: c.source,
        spdx,
        modified: mod,
        titles: [c.title],
      });
    }
  }
  const entries: string[] = [];
  for (const g of groups.values()) {
    const modTag = g.modified ? " (modified)" : "";
    const countSuffix = g.titles.length > 1 ? ` ×${g.titles.length}` : "";
    entries.push(`${g.author} / ${g.source}${countSuffix} · ${g.spdx}${modTag}`);
  }
  const compactLine = `Credits: ${entries.join(" ; ")}`;
  return {
    lines: entries,
    compactLine,
    cc0Count: credits.cc0Count,
  };
}

function collectTreeMaps(doc: FigSmithDocV1): {
  descendants: Map<Id, Id[]>;
  ancestors: Map<Id, Id[]>;
} {
  const descendants = new Map<Id, Id[]>();
  const ancestors = new Map<Id, Id[]>();
  const pm = parentMap(doc);

  const gatherDesc = (id: Id): Id[] => {
    const cached = descendants.get(id);
    if (cached) return cached;
    const n = doc.nodes[id];
    if (!n || n.type !== "group") {
      descendants.set(id, []);
      return [];
    }
    const list: Id[] = [];
    for (const c of n.children) {
      list.push(c);
      for (const sub of gatherDesc(c)) list.push(sub);
    }
    descendants.set(id, list);
    return list;
  };

  for (const id of Object.keys(doc.nodes)) {
    gatherDesc(id);
    const anc: Id[] = [];
    let cur = pm.get(id)?.parent ?? null;
    while (cur) {
      anc.push(cur);
      cur = pm.get(cur)?.parent ?? null;
    }
    ancestors.set(id, anc);
  }
  return { descendants, ancestors };
}

function defaultCameraCenter(doc: FigSmithDocV1): [number, number] {
  return [doc.artboard.widthMm / 2, doc.artboard.heightMm / 2];
}

/** Precompile static document geometry, hierarchy, tracks, beats, and attribution for 60fps evaluation. */
export function compileMotionPlan(doc: FigSmithDocV1): CompiledMotionPlan {
  const m = doc.motion;
  const preset: MotionPresetSpec = (m && MOTION_PRESETS[m.preset]) || MOTION_PRESETS["tweet-16x9"];
  const rawDur = m ? m.durationS : preset.defaultDurationS;
  const durationS = Number.isFinite(rawDur) && rawDur > 0 ? rawDur : preset.defaultDurationS;
  const seamlessLoop = m ? Boolean(m.seamlessLoop) : false;
  const backdrop = m ? m.backdrop : preset.defaultBackdrop;
  const citation = m ? m.citation : null;

  const pm = parentMap(doc);
  const baseWorldBounds = new Map<Id, Box>();
  for (const id of Object.keys(doc.nodes)) {
    const b = worldBounds(doc, id, pm);
    if (b) baseWorldBounds.set(id, b);
  }

  const { descendants, ancestors } = collectTreeMaps(doc);
  const credits = buildCreditInfo(doc);

  const defCenter = defaultCameraCenter(doc);
  const sortedBeats = m ? [...m.beats].sort((a, b) => a.startS - b.startS || compareUtf8(a.id, b.id)) : [];
  const beats: CompiledBeat[] = sortedBeats.map((beat, index) => {
    const spotlightSet = new Set<Id>();
    const spotlightAncestors = new Set<Id>();
    if (beat.spotlight) {
      for (const sid of beat.spotlight.nodeIds) {
        spotlightSet.add(sid);
        for (const d of descendants.get(sid) ?? []) spotlightSet.add(d);
      }
      for (const sid of spotlightSet) {
        for (const anc of ancestors.get(sid) ?? []) {
          if (!spotlightSet.has(anc)) spotlightAncestors.add(anc);
        }
      }
    }
    const camX = beat.camera && Number.isFinite(beat.camera[0]) ? beat.camera[0] : defCenter[0];
    const camY = beat.camera && Number.isFinite(beat.camera[1]) ? beat.camera[1] : defCenter[1];
    const cameraCenterMm: [number, number] = beat.camera ? [camX, camY] : defCenter;
    const cameraZoom = beat.camera ? clamp(beat.camera[2], 1.0, 8.0) : 1.0;
    return {
      beat,
      index,
      spotlightSet,
      spotlightAncestors,
      cameraCenterMm,
      cameraZoom,
    };
  });

  const tracksByNode = new Map<Id, MotionAction[]>();
  const globalActions: { nodeId: Id; action: MotionAction }[] = [];
  const pushTrackAction = (nid: Id, act: MotionAction) => {
    let list = tracksByNode.get(nid);
    if (!list) {
      list = [];
      tracksByNode.set(nid, list);
    }
    list.push(act);
  };
  if (m) {
    for (const tr of m.tracks) {
      const targetNode = doc.nodes[tr.nodeId];
      for (const action of tr.actions) {
        const stagger = actionStaggerS(action);
        if (
          stagger !== undefined &&
          Number.isFinite(stagger) &&
          stagger > 0 &&
          targetNode?.type === "group" &&
          targetNode.children.length > 0
        ) {
          targetNode.children.forEach((childId, childIdx) => {
            const shifted = {
              ...action,
              startS: action.startS + childIdx * stagger,
              staggerS: undefined,
            } as MotionAction;
            pushTrackAction(childId, shifted);
          });
        } else {
          pushTrackAction(tr.nodeId, action);
        }
        if (
          action.kind === "camera_move" ||
          action.kind === "style_toggle" ||
          action.kind === "caption_type" ||
          action.kind === "focus_spotlight"
        ) {
          globalActions.push({ nodeId: tr.nodeId, action });
        }
      }
    }
  }
  for (const [nid, list] of tracksByNode) {
    list.sort((a, b) => a.startS - b.startS || compareUtf8(a.kind, b.kind));
    tracksByNode.set(nid, list);
  }
  globalActions.sort((a, b) => a.action.startS - b.action.startS || compareUtf8(a.nodeId, b.nodeId));

  const hasCreditSlate =
    credits.required.length > 0 || Boolean(citation && (citation.title || citation.doi));
  // Cap creditSlateDurationS <= durationS * 0.5 so short timelines never blanket the entire animation
  const maxSlateDur = durationS * 0.5;
  const creditSlateDurationS = hasCreditSlate
    ? Math.min(2.6, maxSlateDur, Math.max(Math.min(1.4, maxSlateDur), durationS * 0.16))
    : 0;
  const creditSlateStartS = hasCreditSlate ? Math.max(0, durationS - creditSlateDurationS) : durationS;

  return {
    documentId: doc.documentId,
    preset,
    durationS,
    seamlessLoop,
    backdrop,
    citation,
    baseWorldBounds,
    descendants,
    ancestors,
    beats,
    tracksByNode,
    globalActions,
    credits,
    hasCreditSlate,
    creditSlateStartS,
    creditSlateDurationS,
  };
}

function makeVisibleBox(
  abW: number,
  abH: number,
  safeAspect: number,
  center: [number, number],
  zoom: number,
): EvaluatedCamera {
  const fitW0 = Math.max(abW, abH * safeAspect);
  const fitH0 = fitW0 / safeAspect;
  const z = Number.isFinite(zoom) ? Math.max(0.5, zoom) : 1.0;
  const cx = Number.isFinite(center[0]) ? center[0] : abW / 2;
  const cy = Number.isFinite(center[1]) ? center[1] : abH / 2;
  const visW = fitW0 / z;
  const visH = fitH0 / z;
  return {
    centerMm: [cx, cy],
    zoom: z,
    visibleBoxMm: {
      x: cx - visW / 2,
      y: cy - visH / 2,
      w: visW,
      h: visH,
    },
  };
}

function logZoomInterpolate(
  c0: [number, number],
  z0: number,
  c1: [number, number],
  z1: number,
  u: number,
  fitW0: number,
  arcDipStrength: number,
): { center: [number, number]; zoom: number } {
  const t = clamp01(u);
  const d = Math.hypot(c1[0] - c0[0], c1[1] - c0[1]);
  const visW0 = fitW0 / Math.max(0.5, z0);
  const visW1 = fitW0 / Math.max(0.5, z1);
  const dipFactor = arcDipStrength * clamp01(d / Math.max(1e-3, 0.45 * Math.max(visW0, visW1)));
  const sinPi = Math.sin(Math.PI * t);
  const lnZ = lerp(Math.log(Math.max(0.5, z0)), Math.log(Math.max(0.5, z1)), t) - dipFactor * sinPi * sinPi;
  return {
    center: [lerp(c0[0], c1[0], t), lerp(c0[1], c1[1], t)],
    zoom: Math.exp(lnZ),
  };
}

type CameraSegment = {
  startS: number;
  transDur: number;
  targetCenter: [number, number];
  targetZoom: number;
  easing: MotionEasing | "smootherstep";
  arcDip: number;
  order: number; // 0 = beat, 1 = explicit camera_move
  instantAtZero: boolean;
};

function evaluateCamera(
  doc: FigSmithDocV1,
  plan: CompiledMotionPlan,
  t: number,
  safeAspect: number,
): EvaluatedCamera {
  const abW = doc.artboard.widthMm;
  const abH = doc.artboard.heightMm;
  const fitW0 = Math.max(abW, abH * safeAspect);
  const defCenter: [number, number] = [abW / 2, abH / 2];

  // Merge beat camera stops (including `camera: null` -> resting overview `[abW/2, abH/2, 1.0]`)
  // and explicit `camera_move` actions into ONE chronologically sorted camera timeline.
  const segments: CameraSegment[] = [];
  for (let i = 0; i < plan.beats.length; i++) {
    const cb = plan.beats[i];
    const startS = Number.isFinite(cb.beat.startS) ? cb.beat.startS : 0;
    const endS = Number.isFinite(cb.beat.endS) ? cb.beat.endS : startS + 1;
    const beatDur = Math.max(0.05, endS - startS);
    const targetCenter = cb.beat.camera ? cb.cameraCenterMm : defCenter;
    const targetZoom = cb.beat.camera ? cb.cameraZoom : 1.0;
    segments.push({
      startS,
      transDur: Math.min(0.75, beatDur * 0.45),
      targetCenter,
      targetZoom,
      easing: "smootherstep",
      arcDip: 0.16,
      order: 0,
      instantAtZero: startS <= 1e-6 && i === 0,
    });
  }

  for (const ga of plan.globalActions) {
    if (ga.action.kind !== "camera_move") continue;
    const act = ga.action;
    const startS = Number.isFinite(act.startS) ? act.startS : 0;
    const dur = Number.isFinite(act.durationS) ? Math.max(1e-4, act.durationS) : 0.5;
    const cx = Number.isFinite(act.camera[0]) ? act.camera[0] : defCenter[0];
    const cy = Number.isFinite(act.camera[1]) ? act.camera[1] : defCenter[1];
    const z = clamp(act.camera[2], 1.0, 8.0);
    segments.push({
      startS,
      transDur: dur,
      targetCenter: [cx, cy],
      targetZoom: z,
      easing: act.easing,
      arcDip: 0.14,
      order: 1,
      instantAtZero: false,
    });
  }

  segments.sort((a, b) => a.startS - b.startS || a.order - b.order);

  let curCenter: [number, number] = defCenter;
  let curZoom = 1.0;

  for (let i = 0; i < segments.length; i++) {
    const seg = segments[i];
    if (seg.instantAtZero) {
      curCenter = seg.targetCenter;
      curZoom = seg.targetZoom;
      continue;
    }
    if (t < seg.startS) break;
    const nextStart = i + 1 < segments.length ? segments[i + 1].startS : Infinity;
    const effectiveEnd = Math.min(seg.startS + seg.transDur, nextStart);

    if (t < effectiveEnd && seg.transDur > 1e-4) {
      const rawU = clamp01((t - seg.startS) / seg.transDur);
      const u = seg.easing === "smootherstep" ? smootherstep(rawU) : evalEasing(seg.easing, rawU);
      const interp = logZoomInterpolate(curCenter, curZoom, seg.targetCenter, seg.targetZoom, u, fitW0, seg.arcDip);
      curCenter = interp.center;
      curZoom = interp.zoom;
      break;
    }

    if (effectiveEnd < seg.startS + seg.transDur && seg.transDur > 1e-4) {
      // Smoothly hand off from exact interpolated pose at the preempting segment's start (no hard snap!)
      const rawU = clamp01((effectiveEnd - seg.startS) / seg.transDur);
      const u = seg.easing === "smootherstep" ? smootherstep(rawU) : evalEasing(seg.easing, rawU);
      const interp = logZoomInterpolate(curCenter, curZoom, seg.targetCenter, seg.targetZoom, u, fitW0, seg.arcDip);
      curCenter = interp.center;
      curZoom = interp.zoom;
    } else {
      curCenter = seg.targetCenter;
      curZoom = seg.targetZoom;
    }
  }

  return makeVisibleBox(abW, abH, safeAspect, curCenter, curZoom);
}

function beatWeight(startS: number, endS: number, t: number, durationS: number, seamlessLoop: boolean): number {
  if (t < startS || t > endS) return 0;
  const span = Math.max(1e-4, endS - startS);
  const ramp = Math.min(0.32, span * 0.25);
  let wIn = 1;
  if (startS > 1e-6 || seamlessLoop) {
    wIn = ramp > 1e-4 ? smoothstep((t - startS) / ramp) : 1;
  }
  let wOut = 1;
  if (endS < durationS - 1e-6 || seamlessLoop) {
    wOut = ramp > 1e-4 ? 1 - smoothstep((t - (endS - ramp)) / ramp) : 1;
  }
  return clamp01(Math.min(wIn, wOut));
}

function actionBellWeight(startS: number, durationS: number, t: number): number {
  if (t <= startS || t >= startS + durationS) return 0;
  const ramp = Math.min(0.28, durationS * 0.25);
  const wIn = ramp > 1e-4 ? smoothstep((t - startS) / ramp) : 1;
  const wOut = ramp > 1e-4 ? 1 - smoothstep((t - (startS + durationS - ramp)) / ramp) : 1;
  return clamp01(Math.min(wIn, wOut));
}

function transformBoxApprox(b: Box, tx: number, ty: number, scale: number): Box {
  const cx = b.x + b.w / 2 + tx;
  const cy = b.y + b.h / 2 + ty;
  const w = b.w * scale;
  const h = b.h * scale;
  return { x: cx - w / 2, y: cy - h / 2, w, h };
}

/**
 * Pure deterministic motion evaluation at timestamp `tSec`.
 * Repeated calls with identical inputs always return deeply equivalent frames.
 */
export function evaluateMotion(
  doc: FigSmithDocV1,
  tSec: number,
  opts?: { plan?: CompiledMotionPlan; aspectOverride?: number; includeCreditSlate?: boolean },
): EvaluatedFrame {
  const plan = opts?.plan ?? compileMotionPlan(doc);
  const durationS = Number.isFinite(plan.durationS) && plan.durationS > 0 ? plan.durationS : 15;
  const safeTInput = Number.isFinite(tSec) ? tSec : 0;
  const t = plan.seamlessLoop
    ? ((((safeTInput % durationS) + durationS) % durationS) || 0)
    : clamp(safeTInput, 0, durationS);
  const normalizedT = clamp01(t / durationS);
  const rawAspect = opts?.aspectOverride ?? plan.preset.aspect;
  const safeAspect = Number.isFinite(rawAspect) && rawAspect > 0.05 ? rawAspect : 16 / 9;

  // Determine whether the rendered backdrop/artboard surface is light or dark for HUD & spotlight contrast
  const isLightArtboard = doc.artboard.backgroundHex === "#FFFFFF";
  const isLightSurface = plan.backdrop === "warm-desk" || (plan.backdrop === "paper" && isLightArtboard);

  // 1. Active beat detection
  let activeBeatIndex = -1;
  let activeBeatId: Id | null = null;
  for (let i = 0; i < plan.beats.length; i++) {
    const b = plan.beats[i].beat;
    const isLastAtEnd = t >= durationS - 1e-6 && b.endS >= durationS - 1e-6;
    if ((t >= b.startS && t < b.endS) || isLastAtEnd) {
      activeBeatIndex = i;
      activeBeatId = b.id;
    }
  }

  // 2. Spotlight resolution (beat spotlights + focus_spotlight actions)
  type ActiveSpot = {
    weight: number;
    dimOpacity: number;
    targets: Set<Id>;
    ancestors: Set<Id>;
    color: Hex;
  };
  const activeSpots: ActiveSpot[] = [];

  const ringColorDefault: Hex = isLightArtboard ? "#C85A3A" : "#DE7454";
  const ringColorAlt: Hex = isLightArtboard ? "#3E6B8E" : "#6794B8";

  for (const cb of plan.beats) {
    if (!cb.beat.spotlight || cb.spotlightSet.size === 0) continue;
    const w = beatWeight(cb.beat.startS, cb.beat.endS, t, durationS, plan.seamlessLoop);
    if (w > 1e-4) {
      activeSpots.push({
        weight: w,
        dimOpacity: clamp(cb.beat.spotlight.dimOpacity, 0.1, 1.0),
        targets: cb.spotlightSet,
        ancestors: cb.spotlightAncestors,
        color: cb.index % 2 === 0 ? ringColorDefault : ringColorAlt,
      });
    }
  }

  for (const ga of plan.globalActions) {
    if (ga.action.kind !== "focus_spotlight") continue;
    const w = actionBellWeight(ga.action.startS, ga.action.durationS, t);
    if (w > 1e-4) {
      const targets = new Set<Id>([ga.nodeId]);
      for (const d of plan.descendants.get(ga.nodeId) ?? []) targets.add(d);
      const ancs = new Set<Id>();
      for (const sid of targets) {
        for (const a of plan.ancestors.get(sid) ?? []) {
          if (!targets.has(a)) ancs.add(a);
        }
      }
      activeSpots.push({
        weight: w,
        dimOpacity: clamp(ga.action.dimOpacity, 0.1, 1.0),
        targets,
        ancestors: ancs,
        color: ringColorDefault,
      });
    }
  }

  // 3. Scoped `style_toggle` propagation (target node + its group descendants; no global leak to unrelated nodes!)
  const scopedStyleOverrides = new Map<Id, "editorial" | "studio">();
  for (const ga of plan.globalActions) {
    if (ga.action.kind === "style_toggle" && t >= ga.action.startS) {
      scopedStyleOverrides.set(ga.nodeId, ga.action.to);
      for (const d of plan.descendants.get(ga.nodeId) ?? []) {
        scopedStyleOverrides.set(d, ga.action.to);
      }
    }
  }
  const renderStyleOverride: "editorial" | "studio" | null = null;

  // 4. Per-node motion state evaluation
  const nodes = new Map<Id, NodeMotionState>();
  const ringPhase = 2 * Math.PI * t * 0.85;

  for (const id of Object.keys(doc.nodes)) {
    const node = doc.nodes[id];
    let computedDim = 1.0;
    let ringIntensity = 0;
    let ringColor: Hex = ringColorDefault;

    if (activeSpots.length > 0) {
      let minDim = 1.0;
      let isProtected = false;
      for (const sp of activeSpots) {
        if (sp.targets.has(id)) {
          isProtected = true;
          const parentId = plan.ancestors.get(id)?.[0];
          const parentAlsoTargeted = parentId !== undefined && sp.targets.has(parentId);
          if (!parentAlsoTargeted && sp.weight > ringIntensity) {
            ringIntensity = sp.weight;
            ringColor = sp.color;
          }
        } else if (sp.ancestors.has(id)) {
          isProtected = true;
        } else {
          const d = lerp(1.0, sp.dimOpacity, sp.weight);
          if (d < minDim) minDim = d;
        }
      }
      computedDim = isProtected ? 1.0 : minDim;
    }

    // Group containers keep dimFactor = 1.0 so non-spotlighted children are NEVER double-dimmed
    const dimFactor = node.type === "group" ? 1.0 : computedDim;
    const labelDimFactor = computedDim;

    let opacityState = 1.0;
    let fadeOutScale = 1.0;
    let tx = 0;
    let ty = 0;
    let scale = 1.0;
    let rotationDeg = 0;
    let revealProgress = 1.0;
    let clipRect: ClipRevealState | undefined;
    let drawProgress = 1.0;
    let drawMode: NodeMotionState["drawMode"] = "none";
    let dashMorph = 1.0;
    let tipScale = 1.0;
    const styleOverride: "editorial" | "studio" | null = scopedStyleOverrides.get(id) ?? null;

    const actions = plan.tracksByNode.get(id);
    if (actions && actions.length > 0) {
      let firstEntranceStart = Infinity;
      let firstFadeOutStart = Infinity;
      let firstSlideInIdx = -1;
      let firstMoveToIdx = -1;
      let firstScalePopIdx = -1;
      let firstRevealIdx = -1;
      let firstClipRevealIdx = -1;
      let firstDrawIdx = -1;

      actions.forEach((act, idx) => {
        if (ENTRANCE_KINDS.has(act.kind) && act.startS < firstEntranceStart) {
          firstEntranceStart = act.startS;
        }
        if (act.kind === "fade_out" && act.startS < firstFadeOutStart) {
          firstFadeOutStart = act.startS;
        }
        if (act.kind === "slide_in" && firstSlideInIdx < 0) firstSlideInIdx = idx;
        if (act.kind === "move_to" && firstMoveToIdx < 0) firstMoveToIdx = idx;
        if (act.kind === "scale_pop" && firstScalePopIdx < 0) firstScalePopIdx = idx;
        if (act.kind === "reveal" && firstRevealIdx < 0) firstRevealIdx = idx;
        if (act.kind === "clip_reveal" && firstClipRevealIdx < 0) firstClipRevealIdx = idx;
        if (act.kind === "draw_connector" && firstDrawIdx < 0) firstDrawIdx = idx;
      });

      const startsHidden = firstEntranceStart < Infinity && firstEntranceStart <= firstFadeOutStart;
      opacityState = startsHidden ? 0.0 : 1.0;

      // True iff an active/overlapping fade_in is already ramping opacity across `actStartS`
      const hasOverlappingFadeIn = (actStartS: number): boolean =>
        actions.some(
          (fi) =>
            fi.kind === "fade_in" &&
            fi.startS <= actStartS &&
            fi.startS + Math.max(1e-4, fi.durationS) > actStartS,
        );

      // True iff a prior fade_out precedes `actStartS` AND has already begun by timestamp `t`
      const isAfterPriorFadeOut = (actStartS: number): boolean =>
        actions.some((fo) => fo.kind === "fade_out" && fo.startS < actStartS && t >= fo.startS);

      // Only hold pre-start pose when node starts hidden (before any fade_out) OR while hidden after a prior fade_out!
      const shouldHoldPreStart = (isFirstOfKind: boolean, actStartS: number): boolean => {
        if (startsHidden && isFirstOfKind && t < firstFadeOutStart) return true;
        return isAfterPriorFadeOut(actStartS) && opacityState < 0.01;
      };

      actions.forEach((act, idx) => {
        const beforeStart = t < act.startS;
        const dur = Number.isFinite(act.durationS) && act.durationS > 1e-4 ? act.durationS : 1e-4;
        const rawU = beforeStart ? 0 : clamp01((t - act.startS) / dur);
        const eased = evalEasing(act.easing, rawU);
        const scalarEased = clamp01(eased);
        const finished = t >= act.startS + dur;

        switch (act.kind) {
          case "fade_in": {
            if (beforeStart) break;
            opacityState = finished ? 1.0 : lerp(opacityState, 1.0, scalarEased);
            fadeOutScale = finished ? 1.0 : lerp(fadeOutScale, 1.0, scalarEased);
            break;
          }
          case "fade_out": {
            if (beforeStart) break;
            const toOp = Number.isFinite(act.toOpacity) ? clamp01(act.toOpacity!) : 0.0;
            const rawScaleEnd = Number.isFinite(act.scaleEnd) ? clamp(act.scaleEnd!, 0.05, 2.0) : 0.92;
            const targetScale = node.type === "scale_bar" ? 1.0 : rawScaleEnd;
            const holdEnd = act.holdEnd !== false;
            if (finished) {
              if (holdEnd) {
                opacityState = toOp;
                fadeOutScale = targetScale;
              }
            } else {
              opacityState = lerp(opacityState, toOp, scalarEased);
              fadeOutScale = lerp(fadeOutScale, targetScale, scalarEased);
            }
            break;
          }
          case "move_to": {
            const fromDx = Number.isFinite(act.fromDxMm) ? act.fromDxMm! : 0;
            const fromDy = Number.isFinite(act.fromDyMm) ? act.fromDyMm! : 0;
            const toDx = Number.isFinite(act.dxMm) ? act.dxMm : 0;
            const toDy = Number.isFinite(act.dyMm) ? act.dyMm : 0;
            const arc = Number.isFinite(act.arcMm) ? act.arcMm! : 0;
            const holdEnd = act.holdEnd !== false;
            if (beforeStart) {
              if (idx === firstMoveToIdx) {
                tx += fromDx;
                ty += fromDy;
              }
              break;
            }
            if (finished) {
              if (holdEnd) {
                tx += toDx;
                ty += toDy;
              }
              break;
            }
            const vx = toDx - fromDx;
            const vy = toDy - fromDy;
            const chord = Math.hypot(vx, vy);
            const nx = chord > 1e-6 ? -vy / chord : 0;
            const ny = chord > 1e-6 ? vx / chord : -1;
            // Clamp bulge parameter to [0, 1] so spring overshoot never kicks the arc sideways (C4-MAJOR-01).
            const bulge = 4 * scalarEased * (1 - scalarEased) * arc;
            tx += lerp(fromDx, toDx, eased) + bulge * nx;
            ty += lerp(fromDy, toDy, eased) + bulge * ny;
            break;
          }
          case "clip_reveal": {
            const direction: ClipRevealDirection = act.direction ?? "left_to_right";
            if (beforeStart) {
              if (shouldHoldPreStart(idx === firstClipRevealIdx, act.startS) && !hasOverlappingFadeIn(act.startS)) {
                clipRect = { direction, progress: 0 };
                revealProgress = 0;
              }
              break;
            }
            const prog = scalarEased;
            clipRect = { direction, progress: prog };
            revealProgress = Math.min(revealProgress, prog);
            if (!hasOverlappingFadeIn(act.startS)) {
              opacityState = finished ? Math.max(opacityState, 1.0) : Math.max(opacityState, clamp01(rawU / 0.08));
            }
            break;
          }
          case "reveal": {
            if (beforeStart) {
              if (shouldHoldPreStart(idx === firstRevealIdx, act.startS) && !hasOverlappingFadeIn(act.startS)) {
                revealProgress = 0;
              }
              break;
            }
            revealProgress = Math.min(revealProgress, scalarEased);
            if (!hasOverlappingFadeIn(act.startS)) {
              opacityState = finished ? Math.max(opacityState, 1.0) : Math.max(opacityState, clamp01(rawU / 0.15));
            }
            break;
          }
          case "draw_connector": {
            if (beforeStart) {
              if (shouldHoldPreStart(idx === firstDrawIdx, act.startS)) {
                drawMode =
                  node.type === "parametric_membrane" || node.type === "parametric_dna"
                    ? "spine-grow"
                    : "dashed-to-solid";
                drawProgress = 0;
                dashMorph = 0;
                tipScale = 0;
              }
              break;
            }
            if (node.type === "parametric_membrane" || node.type === "parametric_dna") {
              drawMode = "spine-grow";
              drawProgress = Math.min(drawProgress, scalarEased);
              dashMorph = 1;
              tipScale = 1;
            } else {
              drawMode = "dashed-to-solid";
              const dp = quartOut(clamp01(rawU / 0.82));
              drawProgress = Math.min(drawProgress, dp);
              dashMorph = Math.min(dashMorph, smoothstep((rawU - 0.55) / 0.38));
              // Preserve full spring overshoot (~1.038) while rawU < 1; settle to exact 1.0 when finished
              const nextTip = rawU < 0.72 ? 0 : spring(clamp01((rawU - 0.72) / 0.28));
              tipScale = finished ? Math.min(tipScale, 1.0) : nextTip;
            }
            if (!hasOverlappingFadeIn(act.startS)) {
              opacityState = Math.max(opacityState, 1.0);
            }
            break;
          }
          case "scale_pop": {
            const fromS = Number.isFinite(act.fromScale) ? act.fromScale : 0.84;
            if (beforeStart) {
              if (shouldHoldPreStart(idx === firstScalePopIdx, act.startS)) {
                scale *= fromS;
              }
              break;
            }
            scale *= lerp(fromS, 1.0, eased);
            if (!hasOverlappingFadeIn(act.startS)) {
              const popOp = clamp01(rawU / 0.32);
              opacityState = finished ? Math.max(opacityState, 1.0) : Math.max(opacityState, popOp);
            }
            break;
          }
          case "slide_in": {
            const ox = Number.isFinite(act.offsetMm[0]) ? act.offsetMm[0] : 0;
            const oy = Number.isFinite(act.offsetMm[1]) ? act.offsetMm[1] : 0;
            if (beforeStart) {
              if (shouldHoldPreStart(idx === firstSlideInIdx, act.startS)) {
                tx += ox;
                ty += oy;
              }
              break;
            }
            tx += ox * (1 - eased);
            ty += oy * (1 - eased);
            if (!hasOverlappingFadeIn(act.startS)) {
              const slideOp = easeOut(clamp01(rawU / 0.5));
              opacityState = finished ? Math.max(opacityState, 1.0) : Math.max(opacityState, slideOp);
            }
            break;
          }
          case "pulse_highlight": {
            if (!beforeStart && rawU > 0 && rawU < 1) {
              const str = clamp(act.strength, 0, 1);
              const env = Math.sin(Math.PI * rawU);
              scale *= 1 + 0.08 * str * env;
              const boost = env * Math.max(0.35, str);
              if (boost > ringIntensity) {
                ringIntensity = boost;
                ringColor = ringColorDefault;
              }
            }
            break;
          }
          case "style_toggle":
          case "focus_spotlight":
          case "caption_type":
          case "camera_move":
            break;
        }
      });
    }

    scale *= fadeOutScale;
    const finalOpacity = clamp01(opacityState * dimFactor);
    const clipProgress = clipRect ? clipRect.progress : 1.0;
    const visible =
      finalOpacity >= 0.002 && drawProgress > 0.0005 && revealProgress > 0.0005 && clipProgress > 0.0005;
    const baseBox = plan.baseWorldBounds.get(id) ?? null;
    const animBox = baseBox ? transformBoxApprox(baseBox, tx, ty, scale) : null;

    nodes.set(id, {
      visible,
      opacity: finalOpacity,
      dimFactor,
      labelDimFactor,
      translateMm: [tx, ty],
      translateXMm: tx,
      translateYMm: ty,
      scale,
      rotationDeg,
      revealProgress,
      ...(clipRect ? { clipRect } : {}),
      drawProgress,
      drawMode,
      dashMorph,
      tipScale,
      highlightRing:
        visible && ringIntensity > 0.01
          ? { intensity: clamp01(ringIntensity), color: ringColor, phase: ringPhase }
          : null,
      styleOverride,
      worldBoxMm: animBox,
    });
  }

  // 5. Cinematic log-zoom multi-panel camera
  const camera = evaluateCamera(doc, plan, t, safeAspect);

  // 6. Automatic CC-BY / Citation Credit Slate (for non-loop timelines)
  // Required CC-BY credits can NEVER be bypassed via includeCreditSlate: false!
  const allowCreditSlate = plan.credits.required.length > 0 || opts?.includeCreditSlate !== false;
  let creditSlate: EvaluatedCreditSlate | null = null;
  if (allowCreditSlate && plan.hasCreditSlate && !plan.seamlessLoop && plan.creditSlateDurationS > 0) {
    if (t >= plan.creditSlateStartS - 1e-6) {
      const fadeInS = Math.min(0.4, plan.creditSlateDurationS * 0.3);
      const alpha = fadeInS > 1e-4 ? easeOut(clamp01((t - plan.creditSlateStartS) / fadeInS)) : 1;
      if (alpha > 0.001) {
        creditSlate = {
          alpha,
          title: plan.citation?.title || doc.title || "Untitled Figure",
          doi: plan.citation?.doi ?? null,
          ccByLines: plan.credits.ccByLines,
          cc0Count: plan.credits.cc0Count,
          legendText: plan.credits.legendLine,
          footer: CREDIT_SLATE_FOOTER,
        };
      }
    }
  }

  // 7. Mandatory Persistent CC-BY Attribution Bar for Seamless Loops (ALWAYS independent of citationFooter!)
  const persistentAttribution: PersistentAttributionBar | null =
    plan.seamlessLoop && plan.credits.required.length > 0
      ? buildPersistentAttribution(plan.credits)
      : null;

  // 8. Beat Caption + `caption_type` grapheme reveal
  let caption: EvaluatedCaption | null = null;
  if (activeBeatIndex >= 0 && (!creditSlate || creditSlate.alpha < 0.85)) {
    const cb = plan.beats[activeBeatIndex];
    const b = cb.beat;
    if (b.caption.length > 0 || b.title.length > 0) {
      const span = Math.max(0.1, b.endS - b.startS);
      const fadeIn = Math.min(0.28, span * 0.25);
      const fadeOut = Math.min(0.22, span * 0.22);
      const aIn = b.startS <= 1e-6 && !plan.seamlessLoop ? 1 : smoothstep((t - b.startS) / Math.max(1e-4, fadeIn));
      const aOut = b.endS >= durationS - 1e-6 && !plan.seamlessLoop ? 1 : 1 - smoothstep((t - (b.endS - fadeOut)) / Math.max(1e-4, fadeOut));
      let alpha = clamp01(Math.min(aIn, aOut));
      if (creditSlate) alpha *= clamp01(1 - creditSlate.alpha * 1.4);

      let typedText = b.caption;
      let typingProgress = 1;
      const typeActions = plan.globalActions.filter(
        (ga) => ga.action.kind === "caption_type" && ga.action.beatId === b.id,
      );
      if (typeActions.length > 0) {
        const last = typeActions[typeActions.length - 1].action;
        const rawU = clamp01((t - last.startS) / Math.max(1e-4, last.durationS));
        typingProgress = clamp01(evalEasing(last.easing, rawU));
        const graphemes = splitGraphemes(b.caption);
        const count = t < last.startS ? 0 : Math.round(graphemes.length * typingProgress);
        typedText = graphemes.slice(0, count).join("");
      }

      const slideYPx = 10 * (1 - quartOut(clamp01((t - b.startS) / 0.34)));
      if (alpha > 0.005) {
        caption = {
          beatId: b.id,
          beatIndex: activeBeatIndex,
          beatCount: plan.beats.length,
          title: b.title,
          text: typedText,
          fullText: b.caption,
          alpha,
          slideYPx,
          typingProgress,
        };
      }
    }
  }

  // 9. Citation footer (independent of persistentAttribution!)
  let citationFooter: EvaluatedFrame["citationFooter"] = null;
  if (plan.citation && (plan.citation.title || plan.citation.doi) && (!creditSlate || creditSlate.alpha < 0.5)) {
    citationFooter = {
      title: plan.citation.title,
      doi: plan.citation.doi,
      alpha: creditSlate ? clamp01(1 - creditSlate.alpha * 2) : 1,
    };
  }

  return {
    tSec: t,
    durationS,
    normalizedT,
    preset: plan.preset,
    backdrop: plan.backdrop,
    isLightSurface,
    renderStyleOverride,
    nodes,
    camera,
    activeBeatId,
    activeBeatIndex,
    caption,
    creditSlate,
    persistentAttribution,
    citationFooter,
  };
}

/** Local structural + export-readiness motion validator matching Rust `validate_motion` MCP tool output shape. */
export function validateMotionLocal(doc: FigSmithDocV1): MotionValidationReport {
  const issues: MotionValidationIssue[] = [];
  const allCredits = creditsInUse(doc);
  // Strictly recompute from SPDX (matches Rust `!c.spdx.zero_attribution()`)
  const creditCount = allCredits.filter((c) => !isZeroAttributionSpdx(c.spdx)).length;
  const m: Motion | undefined = doc.motion;

  if (!m) {
    issues.push({
      severity: "error",
      code: "MOTION_MISSING",
      message: "No animation timeline is configured on this document.",
      pointer: "/motion",
    });
    return { valid: false, frameCount: 0, durationS: 0, creditCount, issues };
  }

  const presetSpec = MOTION_PRESETS[m.preset];
  if (!presetSpec) {
    issues.push({
      severity: "error",
      code: "MOTION_INVALID_PRESET",
      message: `Unknown motion preset "${String(m.preset)}".`,
      pointer: "/motion/preset",
    });
  }
  const fps = presetSpec?.fps ?? 30;
  const durationS = m.durationS;
  const frameCount = Number.isFinite(durationS) && durationS > 0 ? Math.max(1, Math.round(durationS * fps)) : 0;

  if (m.version !== 1) {
    issues.push({
      severity: "error",
      code: "MOTION_INVALID_VERSION",
      message: "Motion version must be 1.",
      pointer: "/motion/version",
    });
  }
  if (!Number.isFinite(durationS) || durationS < 1.0 || durationS > 120.0) {
    issues.push({
      severity: "error",
      code: "MOTION_DURATION_RANGE",
      message: "Duration must be between 1.0 and 120.0 seconds.",
      pointer: "/motion/durationS",
    });
  } else if (creditCount > 0 && durationS < 3.0) {
    issues.push({
      severity: "error",
      code: "INSUFFICIENT_CREDIT_DURATION",
      message: `Duration must be at least 3.0 s to display mandatory CC-BY attribution for ${creditCount} asset(s).`,
      pointer: "/motion/durationS",
    });
  }

  if (m.beats.length > 128) {
    issues.push({
      severity: "error",
      code: "MOTION_TOO_MANY_BEATS",
      message: "Beat count exceeds maximum of 128.",
      pointer: "/motion/beats",
    });
  }
  if (m.tracks.length > 4096) {
    issues.push({
      severity: "error",
      code: "MOTION_TOO_MANY_TRACKS",
      message: "Track count exceeds maximum of 4,096.",
      pointer: "/motion/tracks",
    });
  }

  const beatIds = new Set<string>();
  let prevBeatEnd = -1;
  m.beats.forEach((b, i) => {
    const p = `/motion/beats/${i}`;
    if (beatIds.has(b.id)) {
      issues.push({ severity: "error", code: "MOTION_DUPLICATE_BEAT_ID", message: `Duplicate beat id "${b.id}".`, pointer: `${p}/id` });
    }
    beatIds.add(b.id);
    if ([...b.title].length > 80) {
      issues.push({ severity: "error", code: "MOTION_BEAT_TITLE_LONG", message: "Beat title exceeds 80 characters.", pointer: `${p}/title` });
    }
    if ([...b.caption].length > 180) {
      issues.push({ severity: "error", code: "MOTION_BEAT_CAPTION_LONG", message: "Beat caption exceeds 180 characters.", pointer: `${p}/caption` });
    }
    if (!Number.isFinite(b.startS) || !Number.isFinite(b.endS) || !(b.startS >= 0 && b.endS > b.startS && b.endS <= durationS + 1e-6)) {
      issues.push({ severity: "error", code: "MOTION_BEAT_RANGE", message: "Beat interval must satisfy 0 <= startS < endS <= durationS.", pointer: p });
    }
    if (Number.isFinite(b.startS) && b.startS < prevBeatEnd - 1e-6) {
      issues.push({ severity: "error", code: "MOTION_BEAT_OVERLAP", message: "Beats must be sorted and non-overlapping.", pointer: p });
    }
    if (Number.isFinite(b.endS)) prevBeatEnd = b.endS;
    if (b.camera) {
      const [cx, cy, zoom] = b.camera;
      if (!Number.isFinite(cx) || !Number.isFinite(cy)) {
        issues.push({ severity: "error", code: "MOTION_CAMERA_CENTER", message: "Camera center coordinates must be finite numbers.", pointer: `${p}/camera` });
      }
      if (!Number.isFinite(zoom) || zoom < 1.0 || zoom > 8.0) {
        issues.push({ severity: "error", code: "MOTION_CAMERA_ZOOM", message: "Camera zoom must be in [1.0, 8.0].", pointer: `${p}/camera/2` });
      }
    }
    if (b.spotlight) {
      if (!Number.isFinite(b.spotlight.dimOpacity) || b.spotlight.dimOpacity < 0.1 || b.spotlight.dimOpacity > 1.0) {
        issues.push({ severity: "error", code: "MOTION_SPOTLIGHT_OPACITY", message: "Spotlight dimOpacity must be in [0.1, 1.0].", pointer: `${p}/spotlight/dimOpacity` });
      }
      if (b.spotlight.nodeIds.length === 0) {
        issues.push({ severity: "error", code: "MOTION_SPOTLIGHT_EMPTY", message: "Spotlight nodeIds must be non-empty.", pointer: `${p}/spotlight/nodeIds` });
      }
      const seenSpot = new Set<string>();
      b.spotlight.nodeIds.forEach((nid, j) => {
        if (seenSpot.has(nid)) {
          issues.push({ severity: "error", code: "MOTION_SPOTLIGHT_DUPLICATE", message: `Duplicate spotlight node "${nid}".`, pointer: `${p}/spotlight/nodeIds/${j}` });
        }
        seenSpot.add(nid);
        if (!(nid in doc.nodes)) {
          issues.push({ severity: "error", code: "MOTION_DANGLING_NODE", message: `Spotlight references missing node "${nid}".`, pointer: `${p}/spotlight/nodeIds/${j}` });
        }
      });
    }
  });

  const trackNodeIds = new Set<string>();
  let totalActions = 0;
  m.tracks.forEach((tr, i) => {
    const p = `/motion/tracks/${i}`;
    if (trackNodeIds.has(tr.nodeId)) {
      issues.push({ severity: "error", code: "MOTION_DUPLICATE_TRACK", message: `Duplicate track for node "${tr.nodeId}".`, pointer: `${p}/nodeId` });
    }
    trackNodeIds.add(tr.nodeId);
    const node = doc.nodes[tr.nodeId];
    if (!node) {
      issues.push({ severity: "error", code: "MOTION_DANGLING_NODE", message: `Track references missing node "${tr.nodeId}".`, pointer: `${p}/nodeId` });
    }
    if (tr.actions.length === 0) {
      issues.push({ severity: "error", code: "MOTION_EMPTY_TRACK", message: `Track for node "${tr.nodeId}" must contain at least one action.`, pointer: `${p}/actions` });
    }
    tr.actions.forEach((act, j) => {
      totalActions++;
      const ap = `${p}/actions/${j}`;
      const stagger = actionStaggerS(act);
      if (stagger !== undefined && (!Number.isFinite(stagger) || stagger < 0 || stagger > MAX_STAGGER_S)) {
        issues.push({ severity: "error", code: "MOTION_STAGGER_RANGE", message: "staggerS must be in [0, 30].", pointer: `${ap}/staggerS` });
      }
      const groupSpanOffset =
        stagger !== undefined &&
        Number.isFinite(stagger) &&
        stagger > 0 &&
        node?.type === "group" &&
        node.children.length > 0
          ? (node.children.length - 1) * stagger
          : 0;
      if (
        !Number.isFinite(act.startS) ||
        !Number.isFinite(act.durationS) ||
        !(act.startS >= 0 && act.durationS > 0 && act.startS + groupSpanOffset + act.durationS <= durationS + 1e-6)
      ) {
        issues.push({
          severity: "error",
          code: "MOTION_ACTION_RANGE",
          message:
            groupSpanOffset > 0
              ? `Staggered group action overflows timeline duration (last child ends at ${(act.startS + groupSpanOffset + act.durationS).toFixed(2)}s > ${durationS.toFixed(2)}s).`
              : "Action interval exceeds timeline duration.",
          pointer: ap,
        });
      }
      if (
        act.kind === "draw_connector" &&
        node &&
        node.type !== "connector" &&
        node.type !== "parametric_membrane" &&
        node.type !== "parametric_dna"
      ) {
        issues.push({
          severity: "error",
          code: "MOTION_DRAW_NON_CONNECTOR",
          message: `draw_connector targeted unsupported node "${tr.nodeId}" (${node.type}).`,
          pointer: `${ap}/kind`,
        });
      }
      if (node?.type === "scale_bar" && (act.kind === "scale_pop" || act.kind === "slide_in" || act.kind === "move_to")) {
        issues.push({
          severity: "error",
          code: "MOTION_SCALE_BAR_TRANSFORM",
          message: `Independent transform "${act.kind}" is forbidden on scale_bar "${tr.nodeId}".`,
          pointer: `${ap}/kind`,
        });
      }
      if (act.kind === "slide_in") {
        if (!Number.isFinite(act.offsetMm[0]) || !Number.isFinite(act.offsetMm[1])) {
          issues.push({ severity: "error", code: "MOTION_SLIDE_OFFSET", message: "slide_in offsetMm must be finite numbers.", pointer: `${ap}/offsetMm` });
        }
      }
      if (act.kind === "move_to") {
        if (!Number.isFinite(act.dxMm) || Math.abs(act.dxMm) > MAX_MOVE_TO_MM) {
          issues.push({ severity: "error", code: "MOTION_MOVE_RANGE", message: "move_to dxMm must be within [-500, 500].", pointer: `${ap}/dxMm` });
        }
        if (!Number.isFinite(act.dyMm) || Math.abs(act.dyMm) > MAX_MOVE_TO_MM) {
          issues.push({ severity: "error", code: "MOTION_MOVE_RANGE", message: "move_to dyMm must be within [-500, 500].", pointer: `${ap}/dyMm` });
        }
        if (act.fromDxMm !== undefined && (!Number.isFinite(act.fromDxMm) || Math.abs(act.fromDxMm) > MAX_MOVE_TO_MM)) {
          issues.push({ severity: "error", code: "MOTION_MOVE_RANGE", message: "move_to fromDxMm must be within [-500, 500].", pointer: `${ap}/fromDxMm` });
        }
        if (act.fromDyMm !== undefined && (!Number.isFinite(act.fromDyMm) || Math.abs(act.fromDyMm) > MAX_MOVE_TO_MM)) {
          issues.push({ severity: "error", code: "MOTION_MOVE_RANGE", message: "move_to fromDyMm must be within [-500, 500].", pointer: `${ap}/fromDyMm` });
        }
        if (act.arcMm !== undefined && (!Number.isFinite(act.arcMm) || Math.abs(act.arcMm) > MAX_MOVE_TO_MM)) {
          issues.push({ severity: "error", code: "MOTION_MOVE_RANGE", message: "move_to arcMm must be within [-500, 500].", pointer: `${ap}/arcMm` });
        }
      }
      if (act.kind === "fade_out") {
        if (act.toOpacity !== undefined && (!Number.isFinite(act.toOpacity) || act.toOpacity < 0 || act.toOpacity > 1)) {
          issues.push({ severity: "error", code: "MOTION_FADE_OPACITY", message: "fade_out toOpacity must be in [0, 1].", pointer: `${ap}/toOpacity` });
        }
        if (act.scaleEnd !== undefined && (!Number.isFinite(act.scaleEnd) || act.scaleEnd < 0.05 || act.scaleEnd > 2.0)) {
          issues.push({ severity: "error", code: "MOTION_SCALE_RANGE", message: "fade_out scaleEnd must be in [0.05, 2.0].", pointer: `${ap}/scaleEnd` });
        }
        if (node?.type === "scale_bar" && act.scaleEnd !== undefined && Math.abs(act.scaleEnd - 1.0) > 1e-6) {
          issues.push({ severity: "error", code: "MOTION_SCALE_BAR_TRANSFORM", message: `fade_out scaleEnd != 1 is forbidden on scale_bar "${tr.nodeId}".`, pointer: `${ap}/scaleEnd` });
        }
      }
      if (act.kind === "clip_reveal" && act.direction !== undefined && !VALID_CLIP_DIRECTIONS.has(act.direction)) {
        issues.push({ severity: "error", code: "MOTION_CLIP_DIRECTION", message: "clip_reveal direction must be a valid wipe direction.", pointer: `${ap}/direction` });
      }
      if (act.kind === "scale_pop" && (!Number.isFinite(act.fromScale) || act.fromScale < 0.05 || act.fromScale > 4.0)) {
        issues.push({ severity: "error", code: "MOTION_SCALE_RANGE", message: "scale_pop fromScale must be in [0.05, 4.0].", pointer: `${ap}/fromScale` });
      }
      if (act.kind === "caption_type" && !beatIds.has(act.beatId)) {
        issues.push({ severity: "error", code: "MOTION_DANGLING_BEAT", message: `caption_type references missing beat "${act.beatId}".`, pointer: `${ap}/beatId` });
      }
      if (act.kind === "camera_move") {
        if (!Number.isFinite(act.camera[0]) || !Number.isFinite(act.camera[1])) {
          issues.push({ severity: "error", code: "MOTION_CAMERA_CENTER", message: "camera_move center coordinates must be finite numbers.", pointer: `${ap}/camera` });
        }
        if (!Number.isFinite(act.camera[2]) || act.camera[2] < 1.0 || act.camera[2] > 8.0) {
          issues.push({ severity: "error", code: "MOTION_CAMERA_ZOOM", message: "camera_move zoom must be in [1.0, 8.0].", pointer: `${ap}/camera/2` });
        }
      }
      if (act.kind === "focus_spotlight" && (!Number.isFinite(act.dimOpacity) || act.dimOpacity < 0.1 || act.dimOpacity > 1.0)) {
        issues.push({ severity: "error", code: "MOTION_SPOTLIGHT_OPACITY", message: "focus_spotlight dimOpacity must be in [0.1, 1.0].", pointer: `${ap}/dimOpacity` });
      }
      if (act.kind === "pulse_highlight" && (!Number.isFinite(act.strength) || act.strength < 0 || act.strength > 1.0)) {
        issues.push({ severity: "error", code: "MOTION_PULSE_STRENGTH", message: "pulse_highlight strength must be in [0, 1].", pointer: `${ap}/strength` });
      }
    });
  });

  if (totalActions > 16384) {
    issues.push({ severity: "error", code: "MOTION_TOO_MANY_ACTIONS", message: "Total action count exceeds 16,384.", pointer: "/motion/tracks" });
  }

  if (m.beats.length === 0 && totalActions === 0) {
    issues.push({
      severity: "warning",
      code: "MOTION_EMPTY_TIMELINE",
      message: "Timeline has no beats or node tracks yet.",
      pointer: "/motion",
    });
  }

  // Loop endpoint continuity check (compare unwrapped start vs near-end; skip nodes invisible at both ends!)
  if (m.seamlessLoop && Number.isFinite(durationS) && durationS >= 1.0 && !issues.some((x) => x.severity === "error")) {
    const plan = compileMotionPlan(doc);
    const f0 = evaluateMotion(doc, 0, { plan });
    const fEnd = evaluateMotion(doc, Math.max(0, durationS - 1e-4), { plan });
    const camDiff =
      Math.hypot(f0.camera.centerMm[0] - fEnd.camera.centerMm[0], f0.camera.centerMm[1] - fEnd.camera.centerMm[1]) +
      Math.abs(f0.camera.zoom - fEnd.camera.zoom);
    let maxNodeDiff = 0;
    for (const [id, s0] of f0.nodes) {
      const s1 = fEnd.nodes.get(id);
      if (!s1) continue;
      if (!s0.visible && !s1.visible) continue; // Invisible at both ends (e.g. slide_in + fade_out) is visually continuous!
      maxNodeDiff = Math.max(
        maxNodeDiff,
        Math.abs(s0.opacity - s1.opacity),
        Math.abs(s0.scale - s1.scale),
        Math.hypot(s0.translateMm[0] - s1.translateMm[0], s0.translateMm[1] - s1.translateMm[1]),
      );
    }
    if (camDiff > 0.05 || maxNodeDiff > 0.05) {
      issues.push({
        severity: "warning",
        code: "MOTION_LOOP_DISCONTINUITY",
        message: "Seamless loop start and end frames do not match smoothly.",
        pointer: "/motion/seamlessLoop",
      });
    }
  }

  const valid = !issues.some((i) => i.severity === "error");
  return { valid, frameCount, durationS: Number.isFinite(durationS) ? durationS : 0, creditCount, issues };
}
