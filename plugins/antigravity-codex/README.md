# FigSmith for Antigravity & OpenAI Codex CLI

Drop-in setup for connecting FigSmith's **38 vetted-vector MCP tools** (`29` V1 static + `6` Motion Studio + `3` V4 authoring: `add_data_plot`, `add_protein`, `add_vector_path`) and **7 bundled prompts** along with the canonical [`skills/figsmith-figure-harness/SKILL.md`](../../skills/figsmith-figure-harness/SKILL.md) skill to **Google Antigravity** and **OpenAI Codex CLI** — using your own personal subscription with zero extra API keys.

## Automated One-Command Setup (Recommended)

```bash
# Preview target paths without writing
npx -y @figsmith/cli install-agent --host antigravity --dry-run
npx -y @figsmith/cli install-agent --host codex --dry-run

# Install native binary MCP registration + skill copy
npx -y @figsmith/cli install-agent --host all
```

> Replace `npx -y @figsmith/cli` with the absolute path to your standalone native `figsmith` CLI binary (installed via Homebrew, the static HPC release archive, or `cargo install --path crates/figsmith-cli`) for zero-Node startup and offline reliability.

---

## Manual Setup — Google Antigravity

1. **Install the skill:** Copy [`skills/figsmith-figure-harness/SKILL.md`](../../skills/figsmith-figure-harness/SKILL.md) to:
   ```bash
   mkdir -p ~/.gemini/config/skills/figsmith-figure-harness
   cp skills/figsmith-figure-harness/SKILL.md ~/.gemini/config/skills/figsmith-figure-harness/SKILL.md
   ```
2. **Register the MCP server** in `~/.gemini/config/mcp_config.json`:
   ```json
   {
     "mcpServers": {
       "figsmith-mcp": {
         "command": "npx",
         "args": ["-y", "@figsmith/cli", "mcp", "stdio"]
       }
     }
   }
   ```

---

## Manual Setup — OpenAI Codex CLI

1. **Install the skill:** Copy [`skills/figsmith-figure-harness/SKILL.md`](../../skills/figsmith-figure-harness/SKILL.md) to:
   ```bash
   mkdir -p ~/.agents/skills/figsmith-figure-harness
   cp skills/figsmith-figure-harness/SKILL.md ~/.agents/skills/figsmith-figure-harness/SKILL.md
   ```
2. **Register the MCP server** in `~/.codex/config.toml` (or `$CODEX_HOME/config.toml`):
   ```toml
   [mcp_servers.figsmith]
   command = "npx"
   args = ["-y", "@figsmith/cli", "mcp", "stdio"]
   ```

---

## Privacy Shield Reminder (`Ruling R-18`)

To block all raster/linked-panel visual previews (`PRIVACY_PIXEL_REDACTED`) when working on unpublished microscopy or clinical figures with a cloud-backed model, pass `"FIGSMITH_PRIVACY_TIER": "metrics_only_redaction"` in the MCP server's `env` block.
