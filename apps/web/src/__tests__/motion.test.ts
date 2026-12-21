import { describe, expect, it, vi } from "vitest";
import tcrMotionRaw from "../../public/templates/showcase_v2/tcr_cart_synapse_signaling_motion.figsmith?raw";
import lnpMotionRaw from "../../public/templates/showcase_v2/lnp_crispr_in_vivo_3d_motion.figsmith?raw";
import crispriMotionRaw from "../../public/templates/showcase_v2/crispri_pooled_screen_3d_motion.figsmith?raw";
import carTMotionRaw from "../../public/templates/showcase_v2/car_t_solid_tumor_3d_motion.figsmith?raw";
import { ccBy3NoticeMarkdown, creditText, isCreditModified, isZeroAttributionSpdx, legendCredits } from "../audit/presentation";
import { CATALOG, upsertPackIcon } from "../catalog/catalog";
import { recolorSpec } from "../color/recolor";
import {
  clamp,
  cubicInOut,
  easeInOut,
  easeOut,
  evalEasing,
  linear,
  quartOut,
  quintOut,
  smootherstep,
  smoothstep,
  spring,
} from "../motion/easing";
import { compileMotionPlan, evaluateMotion, splitGraphemes, validateMotionLocal } from "../motion/evaluator";
import {
  buildAttributionMarkdown,
  exportMotionVideo,
  pureGifDimensions,
  selectExportBackend,
} from "../motion/exporter";
import { encodeAnimatedGif } from "../motion/gifEncoder";
import { paintMotionHud, wrapTextLines } from "../motion/hudPainter";
import { playbackStore } from "../motion/playbackStore";
import { buildAnimatePrefillPrompt, createDefaultMotion, generateMotionRecipe } from "../motion/recipes";
import {
  MOTION_PRESET_LIST,
  MOTION_PRESETS,
  MOTION_RECIPES,
  type Motion,
  type MotionEasing,
  type MotionExportCapabilities,
} from "../motion/types";
import { extractWebpFramePayload, muxAnimatedWebp, wrapSingleWebpChunk } from "../motion/webpMuxer";
import { buildZipStore, crc32 } from "../motion/zipStore";
import { CanvasRenderer } from "../render/CanvasRenderer";
import { buildDisplayList, slicePathByFraction, type PathDraw, type PushDraw } from "../render/displayList";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import { emptyDoc, makeConnector, makeMembrane, makePanel, makeShape, makeText } from "../scene/factory";
import { applyEdits, DocStore } from "../scene/store";
import type { Cmd, FigSmithDocV1, ScaleBarNode } from "../scene/types";
import { validateDoc } from "../scene/validate";
import { SHOWCASE_STARTERS } from "../templates/templates";
import { SHOWCASE_CREDITS } from "../templates/showcaseCredits";

const noMedia = () => null;
const noCredit = () => undefined;

function buildSyntheticPathwayDoc(): FigSmithDocV1 {
  const base = emptyDoc("motion-test-pathway", "nature-2col", 100, "Synthetic Pathway");
  const a = { ...makeShape(base, [20, 40], "rect", 24, 16), id: "box-a", name: "box-a", fill: "slot1" as const };
  const b = { ...makeShape(base, [120, 40], "rect", 24, 16), id: "box-b", name: "box-b", fill: "slot2" as const };
  const lbl = {
    ...makeText(base, [20, 34], [{ text: "Ligand A", bold: true, italic: false, baseline: "normal", ink: "#000000" }], 8),
    id: "label-a",
    name: "label-a",
  };
  const conn = {
    ...makeConnector(
      base,
      { nodeId: "box-a", port: "E" },
      { nodeId: "box-b", port: "W" },
      "activation",
      "curve",
      { stroke: "stroke", strokePt: 0.9, badge: "+P" },
    ),
    id: "conn-ab",
    name: "conn-ab",
  };
  const trans = {
    ...makeConnector(
      base,
      { nodeId: "box-b", port: "S" },
      { nodeId: "box-a", port: "S" },
      "transport",
      "curve",
      { stroke: "slot3", strokePt: 0.8 },
    ),
    id: "conn-trans",
    name: "conn-trans",
  };
  const doc = applyEdits(
    base,
    [
      { op: "put", node: a },
      { op: "put", node: b },
      { op: "put", node: lbl },
      { op: "put", node: conn },
      { op: "put", node: trans },
      { op: "layers", layers: [{ ...base.layers[0], roots: ["box-a", "box-b", "label-a", "conn-ab", "conn-trans"] }] },
    ],
    noCredit,
  );
  return validateDoc(doc);
}

function buildMultiPanelDoc(): FigSmithDocV1 {
  const base = emptyDoc("motion-test-panels", "nature-2col", 110, "Three Panel Study");
  const sA = { ...makeShape(base, [8, 12], "rect", 28, 22), id: "node-a", name: "node-a", fill: "slot1" as const };
  const tA = {
    ...makeText(base, [10, 8], [{ text: "Panel A Signal", bold: true, italic: false, baseline: "normal", ink: "#000000" }], 8),
    id: "txt-a",
    name: "txt-a",
  };
  const pA = { ...makePanel(base, [4, 4], 48, 92, "a"), id: "panel-a", name: "panel-a", children: ["node-a", "txt-a"] };

  const sB = { ...makeShape(base, [6, 20], "ellipse", 26, 20), id: "node-b", name: "node-b", fill: "slot2" as const };
  const tB = {
    ...makeText(base, [6, 10], [{ text: "Panel B Kinase", bold: true, italic: false, baseline: "normal", ink: "#000000" }], 8),
    id: "txt-b",
    name: "txt-b",
  };
  const pB = { ...makePanel(base, [58, 4], 54, 92, "b"), id: "panel-b", name: "panel-b", children: ["node-b", "txt-b"] };

  const sC = { ...makeShape(base, [6, 16], "rect", 30, 24), id: "node-c", name: "node-c", fill: "slot3" as const };
  const tC = {
    ...makeText(base, [6, 8], [{ text: "Panel C Outcome", bold: true, italic: false, baseline: "normal", ink: "#000000" }], 8),
    id: "txt-c",
    name: "txt-c",
  };
  const pC = { ...makePanel(base, [120, 4], 54, 92, "c"), id: "panel-c", name: "panel-c", children: ["node-c", "txt-c"] };

  const doc = applyEdits(
    base,
    [
      { op: "put", node: sA },
      { op: "put", node: tA },
      { op: "put", node: pA },
      { op: "put", node: sB },
      { op: "put", node: tB },
      { op: "put", node: pB },
      { op: "put", node: sC },
      { op: "put", node: tC },
      { op: "put", node: pC },
      { op: "layers", layers: [{ ...base.layers[0], roots: ["panel-a", "panel-b", "panel-c"] }] },
    ],
    noCredit,
  );
  return validateDoc(doc);
}

function approxPathLen(cmds: Cmd[]): number {
  const s = slicePathByFraction(cmds, 0, 1);
  return s.totalLenMm;
}

describe("Motion Easing & Frozen Presets", () => {
  it("exposes exact frozen presets & recipes matching contract", () => {
    expect(MOTION_PRESET_LIST.map((p) => p.preset)).toEqual([
      "tweet-16x9",
      "social-square-1x1",
      "reel-9x16",
      "journal-abstract-16x9",
      "talk-slide-16x9",
    ]);
    expect(MOTION_PRESETS["journal-abstract-16x9"].defaultBackdrop).toBe("paper");
    expect(MOTION_PRESETS["reel-9x16"].widthPx).toBe(1080);
    expect(MOTION_PRESETS["reel-9x16"].heightPx).toBe(1920);
    expect(MOTION_RECIPES.map((r) => r.id)).toEqual(["pathway", "panels", "spotlight", "loop"]);
  });

  it("satisfies exact 0/1 endpoints, NaN-safe clamping, and spring overshoot", () => {
    const fns = [linear, easeOut, easeInOut, spring, smoothstep, smootherstep, quartOut, quintOut, cubicInOut];
    for (const fn of fns) {
      expect(fn(0)).toBe(0);
      expect(fn(1)).toBe(1);
      expect(fn(-0.5)).toBe(0);
      expect(fn(1.5)).toBe(1);
      expect(fn(Number.NaN)).toBe(0);
    }
    expect(clamp(Number.NaN, 1, 8)).toBe(1);
    expect(clamp(Number.POSITIVE_INFINITY, 1, 8)).toBe(1);
    expect(clamp(5, 10, 4)).toBe(10); // reversed bounds guarded

    const easings: MotionEasing[] = ["linear", "ease_out", "ease_in_out", "spring"];
    for (const e of easings) {
      expect(evalEasing(e, 0)).toBe(0);
      expect(evalEasing(e, 1)).toBe(1);
    }
    let peak = 0;
    for (let i = 0; i <= 200; i++) {
      peak = Math.max(peak, spring(i / 200));
    }
    expect(peak).toBeGreaterThan(1.01);
    expect(peak).toBeLessThan(1.1);
  });
});

describe("Deterministic Motion Evaluator, Multi-Action Ordering & Camera Timeline", () => {
  it("produces byte-deterministic frames on repeated out-of-order evaluations and guards NaN inputs", () => {
    const doc = buildSyntheticPathwayDoc();
    const motion = generateMotionRecipe(doc, "pathway", { durationS: 15 });
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    const f0a = evaluateMotion(animated, 0, { plan });
    const f12a = evaluateMotion(animated, 12.4, { plan });
    const f3a = evaluateMotion(animated, 3.7, { plan });
    const f0b = evaluateMotion(animated, 0, { plan });
    const f3b = evaluateMotion(animated, 3.7, { plan });
    const f12b = evaluateMotion(animated, 12.4, { plan });

    expect(f0a).toEqual(f0b);
    expect(f3a).toEqual(f3b);
    expect(f12a).toEqual(f12b);

    // Out of range & NaN clamp cleanly when seamlessLoop = false
    expect(evaluateMotion(animated, -5, { plan })).toEqual(f0a);
    expect(evaluateMotion(animated, Number.NaN, { plan, aspectOverride: Number.NaN }).camera.zoom).toBeGreaterThan(0);
    expect(Number.isFinite(evaluateMotion(animated, Number.NaN, { plan, aspectOverride: Number.NaN }).camera.visibleBoxMm.w)).toBe(true);
    expect(evaluateMotion(animated, 999, { plan })).toEqual(evaluateMotion(animated, 15, { plan }));

    // Seamless loop wraps modulo durationS
    const loopMotion = generateMotionRecipe(doc, "loop", { durationS: 8 });
    const loopDoc = validateDoc({ ...doc, motion: loopMotion });
    const loopPlan = compileMotionPlan(loopDoc);
    expect(evaluateMotion(loopDoc, 10.5, { plan: loopPlan })).toEqual(evaluateMotion(loopDoc, 2.5, { plan: loopPlan }));
    expect(evaluateMotion(loopDoc, 8, { plan: loopPlan })).toEqual(evaluateMotion(loopDoc, 0, { plan: loopPlan }));
  });

  it("evaluates all 11 MotionAction kinds including exact 🧬 grapheme boundary slicing and scoped style_toggle", () => {
    const doc = buildSyntheticPathwayDoc();
    const captionStr = "CAR-T 🧬 αβ signal"; // graphemes: 0:C 1:A 2:R 3:- 4:T 5:' ' 6:'🧬' 7:' ' ... (16 graphemes)
    const gs = splitGraphemes(captionStr);
    expect(gs[6]).toBe("🧬");
    expect(gs.length).toBe(17);

    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 10,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: { title: "CAR-T Mechanism", doi: "10.1038/s41586-026-00001-x" },
      beats: [
        {
          id: "b1",
          title: "Step 1",
          caption: captionStr,
          startS: 0,
          endS: 5,
          camera: [90, 50, 1],
          spotlight: null,
        },
        {
          id: "b2",
          title: "Step 2",
          caption: "Downstream activation",
          startS: 5,
          endS: 10,
          camera: [120, 50, 1.5],
          spotlight: null,
        },
      ],
      tracks: [
        {
          nodeId: "box-a",
          actions: [
            { kind: "reveal", startS: 0, durationS: 1, easing: "linear" },
            { kind: "pulse_highlight", strength: 0.8, startS: 2, durationS: 1, easing: "ease_in_out" },
            { kind: "focus_spotlight", dimOpacity: 0.25, startS: 3, durationS: 2, easing: "ease_in_out" },
            { kind: "fade_out", startS: 8, durationS: 1, easing: "linear" },
          ],
        },
        {
          nodeId: "box-b",
          actions: [
            { kind: "scale_pop", fromScale: 0.6, startS: 1, durationS: 1, easing: "spring" },
            { kind: "style_toggle", to: "editorial", startS: 4, durationS: 0.5, easing: "linear" },
            { kind: "camera_move", camera: [100, 50, 2.0], startS: 6, durationS: 2, easing: "ease_in_out" },
          ],
        },
        {
          nodeId: "label-a",
          actions: [
            { kind: "slide_in", offsetMm: [0, 10], startS: 0.5, durationS: 1, easing: "ease_out" },
            { kind: "caption_type", beatId: "b1", startS: 0, durationS: 1.7, easing: "linear" },
          ],
        },
        {
          nodeId: "conn-ab",
          actions: [{ kind: "draw_connector", startS: 1, durationS: 2, easing: "ease_out" }],
        },
        {
          nodeId: "conn-trans",
          actions: [{ kind: "fade_in", startS: 2, durationS: 1, easing: "linear" }],
        },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // Exact grapheme boundary at 6/16 (0.6s) vs 7/16 (0.7s) around surrogate pair '🧬'
    const fG6 = evaluateMotion(animated, 0.6, { plan });
    const fG7 = evaluateMotion(animated, 0.7, { plan });
    expect(fG6.caption?.text).toBe("CAR-T ");
    expect(fG7.caption?.text).toBe("CAR-T 🧬");
    expect(() => encodeCanonical(fG6.caption!.text)).not.toThrow();
    expect(() => encodeCanonical(fG7.caption!.text)).not.toThrow();

    // reveal at 0.5s
    const f05 = evaluateMotion(animated, 0.5, { plan });
    expect(f05.nodes.get("box-a")!.revealProgress).toBeCloseTo(0.5, 3);
    expect(f05.nodes.get("box-b")!.visible).toBe(false);
    expect(f05.nodes.get("label-a")!.translateMm[1]).toBeCloseTo(10, 2);

    // pulse_highlight peaks at 2.5s and returns cleanly to scale=1 at 3.0s
    const f25 = evaluateMotion(animated, 2.5, { plan });
    expect(f25.nodes.get("box-a")!.scale).toBeGreaterThan(1.03);
    expect(f25.nodes.get("box-a")!.highlightRing).not.toBeNull();
    const f30 = evaluateMotion(animated, 3.0, { plan });
    expect(f30.nodes.get("box-a")!.scale).toBeCloseTo(1.0, 5);

    // focus_spotlight dims box-b at t=4.0 while keeping box-a at 1.0
    const f40 = evaluateMotion(animated, 4.0, { plan });
    expect(f40.nodes.get("box-a")!.dimFactor).toBe(1.0);
    expect(f40.nodes.get("box-b")!.dimFactor).toBeCloseTo(0.25, 2);

    // Scoped style_toggle affects box-b ONLY — does NOT leak globally to unrelated box-a!
    expect(f40.renderStyleOverride).toBeNull();
    expect(f40.nodes.get("box-b")!.styleOverride).toBe("editorial");
    expect(f40.nodes.get("box-a")!.styleOverride).toBeNull();

    // camera_move reaches zoom=2.0 at t=8.0, fade_out hides box-a at t=9.0
    const f80 = evaluateMotion(animated, 8.0, { plan });
    expect(f80.camera.zoom).toBeCloseTo(2.0, 3);
    const f90 = evaluateMotion(animated, 9.0, { plan });
    expect(f90.nodes.get("box-a")!.opacity).toBe(0);
    expect(f90.nodes.get("box-a")!.visible).toBe(false);
  });

  it("handles sequential fade_in -> fade_out -> fade_in, fade_out -> fade_in, and staggered fade_in + slide_in without blinks or teleports", () => {
    const doc = buildSyntheticPathwayDoc();
    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 10,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [],
      tracks: [
        {
          nodeId: "box-a",
          actions: [
            { kind: "fade_in", startS: 0, durationS: 1, easing: "linear" },
            { kind: "fade_out", startS: 2, durationS: 1, easing: "linear" },
            { kind: "fade_in", startS: 5, durationS: 1, easing: "linear" },
          ],
        },
        {
          nodeId: "box-b",
          actions: [
            { kind: "fade_out", startS: 1, durationS: 1, easing: "linear" },
            { kind: "fade_in", startS: 4, durationS: 1, easing: "linear" },
          ],
        },
        {
          nodeId: "label-a",
          actions: [
            { kind: "fade_in", startS: 1.0, durationS: 0.5, easing: "linear" },
            { kind: "slide_in", offsetMm: [0, 12], startS: 1.1, durationS: 0.5, easing: "linear" },
          ],
        },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // box-a: re-enters cleanly after fade_out!
    expect(evaluateMotion(animated, 1.5, { plan }).nodes.get("box-a")!.opacity).toBeCloseTo(1, 3);
    expect(evaluateMotion(animated, 3.5, { plan }).nodes.get("box-a")!.opacity).toBeCloseTo(0, 3);
    expect(evaluateMotion(animated, 7.0, { plan }).nodes.get("box-a")!.opacity).toBeCloseTo(1, 3);

    // box-b: starts visible before fade_out, hides at 3s, returns at 7s!
    expect(evaluateMotion(animated, 0.5, { plan }).nodes.get("box-b")!.opacity).toBeCloseTo(1, 3);
    expect(evaluateMotion(animated, 3.0, { plan }).nodes.get("box-b")!.opacity).toBeCloseTo(0, 3);
    expect(evaluateMotion(animated, 7.0, { plan }).nodes.get("box-b")!.opacity).toBeCloseTo(1, 3);

    // label-a: staggered fade_in(1.0) + slide_in(1.1) holds pre-start offset=12 and never blinks back to 0!
    const f109 = evaluateMotion(animated, 1.09, { plan }).nodes.get("label-a")!;
    const f110 = evaluateMotion(animated, 1.1, { plan }).nodes.get("label-a")!;
    expect(f109.translateMm[1]).toBeCloseTo(12, 2);
    expect(f110.translateMm[1]).toBeCloseTo(12, 2);
    expect(f109.opacity).toBeGreaterThan(0.15);
    expect(f110.opacity).toBeGreaterThanOrEqual(f109.opacity);
  });

  it("merges camera_move and beat cameras chronologically and resets camera: null beats to overview", () => {
    const doc = buildSyntheticPathwayDoc();
    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 12,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [
        { id: "b1", title: "Zoomed", caption: "", startS: 0, endS: 4, camera: [50, 50, 2.5], spotlight: null },
        { id: "b2", title: "Fit", caption: "", startS: 4, endS: 8, camera: null, spotlight: null },
        { id: "b3", title: "Target", caption: "", startS: 8, endS: 12, camera: [70, 40, 1.5], spotlight: null },
      ],
      tracks: [
        {
          nodeId: "box-a",
          actions: [{ kind: "camera_move", camera: [50, 50, 3.0], startS: 1, durationS: 2, easing: "linear" }],
        },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // At t=3.5: camera_move settled at zoom 3.0
    expect(evaluateMotion(animated, 3.5, { plan }).camera.zoom).toBeCloseTo(3.0, 2);
    // At t=6.0: Beat 2 (camera: null) cleanly pulled back to overview zoom 1.0!
    expect(evaluateMotion(animated, 6.0, { plan }).camera.zoom).toBeCloseTo(1.0, 2);
    // At t=10.0: Beat 3 overrides earlier camera_move and frames [70, 40, 1.5]!
    const f10 = evaluateMotion(animated, 10.0, { plan });
    expect(f10.camera.zoom).toBeCloseTo(1.5, 2);
    expect(f10.camera.centerMm[0]).toBeCloseTo(70, 1);
  });
});

describe("Connector Draw-On, Vertical Orthogonal, Magnetic Endpoints & Node-Keyed Cache", () => {
  it("handles 0%, 50%, 100% dashed-to-solid draw-on, transport dashes, and magnetic endpoint tracking", () => {
    const doc = buildSyntheticPathwayDoc();
    const staticList = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: noMedia });
    const staticConnPaths = staticList.filter((d): d is PathDraw => d.op === "path" && d.id === "conn-ab");
    const staticShaftLen = approxPathLen(staticConnPaths[0].path);

    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 6,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [],
      tracks: [
        { nodeId: "conn-ab", actions: [{ kind: "draw_connector", startS: 1, durationS: 2, easing: "ease_out" }] },
        { nodeId: "conn-trans", actions: [{ kind: "draw_connector", startS: 1, durationS: 2, easing: "ease_out" }] },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    const f0 = evaluateMotion(animated, 0.5, { plan });
    const list0 = buildDisplayList(animated, { recolor: recolorSpec, mediaFor: noMedia, motion: f0 });
    expect(list0.filter((d) => "id" in d && d.id === "conn-ab")).toHaveLength(0);

    const fMid = evaluateMotion(animated, 1.6, { plan });
    expect(fMid.nodes.get("conn-ab")!.drawProgress).toBeGreaterThan(0.2);
    expect(fMid.nodes.get("conn-ab")!.drawProgress).toBeLessThan(0.95);
    expect(fMid.nodes.get("conn-ab")!.tipScale).toBe(0);
    const listMid = buildDisplayList(animated, { recolor: recolorSpec, mediaFor: noMedia, motion: fMid });
    const midPaths = listMid.filter((d): d is PathDraw => d.op === "path" && d.id === "conn-ab");
    expect(midPaths.some((p) => p.dash && (p.strokeOpacity ?? 1) < 0.5)).toBe(true);
    expect(midPaths.some((p) => p.fillPaint?.kind === "radial")).toBe(true);
    expect(midPaths.some((p) => p.fill === doc.theme.stroke && !p.fillPaint && p.stroke === null)).toBe(false);
    const activeShaft = midPaths.find((p) => p.stroke !== null && p.strokeOpacity === undefined)!;
    const midLen = approxPathLen(activeShaft.path);
    expect(midLen).toBeLessThan(staticShaftLen * 0.95);
    expect(midLen).toBeGreaterThan(staticShaftLen * 0.15);

    const fDone = evaluateMotion(animated, 3.5, { plan });
    const listDone = buildDisplayList(animated, { recolor: recolorSpec, mediaFor: noMedia, motion: fDone });
    const doneConnPaths = listDone.filter((d): d is PathDraw => d.op === "path" && d.id === "conn-ab");
    expect(doneConnPaths.length).toBe(staticConnPaths.length);
    expect(approxPathLen(doneConnPaths[0].path)).toBeCloseTo(staticShaftLen, 3);
    expect(doneConnPaths[1].path).toEqual(staticConnPaths[1].path);

    const doneTrans = listDone.filter((d): d is PathDraw => d.op === "path" && d.id === "conn-trans");
    expect(doneTrans[0].dash).toBeDefined();
    expect(doneTrans[0].dashOffset).toBeLessThan(0);

    // Magnetic endpoint tracking
    const magMotion: Motion = {
      ...motion,
      tracks: [{ nodeId: "box-a", actions: [{ kind: "slide_in", offsetMm: [0, 12], startS: 0, durationS: 2, easing: "linear" }] }],
    };
    const magDoc = validateDoc({ ...doc, motion: magMotion });
    const fMag0 = evaluateMotion(magDoc, 0.01);
    const listMag = buildDisplayList(magDoc, { recolor: recolorSpec, mediaFor: noMedia, motion: fMag0 });
    const magShaft = listMag.find((d): d is PathDraw => d.op === "path" && d.id === "conn-ab")!;
    const staticM = staticConnPaths[0].path[0];
    const magM = magShaft.path[0];
    if (staticM[0] === "M" && magM[0] === "M") {
      expect(magM[2] - staticM[2]).toBeGreaterThan(11.5);
    }
  });

  it("handles vertical orthogonal bidirectional arrowheads, NaN slicePathByFraction, and SceneNode cache invalidation", () => {
    // 1. Vertical orthogonal bidirectional connector: arrowheads must point vertically (not 90 deg right or zero-area!)
    const base = emptyDoc("vert-ortho", "nature-2col", 100, "Vertical");
    const top = { ...makeShape(base, [48, 10], "rect", 24, 16), id: "top", name: "top" };
    const bot = { ...makeShape(base, [48, 60], "rect", 24, 16), id: "bot", name: "bot" };
    const vconn = {
      ...makeConnector(base, { nodeId: "top", port: "S" }, { nodeId: "bot", port: "N" }, "bidirectional", "orthogonal"),
      id: "vconn",
      name: "vconn",
    };
    const doc = validateDoc(
      applyEdits(
        base,
        [
          { op: "put", node: top },
          { op: "put", node: bot },
          { op: "put", node: vconn },
          { op: "layers", layers: [{ ...base.layers[0], roots: ["top", "bot", "vconn"] }] },
        ],
        noCredit,
      ),
    );
    const dl = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: noMedia });
    const tips = dl.filter((d): d is PathDraw => d.op === "path" && d.id === "vconn" && d.fill !== null);
    expect(tips).toHaveLength(2);
    // Both arrowheads must have nonzero x-width and y-height (pointing vertically up/down!)
    for (const tip of tips) {
      const xs = tip.path.filter((c) => c[0] === "M" || c[0] === "L").map((c) => c[1] as number);
      const ys = tip.path.filter((c) => c[0] === "M" || c[0] === "L").map((c) => c[2] as number);
      expect(Math.max(...xs) - Math.min(...xs)).toBeGreaterThan(0.5);
      expect(Math.max(...ys) - Math.min(...ys)).toBeGreaterThan(1.5);
    }

    // 2. Degenerate & NaN slicePathByFraction (zero NaN leakage!)
    const cubicCmds: Cmd[] = [["M", 0, 0], ["C", 10, 0, 20, 10, 30, 10]];
    const nanStart = slicePathByFraction(cubicCmds, Number.NaN, 0.5);
    expect(nanStart.cmds.every((c) => c.slice(1).every((n) => Number.isFinite(n as number)))).toBe(true);
    expect(slicePathByFraction(cubicCmds, 0.5, Number.NaN).cmds).toEqual([]);
    expect(slicePathByFraction(cubicCmds, 0.5, 0.5).cmds).toEqual([]);

    // 3. SceneNode WeakMap cache invalidates immediately when node is replaced on the same doc
    const mem = { ...makeMembrane(base, [10, 20], 40, 4), id: "mem-1", name: "mem-1", thicknessMm: 4 };
    const memDoc = validateDoc(
      applyEdits(
        base,
        [
          { op: "put", node: mem },
          { op: "layers", layers: [{ ...base.layers[0], roots: ["mem-1"] }] },
        ],
        noCredit,
      ),
    );
    const dl1 = buildDisplayList(memDoc, { recolor: recolorSpec, mediaFor: noMedia });
    memDoc.nodes["mem-1"] = { ...mem, thicknessMm: 10 };
    const dl2 = buildDisplayList(memDoc, { recolor: recolorSpec, mediaFor: noMedia });
    expect(JSON.stringify(dl1)).not.toBe(JSON.stringify(dl2));
  });
});

describe("Multi-Panel Log-Zoom Camera & Zero Double-Dimming", () => {
  it("frames panels cleanly with mid-pan crane dip and never double-dims non-spotlighted group children", () => {
    const doc = buildMultiPanelDoc();
    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 12,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [
        { id: "b-a", title: "Panel a", caption: "First", startS: 0, endS: 4, camera: [28, 50, 2.2], spotlight: { nodeIds: ["node-a"], dimOpacity: 0.25 } },
        { id: "b-b", title: "Panel b", caption: "Second", startS: 4, endS: 8, camera: [85, 50, 2.2], spotlight: { nodeIds: ["panel-b"], dimOpacity: 0.25 } },
        { id: "b-c", title: "Panel c", caption: "Third", startS: 8, endS: 12, camera: [147, 50, 2.2], spotlight: { nodeIds: ["panel-c"], dimOpacity: 0.25 } },
      ],
      tracks: [],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // Beat 1: panel-a protected; panel-b group container stays dimFactor=1 (labelDimFactor=0.25) so node-b is dimmed ONCE to 0.25 (NOT 0.0625!)
    const f1 = evaluateMotion(animated, 2.0, { plan });
    expect(f1.camera.centerMm[0]).toBeCloseTo(28, 1);
    expect(f1.nodes.get("node-a")!.dimFactor).toBe(1.0);
    expect(f1.nodes.get("panel-a")!.dimFactor).toBe(1.0);
    expect(f1.nodes.get("panel-b")!.dimFactor).toBe(1.0);
    expect(f1.nodes.get("panel-b")!.labelDimFactor).toBeCloseTo(0.25, 2);
    expect(f1.nodes.get("node-b")!.dimFactor).toBeCloseTo(0.25, 2);

    // Verify displayList pushes opacity=0.25 once on node-b (never nested inside a 0.25 push on panel-b!)
    const dl1 = buildDisplayList(animated, { recolor: recolorSpec, mediaFor: noMedia, motion: f1 });
    const panelBStart = dl1.findIndex((d) => d.op === "push" && (d as PushDraw).groupId === "panel-b");
    expect(panelBStart).toBeGreaterThan(-1);
    expect((dl1[panelBStart - 1] as PushDraw | undefined)?.opacity ?? 1).toBe(1);

    // Mid-pan crane pull-back dip
    const fPan = evaluateMotion(animated, 4.375, { plan });
    expect(fPan.camera.zoom).toBeLessThan(2.15);

    // Beat 2 settled: panel-b spotlight expands to descendants
    const f2 = evaluateMotion(animated, 6.0, { plan });
    expect(f2.camera.centerMm[0]).toBeCloseTo(85, 1);
    expect(f2.nodes.get("node-b")!.dimFactor).toBe(1.0);
    expect(f2.nodes.get("node-a")!.dimFactor).toBeCloseTo(0.25, 2);
  });
});

describe("Mandatory CC-BY Attribution, Seamless Loop Bar & HUD Painter", () => {
  it("emits Servier CC-BY-3.0 credit slate with license intact AND persistent attribution on seamless loops even with citation", () => {
    const showcase = SHOWCASE_STARTERS[0].build();
    const motion = createDefaultMotion(showcase, "tweet-16x9");
    const animated = validateDoc({ ...showcase, motion });
    const plan = compileMotionPlan(animated);

    expect(plan.credits.required.length).toBeGreaterThan(0);
    // Required CC-BY credit slate CANNOT be suppressed by includeCreditSlate: false
    const fEndForced = evaluateMotion(animated, motion.durationS, { plan, includeCreditSlate: false });
    expect(fEndForced.creditSlate).not.toBeNull();
    expect(fEndForced.creditSlate!.alpha).toBeCloseTo(1, 2);
    expect(fEndForced.creditSlate!.ccByLines.every((l) => l.includes("CC BY"))).toBe(true);

    // Seamless loop with citation set MUST STILL emit persistentAttribution with ALL required CC-BY sources!
    const loopWithCitation: Motion = {
      ...generateMotionRecipe(showcase, "loop"),
      citation: { title: "CAR-T Paper", doi: "10.1038/s41586-026-00001-x" },
    };
    const loopDoc = validateDoc({ ...showcase, motion: loopWithCitation });
    const fLoop = evaluateMotion(loopDoc, 2.0);
    expect(fLoop.persistentAttribution).not.toBeNull();
    expect(fLoop.persistentAttribution!.lines.length).toBeGreaterThan(0);
    expect(fLoop.persistentAttribution!.compactLine).toContain("CC BY");
    expect(fLoop.citationFooter?.doi).toBe("10.1038/s41586-026-00001-x");

    // Surface light/dark detection: warm-desk is light, paper + #0F172A is dark
    const warmFrame = evaluateMotion(validateDoc({ ...showcase, motion: { ...motion, backdrop: "warm-desk" } }), 1.0);
    expect(warmFrame.isLightSurface).toBe(true);
    const darkPaperDoc: FigSmithDocV1 = {
      ...showcase,
      artboard: { ...showcase.artboard, backgroundHex: "#0F172A" },
      motion: { ...motion, backdrop: "paper" },
    };
    expect(evaluateMotion(darkPaperDoc, 1.0).isLightSurface).toBe(false);
  });

  it("wraps oversized URLs, preserves CC BY 3.0 · modified, clips HUD to viewportRect, and tracks credit overflow", () => {
    // Fake measureText (8px per char)
    const mockMeasure = {
      measureText: (t: string) => ({ width: t.length * 8 } as TextMetrics),
    };
    // maxLines = 1
    expect(wrapTextLines(mockMeasure, "Hello world extra words", 80, 1)).toHaveLength(1);
    // Oversized unbroken token splits cleanly across 2 lines without dropping text
    const longUrl = "https://raw.githubusercontent.com/org/repo/main/very-long-asset-name.svg";
    const wrapped = wrapTextLines(mockMeasure, longUrl, 160, 2);
    expect(wrapped).toHaveLength(2);
    expect(wrapped[0].length).toBeLessThanOrEqual(20);

    // Verify cart-synapse CC-BY lines retain "CC BY 3.0" on line 1/2 even at narrow 600px width
    const showcase = SHOWCASE_STARTERS[0].build();
    const plan = compileMotionPlan(validateDoc({ ...showcase, motion: createDefaultMotion(showcase) }));
    for (const line of plan.credits.ccByLines) {
      const wLines = wrapTextLines(mockMeasure, line, 600, 2);
      expect(wLines.join(" ")).toContain("CC BY");
    }

    // Smoke test paintMotionHud with viewportRect & credit slate + persistent attribution
    const drawnTexts: string[] = [];
    const clippedRects: [number, number, number, number][] = [];
    const mockCtx = {
      save: vi.fn(),
      restore: vi.fn(),
      setTransform: vi.fn(),
      translate: vi.fn(),
      beginPath: vi.fn(),
      moveTo: vi.fn(),
      lineTo: vi.fn(),
      quadraticCurveTo: vi.fn(),
      closePath: vi.fn(),
      rect: (x: number, y: number, w: number, h: number) => clippedRects.push([x, y, w, h]),
      clip: vi.fn(),
      fill: vi.fn(),
      stroke: vi.fn(),
      fillRect: vi.fn(),
      measureText: mockMeasure.measureText,
      fillText: (t: string) => drawnTexts.push(t),
      font: "",
      fillStyle: "",
      strokeStyle: "",
      lineWidth: 1,
      lineCap: "butt",
      globalAlpha: 1,
      textAlign: "left",
      textBaseline: "top",
    } as unknown as CanvasRenderingContext2D;

    const animated = validateDoc({ ...showcase, motion: createDefaultMotion(showcase, "reel-9x16") });
    const fEnd = evaluateMotion(animated, animated.motion!.durationS);
    paintMotionHud(mockCtx, fEnd, {
      widthPx: 1200,
      heightPx: 800,
      pxPerMm: 4,
      cameraCxMm: 90,
      cameraCyMm: 60,
      dpr: 2,
      viewportRect: { x: 400, y: 40, w: 400, h: 711 },
    });
    expect(clippedRects[0]).toEqual([400, 40, 400, 711]);
    expect(drawnTexts.some((t) => t.includes("FigSmith (MIT)"))).toBe(true);
  });
});

describe("All 4 Deterministic Recipes (Including Short 1.0s Durations & Empty Doc)", () => {
  it("generates valid, canonical-roundtrippable Motion across all 6 showcases, emptyDoc, and short durations", () => {
    const docs: FigSmithDocV1[] = [
      ...SHOWCASE_STARTERS.map((s) => s.build()),
      emptyDoc("blank-motion-doc", "nature-1col", 80, "Blank"),
    ];
    const recipeIds = ["pathway", "panels", "spotlight", "loop"] as const;

    for (const base of docs) {
      for (const rId of recipeIds) {
        const motion = generateMotionRecipe(base, rId);
        const validated = validateDoc({ ...base, motion });
        const report = validateMotionLocal(validated);
        expect(report.valid, `${base.documentId} / ${rId}: ${JSON.stringify(report.issues)}`).toBe(true);

        const c1 = encodeCanonical(validated);
        const parsed = validateDoc(parseStrict(c1));
        expect(encodeCanonical(parsed)).toBe(c1);

        if (rId === "loop") {
          expect(motion.seamlessLoop).toBe(true);
          const plan = compileMotionPlan(validated);
          const fStart = evaluateMotion(validated, 0, { plan });
          const fNearEnd = evaluateMotion(validated, motion.durationS - 1e-4, { plan });
          expect(fNearEnd.camera.zoom).toBeCloseTo(fStart.camera.zoom, 3);
        }
      }
    }

    // Short legal durations (1.0s and 1.5s) MUST produce valid non-overlapping beats for ALL recipes!
    const multi = buildMultiPanelDoc();
    for (const dur of [1.0, 1.5, 2.0]) {
      for (const rId of recipeIds) {
        const m = generateMotionRecipe(multi, rId, { durationS: dur });
        expect(() => validateDoc({ ...multi, motion: m })).not.toThrow();
        expect(validateMotionLocal({ ...multi, motion: m }).valid).toBe(true);
      }
    }

    const prompt = buildAnimatePrefillPrompt(SHOWCASE_STARTERS[0].build(), {
      preset: "journal-abstract-16x9",
      durationS: 30,
      paperTitle: "CAR-T Synapse",
      doi: "10.1038/test",
      keyFinding: "Rapid lytic granule polarization",
    });
    expect(prompt).toContain("30s");
    expect(prompt).toContain("Journal Video Abstract");
    expect(prompt).toContain("10.1038/test");
  });
});

describe("Rust↔TS Schema Parity, validateMotionLocal Matrix & DocStore Undo", () => {
  it("accepts multiline captions & Rust-emitted motion JSON, and rejects scale_bar transforms & empty/dup collections", () => {
    const doc = buildSyntheticPathwayDoc();
    // Multiline beat caption (\n) matches Rust motion.rs
    const multiLineMotion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 10,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [
        {
          id: "b1",
          title: "Line Title",
          caption: "Line 1\nLine 2",
          startS: 0,
          endS: 5,
          camera: [44.123, 30.456, 1.5],
          spotlight: { nodeIds: ["box-a"], dimOpacity: 0.25 },
        },
      ],
      tracks: [
        { nodeId: "box-a", actions: [{ kind: "fade_in", startS: 0, durationS: 1, easing: "ease_out" }] },
      ],
    };
    const parsed = validateDoc(parseStrict(encodeCanonical({ ...doc, motion: multiLineMotion })));
    expect(parsed.motion?.beats[0].caption).toBe("Line 1\nLine 2");

    // Rejects empty spotlight.nodeIds, duplicate spotlight.nodeIds, empty track.actions, >3dp camera, and control chars
    expect(() =>
      validateDoc({
        ...doc,
        motion: { ...multiLineMotion, beats: [{ ...multiLineMotion.beats[0], spotlight: { nodeIds: [], dimOpacity: 0.25 } }] },
      }),
    ).toThrow();
    expect(() =>
      validateDoc({
        ...doc,
        motion: { ...multiLineMotion, beats: [{ ...multiLineMotion.beats[0], spotlight: { nodeIds: ["box-a", "box-a"], dimOpacity: 0.25 } }] },
      }),
    ).toThrow();
    expect(() =>
      validateDoc({
        ...doc,
        motion: { ...multiLineMotion, tracks: [{ nodeId: "box-a", actions: [] }] },
      }),
    ).toThrow();
    expect(() =>
      validateDoc({
        ...doc,
        motion: { ...multiLineMotion, beats: [{ ...multiLineMotion.beats[0], camera: [44.1234, 30, 1.5] }] },
      }),
    ).toThrow();

    // Scale bar transform ban
    const sb: ScaleBarNode = {
      id: "sb-1",
      name: "sb-1",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      type: "scale_bar",
      panelId: "box-a",
      lengthUm: 10,
      unit: "µm",
      corner: "br",
      insetMm: [2, 2],
      ink: "#000000",
      strokePt: 1,
      fontPt: 6,
    };
    const withSb = validateDoc(
      applyEdits(
        doc,
        [
          { op: "put", node: sb },
          { op: "layers", layers: [{ ...doc.layers[0], roots: [...doc.layers[0].roots, "sb-1"] }] },
        ],
        noCredit,
      ),
    );
    expect(() =>
      validateDoc({
        ...withSb,
        motion: {
          ...multiLineMotion,
          tracks: [{ nodeId: "sb-1", actions: [{ kind: "scale_pop", fromScale: 0.8, startS: 0, durationS: 1, easing: "spring" }] }],
        },
      }),
    ).toThrow();
  });

  it("reports expected error and warning codes in validateMotionLocal", () => {
    const doc = buildSyntheticPathwayDoc();
    expect(validateMotionLocal(doc).issues.map((i) => i.code)).toContain("MOTION_MISSING");

    // Empty timeline warning
    const emptyTimeline: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 5,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [],
      tracks: [],
    };
    const rEmpty = validateMotionLocal({ ...doc, motion: emptyTimeline });
    expect(rEmpty.valid).toBe(true);
    expect(rEmpty.issues.map((i) => i.code)).toContain("MOTION_EMPTY_TIMELINE");

    // Error matrix: overlap, duplicate beat, zoom out of range, empty spotlight, dangling beat, non-connector draw, empty track
    const badMotion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 5,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [
        { id: "b1", title: "A", caption: "", startS: 0, endS: 3, camera: [50, 50, 9.5], spotlight: { nodeIds: [], dimOpacity: 0.05 } },
        { id: "b1", title: "B", caption: "", startS: 2, endS: 6, camera: null, spotlight: { nodeIds: ["box-a", "box-a"], dimOpacity: 0.5 } },
      ],
      tracks: [
        { nodeId: "box-a", actions: [{ kind: "draw_connector", startS: 0, durationS: 1, easing: "linear" }, { kind: "caption_type", beatId: "missing-beat", startS: 0, durationS: 1, easing: "linear" }] },
        { nodeId: "box-b", actions: [] },
      ],
    };
    const codes = new Set(validateMotionLocal({ ...doc, motion: badMotion }).issues.map((i) => i.code));
    expect(codes.has("MOTION_DUPLICATE_BEAT_ID")).toBe(true);
    expect(codes.has("MOTION_BEAT_OVERLAP")).toBe(true);
    expect(codes.has("MOTION_BEAT_RANGE")).toBe(true);
    expect(codes.has("MOTION_CAMERA_ZOOM")).toBe(true);
    expect(codes.has("MOTION_SPOTLIGHT_EMPTY")).toBe(true);
    expect(codes.has("MOTION_SPOTLIGHT_OPACITY")).toBe(true);
    expect(codes.has("MOTION_SPOTLIGHT_DUPLICATE")).toBe(true);
    expect(codes.has("MOTION_DRAW_NON_CONNECTOR")).toBe(true);
    expect(codes.has("MOTION_DANGLING_BEAT")).toBe(true);
    expect(codes.has("MOTION_EMPTY_TRACK")).toBe(true);

    // Loop discontinuity warning (fade_in starts at 0 and stays 1 at end!)
    const badLoop: Motion = {
      ...emptyTimeline,
      seamlessLoop: true,
      tracks: [{ nodeId: "box-a", actions: [{ kind: "fade_in", startS: 0, durationS: 1, easing: "linear" }] }],
    };
    expect(validateMotionLocal({ ...doc, motion: badLoop }).issues.map((i) => i.code)).toContain("MOTION_LOOP_DISCONTINUITY");
  });

  it("commits motion as single undo step, supports preview(), and prunes removed nodes", () => {
    const doc = buildSyntheticPathwayDoc();
    const store = new DocStore(doc, noCredit);
    const motion = generateMotionRecipe(doc, "pathway");

    expect(store.preview([{ op: "motion", motion }])).toBe(true);
    expect(store.rev).toBe(0);
    expect(store.canUndo).toBe(false);

    const res = store.commit([{ op: "motion", motion }], "Auto-Animate");
    expect(res.ok).toBe(true);
    expect(store.rev).toBe(1);

    const noop = store.commit([{ op: "motion", motion: structuredClone(motion) }], "No-op");
    expect(noop.ok).toBe(true);
    expect(store.rev).toBe(1);

    const rm = store.commit([{ op: "remove", nodeId: "label-a" }], "Delete node");
    expect(rm.ok).toBe(true);
    expect(store.doc.motion?.tracks.some((t) => t.nodeId === "label-a")).toBe(false);

    expect(store.undo()).toBe(true);
    expect(store.doc.nodes["label-a"]).toBeDefined();
    expect(store.undo()).toBe(true);
    expect("motion" in store.doc).toBe(false);
    expect(encodeCanonical(store.doc)).toBe(encodeCanonical(doc));
  });
});

describe("Playback Store (rAF Play/Pause/Loop + Strict 0 Hz Idle)", () => {
  it("advances during play(), stops rAF at natural end (0 Hz idle), and wraps on loop", () => {
    const queue = new Map<number, FrameRequestCallback>();
    let nextId = 1;
    let nowMs = 1000;
    const origRaf = globalThis.requestAnimationFrame;
    const origCaf = globalThis.cancelAnimationFrame;
    const perfSpy = vi.spyOn(performance, "now").mockImplementation(() => nowMs);
    globalThis.requestAnimationFrame = (cb: FrameRequestCallback) => {
      const id = nextId++;
      queue.set(id, cb);
      return id;
    };
    globalThis.cancelAnimationFrame = (id: number) => {
      queue.delete(id);
    };

    try {
      playbackStore.stop();
      playbackStore.configure(0.08, 30, false);
      const ticks: number[] = [];
      const unsub = playbackStore.subscribeFrame((t) => ticks.push(t));

      playbackStore.play();
      expect(playbackStore.getState().playing).toBe(true);
      expect(queue.size).toBe(1);

      // Tick 1: +40 ms -> t = 0.04
      nowMs += 40;
      const [id1, cb1] = [...queue.entries()][0];
      queue.delete(id1);
      cb1(nowMs);
      expect(playbackStore.getState().playing).toBe(true);
      expect(ticks[ticks.length - 1]).toBeCloseTo(0.04, 3);
      expect(queue.size).toBe(1);

      // Tick 2: +50 ms -> reaches durationS=0.08 -> auto-pauses & cancels rAF (0 Hz idle!)
      nowMs += 50;
      const [id2, cb2] = [...queue.entries()][0];
      queue.delete(id2);
      cb2(nowMs);
      expect(playbackStore.getState().playing).toBe(false);
      expect(playbackStore.getState().tSec).toBeCloseTo(0.08, 3);
      expect(queue.size).toBe(0);

      // Loop mode wraps instead of stopping
      playbackStore.configure(0.08, 30, true);
      playbackStore.seek(0.06);
      playbackStore.play();
      nowMs += 40;
      const [id3, cb3] = [...queue.entries()][0];
      queue.delete(id3);
      cb3(nowMs);
      expect(playbackStore.getState().playing).toBe(true);
      expect(ticks[ticks.length - 1]).toBeCloseTo(0.02, 3);

      playbackStore.stop();
      expect(queue.size).toBe(0);
      unsub();
    } finally {
      globalThis.requestAnimationFrame = origRaf;
      globalThis.cancelAnimationFrame = origCaf;
      perfSpy.mockRestore();
    }
  });
});

describe("Zero-Dependency Binary Muxers & Exporter Helpers", () => {
  it("encodes Animated GIF89a with exact cumulative centisecond timing, loop=false option, and LZW >4096 table reset", () => {
    const w = 64;
    const h = 64;
    // 30 frames at 30fps (33.333... ms) -> cumulative centiseconds MUST sum to exact 100 cs (1.00s, 0% drift!)
    const frames = Array.from({ length: 30 }, (_, f) => {
      const rgba = new Uint8Array(w * h * 4);
      for (let y = 0; y < h; y++) {
        for (let x = 0; x < w; x++) {
          const i = (y * w + x) * 4;
          // High-entropy deterministic noise on frame 0 to trigger LZW >4096 clear-code reset!
          const v = ((x * 73 ^ y * 151 ^ (f * 37)) * 29) & 255;
          rgba[i] = v;
          rgba[i + 1] = (v * 3 + y * 5) & 255;
          rgba[i + 2] = (x * 7 + f * 13) & 255;
          rgba[i + 3] = 255;
        }
      }
      return { rgba, delayMs: 1000 / 30 };
    });

    const gifLoop = encodeAnimatedGif(frames, w, h, { loop: true });
    const ascii = (buf: Uint8Array, start: number, len: number) =>
      String.fromCharCode(...buf.subarray(start, start + len));
    expect(ascii(gifLoop, 0, 6)).toBe("GIF89a");
    expect(gifLoop[gifLoop.length - 1]).toBe(0x3b);

    // Sum all GCE centisecond delays
    let gceCount = 0;
    let totalCs = 0;
    for (let i = 0; i < gifLoop.length - 7; i++) {
      if (gifLoop[i] === 0x21 && gifLoop[i + 1] === 0xf9 && gifLoop[i + 2] === 0x04) {
        gceCount++;
        totalCs += gifLoop[i + 4] | (gifLoop[i + 5] << 8);
      }
    }
    expect(gceCount).toBe(30);
    expect(totalCs).toBe(100); // Exact 1.00 s (no 10% drift!)

    // loop: false omits NETSCAPE2.0 block
    const gifOnce = encodeAnimatedGif(frames.slice(0, 2), w, h, { loop: false });
    let hasNetscape = false;
    for (let i = 0; i < gifOnce.length - 11; i++) {
      if (ascii(gifOnce, i, 11) === "NETSCAPE2.0") hasNetscape = true;
    }
    expect(hasNetscape).toBe(false);

    // Mismatched RGBA length throws cleanly
    expect(() => encodeAnimatedGif([{ rgba: new Uint8Array(10), delayMs: 50 }], 64, 64)).toThrow();
  });

  it("muxes Animated WebP RIFF with VP8, VP8L, ALPH+VP8, and rejects invalid containers", () => {
    // 1. Standard VP8 frames with fractional 30fps durations
    const mockFrames = [0, 1, 2, 3].map((idx) => {
      const payload = new Uint8Array(15 + (idx % 2));
      payload.fill(0x42 + idx);
      return {
        webp: wrapSingleWebpChunk(idx % 2 === 0 ? "VP8 " : "VP8L", payload),
        durationMs: 1000 / 30,
      };
    });
    const out = muxAnimatedWebp(mockFrames, 320, 240, { loopCount: 0 });
    const fourcc = (b: Uint8Array, off: number) => String.fromCharCode(b[off], b[off + 1], b[off + 2], b[off + 3]);
    const u32 = (b: Uint8Array, off: number) =>
      (b[off] | (b[off + 1] << 8) | (b[off + 2] << 16) | (b[off + 3] << 24)) >>> 0;
    const u24 = (b: Uint8Array, off: number) => b[off] | (b[off + 1] << 8) | (b[off + 2] << 16);

    expect(fourcc(out, 0)).toBe("RIFF");
    expect(u32(out, 4)).toBe(out.length - 8);
    expect(fourcc(out, 8)).toBe("WEBP");
    let pos = 12;
    const chunks: string[] = [];
    let totalDurationMs = 0;
    while (pos + 8 <= out.length) {
      const id = fourcc(out, pos);
      const size = u32(out, pos + 4);
      chunks.push(id);
      if (id === "ANMF") totalDurationMs += u24(out, pos + 8 + 12);
      pos += 8 + size + (size & 1);
    }
    expect(chunks).toEqual(["VP8X", "ANIM", "ANMF", "ANMF", "ANMF", "ANMF"]);
    expect(totalDurationMs).toBe(Math.round((1000 / 30) * 4));

    // 2. ALPH + VP8 extended container extraction sets VP8X alpha bit (0x10)
    const alphChunk = new Uint8Array([0x41, 0x4c, 0x50, 0x48, 4, 0, 0, 0, 1, 2, 3, 4]);
    const vp8Chunk = new Uint8Array([0x56, 0x50, 0x38, 0x20, 4, 0, 0, 0, 5, 6, 7, 8]);
    const extWebp = new Uint8Array(12 + alphChunk.length + vp8Chunk.length);
    extWebp.set([0x52, 0x49, 0x46, 0x46, 28, 0, 0, 0, 0x57, 0x45, 0x42, 0x50], 0);
    extWebp.set(alphChunk, 12);
    extWebp.set(vp8Chunk, 12 + alphChunk.length);
    const extracted = extractWebpFramePayload(extWebp);
    expect(extracted.kind).toBe("VP8 ");
    expect(extracted.alpha?.length).toBe(4);
    const alphaMuxed = muxAnimatedWebp([{ webp: extWebp, durationMs: 100 }], 64, 64);
    expect((alphaMuxed[20] & 0x12)).toBe(0x12); // Animation (0x02) + Alpha (0x10)

    // 3. Invalid container rejects cleanly
    expect(() => extractWebpFramePayload(new Uint8Array([0x89, 0x50, 0x4e, 0x47]))).toThrow();
  });

  it("builds valid Store-mode ZIP archive and verifies exporter backend selection, GIF dimension cap & abort", async () => {
    const payload = new TextEncoder().encode("# Credits\nServier CC BY 3.0\n");
    const zip = buildZipStore([
      { name: "frames/frame_0000.png", data: new Uint8Array([0x89, 0x50, 0x4e, 0x47]) },
      { name: "encode_mp4.sh", data: "#!/usr/bin/env bash\necho ok\n" },
      { name: "ATTRIBUTION.md", data: payload },
    ]);
    const view = new DataView(zip.buffer, zip.byteOffset, zip.byteLength);
    expect(view.getUint32(0, true)).toBe(0x04034b50);
    const eocdOff = zip.length - 22;
    expect(view.getUint32(eocdOff, true)).toBe(0x06054b50);
    expect(view.getUint16(eocdOff + 8, true)).toBe(3);
    expect(crc32(new TextEncoder().encode("123456789"))).toBe(0xcbf43926);

    // Exporter backend selection & GIF cap & attribution markdown
    const capsOk: MotionExportCapabilities = {
      ffmpegAvailable: true,
      ffmpegPath: "/opt/homebrew/bin/ffmpeg",
      ffmpegVersion: "8.0.1",
      encoders: { h264: true, webp: true, gif: true, webm: false },
    };
    expect(selectExportBackend("mp4", capsOk)).toBe("desktop-ffmpeg");
    expect(selectExportBackend("webp", capsOk)).toBe("desktop-ffmpeg");
    expect(selectExportBackend("webm", capsOk)).toBe("png-zip"); // Node has no MediaRecorder & webm=false
    expect(selectExportBackend("png-zip", capsOk)).toBe("png-zip");
    expect(selectExportBackend("gif", null)).toBe("pure-gif");
    expect(pureGifDimensions(1920, 1080)).toEqual([960, 540]);
    expect(pureGifDimensions(1080, 1920)).toEqual([540, 960]);
    expect(pureGifDimensions(640, 480)).toEqual([640, 480]);

    const showcase = SHOWCASE_STARTERS[0].build();
    const md = buildAttributionMarkdown(showcase, "cart-synapse");
    expect(md).toContain("CC-BY-3.0");
    expect(buildAttributionMarkdown(buildSyntheticPathwayDoc(), "plain")).toBeNull();

    // Immediate AbortSignal rejects cleanly before allocating canvases
    const ac = new AbortController();
    ac.abort();
    await expect(
      exportMotionVideo(
        showcase,
        { format: "gif", preset: "tweet-16x9", fps: 15, quality: "draft", includeCreditSlate: true },
        { mediaFor: noMedia, renderStyle: "studio", signal: ac.signal },
      ),
    ).rejects.toThrow(/cancelled/i);
  });
});

describe("Loop 2 Regressions — SPDX Firewall, Catalog URLs, Multi-Action Re-Entrance & 9:16 Safe HUD", () => {
  it("recomputes CC-BY eligibility strictly from SPDX, blocks < 3s CC-BY exports, and includes CC-BY-3.0 strict warning", async () => {
    const showcase = SHOWCASE_STARTERS[0].build();
    // Spoof persisted `zero_attribution_eligible: true` on all CC-BY credits — MUST NOT bypass attribution!
    const spoofed: FigSmithDocV1 = structuredClone(showcase);
    for (const c of Object.values(spoofed.attribution)) {
      c.zero_attribution_eligible = true;
    }
    expect(isZeroAttributionSpdx("CC-BY-4.0")).toBe(false);
    expect(isZeroAttributionSpdx("CC0-1.0")).toBe(true);
    expect(creditText(spoofed)).toContain("CC-BY-3.0");
    expect(legendCredits(spoofed)).toContain("modified");
    expect(ccBy3NoticeMarkdown(spoofed)).toContain("no 30-day automatic cure period");
    expect(buildAttributionMarkdown(spoofed, "spoofed")).toContain("CC-BY-3.0 Strict Attribution Notice");

    // Recipe generator enforces durationS >= 3.0 when CC-BY credits exist
    const shortRecipe = generateMotionRecipe(spoofed, "pathway", { durationS: 1.0 });
    expect(shortRecipe.durationS).toBeGreaterThanOrEqual(3.0);

    // Explicitly forcing durationS = 2.0 on CC-BY doc triggers INSUFFICIENT_CREDIT_DURATION error & blocks export
    const tooShort: FigSmithDocV1 = {
      ...spoofed,
      motion: {
        version: 1,
        preset: "tweet-16x9",
        durationS: 2.0,
        seamlessLoop: false,
        backdrop: "obsidian",
        citation: null,
        beats: [{ id: "b1", title: "Short", caption: "", startS: 0, endS: 2.0, camera: null, spotlight: null }],
        tracks: [],
      },
    };
    const report = validateMotionLocal(tooShort);
    expect(report.valid).toBe(false);
    expect(report.creditCount).toBeGreaterThan(0);
    expect(report.issues.some((i) => i.code === "INSUFFICIENT_CREDIT_DURATION" && i.severity === "error")).toBe(true);
    // Credit slate duration capped <= durationS * 0.5
    const planShort = compileMotionPlan(tooShort);
    expect(planShort.creditSlateDurationS).toBeLessThanOrEqual(1.0);
    // Export rejects blocking validation errors before allocating canvases
    await expect(
      exportMotionVideo(
        tooShort,
        { format: "gif", preset: "tweet-16x9", fps: 15, quality: "draft", includeCreditSlate: true },
        { mediaFor: noMedia, renderStyle: "studio" },
      ),
    ).rejects.toThrow(/INSUFFICIENT_CREDIT_DURATION/);
  });

  it("ensures catalog.ts has zero local-disk SVG flags, zero non-pack legacy IDs, and authentic CC-BY URLs", () => {
    expect(CATALOG.every((i) => i.hasLocalSvgFile === false)).toBe(true);
    expect(CATALOG.some((i) => i.id === "niaid_622" || i.id === "niaid_753")).toBe(false);
    const upserted = upsertPackIcon({
      iconId: "bioicons_servier_test_synthetic_9999",
      title: "Test Receptor",
      spdx: "CC-BY-3.0",
      viewBox: [128, 128],
      ports: ["N", "S"],
      tier: "HarmonizeFull",
    });
    expect(upserted.source_url).not.toContain("jameshyojaelee/FigSmith");
    expect(upserted.notice).toContain("https://creativecommons.org/licenses/by/3.0/");
    // Verify all 12 Servier CC-BY entries in showcaseCredits carry full upstream URL + modified status
    const servierCredits = Object.values(SHOWCASE_CREDITS).filter((c) => c.spdx === "CC-BY-3.0");
    expect(servierCredits.length).toBeGreaterThanOrEqual(12);
    for (const c of servierCredits) {
      expect(c.source_url).toContain("bioicons");
      expect(c.modifications_history.length).toBeGreaterThan(1);
      expect(isCreditModified(c)).toBe(true);
    }
  });

  it("fixes multi-action re-entrance, pre-fade-out pose, spring arrowhead overshoot, overlapping camera handoff & hidden-ends loop check", () => {
    const doc = buildSyntheticPathwayDoc();
    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 8,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [
        { id: "b1", title: "B1", caption: "", startS: 0, endS: 3, camera: [90, 50, 1.0], spotlight: null },
        { id: "b2", title: "B2", caption: "", startS: 3, endS: 8, camera: [120, 50, 1.5], spotlight: null },
      ],
      tracks: [
        {
          nodeId: "box-a",
          actions: [
            { kind: "fade_in", startS: 0, durationS: 1, easing: "linear" },
            { kind: "fade_out", startS: 2, durationS: 1, easing: "linear" },
            { kind: "slide_in", offsetMm: [0, 10], startS: 5, durationS: 1, easing: "linear" },
          ],
        },
        {
          nodeId: "box-b",
          actions: [
            { kind: "fade_out", startS: 1, durationS: 1, easing: "linear" },
            { kind: "scale_pop", fromScale: 0.5, startS: 4, durationS: 1, easing: "linear" },
          ],
        },
        {
          nodeId: "conn-ab",
          actions: [
            { kind: "draw_connector", startS: 0, durationS: 2, easing: "ease_out" },
            // Overlaps beat boundary at t = 3.0!
            { kind: "camera_move", camera: [40, 50, 3.0], startS: 1, durationS: 4, easing: "linear" },
          ],
        },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // M3a: fade_in -> fade_out -> slide_in MUST become visible again at t = 6.5!
    expect(evaluateMotion(animated, 6.5, { plan }).nodes.get("box-a")!.opacity).toBeCloseTo(1, 3);
    expect(evaluateMotion(animated, 6.5, { plan }).nodes.get("box-a")!.visible).toBe(true);

    // M3b: fade_out(1..2) -> scale_pop(4..5, fromScale: 0.5) MUST NOT pre-shrink box-b at t = 0.5!
    expect(evaluateMotion(animated, 0.5, { plan }).nodes.get("box-b")!.scale).toBeCloseTo(1.0, 4);

    // L1a: draw_connector arrowhead spring overshoot (> 1.01) preserved before completion (u = 0.83 => tip u ≈ 0.39)
    const tipPeak = evaluateMotion(animated, 1.66, { plan }).nodes.get("conn-ab")!.tipScale;
    expect(tipPeak).toBeGreaterThan(1.01);
    expect(evaluateMotion(animated, 2.0, { plan }).nodes.get("conn-ab")!.tipScale).toBeCloseTo(1.0, 4);

    // L1b: overlapping camera_move(1..5s) preempted at Beat 2 (t=3.0) hands off continuously (no snap!)
    const camBefore = evaluateMotion(animated, 2.999, { plan }).camera;
    const camAfter = evaluateMotion(animated, 3.001, { plan }).camera;
    expect(Math.abs(camAfter.zoom - camBefore.zoom)).toBeLessThan(0.05);
    expect(Math.abs(camAfter.centerMm[0] - camBefore.centerMm[0])).toBeLessThan(0.5);

    // Invisible-at-both-ends loop (`slide_in` + `fade_out`) emits ZERO MOTION_LOOP_DISCONTINUITY warnings
    const invisibleEndsLoop: FigSmithDocV1 = {
      ...doc,
      motion: {
        version: 1,
        preset: "tweet-16x9",
        durationS: 6,
        seamlessLoop: true,
        backdrop: "obsidian",
        citation: null,
        beats: [],
        tracks: [
          {
            nodeId: "box-a",
            actions: [
              { kind: "slide_in", offsetMm: [0, 8], startS: 1, durationS: 1, easing: "ease_out" },
              { kind: "fade_out", startS: 4, durationS: 1, easing: "ease_out" },
            ],
          },
        ],
      },
    };
    expect(validateMotionLocal(invisibleEndsLoop).issues.some((i) => i.code === "MOTION_LOOP_DISCONTINUITY")).toBe(false);
  });

  it("fixes wrapTextLines multiline overflow and honors reel-9x16 asymmetric safe margins in hudPainter", () => {
    const mockMeasure = { measureText: (t: string) => ({ width: t.length * 8 } as TextMetrics) };
    // Explicit newline overflow MUST NOT drop lines!
    expect(wrapTextLines(mockMeasure, "Line 1\nLine 2", 400, 1)).toHaveLength(1);
    expect(wrapTextLines(mockMeasure, "Line 1\nLine 2", 400, 1)[0]).toContain("Line 1");
    const fourToThree = wrapTextLines(mockMeasure, "Line 1\nLine 2\nLine 3\nLine 4", 400, 3);
    expect(fourToThree).toHaveLength(3);
    expect(fourToThree[2]).toContain("Line 3");

    // Verify reel-9x16 (1080x1920, safeMargins [180, 144, 320, 72]) keeps citation & caption inside safe box!
    const showcase = SHOWCASE_STARTERS[0].build();
    const reelMotion: Motion = {
      ...generateMotionRecipe(showcase, "pathway", { preset: "reel-9x16", durationS: 10 }),
      citation: { title: "Reels Study", doi: "10.1038/reel" },
    };
    const animated = validateDoc({ ...showcase, motion: reelMotion });
    const fMid = evaluateMotion(animated, 2.0);
    const drawnCalls: { text: string; x: number; y: number }[] = [];
    const mockCtx = {
      save: vi.fn(),
      restore: vi.fn(),
      setTransform: vi.fn(),
      translate: vi.fn(),
      beginPath: vi.fn(),
      moveTo: vi.fn(),
      lineTo: vi.fn(),
      quadraticCurveTo: vi.fn(),
      closePath: vi.fn(),
      rect: vi.fn(),
      clip: vi.fn(),
      fill: vi.fn(),
      stroke: vi.fn(),
      fillRect: vi.fn(),
      measureText: mockMeasure.measureText,
      fillText: (text: string, x: number, y: number) => drawnCalls.push({ text, x, y }),
      font: "",
      fillStyle: "",
      strokeStyle: "",
      lineWidth: 1,
      lineCap: "butt",
      globalAlpha: 1,
      textAlign: "left",
      textBaseline: "top",
    } as unknown as CanvasRenderingContext2D;

    paintMotionHud(mockCtx, fMid, {
      widthPx: 1080,
      heightPx: 1920,
      pxPerMm: 5,
      cameraCxMm: 90,
      cameraCyMm: 60,
      dpr: 1,
    });
    const citeCall = drawnCalls.find((c) => c.text.includes("10.1038/reel"));
    expect(citeCall).toBeDefined();
    // Must anchor at safeTop (180), NEVER below safeBottom (1920 - 320 = 1600)!
    expect(citeCall!.y).toBe(180);
    expect(citeCall!.x).toBe(1080 - 144);
  });

  it("validates all 4 flagship matte Editorial Scientific animated Nature templates across t=0s, 4s, 8s, 12s, 16s with active camera & node motion", () => {
    const showcases = [
      {
        id: "tcr_cart_synapse_signaling_motion",
        raw: tcrMotionRaw,
        requiredNodeIds: [
          "grp_pmhc", "grp_cd19", "grp_lck", "conn_lck_itam",
          "grp_p_itam_1", "grp_p_itam_2", "grp_p_itam_3", "grp_zap70", "grp_p_zap70",
          "conn_tcr_zap", "conn_car_zap", "conn_zap_lat", "grp_lat_hub", "grp_p_lat",
          "conn_lat_plcg", "conn_lat_pkct", "conn_lat_ras",
          "grp_plcg1", "grp_ca2_burst", "grp_calcineurin", "grp_nfat",
          "grp_pkct", "grp_ikk", "grp_p_ikk", "grp_ikba", "grp_p_ikba", "grp_nfkb",
          "grp_ras_gtp", "grp_raf", "grp_mek", "grp_p_mek", "grp_erk", "grp_p_erk",
          "grp_nucleus_env", "grp_pore_1", "grp_pore_2", "grp_pore_3",
          "conn_nfat_nuc", "conn_nfkb_nuc", "conn_erk_nuc",
          "grp_enhancer_locus", "grp_bdna_promoter", "grp_cytokine_mrna",
          "panel_b_frame", "panel_b_curve_zap", "panel_b_curve_erk", "panel_b_curve_nfat",
          "panel_c_frame", "panel_c_bars_rest", "panel_c_bars_tcr", "panel_c_bars_cart",
        ],
        beatProbes: [
          [2.0, "beat_1_synapse_docking"],
          [6.0, "beat_2_triple_branch_cascade"],
          [10.5, "beat_3_nuclear_translocation"],
          [14.0, "beat_4_kinetics_cytokines"],
        ] as const,
        highlightProbe: { t: 11.25, nodeId: "grp_enhancer_locus" },
      },
      {
        id: "lnp_crispr_in_vivo_3d_motion",
        raw: lnpMotionRaw,
        requiredNodeIds: [
          "grp_iv_dose", "grp_lnp_circ", "grp_liver", "grp_membrane", "grp_endosome",
          "grp_mrna_escape", "grp_nucleus", "grp_base_editor", "grp_bdna_target", "grp_edit_locus",
          "conn_iv_lnp", "conn_lnp_liver", "conn_liver_endo", "conn_endo_mrna", "conn_mrna_editor", "conn_editor_dna",
          "panel_b_frame", "panel_b_curve", "panel_b_points", "panel_c_frame", "panel_c_offtarget", "panel_c_alt",
        ],
        beatProbes: [
          [2.0, "beat_1_delivery"],
          [6.0, "beat_2_escape"],
          [10.5, "beat_3_editing"],
          [14.0, "beat_4_readouts"],
        ] as const,
        highlightProbe: { t: 11.55, nodeId: "grp_edit_locus" },
      },
      {
        id: "crispri_pooled_screen_3d_motion",
        raw: crispriMotionRaw,
        requiredNodeIds: [
          "grp_plasmid_pool", "grp_lentivirus", "grp_transduced", "grp_selection", "grp_facs",
          "grp_pcr", "grp_ngs", "grp_b_nucleus", "grp_b_dna", "grp_b_dcas9", "grp_b_silencing_locus",
          "grp_b_h3k9", "grp_b_pol2", "panel_c_frame", "panel_c_depleted", "panel_c_enriched",
        ],
        beatProbes: [
          [2.0, "beat_1_transduction"],
          [6.0, "beat_2_facs_ngs"],
          [10.0, "beat_3_silencing"],
          [14.0, "beat_4_volcano"],
        ] as const,
        highlightProbe: { t: 10.9, nodeId: "grp_b_silencing_locus" },
      },
      {
        id: "car_t_solid_tumor_3d_motion",
        raw: carTMotionRaw,
        requiredNodeIds: [
          "grp_vessel", "grp_cart_blood", "grp_membrane", "grp_stroma_ecm", "grp_caf", "grp_car",
          "grp_synapse_zone", "grp_cart_synapse", "grp_checkpoint", "grp_anti_pd1",
          "grp_tumor_lysis", "grp_lysis_callout", "panel_b_frame", "panel_b_combo", "panel_c_frame", "panel_c_combo",
        ],
        beatProbes: [
          [2.0, "beat_1_extravasation"],
          [6.0, "beat_2_blockade"],
          [10.0, "beat_3_lysis"],
          [14.0, "beat_4_regression"],
        ] as const,
        highlightProbe: { t: 11.1, nodeId: "grp_lysis_callout" },
      },
    ];

    for (const sc of showcases) {
      const doc = validateDoc(parseStrict(sc.raw));
      expect(doc.documentId).toBe(sc.id);
      expect(doc.journalPreset).toBe("nature-2col");
      expect(doc.motion?.durationS).toBe(16);
      expect(doc.motion?.beats).toHaveLength(4);
      expect(doc.motion!.tracks.length).toBeGreaterThanOrEqual(20);
      expect(Object.values(doc.attribution).every((c) => c.zero_attribution_eligible)).toBe(true);

      for (const reqId of sc.requiredNodeIds) {
        expect(doc.nodes[reqId], `${sc.id}: missing semantic node ${reqId}`).toBeDefined();
      }

      // Strict local motion validation: valid, 480 frames, 0 required CC-BY credits, 0 issues
      const rep = validateMotionLocal(doc);
      expect(rep.valid, `${sc.id}: ${JSON.stringify(rep.issues)}`).toBe(true);
      expect(rep.frameCount).toBe(480);
      expect(rep.creditCount).toBe(0);
      expect(rep.issues).toEqual([]);

      const plan = compileMotionPlan(doc);

      // Evaluate across t = 0s, 4s, 8s, 12s, 16s and verify active camera & node motion + displayList rendering
      const sampleTimes = [0, 4, 8, 12, 16];
      const frames = sampleTimes.map((t) => {
        const frame = evaluateMotion(doc, t, { plan });
        expect(Number.isFinite(frame.camera.zoom) && frame.camera.zoom > 0, `${sc.id} @ ${t}s zoom`).toBe(true);
        expect(Number.isFinite(frame.camera.centerMm[0]) && Number.isFinite(frame.camera.centerMm[1])).toBe(true);
        const dl = buildDisplayList(doc, {
          recolor: recolorSpec,
          mediaFor: noMedia,
          renderStyle: "editorial",
          motion: frame,
        });
        expect(dl.length, `${sc.id} @ ${t}s displayList`).toBeGreaterThan(20);
        return frame;
      });

      // Active camera motion across the 5 timeline keyframes
      const cameraPoses = new Set(
        frames.map((f) => `${f.camera.centerMm[0].toFixed(1)},${f.camera.centerMm[1].toFixed(1)},${f.camera.zoom.toFixed(2)}`),
      );
      expect(cameraPoses.size, `${sc.id}: expected distinct camera poses`).toBeGreaterThanOrEqual(4);
      expect(frames[4].camera.zoom, `${sc.id}: final overview zoom at t=16s`).toBeCloseTo(1.0, 2);

      // Active node motion: tracked nodes progressively appear/animate between t=0s and t=16s
      const trackedIds = doc.motion!.tracks.map((tr) => tr.nodeId);
      const visibleAt0 = trackedIds.filter((id) => frames[0].nodes.get(id)?.visible).length;
      const visibleAt16 = trackedIds.filter((id) => frames[4].nodes.get(id)?.visible).length;
      expect(visibleAt0, `${sc.id}: some tracked nodes should start hidden at t=0s`).toBeLessThan(visibleAt16);
      expect(visibleAt16, `${sc.id}: all tracked nodes should be revealed by t=16s`).toBe(trackedIds.length);

      // Mid-beat IDs & signature highlight ring probe
      for (const [t, beatId] of sc.beatProbes) {
        expect(evaluateMotion(doc, t, { plan }).activeBeatId, `${sc.id} @ ${t}s`).toBe(beatId);
      }
      const fHi = evaluateMotion(doc, sc.highlightProbe.t, { plan });
      expect(fHi.nodes.get(sc.highlightProbe.nodeId)?.highlightRing, `${sc.id}: highlightRing`).not.toBeNull();
    }
  });
});

describe("Kinetic Cell-Signaling Primitives (move_to, fade_out, clip_reveal, staggerS)", () => {
  it("evaluates move_to with arcMm perpendicular midpoint bulge, fromDxMm/fromDyMm, cumulative holdEnd across beats, and holdEnd=false reset", () => {
    const doc = buildSyntheticPathwayDoc();
    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 10,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [
        { id: "b1", title: "Dock", caption: "Docking", startS: 0, endS: 5, camera: null, spotlight: null },
        { id: "b2", title: "Translocate", caption: "Nuclear entry", startS: 5, endS: 10, camera: null, spotlight: null },
      ],
      tracks: [
        {
          nodeId: "box-a",
          actions: [
            // Beat 1: move from (0, 0) to (40, 0) with perpendicular arcMm = 10, default holdEnd = true
            { kind: "move_to", startS: 1, durationS: 2, easing: "linear", dxMm: 40, dyMm: 0, arcMm: 10 },
            // Beat 2: cumulative move_to (+10, +20) while Beat 1 remains held
            { kind: "move_to", startS: 5, durationS: 2, easing: "linear", dxMm: 10, dyMm: 20, holdEnd: true },
          ],
        },
        {
          nodeId: "box-b",
          actions: [
            // Starts offset at (-12, -8), moves to (0, 0), and resets (holdEnd: false)
            {
              kind: "move_to",
              startS: 1,
              durationS: 2,
              easing: "linear",
              fromDxMm: -12,
              fromDyMm: -8,
              dxMm: 18,
              dyMm: 4,
              holdEnd: false,
            },
          ],
        },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // Before Beat 1 move_to starts: box-a at (0, 0), box-b holds pre-start (-12, -8)
    const f05 = evaluateMotion(animated, 0.5, { plan });
    expect(f05.nodes.get("box-a")!.translateXMm).toBeCloseTo(0, 4);
    expect(f05.nodes.get("box-a")!.translateYMm).toBeCloseTo(0, 4);
    expect(f05.nodes.get("box-b")!.translateXMm).toBeCloseTo(-12, 4);
    expect(f05.nodes.get("box-b")!.translateYMm).toBeCloseTo(-8, 4);

    // Midpoint of Beat 1 (t = 2.0, u = 0.5): perpendicular normal of (+40, 0) is (0, +1) -> bulge = +10 mm in Y!
    const f20 = evaluateMotion(animated, 2.0, { plan });
    expect(f20.nodes.get("box-a")!.translateXMm).toBeCloseTo(20, 4);
    expect(f20.nodes.get("box-a")!.translateYMm).toBeCloseTo(10, 4);
    expect(f20.nodes.get("box-a")!.translateMm).toEqual([
      f20.nodes.get("box-a")!.translateXMm,
      f20.nodes.get("box-a")!.translateYMm,
    ]);

    // After Beat 1 finishes (t = 4.0): box-a stays docked at (40, 0), box-b (holdEnd: false) resets to (0, 0)
    const f40 = evaluateMotion(animated, 4.0, { plan });
    expect(f40.nodes.get("box-a")!.translateXMm).toBeCloseTo(40, 4);
    expect(f40.nodes.get("box-a")!.translateYMm).toBeCloseTo(0, 4);
    expect(f40.nodes.get("box-b")!.translateXMm).toBeCloseTo(0, 4);
    expect(f40.nodes.get("box-b")!.translateYMm).toBeCloseTo(0, 4);

    // Beat 2 midpoint (t = 6.0) & end (t = 8.0): cumulative translation from (40, 0) -> (45, 10) -> (50, 20)
    const f60 = evaluateMotion(animated, 6.0, { plan });
    expect(f60.nodes.get("box-a")!.translateXMm).toBeCloseTo(45, 4);
    expect(f60.nodes.get("box-a")!.translateYMm).toBeCloseTo(10, 4);
    const f80 = evaluateMotion(animated, 8.0, { plan });
    expect(f80.nodes.get("box-a")!.translateXMm).toBeCloseTo(50, 4);
    expect(f80.nodes.get("box-a")!.translateYMm).toBeCloseTo(20, 4);
  });

  it("evaluates fade_out with toOpacity, scaleEnd (default 0.92), and holdEnd persistence/reset", () => {
    const doc = buildSyntheticPathwayDoc();
    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 8,
      seamlessLoop: false,
      backdrop: "obsidian",
      citation: null,
      beats: [],
      tracks: [
        {
          nodeId: "box-a",
          actions: [{ kind: "fade_out", startS: 1, durationS: 2, easing: "linear" }],
        },
        {
          nodeId: "box-b",
          actions: [
            { kind: "fade_out", startS: 1, durationS: 2, easing: "linear", toOpacity: 0.25, scaleEnd: 0.84, holdEnd: true },
          ],
        },
        {
          nodeId: "label-a",
          actions: [{ kind: "fade_out", startS: 1, durationS: 2, easing: "linear", toOpacity: 0.0, holdEnd: false }],
        },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // Midpoint (t = 2.0): defaults fade 1 -> 0 and scale 1 -> 0.92
    const f20 = evaluateMotion(animated, 2.0, { plan });
    expect(f20.nodes.get("box-a")!.opacity).toBeCloseTo(0.5, 4);
    expect(f20.nodes.get("box-a")!.scale).toBeCloseTo(0.96, 4);
    expect(f20.nodes.get("box-b")!.opacity).toBeCloseTo(0.625, 4);
    expect(f20.nodes.get("box-b")!.scale).toBeCloseTo(0.92, 4);

    // Finished (t = 4.0): box-a hidden at scale 0.92, box-b dimmed precursor at 0.25/0.84, label-a reset (holdEnd: false)
    const f40 = evaluateMotion(animated, 4.0, { plan });
    expect(f40.nodes.get("box-a")!.opacity).toBeCloseTo(0.0, 4);
    expect(f40.nodes.get("box-a")!.scale).toBeCloseTo(0.92, 4);
    expect(f40.nodes.get("box-a")!.visible).toBe(false);
    expect(f40.nodes.get("box-b")!.opacity).toBeCloseTo(0.25, 4);
    expect(f40.nodes.get("box-b")!.scale).toBeCloseTo(0.84, 4);
    expect(f40.nodes.get("box-b")!.visible).toBe(true);
    expect(f40.nodes.get("label-a")!.opacity).toBeCloseTo(1.0, 4);
    expect(f40.nodes.get("label-a")!.scale).toBeCloseTo(1.0, 4);
  });

  it("evaluates clip_reveal across all 4 directions, emits displayList clipRect, and validates bounds", () => {
    const base = emptyDoc("clip-reveal-test", "nature-2col", 100, "Clip Reveal");
    const r1 = { ...makeShape(base, [10, 20], "rect", 40, 20), id: "r-ltr", name: "r-ltr", fill: "slot1" as const };
    const r2 = { ...makeShape(base, [60, 20], "rect", 40, 20), id: "r-rtl", name: "r-rtl", fill: "slot2" as const };
    const r3 = { ...makeShape(base, [10, 50], "rect", 40, 20), id: "r-btt", name: "r-btt", fill: "slot3" as const };
    const r4 = { ...makeShape(base, [60, 50], "rect", 40, 20), id: "r-ttb", name: "r-ttb", fill: "slot4" as const };
    const doc = validateDoc(
      applyEdits(
        base,
        [
          { op: "put", node: r1 },
          { op: "put", node: r2 },
          { op: "put", node: r3 },
          { op: "put", node: r4 },
          { op: "layers", layers: [{ ...base.layers[0], roots: ["r-ltr", "r-rtl", "r-btt", "r-ttb"] }] },
        ],
        noCredit,
      ),
    );

    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 6,
      seamlessLoop: false,
      backdrop: "paper",
      citation: null,
      beats: [],
      tracks: [
        // Omit direction to verify default "left_to_right"
        { nodeId: "r-ltr", actions: [{ kind: "clip_reveal", startS: 1, durationS: 2, easing: "linear" }] },
        { nodeId: "r-rtl", actions: [{ kind: "clip_reveal", startS: 1, durationS: 2, easing: "linear", direction: "right_to_left" }] },
        { nodeId: "r-btt", actions: [{ kind: "clip_reveal", startS: 1, durationS: 2, easing: "linear", direction: "bottom_to_top" }] },
        { nodeId: "r-ttb", actions: [{ kind: "clip_reveal", startS: 1, durationS: 2, easing: "linear", direction: "top_to_bottom" }] },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // Before start: hidden with progress 0
    const f05 = evaluateMotion(animated, 0.5, { plan });
    expect(f05.nodes.get("r-ltr")!.visible).toBe(false);
    expect(f05.nodes.get("r-ltr")!.clipRect).toEqual({ direction: "left_to_right", progress: 0 });

    // Midpoint (t = 2.0, progress = 0.5): verify clipRect state + displayList clipRect geometry for all 4 directions
    const f20 = evaluateMotion(animated, 2.0, { plan });
    expect(f20.nodes.get("r-ltr")!.clipRect).toEqual({ direction: "left_to_right", progress: 0.5 });
    expect(f20.nodes.get("r-rtl")!.clipRect).toEqual({ direction: "right_to_left", progress: 0.5 });
    expect(f20.nodes.get("r-btt")!.clipRect).toEqual({ direction: "bottom_to_top", progress: 0.5 });
    expect(f20.nodes.get("r-ttb")!.clipRect).toEqual({ direction: "top_to_bottom", progress: 0.5 });

    const dlMid = buildDisplayList(animated, { recolor: recolorSpec, mediaFor: noMedia, motion: f20 });
    const clipPushes = dlMid.filter((d): d is PushDraw => d.op === "push" && Boolean(d.clipRect));
    expect(clipPushes).toHaveLength(4);
    // r-ltr: x=10, w=20
    expect(clipPushes[0].clipRect!.x).toBeCloseTo(10, 3);
    expect(clipPushes[0].clipRect!.w).toBeCloseTo(20, 3);
    // r-rtl: x=60 + 40*(1-0.5) = 80, w=20
    expect(clipPushes[1].clipRect!.x).toBeCloseTo(80, 3);
    expect(clipPushes[1].clipRect!.w).toBeCloseTo(20, 3);
    // r-btt: y=50 + 20*(1-0.5) = 60, h=10 (rises from bottom baseline y=70!)
    expect(clipPushes[2].clipRect!.y).toBeCloseTo(60, 3);
    expect(clipPushes[2].clipRect!.h).toBeCloseTo(10, 3);
    // r-ttb: y=50, h=10
    expect(clipPushes[3].clipRect!.y).toBeCloseTo(50, 3);
    expect(clipPushes[3].clipRect!.h).toBeCloseTo(10, 3);

    // End (t = 3.5): fully revealed, zero clipRect push emitted
    const f35 = evaluateMotion(animated, 3.5, { plan });
    const dlEnd = buildDisplayList(animated, { recolor: recolorSpec, mediaFor: noMedia, motion: f35 });
    expect(dlEnd.filter((d): d is PushDraw => d.op === "push" && Boolean(d.clipRect))).toHaveLength(0);

    // CanvasRenderer applies clipRect via ctx.save(); ctx.beginPath(); ctx.rect(...); ctx.clip(); ... ctx.restore()
    const origPath2D = globalThis.Path2D;
    const origNavigator = globalThis.navigator;
    class MockPath2D {
      moveTo() {}
      lineTo() {}
      bezierCurveTo() {}
      closePath() {}
    }
    (globalThis as unknown as { Path2D: unknown }).Path2D = MockPath2D;
    if (typeof origNavigator === "undefined") {
      Object.defineProperty(globalThis, "navigator", { value: { userAgent: "vitest" }, configurable: true });
    }
    try {
      const clippedRects: [number, number, number, number][] = [];
      let clipCalls = 0;
      const mockCtx = {
        save: vi.fn(),
        restore: vi.fn(),
        setTransform: vi.fn(),
        clearRect: vi.fn(),
        fillRect: vi.fn(),
        beginPath: vi.fn(),
        rect: (x: number, y: number, w: number, h: number) => clippedRects.push([x, y, w, h]),
        clip: () => {
          clipCalls++;
        },
        moveTo: vi.fn(),
        lineTo: vi.fn(),
        closePath: vi.fn(),
        fill: vi.fn(),
        stroke: vi.fn(),
        setLineDash: vi.fn(),
        lineJoin: "round",
        lineCap: "round",
        fillStyle: "",
        strokeStyle: "",
        lineWidth: 1,
        lineDashOffset: 0,
        globalAlpha: 1,
      } as unknown as CanvasRenderingContext2D;
      const mockCanvas = {
        width: 800,
        height: 600,
        getContext: () => mockCtx,
      } as unknown as HTMLCanvasElement;
      const renderer = new CanvasRenderer(mockCanvas);
      renderer.paintImmediate(dlMid, animated.artboard, { cx: 90, cy: 50, zoom: 1 });
      expect(clipCalls).toBe(4);
      expect(clippedRects).toHaveLength(4);
      expect(clippedRects[0][0]).toBeCloseTo(10, 3);
      expect(clippedRects[0][2]).toBeCloseTo(20, 3);
      expect(clippedRects[2][1]).toBeCloseTo(60, 3);
      expect(clippedRects[2][3]).toBeCloseTo(10, 3);
      renderer.dispose();
    } finally {
      (globalThis as unknown as { Path2D: unknown }).Path2D = origPath2D;
      if (typeof origNavigator === "undefined") {
        delete (globalThis as unknown as { navigator?: unknown }).navigator;
      }
    }

    // Validation bounds checks
    expect(() =>
      validateDoc({
        ...doc,
        motion: {
          ...motion,
          tracks: [{ nodeId: "r-ltr", actions: [{ kind: "move_to", startS: 0, durationS: 1, easing: "linear", dxMm: 501, dyMm: 0 }] }],
        },
      }),
    ).toThrow();
    expect(() =>
      validateDoc({
        ...doc,
        motion: {
          ...motion,
          tracks: [{ nodeId: "r-ltr", actions: [{ kind: "move_to", startS: 0, durationS: 1, easing: "linear", dxMm: 10, dyMm: 0, arcMm: -505 }] }],
        },
      }),
    ).toThrow();
    expect(() =>
      validateDoc({
        ...doc,
        motion: {
          ...motion,
          tracks: [{ nodeId: "r-ltr", actions: [{ kind: "fade_out", startS: 0, durationS: 1, easing: "linear", scaleEnd: 2.5 }] }],
        },
      }),
    ).toThrow();
    const localBad = validateMotionLocal({
      ...doc,
      motion: {
        ...motion,
        tracks: [
          { nodeId: "r-ltr", actions: [{ kind: "move_to", startS: 0, durationS: 1, easing: "linear", dxMm: 600, dyMm: 0 }] },
          { nodeId: "r-rtl", actions: [{ kind: "fade_out", startS: 0, durationS: 1, easing: "linear", toOpacity: 1.5, scaleEnd: 0.01 }] },
        ],
      },
    });
    expect(localBad.valid).toBe(false);
    expect(localBad.issues.some((i) => i.code === "MOTION_MOVE_RANGE")).toBe(true);
    expect(localBad.issues.some((i) => i.code === "MOTION_FADE_OPACITY")).toBe(true);
    expect(localBad.issues.some((i) => i.code === "MOTION_SCALE_RANGE")).toBe(true);
  });

  it("honors staggerS across multi-child group targets for phosphorylation domino waves", () => {
    const base = emptyDoc("stagger-test", "nature-2col", 100, "Stagger Test");
    const p1 = { ...makeShape(base, [10, 10], "ellipse", 6, 6), id: "p-1", name: "p-1", fill: "slot1" as const };
    const p2 = { ...makeShape(base, [20, 10], "ellipse", 6, 6), id: "p-2", name: "p-2", fill: "slot1" as const };
    const p3 = { ...makeShape(base, [30, 10], "ellipse", 6, 6), id: "p-3", name: "p-3", fill: "slot1" as const };
    const grp = {
      id: "grp-phospho",
      name: "grp-phospho",
      type: "group" as const,
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0] as [number, number],
      rotationDeg: 0,
      scale: 1,
      children: ["p-1", "p-2", "p-3"],
      panel: null,
    };
    const doc = validateDoc(
      applyEdits(
        base,
        [
          { op: "put", node: p1 },
          { op: "put", node: p2 },
          { op: "put", node: p3 },
          { op: "put", node: grp },
          { op: "layers", layers: [{ ...base.layers[0], roots: ["grp-phospho"] }] },
        ],
        noCredit,
      ),
    );
    const motion: Motion = {
      version: 1,
      preset: "tweet-16x9",
      durationS: 6,
      seamlessLoop: false,
      backdrop: "paper",
      citation: null,
      beats: [],
      tracks: [
        {
          nodeId: "grp-phospho",
          actions: [{ kind: "scale_pop", fromScale: 0.4, startS: 1.0, durationS: 0.5, easing: "linear", staggerS: 0.25 }],
        },
      ],
    };
    const animated = validateDoc({ ...doc, motion });
    const plan = compileMotionPlan(animated);

    // At t = 1.15s: p-1 started at 1.0 (visible), p-2 starts at 1.25 (hidden), p-3 starts at 1.50 (hidden)
    const f115 = evaluateMotion(animated, 1.15, { plan });
    expect(f115.nodes.get("p-1")!.visible).toBe(true);
    expect(f115.nodes.get("p-2")!.visible).toBe(false);
    expect(f115.nodes.get("p-3")!.visible).toBe(false);

    // At t = 1.35s: p-1 & p-2 visible, p-3 still hidden
    const f135 = evaluateMotion(animated, 1.35, { plan });
    expect(f135.nodes.get("p-1")!.visible).toBe(true);
    expect(f135.nodes.get("p-2")!.visible).toBe(true);
    expect(f135.nodes.get("p-3")!.visible).toBe(false);

    // At t = 2.05s: all three finished at scale 1.0
    const f205 = evaluateMotion(animated, 2.05, { plan });
    expect(f205.nodes.get("p-1")!.scale).toBeCloseTo(1.0, 4);
    expect(f205.nodes.get("p-2")!.scale).toBeCloseTo(1.0, 4);
    expect(f205.nodes.get("p-3")!.scale).toBeCloseTo(1.0, 4);
  });

  it("evaluates tcr_cart_synapse_signaling_motion.figsmith kinetic primitives across Beats 1-4 (move_to, fade_out, clip_reveal)", () => {
    const doc = validateDoc(parseStrict(tcrMotionRaw));
    const report = validateMotionLocal(doc);
    expect(report.valid, JSON.stringify(report.issues)).toBe(true);
    expect(report.frameCount).toBe(480);
    expect(report.durationS).toBe(16);
    expect(report.creditCount).toBe(0);
    expect(report.issues).toEqual([]);

    const plan = compileMotionPlan(doc);

    // Beat 1 (0.0-4.0s): synapse docking & ZAP-70 cytosolic translocation with arcMm bulge
    const fBeat1Pre = evaluateMotion(doc, 0.5, { plan });
    expect(fBeat1Pre.activeBeatId).toBe("beat_1_synapse_docking");
    expect(fBeat1Pre.nodes.get("grp_pmhc")!.translateYMm).toBeLessThan(0);
    expect(fBeat1Pre.nodes.get("grp_cd19")!.translateYMm).toBeLessThan(0);
    expect(fBeat1Pre.nodes.get("grp_lck")!.translateXMm).toBeCloseTo(-5.5, 2);
    expect(fBeat1Pre.nodes.get("grp_zap70")!.translateYMm).toBeCloseTo(7.5, 2);

    const fZapMid = evaluateMotion(doc, 2.55, { plan });
    expect(fZapMid.nodes.get("grp_zap70")!.translateYMm).toBeGreaterThan(0.5);
    expect(fZapMid.nodes.get("grp_zap70")!.translateYMm).toBeLessThan(7.0);
    expect(Math.abs(fZapMid.nodes.get("grp_zap70")!.translateXMm)).toBeGreaterThan(0.5); // arcMm=-2.0 lateral bulge

    const fZapDocked = evaluateMotion(doc, 3.1, { plan });
    expect(fZapDocked.nodes.get("grp_zap70")!.translateXMm).toBeCloseTo(0, 3);
    expect(fZapDocked.nodes.get("grp_zap70")!.translateYMm).toBeCloseTo(0, 3);

    // Beat 2 (4.0-8.5s): simultaneous triple branch draw-on, Ca2+ burst downward, IkBa physical degradation via fade_out
    const fBranch = evaluateMotion(doc, 4.45, { plan });
    expect(fBranch.activeBeatId).toBe("beat_2_triple_branch_cascade");
    expect(fBranch.nodes.get("conn_lat_plcg")!.drawProgress).toBeGreaterThan(0.1);
    expect(fBranch.nodes.get("conn_lat_pkct")!.drawProgress).toBeGreaterThan(0.1);
    expect(fBranch.nodes.get("conn_lat_ras")!.drawProgress).toBeGreaterThan(0.1);

    const fCaBurst = evaluateMotion(doc, 5.4, { plan });
    expect(fCaBurst.nodes.get("grp_ca2_burst")!.translateYMm).toBeLessThan(0);

    const fIkbaPre = evaluateMotion(doc, 6.7, { plan });
    expect(fIkbaPre.nodes.get("grp_ikba")!.opacity).toBeCloseTo(1.0, 2);

    const fIkbaDegraded = evaluateMotion(doc, 8.1, { plan });
    expect(fIkbaDegraded.nodes.get("grp_ikba")!.opacity).toBeCloseTo(0.18, 2);
    expect(fIkbaDegraded.nodes.get("grp_ikba")!.scale).toBeCloseTo(0.86, 2);
    expect(fIkbaDegraded.nodes.get("grp_ikba")!.visible).toBe(true);

    // Beat 3 (8.5-12.5s): triple nuclear translocation (move_to dyMm=6.5 holdEnd) + cytokine mRNA left_to_right clip_reveal
    const fTransMid = evaluateMotion(doc, 9.7, { plan });
    expect(fTransMid.activeBeatId).toBe("beat_3_nuclear_translocation");
    expect(fTransMid.nodes.get("grp_nfat")!.translateYMm).toBeGreaterThan(1.0);
    expect(fTransMid.nodes.get("grp_nfkb")!.translateYMm).toBeGreaterThan(0.5);
    expect(fTransMid.nodes.get("grp_erk")!.translateYMm).toBeGreaterThan(0.2);

    const fTransEnd = evaluateMotion(doc, 11.7, { plan });
    expect(fTransEnd.nodes.get("grp_nfat")!.translateYMm).toBeCloseTo(6.5, 2);
    expect(fTransEnd.nodes.get("grp_nfkb")!.translateYMm).toBeCloseTo(6.5, 2);
    expect(fTransEnd.nodes.get("grp_erk")!.translateYMm).toBeCloseTo(6.5, 2);
    expect(fTransEnd.nodes.get("grp_cytokine_mrna")!.clipRect?.direction).toBe("left_to_right");
    expect(fTransEnd.nodes.get("grp_cytokine_mrna")!.clipRect?.progress).toBeGreaterThan(0.1);
    expect(fTransEnd.nodes.get("grp_cytokine_mrna")!.clipRect?.progress).toBeLessThan(0.99);

    // Beat 4 (12.5-16.0s): staggered kinetic curves (left_to_right) & effector cytokine bars (bottom_to_top)
    const fBeat4Curves = evaluateMotion(doc, 13.35, { plan });
    expect(fBeat4Curves.activeBeatId).toBe("beat_4_kinetics_cytokines");
    const zapClip = fBeat4Curves.nodes.get("panel_b_curve_zap")!.clipRect!;
    const erkClip = fBeat4Curves.nodes.get("panel_b_curve_erk")!.clipRect!;
    const nfatClip = fBeat4Curves.nodes.get("panel_b_curve_nfat")!.clipRect!;
    expect(zapClip.direction).toBe("left_to_right");
    expect(erkClip.direction).toBe("left_to_right");
    expect(nfatClip.direction).toBe("left_to_right");
    expect(zapClip.progress).toBeGreaterThan(erkClip.progress);
    expect(erkClip.progress).toBeGreaterThan(nfatClip.progress);
    expect(nfatClip.progress).toBe(0);

    const fBeat4Bars = evaluateMotion(doc, 14.4, { plan });
    const restClip = fBeat4Bars.nodes.get("panel_c_bars_rest")!.clipRect!;
    const tcrClip = fBeat4Bars.nodes.get("panel_c_bars_tcr")!.clipRect!;
    const cartClip = fBeat4Bars.nodes.get("panel_c_bars_cart")!.clipRect!;
    expect(restClip.direction).toBe("bottom_to_top");
    expect(tcrClip.direction).toBe("bottom_to_top");
    expect(cartClip.direction).toBe("bottom_to_top");
    expect(restClip.progress).toBe(1);
    expect(tcrClip.progress).toBeGreaterThan(cartClip.progress);
    expect(cartClip.progress).toBeGreaterThan(0.05);
    expect(cartClip.progress).toBeLessThan(0.95);
  });
});
