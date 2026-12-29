// Multi-turn Copilot conversation state, context compaction (`/compact`), and cross-model
// context handoff builder for FigSmith Desktop & Web Studio.
// Pure DOM-free module so compaction, handoff, persistence safety, and R-18 privacy redaction
// are unit-tested directly.
import type { CopilotEffort, CopilotProviderId, PrivacyTier } from "../bridge/platform";
import type { FigSmithDocV1 } from "../scene/types";
import { buildSpatialPromptEnvelope, type ScopedRunPolicy } from "../state/spatialScope";

export type ExtendedCopilotProviderId = CopilotProviderId | "mlx_local";
export const MLX_LOCAL_PROVIDER_ID = "mlx_local" as const;
export const MLX_LOCAL_DEFAULT_ENDPOINT = "http://127.0.0.1:8080";

export type MlxModelPreset = {
  value: string;
  label: string;
  badge?: string;
  subtitle?: string;
};

export const MLX_LOCAL_MODEL_PRESETS: readonly MlxModelPreset[] = [
  {
    value: "mlx-community/Qwen2.5-14B-Instruct-4bit",
    label: "Qwen 2.5 14B (MLX 4-bit)",
    badge: "MLX Local",
    subtitle: "Recommended Apple Silicon loopback model (127.0.0.1:8080)",
  },
  {
    value: "mlx-community/Qwen2.5-32B-Instruct-4bit",
    label: "Qwen 2.5 32B (MLX 4-bit)",
    badge: "MLX Pro",
    subtitle: "High-accuracy local figure & pathway synthesis on 32GB+ Mac",
  },
  {
    value: "mlx-community/Llama-3.3-70B-Instruct-4bit",
    label: "Llama 3.3 70B (MLX 4-bit)",
    badge: "MLX 70B",
    subtitle: "Flagship local Apple Silicon model (64GB+ unified memory)",
  },
  {
    value: "mlx-community/DeepSeek-R1-Distill-Qwen-14B-4bit",
    label: "DeepSeek-R1 14B (MLX 4-bit)",
    badge: "MLX Reason",
    subtitle: "Air-gapped chain-of-thought scientific layout planning",
  },
];

export type SlashRecipeId =
  | "/pathway-rtk"
  | "/crispr-screen"
  | "/consort-trial"
  | "/graphical-abstract";

export type SlashDomainRecipe = {
  command: SlashRecipeId;
  label: string;
  shortTag: string;
  preset: string;
  summary: string;
  prompt: string;
};

export const SLASH_DOMAIN_RECIPES: readonly SlashDomainRecipe[] = [
  {
    command: "/pathway-rtk",
    label: "RTK Pathway",
    shortTag: "Signaling",
    preset: "nature-2col",
    summary: "Membrane bilayer, docked RTK dimer, RAS→RAF→MEK→ERK +P cascade, nuclear readout",
    prompt:
      "Build a publication-grade Nature 2-column Receptor Tyrosine Kinase (RTK) signaling cascade: draw a curved plasma membrane bilayer at top, dock an RTK homodimer with ligand binding and +P autophosphorylation badges, route a clean RAS -> RAF -> MEK -> ERK cascade with auto_organic SBGN activation connectors and +P badges into a nuclear compartment activating target gene transcription. Apply 80/15/5 visual salience hierarchy (quiet membrane/cytoplasm context, vivid focal active cascade) and run Reviewer #2 audit.",
  },
  {
    command: "/crispr-screen",
    label: "CRISPR Screen",
    shortTag: "Functional Genomics",
    preset: "cell-2col",
    summary: "sgRNA library, lentiviral transduction, drug vs #9E9E9E vehicle control, MAGeCK hit ranking",
    prompt:
      "Build a publication-grade Cell 2-column pooled CRISPR-Cas9 screen workflow: Panel A shows pooled sgRNA lentiviral library transduction at low MOI into Cas9+ cells; Panel B splits into Treatment vs Vehicle Control (strictly neutral #9E9E9E control styling) over selection timepoints with auto_orthogonal connectors; Panel C summarizes genomic DNA PCR, NGS readout, and top enriched/depleted hit genes with italicized human HGNC gene symbols. Run Reviewer #2 audit before finishing.",
  },
  {
    command: "/consort-trial",
    label: "CONSORT Trial",
    shortTag: "Clinical Flow",
    preset: "nature-2col",
    summary: "Enrollment, Exclusion criteria, Randomized arms (n=), Follow-up, Intention-to-treat analysis",
    prompt:
      "Build a clean CONSORT 2010 randomized clinical trial flow diagram on a crisp publication artboard: top Enrollment box ('Assessed for eligibility, n = ...') branching right to an Excluded box (not meeting inclusion criteria, declined, other) and down to 'Randomized (n = ...)'; split symmetrically into Intervention Arm and Placebo/Control Arm (neutral #9E9E9E accent) through Allocation, Follow-Up, and Analysis stages using obstacle-free auto_orthogonal elbow connectors and uniform 7 pt sans-serif typography. Run Reviewer #2 audit.",
  },
  {
    command: "/graphical-abstract",
    label: "Graphical Abstract",
    shortTag: "Cell / Nature GA",
    preset: "cell-graphical-abstract",
    summary: "3-stage left-to-right causal story, 80/15/5 salience, bold <=4-word headers, zero clip-art soup",
    prompt:
      "Build a high-impact Cell Graphical Abstract structured as a clean 3-stage left-to-right visual story (1. Perturbation / Input -> 2. Core Causal Mechanism -> 3. Phenotypic Outcome). Enforce an 80/15/5 OKLab chroma hierarchy (quiet structural background, muted supporting actors, one vivid CVD-safe focal accent on the causal mechanism, neutral #9E9E9E control), bold <=4-word stage headers, generous whitespace, pure-vector AmbientContact shadows, and pass Reviewer #2 with zero errors or warnings.",
  },
];

export function isLocalOnlyProvider(provider: ExtendedCopilotProviderId): boolean {
  return provider === "ollama" || provider === "mlx_local";
}

export function isProviderAllowedUnderPrivacy(
  provider: ExtendedCopilotProviderId,
  tier: PrivacyTier,
): boolean {
  return tier !== "airgapped_local_only" || isLocalOnlyProvider(provider);
}

export function getSlashDomainRecipe(command: string): SlashDomainRecipe | null {
  const norm = command.trim().toLowerCase();
  return SLASH_DOMAIN_RECIPES.find((r) => r.command === norm) ?? null;
}

export const THREADS_STORAGE_KEY = "figsmith.copilot.threads.v1";
const MAX_PERSISTED_DOCS = 12;
const MAX_TURNS_PER_DOC = 48;
const MAX_STORAGE_BYTES = 1_500_000;
const CONTEXT_SOFT_BUDGET_TOKENS = 16_000;
const MAX_HISTORY_CHARS_FOR_PROMPT = 10_000;

const DATA_IMAGE_RE = /data:image\/[a-z0-9.+-]+;base64,[A-Za-z0-9+/=]+/gi;
const SECRET_PATTERNS: RegExp[] = [
  /\bBearer\s+[A-Za-z0-9._~+/=-]{12,}/gi,
  /\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}/g,
  /\bgh[pousr]_[A-Za-z0-9]{20,}/g,
  /\bAIza[0-9A-Za-z_-]{30,}/g,
];

export type CopilotToolTrace = {
  id: string;
  tool: string;
  status: "running" | "ok" | "error";
  origin?: "mcp" | "stream";
  updatedAt?: number;
};

export type CopilotChatTurn = {
  id: string;
  role: "user" | "assistant" | "handoff" | "compact";
  text: string;
  thinking?: string;
  tools?: CopilotToolTrace[];
  provider?: ExtendedCopilotProviderId;
  modelLabel?: string;
  effort?: CopilotEffort | null;
  fromModel?: string;
  toModel?: string;
  status?: "streaming" | "done" | "cancelled" | "error";
  elapsedMs?: number;
  privacyTier?: PrivacyTier;
  createdAt: number;
};

export type CopilotThreadState = {
  documentId: string;
  turns: CopilotChatTurn[];
  compactedSummary: string | null;
  compactedSummaryTier?: PrivacyTier;
  compactedTurnCount: number;
  lastProvider: ExtendedCopilotProviderId | null;
  lastModelLabel: string | null;
  updatedAt: number;
};

export type ContextUsageEstimate = {
  tokens: number;
  budgetTokens: number;
  pct: number;
  shouldSuggestCompact: boolean;
};

export type ParsedSlashCommand =
  | { kind: "compact" }
  | { kind: "clear" }
  | {
      kind: "handoff";
      targetProvider: ExtendedCopilotProviderId | null;
      unknownTarget: string | null;
      remainder: string;
    }
  | {
      kind: "recipe";
      recipe: SlashDomainRecipe;
      extraText: string;
    }
  | null;

/** Validate an OAuth/external URL strictly to HTTPS without embedded credentials. */
export function safeHttpsUrl(raw?: string | null): string | null {
  if (!raw || typeof raw !== "string") return null;
  const trimmed = raw.trim();
  if (!trimmed || trimmed.length > 2048) return null;
  try {
    const u = new URL(trimmed);
    if (u.protocol !== "https:") return null;
    if (u.username || u.password) return null;
    return u.toString();
  } catch {
    return null;
  }
}

/** Strip inline base64 image payloads and obvious credential tokens before storage or replay. */
export function stripSensitiveHistoryPayloads(text: string): string {
  let out = text.replace(DATA_IMAGE_RE, "[image omitted]");
  for (const re of SECRET_PATTERNS) {
    out = out.replace(re, "[REDACTED]");
  }
  return out;
}

export function createEmptyThread(documentId: string): CopilotThreadState {
  return {
    documentId,
    turns: [],
    compactedSummary: null,
    compactedSummaryTier: undefined,
    compactedTurnCount: 0,
    lastProvider: null,
    lastModelLabel: null,
    updatedAt: Date.now(),
  };
}

function isPlainRecord(val: unknown): val is Record<string, unknown> {
  return typeof val === "object" && val !== null && !Array.isArray(val);
}

function isValidRole(role: unknown): role is CopilotChatTurn["role"] {
  return role === "user" || role === "assistant" || role === "handoff" || role === "compact";
}

function isValidProvider(p: unknown): p is ExtendedCopilotProviderId {
  return p === "claude" || p === "codex" || p === "gemini" || p === "ollama" || p === "mlx_local";
}

function isValidTier(t: unknown): t is PrivacyTier {
  return t === "open_local_default" || t === "metrics_only_redaction" || t === "airgapped_local_only";
}

function sanitizeLoadedTurn(raw: unknown): CopilotChatTurn | null {
  if (!isPlainRecord(raw)) return null;
  if (typeof raw.id !== "string" || !raw.id) return null;
  if (!isValidRole(raw.role)) return null;
  if (typeof raw.text !== "string") return null;
  const tools = Array.isArray(raw.tools)
    ? raw.tools
        .filter(
          (tl): tl is CopilotToolTrace =>
            isPlainRecord(tl) &&
            typeof tl.id === "string" &&
            typeof tl.tool === "string" &&
            (tl.status === "running" || tl.status === "ok" || tl.status === "error"),
        )
        .map((tl) => ({
          id: tl.id,
          tool: tl.tool,
          status: tl.status === "running" ? ("error" as const) : tl.status,
          updatedAt: typeof tl.updatedAt === "number" ? tl.updatedAt : undefined,
        }))
    : undefined;
  const statusRaw = raw.status;
  const status: CopilotChatTurn["status"] =
    statusRaw === "streaming"
      ? "cancelled"
      : statusRaw === "done" || statusRaw === "cancelled" || statusRaw === "error"
        ? statusRaw
        : undefined;
  return {
    id: raw.id,
    role: raw.role,
    text: raw.text,
    thinking: typeof raw.thinking === "string" ? raw.thinking : undefined,
    tools,
    provider: isValidProvider(raw.provider) ? raw.provider : undefined,
    modelLabel: typeof raw.modelLabel === "string" ? raw.modelLabel : undefined,
    effort:
      raw.effort === "low" ||
      raw.effort === "medium" ||
      raw.effort === "high" ||
      raw.effort === "xhigh" ||
      raw.effort === "max"
        ? raw.effort
        : null,
    fromModel: typeof raw.fromModel === "string" ? raw.fromModel : undefined,
    toModel: typeof raw.toModel === "string" ? raw.toModel : undefined,
    status,
    elapsedMs: typeof raw.elapsedMs === "number" && Number.isFinite(raw.elapsedMs) ? raw.elapsedMs : undefined,
    privacyTier: isValidTier(raw.privacyTier) ? raw.privacyTier : undefined,
    createdAt: typeof raw.createdAt === "number" && Number.isFinite(raw.createdAt) ? raw.createdAt : Date.now(),
  };
}

function readAllStoredThreads(): Record<string, CopilotThreadState> {
  try {
    const raw = localStorage.getItem(THREADS_STORAGE_KEY);
    if (!raw) return {};
    const parsed: unknown = JSON.parse(raw);
    if (!isPlainRecord(parsed)) return {};
    const out: Record<string, CopilotThreadState> = {};
    for (const [key, val] of Object.entries(parsed)) {
      if (key === "__proto__" || key === "constructor" || key === "prototype") continue;
      if (!isPlainRecord(val) || !Array.isArray(val.turns)) continue;
      const turns = val.turns.map(sanitizeLoadedTurn).filter((t): t is CopilotChatTurn => t !== null);
      out[key] = {
        documentId: typeof val.documentId === "string" ? val.documentId : key,
        turns,
        compactedSummary: typeof val.compactedSummary === "string" ? val.compactedSummary : null,
        compactedSummaryTier: isValidTier(val.compactedSummaryTier) ? val.compactedSummaryTier : undefined,
        compactedTurnCount:
          typeof val.compactedTurnCount === "number" && Number.isFinite(val.compactedTurnCount)
            ? val.compactedTurnCount
            : 0,
        lastProvider: isValidProvider(val.lastProvider) ? val.lastProvider : null,
        lastModelLabel: typeof val.lastModelLabel === "string" ? val.lastModelLabel : null,
        updatedAt: typeof val.updatedAt === "number" && Number.isFinite(val.updatedAt) ? val.updatedAt : Date.now(),
      };
    }
    return out;
  } catch {
    return {};
  }
}

export function loadCopilotThread(documentId: string): CopilotThreadState {
  const all = readAllStoredThreads();
  if (!Object.prototype.hasOwnProperty.call(all, documentId)) {
    return createEmptyThread(documentId);
  }
  return all[documentId];
}

function sanitizeThreadForStorage(thread: CopilotThreadState, maxThinkingChars = 4096): CopilotThreadState {
  const trimmedTurns = thread.turns.slice(-MAX_TURNS_PER_DOC).map((t) => {
    const safeText = stripSensitiveHistoryPayloads(t.text);
    const safeThinking = t.thinking ? stripSensitiveHistoryPayloads(t.thinking) : undefined;
    return {
      ...t,
      text: safeText.length > 16_000 ? `${safeText.slice(0, 16_000)}…` : safeText,
      thinking:
        safeThinking && maxThinkingChars > 0
          ? safeThinking.length > maxThinkingChars
            ? `${safeThinking.slice(0, maxThinkingChars)}…`
            : safeThinking
          : undefined,
    };
  });
  return {
    ...thread,
    compactedSummary: thread.compactedSummary
      ? stripSensitiveHistoryPayloads(thread.compactedSummary).slice(0, 12_000)
      : null,
    turns: trimmedTurns,
    updatedAt: Date.now(),
  };
}

export function saveCopilotThread(thread: CopilotThreadState): void {
  // Parse existing storage in an isolated helper so corrupted storage never poisons future saves.
  const all = readAllStoredThreads();
  all[thread.documentId] = sanitizeThreadForStorage(thread);
  const sorted = Object.entries(all).sort((a, b) => (b[1].updatedAt ?? 0) - (a[1].updatedAt ?? 0));
  let entries = sorted.slice(0, MAX_PERSISTED_DOCS);

  try {
    let serialized = JSON.stringify(Object.fromEntries(entries));
    // Evict oldest documents first if total exceeds our 1.5 MiB safety cap.
    while (serialized.length > MAX_STORAGE_BYTES && entries.length > 1) {
      entries = entries.slice(0, entries.length - 1);
      serialized = JSON.stringify(Object.fromEntries(entries));
    }
    // If single remaining doc is still too large, drop persisted thinking traces.
    if (serialized.length > MAX_STORAGE_BYTES && entries.length === 1) {
      entries = [[entries[0][0], sanitizeThreadForStorage(entries[0][1], 0)]];
      serialized = JSON.stringify(Object.fromEntries(entries));
    }
    localStorage.setItem(THREADS_STORAGE_KEY, serialized);
  } catch {
    // Last-resort recovery on QuotaExceededError: persist only the active thread without thinking traces.
    try {
      const minimal = { [thread.documentId]: sanitizeThreadForStorage(thread, 0) };
      localStorage.setItem(THREADS_STORAGE_KEY, JSON.stringify(minimal));
    } catch {
      /* ignore unavailable storage */
    }
  }
}

export function estimateThreadTokens(thread: CopilotThreadState): ContextUsageEstimate {
  let chars = typeof thread.compactedSummary === "string" ? thread.compactedSummary.length : 0;
  for (const t of thread.turns) {
    if (t.role === "user" || t.role === "assistant") {
      chars += typeof t.text === "string" ? t.text.length : 0;
      if (t.tools && t.tools.length > 0) {
        chars += t.tools.length * 28;
      }
    }
  }
  const tokens = Math.ceil(chars / 4);
  const pct = Math.min(100, Math.round((tokens / CONTEXT_SOFT_BUDGET_TOKENS) * 100));
  return {
    tokens,
    budgetTokens: CONTEXT_SOFT_BUDGET_TOKENS,
    pct,
    shouldSuggestCompact:
      tokens >= Math.round(CONTEXT_SOFT_BUDGET_TOKENS * 0.6) ||
      thread.turns.filter((t) => t.role === "user" || t.role === "assistant").length >= 10,
  };
}

export function parseSlashCommand(input: string): ParsedSlashCommand {
  const trimmed = input.trim();
  if (!trimmed.startsWith("/")) return null;
  const [cmdRaw, ...restParts] = trimmed.split(/\s+/);
  const cmd = cmdRaw.toLowerCase();
  if (cmd === "/compact") return { kind: "compact" };
  if (cmd === "/clear" || cmd === "/new" || cmd === "/reset") return { kind: "clear" };
  const recipe = getSlashDomainRecipe(cmd);
  if (recipe) {
    return { kind: "recipe", recipe, extraText: restParts.join(" ").trim() };
  }
  if (cmd === "/handoff" || cmd === "/switch") {
    const first = restParts[0]?.toLowerCase() ?? "";
    if (!first) {
      return { kind: "handoff", targetProvider: null, unknownTarget: null, remainder: "" };
    }
    const providerMap: Record<string, ExtendedCopilotProviderId> = {
      claude: "claude",
      codex: "codex",
      chatgpt: "codex",
      openai: "codex",
      gemini: "gemini",
      google: "gemini",
      ollama: "ollama",
      local: "ollama",
      mlx: "mlx_local",
      mlx_local: "mlx_local",
      "mlx-local": "mlx_local",
      "apple-silicon": "mlx_local",
    };
    const target = providerMap[first] ?? null;
    if (!target) {
      return { kind: "handoff", targetProvider: null, unknownTarget: restParts[0] ?? first, remainder: "" };
    }
    const remainder = restParts.slice(1).join(" ").trim();
    return { kind: "handoff", targetProvider: target, unknownTarget: null, remainder };
  }
  return null;
}

function clipSingleLine(text: string, maxChars: number): string {
  const one = stripSensitiveHistoryPayloads(text).replace(/\s+/g, " ").trim();
  if (one.length <= maxChars) return one;
  return `${one.slice(0, Math.max(0, maxChars - 1)).trimEnd()}…`;
}

/**
 * Deterministic instant context compactor (works offline, in air-gapped mode, and across all
 * providers). Summarizes older conversation turns into a dense structured handoff block while
 * preserving the 2 most recent exchanges verbatim for immediate continuity.
 */
export function compactThreadDeterministic(
  thread: CopilotThreadState,
  sceneStatusLine?: string | null,
  privacyTier: PrivacyTier = "open_local_default",
): { thread: CopilotThreadState; compactedCount: number; savedTokens: number } {
  const beforeTokens = estimateThreadTokens(thread).tokens;
  const convoTurns = thread.turns.filter((t) => t.role === "user" || t.role === "assistant");
  if (convoTurns.length === 0) {
    return { thread, compactedCount: 0, savedTokens: 0 };
  }

  // Keep the most recent pair (last user + assistant turn) if there are >= 4 messages;
  // otherwise compact everything so explicit `/compact` always gives a clean summary.
  const keepCount = convoTurns.length >= 4 ? 2 : 0;
  const toCompact = keepCount > 0 ? convoTurns.slice(0, convoTurns.length - keepCount) : convoTurns;
  const kept = keepCount > 0 ? convoTurns.slice(convoTurns.length - keepCount) : [];

  const userGoals: string[] = [];
  const outcomes: string[] = [];
  const toolsUsed = new Set<string>();

  for (const t of toCompact) {
    if (t.role === "user") {
      userGoals.push(`- ${clipSingleLine(t.text, 180)}`);
    } else if (t.role === "assistant") {
      const modelTag = t.modelLabel ? `[${t.modelLabel}] ` : "";
      if (t.text.trim()) {
        outcomes.push(`- ${modelTag}${clipSingleLine(t.text, 220)}`);
      }
      for (const tool of t.tools ?? []) {
        if (tool.status !== "error") toolsUsed.add(tool.tool);
      }
    }
  }

  // Track strictest privacy provenance of compacted material so escalation to metrics_only never leaks.
  const hasOpenOrLocalOrigin =
    (thread.compactedSummary && thread.compactedSummaryTier !== "metrics_only_redaction") ||
    toCompact.some((t) => (t.privacyTier ?? "open_local_default") !== "metrics_only_redaction");
  const summaryTier: PrivacyTier =
    privacyTier === "metrics_only_redaction" && !hasOpenOrLocalOrigin
      ? "metrics_only_redaction"
      : "open_local_default";

  const sections: string[] = ["## Compacted Conversation Context"];
  if (thread.compactedSummary) {
    // Strip repeated wrapper headers so repeated `/compact` stays flat and bounded
    const priorLines = thread.compactedSummary
      .split("\n")
      .filter((l) => {
        const s = l.trim();
        return s.length > 0 && s !== "## Compacted Conversation Context" && s !== "### Earlier Summary";
      })
      .slice(0, 12)
      .join("\n")
      .trim();
    if (priorLines) {
      sections.push("### Earlier Summary", priorLines);
    }
  }
  if (userGoals.length > 0) {
    sections.push("### User Requests & Goals", ...userGoals.slice(-6));
  }
  if (outcomes.length > 0) {
    sections.push("### Completed Work & Decisions", ...outcomes.slice(-6));
  }
  if (toolsUsed.size > 0) {
    sections.push(`### MCP Tools Applied\n${[...toolsUsed].slice(0, 16).join(", ")}`);
  }
  if (sceneStatusLine && sceneStatusLine.trim()) {
    sections.push(`### Latest Canvas State\n${stripSensitiveHistoryPayloads(sceneStatusLine.trim())}`);
  }

  const summary = sections.join("\n");
  const totalCompacted = thread.compactedTurnCount + toCompact.length;
  const compactMarker: CopilotChatTurn = {
    id: `compact-${Date.now().toString(36)}`,
    role: "compact",
    text: `Compacted ${toCompact.length} ${toCompact.length === 1 ? "message" : "messages"} into handoff summary`,
    createdAt: Date.now(),
  };

  const nextThread: CopilotThreadState = {
    ...thread,
    compactedSummary: summary,
    compactedSummaryTier: summaryTier,
    compactedTurnCount: totalCompacted,
    turns: [compactMarker, ...kept],
    updatedAt: Date.now(),
  };

  const afterTokens = estimateThreadTokens(nextThread).tokens;
  return {
    thread: nextThread,
    compactedCount: toCompact.length,
    savedTokens: Math.max(0, beforeTokens - afterTokens),
  };
}

export function isModelTransition(
  thread: CopilotThreadState,
  nextProvider: ExtendedCopilotProviderId,
  nextModelLabel: string,
): boolean {
  const hasPriorConvo =
    Boolean(thread.compactedSummary) ||
    thread.turns.some((t) => t.role === "user" || t.role === "assistant");
  if (!hasPriorConvo || !thread.lastProvider) return false;
  return (
    thread.lastProvider !== nextProvider ||
    (Boolean(thread.lastModelLabel) && thread.lastModelLabel !== nextModelLabel)
  );
}

/**
 * Returns true if historical prose from `originTier` must be redacted before replay to `nextProvider`
 * under `activeTier` (R-18 Privacy Shield). Enforced consistently across ALL providers (including
 * local providers like `mlx_local`/`ollama` and Copy Brief) so switching to a local provider cannot
 * launder lower-tier history under `metrics_only_redaction`.
 */
export function shouldRedactHistoryForTier(
  originTier: PrivacyTier | undefined,
  activeTier: PrivacyTier,
  _nextProvider: ExtendedCopilotProviderId,
): boolean {
  if (activeTier === "open_local_default") return false;
  if (activeTier === "metrics_only_redaction") {
    return originTier !== "metrics_only_redaction";
  }
  // Escalation to airgapped_local_only also withholds open_local_default origin prose (R13-MINOR-1)
  return originTier !== "airgapped_local_only" && originTier !== "metrics_only_redaction";
}

/**
 * Assemble the prompt payload sent to the active CLI, injecting:
 * 1. Live active figure context header (R-18 redacted when `privacyTier !== "open_local_default"`).
 * 2. Optional active Lasso-to-Prompt `ScopedRunPolicy` spatial constraint envelope.
 * 3. Cross-model handoff notice when transitioning between providers/models mid-thread.
 * 4. Compacted session summary + bounded recent multi-turn transcript, strictly enforcing R-18
 *    privacy redaction if the user escalated into `metrics_only_redaction` mid-conversation, and
 *    always stripping embedded `data:image/` blobs from prior turns.
 */
export function buildMultiTurnPrompt(params: {
  thread: CopilotThreadState;
  contextHeader: string;
  userText: string;
  nextProvider: ExtendedCopilotProviderId;
  nextModelLabel: string;
  privacyTier: PrivacyTier;
  scopedPolicy?: ScopedRunPolicy | null;
  docForScope?: FigSmithDocV1 | null;
}): { enrichedPrompt: string; handedOff: boolean; fromLabel: string | null } {
  const { thread, contextHeader, userText, nextProvider, nextModelLabel, privacyTier, scopedPolicy, docForScope } = params;
  const handedOff = isModelTransition(thread, nextProvider, nextModelLabel);
  const fromLabel = handedOff
    ? `${thread.lastProvider ?? "previous"}${thread.lastModelLabel ? ` (${thread.lastModelLabel})` : ""}`
    : null;

  const parts: string[] = [contextHeader];

  if (scopedPolicy && docForScope) {
    const env = buildSpatialPromptEnvelope(
      docForScope,
      scopedPolicy.region,
      userText,
      scopedPolicy,
      privacyTier,
    );
    parts.push(env.systemConstraintBlock);
  }

  if (handedOff) {
    parts.push(
      `# Cross-Model Context Handoff`,
      `You are taking over this FigSmith figure session from ${fromLabel} as ${nextProvider} (${nextModelLabel}). Continue seamlessly from the existing decisions and live canvas state below without redoing completed edits unless requested.`,
    );
  }

  if (thread.compactedSummary) {
    if (shouldRedactHistoryForTier(thread.compactedSummaryTier, privacyTier, nextProvider)) {
      parts.push(
        `## Compacted Conversation Context\n[Prior summary originated under a lower privacy tier and is withheld under R-18 metrics_only_redaction. Inspect the live canvas via MCP tools.]`,
      );
    } else {
      parts.push(stripSensitiveHistoryPayloads(thread.compactedSummary));
    }
  }

  const recentConvo = thread.turns
    .filter((t) => (t.role === "user" || t.role === "assistant") && t.text.trim().length > 0)
    .slice(-8);

  if (recentConvo.length > 0) {
    const historyLines: string[] = ["# Recent Conversation History"];
    let usedChars = 0;
    const selected: string[] = [];
    for (let i = recentConvo.length - 1; i >= 0; i--) {
      const turn = recentConvo[i];
      const speaker =
        turn.role === "user"
          ? "User"
          : `Assistant${turn.modelLabel ? ` (${turn.modelLabel})` : ""}`;
      const toolNote =
        turn.role === "assistant" && turn.tools && turn.tools.length > 0
          ? ` [tools: ${turn.tools.map((x) => x.tool).slice(0, 8).join(", ")}]`
          : "";
      const redacted = shouldRedactHistoryForTier(turn.privacyTier, privacyTier, nextProvider);
      const bodyRaw = redacted
        ? "[prior turn withheld under R-18 metrics_only_redaction]"
        : stripSensitiveHistoryPayloads(turn.text);
      const body = bodyRaw.length > 1800 ? `${bodyRaw.slice(0, 1800)}…` : bodyRaw;
      const entry = `${speaker}${toolNote}: ${body}`;
      if (usedChars + entry.length > MAX_HISTORY_CHARS_FOR_PROMPT && selected.length > 0) {
        break;
      }
      selected.unshift(entry);
      usedChars += entry.length;
    }
    historyLines.push(...selected);
    parts.push(historyLines.join("\n\n"));
  }

  parts.push(`# Latest User Request\n${userText.trim()}`);
  return {
    enrichedPrompt: parts.join("\n\n"),
    handedOff,
    fromLabel,
  };
}

export const PROVIDER_INSTALL_HINTS: Record<
  ExtendedCopilotProviderId,
  { cmd: string; signInLabel: string }
> = {
  claude: {
    cmd: "npm i -g @anthropic-ai/claude-code",
    signInLabel: "Sign in with Claude",
  },
  codex: {
    cmd: "npm i -g @openai/codex",
    signInLabel: "Sign in with ChatGPT",
  },
  gemini: {
    cmd: "npm i -g @google/gemini-cli",
    signInLabel: "Sign in with Google",
  },
  ollama: {
    cmd: "brew install ollama && ollama serve",
    signInLabel: "Check local Ollama",
  },
  mlx_local: {
    cmd: "pip install mlx-lm && mlx_lm.server --model mlx-community/Qwen2.5-14B-Instruct-4bit --port 8080",
    signInLabel: "Check local MLX server",
  },
};
