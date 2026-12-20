#!/usr/bin/env node
// Zero-logic npm launcher (<15 KB) delegating to the native pure-Rust figsmith CLI binary (Ruling R-07).
import { execFileSync } from "node:child_process";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);

const PLATFORM_PACKAGES = {
  "darwin-arm64": "@figsmith/cli-darwin-arm64",
  "darwin-x64": "@figsmith/cli-darwin-x64",
  "linux-x64": "@figsmith/cli-linux-x64",
  "linux-arm64": "@figsmith/cli-linux-arm64",
  "win32-x64": "@figsmith/cli-win32-x64",
  "win32-arm64": "@figsmith/cli-win32-arm64",
};

const key = `${process.platform}-${process.arch}`;
const pkgName = PLATFORM_PACKAGES[key];
const binName = process.platform === "win32" ? "figsmith.exe" : "figsmith";

let binPath = binName;
if (pkgName) {
  try {
    binPath = require.resolve(`${pkgName}/bin/${binName}`);
  } catch {
    // Fall back to `figsmith` on PATH (e.g. Homebrew or local cargo build)
  }
}

try {
  execFileSync(binPath, process.argv.slice(2), { stdio: "inherit" });
} catch (err) {
  if (typeof err?.status === "number") {
    process.exit(err.status);
  }
  console.error(
    `figsmith: failed to launch native binary (${binPath}). Install via Homebrew or build with cargo.`
  );
  process.exit(1);
}
