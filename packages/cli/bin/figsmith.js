#!/usr/bin/env node
// Zero-logic npm launcher (<15 KB) delegating to the native pure-Rust figsmith CLI binary (Ruling R-07).
import { execFileSync } from "node:child_process";
import { realpathSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

export const PLATFORM_PACKAGES = Object.freeze({
  "darwin-arm64": "@figsmith/cli-darwin-arm64",
  "darwin-x64": "@figsmith/cli-darwin-x64",
  "linux-x64": "@figsmith/cli-linux-x64",
  "linux-arm64": "@figsmith/cli-linux-arm64",
  "win32-x64": "@figsmith/cli-win32-x64",
  "win32-arm64": "@figsmith/cli-win32-arm64",
});

export function resolveBinaryPath({
  platform = process.platform,
  arch = process.arch,
  env = process.env,
  resolvePkg = createRequire(import.meta.url).resolve,
} = {}) {
  const override = env?.FIGSMITH_BIN?.trim();
  if (override) {
    return { binPath: override, source: "env" };
  }

  const binName = platform === "win32" ? "figsmith.exe" : "figsmith";
  const pkgName = PLATFORM_PACKAGES[`${platform}-${arch}`];
  if (pkgName) {
    try {
      const resolved = resolvePkg(`${pkgName}/bin/${binName}`);
      return { binPath: resolved, source: pkgName };
    } catch {
      // Optional platform package not installed; fall back to `figsmith` on PATH.
    }
  }

  return { binPath: binName, source: "path" };
}

export function runCli(argv = process.argv.slice(2), options = {}) {
  const { binPath } = resolveBinaryPath(options);
  const stdio = options.stdio ?? "inherit";
  const execFn = options.execFn ?? execFileSync;

  try {
    execFn(binPath, argv, { stdio });
    return 0;
  } catch (err) {
    if (typeof err?.status === "number") {
      return err.status;
    }
    if (err?.signal) {
      return 128;
    }
    const writeErr = options.onError ?? ((msg) => console.error(msg));
    writeErr(
      `figsmith: failed to launch native binary (${binPath}). ` +
        "Install via Homebrew (brew install --cask figsmith), GitHub Releases, or `cargo build -p figsmith-cli`."
    );
    return 1;
  }
}

function isDirectExecution() {
  if (!process.argv[1]) {
    return false;
  }
  try {
    return realpathSync(process.argv[1]) === realpathSync(fileURLToPath(import.meta.url));
  } catch {
    return false;
  }
}

if (isDirectExecution()) {
  process.exit(runCli());
}
