// Personal AI Copilot & MCP Hub — Pixelogy monochrome obsidian craft (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §2).
// Supports both Build Figure and Animate Figure modes using the user's own AI CLI subscription ($0 FigSmith AI fees).
import { Check, Clapperboard, ClipboardCopy, Repeat, Send, Shield, Sparkles, Terminal, Wand2, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  copyText,
  detectCopilotProviders,
  env,
  getDesktopRuntimeInfo,
  listenTauriEvent,
  runCopilotPrompt,
  type CopilotEffort,
  type CopilotMotionBrief,
  type CopilotProviderId,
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
import { encodeCanonical } from "../scene/canonical";
import * as A from "../state/actions";
import {
  applyMcpDocSync,
  docStore,
  setActiveCopilotRunKey,
  studio,
  toast,
  useDoc,
  useStudio,
} from "../state/studio";
import { Picker, type PickerOption } from "./Picker";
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

const INSTALL_CMD = "npx @figsmith/cli install-agent --host all";

const CHAT_PLUGINS: { id: string; name: string; path: string; snippet: string }[] = [
  { id: "claude-code", name: "Claude Code", path: ".claude-plugin/plugin.json", snippet: "npx @figsmith/cli install-agent --host claude-code" },
  { id: "codex", name: "Codex", path: "plugins/antigravity-codex/README.md", snippet: "npx @figsmith/cli install-agent --host codex" },
  { id: "antigravity", name: "Antigravity", path: "plugins/antigravity-codex/README.md", snippet: "npx @figsmith/cli install-agent --host antigravity" },
  { id: "cursor", name: "Cursor", path: "plugins/cursor/mcp.json", snippet: "npx @figsmith/cli install-agent --host cursor" },
  { id: "gemini-cli", name: "Gemini CLI", path: "plugins/gemini-cli/gemini-extension.json", snippet: "npx @figsmith/cli install-agent --host gemini-cli" },
  { id: "ollama", name: "Ollama (Air-Gap)", path: "plugins/ollama/mcp-bridge.json", snippet: "FIGSMITH_PRIVACY_TIER=airgapped_local_only figsmith mcp stdio" },
];

const DEFAULT_PROVIDERS: CopilotProviderInfo[] = [
  { provider: "claude", displayName: "Claude Code", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null },
  { provider: "codex", displayName: "Codex CLI", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null },
  { provider: "gemini", displayName: "Gemini CLI", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null },
  { provider: "ollama", displayName: "Ollama (Local)", localOnly: true, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null },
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

export function PersonalAiDrawer({ mode = "dock" }: { mode?: "dock" | "sheet" }) {
  const open = useStudio((s) => s.aiDrawerOpen);
  const drawerMode = useStudio((s) => s.aiDrawerMode);
  const aiAnimatePrefill = useStudio((s) => s.aiAnimatePrefill);
  const hasActiveDoc = useStudio((s) => s.hasActiveDoc);
  const privacyTier = useStudio((s) => s.privacyTier);
  const snap = useDoc();
  const [runtime, setRuntime] = useState<DesktopRuntimeInfo | null>(null);
  const [mcpConnected, setMcpConnected] = useState(false);
  const [providers, setProviders] = useState<CopilotProviderInfo[]>(DEFAULT_PROVIDERS);
  const [prefs, setPrefs] = useState<CopilotPrefs>(() => loadCopilotPrefs());
  const [prompt, setPrompt] = useState("");
  const [running, setRunning] = useState(false);
  const [streamPhase, setStreamPhase] = useState<string>("Thinking…");
  const [elapsedMs, setElapsedMs] = useState<number>(0);
  const [liveActivity, setLiveActivity] = useState<{ count: number; lastTool: string; ok: boolean } | null>(null);
  const [output, setOutput] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const activeRequestIdRef = useRef<string | null>(null);
  const outputRef = useRef<HTMLPreElement | null>(null);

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

  // Reset per-document Animate brief, stale output, and stale auto-prefilled prompt on tab switch
  useEffect(() => {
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
    setOutput(null);
    setLiveActivity(null);
    if (!studio.get().aiAnimatePrefill) {
      setPrompt("");
    }
  }, [snap.doc.documentId]);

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
      Number.isFinite(parsed) && raw.trim() !== "" ? Math.round(Math.max(1, Math.min(120, parsed)) * 1000) / 1000 : animDurationS;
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

  const updatePrefs = useCallback((updater: (cur: CopilotPrefs) => CopilotPrefs) => {
    setPrefs((cur) => {
      const next = updater(cur);
      saveCopilotPrefs(next);
      return next;
    });
  }, []);

  const closeDrawer = useCallback(() => {
    studio.set({ aiDrawerOpen: false });
    requestAnimationFrame(() => document.getElementById("personal-ai-trigger")?.focus());
  }, []);

  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    void (async () => {
      const [rt, report] = await Promise.all([getDesktopRuntimeInfo(), detectCopilotProviders()]);
      if (cancelled) return;
      setRuntime(rt);
      const verified = env.isTauri && rt !== null && Boolean(rt.mcpHttpUrl) && rt.port > 0 && report !== null;
      setMcpConnected(verified);
      if (report && report.providers.length > 0) {
        setProviders(report.providers);
        setPrefs((cur) => {
          const curInfo = report.providers.find((p) => p.provider === cur.provider);
          if (curInfo && curInfo.available && curInfo.allowedUnderPrivacy) return cur;
          const firstAllowed =
            report.providers.find((p) => p.available && p.allowedUnderPrivacy) ??
            report.providers.find((p) => p.allowedUnderPrivacy) ??
            report.providers[0];
          if (!firstAllowed || firstAllowed.provider === cur.provider) return cur;
          const next = { ...cur, provider: firstAllowed.provider };
          saveCopilotPrefs(next);
          return next;
        });
      } else {
        setProviders(
          DEFAULT_PROVIDERS.map((p) => ({
            ...p,
            allowedUnderPrivacy: privacyTier !== "airgapped_local_only" || p.localOnly,
            blockedReason:
              privacyTier === "airgapped_local_only" && !p.localOnly ? "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED" : null,
          })),
        );
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, privacyTier]);

  useEffect(() => {
    if (!open || !env.isTauri) return;
    const stopMcp = listenTauriEvent<McpToolActivityEvent>("figsmith:mcp-tool-activity", (ev) => {
      setLiveActivity((cur) => ({
        count: (cur?.count ?? 0) + 1,
        lastTool: ev.tool,
        ok: ev.ok,
      }));
      setStreamPhase(`Running ${ev.tool}…`);
    });
    const stopStream = listenTauriEvent<CopilotStreamEvent>("figsmith:copilot-stream", (ev) => {
      if (!activeRequestIdRef.current || ev.requestId !== activeRequestIdRef.current) return;
      if (ev.kind === "status" && ev.phase) {
        setStreamPhase(ev.phase);
      } else if (ev.kind === "tool_start") {
        const label = ev.tool ? `Running ${ev.tool}…` : (ev.phase ?? "Running tool…");
        setStreamPhase(label);
        if (ev.tool) {
          setLiveActivity((cur) => ({
            count: cur?.count ?? 0,
            lastTool: ev.tool!,
            ok: true,
          }));
        }
      } else if (ev.kind === "delta" && ev.text) {
        setStreamPhase("Responding…");
        setOutput((cur) => (cur ?? "") + ev.text);
      }
    });
    return () => {
      stopMcp();
      stopStream();
    };
  }, [open]);

  useEffect(() => {
    if (!running) {
      setElapsedMs(0);
      return;
    }
    const started = performance.now();
    setElapsedMs(0);
    const id = window.setInterval(() => {
      setElapsedMs(Math.max(0, performance.now() - started));
    }, 100);
    return () => window.clearInterval(id);
  }, [running]);

  useEffect(() => {
    if (running && outputRef.current) {
      outputRef.current.scrollTop = outputRef.current.scrollHeight;
    }
  }, [output, running]);

  const providerOptions = useMemo<PickerOption<CopilotProviderId>[]>(
    () =>
      providers.map((p) => ({
        value: p.provider,
        label: p.displayName,
        badge: p.available ? "Installed" : !p.allowedUnderPrivacy ? "Blocked" : p.localOnly ? "Local" : undefined,
        subtitle: !p.allowedUnderPrivacy ? "Blocked in Air-Gapped mode" : undefined,
      })),
    [providers],
  );

  const activeProvider = providers.find((p) => p.provider === selectedProvider) ?? providers[0];

  const modelOptions = useMemo<PickerOption<string>[]>(
    () => buildModelOptions(selectedProvider, activeProvider?.detectedModels),
    [selectedProvider, activeProvider],
  );

  const selectedModelChoice =
    prefs.models[selectedProvider] ??
    modelOptions[0]?.value ??
    DEFAULT_PREFS.models[selectedProvider] ??
    CLI_DEFAULT_MODEL;
  const customModelValue = prefs.customModels[selectedProvider] ?? "";
  const effectiveModel = resolveEffectiveModel(selectedModelChoice, customModelValue);
  const showClaude56Hint = isClaude56OrRollingSelection(
    selectedProvider,
    selectedModelChoice,
    customModelValue,
  );

  const effortChoices = PROVIDER_EFFORTS[selectedProvider] ?? null;
  const selectedEffort: CopilotEffort | null = effortChoices
    ? (prefs.efforts[selectedProvider] ?? effortChoices[Math.min(2, effortChoices.length - 1)].id)
    : null;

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

  const cloudBlockedByAirgap = privacyTier === "airgapped_local_only" && !activeProvider?.localOnly;
  const customMissing = selectedModelChoice === CUSTOM_MODEL && !customModelValue.trim();

  const handleRunPrompt = async () => {
    const text = prompt.trim();
    if (!text) return;
    if (customMissing) {
      toast("Enter a custom model ID or choose a preset model.", "warn");
      return;
    }
    if (cloudBlockedByAirgap) {
      setOutput("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED: Switch provider to local Ollama or relax Privacy Shield in Desktop.");
      toast("Blocked by airgapped_local_only (PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED).", "error");
      return;
    }

    const st = studio.get();
    const d = docStore.doc;
    const isAnimateMode = drawerMode === "animate";
    if (isAnimateMode && (!st.hasActiveDoc || Object.keys(d.nodes).length === 0)) {
      toast("Open or build a non-empty figure before animating.", "warn");
      return;
    }

    const hasImageAttachment = /data:image\//i.test(text);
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

    const enrichedPrompt = [contextHeader, text].join("\n");

    if (mcpConnected && runtime) {
      const runKey = `copilot-${Date.now().toString(36)}`;
      activeRequestIdRef.current = runKey;
      setRunning(true);
      setStreamPhase(isAnimateMode ? "Reading scene…" : "Thinking…");
      setLiveActivity({ count: 0, lastTool: isAnimateMode ? "reading scene…" : "connecting…", ok: true });
      setOutput(null);
      setActiveCopilotRunKey(runKey);
      try {
        const activeDocJson = st.hasActiveDoc ? encodeCanonical(d) : null;
        const res = await runCopilotPrompt(
          {
            provider: selectedProvider,
            prompt: enrichedPrompt,
            model: effectiveModel,
            effort: selectedEffort,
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
        for (const ev of modified) {
          applyMcpDocSync(ev, runKey);
        }
        if (isAnimateMode) {
          if (res.exitCode === 0 && !res.timedOut && modified.length > 0) {
            studio.set({ motionDockOpen: true });
            playbackStore.seek(0);
            toast(`Animation ready for “${docStore.doc.title}” — Motion Timeline opened.`);
          } else if (res.timedOut || (res.exitCode !== null && res.exitCode !== 0)) {
            toast("Copilot Animate run did not produce a valid animation.", "warn");
          }
        } else if (modified.length > 0) {
          const last = modified[modified.length - 1];
          toast(
            last.created
              ? `Copilot created “${docStore.doc.title}” (${Object.keys(docStore.doc.nodes).length} nodes).`
              : `Copilot updated “${docStore.doc.title}” (${Object.keys(docStore.doc.nodes).length} nodes).`,
          );
        }
        setOutput(
          res.stdout.trim() ||
            res.stderr.trim() ||
            (res.timedOut ? "Copilot timed out. Try a faster model or lower effort." : `Completed (exit ${res.exitCode ?? "unknown"}).`),
        );
      } catch (e) {
        const msg = (e as Error).message;
        setOutput(msg);
        toast(msg, "error");
      } finally {
        activeRequestIdRef.current = null;
        setActiveCopilotRunKey(null);
        setRunning(false);
      }
      return;
    }

    const brief = isAnimateMode
      ? [
          `# FigSmith Scientific Animation Brief (Motion MCP)`,
          `Document: ${d.documentId} | Preset: ${animPreset} (${MOTION_PRESETS[animPreset].widthPx}×${MOTION_PRESETS[animPreset].heightPx}) | Duration: ${clampedDur}s | Loop: ${animLoop ? "Yes" : "No"} | Backdrop: ${animBackdrop}`,
          `Target: ${activeProvider?.displayName ?? selectedProvider} · model=${effectiveModel ?? "cli-default"}${selectedEffort ? ` · effort=${selectedEffort}` : ""} | Privacy: ${privacyTier}`,
          ...(motionBrief?.paperTitle ? [`Paper Title: ${motionBrief.paperTitle}`] : []),
          ...(motionBrief?.doi ? [`DOI: ${motionBrief.doi}`] : []),
          ...(motionBrief?.keyFinding ? [`Key Finding: ${motionBrief.keyFinding}`] : []),
          `Direction: ${text}`,
          `Instructions: Call get_scene_summary and list_motion_presets, then configure_motion, add_motion_beat, animate_nodes, and validate_motion without altering the base figure.`,
        ].join("\n")
      : [
          `# FigSmith Semantic Figure Brief (Vetted-Vector MCP)`,
          `Document: ${d.documentId} | Preset: ${d.journalPreset} (${d.artboard.widthMm}×${d.artboard.heightMm} mm) | Privacy: ${privacyTier}`,
          `Target: ${activeProvider?.displayName ?? selectedProvider} · model=${effectiveModel ?? "cli-default"}${selectedEffort ? ` · effort=${selectedEffort}` : ""}`,
          `Nodes currently on canvas: ${Object.keys(d.nodes).length}`,
          `Request: ${text}`,
          `Instructions: Use FigSmith's 34 vetted-vector MCP tools and run_reviewer_audit before export.`,
        ].join("\n");
    setOutput(brief);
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
    { id: "airgapped_local_only", label: "Air-Gapped", desc: "Local Ollama only; blocks cloud CLIs" },
  ];

  const badgeLabel = !env.isTauri ? "Copy brief only" : mcpConnected ? "MCP connected" : "MCP disconnected";
  const modelSummary = effectiveModel ?? "CLI default";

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
              <code>PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED</code>: Air-Gapped mode allows local Ollama only.
            </small>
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

          <label className="field-label" htmlFor="ai-prompt-textarea" style={{ display: "block", marginTop: 14, marginBottom: 6 }}>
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
                : `Describe an edit for ${snap.doc.journalPreset} (e.g. "Dock GPCR on curved bilayer, add +P signaling arrow, run Reviewer #2")…`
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
                void handleRunPrompt();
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
            <button
              type="button"
              className="primary sm"
              disabled={running || !prompt.trim() || cloudBlockedByAirgap || customMissing}
              onClick={() => void handleRunPrompt()}
            >
              <Send size={12} />
              {running
                ? "Running…"
                : mcpConnected
                  ? drawerMode === "animate"
                    ? "Animate"
                    : "Run Copilot"
                  : "Copy Brief"}
            </button>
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
          {output && (
            <pre
              ref={outputRef}
              className={`ai-output${running ? " ai-output-streaming" : ""}`}
              data-testid="ai-copilot-output"
            >
              {output}
              {running && <span className="ai-stream-cursor" aria-hidden="true" />}
            </pre>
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
