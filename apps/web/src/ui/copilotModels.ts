import type { CopilotEffort, CopilotProviderId } from "../bridge/platform";
import type { PickerOption } from "./Picker";

export const CLI_DEFAULT_MODEL = "__cli_default__";
export const CUSTOM_MODEL = "__custom__";
export const PREFS_KEY = "figsmith.copilot.prefs.v1";

export type ProviderModelPreset = {
  value: string;
  label: string;
  badge?: string;
  subtitle?: string;
  searchText?: string;
};

/**
 * Curated per-provider model presets for the Personal AI drawer.
 *
 * For Claude, explicit 5.5 and 5.2 series IDs are listed ahead of 5.6 and
 * rolling aliases (`sonnet`/`opus`) so researchers can avoid 5.6 false-positive
 * science refusals without manually typing model strings.
 */
export const PROVIDER_MODELS: Record<CopilotProviderId, ProviderModelPreset[]> = {
  claude: [
    {
      value: "claude-sonnet-5-5",
      label: "Claude Sonnet 5.5",
      badge: "Recommended",
      subtitle: "Pinned 5.5 — fast & reliable for science figures",
      searchText: "claude sonnet 5.5 5-5 recommended science",
    },
    {
      value: "claude-opus-5-5",
      label: "Claude Opus 5.5",
      badge: "5.5 Flagship",
      subtitle: "Pinned 5.5 — deep synthesis without 5.6 science warnings",
      searchText: "claude opus 5.5 5-5 flagship science",
    },
    {
      value: "claude-haiku-5-5",
      label: "Claude Haiku 5.5",
      badge: "5.5 Fast",
      subtitle: "Pinned 5.5 — quick layout & label edits",
      searchText: "claude haiku 5.5 5-5 fast",
    },
    {
      value: "claude-fable-5-2",
      label: "Claude Fable 5.2",
      badge: "5.2",
      subtitle: "Pinned 5.2 — creative schematic & visual synthesis",
      searchText: "claude fable 5.2 5-2",
    },
    {
      value: "claude-mythos-5-2[1m]",
      label: "Claude Mythos 5.2 (1M)",
      badge: "5.2 · 1M",
      subtitle: "Pinned 5.2 with 1M context window",
      searchText: "claude mythos 5.2 5-2 1m long context",
    },
    {
      value: "claude-opus-5",
      label: "Claude Opus 5",
      badge: "5 Series",
      subtitle: "Pinned 5 series: deep synthesis without 5.6 science warnings",
      searchText: "claude opus 5 series science",
    },
    {
      value: "claude-sonnet-5",
      label: "Claude Sonnet 5",
      badge: "5 Series",
      subtitle: "Pinned 5 series: balanced reasoning for science figures",
      searchText: "claude sonnet 5 series science",
    },
    {
      value: "claude-haiku-5",
      label: "Claude Haiku 5",
      badge: "5 Fast",
      subtitle: "Pinned 5 series: quick layout & label edits",
      searchText: "claude haiku 5 series fast",
    },
    {
      value: "claude-opus-5-6",
      label: "Claude Opus 5.6",
      badge: "5.6",
      subtitle: "Pinned 5.6 flagship (may trigger stricter bio/chem warnings)",
      searchText: "claude opus 5.6 5-6",
    },
    {
      value: "claude-sonnet-5-6",
      label: "Claude Sonnet 5.6",
      badge: "5.6",
      subtitle: "Pinned 5.6 (may trigger stricter bio/chem warnings)",
      searchText: "claude sonnet 5.6 5-6",
    },
    {
      value: "claude-opus-4-6",
      label: "Claude Opus 4.6",
      badge: "4.6",
      subtitle: "Legacy pinned 4.6 flagship",
      searchText: "claude opus 4.6 4-6 legacy",
    },
    {
      value: "claude-sonnet-4-6",
      label: "Claude Sonnet 4.6",
      badge: "4.6",
      subtitle: "Legacy pinned 4.6",
      searchText: "claude sonnet 4.6 4-6 legacy",
    },
    {
      value: "sonnet",
      label: "Claude Sonnet (latest alias)",
      badge: "Alias",
      subtitle: "Rolling CLI alias (--model sonnet; resolves to latest)",
      searchText: "claude sonnet alias latest",
    },
    {
      value: "opus",
      label: "Claude Opus (latest alias)",
      badge: "Alias",
      subtitle: "Rolling CLI alias (--model opus; resolves to latest)",
      searchText: "claude opus alias latest",
    },
    {
      value: "haiku",
      label: "Claude Haiku (latest alias)",
      badge: "Alias",
      subtitle: "Rolling CLI alias (--model haiku; resolves to latest)",
      searchText: "claude haiku alias latest",
    },
    { value: CLI_DEFAULT_MODEL, label: "CLI default", subtitle: "Inherit ~/.claude/settings.json" },
    { value: CUSTOM_MODEL, label: "Custom model ID…", subtitle: "Enter any exact Claude model name (e.g. claude-opus-5-5[1m])" },
  ],
  codex: [
    { value: "gpt-6.3-astra", label: "GPT-6.3 Astra", badge: "Flagship", subtitle: "Highest-craft scientific & visual reasoning" },
    { value: "gpt-6.2-astra", label: "GPT-6.2 Astra", subtitle: "Balanced Astra reasoning" },
    { value: "gpt-6.2-sol", label: "GPT-6.2 Sol", subtitle: "Fast Sol 6.2 reasoning" },
    { value: "gpt-6.1-terra", label: "GPT-6.1 Terra", subtitle: "Fast high-throughput model" },
    { value: "gpt-6.1-sol", label: "GPT-6.1 Sol", subtitle: "Balanced Sol 6.1 model" },
    { value: "gpt-6-astra", label: "GPT-6 Astra", subtitle: "GPT-6 series flagship" },
    { value: "gpt-6-sol", label: "GPT-6 Sol", subtitle: "GPT-6 series balanced" },
    { value: "gpt-6-luna", label: "GPT-6 Luna", subtitle: "GPT-6 lightweight model" },
    { value: "gpt-5.4", label: "GPT-5.4", subtitle: "General-purpose GPT-5.4 Codex model" },
    { value: "gpt-5.4-mini", label: "GPT-5.4 Mini", subtitle: "Lightweight GPT-5.4 model" },
    { value: "gpt-5.3-codex", label: "GPT-5.3 Codex", subtitle: "Pinned GPT-5.3 Codex model" },
    { value: CLI_DEFAULT_MODEL, label: "CLI default", subtitle: "Inherit ~/.codex/config.toml" },
    { value: CUSTOM_MODEL, label: "Custom model ID…", subtitle: "Enter any exact Codex model name" },
  ],
  gemini: [
    { value: "gemini-4-neon", label: "Gemini 4 Neon", badge: "4 Series", subtitle: "High-speed Gemini 4 reasoning" },
    { value: "gemini-4-carbon", label: "Gemini 4 Carbon", badge: "4 Series", subtitle: "Deep Gemini 4 reasoning" },
    { value: "gemini-3.8-flash", label: "Gemini 3.8 Flash", badge: "Fast", subtitle: "Fast Gemini 3.8 model" },
    { value: "gemini-3.1-pro-preview", label: "Gemini 3.1 Pro Preview", badge: "Pro", subtitle: "Gemini 3.1 Pro preview" },
    { value: "gemini-3.5-flash-lite", label: "Gemini 3.5 Flash-Lite", subtitle: "Lightweight low-latency model" },
    { value: "gemini-2.5-pro", label: "Gemini 2.5 Pro", badge: "Pro", subtitle: "Strongest 2.5 reasoning via Gemini CLI" },
    { value: "gemini-2.5-flash", label: "Gemini 2.5 Flash", badge: "Fast", subtitle: "Low-latency 2.5 figure edits" },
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
  mlx_local: [
    {
      value: "mlx-community/Qwen2.5-14B-Instruct-4bit",
      label: "Qwen 2.5 14B (MLX 4-bit)",
      badge: "MLX Local",
      subtitle: "Recommended Apple Silicon loopback model (127.0.0.1:8080)",
      searchText: "mlx apple silicon qwen 2.5 14b local loopback",
    },
    {
      value: "mlx-community/Qwen2.5-32B-Instruct-4bit",
      label: "Qwen 2.5 32B (MLX 4-bit)",
      badge: "MLX Pro",
      subtitle: "High-accuracy local figure & pathway synthesis on 32GB+ Mac",
      searchText: "mlx apple silicon qwen 2.5 32b pro local",
    },
    {
      value: "mlx-community/Llama-3.3-70B-Instruct-4bit",
      label: "Llama 3.3 70B (MLX 4-bit)",
      badge: "MLX 70B",
      subtitle: "Flagship local Apple Silicon model (64GB+ unified memory)",
      searchText: "mlx apple silicon llama 3.3 70b flagship local",
    },
    {
      value: "mlx-community/DeepSeek-R1-Distill-Qwen-14B-4bit",
      label: "DeepSeek-R1 14B (MLX 4-bit)",
      badge: "MLX Reason",
      subtitle: "Air-gapped chain-of-thought scientific layout planning",
      searchText: "mlx apple silicon deepseek r1 14b reason local",
    },
    {
      value: CUSTOM_MODEL,
      label: "Custom MLX model ID…",
      subtitle: "Served by http://127.0.0.1:8080/v1/models",
    },
  ],
};

export const PROVIDER_EFFORTS: Partial<Record<CopilotProviderId, { id: CopilotEffort; label: string }[]>> = {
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

export type CopilotPrefs = {
  provider: CopilotProviderId;
  models: Partial<Record<CopilotProviderId, string>>;
  customModels: Partial<Record<CopilotProviderId, string>>;
  efforts: Partial<Record<CopilotProviderId, CopilotEffort>>;
};

export const DEFAULT_PREFS: CopilotPrefs = {
  provider: "claude",
  models: {
    claude: "claude-sonnet-5-5",
    codex: "gpt-6.3-astra",
    gemini: "gemini-4-neon",
    ollama: "qwen2.5:14b",
    mlx_local: "mlx-community/Qwen2.5-14B-Instruct-4bit",
  },
  customModels: {},
  efforts: {
    claude: "high",
    codex: "medium",
  },
};

export function loadCopilotPrefs(): CopilotPrefs {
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

export function saveCopilotPrefs(prefs: CopilotPrefs) {
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify(prefs));
  } catch {
    /* ignore storage errors */
  }
}

export function buildModelOptions(
  provider: CopilotProviderId,
  detectedModels?: readonly string[],
): PickerOption<string>[] {
  const base = PROVIDER_MODELS[provider] ?? [];
  if (!detectedModels || detectedModels.length === 0) return base;
  const seen = new Set<string>();
  const merged: PickerOption<string>[] = [];
  for (const m of detectedModels) {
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
}

export function resolveEffectiveModel(choice: string, customModelValue: string): string | null {
  if (choice === CLI_DEFAULT_MODEL) return null;
  if (choice === CUSTOM_MODEL) return customModelValue.trim() || null;
  return choice;
}

/**
 * Returns true when the active Claude selection targets 5.6 or a rolling alias
 * (`opus`/`sonnet`) that resolves to 5.6, so the UI can show a quiet tip pointing
 * researchers toward pinned 5.5 / 5.2 models if they hit bio/chem warnings.
 */
export function isClaude56OrRollingSelection(
  provider: CopilotProviderId,
  choice: string,
  customModelValue: string,
): boolean {
  if (provider !== "claude") return false;
  const eff = resolveEffectiveModel(choice, customModelValue);
  if (!eff) return false;
  const norm = eff.toLowerCase();
  return (
    norm === "opus" ||
    norm === "sonnet" ||
    norm.startsWith("claude-opus-5-6") ||
    norm.startsWith("claude-sonnet-5-6")
  );
}
