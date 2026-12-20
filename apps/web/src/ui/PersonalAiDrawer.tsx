// Personal AI Copilot & MCP Hub — Pixelogy monochrome obsidian craft (docs/FIGSMITH_V2_PIXELOLOGY_CRAFT.md §2).
import { Check, ClipboardCopy, Send, Shield, Terminal, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  copyText,
  detectCopilotProviders,
  env,
  getDesktopRuntimeInfo,
  runCopilotPrompt,
  type CopilotProviderId,
  type CopilotProviderInfo,
  type DesktopRuntimeInfo,
  type PrivacyTier,
} from "../bridge/platform";
import * as A from "../state/actions";
import { docStore, studio, toast, useDoc, useStudio } from "../state/studio";
import { Picker, type PickerOption } from "./Picker";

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

export function PersonalAiDrawer({ mode = "dock" }: { mode?: "dock" | "sheet" }) {
  const open = useStudio((s) => s.aiDrawerOpen);
  const privacyTier = useStudio((s) => s.privacyTier);
  const snap = useDoc();
  const [runtime, setRuntime] = useState<DesktopRuntimeInfo | null>(null);
  const [mcpConnected, setMcpConnected] = useState(false);
  const [providers, setProviders] = useState<CopilotProviderInfo[]>(DEFAULT_PROVIDERS);
  const [selectedProvider, setSelectedProvider] = useState<CopilotProviderId>("claude");
  const [prompt, setPrompt] = useState("");
  const [running, setRunning] = useState(false);
  const [output, setOutput] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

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
        const firstAllowed =
          report.providers.find((p) => p.available && p.allowedUnderPrivacy) ??
          report.providers.find((p) => p.allowedUnderPrivacy) ??
          report.providers[0];
        if (firstAllowed) setSelectedProvider(firstAllowed.provider);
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

  const activeProvider = providers.find((p) => p.provider === selectedProvider) ?? providers[0];
  const cloudBlockedByAirgap = privacyTier === "airgapped_local_only" && !activeProvider?.localOnly;

  const handleRunPrompt = async () => {
    const text = prompt.trim();
    if (!text) return;
    if (cloudBlockedByAirgap) {
      setOutput("PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED: Switch provider to local Ollama or relax Privacy Shield in Desktop.");
      toast("Blocked by airgapped_local_only (PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED).", "error");
      return;
    }

    const d = docStore.doc;
    const hasImageAttachment = /data:image\//i.test(text);
    const enrichedPrompt = [
      `Document: ${d.documentId} | Preset: ${d.journalPreset} (${d.artboard.widthMm}x${d.artboard.heightMm} mm) | Nodes: ${Object.keys(d.nodes).length}`,
      text,
    ].join("\n");

    if (mcpConnected && runtime) {
      setRunning(true);
      setOutput(null);
      try {
        const res = await runCopilotPrompt({
          provider: selectedProvider,
          prompt: enrichedPrompt,
          privacyTier,
          hasImageAttachment,
        });
        setOutput(
          res.stdout ||
            res.stderr ||
            (res.timedOut ? "Copilot timed out." : `Completed (exit ${res.exitCode ?? "unknown"}).`),
        );
      } catch (e) {
        const msg = (e as Error).message;
        setOutput(msg);
        toast(msg, "error");
      } finally {
        setRunning(false);
      }
      return;
    }

    const brief = [
      `# FigSmith Semantic Figure Brief (Vetted-Vector MCP)`,
      `Document: ${d.documentId} | Preset: ${d.journalPreset} (${d.artboard.widthMm}×${d.artboard.heightMm} mm) | Privacy: ${privacyTier}`,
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
            onChange={setSelectedProvider}
          />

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
            <small className="grow mono">
              {activeProvider?.displayName} · {snap.doc.journalPreset}
            </small>
            <button
              type="button"
              className="primary sm"
              disabled={running || !prompt.trim() || cloudBlockedByAirgap}
              onClick={() => void handleRunPrompt()}
            >
              <Send size={12} />
              {running ? "Running…" : mcpConnected ? "Run Copilot" : "Copy Brief"}
            </button>
          </div>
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
