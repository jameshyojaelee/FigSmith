// Platform adapter: shell detection, Tauri v2 IPC wiring (R-06, R-09, R-10, R-18),
// OpenScienceInfra-iOS mobile plugin routing (`plugin:figsmith|*` + `plugin:osi-platform|*`),
// and local browser file I/O (R-12 honest Browser Draft state).
import type {
  CopilotMotionBrief,
  MotionExportCapabilities,
  MotionExportFinishResult,
  MotionExportSession,
  MotionExportStartRequest,
} from "../motion/types";
import {
  base64ToBytes,
  bytesToBase64,
  getOsiHost,
  isOsiMobileHost,
  osiPlatform,
} from "./osiHost";

export type {
  CopilotMotionBrief,
  MotionExportCapabilities,
  MotionExportFinishResult,
  MotionExportSession,
  MotionExportStartRequest,
};

export type PrivacyTier = "open_local_default" | "metrics_only_redaction" | "airgapped_local_only";

export type PrivacyPolicyStatus = {
  tier: PrivacyTier;
  minFloor: PrivacyTier;
  persisted: boolean;
};

export type ShadowProposalBranch = {
  proposalId: string;
  documentId: string;
  baseRev: number;
  baseDocJson: string;
  createdAt: string;
};

export type DesktopRuntimeInfo = {
  app: string;
  identifier: string;
  version: string;
  pid: number;
  host: string;
  port: number;
  wsUrl: string;
  mcpHttpUrl: string;
  runtimeFile: string;
  protocolScheme: string;
  biosuitePorts: {
    figsmith: number;
    pstash: number;
    flowcyto: number;
    sigcurve: number;
    pixelogy: number;
  };
  ownedRuntimeFile: boolean;
};

export type VerifiedBioSuitePeer = {
  app: string;
  port: number;
  pid: number;
  wsUrl: string;
  protocols: string[];
};

export type CopilotProviderId = "claude" | "codex" | "gemini" | "ollama" | "mlx_local";
export type CopilotEffort = "low" | "medium" | "high" | "xhigh" | "max";
export type CopilotAuthStatus =
  | "signed_in"
  | "signed_out"
  | "local_running"
  | "local_stopped"
  | "not_installed"
  | "unknown";

export type CopilotProviderInfo = {
  provider: CopilotProviderId;
  displayName: string;
  localOnly: boolean;
  available: boolean;
  binaryPath: string | null;
  allowedUnderPrivacy: boolean;
  blockedReason: string | null;
  detectedModels?: string[];
  authStatus?: CopilotAuthStatus;
  authLabel?: string | null;
  canSignIn?: boolean;
};

export type CopilotAuthEvent = {
  provider: CopilotProviderId;
  status: "starting" | "browser_opened" | "signed_in" | "failed" | "cancelled";
  message: string;
  authUrl?: string | null;
};

export type CopilotSignInResult = {
  provider: CopilotProviderId;
  signedIn: boolean;
  authStatus: CopilotAuthStatus;
  authLabel?: string | null;
  message: string;
  authUrl?: string | null;
};

export type CopilotProvidersReport = {
  privacyTier: PrivacyTier;
  mcpHttpUrl: string;
  skillAvailable: boolean;
  providers: CopilotProviderInfo[];
};

export type McpDocSyncEvent = {
  documentId: string;
  rev: number;
  tool: string;
  created: boolean;
  docJson: string;
};

export type McpToolActivityEvent = {
  tool: string;
  ok: boolean;
  documentId: string | null;
  rev: number | null;
};

export type CopilotStreamEvent = {
  requestId: string;
  kind:
    | "status"
    | "thinking_delta"
    | "tool_start"
    | "tool_done"
    | "delta"
    | "done"
    | "cancelled"
    | "error";
  phase?: string | null;
  tool?: string | null;
  text?: string | null;
  ok?: boolean | null;
};

export type CopilotPromptRequest = {
  provider: CopilotProviderId | string;
  prompt: string;
  model?: string | null;
  effort?: CopilotEffort | null;
  privacyTier?: PrivacyTier | null;
  hasImageAttachment?: boolean;
  timeoutMs?: number | null;
  activeDocJson?: string | null;
  activeDocRev?: number | null;
  dryRun?: boolean;
  mode?: "build" | "animate";
  motionBrief?: CopilotMotionBrief | null;
};

export type CopilotPromptResponse = {
  provider: CopilotProviderId;
  binaryPath: string | null;
  args: string[];
  privacyTier: PrivacyTier;
  executed: boolean;
  exitCode: number | null;
  timedOut: boolean;
  cancelled?: boolean;
  thinking?: string;
  stdout: string;
  stderr: string;
  modifiedDocs?: McpDocSyncEvent[];
};

export type UpdateCheckStatus = "up_to_date" | "update_available" | "blocked_airgap" | "no_release_yet" | "error";

export type AppUpdateInfo = {
  status: UpdateCheckStatus;
  currentVersion: string;
  latestVersion: string | null;
  releaseNotes: string | null;
  pubDate: string | null;
  error: string | null;
  endpoint: string;
  signedVerification: boolean;
};

export type UpdateProgressPayload = {
  phase: "started" | "progress" | "finished";
  downloadedBytes: number;
  totalBytes: number | null;
};

export type ClipboardCopyMode = "standard" | "editable_svg" | "png300_dpi";

export type ClipboardSelectionPayload = {
  selectionJson: string;
  svgBytes?: number[] | null;
  pdfBytes?: number[] | null;
  pngBytes?: number[] | null;
};

type TauriInvokeOptions = { headers?: Record<string, string> };
type TauriInternals = { invoke: (cmd: string, args?: unknown, options?: TauriInvokeOptions) => Promise<unknown> };
type TauriEventGlobal = {
  event?: {
    listen?: <T = unknown>(
      event: string,
      handler: (event: { payload: T }) => void,
    ) => Promise<() => void>;
  };
};
type W = Window & {
  __TAURI_INTERNALS__?: TauriInternals;
  __TAURI__?: TauriEventGlobal;
  showSaveFilePicker?: (opts: unknown) => Promise<FileSystemFileHandleLike>;
  showOpenFilePicker?: (opts: unknown) => Promise<FileSystemFileHandleLike[]>;
};
export type FileSystemFileHandleLike = {
  name: string;
  getFile(): Promise<File>;
  createWritable(): Promise<{ write(data: Blob | string): Promise<void>; close(): Promise<void> }>;
};

const w = (typeof window !== "undefined" ? window : undefined) as W | undefined;

export const env = {
  isTauri: !!w?.__TAURI_INTERNALS__,
  get isOsiMobile(): boolean {
    return isOsiMobileHost();
  },
  isMac: typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent),
  canSaveInPlace: !!w?.showSaveFilePicker,
  canOpenPicker: !!w?.showOpenFilePicker,
  userAgent: typeof navigator !== "undefined" ? navigator.userAgent : "",
};
export const macTauri = env.isTauri && env.isMac && !isOsiMobileHost();
export const modKey = env.isMac ? "⌘" : "Ctrl+";

function tauriInvoke<T>(cmd: string, args?: Record<string, unknown>): Promise<T> {
  if (!w?.__TAURI_INTERNALS__) return Promise.reject(new Error("Not running inside Tauri Desktop"));
  const qualified =
    isOsiMobileHost() && !cmd.startsWith("plugin:") ? `plugin:figsmith|${cmd}` : cmd;
  return w.__TAURI_INTERNALS__.invoke(qualified, args) as Promise<T>;
}

/** Flush Rust `figasset://` binary tile cache (hooked to `osi:memory-warning` on iOS/iPadOS). */
export async function flushNativeAssetCache(prefix?: string): Promise<void> {
  if (!isOsiMobileHost() || !w?.__TAURI_INTERNALS__) return;
  try {
    await tauriInvoke("flush_asset_cache", { prefix: prefix ?? null });
  } catch {
    // non-fatal
  }
}

/** Probe for real Tauri v2 desktop IPC commands (`apps/desktop/src-tauri/src/lib.rs`). */
let nativeProbe: Promise<boolean> | null = null;
export function hasNativeCommands(): Promise<boolean> {
  if (!env.isTauri) return Promise.resolve(false);
  nativeProbe ??= tauriInvoke("get_platform_capabilities").then(
    () => true,
    () => false,
  );
  return nativeProbe;
}

export async function getDesktopRuntimeInfo(): Promise<DesktopRuntimeInfo | null> {
  if (isOsiMobileHost()) return null;
  if (!(await hasNativeCommands())) return null;
  try {
    return await tauriInvoke<DesktopRuntimeInfo>("get_desktop_runtime_info");
  } catch {
    return null;
  }
}

export async function getNativePrivacyTier(): Promise<PrivacyTier | null> {
  if (!(await hasNativeCommands())) return null;
  try {
    return await tauriInvoke<PrivacyTier>("get_privacy_tier");
  } catch {
    return null;
  }
}

export async function getNativePrivacyPolicyStatus(): Promise<PrivacyPolicyStatus | null> {
  if (!(await hasNativeCommands())) return null;
  try {
    return await tauriInvoke<PrivacyPolicyStatus>("get_privacy_policy_status");
  } catch {
    return null;
  }
}

export async function setNativePrivacyTier(tier: PrivacyTier): Promise<PrivacyTier | null> {
  if (!(await hasNativeCommands())) return null;
  return await tauriInvoke<PrivacyTier>("set_privacy_tier", { tier });
}

export async function beginShadowProposal(documentId: string): Promise<ShadowProposalBranch | null> {
  if (isOsiMobileHost()) return null;
  if (!(await hasNativeCommands())) return null;
  try {
    return await tauriInvoke<ShadowProposalBranch>("begin_shadow_proposal", { documentId });
  } catch {
    return null;
  }
}

export async function acceptShadowProposal(proposalId: string): Promise<boolean> {
  if (isOsiMobileHost()) return false;
  if (!(await hasNativeCommands())) return false;
  try {
    return await tauriInvoke<boolean>("accept_shadow_proposal", { proposalId });
  } catch {
    return false;
  }
}

export async function discardShadowProposal(
  proposalId: string,
  expectedRev?: number | null,
): Promise<McpDocSyncEvent | null> {
  if (isOsiMobileHost()) return null;
  if (!(await hasNativeCommands())) return null;
  try {
    return await tauriInvoke<McpDocSyncEvent | null>("discard_shadow_proposal", {
      proposalId,
      expectedRev: expectedRev ?? null,
    });
  } catch {
    return null;
  }
}

export async function updateNativeDocumentSensitivity(sensitivity: {
  hasRasterNode: boolean;
  hasLinkedPanelNode: boolean;
  hasUnknownMedia: boolean;
  hasUserTextOrBoundValues: boolean;
}): Promise<void> {
  if (!(await hasNativeCommands())) return;
  try {
    await tauriInvoke("update_document_sensitivity", { sensitivity });
  } catch {
    // non-fatal
  }
}

export async function discoverNativeBioSuitePeers(): Promise<VerifiedBioSuitePeer[]> {
  if (isOsiMobileHost()) return [];
  if (!(await hasNativeCommands())) return [];
  try {
    return await tauriInvoke<VerifiedBioSuitePeer[]>("discover_biosuite_peers");
  } catch {
    return [];
  }
}

export type ExternalVectorAppId = "illustrator" | "inkscape" | "affinity";

export type DetectedVectorApp = {
  id: ExternalVectorAppId;
  displayName: string;
  version?: string | null;
  bundlePath?: string | null;
  installed: boolean;
};

export type ExternalHandoffResult = {
  appId: string;
  displayName: string;
  svgPath: string;
  byteLen: number;
  launched: boolean;
};

export const DEFAULT_SYSTEM_FONTS: readonly string[] = [
  "Arimo",
  "STIX Two Math",
  "Helvetica",
  "Arial",
  "Georgia",
  "Times New Roman",
  "JetBrains Mono",
  "Courier New",
];

const FONT_FAMILY_RE = /^[A-Za-z0-9 _.\-+]{1,64}$/;

export async function listSystemFonts(): Promise<string[]> {
  if (!isOsiMobileHost() && (await hasNativeCommands())) {
    try {
      const raw = await tauriInvoke<string[]>("list_system_fonts");
      if (Array.isArray(raw) && raw.length > 0) {
        const clean = raw.filter((f) => typeof f === "string" && FONT_FAMILY_RE.test(f) && f.trim().length > 0);
        if (clean.length > 0) return clean;
      }
    } catch {
      // Fall through to clean browser defaults
    }
  }
  return [...DEFAULT_SYSTEM_FONTS];
}

export async function detectExternalVectorApps(): Promise<DetectedVectorApp[]> {
  if (isOsiMobileHost()) return [];
  if (!(await hasNativeCommands())) return [];
  try {
    return await tauriInvoke<DetectedVectorApp[]>("detect_external_vector_apps");
  } catch {
    return [];
  }
}

export async function handoffSvgToExternalApp(
  appId: ExternalVectorAppId,
  svgContent: string,
  fileStem: string,
): Promise<ExternalHandoffResult | null> {
  if (isOsiMobileHost()) return null;
  if (!(await hasNativeCommands())) return null;
  return await tauriInvoke<ExternalHandoffResult>("interop_handoff_svg_to_external_app", {
    appId,
    svgContent,
    fileStem,
  });
}

function parseSvgMmDimensions(svgText: string): { widthMm: number; heightMm: number } {
  const wm = svgText.match(/\bwidth="([0-9.]+)mm"/i);
  const hm = svgText.match(/\bheight="([0-9.]+)mm"/i);
  if (wm && hm) {
    const wMm = Number(wm[1]);
    const hMm = Number(hm[1]);
    if (Number.isFinite(wMm) && Number.isFinite(hMm) && wMm > 0 && hMm > 0) {
      return { widthMm: wMm, heightMm: hMm };
    }
  }
  const vb = svgText.match(/\bviewBox="[^"]*?\s+([0-9.]+)\s+([0-9.]+)"/i);
  if (vb) {
    const wMm = Number(vb[1]);
    const hMm = Number(vb[2]);
    if (Number.isFinite(wMm) && Number.isFinite(hMm) && wMm > 0 && hMm > 0) {
      return { widthMm: wMm, heightMm: hMm };
    }
  }
  return { widthMm: 89, heightMm: 60 };
}

export async function copyNativeClipboard(
  mode: "standard" | "editable_svg" | "png_300dpi",
  payload: ClipboardSelectionPayload,
): Promise<boolean> {
  if (isOsiMobileHost()) {
    try {
      const svgString = payload.svgBytes
        ? new TextDecoder().decode(new Uint8Array(payload.svgBytes))
        : "";
      let pdfBase64 = payload.pdfBytes ? bytesToBase64(new Uint8Array(payload.pdfBytes)) : undefined;
      let pngBase64 = payload.pngBytes ? bytesToBase64(new Uint8Array(payload.pngBytes)) : undefined;
      let finalSvg = svgString || undefined;
      let selectionJson = payload.selectionJson;

      if (svgString && (!pdfBase64 || !pngBase64)) {
        const { widthMm, heightMm } = parseSvgMmDimensions(svgString);
        const rendered = await tauriInvoke<{
          pdfBase64: string;
          svgString: string;
          pngBase64: string;
          selectionJson: string;
        }>("render_clipboard_payload", {
          request: {
            svgString,
            widthMm,
            heightMm,
            dpi: 300,
            selectionJson: payload.selectionJson,
          },
        });
        pdfBase64 = rendered.pdfBase64;
        pngBase64 = rendered.pngBase64;
        finalSvg = rendered.svgString;
        selectionJson = rendered.selectionJson || selectionJson;
      }

      const customDataBase64 = selectionJson
        ? bytesToBase64(new TextEncoder().encode(selectionJson))
        : undefined;

      await osiPlatform.writeClipboardMultiUti({
        pdfBase64: mode === "png_300dpi" ? undefined : pdfBase64,
        svgString: mode === "png_300dpi" ? undefined : finalSvg,
        pngBase64,
        customUti: "org.figsmith.selection",
        customDataBase64,
      });
      void osiPlatform.triggerHaptic("success");
      return true;
    } catch {
      return false;
    }
  }
  if (!(await hasNativeCommands())) return false;
  try {
    if (mode === "editable_svg") {
      await tauriInvoke("copy_as_editable_svg", { payload });
    } else if (mode === "png_300dpi") {
      await tauriInvoke("copy_as_png_300dpi", { payload });
    } else {
      await tauriInvoke("copy_selection_to_clipboard", { mode: "standard", payload });
    }
    return true;
  } catch {
    return false;
  }
}

export async function detectCopilotProviders(): Promise<CopilotProvidersReport | null> {
  if (isOsiMobileHost()) return null;
  if (!(await hasNativeCommands())) return null;
  try {
    return await tauriInvoke<CopilotProvidersReport>("copilot_detect_providers");
  } catch {
    return null;
  }
}

export async function syncNativeActiveDocument(docJson: string, rev: number): Promise<void> {
  if (isOsiMobileHost()) return;
  if (!(await hasNativeCommands())) return;
  try {
    await tauriInvoke("sync_active_document", { docJson, rev });
  } catch {
    // non-fatal
  }
}

export async function runCopilotPrompt(
  request: CopilotPromptRequest,
  requestId?: string,
): Promise<CopilotPromptResponse> {
  return await tauriInvoke<CopilotPromptResponse>("copilot_run_prompt", {
    request,
    ...(requestId ? { requestId } : {}),
  });
}

export async function cancelCopilotPrompt(requestId: string): Promise<boolean> {
  if (isOsiMobileHost()) return false;
  if (!(await hasNativeCommands())) return false;
  try {
    return await tauriInvoke<boolean>("copilot_cancel_prompt", { requestId });
  } catch {
    return false;
  }
}

export async function signInCopilotProvider(
  provider: CopilotProviderId,
): Promise<CopilotSignInResult | null> {
  if (isOsiMobileHost()) return null;
  if (!(await hasNativeCommands())) return null;
  return await tauriInvoke<CopilotSignInResult>("copilot_sign_in", { provider });
}

export async function cancelCopilotSignIn(provider: CopilotProviderId): Promise<boolean> {
  if (isOsiMobileHost()) return false;
  if (!(await hasNativeCommands())) return false;
  try {
    return await tauriInvoke<boolean>("copilot_cancel_sign_in", { provider });
  } catch {
    return false;
  }
}

// ---- Native Desktop Motion Video Export IPC (Tauri v2 raw binary frame streaming) ----

const EMPTY_MOTION_EXPORT_CAPS: MotionExportCapabilities = {
  ffmpegAvailable: false,
  ffmpegPath: null,
  ffmpegVersion: null,
  encoders: { h264: false, webp: false, gif: false, webm: false },
};

const osiMotionSessions = new Map<
  string,
  { format: MotionExportStartRequest["format"]; totalFrames: number; startedAt: number }
>();

export async function probeMotionExport(): Promise<MotionExportCapabilities> {
  if (isOsiMobileHost()) {
    try {
      const caps = await osiPlatform.videoExportProbe();
      return {
        ffmpegAvailable: caps.available,
        ffmpegPath: caps.available ? "AVAssetWriter (Hardware)" : null,
        ffmpegVersion: caps.backend,
        encoders: {
          h264: Boolean(caps.encoders.h264 || caps.encoders.hevc),
          webp: Boolean(caps.encoders.webp),
          gif: Boolean(caps.encoders.gif),
          webm: false,
        },
      };
    } catch {
      return { ...EMPTY_MOTION_EXPORT_CAPS, encoders: { ...EMPTY_MOTION_EXPORT_CAPS.encoders } };
    }
  }
  if (!(await hasNativeCommands())) {
    return { ...EMPTY_MOTION_EXPORT_CAPS, encoders: { ...EMPTY_MOTION_EXPORT_CAPS.encoders } };
  }
  try {
    return await tauriInvoke<MotionExportCapabilities>("motion_export_probe");
  } catch {
    return { ...EMPTY_MOTION_EXPORT_CAPS, encoders: { ...EMPTY_MOTION_EXPORT_CAPS.encoders } };
  }
}

export async function startMotionExport(
  req: MotionExportStartRequest,
): Promise<MotionExportSession | null> {
  if (isOsiMobileHost()) {
    const mobileFmt: "mp4" | "hevc" | "gif" | "webp" =
      req.format === "gif" ? "gif" : req.format === "webp" ? "webp" : "mp4";
    const res = await osiPlatform.videoExportStart({
      width: req.width,
      height: req.height,
      fps: req.fps,
      format: mobileFmt,
      suggestedName: req.suggestedName,
      totalFrames: req.totalFrames,
    });
    osiMotionSessions.set(res.sessionId, {
      format: req.format,
      totalFrames: req.totalFrames,
      startedAt: performance.now(),
    });
    return {
      sessionId: res.sessionId,
      targetPath: `${getOsiHost()?.vaultRoot ?? ""}/${req.suggestedName}`,
    };
  }
  if (!(await hasNativeCommands())) {
    throw new Error("Native Desktop video export requires Tauri Desktop");
  }
  return await tauriInvoke<MotionExportSession | null>("motion_export_start", { ...req });
}

export async function pushMotionExportFrame(
  sessionId: string,
  frameIndex: number,
  rgba: Uint8Array,
): Promise<void> {
  if (isOsiMobileHost()) {
    await osiPlatform.videoExportPushFrame(sessionId, frameIndex, bytesToBase64(rgba));
    return;
  }
  if (!w?.__TAURI_INTERNALS__) {
    throw new Error("Not running inside Tauri Desktop");
  }
  const payload =
    rgba.byteOffset === 0 && rgba.byteLength === rgba.buffer.byteLength
      ? rgba
      : new Uint8Array(rgba);
  await w.__TAURI_INTERNALS__.invoke("motion_export_push_frame", payload, {
    headers: {
      "x-session-id": sessionId,
      "x-frame-index": String(frameIndex),
    },
  });
}

export async function finishMotionExport(
  sessionId: string,
  attributionMarkdown?: string | null,
): Promise<MotionExportFinishResult> {
  if (isOsiMobileHost()) {
    const meta = osiMotionSessions.get(sessionId);
    osiMotionSessions.delete(sessionId);
    const res = await osiPlatform.videoExportFinish(sessionId);
    const elapsedMs = meta ? Math.round(performance.now() - meta.startedAt) : Math.round(res.durationSec * 1000);
    // Present the iOS Share Sheet so the exported MP4/GIF/WebP can be saved to Photos/Files or AirDropped.
    try {
      const read = await osiPlatform.vaultReadBytes(res.path);
      const fileName = res.path.split(/[\\/]/).pop() || `figsmith-motion.${meta?.format ?? "mp4"}`;
      const mime =
        meta?.format === "gif"
          ? "image/gif"
          : meta?.format === "webp"
            ? "image/webp"
            : "video/mp4";
      await osiPlatform.saveOrShareFile(fileName, read.bytesBase64, mime);
    } catch {
      // File remains persisted in OSI Vault at `res.path`
    }
    void osiPlatform.triggerHaptic("success");
    return {
      path: res.path,
      byteLen: res.sizeBytes,
      durationMs: elapsedMs,
      attributionPath: null,
    };
  }
  return await tauriInvoke<MotionExportFinishResult>("motion_export_finish", {
    sessionId,
    attributionMarkdown: attributionMarkdown ?? null,
  });
}

export async function cancelMotionExport(sessionId: string): Promise<void> {
  if (isOsiMobileHost()) {
    osiMotionSessions.delete(sessionId);
    try {
      await osiPlatform.videoExportCancel(sessionId);
    } catch {
      // non-fatal cleanup
    }
    return;
  }
  if (!(await hasNativeCommands())) return;
  try {
    await tauriInvoke<void>("motion_export_cancel", { sessionId });
  } catch {
    // non-fatal cleanup
  }
}

export async function checkForAppUpdate(): Promise<AppUpdateInfo | null> {
  if (isOsiMobileHost()) return null;
  if (!(await hasNativeCommands())) return null;
  return await tauriInvoke<AppUpdateInfo>("check_for_app_update");
}

export async function installAppUpdate(): Promise<void> {
  if (isOsiMobileHost()) return;
  await tauriInvoke<void>("install_app_update");
}

export function listenTauriEvent<T = unknown>(
  eventName: string,
  handler: (payload: T) => void,
): () => void {
  const listen = w?.__TAURI__?.event?.listen;
  if (!listen) return () => {};
  let disposed = false;
  let unlisten: (() => void) | null = null;
  void listen<T>(eventName, (ev) => {
    if (!disposed) handler(ev.payload);
  }).then((fn) => {
    if (disposed) fn();
    else unlisten = fn;
  });
  return () => {
    disposed = true;
    unlisten?.();
  };
}

export type SaveOutcome =
  | { kind: "disk"; name: string; handle: FileSystemFileHandleLike | null; attributionPath?: string | null }
  | { kind: "download"; name: string }
  | { kind: "cancelled" };

const TYPES: Record<string, { description: string; accept: Record<string, string[]> }> = {
  figsmith: { description: "FigSmith scene", accept: { "application/vnd.figsmith.scene+json": [".figsmith"] } },
  figsmithz: { description: "FigSmith portable bundle", accept: { "application/zip": [".figsmithz"] } },
  svg: { description: "SVG figure", accept: { "image/svg+xml": [".svg"] } },
  eps: { description: "EPS vector figure", accept: { "application/postscript": [".eps"] } },
  pptx: { description: "PowerPoint slide deck", accept: { "application/vnd.openxmlformats-officedocument.presentationml.presentation": [".pptx"] } },
  png: { description: "PNG figure", accept: { "image/png": [".png"] } },
  jpeg: { description: "High-DPI JPEG figure", accept: { "image/jpeg": [".jpg", ".jpeg"] } },
  pdf: { description: "Vector PDF figure", accept: { "application/pdf": [".pdf"] } },
  tiff: { description: "PLOS-PACE LZW TIFF figure", accept: { "image/tiff": [".tif", ".tiff"] } },
  mp4: { description: "MP4 video", accept: { "video/mp4": [".mp4"] } },
  webp: { description: "Animated WebP", accept: { "image/webp": [".webp"] } },
  gif: { description: "Animated GIF", accept: { "image/gif": [".gif"] } },
  webm: { description: "WebM video", accept: { "video/webm": [".webm"] } },
  zip: { description: "PNG frame sequence archive", accept: { "application/zip": [".zip"] } },
};

const MIME_BY_KIND: Record<string, string> = {
  figsmith: "application/vnd.figsmith.scene+json",
  figsmithz: "application/zip",
  svg: "image/svg+xml",
  eps: "application/postscript",
  pptx: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  png: "image/png",
  jpeg: "image/jpeg",
  pdf: "application/pdf",
  tiff: "image/tiff",
  mp4: "video/mp4",
  webp: "image/webp",
  gif: "image/gif",
  webm: "video/webm",
  zip: "application/zip",
};

export async function saveFile(
  blob: Blob,
  suggestedName: string,
  kind: keyof typeof TYPES,
  handle?: FileSystemFileHandleLike | null,
  opts?: { attributionMarkdown?: string | null },
): Promise<SaveOutcome> {
  if (isOsiMobileHost()) {
    const bytes = new Uint8Array(await blob.arrayBuffer());
    const mimeType = MIME_BY_KIND[String(kind)] ?? (blob.type || "application/octet-stream");
    const res = await osiPlatform.saveOrShareFile(suggestedName, bytesToBase64(bytes), mimeType);
    if (!res || (!res.shared && !res.path)) return { kind: "cancelled" };
    void osiPlatform.triggerHaptic("success");
    const name = res.path ? res.path.split(/[\\/]/).pop() || suggestedName : suggestedName;
    return { kind: "disk", name, handle: null, attributionPath: null };
  }
  if (await hasNativeCommands()) {
    const bytes = new Uint8Array(await blob.arrayBuffer());
    const res = await tauriInvoke<{ path: string; byteLen: number; attributionPath?: string | null } | null>("save_export_file", {
      suggestedName,
      bytesBase64: bytesToBase64(bytes),
      attributionMarkdown: opts?.attributionMarkdown ?? null,
    });
    if (!res) return { kind: "cancelled" };
    const name = res.path.split(/[\\/]/).pop() || suggestedName;
    return { kind: "disk", name, handle: null, attributionPath: res.attributionPath ?? null };
  }
  if (w?.showSaveFilePicker) {
    try {
      const h = handle ?? (await w.showSaveFilePicker({ suggestedName, types: [TYPES[kind]] }));
      const ws = await h.createWritable();
      await ws.write(blob);
      await ws.close();
      return { kind: "disk", name: h.name, handle: h };
    } catch (e) {
      if ((e as DOMException)?.name === "AbortError") return { kind: "cancelled" };
    }
  }
  downloadBlob(blob, suggestedName);
  return { kind: "download", name: suggestedName };
}

export function downloadBlob(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export async function openFile(accept: string): Promise<{ file: File; handle: FileSystemFileHandleLike | null } | null> {
  if (isOsiMobileHost()) {
    try {
      const exts = accept
        .split(",")
        .map((s) => s.trim())
        .filter((s) => s.startsWith("."))
        .map((s) => s.slice(1).toLowerCase());
      const picked = await osiPlatform.pickFiles(
        exts.length > 0 ? exts : ["figsmith", "figsmithz", "svg", "png", "tiff", "pdf", "csv", "json"],
        false,
      );
      const first = picked?.[0];
      if (!first) return null;
      const read = await osiPlatform.vaultReadBytes(first.path);
      const rawBytes = base64ToBytes(read.bytesBase64);
      const ext = first.extension.toLowerCase().replace(/^\./, "");
      const mime = MIME_BY_KIND[ext] ?? "application/octet-stream";
      const file = new File([rawBytes.slice().buffer], first.name, { type: mime });
      return { file, handle: null };
    } catch {
      return null;
    }
  }
  if (w?.showOpenFilePicker && accept.includes(".figsmith")) {
    try {
      const [h] = await w.showOpenFilePicker({
        types: [
          {
            description: "FigSmith scene or portable bundle",
            accept: { "application/json": [".figsmith"], "application/zip": [".figsmithz"] },
          },
        ],
      });
      return { file: await h.getFile(), handle: h };
    } catch {
      return null;
    }
  }
  return new Promise((resolve) => {
    const input = document.createElement("input");
    input.type = "file";
    input.accept = accept;
    input.onchange = () => resolve(input.files?.[0] ? { file: input.files[0], handle: null } : null);
    input.click();
  });
}

export async function sha256Hex(bytes: ArrayBuffer | Uint8Array): Promise<string> {
  const buf = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const d = await crypto.subtle.digest("SHA-256", buf as unknown as ArrayBuffer);
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function copyText(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}
