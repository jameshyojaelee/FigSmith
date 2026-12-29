// Personal AI Copilot & MCP Hub — Pixelogy monochrome obsidian craft (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §2).
// Supports real-time streaming thinking/tools across Claude, Codex, Gemini & Ollama, multi-turn
// per-figure threads with `/compact` and cross-model context handoff, effortless 1-click CLI
// subscription sign-in, and both Build Figure and Animate Figure modes ($0 FigSmith AI fees).
import {
  ArrowRightLeft,
  Brain,
  Check,
  ChevronRight,
  Clapperboard,
  ClipboardCopy,
  ExternalLink,
  GitCompare,
  Lasso,
  LogIn,
  Minimize2,
  RefreshCw,
  Repeat,
  Send,
  Shield,
  Sparkles,
  Square,
  Terminal,
  Trash2,
  Wand2,
  Wrench,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  acceptShadowProposal,
  beginShadowProposal,
  cancelCopilotPrompt,
  cancelCopilotSignIn,
  copyText,
  detectCopilotProviders,
  discardShadowProposal,
  env,
  getDesktopRuntimeInfo,
  listenTauriEvent,
  runCopilotPrompt,
  signInCopilotProvider,
  type CopilotAuthEvent,
  type CopilotEffort,
  type CopilotMotionBrief,
  type CopilotProviderInfo,
  type CopilotStreamEvent,
  type DesktopRuntimeInfo,
  type McpToolActivityEvent,
  type PrivacyTier,
} from "../bridge/platform";
import { playbackStore } from "../motion/playbackStore";
import { generateMotionRecipe } from "../motion/recipes";
import {
  MOTION_PRESETS,
  MOTION_PRESET_LIST,
  type MotionBackdrop,
  type MotionPreset,
  type MotionRecipeId,
} from "../motion/types";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import { validateDoc } from "../scene/validate";
import * as A from "../state/actions";
import { enforceScopedRunPolicy } from "../state/spatialScope";
import {
  applyMcpDocSync,
  docStore,
  setActiveCopilotRunKey,
  setShadowProposalGuard,
  studio,
  toast,
  useDoc,
  useStudio,
} from "../state/studio";
import { proposalBranchStore, useProposalBranch } from "./GhostDiffOverlay";
import { Picker, type PickerOption } from "./Picker";
import { spatialScopeStore, useSpatialScope } from "./SpatialPromptOverlay";
import {
  MLX_LOCAL_DEFAULT_ENDPOINT,
  MLX_LOCAL_MODEL_PRESETS,
  MLX_LOCAL_PROVIDER_ID,
  PROVIDER_INSTALL_HINTS,
  SLASH_DOMAIN_RECIPES,
  buildMultiTurnPrompt,
  compactThreadDeterministic,
  createEmptyThread,
  estimateThreadTokens,
  isModelTransition,
  isProviderAllowedUnderPrivacy,
  loadCopilotThread,
  parseSlashCommand,
  safeHttpsUrl,
  saveCopilotThread,
  shouldRedactHistoryForTier,
  stripSensitiveHistoryPayloads,
  type CopilotChatTurn,
  type CopilotThreadState,
  type ExtendedCopilotProviderId,
} from "./copilotChat";
import {
  CLI_DEFAULT_MODEL,
  CUSTOM_MODEL,
  DEFAULT_PREFS,
  PROVIDER_EFFORTS,
  buildModelOptions,
  isClaude56OrRollingSelection,
  loadCopilotPrefs,
  resolveEffectiveModel,
  saveCopilotPrefs,
  type CopilotPrefs,
} from "./copilotModels";

type DrawerProviderInfo = Omit<CopilotProviderInfo, "provider"> & {
  provider: ExtendedCopilotProviderId;
};

type ExtendedCopilotPrefs = {
  provider: ExtendedCopilotProviderId;
  models: Partial<Record<ExtendedCopilotProviderId, string>>;
  customModels: Partial<Record<ExtendedCopilotProviderId, string>>;
  efforts: Partial<Record<ExtendedCopilotProviderId, CopilotEffort>>;
};

function loadExtendedCopilotPrefs(): ExtendedCopilotPrefs {
  const base = loadCopilotPrefs() as unknown as ExtendedCopilotPrefs;
  return {
    provider: base.provider ?? DEFAULT_PREFS.provider,
    models: {
      ...DEFAULT_PREFS.models,
      [MLX_LOCAL_PROVIDER_ID]: MLX_LOCAL_MODEL_PRESETS[0].value,
      ...(base.models ?? {}),
    },
    customModels: { ...(base.customModels ?? {}) },
    efforts: { ...DEFAULT_PREFS.efforts, ...(base.efforts ?? {}) },
  };
}

function saveExtendedCopilotPrefs(prefs: ExtendedCopilotPrefs): void {
  saveCopilotPrefs(prefs as unknown as CopilotPrefs);
}

function buildExtendedModelOptions(
  provider: ExtendedCopilotProviderId,
  detectedModels?: readonly string[],
): PickerOption<string>[] {
  if (provider === MLX_LOCAL_PROVIDER_ID) {
    const base: PickerOption<string>[] = [
      ...MLX_LOCAL_MODEL_PRESETS,
      { value: CUSTOM_MODEL, label: "Custom MLX model ID…", subtitle: `Served by ${MLX_LOCAL_DEFAULT_ENDPOINT}/v1/models` },
    ];
    if (!detectedModels || detectedModels.length === 0) return base;
    const seen = new Set<string>();
    const merged: PickerOption<string>[] = [];
    for (const m of detectedModels) {
      if (seen.has(m)) continue;
      seen.add(m);
      merged.push({ value: m, label: m, badge: "Loaded", subtitle: `Detected on ${MLX_LOCAL_DEFAULT_ENDPOINT}` });
    }
    for (const p of base) {
      if (seen.has(p.value)) continue;
      seen.add(p.value);
      merged.push(p);
    }
    return merged;
  }
  return buildModelOptions(provider, detectedModels);
}

const DEFAULT_MLX_PROVIDER: DrawerProviderInfo = {
  provider: MLX_LOCAL_PROVIDER_ID,
  displayName: "Apple Silicon MLX (Local)",
  localOnly: true,
  available: true,
  binaryPath: MLX_LOCAL_DEFAULT_ENDPOINT,
  allowedUnderPrivacy: true,
  blockedReason: null,
  authStatus: "local_running",
  authLabel: `Loopback ${MLX_LOCAL_DEFAULT_ENDPOINT}`,
  canSignIn: false,
};

const INSTALL_CMD = "npx @figsmith/cli install-agent --host all";

const CHAT_PLUGINS: { id: string; name: string; path: string; snippet: string }[] = [
  { id: "claude-code", name: "Claude Code", path: ".claude-plugin/plugin.json", snippet: "npx @figsmith/cli install-agent --host claude-code" },
  { id: "codex", name: "Codex", path: "plugins/antigravity-codex/README.md", snippet: "npx @figsmith/cli install-agent --host codex" },
  { id: "antigravity", name: "Antigravity", path: "plugins/antigravity-codex/README.md", snippet: "npx @figsmith/cli install-agent --host antigravity" },
  { id: "cursor", name: "Cursor", path: "plugins/cursor/mcp.json", snippet: "npx @figsmith/cli install-agent --host cursor" },
  { id: "gemini-cli", name: "Gemini CLI", path: "plugins/gemini-cli/gemini-extension.json", snippet: "npx @figsmith/cli install-agent --host gemini-cli" },
  { id: "ollama", name: "Ollama (Air-Gap)", path: "plugins/ollama/mcp-bridge.json", snippet: "FIGSMITH_PRIVACY_TIER=airgapped_local_only figsmith mcp stdio" },
  { id: "mlx_local", name: "Apple Silicon MLX", path: "127.0.0.1:8080/v1", snippet: "mlx_lm.server --model mlx-community/Qwen2.5-14B-Instruct-4bit --port 8080" },
];

const DEFAULT_PROVIDERS: DrawerProviderInfo[] = [
  { provider: "claude", displayName: "Claude Code", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null, authStatus: "unknown", authLabel: null, canSignIn: false },
  { provider: "codex", displayName: "Codex CLI", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null, authStatus: "unknown", authLabel: null, canSignIn: false },
  { provider: "gemini", displayName: "Gemini CLI", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null, authStatus: "unknown", authLabel: null, canSignIn: false },
  { provider: "ollama", displayName: "Ollama (Local)", localOnly: true, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null, authStatus: "unknown", authLabel: null, canSignIn: false },
  DEFAULT_MLX_PROVIDER,
];

const ANIMATE_PROMPT_CHIPS: { id: string; label: string; recipe: MotionRecipeId; prompt: string }[] = [
  {
    id: "pathway",
    label: "Pathway Walkthrough",
    recipe: "pathway",
    prompt:
      "Animate this figure as a clear step-by-step Pathway Walkthrough: reveal membranes/background first, pop in each biological stage in sequence, draw SBGN connectors smoothly from source to target, spotlight each active mechanism step, and add concise lower-third captions.",
  },
  {
    id: "panels",
    label: "Panel-by-Panel Reveal",
    recipe: "panels",
    prompt:
      "Create a Panel-by-Panel paper walkthrough: open with a 1.6s full-figure establishing shot, smoothly pan and zoom into each panel in reading order with terracotta spotlight focus, reveal internal elements cleanly, and finish with a full-plate overview.",
  },
  {
    id: "loop",
    label: "Seamless Tweet Loop",
    recipe: "loop",
    prompt:
      "Build a crisp seamless looping graphical abstract for social media: keep the full artwork legible from frame 0, add staggered emphasis pulses along key pathway nodes, draw signaling connectors rhythmically, and match the end state cleanly to t=0.",
  },
];

function providerOptionBadge(p: DrawerProviderInfo): string | undefined {
  if (!p.allowedUnderPrivacy) return "Blocked";
  if (p.authStatus === "signed_in") return p.authLabel || "Signed in";
  if (p.authStatus === "local_running") return "Running";
  if (p.authStatus === "signed_out") return "Sign in";
  if (p.authStatus === "local_stopped") return "Stopped";
  if (p.available) return "Installed";
  if (p.localOnly) return "Local";
  return undefined;
}

function providerOptionSubtitle(p: DrawerProviderInfo): string | undefined {
  if (!p.allowedUnderPrivacy) return "Blocked in Air-Gapped mode";
  if (p.authStatus === "signed_in" && p.authLabel) return `Connected (${p.authLabel})`;
  if (p.authStatus === "local_running" && p.authLabel) return p.authLabel;
  if (p.authStatus === "signed_out") return "Installed · click Sign in below";
  if (p.authStatus === "local_stopped") return p.provider === MLX_LOCAL_PROVIDER_ID ? "Start mlx_lm.server on :8080" : "Installed · start Ollama daemon";
  if (p.authStatus === "not_installed") return "CLI not found on PATH";
  return undefined;
}

function formatTokenCount(tokens: number): string {
  if (tokens < 1000) return `${tokens}`;
  return `${(tokens / 1000).toFixed(1)}k`;
}

/**
 * Controlled-safe disclosure for live Thinking traces: auto-opens while thinking before answer text
 * arrives, collapses smoothly once answer text streams in, and respects manual user toggle at all
 * times without fighting React re-renders.
 */
function ThinkingDisclosure({
  thinking,
  isStreaming,
  hasAnswerText,
}: {
  thinking: string;
  isStreaming: boolean;
  hasAnswerText: boolean;
}) {
  const [manualOpen, setManualOpen] = useState<boolean | null>(null);
  const autoOpen = isStreaming && !hasAnswerText;
  const isOpen = manualOpen !== null ? manualOpen : autoOpen;

  return (
    <details className="ai-thinking-details" data-testid="ai-thinking-trace" open={isOpen}>
      <summary
        onClick={(e) => {
          e.preventDefault();
          setManualOpen(!isOpen);
        }}
      >
        <ChevronRight size={11} className="ai-think-chev" />
        <Brain size={11} />
        <span>{isStreaming && !hasAnswerText ? "Thinking live…" : "Thinking"}</span>
        <span className="mono muted">{thinking.length} chars</span>
      </summary>
      <pre className="ai-thinking-body">{thinking}</pre>
    </details>
  );
}

type AuthBannerInfo = { message: string; authUrl?: string | null };

export function PersonalAiDrawer({ mode = "dock" }: { mode?: "dock" | "sheet" }) {
  const open = useStudio((s) => s.aiDrawerOpen);
  const drawerMode = useStudio((s) => s.aiDrawerMode);
  const aiAnimatePrefill = useStudio((s) => s.aiAnimatePrefill);
  const hasActiveDoc = useStudio((s) => s.hasActiveDoc);
  const privacyTier = useStudio((s) => s.privacyTier);
  const snap = useDoc();
  const threadDocKey = hasActiveDoc ? snap.doc.documentId : "__home__";
  const spatialScope = useSpatialScope();
  const proposalBranchUi = useProposalBranch();

  const [runtime, setRuntime] = useState<DesktopRuntimeInfo | null>(null);
  const [mcpConnected, setMcpConnected] = useState(false);
  const [providers, setProviders] = useState<DrawerProviderInfo[]>(DEFAULT_PROVIDERS);
  const [refreshingProviders, setRefreshingProviders] = useState(false);
  const [signingInMap, setSigningInMap] = useState<Partial<Record<ExtendedCopilotProviderId, boolean>>>({});
  const [authBanners, setAuthBanners] = useState<Partial<Record<ExtendedCopilotProviderId, AuthBannerInfo>>>({});
  const [prefs, setPrefs] = useState<ExtendedCopilotPrefs>(() => loadExtendedCopilotPrefs());
  const [reviewViaGhostDiff, setReviewViaGhostDiff] = useState<boolean>(true);
  const [prompt, setPrompt] = useState("");
  const [running, setRunning] = useState(false);
  const [streamPhase, setStreamPhase] = useState<string>("Thinking…");
  const [elapsedMs, setElapsedMs] = useState<number>(0);
  const [liveActivity, setLiveActivity] = useState<{ count: number; lastTool: string; ok: boolean } | null>(null);
  const [thread, setThread] = useState<CopilotThreadState>(() => loadCopilotThread(threadDocKey));
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const activeRequestIdRef = useRef<string | null>(null);
  const activeRunOriginDocRef = useRef<string | null>(null);
  const activeUserTurnIdRef = useRef<string | null>(null);
  const activeHandoffTurnIdRef = useRef<string | null>(null);
  const activeAssistantTurnIdRef = useRef<string | null>(null);
  const activeRunStartRef = useRef<number>(0);
  const refreshSeqRef = useRef<number>(0);
  const persistTimerRef = useRef<number | null>(null);
  const pendingPersistRef = useRef<CopilotThreadState | null>(null);
  const threadScrollRef = useRef<HTMLDivElement | null>(null);
  const nearBottomRef = useRef<boolean>(true);
  const threadDocKeyRef = useRef<string>(threadDocKey);
  threadDocKeyRef.current = threadDocKey;
  const threadRef = useRef<CopilotThreadState>(thread);
  threadRef.current = thread;

  // Animate mode structured brief state (resets per active document tab)
  const [animPreset, setAnimPreset] = useState<MotionPreset>(snap.doc.motion?.preset ?? "tweet-16x9");
  const [animDurationS, setAnimDurationS] = useState<number>(snap.doc.motion?.durationS ?? 15);
  const [animDurationDraft, setAnimDurationDraft] = useState<string>(String(snap.doc.motion?.durationS ?? 15));
  const [animLoop, setAnimLoop] = useState<boolean>(snap.doc.motion?.seamlessLoop ?? false);
  const [animBackdrop, setAnimBackdrop] = useState<MotionBackdrop>(snap.doc.motion?.backdrop ?? "obsidian");
  const [paperTitle, setPaperTitle] = useState<string>(snap.doc.motion?.citation?.title ?? "");
  const [paperDoi, setPaperDoi] = useState<string>(snap.doc.motion?.citation?.doi ?? "");
  const [keyFinding, setKeyFinding] = useState<string>("");
  const promptRef = useRef<HTMLTextAreaElement | null>(null);

  const selectedProvider = prefs.provider;
  const anySigningIn = Object.values(signingInMap).some(Boolean);

  const flushPendingPersist = useCallback(() => {
    if (persistTimerRef.current !== null) {
      window.clearTimeout(persistTimerRef.current);
      persistTimerRef.current = null;
    }
    if (pendingPersistRef.current !== null) {
      const toSave = pendingPersistRef.current;
      pendingPersistRef.current = null;
      saveCopilotThread(toSave);
    }
  }, []);

  const schedulePersistThread = useCallback(
    (next: CopilotThreadState, immediate = false) => {
      if (persistTimerRef.current !== null) {
        window.clearTimeout(persistTimerRef.current);
        persistTimerRef.current = null;
      }
      if (immediate) {
        if (
          pendingPersistRef.current &&
          pendingPersistRef.current.documentId !== next.documentId
        ) {
          saveCopilotThread(pendingPersistRef.current);
        }
        pendingPersistRef.current = null;
        saveCopilotThread(next);
        return;
      }
      if (
        pendingPersistRef.current &&
        pendingPersistRef.current.documentId !== next.documentId
      ) {
        saveCopilotThread(pendingPersistRef.current);
      }
      pendingPersistRef.current = next;
      persistTimerRef.current = window.setTimeout(() => {
        persistTimerRef.current = null;
        const toSave = pendingPersistRef.current;
        pendingPersistRef.current = null;
        if (toSave) saveCopilotThread(toSave);
      }, 350);
    },
    [],
  );

  useEffect(() => {
    return () => {
      flushPendingPersist();
    };
  }, [flushPendingPersist]);

  /**
   * Update a specific document's thread safely. Flushes any pending debounced snapshot before
   * touching storage so an out-of-band timer can NEVER overwrite a finalized or migrated tab!
   */
  const updateDocThread = useCallback(
    (
      targetDocKey: string,
      updater: (cur: CopilotThreadState) => CopilotThreadState,
      immediate = false,
    ) => {
      if (threadDocKeyRef.current === targetDocKey) {
        setThread((cur) => {
          const base = cur.documentId === targetDocKey ? cur : loadCopilotThread(targetDocKey);
          const next = updater(base);
          threadRef.current = next;
          schedulePersistThread(next, immediate);
          return next;
        });
      } else {
        flushPendingPersist();
        const stored = loadCopilotThread(targetDocKey);
        const next = updater(stored);
        saveCopilotThread(next);
      }
    },
    [flushPendingPersist, schedulePersistThread],
  );

  // Sync Animate brief & load per-document conversation thread on tab switch
  useEffect(() => {
    flushPendingPersist();
    const m = docStore.doc.motion;
    const nextPreset: MotionPreset = m?.preset ?? "tweet-16x9";
    const nextDur = m?.durationS ?? MOTION_PRESETS[nextPreset].defaultDurationS;
    setAnimPreset(nextPreset);
    setAnimDurationS(nextDur);
    setAnimDurationDraft(String(nextDur));
    setAnimLoop(m?.seamlessLoop ?? false);
    setAnimBackdrop(m?.backdrop ?? MOTION_PRESETS[nextPreset].defaultBackdrop);
    setPaperTitle(m?.citation?.title ?? "");
    setPaperDoi(m?.citation?.doi ?? "");
    setKeyFinding("");
    setLiveActivity(null);
    const loaded = loadCopilotThread(threadDocKey);
    threadRef.current = loaded;
    setThread(loaded);
    nearBottomRef.current = true;
    if (!studio.get().aiAnimatePrefill) {
      setPrompt("");
    }
  }, [threadDocKey, flushPendingPersist]);

  // Consume one-shot Animate prefill coming from MotionDock's "AI Animate…" CTA
  useEffect(() => {
    if (!open || !aiAnimatePrefill) return;
    setPrompt(aiAnimatePrefill);
    if (snap.doc.motion) {
      setAnimPreset(snap.doc.motion.preset);
      setAnimDurationS(snap.doc.motion.durationS);
      setAnimDurationDraft(String(snap.doc.motion.durationS));
      setAnimLoop(snap.doc.motion.seamlessLoop);
      setAnimBackdrop(snap.doc.motion.backdrop);
    }
    studio.set({ aiAnimatePrefill: null });
    requestAnimationFrame(() => promptRef.current?.focus());
  }, [open, aiAnimatePrefill, snap.doc.motion]);

  const commitDurationDraft = (raw: string): number => {
    const parsed = Number(raw);
    const clamped =
      Number.isFinite(parsed) && raw.trim() !== ""
        ? Math.round(Math.max(1, Math.min(120, parsed)) * 1000) / 1000
        : animDurationS;
    setAnimDurationS(clamped);
    setAnimDurationDraft(String(clamped));
    return clamped;
  };

  const animPresetOptions = useMemo<PickerOption<MotionPreset>[]>(
    () =>
      MOTION_PRESET_LIST.map((spec) => ({
        value: spec.preset,
        label: spec.label,
        badge: `${spec.widthPx}×${spec.heightPx}`,
        subtitle: `${spec.fps} fps · ${spec.defaultDurationS}s default`,
      })),
    [],
  );

  const updatePrefs = useCallback((updater: (cur: ExtendedCopilotPrefs) => ExtendedCopilotPrefs) => {
    setPrefs((cur) => {
      const next = updater(cur);
      saveExtendedCopilotPrefs(next);
      return next;
    });
  }, []);

  const closeDrawer = useCallback(() => {
    studio.set({ aiDrawerOpen: false });
    requestAnimationFrame(() => document.getElementById("personal-ai-trigger")?.focus());
  }, []);

  const refreshProviders = useCallback(
    async (autoPickPreferred = false) => {
      const seq = ++refreshSeqRef.current;
      setRefreshingProviders(true);
      try {
        const [rt, report] = await Promise.all([getDesktopRuntimeInfo(), detectCopilotProviders()]);
        if (seq !== refreshSeqRef.current) return;
        setRuntime(rt);
        const verified = env.isTauri && rt !== null && Boolean(rt.mcpHttpUrl) && rt.port > 0 && report !== null;
        setMcpConnected(verified);
        if (report && report.providers.length > 0) {
          const reportedList: DrawerProviderInfo[] = [...report.providers];
          if (!reportedList.some((p) => (p.provider as string) === MLX_LOCAL_PROVIDER_ID)) {
            reportedList.push({
              ...DEFAULT_MLX_PROVIDER,
              allowedUnderPrivacy: true,
              blockedReason: null,
            });
          }
          setProviders(reportedList);
          if (autoPickPreferred) {
            setPrefs((cur) => {
              const curInfo = reportedList.find((p) => p.provider === cur.provider);
              const isSignedIn = (p: DrawerProviderInfo) =>
                p.authStatus === "signed_in" || p.authStatus === "local_running";
              if (curInfo && curInfo.available && curInfo.allowedUnderPrivacy && isSignedIn(curInfo)) {
                return cur;
              }
              if (
                curInfo &&
                curInfo.available &&
                curInfo.allowedUnderPrivacy &&
                (!curInfo.authStatus || curInfo.authStatus === "unknown")
              ) {
                return cur;
              }
              const best =
                reportedList.find((p) => p.allowedUnderPrivacy && isSignedIn(p)) ??
                reportedList.find((p) => p.available && p.allowedUnderPrivacy) ??
                reportedList.find((p) => p.allowedUnderPrivacy) ??
                reportedList[0];
              if (!best || best.provider === cur.provider) return cur;
              const next = { ...cur, provider: best.provider };
              saveExtendedCopilotPrefs(next);
              return next;
            });
          }
        } else {
          setProviders(
            DEFAULT_PROVIDERS.map((p) => ({
              ...p,
              allowedUnderPrivacy: isProviderAllowedUnderPrivacy(p.provider, privacyTier),
              blockedReason:
                !isProviderAllowedUnderPrivacy(p.provider, privacyTier) ? "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED" : null,
            })),
          );
        }
      } finally {
        if (seq === refreshSeqRef.current) {
          setRefreshingProviders(false);
        }
      }
    },
    [privacyTier],
  );

  useEffect(() => {
    if (!open) return;
    void refreshProviders(true);
  }, [open, privacyTier, refreshProviders]);

  // Keep Tauri listeners alive while drawer is open OR an in-flight run / sign-in is active
  const listenersActive = env.isTauri && (open || running || anySigningIn);

  useEffect(() => {
    if (!listenersActive) return;
    const stopMcp = listenTauriEvent<McpToolActivityEvent>("figsmith:mcp-tool-activity", (ev) => {
      if (!activeRequestIdRef.current) return;
      setLiveActivity((cur) => ({
        count: (cur?.count ?? 0) + 1,
        lastTool: ev.tool,
        ok: ev.ok,
      }));
      setStreamPhase(ev.ok ? `Updated canvas via ${ev.tool}` : `Tool warning: ${ev.tool}`);
      const turnId = activeAssistantTurnIdRef.current;
      const originDoc = activeRunOriginDocRef.current;
      if (turnId && originDoc) {
        const now = Date.now();
        updateDocThread(
          originDoc,
          (cur) => ({
            ...cur,
            turns: cur.turns.map((t) => {
              if (t.id !== turnId) return t;
              const tools = [...(t.tools ?? [])];
              let idx = -1;
              for (let i = tools.length - 1; i >= 0; i--) {
                if (tools[i].tool === ev.tool && tools[i].status === "running") {
                  idx = i;
                  break;
                }
              }
              if (idx >= 0) {
                tools[idx] = {
                  ...tools[idx],
                  status: ev.ok ? "ok" : "error",
                  origin: "stream",
                  updatedAt: now,
                };
              } else {
                tools.push({
                  id: `${ev.tool}-${tools.length}-${now}`,
                  tool: ev.tool,
                  status: ev.ok ? "ok" : "error",
                  origin: "mcp",
                  updatedAt: now,
                });
              }
              return { ...t, tools };
            }),
          }),
          true,
        );
      }
    });

    const stopStream = listenTauriEvent<CopilotStreamEvent>("figsmith:copilot-stream", (ev) => {
      if (!activeRequestIdRef.current || ev.requestId !== activeRequestIdRef.current) return;
      const turnId = activeAssistantTurnIdRef.current;
      const originDoc = activeRunOriginDocRef.current;
      if (ev.kind === "status" && ev.phase) {
        setStreamPhase(ev.phase);
      } else if (ev.kind === "thinking_delta" && ev.text) {
        setStreamPhase("Reasoning…");
        if (turnId && originDoc) {
          updateDocThread(originDoc, (cur) => ({
            ...cur,
            turns: cur.turns.map((t) =>
              t.id === turnId ? { ...t, thinking: (t.thinking ?? "") + ev.text } : t,
            ),
          }));
        }
      } else if (ev.kind === "tool_start") {
        const label = ev.tool ? `Running ${ev.tool}…` : (ev.phase ?? "Running tool…");
        setStreamPhase(label);
        if (ev.tool) {
          setLiveActivity((cur) => ({
            count: cur?.count ?? 0,
            lastTool: ev.tool!,
            ok: true,
          }));
          if (turnId && originDoc) {
            const now = Date.now();
            updateDocThread(
              originDoc,
              (cur) => ({
                ...cur,
                turns: cur.turns.map((t) => {
                  if (t.id !== turnId) return t;
                  const tools = [...(t.tools ?? [])];
                  // Reconcile ONLY an unmatched MCP-origin pill emitted slightly before CLI stdout
                  // flushed `tool_start`, never suppressing genuine back-to-back calls to the same tool!
                  const lastIdx = tools.length - 1;
                  const last = lastIdx >= 0 ? tools[lastIdx] : null;
                  if (
                    last &&
                    last.origin === "mcp" &&
                    last.tool === ev.tool &&
                    last.status !== "running" &&
                    last.updatedAt !== undefined &&
                    now - last.updatedAt < 2500
                  ) {
                    tools[lastIdx] = { ...last, origin: "stream" };
                    return { ...t, tools };
                  }
                  tools.push({
                    id: `${ev.tool}-${tools.length}-${now}`,
                    tool: ev.tool!,
                    status: "running",
                    origin: "stream",
                    updatedAt: now,
                  });
                  return { ...t, tools };
                }),
              }),
              true,
            );
          }
        }
      } else if (ev.kind === "tool_done") {
        const ok = ev.ok !== false;
        if (turnId && originDoc) {
          const now = Date.now();
          updateDocThread(
            originDoc,
            (cur) => ({
              ...cur,
              turns: cur.turns.map((t) => {
                if (t.id !== turnId || !t.tools || t.tools.length === 0) return t;
                const tools = [...t.tools];
                let idx = -1;
                if (ev.tool) {
                  for (let i = tools.length - 1; i >= 0; i--) {
                    if (tools[i].tool === ev.tool && tools[i].status === "running") {
                      idx = i;
                      break;
                    }
                  }
                } else {
                  for (let i = tools.length - 1; i >= 0; i--) {
                    if (tools[i].status === "running") {
                      idx = i;
                      break;
                    }
                  }
                }
                if (idx >= 0) {
                  tools[idx] = {
                    ...tools[idx],
                    status: ok ? "ok" : "error",
                    origin: "stream",
                    updatedAt: now,
                  };
                }
                return { ...t, tools };
              }),
            }),
            true,
          );
        }
      } else if (ev.kind === "delta" && ev.text) {
        setStreamPhase("Responding…");
        if (turnId && originDoc) {
          updateDocThread(originDoc, (cur) => ({
            ...cur,
            turns: cur.turns.map((t) => (t.id === turnId ? { ...t, text: t.text + ev.text } : t)),
          }));
        }
      } else if (ev.kind === "cancelled") {
        setStreamPhase("Stopped");
      } else if (ev.kind === "error" && ev.text && turnId && originDoc) {
        setStreamPhase("Error");
        updateDocThread(
          originDoc,
          (cur) => ({
            ...cur,
            turns: cur.turns.map((t) =>
              t.id === turnId ? { ...t, text: t.text || ev.text || "Error", status: "error" } : t,
            ),
          }),
          true,
        );
      }
    });

    const stopAuth = listenTauriEvent<CopilotAuthEvent>("figsmith:copilot-auth", (ev) => {
      const safeUrl = safeHttpsUrl(ev.authUrl);
      if (ev.status === "starting" || ev.status === "browser_opened") {
        setAuthBanners((cur) => ({
          ...cur,
          [ev.provider]: { message: ev.message, authUrl: safeUrl },
        }));
      } else if (ev.status === "signed_in") {
        setAuthBanners((cur) => {
          const next = { ...cur };
          delete next[ev.provider];
          return next;
        });
        setSigningInMap((cur) => ({ ...cur, [ev.provider]: false }));
        toast(ev.message);
        void refreshProviders(false);
      } else if (ev.status === "cancelled" || ev.status === "failed") {
        setAuthBanners((cur) => ({
          ...cur,
          [ev.provider]: { message: ev.message, authUrl: safeUrl },
        }));
        setSigningInMap((cur) => ({ ...cur, [ev.provider]: false }));
      }
    });

    return () => {
      stopMcp();
      stopStream();
      stopAuth();
    };
  }, [listenersActive, updateDocThread, refreshProviders]);

  useEffect(() => {
    if (!running) {
      setElapsedMs(0);
      return;
    }
    const started = performance.now();
    activeRunStartRef.current = started;
    setElapsedMs(0);
    const id = window.setInterval(() => {
      setElapsedMs(Math.max(0, performance.now() - started));
    }, 100);
    return () => window.clearInterval(id);
  }, [running]);

  useEffect(() => {
    const el = threadScrollRef.current;
    if (el && nearBottomRef.current) {
      el.scrollTop = el.scrollHeight;
    }
  }, [thread.turns, running]);

  const providerOptions = useMemo<PickerOption<ExtendedCopilotProviderId>[]>(
    () =>
      providers.map((p) => ({
        value: p.provider,
        label: p.displayName,
        badge: providerOptionBadge(p),
        subtitle: providerOptionSubtitle(p),
      })),
    [providers],
  );

  const activeProvider = providers.find((p) => p.provider === selectedProvider) ?? providers[0];

  const modelOptions = useMemo<PickerOption<string>[]>(
    () => buildExtendedModelOptions(selectedProvider, activeProvider?.detectedModels),
    [selectedProvider, activeProvider],
  );

  const selectedModelChoice =
    prefs.models[selectedProvider] ??
    modelOptions[0]?.value ??
    (selectedProvider === MLX_LOCAL_PROVIDER_ID
      ? MLX_LOCAL_MODEL_PRESETS[0].value
      : DEFAULT_PREFS.models[selectedProvider]) ??
    CLI_DEFAULT_MODEL;
  const customModelValue = prefs.customModels[selectedProvider] ?? "";
  const effectiveModel = resolveEffectiveModel(selectedModelChoice, customModelValue);
  const showClaude56Hint =
    selectedProvider !== MLX_LOCAL_PROVIDER_ID &&
    isClaude56OrRollingSelection(selectedProvider, selectedModelChoice, customModelValue);

  const effortChoices =
    selectedProvider === MLX_LOCAL_PROVIDER_ID ? null : (PROVIDER_EFFORTS[selectedProvider] ?? null);
  const selectedEffort: CopilotEffort | null = effortChoices
    ? (prefs.efforts[selectedProvider] ?? effortChoices[Math.min(2, effortChoices.length - 1)].id)
    : null;

  const modelSummary = effectiveModel ?? "CLI default";
  const contextUsage = useMemo(() => estimateThreadTokens(thread), [thread]);
  const pendingModelHandoff = useMemo(
    () => isModelTransition(thread, selectedProvider, modelSummary),
    [thread, selectedProvider, modelSummary],
  );

  const latestAssistantTurnId = useMemo(() => {
    for (let i = thread.turns.length - 1; i >= 0; i--) {
      if (thread.turns[i].role === "assistant") return thread.turns[i].id;
    }
    return null;
  }, [thread.turns]);

  if (!open) return null;

  const copySnippet = async (id: string, text: string, label: string) => {
    const ok = await copyText(text);
    if (ok) {
      setCopiedId(id);
      toast(`Copied ${label}.`);
      setTimeout(() => setCopiedId((cur) => (cur === id ? null : cur)), 1800);
    } else {
      toast("Clipboard unavailable in this browser context.", "warn");
    }
  };

  const cloudBlockedByAirgap = !isProviderAllowedUnderPrivacy(selectedProvider, privacyTier);
  const customMissing = selectedModelChoice === CUSTOM_MODEL && !customModelValue.trim();

  const buildSceneSummaryLine = () => {
    const st = studio.get();
    const d = docStore.doc;
    const redactStrings = privacyTier !== "open_local_default";
    if (!st.hasActiveDoc) return "No open figure (Home screen)";
    return redactStrings
      ? `Document ${d.documentId} (rev ${docStore.rev}) · ${d.journalPreset} · ${Object.keys(d.nodes).length} nodes`
      : `Document "${d.title}" (${d.documentId}, rev ${docStore.rev}) · ${d.journalPreset} · ${Object.keys(d.nodes).length} nodes`;
  };

  const handleCompactThread = () => {
    if (running || activeRequestIdRef.current) return;
    const res = compactThreadDeterministic(threadRef.current, buildSceneSummaryLine(), privacyTier);
    if (res.compactedCount === 0) {
      toast("Nothing to compact yet.");
      return;
    }
    threadRef.current = res.thread;
    setThread(res.thread);
    saveCopilotThread(res.thread);
    toast(
      res.savedTokens > 0
        ? `Compacted ${res.compactedCount} messages (~${formatTokenCount(res.savedTokens)} tokens freed).`
        : `Compacted ${res.compactedCount} messages into a handoff summary.`,
    );
  };

  const handleClearThread = () => {
    if (running || activeRequestIdRef.current) return;
    const fresh = createEmptyThread(threadDocKey);
    threadRef.current = fresh;
    setThread(fresh);
    saveCopilotThread(fresh);
    setLiveActivity(null);
    toast("Started a fresh Copilot thread.");
  };

  const handleStopRun = async () => {
    const reqId = activeRequestIdRef.current;
    if (!reqId) return;
    setStreamPhase("Stopping…");
    // Brief retry handles clicking Stop during the tiny window before Rust registers the run ID.
    for (let attempt = 0; attempt < 4; attempt++) {
      if (activeRequestIdRef.current !== reqId) return;
      const stopped = await cancelCopilotPrompt(reqId);
      if (stopped) return;
      await new Promise((r) => window.setTimeout(r, 120));
    }
  };

  const handleSignIn = async (providerId: ExtendedCopilotProviderId) => {
    if (providerId === MLX_LOCAL_PROVIDER_ID) {
      await refreshProviders(false);
      toast(`Checked Apple Silicon MLX loopback endpoint (${MLX_LOCAL_DEFAULT_ENDPOINT}).`);
      return;
    }
    if (!isProviderAllowedUnderPrivacy(providerId, privacyTier)) {
      toast("Blocked by airgapped_local_only (PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED).", "error");
      return;
    }
    const targetInfo = providers.find((p) => p.provider === providerId);
    setSigningInMap((cur) => ({ ...cur, [providerId]: true }));
    setAuthBanners((cur) => ({
      ...cur,
      [providerId]: { message: `Starting ${targetInfo?.displayName ?? providerId} sign-in…` },
    }));
    try {
      const res = await signInCopilotProvider(providerId);
      if (!res) {
        setAuthBanners((cur) => ({
          ...cur,
          [providerId]: { message: "In-app sign-in requires FigSmith Desktop." },
        }));
        return;
      }
      if (res.signedIn) {
        setAuthBanners((cur) => {
          const next = { ...cur };
          delete next[providerId];
          return next;
        });
        toast(res.message);
        await refreshProviders(false);
      } else {
        setAuthBanners((cur) => ({
          ...cur,
          [providerId]: { message: res.message, authUrl: safeHttpsUrl(res.authUrl) },
        }));
      }
    } catch (e) {
      const msg = (e as Error).message;
      setAuthBanners((cur) => ({ ...cur, [providerId]: { message: msg } }));
      toast(msg, "error");
    } finally {
      setSigningInMap((cur) => ({ ...cur, [providerId]: false }));
    }
  };

  const handleCancelSignIn = async (providerId: ExtendedCopilotProviderId) => {
    if (providerId !== MLX_LOCAL_PROVIDER_ID) {
      await cancelCopilotSignIn(providerId);
    }
    setSigningInMap((cur) => ({ ...cur, [providerId]: false }));
    setAuthBanners((cur) => {
      const next = { ...cur };
      delete next[providerId];
      return next;
    });
  };

  const handleRunPrompt = async (overrideText?: string, overrideProvider?: ExtendedCopilotProviderId) => {
    if (running || activeRequestIdRef.current) return;
    let rawText = (overrideText ?? prompt).trim();
    if (!rawText) return;

    // Intercept T3-Code-style slash commands & Slash Domain Recipes
    const slash = parseSlashCommand(rawText);
    if (slash) {
      if (slash.kind === "recipe") {
        rawText = slash.extraText
          ? `${slash.recipe.prompt}\n\nAdditional user details: ${slash.extraText}`
          : slash.recipe.prompt;
      } else if (slash.kind === "compact") {
        setPrompt("");
        handleCompactThread();
        return;
      } else if (slash.kind === "clear") {
        setPrompt("");
        handleClearThread();
        return;
      } else if (slash.kind === "handoff") {
        if (slash.unknownTarget) {
          toast(
            `Unknown provider "${slash.unknownTarget}". Try: /handoff claude, codex, gemini, ollama, or mlx.`,
            "warn",
          );
          return;
        }
        if (slash.targetProvider && !isProviderAllowedUnderPrivacy(slash.targetProvider, privacyTier)) {
          toast("Blocked by airgapped_local_only (PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED).", "error");
          return;
        }
        setPrompt("");
        if (slash.targetProvider) {
          updatePrefs((cur) => ({ ...cur, provider: slash.targetProvider! }));
        }
        if (estimateThreadTokens(threadRef.current).shouldSuggestCompact) {
          handleCompactThread();
        }
        if (slash.remainder) {
          void handleRunPrompt(slash.remainder, slash.targetProvider ?? selectedProvider);
        } else {
          toast(
            slash.targetProvider
              ? `Switched to ${slash.targetProvider} — your next message will carry full figure context.`
              : "Switch provider or model above — your next message automatically hands off context.",
          );
        }
        return;
      }
    }

    const runProviderId = overrideProvider ?? selectedProvider;
    const runProviderInfo = providers.find((p) => p.provider === runProviderId) ?? activeProvider;
    const runModelChoice =
      prefs.models[runProviderId] ??
      buildExtendedModelOptions(runProviderId, runProviderInfo?.detectedModels)[0]?.value ??
      (runProviderId === MLX_LOCAL_PROVIDER_ID
        ? MLX_LOCAL_MODEL_PRESETS[0].value
        : DEFAULT_PREFS.models[runProviderId]) ??
      CLI_DEFAULT_MODEL;
    const runCustomModel = prefs.customModels[runProviderId] ?? "";
    const runEffectiveModel = resolveEffectiveModel(runModelChoice, runCustomModel);
    const runModelSummary = runEffectiveModel ?? "CLI default";
    const runEfforts =
      runProviderId === MLX_LOCAL_PROVIDER_ID ? null : (PROVIDER_EFFORTS[runProviderId] ?? null);
    const runEffort: CopilotEffort | null = runEfforts
      ? (prefs.efforts[runProviderId] ?? runEfforts[Math.min(2, runEfforts.length - 1)].id)
      : null;

    if (runModelChoice === CUSTOM_MODEL && !runCustomModel.trim()) {
      toast("Enter a custom model ID or choose a preset model.", "warn");
      return;
    }
    const originDocKey = threadDocKeyRef.current;

    if (!isProviderAllowedUnderPrivacy(runProviderId, privacyTier)) {
      const errText =
        "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED: Switch provider to local Ollama or Apple Silicon MLX, or relax Privacy Shield in Desktop.";
      updateDocThread(
        originDocKey,
        (cur) => ({
          ...cur,
          turns: [
            ...cur.turns,
            {
              id: `asst-${Date.now().toString(36)}`,
              role: "assistant",
              text: errText,
              provider: runProviderId,
              modelLabel: runModelSummary,
              status: "error",
              privacyTier,
              createdAt: Date.now(),
            },
          ],
        }),
        true,
      );
      toast("Blocked by airgapped_local_only (PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED).", "error");
      return;
    }

    const st = studio.get();
    const d = docStore.doc;
    const baseRevSnapshot = docStore.rev;
    const isAnimateMode = drawerMode === "animate";
    if (isAnimateMode && (!st.hasActiveDoc || Object.keys(d.nodes).length === 0)) {
      toast("Open or build a non-empty figure before animating.", "warn");
      return;
    }

    const hasImageAttachment = /data:image\//i.test(rawText);
    const styleHint =
      st.renderStyle === "editorial"
        ? "Editorial Flat (prefer matte fs_ed_* Nature Reviews icons)"
        : "Studio 3D (shaded fs_studio_* / niaid_* / servier_* icons, or fs_ed_* if editorial flat is requested)";
    const redactStrings = privacyTier !== "open_local_default";
    const contextHeader = st.hasActiveDoc
      ? redactStrings
        ? `Active document: ${d.documentId} (rev ${docStore.rev}) | Preset: ${d.journalPreset} (${d.artboard.widthMm}x${d.artboard.heightMm} mm) | Nodes: ${Object.keys(d.nodes).length} | Style: ${styleHint} | Privacy: ${privacyTier} (titles/layers redacted)`
        : `Active document: ${d.documentId} (rev ${docStore.rev}) | Title: "${d.title}" | Preset: ${d.journalPreset} (${d.artboard.widthMm}x${d.artboard.heightMm} mm) | Layers: ${d.layers.map((l) => l.id).join(", ")} | Nodes: ${Object.keys(d.nodes).length} | Style: ${styleHint}`
      : `Active document: none (Home screen) | Preferred style: ${styleHint} — call create_journal_plate to open a new figure in Studio.`;

    const clampedDur = commitDurationDraft(animDurationDraft);
    const motionBrief: CopilotMotionBrief | null = isAnimateMode
      ? {
          preset: animPreset,
          durationS: clampedDur,
          seamlessLoop: animLoop,
          backdrop: animBackdrop,
          paperTitle: redactStrings ? null : paperTitle.trim() || null,
          doi: redactStrings ? null : paperDoi.trim() || null,
          keyFinding: redactStrings ? null : keyFinding.trim() || null,
        }
      : null;

    const activeScopedPolicy = st.hasActiveDoc ? spatialScopeStore.get().policy : null;
    const { enrichedPrompt, handedOff, fromLabel } = buildMultiTurnPrompt({
      thread: threadRef.current,
      contextHeader,
      userText: rawText,
      nextProvider: runProviderId,
      nextModelLabel: runModelSummary,
      privacyTier,
      scopedPolicy: activeScopedPolicy,
      docForScope: st.hasActiveDoc ? d : null,
    });

    const now = Date.now();
    const userTurn: CopilotChatTurn = {
      id: `user-${now.toString(36)}`,
      role: "user",
      text: rawText,
      privacyTier,
      createdAt: now,
    };
    const handoffTurn: CopilotChatTurn | null = handedOff
      ? {
          id: `handoff-${now.toString(36)}`,
          role: "handoff",
          text: `Handed off context from ${fromLabel} → ${runProviderInfo?.displayName ?? runProviderId} (${runModelSummary})`,
          fromModel: fromLabel ?? undefined,
          toModel: `${runProviderInfo?.displayName ?? runProviderId} (${runModelSummary})`,
          privacyTier,
          createdAt: now,
        }
      : null;

    if (mcpConnected && runtime) {
      const runKey = `copilot-${now.toString(36)}`;
      const assistantTurnId = `asst-${now.toString(36)}`;
      const assistantTurn: CopilotChatTurn = {
        id: assistantTurnId,
        role: "assistant",
        text: "",
        thinking: "",
        tools: [],
        provider: runProviderId,
        modelLabel: runModelSummary,
        effort: runEffort,
        status: "streaming",
        privacyTier,
        createdAt: now + 1,
      };
      activeRequestIdRef.current = runKey;
      activeRunOriginDocRef.current = originDocKey;
      activeUserTurnIdRef.current = userTurn.id;
      activeHandoffTurnIdRef.current = handoffTurn?.id ?? null;
      activeAssistantTurnIdRef.current = assistantTurnId;
      nearBottomRef.current = true;
      setPrompt("");
      setRunning(true);
      setStreamPhase(isAnimateMode ? "Reading scene…" : "Thinking…");
      setLiveActivity({ count: 0, lastTool: isAnimateMode ? "reading scene…" : "connecting…", ok: true });
      setActiveCopilotRunKey(runKey);
      updateDocThread(
        originDocKey,
        (cur) => ({
          ...cur,
          turns: [...cur.turns, ...(handoffTurn ? [handoffTurn] : []), userTurn, assistantTurn],
          lastProvider: runProviderId,
          lastModelLabel: runModelSummary,
        }),
        true,
      );

      const isolateInShadowBranch =
        st.hasActiveDoc && !isAnimateMode && (reviewViaGhostDiff || Boolean(activeScopedPolicy));
      let shadowProposalId: string | null = null;
      let shadowHandedToOverlay = false;
      try {
        if (isolateInShadowBranch) {
          setShadowProposalGuard(d.documentId);
          const shadow = await beginShadowProposal(d.documentId);
          shadowProposalId = shadow?.proposalId ?? null;
        }
        const activeDocJson = st.hasActiveDoc ? encodeCanonical(d) : null;
        const res = await runCopilotPrompt(
          {
            provider: runProviderId,
            prompt: enrichedPrompt,
            model: runEffectiveModel,
            effort: runEffort,
            privacyTier,
            hasImageAttachment,
            activeDocJson,
            activeDocRev: st.hasActiveDoc ? docStore.rev : null,
            mode: isAnimateMode ? "animate" : "build",
            motionBrief,
          },
          runKey,
        );
        const modified = res.modifiedDocs ?? [];
        const baseDocSnapshot = st.hasActiveDoc ? d : null;
        let openedGhostDiff = false;
        setShadowProposalGuard(null);
        for (const ev of modified) {
          if (
            isolateInShadowBranch &&
            baseDocSnapshot &&
            !ev.created &&
            ev.documentId === baseDocSnapshot.documentId
          ) {
            try {
              let proposed = validateDoc(parseStrict(ev.docJson));
              if (activeScopedPolicy) {
                const enforced = enforceScopedRunPolicy(baseDocSnapshot, proposed, activeScopedPolicy);
                proposed = enforced.doc;
                if (!enforced.clean) {
                  toast(
                    `Spatial Scope Lock filtered ${enforced.violations.length} out-of-scope edit(s).`,
                    "warn",
                  );
                }
              }
              const branch = proposalBranchStore.openProposal(baseDocSnapshot, proposed, {
                id: runKey,
                label: `${runProviderInfo?.displayName ?? runProviderId} Proposal`,
                baseRev: baseRevSnapshot,
                shadowProposalId,
              });
              if (branch.report.hunks.length > 0) {
                openedGhostDiff = true;
                shadowHandedToOverlay = true;
                continue;
              }
              // No surviving hunks (e.g., all out-of-scope edits filtered or no-op): rollback shadow branch
              if (shadowProposalId) {
                await discardShadowProposal(shadowProposalId);
                shadowProposalId = null;
              }
              continue;
            } catch {
              // Fall back cleanly if proposed JSON fails strict parse
            }
          }
          applyMcpDocSync(ev, runKey);
        }
        if (shadowProposalId && !shadowHandedToOverlay) {
          if (res.cancelled || res.timedOut || (res.exitCode !== null && res.exitCode !== 0)) {
            await discardShadowProposal(shadowProposalId);
          } else {
            await acceptShadowProposal(shadowProposalId);
          }
          shadowProposalId = null;
        }

        const finalElapsed = Math.max(0, Math.round(performance.now() - activeRunStartRef.current));
        const finalText =
          res.stdout.trim() ||
          res.stderr.trim() ||
          (res.cancelled
            ? "Stopped by user."
            : res.timedOut
              ? "Copilot timed out. Try a faster model or lower effort."
              : `Completed (exit ${res.exitCode ?? "unknown"}).`);
        const finalStatus: CopilotChatTurn["status"] = res.cancelled
          ? "cancelled"
          : res.timedOut || (res.exitCode !== null && res.exitCode !== 0)
            ? "error"
            : "done";

        const createdDoc = modified.find((ev) => ev.created)?.documentId ?? null;
        const finalizeAssistant = (t: CopilotChatTurn): CopilotChatTurn => ({
          ...t,
          text: finalText,
          thinking: res.thinking?.trim() ? res.thinking : t.thinking,
          tools: (t.tools ?? []).map((tl) =>
            tl.status === "running"
              ? { ...tl, status: finalStatus === "done" ? "ok" : "error" }
              : tl,
          ),
          status: finalStatus,
          elapsedMs: finalElapsed,
        });

        if (createdDoc && createdDoc !== originDocKey) {
          // Move ONLY this run's exchange cleanly onto the newly created document tab without
          // copying Tab 1's unrelated history or leaving an orphaned streaming turn on Tab 1!
          const originThread =
            threadDocKeyRef.current === originDocKey
              ? threadRef.current
              : loadCopilotThread(originDocKey);
          const streamedAssistant =
            originThread.turns.find((t) => t.id === assistantTurnId) ?? assistantTurn;
          const exchangeIds = new Set(
            [userTurn.id, assistantTurnId, handoffTurn?.id].filter(Boolean) as string[],
          );
          updateDocThread(
            originDocKey,
            (cur) => ({
              ...cur,
              turns: cur.turns.filter((t) => !exchangeIds.has(t.id)),
            }),
            true,
          );
          const migratedAssistant = finalizeAssistant(streamedAssistant);
          updateDocThread(
            createdDoc,
            (cur) => ({
              ...cur,
              turns: [...cur.turns, userTurn, migratedAssistant],
              lastProvider: runProviderId,
              lastModelLabel: runModelSummary,
            }),
            true,
          );
        } else {
          updateDocThread(
            originDocKey,
            (cur) => ({
              ...cur,
              turns: cur.turns.map((t) => (t.id === assistantTurnId ? finalizeAssistant(t) : t)),
            }),
            true,
          );
        }

        if (res.cancelled) {
          toast("Copilot stopped.");
        } else if (isAnimateMode) {
          if (res.exitCode === 0 && !res.timedOut && modified.length > 0) {
            studio.set({ motionDockOpen: true });
            playbackStore.seek(0);
            toast(`Animation ready for “${docStore.doc.title}” — Motion Timeline opened.`);
          } else if (res.timedOut || (res.exitCode !== null && res.exitCode !== 0)) {
            toast("Copilot Animate run did not produce a valid animation.", "warn");
          }
        } else if (openedGhostDiff) {
          toast("Copilot proposal staged in Ghost Diff Review — inspect and commit in 1 Undo step.");
        } else if (modified.length > 0) {
          const last = modified[modified.length - 1];
          toast(
            last.created
              ? `Copilot created “${docStore.doc.title}” (${Object.keys(docStore.doc.nodes).length} nodes).`
              : `Copilot updated “${docStore.doc.title}” (${Object.keys(docStore.doc.nodes).length} nodes).`,
          );
        }
      } catch (e) {
        if (shadowProposalId && !shadowHandedToOverlay) {
          void discardShadowProposal(shadowProposalId);
          shadowProposalId = null;
        }
        const msg = (e as Error).message;
        updateDocThread(
          originDocKey,
          (cur) => ({
            ...cur,
            turns: cur.turns.map((t) =>
              t.id === assistantTurnId
                ? {
                    ...t,
                    text: msg,
                    status: "error",
                    elapsedMs: Math.round(performance.now() - activeRunStartRef.current),
                  }
                : t,
            ),
          }),
          true,
        );
        toast(msg, "error");
      } finally {
        setShadowProposalGuard(null);
        if (activeRequestIdRef.current === runKey) {
          activeRequestIdRef.current = null;
          activeRunOriginDocRef.current = null;
          activeUserTurnIdRef.current = null;
          activeHandoffTurnIdRef.current = null;
          activeAssistantTurnIdRef.current = null;
          setActiveCopilotRunKey(null);
          setRunning(false);
        }
      }
      return;
    }

    const safeCompactedForBrief =
      threadRef.current.compactedSummary &&
      !shouldRedactHistoryForTier(
        threadRef.current.compactedSummaryTier,
        privacyTier,
        runProviderId,
      )
        ? stripSensitiveHistoryPayloads(threadRef.current.compactedSummary)
        : null;

    const redactCopyBriefImages = privacyTier !== "open_local_default";
    const safeRequestForBrief = redactCopyBriefImages
      ? stripSensitiveHistoryPayloads(rawText).replace(
          /\[image (?:omitted|data redacted)\]/gi,
          "[PRIVACY_PIXEL_REDACTED]",
        )
      : rawText;
    if (redactCopyBriefImages && hasImageAttachment) {
      toast(`Image data URI redacted in Copy Brief under ${privacyTier} (PRIVACY_PIXEL_REDACTED).`, "warn");
    }

    const brief = isAnimateMode
      ? [
          `# FigSmith Scientific Animation Brief (Motion MCP)`,
          `Document: ${d.documentId} | Preset: ${animPreset} (${MOTION_PRESETS[animPreset].widthPx}×${MOTION_PRESETS[animPreset].heightPx}) | Duration: ${clampedDur}s | Loop: ${animLoop ? "Yes" : "No"} | Backdrop: ${animBackdrop}`,
          `Target: ${runProviderInfo?.displayName ?? runProviderId} · model=${runModelSummary}${runEffort ? ` · effort=${runEffort}` : ""} | Privacy: ${privacyTier}`,
          ...(motionBrief?.paperTitle ? [`Paper Title: ${motionBrief.paperTitle}`] : []),
          ...(motionBrief?.doi ? [`DOI: ${motionBrief.doi}`] : []),
          ...(motionBrief?.keyFinding ? [`Key Finding: ${motionBrief.keyFinding}`] : []),
          `Direction: ${safeRequestForBrief}`,
          `Instructions: Call get_scene_summary and list_motion_presets, then configure_motion, add_motion_beat, animate_nodes, and validate_motion without altering the base figure.`,
        ].join("\n")
      : [
          `# FigSmith Semantic Figure Brief (Vetted-Vector MCP)`,
          `Document: ${d.documentId} | Preset: ${d.journalPreset} (${d.artboard.widthMm}×${d.artboard.heightMm} mm) | Privacy: ${privacyTier}`,
          `Target: ${runProviderInfo?.displayName ?? runProviderId} · model=${runModelSummary}${runEffort ? ` · effort=${runEffort}` : ""}`,
          `Nodes currently on canvas: ${Object.keys(d.nodes).length}`,
          ...(safeCompactedForBrief ? [safeCompactedForBrief] : []),
          `Request: ${safeRequestForBrief}`,
          `Instructions: Use FigSmith's 34 vetted-vector MCP tools and run_reviewer_audit before export.`,
        ].join("\n");

    setPrompt("");
    updateDocThread(
      originDocKey,
      (cur) => ({
        ...cur,
        turns: [
          ...cur.turns,
          ...(handoffTurn ? [handoffTurn] : []),
          userTurn,
          {
            id: `brief-${now.toString(36)}`,
            role: "assistant",
            text: brief,
            provider: runProviderId,
            modelLabel: runModelSummary,
            status: "done",
            privacyTier,
            createdAt: now + 1,
          },
        ],
        lastProvider: runProviderId,
        lastModelLabel: runModelSummary,
      }),
      true,
    );
    await copyText(brief);
    toast(
      isAnimateMode
        ? "Animation brief copied — paste into your AI CLI, or click Auto-Animate below."
        : "Semantic brief copied — paste into Claude Code, Codex, Antigravity, Cursor, or Ollama.",
    );
  };

  const applyZeroAiRecipe = (recipeId: MotionRecipeId) => {
    const st = studio.get();
    if (!st.hasActiveDoc || Object.keys(docStore.doc.nodes).length === 0) {
      toast("Open or build a non-empty figure before animating.", "warn");
      return;
    }
    const clampedDur = commitDurationDraft(animDurationDraft);
    const generated = generateMotionRecipe(docStore.doc, recipeId, {
      preset: animPreset,
      durationS: clampedDur,
      backdrop: animBackdrop,
      citation:
        paperTitle.trim() || paperDoi.trim()
          ? { title: paperTitle.trim() || null, doi: paperDoi.trim() || null }
          : docStore.doc.motion?.citation ?? null,
    });
    const res = docStore.commit([{ op: "motion", motion: generated }], `Auto-Animate (${recipeId})`);
    if (res.ok) {
      studio.set({ view: "studio", motionDockOpen: true, motionSelectedBeatId: generated.beats[0]?.id ?? null });
      playbackStore.configure(generated.durationS, MOTION_PRESETS[generated.preset].fps, generated.seamlessLoop);
      playbackStore.seek(0);
      toast(`Generated ${generated.beats.length} beats & ${generated.tracks.length} tracks offline.`);
    } else {
      toast(`Auto-Animate failed: ${res.error}`, "error");
    }
  };

  const tiers: { id: PrivacyTier; label: string; desc: string }[] = [
    { id: "open_local_default", label: "Open Local", desc: "Localhost + approved host; zero telemetry" },
    { id: "metrics_only_redaction", label: "Metrics Only", desc: "Blocks previews with PRIVACY_PIXEL_REDACTED" },
    { id: "airgapped_local_only", label: "Air-Gapped", desc: "Local Ollama & Apple Silicon MLX only; blocks cloud CLIs" },
  ];

  const badgeLabel = !env.isTauri ? "Copy brief only" : mcpConnected ? "MCP connected" : "MCP disconnected";
  const authStatus = activeProvider?.authStatus ?? "unknown";
  const isConnectedAuth = authStatus === "signed_in" || authStatus === "local_running";
  const installHint = PROVIDER_INSTALL_HINTS[selectedProvider];
  const isSigningInThis = Boolean(signingInMap[selectedProvider]);
  const activeAuthBanner = authBanners[selectedProvider] ?? null;
  const activeAuthSafeUrl = safeHttpsUrl(activeAuthBanner?.authUrl);

  return (
    <aside
      className={mode === "dock" ? "dock right ai-dock" : "center-sheet ai-dock"}
      role={mode === "sheet" ? "dialog" : "complementary"}
      aria-label="Copilot"
      data-testid="personal-ai-drawer"
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          if (document.querySelector('[data-picker-open="true"]')) return;
          e.preventDefault();
          e.stopPropagation();
          closeDrawer();
        }
      }}
    >
      <div className="ai-header">
        {drawerMode === "animate" ? <Clapperboard size={15} className="accent" /> : <Terminal size={15} />}
        <strong className="grow truncate">Copilot &amp; MCP</strong>
        {running && (
          <span className="ai-working-pill" data-testid="ai-working-pill">
            <span className="ai-working-dot" aria-hidden="true" />
            Working · {(elapsedMs / 1000).toFixed(1)}s
          </span>
        )}
        <span className={`tag ${mcpConnected ? "green" : ""}`} data-testid="mcp-bridge-badge">
          {badgeLabel}
        </span>
        <button type="button" className="icon sm" aria-label="Close Copilot" onClick={closeDrawer}>
          <X size={14} />
        </button>
      </div>

      <div className="ai-byoa-strip" data-testid="ai-byoa-subtitle">
        <span className="led on" aria-hidden="true" />
        <span className="truncate">Your CLI subscription · $0 FigSmith AI fees</span>
      </div>

      <div className="dock-body scroll">
        <div className="ai-mode-bar">
          <div className="segment ai-mode-tabs" role="tablist" aria-label="Copilot mode" data-testid="ai-mode-tabs">
            <button
              type="button"
              role="tab"
              aria-selected={drawerMode === "build"}
              data-testid="ai-mode-build"
              className={drawerMode === "build" ? "active" : ""}
              onClick={() => studio.set({ aiDrawerMode: "build" })}
            >
              Build Figure
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={drawerMode === "animate"}
              data-testid="ai-mode-animate"
              className={drawerMode === "animate" ? "active" : ""}
              onClick={() => studio.set({ aiDrawerMode: "animate" })}
            >
              <Sparkles size={11} />
              Animate Figure
            </button>
          </div>
        </div>

        <section className="insp-section">
          <h4 style={{ marginBottom: 6 }}>Provider</h4>
          <Picker
            id="ai-provider-select"
            ariaLabel="Personal AI provider"
            value={selectedProvider}
            options={providerOptions}
            onChange={(nextProvider) => updatePrefs((cur) => ({ ...cur, provider: nextProvider }))}
          />

          {env.isTauri && (
            <div className="ai-auth-strip" data-testid="ai-auth-strip">
              <div className="ai-auth-row">
                <span
                  className={`ai-auth-dot ${isConnectedAuth ? "connected" : authStatus === "signed_out" || authStatus === "local_stopped" ? "warn" : ""}`}
                  aria-hidden="true"
                />
                <span className="ai-auth-label grow truncate">
                  {isConnectedAuth
                    ? `Connected · ${activeProvider?.authLabel ?? activeProvider?.displayName}`
                    : authStatus === "signed_out"
                      ? `Not signed in to ${activeProvider?.displayName}`
                      : authStatus === "local_stopped"
                        ? selectedProvider === MLX_LOCAL_PROVIDER_ID
                          ? "MLX server stopped (127.0.0.1:8080)"
                          : "Ollama installed · daemon stopped"
                        : authStatus === "not_installed"
                          ? `${activeProvider?.displayName} CLI not installed`
                          : activeProvider?.available
                            ? `${activeProvider.displayName} detected`
                            : "Checking local CLIs…"}
                </span>

                {authStatus === "signed_out" && activeProvider?.canSignIn && !cloudBlockedByAirgap && (
                  isSigningInThis ? (
                    <button
                      type="button"
                      className="secondary xs"
                      data-testid="ai-signin-cancel-btn"
                      onClick={() => void handleCancelSignIn(selectedProvider)}
                    >
                      Cancel
                    </button>
                  ) : (
                    <button
                      type="button"
                      className="primary xs"
                      data-testid="ai-signin-btn"
                      onClick={() => void handleSignIn(selectedProvider)}
                    >
                      <LogIn size={11} />
                      {installHint.signInLabel}
                    </button>
                  )
                )}

                {authStatus === "not_installed" && (
                  <button
                    type="button"
                    className="secondary xs"
                    data-testid="ai-install-copy-btn"
                    title={installHint.cmd}
                    onClick={() => void copySnippet(`install-${selectedProvider}`, installHint.cmd, `${activeProvider?.displayName} install command`)}
                  >
                    {copiedId === `install-${selectedProvider}` ? <Check size={11} /> : <ClipboardCopy size={11} />}
                    Install cmd
                  </button>
                )}

                <button
                  type="button"
                  className="icon xs"
                  aria-label="Refresh provider sign-in status"
                  title="Refresh CLI & sign-in status"
                  disabled={refreshingProviders}
                  onClick={() => void refreshProviders(false)}
                >
                  <RefreshCw size={11} className={refreshingProviders ? "ai-spin" : undefined} />
                </button>
              </div>

              {activeAuthBanner && (
                <div className="ai-auth-banner" role="status">
                  <span className="ai-auth-banner-msg grow">{activeAuthBanner.message}</span>
                  {activeAuthSafeUrl && (
                    <a
                      href={activeAuthSafeUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="ai-auth-link"
                    >
                      Open link <ExternalLink size={10} />
                    </a>
                  )}
                </div>
              )}
            </div>
          )}

          <h4 style={{ marginTop: 12, marginBottom: 6 }}>Model</h4>
          <Picker
            id="ai-model-select"
            triggerTestId="ai-model-picker"
            ariaLabel="Personal AI model"
            value={selectedModelChoice}
            options={modelOptions}
            onChange={(val) =>
              updatePrefs((cur) => ({
                ...cur,
                models: { ...cur.models, [selectedProvider]: val },
              }))
            }
          />
          {selectedModelChoice === CUSTOM_MODEL && (
            <input
              type="text"
              className="ai-custom-model"
              data-testid="ai-custom-model-input"
              aria-label="Custom model identifier"
              value={customModelValue}
              placeholder="e.g. claude-opus-5-5, claude-mythos-5-2[1m], or gpt-6.3-astra"
              style={{
                width: "100%",
                marginTop: 6,
                height: 30,
                padding: "0 9px",
                borderRadius: 5,
                border: "1px solid var(--line)",
                background: "var(--lift)",
                color: "var(--text)",
                fontSize: 12,
                fontFamily: "var(--mono)",
              }}
              onKeyDown={(e) => e.stopPropagation()}
              onChange={(e) =>
                updatePrefs((cur) => ({
                  ...cur,
                  customModels: { ...cur.customModels, [selectedProvider]: e.target.value },
                }))
              }
            />
          )}
          {showClaude56Hint && (
            <div
              data-testid="ai-claude-56-hint"
              style={{
                marginTop: 6,
                padding: "6px 8px",
                borderRadius: 5,
                border: "1px solid var(--line)",
                background: "var(--lift)",
                fontSize: 11,
                lineHeight: 1.4,
                color: "var(--muted)",
                display: "flex",
                flexDirection: "column",
                gap: 5,
              }}
            >
              <span>
                Note: Claude 5.6 (and latest aliases) can trigger extra warnings on routine biology or chemistry prompts.
              </span>
              <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="btn-quiet"
                  style={{ fontSize: 11, padding: "2px 7px", height: "auto" }}
                  onClick={() =>
                    updatePrefs((cur) => ({
                      ...cur,
                      models: { ...cur.models, claude: "claude-sonnet-5-5" },
                    }))
                  }
                >
                  Use Sonnet 5.5
                </button>
                <button
                  type="button"
                  className="btn-quiet"
                  style={{ fontSize: 11, padding: "2px 7px", height: "auto" }}
                  onClick={() =>
                    updatePrefs((cur) => ({
                      ...cur,
                      models: { ...cur.models, claude: "claude-opus-5-5" },
                    }))
                  }
                >
                  Use Opus 5.5
                </button>
              </div>
            </div>
          )}

          {effortChoices && (
            <>
              <h4 style={{ marginTop: 12, marginBottom: 6 }}>Reasoning effort</h4>
              <div className="segment" role="radiogroup" aria-label="Reasoning effort" data-testid="ai-effort-segment">
                {effortChoices.map((eff) => (
                  <button
                    key={eff.id}
                    type="button"
                    role="radio"
                    aria-checked={selectedEffort === eff.id}
                    data-testid={`ai-effort-${eff.id}`}
                    className={selectedEffort === eff.id ? "active" : ""}
                    onClick={() =>
                      updatePrefs((cur) => ({
                        ...cur,
                        efforts: { ...cur.efforts, [selectedProvider]: eff.id },
                      }))
                    }
                  >
                    {eff.label}
                  </button>
                ))}
              </div>
            </>
          )}

          <h4 style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 14, marginBottom: 6 }}>
            <Shield size={12} /> Privacy Shield (R-18)
          </h4>
          <div className="segment" role="radiogroup" aria-label="Privacy Shield tier">
            {tiers.map((t) => (
              <button
                key={t.id}
                type="button"
                role="radio"
                aria-checked={privacyTier === t.id}
                className={privacyTier === t.id ? "active" : ""}
                title={t.desc}
                onClick={() => void A.updatePrivacyTier(t.id)}
              >
                {t.label}
              </button>
            ))}
          </div>
          <small style={{ marginTop: 4 }}>{tiers.find((t) => t.id === privacyTier)?.desc}</small>

          {cloudBlockedByAirgap && (
            <small className="danger" style={{ marginTop: 8 }}>
              <code>PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED</code>: Air-Gapped mode allows local Ollama &amp; Apple Silicon MLX only.
            </small>
          )}

          {/* V4 Track B: Shadow ProposalBranch Review toggle + active Spatial Scope Lock pill */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              marginTop: 10,
              flexWrap: "wrap",
            }}
          >
            <button
              type="button"
              className={`secondary xs ${reviewViaGhostDiff ? "active" : ""}`}
              aria-pressed={reviewViaGhostDiff}
              data-testid="ai-ghost-diff-toggle"
              title="Stage Copilot modifications into a Shadow ProposalBranch Ghost Diff review before committing"
              onClick={() => setReviewViaGhostDiff((v) => !v)}
            >
              <GitCompare size={11} />
              Ghost Diff Review: {reviewViaGhostDiff ? "On" : "Off"}
            </button>
            {proposalBranchUi.branch && (
              <span className="tag" data-testid="ai-active-branch-badge" style={{ fontSize: 10.5 }}>
                {proposalBranchUi.branch.acceptedHunkIds.length}/{proposalBranchUi.branch.report.hunks.length} hunks staged
              </span>
            )}
          </div>

          {spatialScope.policy && spatialScope.region && (
            <div
              data-testid="ai-spatial-scope-banner"
              style={{
                marginTop: 8,
                padding: "6px 8px",
                borderRadius: 6,
                border: "1px solid rgba(16, 185, 129, 0.4)",
                background: "rgba(16, 185, 129, 0.08)",
                display: "flex",
                alignItems: "center",
                gap: 6,
                fontSize: 11,
              }}
            >
              <Lasso size={12} style={{ color: "#10B981", flexShrink: 0 }} />
              <span className="grow truncate">
                Scoped: <strong>{spatialScope.policy.editableNodeIds.length}</strong> editable ·{" "}
                {spatialScope.policy.lockedNodeIds.length} locked
              </span>
              <button
                type="button"
                className="icon xs"
                aria-label="Clear spatial scope lock"
                onClick={() => spatialScopeStore.clearRegion()}
              >
                <X size={11} />
              </button>
            </div>
          )}

          {drawerMode === "animate" && (
            <div className="ai-animate-brief" data-testid="ai-animate-brief">
              <h4 style={{ marginTop: 14, marginBottom: 6 }}>Animation format &amp; timing</h4>
              <Picker
                ariaLabel="Animation format preset"
                triggerTestId="ai-animate-preset-picker"
                value={animPreset}
                options={animPresetOptions}
                onChange={(nextP) => {
                  const defDur = MOTION_PRESETS[nextP].defaultDurationS;
                  setAnimPreset(nextP);
                  setAnimDurationS(defDur);
                  setAnimDurationDraft(String(defDur));
                  setAnimBackdrop(MOTION_PRESETS[nextP].defaultBackdrop);
                }}
              />
              <div className="row" style={{ marginTop: 8, gap: 6 }}>
                <label className="field grow">
                  <span className="k">Dur</span>
                  <input
                    type="number"
                    min={1}
                    max={120}
                    step="any"
                    aria-label="Animation duration seconds"
                    data-testid="ai-animate-duration"
                    value={animDurationDraft}
                    onKeyDown={(e) => {
                      e.stopPropagation();
                      if (e.key === "Enter") {
                        commitDurationDraft(animDurationDraft);
                        (e.target as HTMLInputElement).blur();
                      }
                    }}
                    onChange={(e) => setAnimDurationDraft(e.target.value)}
                    onBlur={() => commitDurationDraft(animDurationDraft)}
                  />
                  <span className="u">s</span>
                </label>
                <button
                  type="button"
                  className={`secondary xs ${animLoop ? "active" : ""}`}
                  aria-pressed={animLoop}
                  data-testid="ai-animate-loop-btn"
                  onClick={() => setAnimLoop((v) => !v)}
                >
                  <Repeat size={11} />
                  Loop
                </button>
              </div>

              <div className="stack" style={{ gap: 6, marginTop: 10 }}>
                <input
                  type="text"
                  className="ai-brief-input"
                  aria-label="Paper title (optional)"
                  data-testid="ai-animate-paper-title"
                  placeholder="Paper title (optional credit footer)"
                  value={paperTitle}
                  onKeyDown={(e) => e.stopPropagation()}
                  onChange={(e) => setPaperTitle(e.target.value)}
                />
                <input
                  type="text"
                  className="ai-brief-input"
                  aria-label="DOI (optional)"
                  data-testid="ai-animate-doi"
                  placeholder="DOI (optional, e.g. 10.1038/...)"
                  value={paperDoi}
                  onKeyDown={(e) => e.stopPropagation()}
                  onChange={(e) => setPaperDoi(e.target.value)}
                />
                <input
                  type="text"
                  className="ai-brief-input"
                  aria-label="Key finding (approved scientific wording)"
                  data-testid="ai-animate-key-finding"
                  placeholder="Key finding (optional approved wording)"
                  value={keyFinding}
                  onKeyDown={(e) => e.stopPropagation()}
                  onChange={(e) => setKeyFinding(e.target.value)}
                />
              </div>

              <div className="ai-motion-chips" style={{ marginTop: 10 }}>
                {ANIMATE_PROMPT_CHIPS.map((chip) => (
                  <button
                    key={chip.id}
                    type="button"
                    className="filter-pill"
                    data-testid={`ai-motion-chip-${chip.id}`}
                    onClick={() => setPrompt(chip.prompt)}
                  >
                    {chip.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {thread.turns.length > 0 && (
            <div className="ai-thread-section" style={{ marginTop: 14 }}>
              <div className="ai-context-bar" data-testid="ai-context-bar">
                <span className="mono ai-ctx-pill" title={`Estimated ~${contextUsage.tokens} context tokens (${contextUsage.pct}% of soft handoff budget)`}>
                  ~{formatTokenCount(contextUsage.tokens)} tok{thread.compactedTurnCount > 0 ? ` · ${thread.compactedTurnCount} compacted` : ""}
                </span>
                <div className="grow" />
                <button
                  type="button"
                  className={`secondary xs${contextUsage.shouldSuggestCompact ? " ai-compact-suggest" : ""}`}
                  data-testid="ai-compact-btn"
                  disabled={running}
                  title="Compact older turns into a dense handoff summary (/compact)"
                  onClick={handleCompactThread}
                >
                  <Minimize2 size={11} />
                  Compact
                </button>
                <button
                  type="button"
                  className="icon xs"
                  data-testid="ai-clear-chat-btn"
                  disabled={running}
                  aria-label="Clear chat thread"
                  title="Start fresh thread (/clear)"
                  onClick={handleClearThread}
                >
                  <Trash2 size={11} />
                </button>
              </div>

              <div
                className="ai-chat-thread"
                ref={threadScrollRef}
                data-testid="ai-chat-thread"
                onScroll={(e) => {
                  const el = e.currentTarget;
                  nearBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
                }}
              >
                {thread.turns.map((turn) => {
                  if (turn.role === "compact") {
                    return thread.compactedSummary ? (
                      <details key={turn.id} className="ai-compact-details" data-testid="ai-compact-pill">
                        <summary className="ai-divider-pill ai-divider-compact">
                          <Minimize2 size={10} />
                          <span>{turn.text}</span>
                        </summary>
                        <pre className="ai-thinking-body">{thread.compactedSummary}</pre>
                      </details>
                    ) : (
                      <div key={turn.id} className="ai-divider-pill ai-divider-compact" data-testid="ai-compact-pill">
                        <Minimize2 size={10} />
                        <span>{turn.text}</span>
                      </div>
                    );
                  }
                  if (turn.role === "handoff") {
                    return (
                      <div key={turn.id} className="ai-divider-pill ai-divider-handoff" data-testid="ai-handoff-pill">
                        <ArrowRightLeft size={10} />
                        <span>{turn.text}</span>
                      </div>
                    );
                  }
                  if (turn.role === "user") {
                    return (
                      <div key={turn.id} className="ai-turn-user">
                        <div className="ai-turn-user-bubble">{turn.text}</div>
                      </div>
                    );
                  }
                  const isTurnStreaming = turn.status === "streaming";
                  const isLatest = turn.id === latestAssistantTurnId;
                  const hasThinking = Boolean(turn.thinking && turn.thinking.trim().length > 0);
                  const hasTools = Boolean(turn.tools && turn.tools.length > 0);
                  return (
                    <div key={turn.id} className={`ai-turn-assistant${isTurnStreaming ? " streaming" : ""}`}>
                      <div className="ai-turn-meta">
                        <span className="ai-turn-model mono truncate">
                          {turn.provider ? `${turn.provider} · ` : ""}
                          {turn.modelLabel ?? "Copilot"}
                        </span>
                        {turn.elapsedMs !== undefined && !isTurnStreaming && (
                          <span className="mono muted">{(turn.elapsedMs / 1000).toFixed(1)}s</span>
                        )}
                        {turn.status === "cancelled" && <span className="tag">Stopped</span>}
                        {turn.status === "error" && <span className="tag">Warning</span>}
                      </div>

                      {hasThinking && (
                        <ThinkingDisclosure
                          thinking={turn.thinking!}
                          isStreaming={isTurnStreaming}
                          hasAnswerText={Boolean(turn.text)}
                        />
                      )}

                      {hasTools && (
                        <div className="ai-tool-pills" data-testid="ai-tool-pills">
                          {turn.tools!.map((tl) => (
                            <span
                              key={tl.id}
                              className={`ai-tool-pill ${tl.status}`}
                              title={`${tl.tool} (${tl.status})`}
                            >
                              <Wrench size={10} />
                              <span className="mono">{tl.tool}</span>
                              {tl.status === "ok" && <Check size={10} />}
                              {tl.status === "running" && <span className="ai-tool-pulse" />}
                            </span>
                          ))}
                        </div>
                      )}

                      {(turn.text || isTurnStreaming) && (
                        <pre
                          className={`ai-output${isTurnStreaming ? " ai-output-streaming" : ""}`}
                          data-testid={isLatest ? "ai-copilot-output" : undefined}
                        >
                          {turn.text || (isTurnStreaming ? "" : "Done.")}
                          {isTurnStreaming && <span className="ai-stream-cursor" aria-hidden="true" />}
                        </pre>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {pendingModelHandoff && (
            <div className="ai-handoff-preview" data-testid="ai-handoff-preview">
              <ArrowRightLeft size={11} />
              <span className="truncate">
                Next send hands off context → <strong>{activeProvider?.displayName}</strong> ({modelSummary})
              </span>
            </div>
          )}

          {drawerMode === "build" && (
            <div style={{ marginTop: 12 }} data-testid="ai-slash-recipe-shelf">
              <div style={{ fontSize: 10.5, color: "var(--muted)", marginBottom: 5 }}>
                Slash Domain Recipes (1-click insert)
              </div>
              <div className="ai-motion-chips" style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                {SLASH_DOMAIN_RECIPES.map((recipe) => (
                  <button
                    key={recipe.command}
                    type="button"
                    className="filter-pill"
                    data-testid={`ai-recipe-${recipe.command.slice(1)}`}
                    title={recipe.summary}
                    onClick={() => {
                      setPrompt((cur) => (cur.trim() ? `${cur.trim()}\n\n${recipe.prompt}` : recipe.prompt));
                      requestAnimationFrame(() => promptRef.current?.focus());
                    }}
                  >
                    <span className="mono">{recipe.command}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <label className="field-label" htmlFor="ai-prompt-textarea" style={{ display: "block", marginTop: 12, marginBottom: 6 }}>
            {drawerMode === "animate" ? "Animation direction" : "Figure prompt"}
          </label>
          <textarea
            ref={promptRef}
            id="ai-prompt-textarea"
            aria-label={drawerMode === "animate" ? "Personal AI animation prompt" : "Personal AI figure prompt"}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder={
              drawerMode === "animate"
                ? `Describe how to animate "${snap.doc.title}" (e.g. "Start with full overview, zoom into receptor binding, draw +P signaling arrows, finish with credits")…`
                : `Ask ${activeProvider?.displayName ?? "Copilot"} to build or refine ${snap.doc.journalPreset}… (supports /compact, /handoff codex, /clear)`
            }
            rows={4}
            className="ai-textarea"
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                e.preventDefault();
                e.stopPropagation();
                closeDrawer();
                return;
              }
              e.stopPropagation();
              if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                e.preventDefault();
                if (!running && !activeRequestIdRef.current) {
                  void handleRunPrompt();
                }
              }
            }}
          />
          <div className="row" style={{ marginTop: 10 }}>
            <small className="grow mono truncate" title={`${activeProvider?.displayName} · ${modelSummary}${selectedEffort ? ` · ${selectedEffort}` : ""}`}>
              {modelSummary}
              {selectedEffort ? ` · ${selectedEffort}` : ""} · {drawerMode === "animate" ? animPreset : snap.doc.journalPreset}
            </small>
            {drawerMode === "animate" && (
              <button
                type="button"
                className="secondary sm"
                data-testid="ai-animate-zero-ai-btn"
                disabled={!hasActiveDoc || Object.keys(snap.doc.nodes).length === 0}
                title={
                  hasActiveDoc && Object.keys(snap.doc.nodes).length > 0
                    ? "Generate instant deterministic animation offline (no AI)"
                    : "Open a non-empty figure first"
                }
                onClick={() => applyZeroAiRecipe(animLoop ? "loop" : "pathway")}
              >
                <Wand2 size={12} />
                Auto
              </button>
            )}
            {running ? (
              <button
                type="button"
                className="secondary sm"
                data-testid="ai-stop-btn"
                onClick={() => void handleStopRun()}
              >
                <Square size={11} />
                Stop
              </button>
            ) : (
              <button
                type="button"
                className="primary sm"
                disabled={!prompt.trim() || cloudBlockedByAirgap || customMissing}
                onClick={() => void handleRunPrompt()}
              >
                <Send size={12} />
                {mcpConnected
                  ? drawerMode === "animate"
                    ? "Animate"
                    : "Run Copilot"
                  : "Copy Brief"}
              </button>
            )}
          </div>
          {running && (
            <div className="ai-thinking-bar" role="status" aria-live="polite" data-testid="ai-live-activity">
              <span className="ai-thinking-dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
              <span className="ai-thinking-phase truncate">
                <strong>{activeProvider?.displayName ?? selectedProvider}</strong> · {streamPhase}
                {liveActivity && liveActivity.count > 0
                  ? ` · ${liveActivity.count} MCP ${liveActivity.count === 1 ? "call" : "calls"}`
                  : ""}
              </span>
              <span className="ai-thinking-timer mono">{(elapsedMs / 1000).toFixed(1)}s</span>
            </div>
          )}
        </section>

        <section className="insp-section">
          <details className="qc-details" data-testid="ai-setup-disclosure">
            <summary>CLI &amp; MCP host setup (Claude, Codex, Cursor, Ollama)</summary>
            <small style={{ marginBottom: 8 }}>
              Bring your own local agent CLI — zero extra API keys, 34 vetted-vector MCP tools (including 6 Motion tools).
            </small>
            <div className="card" style={{ padding: "6px 8px", display: "flex", alignItems: "center", gap: 6 }}>
              <code className="grow truncate" title={INSTALL_CMD}>
                {INSTALL_CMD}
              </code>
              <button
                type="button"
                className="secondary xs"
                onClick={() => void copySnippet("install-all", INSTALL_CMD, "install-agent command")}
              >
                {copiedId === "install-all" ? <Check size={12} /> : <ClipboardCopy size={12} />}
                Copy
              </button>
            </div>
            <div className="grid2" style={{ marginTop: 8 }}>
              {CHAT_PLUGINS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  className="secondary"
                  style={{ flexDirection: "column", alignItems: "flex-start", gap: 2, padding: "7px 9px" }}
                  title={`${p.path} — ${p.snippet}`}
                  onClick={() => void copySnippet(p.id, p.snippet, `${p.name} setup`)}
                >
                  <strong style={{ fontSize: 12 }}>{p.name}</strong>
                  <small className="mono truncate" style={{ width: "100%" }}>
                    {copiedId === p.id ? "Copied!" : p.path}
                  </small>
                </button>
              ))}
            </div>
          </details>
        </section>
      </div>
    </aside>
  );
}
