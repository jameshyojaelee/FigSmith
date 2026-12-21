// Frame-exact offline deterministic video exporter:
// - Validates motion timeline (blocking export on errors like INSUFFICIENT_CREDIT_DURATION < 3s)
// - Pre-warms bundled fonts & high-LOD sprites (including real style_toggle icon variants & WKWebView LRU recovery)
// - 2x supersampled Canvas2D render with shared `paintMotionHud` for 100% live/export parity
// - Tier 1: Desktop native system `ffmpeg` fast-path via Tauri v2 raw binary RGBA streaming + live abort + atomic `.ATTRIBUTION.md`
// - Tier 2: Zero-dependency browser fallback (Safari-safe MediaRecorder, RIFF Animated WebP, low-RAM streaming GIF89a, PNG ZIP)
import { ccBy3NoticeMarkdown, creditText, legendCredits } from "../audit/presentation";
import {
  cancelMotionExport,
  downloadBlob,
  env,
  finishMotionExport,
  probeMotionExport,
  pushMotionExportFrame,
  saveFile,
  startMotionExport,
  type MotionExportCapabilities,
  type SaveOutcome,
} from "../bridge/platform";
import { recolorSpec } from "../color/recolor";
import { BASE_PX_PER_MM, CanvasRenderer, type CameraState } from "../render/CanvasRenderer";
import { buildDisplayList } from "../render/displayList";
import { lodFor } from "../render/spriteCache";
import type { FigSmithDocV1 } from "../scene/types";
import { compileMotionPlan, evaluateMotion, validateMotionLocal } from "./evaluator";
import { buildMedianCutPalette, StreamingGifEncoder } from "./gifEncoder";
import { createDefaultMotion } from "./recipes";
import {
  MOTION_PRESETS,
  type ExportBackend,
  type ExportProgress,
  type MediaLookup,
  type VideoExportConfig,
} from "./types";
import { isWebpContainer, muxAnimatedWebp, type WebpFrameInput } from "./webpMuxer";
import { buildZipStore, type ZipEntryInput } from "./zipStore";

export type VideoExportResult = {
  savedPath: string | null;
  byteLen: number;
  backend: ExportProgress["backend"];
  attributionFile?: string;
  attributionMarkdown?: string;
};

export async function probeVideoExportCapabilities(): Promise<MotionExportCapabilities> {
  return await probeMotionExport();
}

function nextMacrotask(): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function throwIfAborted(signal?: AbortSignal): void {
  if (signal?.aborted) {
    throw new DOMException("Video export cancelled", "AbortError");
  }
}

function raceWithAbortAndTimeout<T>(promise: Promise<T>, signal?: AbortSignal, timeoutMs = 5000): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException("Video export cancelled", "AbortError"));
      return;
    }
    let settled = false;
    const cleanup = () => {
      clearTimeout(timer);
      signal?.removeEventListener("abort", onAbort);
    };
    const onAbort = () => {
      if (settled) return;
      settled = true;
      cleanup();
      reject(new DOMException("Video export cancelled", "AbortError"));
    };
    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      cleanup();
      reject(new Error("MediaRecorder finalize timed out"));
    }, timeoutMs);
    signal?.addEventListener("abort", onAbort, { once: true });
    promise.then(
      (v) => {
        if (settled) return;
        settled = true;
        cleanup();
        resolve(v);
      },
      (err) => {
        if (settled) return;
        settled = true;
        cleanup();
        reject(err);
      },
    );
  });
}

function sanitizeBaseName(title: string): string {
  const clean = (title || "figsmith-animation")
    .replace(/\.(figsmith|figsmithz)$/i, "")
    .replace(/[^A-Za-z0-9._-]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return clean || "figsmith-animation";
}

function canvasToBlob(canvas: HTMLCanvasElement, mime: string, quality?: number): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (b) => (b ? resolve(b) : reject(new Error(`Canvas failed to encode ${mime}`))),
      mime,
      quality,
    );
  });
}

function pickMediaRecorderMime(prefer: "mp4" | "webm"): { mime: string; ext: "mp4" | "webm" } | null {
  if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
    return null;
  }
  const mp4Candidates = [
    "video/mp4;codecs=avc1.640028",
    "video/mp4;codecs=avc1.42E01E",
    "video/mp4",
  ];
  const webmCandidates = [
    "video/webm;codecs=vp9",
    "video/webm;codecs=vp8",
    "video/webm",
  ];
  const ordered = prefer === "mp4" ? [...mp4Candidates, ...webmCandidates] : [...webmCandidates, ...mp4Candidates];
  for (const mime of ordered) {
    try {
      if (MediaRecorder.isTypeSupported(mime)) {
        return { mime, ext: mime.startsWith("video/mp4") ? "mp4" : "webm" };
      }
    } catch {
      // ignore unsupported query
    }
  }
  return null;
}

function buildEncodeScript(base: string, fps: number, quality: VideoExportConfig["quality"]): string {
  const crf = quality === "master" ? "14" : quality === "publication" ? "16" : "20";
  const preset = quality === "master" ? "slow" : quality === "publication" ? "medium" : "veryfast";
  return [
    "#!/usr/bin/env bash",
    "set -euo pipefail",
    `# FigSmith BT.709 H.264 High@4.2 +faststart encoder for "${base}"`,
    `ffmpeg -hide_banner -y \\`,
    `  -framerate ${fps} -i "frames/frame_%04d.png" \\`,
    `  -an \\`,
    `  -vf "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p" \\`,
    `  -c:v libx264 -profile:v high -level:v 4.2 -crf ${crf} -preset ${preset} \\`,
    `  -maxrate 8000k -bufsize 24000k \\`,
    `  -colorspace bt709 -color_primaries bt709 -color_trc bt709 \\`,
    `  -movflags +faststart \\`,
    `  "${base}.mp4"`,
    `echo "Encoded ${base}.mp4"`,
    "",
  ].join("\n");
}

export function buildAttributionMarkdown(doc: FigSmithDocV1, base: string): string | null {
  const rawCredits = creditText(doc);
  if (!rawCredits) return null;
  const ccBy3Notice = ccBy3NoticeMarkdown(doc);
  const legend = legendCredits(doc);
  return [
    `# Attribution & Asset Credits — ${base}`,
    "",
    ...(ccBy3Notice ? [ccBy3Notice.trimEnd(), ""] : []),
    legend,
    "",
    "## Required Non-CC0 Asset Ledger",
    "",
    "```text",
    rawCredits.trimEnd(),
    "```",
    "",
  ].join("\n");
}

export function canUseDesktopFfmpeg(
  format: VideoExportConfig["format"],
  caps: MotionExportCapabilities | null,
): boolean {
  if (!caps || !caps.ffmpegAvailable || format === "png-zip") return false;
  switch (format) {
    case "mp4":
      return caps.encoders.h264;
    case "webp":
      return caps.encoders.webp;
    case "gif":
      return caps.encoders.gif;
    case "webm":
      return caps.encoders.webm;
  }
}

export function selectExportBackend(
  format: VideoExportConfig["format"],
  caps: MotionExportCapabilities | null,
): ExportBackend {
  if (canUseDesktopFfmpeg(format, caps)) return "desktop-ffmpeg";
  switch (format) {
    case "png-zip":
      return "png-zip";
    case "gif":
      return "pure-gif";
    case "webp":
      return "pure-webp";
    case "mp4":
    case "webm":
      return pickMediaRecorderMime(format) ? "mediarecorder" : "png-zip";
  }
}

/** Cap Pure-TS GIF dimensions to <= 960px long edge (even dims) to avoid multi-GB browser RAM spikes. */
export function pureGifDimensions(outW: number, outH: number): [number, number] {
  const maxLong = 960;
  const longest = Math.max(outW, outH);
  if (longest <= maxLong) return [outW, outH];
  const scale = maxLong / longest;
  const w = Math.max(2, Math.round((outW * scale) / 2) * 2);
  const h = Math.max(2, Math.round((outH * scale) / 2) * 2);
  return [w, h];
}

export async function exportMotionVideo(
  doc: FigSmithDocV1,
  config: VideoExportConfig,
  opts: {
    mediaFor: MediaLookup;
    renderStyle: "studio" | "editorial";
    onProgress?: (p: ExportProgress) => void;
    signal?: AbortSignal;
  },
): Promise<VideoExportResult> {
  throwIfAborted(opts.signal);

  const presetSpec = MOTION_PRESETS[config.preset] ?? MOTION_PRESETS["tweet-16x9"];
  const rawW = presetSpec.widthPx;
  const rawH = presetSpec.heightPx;
  const fullOutW = rawW - (rawW & 1);
  const fullOutH = rawH - (rawH & 1);
  const aspect = fullOutW / fullOutH;

  // Always apply `config.preset` so HUD safe margins and scaling match the chosen export target!
  const docWithMotion: FigSmithDocV1 = doc.motion
    ? { ...doc, motion: { ...doc.motion, preset: config.preset } }
    : { ...doc, motion: createDefaultMotion(doc, config.preset) };

  // Block export on validation errors (e.g. INSUFFICIENT_CREDIT_DURATION < 3.0s with CC-BY credits!)
  const validation = validateMotionLocal(docWithMotion);
  if (!validation.valid) {
    const firstErr = validation.issues.find((i) => i.severity === "error");
    throw new Error(
      firstErr ? `${firstErr.code}: ${firstErr.message}` : "Animation timeline has blocking validation errors.",
    );
  }

  const caps = config.format === "png-zip" ? null : await probeVideoExportCapabilities();
  let backend = selectExportBackend(config.format, caps);

  // Cap output resolution on Pure-TS GIF fallback (prevents 1080p browser OOM)
  const [outW, outH] = backend === "pure-gif" ? pureGifDimensions(fullOutW, fullOutH) : [fullOutW, fullOutH];

  const plan = compileMotionPlan(docWithMotion);
  const totalFrames = Math.max(1, Math.round(plan.durationS * config.fps));
  const ss = config.quality === "draft" ? 1 : Math.min(2, Math.floor(3840 / Math.max(outW, outH)) || 1);
  const hiW = outW * ss;
  const hiH = outH * ss;
  const base = sanitizeBaseName(doc.title);

  const emitProgress = (phase: ExportProgress["phase"], frame: number, startedAt: number | null) => {
    const pct =
      phase === "done"
        ? 100
        : phase === "preparing"
          ? 0
          : Math.min(99, Math.round((frame / Math.max(1, totalFrames)) * 100));
    let etaSec: number | null = null;
    if (startedAt !== null && frame > 0 && frame < totalFrames) {
      const elapsed = (performance.now() - startedAt) / 1000;
      const rate = frame / Math.max(0.05, elapsed);
      etaSec = Math.max(0, (totalFrames - frame) / Math.max(0.01, rate));
    }
    opts.onProgress?.({ phase, frame, totalFrames, pct, etaSec, backend });
  };

  emitProgress("preparing", 0, null);

  // 1. Pre-warm bundled fonts
  if (typeof document !== "undefined" && document.fonts?.load) {
    try {
      await Promise.allSettled([
        document.fonts.load('400 24px Arimo'),
        document.fonts.load('700 24px Arimo'),
        document.fonts.load('400 24px "STIX Two Math"'),
      ]);
    } catch {
      // non-fatal
    }
  }
  throwIfAborted(opts.signal);

  // 2. Allocate supersampled offscreen render canvas + output resolve canvas
  const hiCanvas = document.createElement("canvas");
  hiCanvas.width = hiW;
  hiCanvas.height = hiH;
  const outCanvas = document.createElement("canvas");
  outCanvas.width = outW;
  outCanvas.height = outH;
  const outCtx = outCanvas.getContext("2d", { willReadFrequently: true });
  if (!outCtx) throw new Error("Failed to acquire 2D context for video export");

  const exportRenderer = new CanvasRenderer(hiCanvas);
  exportRenderer.resize(hiW, hiH, 1);

  let desktopSessionId: string | null = null;
  let desktopAbortListener: (() => void) | null = null;

  try {
    // 3. Pre-warm all sprites at peak zoomed LOD (including synthetic motion style overrides when style_toggle exists!)
    const maxZoom = Math.max(
      1,
      ...plan.beats.map((b) => b.cameraZoom),
      ...plan.globalActions.map((a) => (a.action.kind === "camera_move" ? a.action.camera[2] : 1)),
    );
    const fitW0 = Math.max(docWithMotion.artboard.widthMm, docWithMotion.artboard.heightMm * aspect);
    const peakPxPerMm = (hiW / Math.max(1, fitW0)) * Math.min(4, maxZoom);
    const styleToggleTargets = new Set<"editorial" | "studio">();
    for (const a of plan.globalActions) {
      if (a.action.kind === "style_toggle") styleToggleTargets.add(a.action.to);
    }

    const staticList = buildDisplayList(docWithMotion, {
      recolor: recolorSpec,
      mediaFor: opts.mediaFor,
      renderStyle: opts.renderStyle,
    });
    await exportRenderer.prewarmSprites(staticList, peakPxPerMm, opts.signal);

    if (styleToggleTargets.size > 0) {
      const baseEval = evaluateMotion(docWithMotion, 0, { plan, aspectOverride: aspect });
      for (const targetStyle of styleToggleTargets) {
        const syntheticFrame = { ...baseEval, renderStyleOverride: targetStyle };
        const altList = buildDisplayList(docWithMotion, {
          recolor: recolorSpec,
          mediaFor: opts.mediaFor,
          renderStyle: targetStyle,
          motion: syntheticFrame,
        });
        await exportRenderer.prewarmSprites(altList, peakPxPerMm, opts.signal);
      }
    }

    exportRenderer.setAnimating(true);
    throwIfAborted(opts.signal);

    // Frame renderer: guarantees every sprite in `list` is hot in SpriteCache at peak LOD!
    const renderFrame = async (frameIndex: number, targetW = outW, targetH = outH, targetCtx = outCtx) => {
      const tSec = plan.seamlessLoop
        ? (frameIndex / totalFrames) * plan.durationS
        : totalFrames === 1
          ? 0
          : (frameIndex / (totalFrames - 1)) * plan.durationS;
      const evaluated = evaluateMotion(docWithMotion, tSec, {
        plan,
        aspectOverride: aspect,
        includeCreditSlate: config.includeCreditSlate,
      });
      const list = buildDisplayList(docWithMotion, {
        recolor: recolorSpec,
        mediaFor: opts.mediaFor,
        renderStyle: opts.renderStyle,
        motion: evaluated,
      });
      const visW = Math.max(1e-3, evaluated.camera.visibleBoxMm.w);
      const pxPerMm = hiW / visW;
      const decodePxPerMm = Math.max(pxPerMm, peakPxPerMm);

      let needsDecode = false;
      for (const d of list) {
        if (d.op !== "sprite") continue;
        const lod = lodFor(Math.max(d.box.w, d.box.h) * pxPerMm);
        if (!exportRenderer.cache.has(d.key, lod) && !exportRenderer.cache.nearest(d.key, lod)) {
          needsDecode = true;
          break;
        }
      }
      if (needsDecode) {
        await exportRenderer.prewarmSprites(list, decodePxPerMm, opts.signal);
        throwIfAborted(opts.signal);
      }

      const cam: CameraState = {
        cx: evaluated.camera.centerMm[0],
        cy: evaluated.camera.centerMm[1],
        zoom: pxPerMm / BASE_PX_PER_MM,
      };
      exportRenderer.paintImmediate(list, docWithMotion.artboard, cam, evaluated);
      targetCtx.clearRect(0, 0, targetW, targetH);
      targetCtx.imageSmoothingEnabled = true;
      targetCtx.imageSmoothingQuality = "high";
      targetCtx.drawImage(hiCanvas, 0, 0, targetW, targetH);
      return evaluated;
    };

    const attrMd = buildAttributionMarkdown(docWithMotion, base);

    const resolveFallbackAttribution = (saved: SaveOutcome, ext: string): { attributionFile?: string; attributionMarkdown?: string } => {
      if (!attrMd || saved.kind === "cancelled") return {};
      if (saved.kind === "disk" && saved.attributionPath) {
        return { attributionFile: saved.attributionPath, attributionMarkdown: attrMd };
      }
      if (env.isTauri) {
        return { attributionMarkdown: attrMd };
      }
      if (saved.kind === "download") {
        const attrName = `${base}.${ext}.ATTRIBUTION.md`;
        downloadBlob(new Blob([attrMd], { type: "text/markdown" }), attrName);
        return { attributionFile: attrName, attributionMarkdown: attrMd };
      }
      return { attributionMarkdown: attrMd };
    };

    // ---- TIER 1: Desktop Native FFmpeg Streaming Fast-Path ----
    if (backend === "desktop-ffmpeg" && config.format !== "png-zip") {
      const ext = config.format;
      const session = await startMotionExport({
        format: ext,
        width: outW,
        height: outH,
        fps: config.fps,
        totalFrames,
        quality: config.quality,
        loopMode: plan.seamlessLoop,
        suggestedName: `${base}.${ext}`,
      });
      if (!session) {
        return { savedPath: null, byteLen: 0, backend };
      }
      desktopSessionId = session.sessionId;
      // Wire live AbortSignal -> cancelMotionExport immediately so cancelling during finishMotionExport kills ffmpeg!
      if (opts.signal) {
        const sid = session.sessionId;
        desktopAbortListener = () => {
          void cancelMotionExport(sid);
        };
        opts.signal.addEventListener("abort", desktopAbortListener, { once: true });
      }
      const startedAt = performance.now();

      for (let f = 0; f < totalFrames; f++) {
        throwIfAborted(opts.signal);
        await renderFrame(f);
        throwIfAborted(opts.signal);
        const img = outCtx.getImageData(0, 0, outW, outH);
        const rgba = new Uint8Array(img.data.buffer, img.data.byteOffset, img.data.byteLength);
        await pushMotionExportFrame(session.sessionId, f, rgba);
        emitProgress("rendering", f + 1, startedAt);
        if ((f & 1) === 1) await nextMacrotask();
      }
      throwIfAborted(opts.signal);

      emitProgress("finalizing", totalFrames, startedAt);
      const finished = await finishMotionExport(session.sessionId, attrMd);
      desktopSessionId = null;
      throwIfAborted(opts.signal);
      emitProgress("done", totalFrames, startedAt);
      return {
        savedPath: finished.path,
        byteLen: finished.byteLen,
        backend,
        // Never fabricate attributionFile if Rust didn't return an actual written attributionPath
        attributionFile: finished.attributionPath ?? undefined,
        attributionMarkdown: attrMd ?? undefined,
      };
    }

    const startedAt = performance.now();
    const frameDurationMs = 1000 / config.fps;

    // ---- TIER 2A: Pure-TS Animated WebP (with automatic streaming GIF fallback if canvas lacks WebP) ----
    if (backend === "pure-webp") {
      const webpQuality = config.quality === "master" ? 0.92 : config.quality === "publication" ? 0.86 : 0.76;
      const webpFrames: WebpFrameInput[] = [];
      let fallbackToGif = false;

      for (let f = 0; f < totalFrames; f++) {
        throwIfAborted(opts.signal);
        await renderFrame(f);
        const blob = await canvasToBlob(outCanvas, "image/webp", webpQuality);
        throwIfAborted(opts.signal);
        const bytes = new Uint8Array(await blob.arrayBuffer());
        if (f === 0 && !isWebpContainer(bytes)) {
          fallbackToGif = true;
          break;
        }
        webpFrames.push({ webp: bytes, durationMs: frameDurationMs });
        emitProgress("rendering", f + 1, startedAt);
        await nextMacrotask();
      }
      throwIfAborted(opts.signal);

      if (!fallbackToGif) {
        emitProgress("encoding", totalFrames, startedAt);
        const muxed = muxAnimatedWebp(webpFrames, outW, outH, {
          loopCount: plan.seamlessLoop ? 0 : 1,
        });
        throwIfAborted(opts.signal);
        emitProgress("finalizing", totalFrames, startedAt);
        const outBlob = new Blob([muxed as unknown as BlobPart], { type: "image/webp" });
        const saved = await saveFile(outBlob, `${base}.webp`, "webp", null, { attributionMarkdown: attrMd });
        emitProgress("done", totalFrames, startedAt);
        if (saved.kind === "cancelled") {
          return { savedPath: null, byteLen: 0, backend };
        }
        return {
          savedPath: saved.name,
          byteLen: muxed.byteLength,
          backend,
          ...resolveFallbackAttribution(saved, "webp"),
        };
      }
      backend = "pure-gif";
    }

    // ---- TIER 2B: Pure-TS Low-RAM Streaming Animated GIF89a (<= 960px long edge, cumulative cs, respects loop) ----
    if (backend === "pure-gif") {
      const [gifW, gifH] = pureGifDimensions(outW, outH);
      let gifCanvas = outCanvas;
      let gifCtx = outCtx;
      let ownedGifCanvas: HTMLCanvasElement | null = null;
      if (gifW !== outW || gifH !== outH) {
        ownedGifCanvas = document.createElement("canvas");
        ownedGifCanvas.width = gifW;
        ownedGifCanvas.height = gifH;
        gifCanvas = ownedGifCanvas;
        gifCtx = ownedGifCanvas.getContext("2d", { willReadFrequently: true })!;
      }

      try {
        const sampleCount = Math.min(8, totalFrames);
        const paletteSamples: Uint8Array[] = [];
        for (let sIdx = 0; sIdx < sampleCount; sIdx++) {
          throwIfAborted(opts.signal);
          const fIdx = sampleCount === 1 ? 0 : Math.round((sIdx / (sampleCount - 1)) * (totalFrames - 1));
          await renderFrame(fIdx, gifW, gifH, gifCtx);
          const img = gifCtx.getImageData(0, 0, gifW, gifH);
          paletteSamples.push(new Uint8Array(img.data));
        }
        throwIfAborted(opts.signal);

        const palette = buildMedianCutPalette(paletteSamples, gifW, gifH);
        paletteSamples.length = 0;

        const encoder = new StreamingGifEncoder(gifW, gifH, palette, { loop: plan.seamlessLoop });
        for (let f = 0; f < totalFrames; f++) {
          throwIfAborted(opts.signal);
          await renderFrame(f, gifW, gifH, gifCtx);
          throwIfAborted(opts.signal);
          const img = gifCtx.getImageData(0, 0, gifW, gifH);
          const rgba = new Uint8Array(img.data.buffer, img.data.byteOffset, img.data.byteLength);
          encoder.addFrame(rgba, frameDurationMs);
          emitProgress("rendering", f + 1, startedAt);
          await nextMacrotask();
        }
        throwIfAborted(opts.signal);

        emitProgress("encoding", totalFrames, startedAt);
        const gifBytes = encoder.finish();
        throwIfAborted(opts.signal);
        emitProgress("finalizing", totalFrames, startedAt);
        const outBlob = new Blob([gifBytes as unknown as BlobPart], { type: "image/gif" });
        const saved = await saveFile(outBlob, `${base}.gif`, "gif", null, { attributionMarkdown: attrMd });
        emitProgress("done", totalFrames, startedAt);
        if (saved.kind === "cancelled") {
          return { savedPath: null, byteLen: 0, backend };
        }
        return {
          savedPath: saved.name,
          byteLen: gifBytes.byteLength,
          backend,
          ...resolveFallbackAttribution(saved, "gif"),
        };
      } finally {
        if (ownedGifCanvas) {
          ownedGifCanvas.width = 0;
          ownedGifCanvas.height = 0;
        }
        void gifCanvas;
      }
    }

    // ---- TIER 2C: Safari/WKWebView-Safe Browser MediaRecorder (.mp4 / .webm) ----
    if (backend === "mediarecorder" && (config.format === "mp4" || config.format === "webm")) {
      const picked = pickMediaRecorderMime(config.format);
      const canCapture = typeof outCanvas.captureStream === "function";
      if (picked && canCapture) {
        let stream: MediaStream | null = null;
        try {
          // Paint frame 0 BEFORE starting continuous captureStream so Safari/WKWebView has zero blank lead-in!
          throwIfAborted(opts.signal);
          await renderFrame(0);
          throwIfAborted(opts.signal);

          const probeStream = outCanvas.captureStream(0);
          const probeTrack = probeStream.getVideoTracks()[0] as (MediaStreamTrack & { requestFrame?: () => void }) | undefined;
          const hasRequestFrame = typeof probeTrack?.requestFrame === "function";
          let videoTrack = probeTrack;
          if (hasRequestFrame) {
            stream = probeStream;
          } else {
            probeStream.getTracks().forEach((tr) => tr.stop());
            stream = outCanvas.captureStream(config.fps);
            videoTrack = stream.getVideoTracks()[0] as (MediaStreamTrack & { requestFrame?: () => void }) | undefined;
          }

          const videoBitsPerSecond =
            config.quality === "master" ? 12_000_000 : config.quality === "publication" ? 8_000_000 : 4_000_000;
          const recorder = new MediaRecorder(stream, {
            mimeType: picked.mime,
            videoBitsPerSecond,
          });
          const chunks: Blob[] = [];
          recorder.ondataavailable = (ev) => {
            if (ev.data && ev.data.size > 0) chunks.push(ev.data);
          };
          const stopped = new Promise<void>((resolve, reject) => {
            recorder.onstop = () => resolve();
            recorder.onerror = () => reject(new Error("MediaRecorder encoding error"));
          });
          stopped.catch(() => {});

          recorder.start();
          const loopStart = performance.now();
          try {
            // Frame 0 already painted; push frame 0 and continue 1..totalFrames-1
            for (let f = 0; f < totalFrames; f++) {
              throwIfAborted(opts.signal);
              if (f > 0) {
                await renderFrame(f);
                throwIfAborted(opts.signal);
              }
              if (hasRequestFrame) {
                videoTrack?.requestFrame?.();
              }
              emitProgress("rendering", f + 1, startedAt);
              const deadline = loopStart + (f + 1) * frameDurationMs;
              const remaining = deadline - performance.now();
              if (remaining > 1) {
                await sleep(remaining);
              } else {
                await nextMacrotask();
              }
            }
          } finally {
            if (recorder.state !== "inactive") recorder.stop();
          }

          throwIfAborted(opts.signal);
          emitProgress("finalizing", totalFrames, startedAt);
          // Wait for recorder `onstop` BEFORE stopping MediaStream tracks (prevents final-GOP truncation on WebKit!)
          await raceWithAbortAndTimeout(stopped, opts.signal, 5000);
          throwIfAborted(opts.signal);

          const outBlob = new Blob(chunks, { type: picked.mime });
          if (outBlob.size > 0) {
            const saved = await saveFile(outBlob, `${base}.${picked.ext}`, picked.ext, null, { attributionMarkdown: attrMd });
            emitProgress("done", totalFrames, startedAt);
            if (saved.kind === "cancelled") {
              return { savedPath: null, byteLen: 0, backend };
            }
            return {
              savedPath: saved.name,
              byteLen: outBlob.size,
              backend,
              ...resolveFallbackAttribution(saved, picked.ext),
            };
          }
        } catch (mrErr) {
          if (opts.signal?.aborted) throw mrErr;
          // Non-abort MediaRecorder setup/runtime error falls through cleanly to PNG ZIP
        } finally {
          stream?.getTracks().forEach((tr) => tr.stop());
        }
      }
      backend = "png-zip";
    }

    // ---- TIER 3 / Explicit PNG Sequence ZIP (Universal Escape Hatch) ----
    const entries: ZipEntryInput[] = [];
    for (let f = 0; f < totalFrames; f++) {
      throwIfAborted(opts.signal);
      await renderFrame(f);
      const blob = await canvasToBlob(outCanvas, "image/png");
      throwIfAborted(opts.signal);
      const bytes = new Uint8Array(await blob.arrayBuffer());
      entries.push({
        name: `frames/frame_${String(f).padStart(4, "0")}.png`,
        data: bytes,
      });
      emitProgress("rendering", f + 1, startedAt);
      await nextMacrotask();
    }
    throwIfAborted(opts.signal);

    entries.push({
      name: "encode_mp4.sh",
      data: buildEncodeScript(base, config.fps, config.quality),
    });
    if (attrMd) {
      entries.push({ name: "ATTRIBUTION.md", data: attrMd });
    }

    emitProgress("encoding", totalFrames, startedAt);
    const zipBytes = buildZipStore(entries);
    throwIfAborted(opts.signal);
    emitProgress("finalizing", totalFrames, startedAt);
    const outBlob = new Blob([zipBytes as unknown as BlobPart], { type: "application/zip" });
    const saved = await saveFile(outBlob, `${base}.frames.zip`, "zip");
    emitProgress("done", totalFrames, startedAt);
    if (saved.kind === "cancelled") {
      return { savedPath: null, byteLen: 0, backend: "png-zip" };
    }
    return {
      savedPath: saved.name,
      byteLen: zipBytes.byteLength,
      backend: "png-zip",
      attributionFile: attrMd ? "ATTRIBUTION.md" : undefined,
      attributionMarkdown: attrMd ?? undefined,
    };
  } catch (err) {
    if (desktopSessionId) {
      await cancelMotionExport(desktopSessionId);
      desktopSessionId = null;
    }
    throw err;
  } finally {
    if (desktopAbortListener && opts.signal) {
      opts.signal.removeEventListener("abort", desktopAbortListener);
      desktopAbortListener = null;
    }
    exportRenderer.dispose();
    hiCanvas.width = 0;
    hiCanvas.height = 0;
    outCanvas.width = 0;
    outCanvas.height = 0;
  }
}
