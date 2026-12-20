import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { chmodSync, mkdtempSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { PLATFORM_PACKAGES, resolveBinaryPath, runCli } from "../bin/figsmith.js";

const __dirname = dirname(fileURLToPath(import.meta.url));
const PKG_ROOT = resolve(__dirname, "..");
const BIN_SCRIPT = join(PKG_ROOT, "bin", "figsmith.js");

test("resolves all 6 supported platform optionalDependencies and falls back to PATH", () => {
  for (const [key, expectedPkg] of Object.entries(PLATFORM_PACKAGES)) {
    const [platform, arch] = key.split("-");
    const expectedBin = platform === "win32" ? "figsmith.exe" : "figsmith";
    let requested = null;

    const hit = resolveBinaryPath({
      platform,
      arch,
      env: {},
      resolvePkg: (spec) => {
        requested = spec;
        return `/fake/node_modules/${spec}`;
      },
    });

    assert.equal(requested, `${expectedPkg}/bin/${expectedBin}`);
    assert.equal(hit.binPath, `/fake/node_modules/${expectedPkg}/bin/${expectedBin}`);
    assert.equal(hit.source, expectedPkg);

    const fallback = resolveBinaryPath({
      platform,
      arch,
      env: {},
      resolvePkg: () => {
        throw new Error("MODULE_NOT_FOUND");
      },
    });
    assert.equal(fallback.binPath, expectedBin);
    assert.equal(fallback.source, "path");
  }

  const unsupported = resolveBinaryPath({ platform: "freebsd", arch: "x64", env: {} });
  assert.equal(unsupported.binPath, "figsmith");
  assert.equal(unsupported.source, "path");
});

test("honors FIGSMITH_BIN environment override before optionalDependencies", () => {
  const res = resolveBinaryPath({
    platform: "darwin",
    arch: "arm64",
    env: { FIGSMITH_BIN: "/custom/target/release/figsmith" },
    resolvePkg: () => {
      throw new Error("should not be called when FIGSMITH_BIN is set");
    },
  });
  assert.equal(res.binPath, "/custom/target/release/figsmith");
  assert.equal(res.source, "env");
});

test("forwards --version stdout and exact non-zero exit codes cleanly", () => {
  const dir = mkdtempSync(join(tmpdir(), "figsmith-cli-test-"));
  try {
    const mockBin = join(dir, "mock-figsmith");
    writeFileSync(
      mockBin,
      [
        "#!/bin/sh",
        'if [ "$1" = "--version" ]; then',
        '  echo "figsmith 0.1.0-mock"',
        "  exit 0",
        "fi",
        'if [ "$1" = "audit" ]; then',
        '  echo "reviewer-audit-fail" >&2',
        "  exit 4",
        "fi",
        "exit 2",
      ].join("\n"),
      "utf8"
    );
    chmodSync(mockBin, 0o755);

    const ver = spawnSync(process.execPath, [BIN_SCRIPT, "--version"], {
      env: { ...process.env, FIGSMITH_BIN: mockBin },
      encoding: "utf8",
    });
    assert.equal(ver.status, 0);
    assert.equal(ver.stdout.trim(), "figsmith 0.1.0-mock");

    const audit = spawnSync(process.execPath, [BIN_SCRIPT, "audit", "scene.figsmith"], {
      env: { ...process.env, FIGSMITH_BIN: mockBin },
      encoding: "utf8",
    });
    assert.equal(audit.status, 4);
    assert.match(audit.stderr, /reviewer-audit-fail/);

    const bad = spawnSync(process.execPath, [BIN_SCRIPT, "unknown-cmd"], {
      env: { ...process.env, FIGSMITH_BIN: mockBin },
      encoding: "utf8",
    });
    assert.equal(bad.status, 2);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});

test("reports clean actionable error when native binary is missing", () => {
  let errMsg = "";
  const code = runCli(["--version"], {
    env: { FIGSMITH_BIN: "/nonexistent/figsmith-missing-binary" },
    stdio: "pipe",
    onError: (msg) => {
      errMsg = msg;
    },
  });
  assert.equal(code, 1);
  assert.match(errMsg, /failed to launch native binary/);
  assert.match(errMsg, /Homebrew/);
});

test("enforces Ruling R-07 <15 KB published package size gate", () => {
  let totalBytes = statSync(join(PKG_ROOT, "package.json")).size;
  const binDir = join(PKG_ROOT, "bin");
  for (const entry of readdirSync(binDir)) {
    totalBytes += statSync(join(binDir, entry)).size;
  }
  assert.ok(
    totalBytes < 15 * 1024,
    `@figsmith/cli published payload (${totalBytes} B) must stay strictly < 15,360 B (Ruling R-07)`
  );
});
