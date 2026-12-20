// Personal AI Copilot & MCP Hub — Pixelogy monochrome obsidian craft (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §2).
import { Check, ClipboardCopy, Send, Shield, Terminal, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  copyText,
  detectCopilotProviders,
  env,
  getDesktopRuntimeInfo,
  listenTauriEvent,
  runCopilotPrompt,
  type CopilotEffort,
  type CopilotProviderId,
  type CopilotProviderInfo,
  type DesktopRuntimeInfo,
  type McpToolActivityEvent,
  type PrivacyTier,
} from "../bridge/platform";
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

const INSTALL_CMD = "npx @figsmith/cli install-agent --host all";
const CLI_DEFAULT_MODEL = "__cli_default__";
const CUSTOM_MODEL = "__custom__";
const PREFS_KEY = "figsmith.copilot.prefs.v1";

type ProviderModelPreset = {
  value: string;
  label: string;
  badge?: string;
  subtitle?: string;
};

const PROVIDER_MODELS: Record<CopilotProviderId, ProviderModelPreset[]> = {
  claude: [
    { value: "sonnet", label: "Claude Sonnet", badge: "Latest", subtitle: "Fast, reliable alias (--model sonnet)" },
    { value: "opus", label: "Claude Opus", badge: "Flagship", subtitle: "Deepest synthesis alias (--model opus)" },
    { value: "haiku", label: "Claude Haiku", badge: "Fast", subtitle: "Lightweight edits alias (--model haiku)" },
    { value: CLI_DEFAULT_MODEL, label: "CLI default", subtitle: "Inherit ~/.claude/settings.json" },
    { value: CUSTOM_MODEL, label: "Custom model ID…", subtitle: "Enter any exact Claude model name" },
  ],
  codex: [
    { value: "gpt-6.3-astra", label: "GPT-6.3 Astra", badge: "Flagship", subtitle: "Highest-craft scientific & visual reasoning" },
    { value: "gpt-6.2-astra", label: "GPT-6.2 Astra", subtitle: "Balanced Astra reasoning" },
    { value: "gpt-6.1-terra", label: "GPT-6.1 Terra", subtitle: "Fast high-throughput model" },
    { value: "gpt-5.4", label: "GPT-5.4", subtitle: "General-purpose Codex model" },
    { value: CLI_DEFAULT_MODEL, label: "CLI default", subtitle: "Inherit ~/.codex/config.toml" },
    { value: CUSTOM_MODEL, label: "Custom model ID…", subtitle: "Enter any exact Codex model name" },
  ],
  gemini: [
    { value: "gemini-2.5-pro", label: "Gemini 2.5 Pro", badge: "Pro", subtitle: "Strongest reasoning via Gemini CLI" },
    { value: "gemini-2.5-flash", label: "Gemini 2.5 Flash", badge: "Fast", subtitle: "Low-latency figure edits" },
    { value: CLI_DEFAULT_MODEL, label: "CLI default", subtitle: "Inherit ~/.gemini/settings.json" },
    { value: CUSTOM_MODEL, label: "Custom model ID…", subtitle: "Enter any exact Gemini model name" },
  ],
  ollama: [
    { value: "qwen2.5:14b", label: "qwen2.5:14b", badge: "Local", subtitle: "Air-gap 14B local model" },
    { value: "qwen2.5:7b", label: "qwen2.5:7b", badge: "Fast", subtitle: "Lightweight local model" },
    { value: "llama3.3", label: "llama3.3", badge: "Local", subtitle: "Meta Llama 3.3 local" },
    { value: "deepseek-r1:14b", label: "deepseek-r1:14b", badge: "Reason", subtitle: "Local reasoning model" },
    { value: CUSTOM_MODEL, label: "Custom model ID…", subtitle: "Enter any installed `ollama list` tag" },
  ],
};

const PROVIDER_EFFORTS: Partial<Record<CopilotProviderId, { id: CopilotEffort; label: string }[]>> = {
  claude: [
    { id: "low", label: "Low" },
    { id: "medium", label: "Med" },
    { id: "high", label: "High" },
    { id: "xhigh", label: "XHigh" },
    { id: "max", label: "Max" },
  ],
  codex: [
    { id: "low", label: "Low" },
    { id: "medium", label: "Med" },
    { id: "high", label: "High" },
    { id: "xhigh", label: "XHigh" },
  ],
};

type CopilotPrefs = {
  provider: CopilotProviderId;
  models: Partial<Record<CopilotProviderId, string>>;
  customModels: Partial<Record<CopilotProviderId, string>>;
  efforts: Partial<Record<CopilotProviderId, CopilotEffort>>;
};

const DEFAULT_PREFS: CopilotPrefs = {
  provider: "claude",
  models: {
    claude: "sonnet",
    codex: "gpt-6.3-astra",
    gemini: "gemini-2.5-pro",
    ollama: "qwen2.5:14b",
  },
  customModels: {},
  efforts: {
    claude: "high",
    codex: "medium",
  },
};

function loadCopilotPrefs(): CopilotPrefs {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (!raw) return DEFAULT_PREFS;
    const parsed = JSON.parse(raw) as Partial<CopilotPrefs>;
    return {
      provider: parsed.provider ?? DEFAULT_PREFS.provider,
      models: { ...DEFAULT_PREFS.models, ...(parsed.models ?? {}) },
      customModels: { ...(parsed.customModels ?? {}) },
      efforts: { ...DEFAULT_PREFS.efforts, ...(parsed.efforts ?? {}) },
    };
  } catch {
    return DEFAULT_PREFS;
  }
}

function saveCopilotPrefs(prefs: CopilotPrefs) {
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  } catch {
    /* ignore storage errors */
  }
}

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

export function PersonalAiDrawer({ mode = "dock" }: { mode?: "dock" | "sheet" }) {
  const open = useStudio((s) => s.aiDrawerOpen);
  const privacyTier = useStudio((s) => s.privacyTier);
  const snap = useDoc();
  const [runtime, setRuntime] = useState<DesktopRuntimeInfo | null>(null);
  const [mcpConnected, setMcpConnected] = useState(false);
  const [providers, setProviders] = useState<CopilotProviderInfo[]>(DEFAULT_PROVIDERS);
  const [prefs, setPrefs] = useState<CopilotPrefs>(() => loadCopilotPrefs());
  const [prompt, setPrompt] = useState("");
  const [running, setRunning] = useState(false);
  const [liveActivity, setLiveActivity] = useState<{ count: number; lastTool: string; ok: boolean } | null>(null);
  const [output, setOutput] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const selectedProvider = prefs.provider;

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
    return listenTauriEvent<McpToolActivityEvent>("figsmith:mcp-tool-activity", (ev) => {
      setLiveActivity((cur) => ({
        count: (cur?.count ?? 0) + 1,
        lastTool: ev.tool,
        ok: ev.ok,
      }));
    });
  }, [open]);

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

  const modelOptions = useMemo<PickerOption<string>[]>(() => {
    const base = PROVIDER_MODELS[selectedProvider] ?? [];
    const detected = activeProvider?.detectedModels ?? [];
    if (!detected.length) return base;
    const seen = new Set<string>();
    const merged: PickerOption<string>[] = [];
    for (const m of detected) {
      if (seen.has(m)) continue;
      seen.add(m);
      merged.push({ value: m, label: m, badge: "Installed", subtitle: "Detected via `ollama list`" });
    }
    for (const preset of base) {
      if (seen.has(preset.value)) continue;
      seen.add(preset.value);
      merged.push(preset);
    }
    return merged;
  }, [selectedProvider, activeProvider]);

  const selectedModelChoice =
    prefs.models[selectedProvider] ??
    modelOptions[0]?.value ??
    DEFAULT_PREFS.models[selectedProvider] ??
    CLI_DEFAULT_MODEL;
  const customModelValue = prefs.customModels[selectedProvider] ?? "";
  const effectiveModel: string | null =
    selectedModelChoice === CLI_DEFAULT_MODEL
      ? null
      : selectedModelChoice === CUSTOM_MODEL
        ? customModelValue.trim() || null
        : selectedModelChoice;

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
    const hasImageAttachment = /data:image\//i.test(text);
    const styleHint =
      st.renderStyle === "editorial"
        ? "Editorial Flat (prefer matte fs_ed_* Nature Reviews icons)"
        : "Studio 3D (shaded fs_studio_* / niaid_* / servier_* icons, or fs_ed_* if editorial flat is requested)";
    const contextHeader = st.hasActiveDoc
      ? `Active document: ${d.documentId} (rev ${docStore.rev}) | Title: "${d.title}" | Preset: ${d.journalPreset} (${d.artboard.widthMm}x${d.artboard.heightMm} mm) | Layers: ${d.layers.map((l) => l.id).join(", ")} | Nodes: ${Object.keys(d.nodes).length} | Style: ${styleHint}`
      : `Active document: none (Home screen) | Preferred style: ${styleHint} — call create_journal_plate to open a new figure in Studio.`;
    const enrichedPrompt = [contextHeader, text].join("\n");

    if (mcpConnected && runtime) {
      const runKey = `copilot-${Date.now().toString(36)}`;
      setRunning(true);
      setLiveActivity({ count: 0, lastTool: "connecting…", ok: true });
      setOutput(null);
      setActiveCopilotRunKey(runKey);
      try {
        const activeDocJson = st.hasActiveDoc ? encodeCanonical(d) : null;
        const res = await runCopilotPrompt({
          provider: selectedProvider,
          prompt: enrichedPrompt,
          model: effectiveModel,
          effort: selectedEffort,
          privacyTier,
          hasImageAttachment,
          activeDocJson,
          activeDocRev: st.hasActiveDoc ? docStore.rev : null,
        });
        const modified = res.modifiedDocs ?? [];
        for (const ev of modified) {
          applyMcpDocSync(ev, runKey);
        }
        if (modified.length > 0) {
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
        setActiveCopilotRunKey(null);
        setRunning(false);
      }
      return;
    }

    const brief = [
      `# FigSmith Semantic Figure Brief (Vetted-Vector MCP)`,
      `Document: ${d.documentId} | Preset: ${d.journalPreset} (${d.artboard.widthMm}×${d.artboard.heightMm} mm) | Privacy: ${privacyTier}`,
      `Target: ${activeProvider?.displayName ?? selectedProvider} · model=${effectiveModel ?? "cli-default"}${selectedEffort ? ` · effort=${selectedEffort}` : ""}`,
      `Nodes currently on canvas: ${Object.keys(d.nodes).length}`,
      `Request: ${text}`,
      `Instructions: Use FigSmith's 28 vetted-vector MCP tools and run_reviewer_audit before export.`,
    ].join("\n");
    setOutput(brief);
    await copyText(brief);
    toast("Semantic brief copied — paste into Claude Code, Codex, Antigravity, Cursor, or Ollama.");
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
        <Terminal size={15} />
        <strong className="grow truncate">Copilot &amp; MCP</strong>
        <span className={`tag ${mcpConnected ? "green" : ""}`} data-testid="mcp-bridge-badge">
          {badgeLabel}
        </span>
        <button type="button" className="icon sm" aria-label="Close Copilot" onClick={closeDrawer}>
          <X size={14} />
        </button>
      </div>

      <div className="dock-body scroll">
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
              placeholder="e.g. claude-sonnet-4-6 or gpt-6.3-astra"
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

          <label className="field-label" htmlFor="ai-prompt-textarea" style={{ display: "block", marginTop: 14, marginBottom: 6 }}>
            Figure prompt
          </label>
          <textarea
            id="ai-prompt-textarea"
            aria-label="Personal AI figure prompt"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder={`Describe an edit for ${snap.doc.journalPreset} (e.g. "Dock GPCR on curved bilayer, add +P signaling arrow, run Reviewer #2")…`}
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
              {selectedEffort ? ` · ${selectedEffort}` : ""} · {snap.doc.journalPreset}
            </small>
            <button
              type="button"
              className="primary sm"
              disabled={running || !prompt.trim() || cloudBlockedByAirgap || customMissing}
              onClick={() => void handleRunPrompt()}
            >
              <Send size={12} />
              {running ? "Running…" : mcpConnected ? "Run Copilot" : "Copy Brief"}
            </button>
          </div>
          {running && liveActivity && (
            <small className="mono" style={{ display: "block", marginTop: 8, opacity: 0.85 }} data-testid="ai-live-activity">
              Live MCP · {liveActivity.count} tool {liveActivity.count === 1 ? "call" : "calls"} · {liveActivity.lastTool}
            </small>
          )}
          {output && <pre className="ai-output">{output}</pre>}
        </section>

        <section className="insp-section">
          <details className="qc-details" data-testid="ai-setup-disclosure">
            <summary>CLI &amp; MCP host setup (Claude, Codex, Cursor, Ollama)</summary>
            <small style={{ marginBottom: 8 }}>
              Bring your own local agent CLI — zero extra API keys, 28 vetted-vector MCP tools.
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
