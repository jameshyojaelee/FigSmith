// Sleek collapsible Personal AI Copilot & MCP Hub drawer (zero horizontal overflow).
// Accessible from Toolbar Sparkles button and Cmd+K ("Personal AI Copilot & MCP Setup").
import { Check, ClipboardCopy, Send, Shield, Sparkles, Terminal, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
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

const INSTALL_CMD = "npx @figsmith/cli install-agent --host all";

const CHAT_PLUGINS: { id: string; name: string; path: string; snippet: string }[] = [
  {
    id: "claude-code",
    name: "Claude Code",
    path: ".claude-plugin/plugin.json",
    snippet: "npx @figsmith/cli install-agent --host claude-code",
  },
  {
    id: "codex",
    name: "Codex",
    path: "plugins/antigravity-codex/README.md",
    snippet: "npx @figsmith/cli install-agent --host codex",
  },
  {
    id: "antigravity",
    name: "Antigravity",
    path: "plugins/antigravity-codex/README.md",
    snippet: "npx @figsmith/cli install-agent --host antigravity",
  },
  {
    id: "cursor",
    name: "Cursor",
    path: "plugins/cursor/mcp.json",
    snippet: "npx @figsmith/cli install-agent --host cursor",
  },
  {
    id: "gemini-cli",
    name: "Gemini CLI",
    path: "plugins/gemini-cli/gemini-extension.json",
    snippet: "npx @figsmith/cli install-agent --host gemini-cli",
  },
  {
    id: "ollama",
    name: "Ollama (Air-Gap)",
    path: "plugins/ollama/mcp-bridge.json",
    snippet: "FIGSMITH_PRIVACY_TIER=airgapped_local_only figsmith mcp stdio",
  },
];

const DEFAULT_PROVIDERS: CopilotProviderInfo[] = [
  { provider: "claude", displayName: "Claude Code", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null },
  { provider: "codex", displayName: "Codex CLI", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null },
  { provider: "gemini", displayName: "Gemini CLI", localOnly: false, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null },
  { provider: "ollama", displayName: "Ollama (Local)", localOnly: true, available: false, binaryPath: null, allowedUnderPrivacy: true, blockedReason: null },
];

export function PersonalAiDrawer() {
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
              privacyTier === "airgapped_local_only" && !p.localOnly
                ? "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED"
                : null,
          })),
        );
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [open, privacyTier]);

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

    // Browser Web Studio (or disconnected desktop): build & copy a grounded semantic brief for the user's local MCP host.
    const brief = [
      `# FigSmith Semantic Figure Brief (Vetted-Vector MCP)`,
      `Document: ${d.documentId} | Preset: ${d.journalPreset} (${d.artboard.widthMm}×${d.artboard.heightMm} mm) | Privacy: ${privacyTier}`,
      `Nodes currently on canvas: ${Object.keys(d.nodes).length}`,
      `Request: ${text}`,
      `Instructions: Use FigSmith's 28 vetted-vector MCP tools (skills/figsmith-figure-harness/SKILL.md) and run_reviewer_audit before export.`,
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
  const badgeTitle = !env.isTauri
    ? "Browser Web Studio copies a grounded semantic brief for your local agent CLI"
    : mcpConnected && runtime
      ? `Verified Desktop MCP bridge at ${runtime.mcpHttpUrl}`
      : "Desktop MCP bridge not verified — falling back to Copy Brief";

  return (
    <div
      className="sheet"
      role="dialog"
      aria-label="Personal AI Copilot"
      data-testid="personal-ai-drawer"
      style={{ width: "min(372px, 100%)", zIndex: 54 }}
      onKeyDown={(e) => {
        if (e.key === "Escape") {
          e.preventDefault();
          e.stopPropagation();
          closeDrawer();
        }
      }}
    >
      <div className="row" style={{ padding: "8px 12px", borderBottom: "1px solid var(--line)", marginTop: 0 }}>
        <Sparkles size={15} style={{ color: "var(--action-ink)" }} />
        <b className="grow">Personal AI &amp; MCP</b>
        <span className={`pill ${mcpConnected ? "live" : ""}`} data-testid="mcp-bridge-badge" title={badgeTitle}>
          {badgeLabel}
        </span>
        <button className="btn icon sm" aria-label="Close Personal AI" onClick={closeDrawer}>
          <X size={14} />
        </button>
      </div>

      <div className="dock-body">
        {/* Lead with Provider, Privacy Tier, Prompt Textarea, and Primary Action */}
        <div className="section">
          <label className="label" htmlFor="ai-provider-select" style={{ display: "block", marginBottom: 4 }}>
            Provider
          </label>
          <select
            id="ai-provider-select"
            className="plain"
            aria-label="Personal AI provider"
            value={selectedProvider}
            onChange={(e) => setSelectedProvider(e.target.value as CopilotProviderId)}
          >
            {providers.map((p) => (
              <option key={p.provider} value={p.provider}>
                {p.displayName}
                {p.available ? " (installed)" : ""}
                {!p.allowedUnderPrivacy ? " [air-gap blocked]" : ""}
              </option>
            ))}
          </select>

          <h4 style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 10 }}>
            <Shield size={13} style={{ color: "var(--action-ink)" }} />
            Privacy Shield (R-18)
          </h4>
          <div className="seg" role="radiogroup" aria-label="Privacy Shield tier">
            {tiers.map((t) => (
              <button
                key={t.id}
                role="radio"
                aria-checked={privacyTier === t.id}
                aria-pressed={privacyTier === t.id}
                title={t.desc}
                style={{ flex: 1, justifyContent: "center", fontSize: 11, padding: "0 4px" }}
                onClick={() => void A.updatePrivacyTier(t.id)}
              >
                {t.label}
              </button>
            ))}
          </div>
          <div className="hint" style={{ marginTop: 4 }}>
            {tiers.find((t) => t.id === privacyTier)?.desc}
          </div>

          {cloudBlockedByAirgap && (
            <div className="hint" style={{ color: "var(--error-ink)", marginTop: 8 }}>
              <code>PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED</code>: Air-Gapped mode allows local <b>Ollama</b> only.
            </div>
          )}

          <label className="label" htmlFor="ai-prompt-textarea" style={{ display: "block", marginTop: 10, marginBottom: 4 }}>
            Figure prompt
          </label>
          <textarea
            id="ai-prompt-textarea"
            aria-label="Personal AI figure prompt"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder={`Describe a figure edit for ${snap.doc.journalPreset} (e.g. "Add GPCR docked on curved bilayer, connect to MAPK cascade, audit with Reviewer #2")…`}
            rows={4}
            style={{
              width: "100%",
              resize: "vertical",
              borderRadius: 6,
              border: "1px solid var(--boundary)",
              background: "var(--lift)",
              color: "var(--ink)",
              padding: 8,
              font: "inherit",
            }}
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
          <div className="row" style={{ marginTop: 8 }}>
            <span className="hint grow">
              {activeProvider?.displayName} · {snap.doc.journalPreset}
            </span>
            <button
              className="btn primary sm"
              disabled={running || !prompt.trim() || cloudBlockedByAirgap}
              onClick={() => void handleRunPrompt()}
            >
              <Send size={12} />
              {running ? "Running…" : mcpConnected ? "Run Copilot" : "Copy Brief"}
            </button>
          </div>
          {output && (
            <pre
              style={{
                marginTop: 8,
                padding: 8,
                borderRadius: 6,
                border: "1px solid var(--line)",
                background: "var(--lift)",
                fontSize: 11,
                lineHeight: "15px",
                whiteSpace: "pre-wrap",
                wordBreak: "break-word",
                maxHeight: 180,
                overflowY: "auto",
              }}
            >
              {output}
            </pre>
          )}
        </div>

        {/* Collapsible CLI / MCP host installation instructions */}
        <div className="section">
          <details data-testid="ai-setup-disclosure">
            <summary
              style={{
                cursor: "pointer",
                fontSize: 12,
                fontWeight: 600,
                display: "flex",
                alignItems: "center",
                gap: 6,
                userSelect: "none",
              }}
            >
              <Terminal size={13} style={{ color: "var(--muted)" }} />
              CLI &amp; MCP host setup (Claude, Codex, Cursor, Ollama)
            </summary>
            <div className="hint" style={{ marginTop: 6 }}>
              Bring your own Claude, Codex, Gemini, Cursor, or local Ollama — $0 extra API keys, 28 vetted-vector MCP tools.
            </div>
            <div
              className="card"
              style={{ marginTop: 8, padding: "6px 8px", display: "flex", alignItems: "center", gap: 6 }}
            >
              <code
                style={{
                  flex: 1,
                  fontSize: 11,
                  fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap",
                }}
                title={INSTALL_CMD}
              >
                {INSTALL_CMD}
              </code>
              <button
                className="btn sm outline"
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
                  className="brush"
                  style={{ marginTop: 0, padding: "6px 8px", gap: 6 }}
                  title={`${p.path} — ${p.snippet}`}
                  onClick={() => void copySnippet(p.id, p.snippet, `${p.name} setup`)}
                >
                  <div className="grow" style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 12, fontWeight: 600 }}>{p.name}</div>
                    <div className="hint" style={{ fontSize: 10, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      {copiedId === p.id ? "Copied!" : p.path}
                    </div>
                  </div>
                </button>
              ))}
            </div>
          </details>
        </div>
      </div>
    </div>
  );
}
