import { expect, test } from "@playwright/test";

test("Copilot live thinking, tool pills, 1-click sign-in, cross-model handoff, and /compact", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.addInitScript(() => {
    const listeners: Record<string, ((ev: { payload: unknown }) => void)[]> = {};
    let codexSignedIn = false;
    const recordedPrompts: { provider: string; prompt: string }[] = [];
    (window as unknown as Record<string, unknown>).__recordedCopilotPrompts = recordedPrompts;

    const emit = (event: string, payload: unknown) => {
      for (const cb of listeners[event] ?? []) cb({ payload });
    };

    (window as unknown as Record<string, unknown>).__TAURI__ = {
      event: {
        listen: async (event: string, cb: (ev: { payload: unknown }) => void) => {
          listeners[event] ??= [];
          listeners[event].push(cb);
          return () => {
            listeners[event] = (listeners[event] ?? []).filter((f) => f !== cb);
          };
        },
      },
    };

    (window as unknown as Record<string, unknown>).__TAURI_INTERNALS__ = {
      invoke: async (cmd: string, args?: Record<string, any>) => {
        if (cmd === "get_platform_capabilities") {
          return { os: "macos", titlebarInsetPx: 78, bundledFonts: ["Arimo", "STIX Two Math"] };
        }
        if (cmd === "get_privacy_tier") return "open_local_default";
        if (cmd === "set_privacy_tier") return args?.tier ?? "open_local_default";
        if (cmd === "discover_biosuite_peers") return [];
        if (cmd === "detect_external_vector_apps") return [];
        if (cmd === "list_system_fonts") return ["Arimo", "STIX Two Math"];
        if (cmd === "sync_active_document") return { documentId: "ok", rev: 0 };
        if (cmd === "get_desktop_runtime_info") {
          return {
            app: "figsmith",
            identifier: "org.figsmith.desktop",
            version: "0.3.0",
            pid: 4242,
            host: "127.0.0.1",
            port: 47861,
            wsUrl: "ws://127.0.0.1:47861/ws",
            mcpHttpUrl: "http://127.0.0.1:47861/mcp",
            runtimeFile: "~/.figsmith/desktop-runtime.json",
            protocolScheme: "figasset",
            biosuitePorts: { figsmith: 47861, pstash: 47821, flowcyto: 47831, sigcurve: 47841, pixelogy: 47851 },
            ownedRuntimeFile: true,
          };
        }
        if (cmd === "copilot_detect_providers") {
          return {
            privacyTier: "open_local_default",
            mcpHttpUrl: "http://127.0.0.1:47861/mcp",
            skillAvailable: true,
            providers: [
              {
                provider: "claude",
                displayName: "Claude Code",
                localOnly: false,
                available: true,
                binaryPath: "/usr/local/bin/claude",
                allowedUnderPrivacy: true,
                blockedReason: null,
                authStatus: "signed_in",
                authLabel: "Claude Max",
                canSignIn: false,
              },
              {
                provider: "codex",
                displayName: "Codex CLI",
                localOnly: false,
                available: true,
                binaryPath: "/usr/local/bin/codex",
                allowedUnderPrivacy: true,
                blockedReason: null,
                authStatus: codexSignedIn ? "signed_in" : "signed_out",
                authLabel: codexSignedIn ? "ChatGPT" : null,
                canSignIn: !codexSignedIn,
              },
              {
                provider: "gemini",
                displayName: "Gemini CLI",
                localOnly: false,
                available: true,
                binaryPath: "/usr/local/bin/gemini",
                allowedUnderPrivacy: true,
                blockedReason: null,
                authStatus: "signed_in",
                authLabel: "Google OAuth",
                canSignIn: false,
              },
              {
                provider: "ollama",
                displayName: "Ollama (Local)",
                localOnly: true,
                available: true,
                binaryPath: "/usr/local/bin/ollama",
                allowedUnderPrivacy: true,
                blockedReason: null,
                authStatus: "local_running",
                authLabel: "Running · 2 local models",
                detectedModels: ["qwen3:14b", "deepseek-r1:14b"],
                canSignIn: false,
              },
            ],
          };
        }
        if (cmd === "copilot_sign_in") {
          const prov = args?.provider;
          emit("figsmith:copilot-auth", {
            provider: prov,
            status: "browser_opened",
            message: "Finish signing in to Codex CLI in your browser…",
            authUrl: "https://auth.openai.com/oauth/authorize?client_id=codex",
          });
          await new Promise((r) => setTimeout(r, 40));
          codexSignedIn = true;
          emit("figsmith:copilot-auth", {
            provider: prov,
            status: "signed_in",
            message: "Signed in to ChatGPT.",
          });
          return {
            provider: prov,
            signedIn: true,
            authStatus: "signed_in",
            authLabel: "ChatGPT",
            message: "Signed in to ChatGPT.",
          };
        }
        if (cmd === "copilot_run_prompt") {
          const reqId = args?.requestId ?? "req-1";
          const prov = args?.request?.provider ?? "claude";
          recordedPrompts.push({ provider: prov, prompt: String(args?.request?.prompt ?? "") });

          emit("figsmith:copilot-stream", {
            requestId: reqId,
            kind: "thinking_delta",
            phase: "Reasoning…",
            text: "Planning receptor geometry and scale bar placement.",
          });
          await new Promise((r) => setTimeout(r, 30));
          emit("figsmith:copilot-stream", {
            requestId: reqId,
            kind: "tool_start",
            phase: "Running search_icons…",
            tool: "search_icons",
          });
          emit("figsmith:copilot-stream", {
            requestId: reqId,
            kind: "tool_done",
            tool: "search_icons",
            ok: true,
          });
          emit("figsmith:copilot-stream", {
            requestId: reqId,
            kind: "delta",
            phase: "Responding…",
            text: prov === "codex" ? "Codex refined scale bars seamlessly." : "Claude drafted receptor layout.",
          });
          emit("figsmith:copilot-stream", { requestId: reqId, kind: "done", ok: true });
          return {
            provider: prov,
            binaryPath: `/usr/local/bin/${prov}`,
            args: [],
            privacyTier: "open_local_default",
            executed: true,
            exitCode: 0,
            timedOut: false,
            cancelled: false,
            thinking: "Planning receptor geometry and scale bar placement.",
            stdout: prov === "codex" ? "Codex refined scale bars seamlessly." : "Claude drafted receptor layout.",
            stderr: "",
            modifiedDocs: [],
          };
        }
        return null;
      },
    };
  });

  await page.goto("/?view=studio");
  await page.getByTestId("header-copilot-btn").click();
  const drawer = page.getByTestId("personal-ai-drawer");
  await expect(drawer.getByTestId("mcp-bridge-badge")).toHaveText("MCP connected");

  // 1. Effortless already-signed-in auto-detection for Claude
  await expect(drawer.getByTestId("ai-auth-strip")).toContainText("Connected · Claude Max");

  // 2. Run Turn 1 with Claude and verify live thinking trace + tool pill + output
  await drawer.locator("#ai-prompt-textarea").fill("Draft a GPCR signaling pathway");
  await drawer.getByRole("button", { name: "Run Copilot" }).click();
  await expect(drawer.getByTestId("ai-copilot-output")).toContainText("Claude drafted receptor layout.");
  await expect(drawer.getByTestId("ai-tool-pills")).toContainText("search_icons");
  const thinking = drawer.getByTestId("ai-thinking-trace").first();
  await expect(thinking).toBeVisible();

  // Verify user-controlled Thinking toggle stays open while typing in textarea!
  await thinking.locator("summary").click();
  await expect(thinking).toHaveAttribute("open", "");
  await drawer.locator("#ai-prompt-textarea").fill("typing should not collapse thinking");
  await expect(thinking).toHaveAttribute("open", "");

  // 3. Switch provider to Codex mid-chat -> 1-click sign-in -> flips to Connected · ChatGPT
  await drawer.locator("#ai-provider-select").click();
  await page.getByRole("option", { name: /Codex CLI/ }).click();
  await expect(drawer.getByTestId("ai-auth-strip")).toContainText("Not signed in to Codex CLI");
  await drawer.getByTestId("ai-signin-btn").click();
  await expect(drawer.getByTestId("ai-auth-strip")).toContainText("Connected · ChatGPT");

  // 4. Handoff preview visible -> send Turn 2 -> Cross-Model Context Handoff injected!
  await expect(drawer.getByTestId("ai-handoff-preview")).toContainText("Codex CLI");
  await drawer.locator("#ai-prompt-textarea").fill("Refine scale bars and panel alignment");
  await drawer.getByRole("button", { name: "Run Copilot" }).click();
  await expect(drawer.getByTestId("ai-handoff-pill")).toContainText("Handed off context");
  await expect(drawer.getByTestId("ai-copilot-output")).toContainText("Codex refined scale bars seamlessly.");

  const recorded = await page.evaluate(
    () => (window as unknown as Record<string, any>).__recordedCopilotPrompts as { provider: string; prompt: string }[],
  );
  expect(recorded).toHaveLength(2);
  expect(recorded[1].provider).toBe("codex");
  expect(recorded[1].prompt).toContain("# Cross-Model Context Handoff");
  expect(recorded[1].prompt).toContain("Claude drafted receptor layout.");

  // 5. Compact conversation cleanly via Compact button
  await drawer.getByTestId("ai-compact-btn").click();
  await expect(drawer.getByTestId("ai-compact-pill")).toContainText("Compacted 2 messages");
});
