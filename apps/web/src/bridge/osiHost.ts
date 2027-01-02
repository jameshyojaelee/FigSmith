/**
 * Typed client for the Open Science Infra iOS/iPadOS Host Context (`window.__OSI_HOST__`)
 * and the shared `plugin:osi-platform|*` native Swift/Rust bridge.
 *
 * Conforms strictly to `OpenScienceInfra-iOS/STUDIO_CONTRACT.md` (v1) and wires the
 * loopback-only `osi-live-v2` (`Pixelogy <-> FigSmith`) recipe-linked panel protocol.
 */

import {
  OSI_LIVE_V2_PORTS,
  OSI_LIVE_V2_PROTOCOL,
  FigSmithPanelLinkRegistry,
  OsiReplayGuard,
  assertOsiAirGappedTransportAllowed,
  signOsiEnvelope,
  verifyOsiEnvelope,
  type FigSmithLinkedPanelV2,
  type FigSmithOsiLivePayloadV2,
  type FigSmithPanelRefreshEventV2,
  type OsiLiveAppId,
  type OsiSignedEnvelopeV2,
} from "./osiLiveV2";
import type { Privacy } from "../scene/types";

export * from "./osiLiveV2";

export interface SafeAreaInsets {
  top: number;
  right: number;
  bottom: number;
  left: number;
}

export interface OsiHostContext {
  readonly schemaVersion: 1;
  readonly hostVersion: string;
  readonly platform: "ios" | "ipados";
  readonly studioSlug: string;
  readonly vaultRoot: string;
  readonly safeAreaInsets: SafeAreaInsets;
  readonly applePencilConnected: boolean;
  readonly pendingOpenFile?: string | null;
  readonly pendingHandoffId?: string | null;
  readonly returnToHub: () => void;
  readonly openStudio: (
    slug: string,
    options?: { handoffId?: string; filePath?: string },
  ) => Promise<void>;
}

export interface OsiSystemInfo {
  deviceClass: "iphone" | "ipad" | "desktop";
  osVersion: string;
  memoryTierMb: number;
  safeAreaInsets: SafeAreaInsets;
  vaultRoot: string;
  strictOffline: boolean;
  applePencilSupported: boolean;
}

export interface PickedFile {
  path: string;
  name: string;
  extension: string;
  sizeBytes: number;
}

export interface MultiUtiClipboardPayload {
  pdfBase64?: string;
  svgString?: string;
  pngBase64?: string;
  plainText?: string;
  customUti?: string;
  customDataBase64?: string;
}

export interface VideoExportCapabilities {
  available: boolean;
  backend: "avassetwriter" | "unavailable";
  encoders: {
    h264: boolean;
    hevc: boolean;
    gif: boolean;
    webp: boolean;
  };
}

export interface VideoExportStartRequest {
  width: number;
  height: number;
  fps: number;
  format: "mp4" | "hevc" | "gif" | "webp";
  suggestedName: string;
  totalFrames?: number;
}

export interface HandoffPayload {
  handoffId: string;
  fromStudio: string;
  toStudio: string;
  mimeType: string;
  label: string;
  fileName: string;
  filePath: string;
  createdAtIso: string;
  metadata?: Record<string, unknown>;
}

export type HapticStyle = "light" | "medium" | "heavy" | "selection" | "success" | "warning";

type RawInvoke = <T = unknown>(
  cmd: string,
  args?: unknown,
  options?: { headers?: Record<string, string> },
) => Promise<T>;
type RawListen = <T = unknown>(
  event: string,
  handler: (ev: { payload: T }) => void,
) => Promise<() => void>;

type HostWindow = Window & {
  __OSI_HOST__?: OsiHostContext;
  __TAURI__?: { core?: { invoke?: RawInvoke }; event?: { listen?: RawListen } };
  __TAURI_INTERNALS__?: { invoke?: RawInvoke };
};

function hostWindow(): HostWindow | undefined {
  return typeof window !== "undefined" ? (window as HostWindow) : undefined;
}

export function getOsiHost(): OsiHostContext | null {
  return hostWindow()?.__OSI_HOST__ ?? null;
}

export function isOsiMobileHost(): boolean {
  return getOsiHost() !== null;
}

function getRawInvoke(): RawInvoke | null {
  const hw = hostWindow();
  if (!hw) return null;
  return hw.__TAURI__?.core?.invoke ?? hw.__TAURI_INTERNALS__?.invoke ?? null;
}

export async function invokeOsiPlatform<T = unknown>(
  cmd: string,
  args?: Record<string, unknown>,
): Promise<T> {
  const raw = getRawInvoke();
  if (!raw) {
    throw new Error(`OSI platform IPC unavailable for ${cmd}`);
  }
  return raw<T>(`plugin:osi-platform|${cmd}`, args);
}

export function bytesToBase64(bytes: Uint8Array): string {
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return btoa(s);
}

export function base64ToBytes(b64: string): Uint8Array {
  const bin = atob(b64.trim());
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) {
    out[i] = bin.charCodeAt(i);
  }
  return out;
}

export const osiPlatform = {
  getSystemInfo: () => invokeOsiPlatform<OsiSystemInfo>("get_system_info"),
  setStrictOffline: (enabled: boolean) =>
    invokeOsiPlatform<boolean>("set_strict_offline", { enabled }),
  pickFiles: (extensions: string[], multiple = true) =>
    invokeOsiPlatform<PickedFile[]>("pick_files", { extensions, multiple }),
  pickFolder: (purpose?: string) =>
    invokeOsiPlatform<PickedFile | null>("pick_folder", { purpose: purpose ?? null }),
  saveOrShareFile: (
    suggestedName: string,
    bytesBase64: string,
    mimeType = "application/octet-stream",
    anchorRect?: { x: number; y: number; width: number; height: number },
  ) =>
    invokeOsiPlatform<{ path: string; shared: boolean }>("save_or_share_file", {
      suggestedName,
      bytesBase64,
      mimeType,
      anchorRect: anchorRect ?? null,
    }),
  vaultList: (studioSlug?: string) =>
    invokeOsiPlatform<PickedFile[]>("vault_list", { studioSlug: studioSlug ?? null }),
  vaultReadBytes: (path: string) =>
    invokeOsiPlatform<{ bytesBase64: string; sizeBytes: number }>("vault_read_bytes", { path }),
  vaultWriteBytes: (studioSlug: string, relativeName: string, bytesBase64: string) =>
    invokeOsiPlatform<PickedFile>("vault_write_bytes", {
      studioSlug,
      relativeName,
      bytesBase64,
    }),
  writeClipboardMultiUti: (payload: MultiUtiClipboardPayload) =>
    invokeOsiPlatform<{ ok: boolean }>("write_clipboard_multi_uti", { payload }),
  videoExportProbe: () => invokeOsiPlatform<VideoExportCapabilities>("video_export_probe"),
  videoExportStart: (request: VideoExportStartRequest) =>
    invokeOsiPlatform<{ sessionId: string }>("video_export_start", { request }),
  videoExportPushFrame: (sessionId: string, frameIndex: number, rgbaBase64: string) =>
    invokeOsiPlatform<void>("video_export_push_frame", { sessionId, frameIndex, rgbaBase64 }),
  videoExportFinish: (sessionId: string) =>
    invokeOsiPlatform<{ path: string; sizeBytes: number; durationSec: number }>(
      "video_export_finish",
      { sessionId },
    ),
  videoExportCancel: (sessionId: string) =>
    invokeOsiPlatform<void>("video_export_cancel", { sessionId }),
  createHandoff: (input: {
    fromStudio: string;
    toStudio: string;
    mimeType: string;
    label: string;
    fileName: string;
    bytesBase64: string;
    metadata?: Record<string, unknown>;
  }) => invokeOsiPlatform<HandoffPayload>("create_handoff", { input }),
  consumeHandoff: (handoffId: string) =>
    invokeOsiPlatform<{ payload: HandoffPayload; bytesBase64: string }>("consume_handoff", {
      handoffId,
    }),
  listHandoffs: (toStudio?: string) =>
    invokeOsiPlatform<HandoffPayload[]>("list_handoffs", { toStudio: toStudio ?? null }),
  triggerHaptic: (style: HapticStyle = "light") => {
    if (!isOsiMobileHost()) return Promise.resolve();
    return invokeOsiPlatform<void>("trigger_haptic", { style }).catch(() => {});
  },
  ensureOdrPack: (tag: string) =>
    invokeOsiPlatform<{ tag: string; ready: boolean; mountPath: string | null }>(
      "ensure_odr_pack",
      { tag },
    ),
};

export function listenOsiEvent<T = unknown>(
  eventName: string,
  handler: (payload: T) => void,
): () => void {
  const hw = hostWindow();
  if (!hw) return () => {};
  let disposed = false;
  let unlistenTauri: (() => void) | null = null;
  const listen = hw.__TAURI__?.event?.listen;
  if (listen) {
    void listen<T>(eventName, (ev) => {
      if (!disposed) handler(ev.payload);
    }).then((fn) => {
      if (disposed) fn();
      else unlistenTauri = fn;
    });
  }
  const domHandler = (ev: Event) => {
    if (!disposed) handler((ev as CustomEvent<T>).detail);
  };
  hw.addEventListener(eventName, domHandler);
  return () => {
    disposed = true;
    unlistenTauri?.();
    hw.removeEventListener(eventName, domHandler);
  };
}

export const OSI_LIVE_V2_PANEL_EVENT = "figsmith:osi-live-v2-panel";

export interface OsiLiveV2PanelBridgeOptions {
  secret: string | Uint8Array;
  registry?: FigSmithPanelLinkRegistry;
  replayGuard?: OsiReplayGuard;
  expectedSourceApp?: OsiLiveAppId;
  originUrl?: string;
  privacyTier?: Privacy;
  onUpdate: (result: {
    action: "bound" | "refreshed";
    envelope: OsiSignedEnvelopeV2;
    panel: FigSmithLinkedPanelV2;
    receiptSha256: string;
    imageUpdated: boolean;
    scaleBarUpdated: boolean;
    lutUpdated: boolean;
  }) => void;
  onError?: (error: unknown) => void;
}

/**
 * Wires live inbound `osi-live-v2` panel bind/refresh events from Tauri or DOM CustomEvents
 * through HMAC-SHA256 verification, replay-nonce rejection, loopback-only origin checks,
 * and `FigSmithPanelLinkRegistry` state propagation.
 */
export function listenOsiLiveV2PanelUpdates(options: OsiLiveV2PanelBridgeOptions): () => void {
  const registry = options.registry ?? new FigSmithPanelLinkRegistry();
  const replayGuard = options.replayGuard ?? new OsiReplayGuard();
  const originUrl = options.originUrl ?? `http://127.0.0.1:${OSI_LIVE_V2_PORTS.pixelogy}`;

  return listenOsiEvent<unknown>(OSI_LIVE_V2_PANEL_EVENT, (rawEnvelope) => {
    void registry
      .handleSignedEnvelope(rawEnvelope, options.secret, {
        replayGuard,
        expectedSourceApp: options.expectedSourceApp ?? "pixelogy",
        expectedTargetApp: "figsmith",
        originUrl,
        privacyTier: options.privacyTier ?? "airgapped_local_only",
      })
      .then((res) => options.onUpdate(res))
      .catch((err) => options.onError?.(err));
  });
}

/**
 * Sends a signed `osi-live-v2` envelope over strict loopback HTTP (enforcing air-gapped
 * loopback-only transport policy before issuing any network request).
 */
export async function sendOsiLiveV2Envelope<TPayload extends FigSmithOsiLivePayloadV2>(
  endpointUrl: string,
  payload: TPayload,
  options: {
    secret: string | Uint8Array;
    sourceApp?: OsiLiveAppId;
    targetApp?: OsiLiveAppId;
    bearerToken?: string;
    privacyTier?: Privacy;
    seq?: number;
    fetchImpl?: typeof fetch;
  },
): Promise<{
  envelope: OsiSignedEnvelopeV2<TPayload>;
  status: number;
  body: unknown;
}> {
  assertOsiAirGappedTransportAllowed(endpointUrl, options.privacyTier ?? "airgapped_local_only", {
    allowedProtocols: ["http:", "https:"],
    requirePort: true,
  });
  const envelope = await signOsiEnvelope(
    {
      sourceApp: options.sourceApp ?? "figsmith",
      targetApp: options.targetApp ?? "pixelogy",
      payload,
      ...(options.seq !== undefined ? { seq: options.seq } : {}),
    },
    options.secret,
  );
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    "X-OSI-Protocol": OSI_LIVE_V2_PROTOCOL,
  };
  if (options.bearerToken) {
    headers["Authorization"] = `Bearer ${options.bearerToken}`;
  }
  const doFetch = options.fetchImpl ?? globalThis.fetch;
  const resp = await doFetch(endpointUrl, {
    method: "POST",
    headers,
    body: JSON.stringify(envelope),
  });
  const text = await resp.text();
  let body: unknown = null;
  if (text.length > 0) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }
  return { envelope, status: resp.status, body };
}

export async function verifyInboundOsiLiveV2PanelEnvelope(
  rawEnvelope: unknown,
  secret: string | Uint8Array,
  options?: {
    replayGuard?: OsiReplayGuard;
    originUrl?: string;
    privacyTier?: Privacy;
  },
): Promise<OsiSignedEnvelopeV2<FigSmithLinkedPanelV2 | FigSmithPanelRefreshEventV2>> {
  const res = await verifyOsiEnvelope<FigSmithLinkedPanelV2 | FigSmithPanelRefreshEventV2>(
    rawEnvelope,
    secret,
    {
      expectedTargetApp: "figsmith",
      replayGuard: options?.replayGuard,
      originUrl: options?.originUrl ?? `http://127.0.0.1:${OSI_LIVE_V2_PORTS.pixelogy}`,
      privacyTier: options?.privacyTier ?? "airgapped_local_only",
    },
  );
  return res.envelope;
}

export function initOsiMobileDocument(slug = "figsmith"): OsiHostContext | null {
  const host = getOsiHost();
  if (host && typeof document !== "undefined") {
    document.documentElement.classList.add("osi-mobile-host");
    document.body.classList.add("osi-mobile-host");
    document.documentElement.dataset.osiStudio = slug;
    document.documentElement.dataset.osiPlatform = host.platform;
  }
  return host;
}
