import { beforeEach, describe, expect, it } from "vitest";
import {
  THREADS_STORAGE_KEY,
  buildMultiTurnPrompt,
  compactThreadDeterministic,
  createEmptyThread,
  estimateThreadTokens,
  isModelTransition,
  loadCopilotThread,
  parseSlashCommand,
  safeHttpsUrl,
  saveCopilotThread,
  stripSensitiveHistoryPayloads,
} from "../ui/copilotChat";

function makeMemoryStorage() {
  const map = new Map<string, string>();
  return {
    getItem: (k: string) => map.get(k) ?? null,
    setItem: (k: string, v: string) => {
      map.set(k, v);
    },
    removeItem: (k: string) => {
      map.delete(k);
    },
    clear: () => map.clear(),
  };
}

describe("copilotChat multi-turn, compaction, privacy, and cross-model handoff", () => {
  beforeEach(() => {
    const store = makeMemoryStorage();
    Object.defineProperty(globalThis, "localStorage", {
      value: store,
      configurable: true,
      writable: true,
    });
  });

  it("parses /compact, /clear, and /handoff slash commands cleanly and rejects typos", () => {
    expect(parseSlashCommand("/compact")).toEqual({ kind: "compact" });
    expect(parseSlashCommand("  /CLEAR  ")).toEqual({ kind: "clear" });
    expect(parseSlashCommand("/handoff codex refine scale bars")).toEqual({
      kind: "handoff",
      targetProvider: "codex",
      unknownTarget: null,
      remainder: "refine scale bars",
    });
    expect(parseSlashCommand("/switch chatgpt")).toEqual({
      kind: "handoff",
      targetProvider: "codex",
      unknownTarget: null,
      remainder: "",
    });
    expect(parseSlashCommand("/handoff claud")).toEqual({
      kind: "handoff",
      targetProvider: null,
      unknownTarget: "claud",
      remainder: "",
    });
    expect(parseSlashCommand("Build a CRISPRi schematic")).toBeNull();
  });

  it("validates OAuth URLs strictly to HTTPS without embedded credentials", () => {
    expect(safeHttpsUrl("https://auth.openai.com/oauth/authorize?code=1")).toBe(
      "https://auth.openai.com/oauth/authorize?code=1",
    );
    expect(safeHttpsUrl("javascript:alert(1)")).toBeNull();
    expect(safeHttpsUrl("http://insecure.example.com")).toBeNull();
    expect(safeHttpsUrl("file:///etc/passwd")).toBeNull();
    expect(safeHttpsUrl("https://user:pass@example.com/auth")).toBeNull();
    expect(safeHttpsUrl("")).toBeNull();
  });

  it("compacts older turns deterministically, stays flat on repeated /compact, and preserves tools", () => {
    const base = createEmptyThread("doc-1");
    base.turns = [
      { id: "u1", role: "user", text: "Build a 2-panel CAR-T synapse figure", createdAt: 1 },
      {
        id: "a1",
        role: "assistant",
        text: "Created nature-2col plate with CAR-T and tumor panels.",
        provider: "claude",
        modelLabel: "claude-sonnet-5-5",
        tools: [
          { id: "t1", tool: "create_journal_plate", status: "ok" },
          { id: "t2", tool: "search_icons", status: "ok" },
        ],
        createdAt: 2,
      },
      { id: "u2", role: "user", text: "Add perforin and granzyme granules", createdAt: 3 },
      {
        id: "a2",
        role: "assistant",
        text: "Placed secretory granules along the immunological synapse.",
        provider: "claude",
        modelLabel: "claude-sonnet-5-5",
        tools: [{ id: "t3", tool: "place_icon", status: "ok" }],
        createdAt: 4,
      },
      { id: "u3", role: "user", text: "Run Reviewer #2 audit", createdAt: 5 },
      {
        id: "a3",
        role: "assistant",
        text: "Audit passed with 100/100.",
        provider: "claude",
        modelLabel: "claude-sonnet-5-5",
        tools: [{ id: "t4", tool: "run_reviewer_audit", status: "ok" }],
        createdAt: 6,
      },
    ];
    base.lastProvider = "claude";
    base.lastModelLabel = "claude-sonnet-5-5";

    const before = estimateThreadTokens(base);
    expect(before.tokens).toBeGreaterThan(50);

    const { thread: compacted, compactedCount } = compactThreadDeterministic(
      base,
      "Document doc-1 (rev 8) · nature-2col · 24 nodes",
    );
    expect(compactedCount).toBe(4);
    expect(compacted.compactedTurnCount).toBe(4);
    expect(compacted.compactedSummary).toContain("Build a 2-panel CAR-T synapse figure");
    expect(compacted.compactedSummary).toContain("create_journal_plate");
    expect(compacted.turns.map((t) => t.role)).toEqual(["compact", "user", "assistant"]);

    // Second compaction should NOT stack nested `### Earlier Summary` headers
    const second = compactThreadDeterministic(compacted, "Document doc-1 (rev 9)").thread;
    const earlierMatches = second.compactedSummary?.match(/### Earlier Summary/g) ?? [];
    expect(earlierMatches.length).toBe(1);
  });

  it("enforces R-18 Privacy Shield redaction on mid-conversation tier escalation and strips data:image blobs", () => {
    const t = createEmptyThread("doc-priv");
    t.compactedSummary = '## Compacted Conversation Context\nDocument "Secret Clinical Trial"';
    t.compactedSummaryTier = "open_local_default";
    t.turns = [
      {
        id: "u1",
        role: "user",
        text: "Inspect Western blot data:image/png;base64,iVBORw0KGgoAAAANSUhEUg== for patient cohort B",
        privacyTier: "open_local_default",
        createdAt: 1,
      },
      {
        id: "a1",
        role: "assistant",
        text: "Annotated patient cohort B blot lanes.",
        provider: "claude",
        modelLabel: "claude-sonnet-5-5",
        tools: [{ id: "t1", tool: "add_text_label", status: "ok" }],
        privacyTier: "open_local_default",
        createdAt: 2,
      },
    ];
    t.lastProvider = "claude";
    t.lastModelLabel = "claude-sonnet-5-5";

    // Escalating to metrics_only_redaction with cloud provider MUST withhold prior open-tier text & title!
    const redacted = buildMultiTurnPrompt({
      thread: t,
      contextHeader: "Active document: doc-priv (rev 3) | Privacy: metrics_only_redaction",
      userText: "Align panel margins",
      nextProvider: "codex",
      nextModelLabel: "gpt-6.3-astra",
      privacyTier: "metrics_only_redaction",
    });
    expect(redacted.handedOff).toBe(true);
    expect(redacted.enrichedPrompt).not.toContain("Secret Clinical Trial");
    expect(redacted.enrichedPrompt).not.toContain("patient cohort B");
    expect(redacted.enrichedPrompt).not.toContain("data:image/");
    expect(redacted.enrichedPrompt).toContain("[tools: add_text_label]");
    expect(redacted.enrichedPrompt).toContain("Align panel margins");

    // Even in open_local_default, historical base64 images & secrets are stripped while trailing prose survives
    const open = buildMultiTurnPrompt({
      thread: t,
      contextHeader: "Active document: doc-priv",
      userText: "Next edit",
      nextProvider: "claude",
      nextModelLabel: "claude-sonnet-5-5",
      privacyTier: "open_local_default",
    });
    expect(open.enrichedPrompt).not.toContain("data:image/png;base64");
    expect(open.enrichedPrompt).toContain("[image omitted] for patient cohort B");
    expect(stripSensitiveHistoryPayloads("Authorization: Bearer abcdef1234567890")).toContain("[REDACTED]");
  });

  it("detects model transitions and injects cross-model handoff brief into prompt", () => {
    const t = createEmptyThread("doc-2");
    t.turns = [
      { id: "u1", role: "user", text: "Draft signaling cascade", createdAt: 1 },
      {
        id: "a1",
        role: "assistant",
        text: "Drafted MAPK cascade on panel A.",
        provider: "claude",
        modelLabel: "claude-sonnet-5-5",
        tools: [{ id: "t1", tool: "connect_nodes", status: "ok" }],
        createdAt: 2,
      },
    ];
    t.lastProvider = "claude";
    t.lastModelLabel = "claude-sonnet-5-5";

    expect(isModelTransition(t, "claude", "claude-sonnet-5-5")).toBe(false);
    expect(isModelTransition(t, "codex", "gpt-6.3-astra")).toBe(true);
    expect(isModelTransition(t, "claude", "claude-opus-5-5")).toBe(true);

    const built = buildMultiTurnPrompt({
      thread: t,
      contextHeader: "Active document: doc-2 (rev 3) | Nodes: 12",
      userText: "Tighten arrow routing and add legend",
      nextProvider: "codex",
      nextModelLabel: "gpt-6.3-astra",
      privacyTier: "open_local_default",
    });

    expect(built.handedOff).toBe(true);
    expect(built.fromLabel).toBe("claude (claude-sonnet-5-5)");
    expect(built.enrichedPrompt).toContain("# Cross-Model Context Handoff");
    expect(built.enrichedPrompt).toContain("Drafted MAPK cascade on panel A.");
    expect(built.enrichedPrompt).toContain("[tools: connect_nodes]");
    expect(built.enrichedPrompt).toContain("Tighten arrow routing and add legend");
  });

  it("recovers cleanly from corrupted localStorage and strips secrets on save", () => {
    localStorage.setItem(THREADS_STORAGE_KEY, "{not-valid-json");
    expect(loadCopilotThread("doc-recover").turns).toEqual([]);

    const t = createEmptyThread("doc-recover");
    t.turns = [
      {
        id: "u1",
        role: "user",
        text: "Use key sk-ant-1234567890abcdef1234567890 and data:image/png;base64,AAAA",
        createdAt: 1,
      },
    ];
    saveCopilotThread(t);
    const reloaded = loadCopilotThread("doc-recover");
    expect(reloaded.turns).toHaveLength(1);
    expect(reloaded.turns[0].text).not.toContain("sk-ant-");
    expect(reloaded.turns[0].text).not.toContain("data:image/");
    expect(reloaded.turns[0].text).toContain("[REDACTED]");
    expect(reloaded.turns[0].text).toContain("[image omitted]");

    // Prototype keys must not collide
    expect(loadCopilotThread("toString").turns).toEqual([]);
  });
});
