// Deterministic zero-AI Auto-Animate recipes producing valid `Motion` objects
// passing `validateDoc` and `encodeCanonical` round-trips on ANY FigSmithDocV1.
import { creditsInUse, isZeroAttributionSpdx } from "../audit/presentation";
import { compareUtf8, roundAway } from "../scene/canonical";
import { parentMap, union, worldBounds } from "../scene/geometry";
import type { Box, ConnectorNode, FigSmithDocV1, GroupNode, Id, SceneNode } from "../scene/types";
import { clamp } from "./easing";
import {
  MOTION_PRESETS,
  type CopilotMotionBrief,
  type Motion,
  type MotionAction,
  type MotionBackdrop,
  type MotionBeat,
  type MotionCitation,
  type MotionPreset,
  type MotionRecipeId,
  type NodeTrack,
} from "./types";

const r3 = (x: number): number => roundAway(x, 3);

function sanitizeText(raw: string, maxScalars: number): string {
  const cleaned = raw.replace(/[\x00-\x1F\x7F]+/g, " ").replace(/\s+/g, " ").trim();
  const chars = [...cleaned];
  if (chars.length <= maxScalars) return cleaned;
  return chars.slice(0, Math.max(0, maxScalars - 1)).join("").trimEnd() + "…";
}

function visibleNodeIds(doc: FigSmithDocV1): Id[] {
  const hiddenLayerNodes = new Set<Id>();
  const pm = parentMap(doc);
  const layerVis = new Map<Id, boolean>();
  for (const l of doc.layers) layerVis.set(l.id, l.visible);

  const isEffectiveVisible = (id: Id): boolean => {
    let cur: Id | null = id;
    while (cur) {
      const n: SceneNode | undefined = doc.nodes[cur];
      if (!n || !n.visible) return false;
      const meta = pm.get(cur);
      if (meta && !layerVis.get(meta.layer)) return false;
      cur = meta?.parent ?? null;
    }
    return true;
  };

  const out: Id[] = [];
  for (const id of Object.keys(doc.nodes).sort(compareUtf8)) {
    if (isEffectiveVisible(id)) out.push(id);
    else hiddenLayerNodes.add(id);
  }
  void hiddenLayerNodes;
  return out;
}

function boxCenter(b: Box): [number, number] {
  return [b.x + b.w / 2, b.y + b.h / 2];
}

function cameraForBox(doc: FigSmithDocV1, b: Box, preset: MotionPreset, paddingFrac = 0.14, maxZoom = 2.6): [number, number, number] {
  const spec = MOTION_PRESETS[preset];
  const abW = doc.artboard.widthMm;
  const abH = doc.artboard.heightMm;
  const fitW0 = Math.max(abW, abH * spec.aspect);
  const padW = b.w * (1 + paddingFrac * 2);
  const padH = b.h * (1 + paddingFrac * 2);
  const needW = Math.max(padW, padH * spec.aspect, fitW0 / maxZoom);
  const zoom = clamp(fitW0 / Math.max(1e-3, needW), 1.0, maxZoom);
  const cx = clamp(b.x + b.w / 2, 0, abW);
  const cy = clamp(b.y + b.h / 2, 0, abH);
  return [r3(cx), r3(cy), r3(zoom)];
}

function overviewCamera(doc: FigSmithDocV1): [number, number, number] {
  return [r3(doc.artboard.widthMm / 2), r3(doc.artboard.heightMm / 2), 1];
}

function unionBoxes(ids: Id[], bounds: Map<Id, Box>): Box | null {
  let acc: Box | null = null;
  for (const id of ids) {
    const b = bounds.get(id);
    if (b) acc = acc ? union(acc, b) : b;
  }
  return acc;
}

function seedCaptionFromNodes(doc: FigSmithDocV1, ids: Id[], bounds: Map<Id, Box>, fallback: string): string {
  const texts: { text: string; fontPt: number; bold: boolean; y: number }[] = [];
  for (const id of ids) {
    const n = doc.nodes[id];
    if (n?.type === "text") {
      const txt = n.runs.map((r) => r.text).join("").trim();
      if (!txt) continue;
      const b = bounds.get(id);
      texts.push({
        text: txt,
        fontPt: n.fontPt,
        bold: n.runs.some((r) => r.bold),
        y: b ? b.y : 0,
      });
    }
  }
  if (!texts.length) return sanitizeText(fallback, 180);
  texts.sort((a, b) => (b.bold ? 1 : 0) - (a.bold ? 1 : 0) || b.fontPt - a.fontPt || a.y - b.y);
  return sanitizeText(texts[0].text, 180);
}

function finalizeTracks(map: Map<Id, MotionAction[]>, durationS: number): NodeTrack[] {
  const tracks: NodeTrack[] = [];
  const ids = [...map.keys()].sort(compareUtf8);
  for (const nodeId of ids) {
    const raw = map.get(nodeId) ?? [];
    if (!raw.length) continue;
    const actions: MotionAction[] = [];
    for (const a of raw) {
      const startS = r3(clamp(a.startS, 0, Math.max(0, durationS - 0.1)));
      const maxDur = Math.max(0.1, durationS - startS);
      const durS = r3(clamp(a.durationS, 0.1, maxDur));
      if (startS + durS > durationS) {
        const adjDur = r3(Math.max(0.05, durationS - startS));
        if (adjDur <= 0.01) continue;
        actions.push({ ...a, startS, durationS: adjDur });
      } else {
        actions.push({ ...a, startS, durationS: durS });
      }
    }
    actions.sort((a, b) => a.startS - b.startS || compareUtf8(a.kind, b.kind));
    if (actions.length) tracks.push({ nodeId, actions });
  }
  return tracks;
}

function pushAction(map: Map<Id, MotionAction[]>, nodeId: Id, action: MotionAction) {
  let arr = map.get(nodeId);
  if (!arr) {
    arr = [];
    map.set(nodeId, arr);
  }
  arr.push(action);
}

function buildEmptyMotion(
  doc: FigSmithDocV1,
  preset: MotionPreset,
  durationS: number,
  backdrop: MotionBackdrop,
  seamlessLoop: boolean,
  citation: MotionCitation | null,
): Motion {
  return {
    version: 1,
    preset,
    durationS: r3(clamp(durationS, 1, 120)),
    seamlessLoop,
    backdrop,
    citation,
    beats: [
      {
        id: "beat-1",
        title: sanitizeText(doc.title || "Overview", 80),
        caption: sanitizeText(doc.title || "Figure overview", 180),
        startS: 0,
        endS: r3(clamp(durationS, 1, 120)),
        camera: overviewCamera(doc),
        spotlight: null,
      },
    ],
    tracks: [],
  };
}

/** 1. Left-to-Right Pathway Walkthrough (Kahn topological ordering + spatial fallback + connector draw-on). */
function buildPathwayRecipe(
  doc: FigSmithDocV1,
  preset: MotionPreset,
  durationS: number,
  backdrop: MotionBackdrop,
  citation: MotionCitation | null,
): Motion {
  const vis = visibleNodeIds(doc);
  if (vis.length === 0) return buildEmptyMotion(doc, preset, durationS, backdrop, false, citation);

  const pm = parentMap(doc);
  const bounds = new Map<Id, Box>();
  for (const id of vis) {
    const b = worldBounds(doc, id, pm);
    if (b) bounds.set(id, b);
  }

  const abArea = Math.max(1, doc.artboard.widthMm * doc.artboard.heightMm);
  const bgIds: Id[] = [];
  const connectorIds: Id[] = [];
  const contentIds: Id[] = [];
  const visSet = new Set(vis);

  for (const id of vis) {
    const n = doc.nodes[id];
    if (n.type === "scale_bar") continue;
    if (n.type === "group") continue; // animate leaves cleanly while keeping group containers visible
    if (n.type === "connector") {
      connectorIds.push(id);
    } else if (n.type === "parametric_membrane" || n.type === "parametric_dna") {
      bgIds.push(id);
    } else if (n.type === "shape") {
      const b = bounds.get(id);
      if (b && b.w * b.h >= abArea * 0.22) bgIds.push(id);
      else contentIds.push(id);
    } else {
      contentIds.push(id);
    }
  }

  // Topological sort on contentIds via connectors
  const contentSet = new Set(contentIds);
  const adj = new Map<Id, Id[]>();
  const indeg = new Map<Id, number>();
  for (const id of contentIds) {
    adj.set(id, []);
    indeg.set(id, 0);
  }
  for (const cid of connectorIds) {
    const c = doc.nodes[cid] as ConnectorNode;
    if (contentSet.has(c.from.nodeId) && contentSet.has(c.to.nodeId) && c.from.nodeId !== c.to.nodeId) {
      adj.get(c.from.nodeId)!.push(c.to.nodeId);
      indeg.set(c.to.nodeId, (indeg.get(c.to.nodeId) ?? 0) + 1);
    }
  }

  const spatialScore = (id: Id): number => {
    const b = bounds.get(id);
    if (!b) return 0;
    const [cx, cy] = boxCenter(b);
    return cx + 0.25 * cy;
  };
  const cmpSpatial = (a: Id, b: Id) => spatialScore(a) - spatialScore(b) || compareUtf8(a, b);

  const levels: Id[][] = [];
  const remaining = new Set(contentIds);
  while (remaining.size > 0) {
    let ready = [...remaining].filter((id) => (indeg.get(id) ?? 0) <= 0).sort(cmpSpatial);
    if (ready.length === 0) {
      // Break cycle deterministically with leftmost node
      ready = [[...remaining].sort(cmpSpatial)[0]];
    }
    levels.push(ready);
    for (const id of ready) {
      remaining.delete(id);
      for (const nxt of adj.get(id) ?? []) {
        indeg.set(nxt, (indeg.get(nxt) ?? 0) - 1);
      }
    }
  }

  // Normalize into 1..4 clean visual stages
  let stages: Id[][] = [];
  if (levels.length === 0) {
    stages = bgIds.length ? [bgIds] : [vis];
  } else if (levels.length === 1 && levels[0].length >= 4) {
    const sorted = [...levels[0]].sort(cmpSpatial);
    const k = Math.min(3, Math.max(2, Math.ceil(sorted.length / 4)));
    for (let i = 0; i < k; i++) {
      const a = Math.floor((i * sorted.length) / k);
      const b = Math.floor(((i + 1) * sorted.length) / k);
      if (b > a) stages.push(sorted.slice(a, b));
    }
  } else if (levels.length > 4) {
    const k = 4;
    for (let i = 0; i < k; i++) stages.push([]);
    levels.forEach((lvl, idx) => {
      const bucket = Math.min(k - 1, Math.floor((idx * k) / levels.length));
      stages[bucket].push(...lvl);
    });
    stages = stages.filter((s) => s.length > 0);
  } else {
    stages = levels;
  }

  const tracks = new Map<Id, MotionAction[]>();
  const nodeEnterEnd = new Map<Id, number>();

  const activeWindow = durationS * 0.78;
  const bgEnd = bgIds.length > 0 ? Math.min(1.1, activeWindow * 0.16) : 0;

  // Background structures fade/reveal first
  bgIds.sort(cmpSpatial).forEach((id, idx) => {
    const n = doc.nodes[id];
    const startS = r3(Math.min(bgEnd * 0.5, idx * 0.12));
    const durS = r3(Math.max(0.4, bgEnd - startS));
    const kind = n.type === "parametric_membrane" || n.type === "parametric_dna" ? "reveal" : "fade_in";
    pushAction(tracks, id, { kind, startS, durationS: durS, easing: "ease_out" });
    nodeEnterEnd.set(id, startS + durS);
  });

  const stageSpanStart = bgIds.length > 0 ? bgEnd * 0.65 : 0;
  const stageWindow = Math.max(0.8, activeWindow - stageSpanStart);
  const perStage = stageWindow / Math.max(1, stages.length);

  const beats: MotionBeat[] = [];
  stages.forEach((stage, sIdx) => {
    const bStart = r3(sIdx === 0 ? 0 : stageSpanStart + sIdx * perStage);
    const bEnd = r3(sIdx === stages.length - 1 ? activeWindow : stageSpanStart + (sIdx + 1) * perStage);
    const stageStart = stageSpanStart + sIdx * perStage;
    const staggerStep = Math.min(0.14, (perStage * 0.45) / Math.max(1, stage.length));

    stage.forEach((id, i) => {
      const n = doc.nodes[id];
      const t0 = r3(stageStart + i * staggerStep);
      const dur = r3(clamp(perStage * 0.42, 0.35, 0.85));
      if (n.type === "text") {
        pushAction(tracks, id, { kind: "slide_in", offsetMm: [0, 3], startS: t0, durationS: dur, easing: "ease_out" });
      } else if (n.type === "icon" || n.type === "labware" || n.type === "shape") {
        pushAction(tracks, id, { kind: "scale_pop", fromScale: 0.84, startS: t0, durationS: dur, easing: "spring" });
      } else {
        pushAction(tracks, id, { kind: "fade_in", startS: t0, durationS: dur, easing: "ease_out" });
      }
      nodeEnterEnd.set(id, t0 + dur);
    });

    const stageBox = unionBoxes(stage, bounds);
    const cam = stageBox && stages.length > 1 ? cameraForBox(doc, stageBox, preset, 0.22, 1.85) : overviewCamera(doc);
    const title = sanitizeText(stages.length === 1 ? doc.title || "Pathway" : `Step ${sIdx + 1} · Pathway`, 80);
    const caption = seedCaptionFromNodes(doc, stage, bounds, sIdx === 0 ? doc.title || "Initiation" : `Pathway stage ${sIdx + 1}`);
    const spotIds = stages.length > 1 ? stage.filter((id) => visSet.has(id)) : [];
    beats.push({
      id: `beat-stage-${sIdx + 1}`,
      title,
      caption,
      startS: bStart,
      endS: bEnd,
      camera: cam,
      spotlight: spotIds.length > 0 ? { nodeIds: spotIds, dimOpacity: 0.28 } : null,
    });
  });

  // Connectors draw on once their source (and ideally near target) is visible
  connectorIds.sort(cmpSpatial).forEach((cid, idx) => {
    const c = doc.nodes[cid] as ConnectorNode;
    const fromT = nodeEnterEnd.get(c.from.nodeId);
    const toT = nodeEnterEnd.get(c.to.nodeId);
    const baseStart = fromT !== undefined ? fromT - 0.15 : toT !== undefined ? Math.max(0, toT - 0.5) : stageSpanStart + idx * 0.15;
    const startS = r3(clamp(baseStart, 0, Math.max(0.1, activeWindow - 0.55)));
    const durS = r3(clamp(0.75, 0.35, Math.max(0.35, activeWindow - startS)));
    pushAction(tracks, cid, { kind: "draw_connector", startS, durationS: durS, easing: "ease_out" });
  });

  // Final full-pathway overview beat
  const lastEnd = beats.length ? beats[beats.length - 1].endS : 0;
  if (durationS - lastEnd >= 0.25) {
    beats.push({
      id: "beat-overview",
      title: sanitizeText("Complete Pathway", 80),
      caption: sanitizeText(doc.title || "Full scientific pathway", 180),
      startS: lastEnd,
      endS: r3(durationS),
      camera: overviewCamera(doc),
      spotlight: null,
    });
  }

  return {
    version: 1,
    preset,
    durationS: r3(durationS),
    seamlessLoop: false,
    backdrop,
    citation,
    beats,
    tracks: finalizeTracks(tracks, durationS),
  };
}

/** 2. Panel-by-Panel Paper Reveal (multi-panel log-zoom tour, spatial quadrant fallback). */
function buildPanelsRecipe(
  doc: FigSmithDocV1,
  preset: MotionPreset,
  durationS: number,
  backdrop: MotionBackdrop,
  citation: MotionCitation | null,
): Motion {
  const vis = visibleNodeIds(doc);
  if (vis.length === 0) return buildEmptyMotion(doc, preset, durationS, backdrop, false, citation);

  const pm = parentMap(doc);
  const bounds = new Map<Id, Box>();
  for (const id of vis) {
    const b = worldBounds(doc, id, pm);
    if (b) bounds.set(id, b);
  }

  // Collect explicit panel groups sorted by panel letter
  const panelGroups = vis
    .map((id) => doc.nodes[id])
    .filter((n): n is GroupNode => n.type === "group" && n.panel !== null)
    .sort((a, b) => compareUtf8(a.panel!.letter.toLowerCase(), b.panel!.letter.toLowerCase()) || compareUtf8(a.id, b.id));

  type VirtualPanel = {
    id: Id;
    label: string;
    spotlightIds: Id[];
    memberIds: Id[];
    box: Box;
  };
  const panels: VirtualPanel[] = [];

  if (panelGroups.length > 0) {
    const gather = (gid: Id): Id[] => {
      const g = doc.nodes[gid];
      if (!g || g.type !== "group") return [];
      const out: Id[] = [];
      for (const c of g.children) {
        if (!doc.nodes[c]) continue;
        out.push(c);
        if (doc.nodes[c].type === "group") out.push(...gather(c));
      }
      return out;
    };
    for (const pg of panelGroups) {
      const b = bounds.get(pg.id);
      if (!b) continue;
      panels.push({
        id: pg.id,
        label: `Panel ${pg.panel!.letter}`,
        spotlightIds: [pg.id],
        memberIds: gather(pg.id),
        box: b,
      });
    }
  } else {
    // Fallback: linked panels or spatial left-to-right partitions
    const linked = vis.filter((id) => doc.nodes[id].type === "linked_panel");
    if (linked.length >= 2) {
      linked
        .sort((a, b) => (bounds.get(a)?.x ?? 0) - (bounds.get(b)?.x ?? 0) || compareUtf8(a, b))
        .forEach((id, i) => {
          const b = bounds.get(id);
          if (!b) return;
          panels.push({
            id,
            label: `Panel ${String.fromCharCode(65 + i)}`,
            spotlightIds: [id],
            memberIds: [id],
            box: b,
          });
        });
    } else {
      const leafIds = vis.filter((id) => {
        const t = doc.nodes[id].type;
        return t !== "group" && t !== "scale_bar";
      });
      const sorted = [...leafIds].sort((a, b) => (bounds.get(a)?.x ?? 0) - (bounds.get(b)?.x ?? 0) || compareUtf8(a, b));
      const count = sorted.length >= 6 ? 3 : sorted.length >= 2 ? 2 : 1;
      for (let i = 0; i < count; i++) {
        const slice = sorted.slice(Math.floor((i * sorted.length) / count), Math.floor(((i + 1) * sorted.length) / count));
        const b = unionBoxes(slice, bounds);
        if (!b || !slice.length) continue;
        panels.push({
          id: `quad-${i + 1}`,
          label: `Section ${String.fromCharCode(65 + i)}`,
          spotlightIds: slice,
          memberIds: slice,
          box: b,
        });
      }
    }
  }

  if (panels.length === 0) return buildEmptyMotion(doc, preset, durationS, backdrop, false, citation);

  const beats: MotionBeat[] = [];
  const tracks = new Map<Id, MotionAction[]>();

  const introEnd = r3(clamp(durationS * 0.14, 0.15, Math.min(2.2, durationS * 0.25)));
  const minOutroStart = r3(Math.min(durationS - 0.15, introEnd + Math.max(0.2, durationS * 0.45)));
  const outroStart = r3(clamp(durationS * 0.84, minOutroStart, Math.max(minOutroStart, durationS - 0.15)));

  beats.push({
    id: "beat-intro",
    title: sanitizeText(doc.title || "Figure Overview", 80),
    caption: sanitizeText(doc.title || "Overview of all panels", 180),
    startS: 0,
    endS: introEnd,
    camera: overviewCamera(doc),
    spotlight: null,
  });

  const panelSpan = Math.max(0.5, outroStart - introEnd);
  const perPanel = panelSpan / panels.length;

  panels.forEach((p, idx) => {
    const startS = r3(introEnd + idx * perPanel);
    const endS = r3(idx === panels.length - 1 ? outroStart : introEnd + (idx + 1) * perPanel);
    const cam = cameraForBox(doc, p.box, preset, 0.1, 3.2);
    const cap = seedCaptionFromNodes(doc, p.memberIds, bounds, `${p.label} detail`);

    beats.push({
      id: `beat-panel-${idx + 1}`,
      title: sanitizeText(p.label, 80),
      caption: cap,
      startS,
      endS,
      camera: cam,
      spotlight: { nodeIds: p.spotlightIds, dimOpacity: 0.22 },
    });

    // Reveal panel children cleanly inside this beat
    const animMembers = p.memberIds.filter((mid) => {
      const t = doc.nodes[mid]?.type;
      return t && t !== "scale_bar" && t !== "group";
    });
    const revealWindow = Math.min(1.1, perPanel * 0.42);
    const step = revealWindow / Math.max(1, animMembers.length);
    animMembers.forEach((mid, j) => {
      const n = doc.nodes[mid];
      const t0 = r3(startS + j * Math.min(0.08, step));
      const dur = r3(clamp(perPanel * 0.28, 0.3, 0.75));
      if (n.type === "connector") {
        pushAction(tracks, mid, { kind: "draw_connector", startS: t0, durationS: dur, easing: "ease_out" });
      } else if (n.type === "icon") {
        pushAction(tracks, mid, { kind: "scale_pop", fromScale: 0.86, startS: t0, durationS: dur, easing: "spring" });
      } else {
        pushAction(tracks, mid, { kind: "fade_in", startS: t0, durationS: dur, easing: "ease_out" });
      }
    });
  });

  beats.push({
    id: "beat-outro",
    title: sanitizeText("Complete Figure", 80),
    caption: sanitizeText(doc.title || "Full publication figure", 180),
    startS: outroStart,
    endS: r3(durationS),
    camera: overviewCamera(doc),
    spotlight: null,
  });

  return {
    version: 1,
    preset,
    durationS: r3(durationS),
    seamlessLoop: false,
    backdrop,
    citation,
    beats,
    tracks: finalizeTracks(tracks, durationS),
  };
}

/** 3. Zoom Spotlight Tour (spatial clustering into 2..4 hubs with terracotta/cyan focus rings). */
function buildSpotlightRecipe(
  doc: FigSmithDocV1,
  preset: MotionPreset,
  durationS: number,
  backdrop: MotionBackdrop,
  citation: MotionCitation | null,
): Motion {
  const vis = visibleNodeIds(doc);
  if (vis.length === 0) return buildEmptyMotion(doc, preset, durationS, backdrop, false, citation);

  const pm = parentMap(doc);
  const bounds = new Map<Id, Box>();
  for (const id of vis) {
    const b = worldBounds(doc, id, pm);
    if (b) bounds.set(id, b);
  }

  const focalCandidates = vis.filter((id) => {
    const t = doc.nodes[id].type;
    return t !== "group" && t !== "scale_bar" && t !== "connector" && bounds.has(id);
  });
  if (focalCandidates.length === 0) return buildEmptyMotion(doc, preset, durationS, backdrop, false, citation);

  // Single-linkage spatial clustering
  const radius = 0.22 * Math.min(doc.artboard.widthMm, doc.artboard.heightMm);
  const visited = new Set<Id>();
  const clusters: Id[][] = [];

  for (const seed of focalCandidates) {
    if (visited.has(seed)) continue;
    const queue = [seed];
    const cluster: Id[] = [];
    visited.add(seed);
    while (queue.length > 0) {
      const cur = queue.shift()!;
      cluster.push(cur);
      const cb = bounds.get(cur)!;
      const [cx, cy] = boxCenter(cb);
      for (const other of focalCandidates) {
        if (visited.has(other)) continue;
        const ob = bounds.get(other)!;
        const [ox, oy] = boxCenter(ob);
        if (Math.hypot(ox - cx, oy - cy) <= radius) {
          visited.add(other);
          queue.push(other);
        }
      }
    }
    clusters.push(cluster);
  }

  // Pick top 3..4 highest-density hubs sorted in reading order
  const hubs = clusters
    .sort((a, b) => b.length - a.length || compareUtf8(a[0], b[0]))
    .slice(0, 4)
    .map((ids) => ({ ids, box: unionBoxes(ids, bounds)! }))
    .filter((h) => Boolean(h.box))
    .sort((a, b) => {
      const ay = Math.round(a.box.y / 30);
      const by = Math.round(b.box.y / 30);
      return ay - by || a.box.x - b.box.x;
    });

  const beats: MotionBeat[] = [];
  const tracks = new Map<Id, MotionAction[]>();

  const introEnd = r3(clamp(durationS * 0.16, 0.15, Math.min(2.4, durationS * 0.25)));
  const minOutroStart = r3(Math.min(durationS - 0.15, introEnd + Math.max(0.2, durationS * 0.45)));
  const outroStart = r3(clamp(durationS * 0.84, minOutroStart, Math.max(minOutroStart, durationS - 0.15)));

  // Establish full figure cleanly first (context before zoom)
  const introStep = Math.min(0.05, (introEnd * 0.65) / Math.max(1, focalCandidates.length));
  focalCandidates.forEach((id, i) => {
    pushAction(tracks, id, {
      kind: "fade_in",
      startS: r3(i * introStep),
      durationS: r3(Math.min(0.55, introEnd * 0.5)),
      easing: "ease_out",
    });
  });

  beats.push({
    id: "beat-context",
    title: sanitizeText(doc.title || "Full Context", 80),
    caption: sanitizeText(doc.title || "Establishing overview before spotlight tour", 180),
    startS: 0,
    endS: introEnd,
    camera: overviewCamera(doc),
    spotlight: null,
  });

  const hubSpan = Math.max(0.5, outroStart - introEnd);
  const perHub = hubSpan / Math.max(1, hubs.length);
  hubs.forEach((hub, idx) => {
    const startS = r3(introEnd + idx * perHub);
    const endS = r3(idx === hubs.length - 1 ? outroStart : introEnd + (idx + 1) * perHub);
    const cam = cameraForBox(doc, hub.box, preset, 0.14, 2.5);
    const cap = seedCaptionFromNodes(doc, hub.ids, bounds, `Spotlight ${idx + 1}`);
    beats.push({
      id: `beat-spot-${idx + 1}`,
      title: sanitizeText(`Focus ${idx + 1}`, 80),
      caption: cap,
      startS,
      endS,
      camera: cam,
      spotlight: { nodeIds: hub.ids, dimOpacity: 0.25 },
    });

    // Subtle emphasis pulse on focal icon/node in the hub
    const hero = hub.ids.find((id) => doc.nodes[id].type === "icon") ?? hub.ids[0];
    if (hero) {
      const pStart = r3(startS + perHub * 0.25);
      const pDur = r3(clamp(perHub * 0.45, 0.4, 1.2));
      if (pStart + pDur <= durationS) {
        pushAction(tracks, hero, { kind: "pulse_highlight", strength: 0.65, startS: pStart, durationS: pDur, easing: "ease_in_out" });
      }
    }
  });

  beats.push({
    id: "beat-return",
    title: sanitizeText("Overview", 80),
    caption: sanitizeText(doc.title || "Complete figure overview", 180),
    startS: outroStart,
    endS: r3(durationS),
    camera: overviewCamera(doc),
    spotlight: null,
  });

  return {
    version: 1,
    preset,
    durationS: r3(durationS),
    seamlessLoop: false,
    backdrop,
    citation,
    beats,
    tracks: finalizeTracks(tracks, durationS),
  };
}

/** 4. Seamless Looping Abstract (all primary art visible at t=0; exact match between t=0 and t=durationS). */
function buildLoopRecipe(
  doc: FigSmithDocV1,
  preset: MotionPreset,
  durationS: number,
  backdrop: MotionBackdrop,
  citation: MotionCitation | null,
): Motion {
  const vis = visibleNodeIds(doc);
  if (vis.length === 0) return buildEmptyMotion(doc, preset, durationS, backdrop, true, citation);

  const pm = parentMap(doc);
  const bounds = new Map<Id, Box>();
  for (const id of vis) {
    const b = worldBounds(doc, id, pm);
    if (b) bounds.set(id, b);
  }

  const pulseTargets = vis
    .filter((id) => {
      const t = doc.nodes[id].type;
      return t === "icon" || t === "labware" || t === "microplate" || t === "shape";
    })
    .sort((a, b) => (bounds.get(a)?.x ?? 0) - (bounds.get(b)?.x ?? 0) || compareUtf8(a, b))
    .slice(0, 12);

  const tracks = new Map<Id, MotionAction[]>();
  const margin = Math.min(0.35, durationS * 0.08);
  const usable = Math.max(0.6, durationS - margin * 2);

  // Staggered highlight pulses strictly inside [margin, durationS - margin]
  // Since pulse_highlight uses sin(pi*u), value is exact 0 at t=0 and t=durationS!
  const pulseDur = r3(clamp(usable * 0.28, 0.5, 1.8));
  const step = pulseTargets.length > 1 ? (usable - pulseDur) / (pulseTargets.length - 1) : 0;
  pulseTargets.forEach((id, i) => {
    const startS = r3(margin + i * step);
    pushAction(tracks, id, {
      kind: "pulse_highlight",
      strength: 0.7,
      startS,
      durationS: pulseDur,
      easing: "ease_in_out",
    });
  });

  // Gentle reversible camera breath: 1.00 -> 1.04 -> 1.00 returning cleanly before durationS
  const anchorId = pulseTargets[0] ?? vis[0];
  const [cx, cy] = [r3(doc.artboard.widthMm / 2), r3(doc.artboard.heightMm / 2)];
  const half = r3(usable / 2);
  if (anchorId && half >= 0.3) {
    pushAction(tracks, anchorId, {
      kind: "camera_move",
      camera: [cx, cy, 1.04],
      startS: r3(margin),
      durationS: half,
      easing: "ease_in_out",
    });
    pushAction(tracks, anchorId, {
      kind: "camera_move",
      camera: [cx, cy, 1.0],
      startS: r3(margin + half),
      durationS: half,
      easing: "ease_in_out",
    });
  }

  const beats: MotionBeat[] = [
    {
      id: "beat-loop",
      title: sanitizeText(doc.title || "Looping Abstract", 80),
      caption: sanitizeText(doc.title || "Continuous scientific overview", 180),
      startS: 0,
      endS: r3(durationS),
      camera: [cx, cy, 1.0],
      spotlight: null,
    },
  ];

  return {
    version: 1,
    preset,
    durationS: r3(durationS),
    seamlessLoop: true,
    backdrop,
    citation,
    beats,
    tracks: finalizeTracks(tracks, durationS),
  };
}

export function generateMotionRecipe(
  doc: FigSmithDocV1,
  recipe: MotionRecipeId,
  opts?: {
    preset?: MotionPreset;
    durationS?: number;
    backdrop?: MotionBackdrop;
    citation?: MotionCitation | null;
  },
): Motion {
  const preset: MotionPreset = opts?.preset ?? doc.motion?.preset ?? "tweet-16x9";
  const spec = MOTION_PRESETS[preset];
  const defaultDur = recipe === "loop" ? 8 : spec.defaultDurationS;
  const hasRequiredCredits = creditsInUse(doc).some((c) => !isZeroAttributionSpdx(c.spdx));
  const minDur = hasRequiredCredits ? 3.0 : 1.0;
  const durationS = clamp(opts?.durationS ?? defaultDur, minDur, 120);
  const backdrop: MotionBackdrop = opts?.backdrop ?? doc.motion?.backdrop ?? spec.defaultBackdrop;
  const citation: MotionCitation | null =
    opts?.citation !== undefined ? opts.citation : (doc.motion?.citation ?? null);

  switch (recipe) {
    case "pathway":
      return buildPathwayRecipe(doc, preset, durationS, backdrop, citation);
    case "panels":
      return buildPanelsRecipe(doc, preset, durationS, backdrop, citation);
    case "spotlight":
      return buildSpotlightRecipe(doc, preset, durationS, backdrop, citation);
    case "loop":
      return buildLoopRecipe(doc, preset, durationS, backdrop, citation);
  }
}

/** Smart default animation when opening Motion Studio or exporting without an existing timeline. */
export function createDefaultMotion(doc: FigSmithDocV1, preset?: MotionPreset): Motion {
  const panelCount = Object.values(doc.nodes).filter((n) => n.type === "group" && n.panel !== null).length;
  const recipe: MotionRecipeId = panelCount >= 2 ? "panels" : "pathway";
  return generateMotionRecipe(doc, recipe, { preset });
}

/** Build an editable Copilot Animate prompt prefill from the open figure and optional brief. */
export function buildAnimatePrefillPrompt(doc: FigSmithDocV1, brief?: Partial<CopilotMotionBrief>): string {
  const preset = brief?.preset ?? doc.motion?.preset ?? "tweet-16x9";
  const spec = MOTION_PRESETS[preset];
  const durationS = brief?.durationS ?? doc.motion?.durationS ?? spec.defaultDurationS;
  const loop = brief?.seamlessLoop ?? doc.motion?.seamlessLoop ?? false;
  const panelCount = Object.values(doc.nodes).filter((n) => n.type === "group" && n.panel !== null).length;
  const styleHint = panelCount >= 2 ? "panel-by-panel walkthrough" : "pathway walkthrough with connector draw-on";

  const parts: string[] = [
    `Create a ${durationS}s ${spec.label} ${loop ? "seamless looping " : ""}${styleHint} animation for "${doc.title || "this figure"}" with smooth spotlighting on key structures and crisp lower-third captions.`,
  ];
  if (brief?.paperTitle) parts.push(`Paper title: "${brief.paperTitle}".`);
  if (brief?.doi) parts.push(`DOI: ${brief.doi}.`);
  if (brief?.keyFinding) parts.push(`Key finding to highlight: ${brief.keyFinding}`);
  parts.push("Preserve the underlying scientific artwork untouched and call validate_motion before finishing.");
  return parts.join(" ");
}
