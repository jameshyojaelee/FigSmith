# FigSmith Agent & Developer Fast-Tooling Guide

## Fast Code Search
- **NEVER run `grep -rn` across the repo root or `crates/` / `apps/`** (crawls `target/`, `node_modules/`, and `out/` — historical `grep -rn` calls wasted **76.8 minutes**).
- **ALWAYS use `git grep`**:
  ```bash
  git grep -n "pattern" -- crates/ apps/ packages/ scripts/
  ```

## Fast Rust, Web & Playwright Workflows
- All standalone Cargo manifests (root workspace, `apps/desktop/src-tauri`, `crates/tauri-plugin-figsmith`) use `[profile.dev] debug = "line-tables-only"` and `[profile.dev.package."*"] opt-level = 2, debug = 0`.
- Target the specific crate during iteration (e.g. `cargo test -p figsmith-core`) before running the full workspace.
- `apps/web/playwright.config.ts` runs with `fullyParallel: true` across multiple local workers against `vite preview`.
