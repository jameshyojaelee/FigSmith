import { describe, expect, it } from "vitest";
import {
  CLI_DEFAULT_MODEL,
  CUSTOM_MODEL,
  DEFAULT_PREFS,
  PROVIDER_MODELS,
  buildModelOptions,
  isClaude56OrRollingSelection,
  resolveEffectiveModel,
} from "../ui/copilotModels";

describe("Personal AI copilot model catalog", () => {
  it("defaults Claude to pinned claude-sonnet-5-5 and exposes 5.5, 5.2, 5.6, 4.6, and aliases", () => {
    expect(DEFAULT_PREFS.models.claude).toBe("claude-sonnet-5-5");

    const claudeIds = PROVIDER_MODELS.claude.map((m) => m.value);
    for (const id of [
      "claude-sonnet-5-5",
      "claude-opus-5-5",
      "claude-haiku-5-5",
      "claude-fable-5-2",
      "claude-mythos-5-2[1m]",
      "claude-opus-5",
      "claude-sonnet-5",
      "claude-haiku-5",
      "claude-opus-5-6",
      "claude-sonnet-5-6",
      "claude-opus-4-6",
      "claude-sonnet-4-6",
      "sonnet",
      "opus",
      "haiku",
      CLI_DEFAULT_MODEL,
      CUSTOM_MODEL,
    ]) {
      expect(claudeIds).toContain(id);
    }

    // 5.5 pinned models appear ahead of 5.6 and rolling aliases
    expect(claudeIds.indexOf("claude-sonnet-5-5")).toBeLessThan(claudeIds.indexOf("claude-sonnet-5-6"));
    expect(claudeIds.indexOf("claude-opus-5-5")).toBeLessThan(claudeIds.indexOf("claude-opus-5-6"));
    expect(claudeIds.indexOf("claude-fable-5-2")).toBeLessThan(claudeIds.indexOf("sonnet"));
    expect(claudeIds.indexOf("claude-opus-5")).toBeLessThan(claudeIds.indexOf("claude-opus-5-6"));
    expect(claudeIds.indexOf("claude-sonnet-5")).toBeLessThan(claudeIds.indexOf("claude-sonnet-5-6"));
    expect(claudeIds.indexOf("claude-haiku-5")).toBeLessThan(claudeIds.indexOf("claude-opus-5-6"));
  });

  it("flags Claude 5.6 and rolling opus/sonnet aliases for the science-warning hint, but not 5.5/5.2/4.6", () => {
    expect(isClaude56OrRollingSelection("claude", "claude-opus-5-6", "")).toBe(true);
    expect(isClaude56OrRollingSelection("claude", "claude-sonnet-5-6", "")).toBe(true);
    expect(isClaude56OrRollingSelection("claude", "opus", "")).toBe(true);
    expect(isClaude56OrRollingSelection("claude", "sonnet", "")).toBe(true);
    expect(isClaude56OrRollingSelection("claude", CUSTOM_MODEL, "claude-opus-5-6-20261201")).toBe(true);

    expect(isClaude56OrRollingSelection("claude", "claude-sonnet-5-5", "")).toBe(false);
    expect(isClaude56OrRollingSelection("claude", "claude-opus-5-5", "")).toBe(false);
    expect(isClaude56OrRollingSelection("claude", "claude-fable-5-2", "")).toBe(false);
    expect(isClaude56OrRollingSelection("claude", "claude-mythos-5-2[1m]", "")).toBe(false);
    expect(isClaude56OrRollingSelection("claude", "claude-opus-5", "")).toBe(false);
    expect(isClaude56OrRollingSelection("claude", "claude-sonnet-5", "")).toBe(false);
    expect(isClaude56OrRollingSelection("claude", "claude-haiku-5", "")).toBe(false);
    expect(isClaude56OrRollingSelection("claude", "claude-opus-4-6", "")).toBe(false);
    expect(isClaude56OrRollingSelection("claude", CLI_DEFAULT_MODEL, "")).toBe(false);
    expect(isClaude56OrRollingSelection("codex", "gpt-6.3-astra", "")).toBe(false);
  });

  it("exposes rich presets for Codex, Gemini, and Ollama while merging detected models first", () => {
    expect(PROVIDER_MODELS.codex.map((m) => m.value)).toEqual(
      expect.arrayContaining(["gpt-6.3-astra", "gpt-6.2-sol", "gpt-6-astra", "gpt-5.4", "gpt-5.3-codex"]),
    );
    expect(PROVIDER_MODELS.gemini.map((m) => m.value)).toEqual(
      expect.arrayContaining(["gemini-4-neon", "gemini-4-carbon", "gemini-3.8-flash", "gemini-2.5-pro"]),
    );

    const merged = buildModelOptions("ollama", ["llama3.3", "biomistral:7b"]);
    expect(merged[0].value).toBe("llama3.3");
    expect(merged[0].badge).toBe("Installed");
    expect(merged[1].value).toBe("biomistral:7b");
    expect(merged.filter((m) => m.value === "llama3.3")).toHaveLength(1);
  });

  it("resolves pinned, CLI default, and custom [1m] model selections accurately", () => {
    expect(resolveEffectiveModel("claude-opus-5-5", "")).toBe("claude-opus-5-5");
    expect(resolveEffectiveModel(CLI_DEFAULT_MODEL, "ignored")).toBeNull();
    expect(resolveEffectiveModel(CUSTOM_MODEL, "  claude-opus-5-5[1m]  ")).toBe("claude-opus-5-5[1m]");
    expect(resolveEffectiveModel(CUSTOM_MODEL, "   ")).toBeNull();
  });
});
