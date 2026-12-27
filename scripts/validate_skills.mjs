#!/usr/bin/env node
// Offline contract checks for the skills distributed from this checkout.
import assert from "node:assert/strict";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const read = (file) => readFileSync(resolve(root, file), "utf8").replaceAll("\r\n", "\n");
const json = (file) => JSON.parse(read(file));
const plugin = json(".claude-plugin/plugin.json");
const marketplace = json(".claude-plugin/marketplace.json");
const entry = marketplace.plugins.find((item) => item.name === "figsmith");
assert.equal(plugin.name, "figsmith");
assert.equal(entry?.source, "./", "FigSmith must resolve to the repository root");
for (const manifest of [plugin, marketplace.metadata, entry]) {
  assert.equal(manifest.version, json("package.json").version, "Manifest version drift");
}

const dirs = readdirSync(resolve(root, "skills"), { withFileTypes: true })
  .filter((item) => item.isDirectory())
  .map((item) => "./skills/" + item.name)
  .sort();
assert.equal(dirs.length, 9, "Expected the complete nine-skill pack");
for (const manifest of [plugin, entry]) {
  assert.ok(Array.isArray(manifest.skills), "Missing skills list");
  assert.deepEqual([...manifest.skills].sort(), dirs, "Skill registrations differ from disk");
}

// Keep a deliberately small YAML subset valid without a runtime YAML dependency.
// Both keys are required once. Accept plain text or JSON-style quoted strings.
function frontmatter(text, name) {
  const header = /^---\n([\s\S]*?)\n---\n/.exec(text);
  assert.ok(header, name + ": missing YAML frontmatter");
  const fields = new Map();
  for (const line of header[1].split("\n")) {
    if (!line.trim()) continue;
    const field = /^(name|description): +(.+?) *$/.exec(line);
    assert.ok(field, name + ": invalid frontmatter line " + line);
    const [, key, raw] = field;
    assert.ok(!fields.has(key), name + ": duplicate " + key);
    assert.doesNotMatch(raw, /[\x00-\x1f\x7f-\x9f\u2028\u2029]/u);
    let value = raw;
    if (raw.startsWith('"')) {
      value = JSON.parse(raw);
    } else {
      assert.match(raw, /^[\p{L}]/u, name + ": quote non-text YAML scalars");
      assert.doesNotMatch(raw, /:(?:\s|$)|\s#|^(?:yes|no|true|false|null|on|off)$/i,
        name + ": quote ambiguous YAML text");
    }
    fields.set(key, value);
  }
  assert.match(name, /^[a-z0-9]+(?:-[a-z0-9]+)*$/);
  assert.equal(fields.get("name"), name, name + ": name must match directory");
  const description = fields.get("description");
  assert.ok(description?.trim() && [...description].length <= 1024, name + ": invalid description");
  return text.slice(header[0].length);
}

// Read the actual Clap declarations, including RenderArgs in its own module.
const cli = read("crates/figsmith-cli/src/cli.rs");
const render = read("crates/figsmith-cli/src/render_cmd.rs");
function declaration(source, type) {
  const match = new RegExp("^pub (?:enum|struct) " + type + " \\{\\n([\\s\\S]*?)^\\}", "m").exec(source);
  assert.ok(match, "Missing Rust declaration " + type);
  return match[1];
}

function variants(type) {
  const body = declaration(cli, type);
  const entries = body.matchAll(/^    (\w+)(?: \{\n([\s\S]*?)^    \}|\([\w:]+\))?,/gm);
  return new Map([...entries].map(([, id, fields]) => [id.toLowerCase(), fields ?? ""]));
}

function longFlags(fields) {
  const flags = new Set(["help"]);
  for (const [, attrs, field] of fields.matchAll(/#\[arg\(([^)]*)\)\]\s+(?:pub )?(\w+):/g)) {
    const option = /\blong\b(?:\s*=\s*"([^"]+)")?/.exec(attrs);
    if (option) flags.add(option[1] ?? field.replaceAll("_", "-"));
  }
  return flags;
}

const commands = variants("Commands");
const supported = ["audit", "export", "render", "compose", "search", "motion", "mcp", "doctor"];
for (const cmd of supported) assert.ok(commands.has(cmd), "Missing CLI command " + cmd);
commands.set("render", declaration(render, "RenderArgs"));
const nested = new Map([
  ["compose", variants("ComposeKind")],
  ["motion", variants("MotionOp")],
  ["mcp", variants("McpTransport")],
]);
const globals = longFlags(declaration(cli, "Cli"));
const covered = new Set();

function checkCommands(body, name) {
  const found = new Set();
  for (const [, cmd, args] of body.matchAll(/(?<![\w./-])figsmith[ \t]+([\w-]+)([^\x60\n]*)/g)) {
    assert.ok(supported.includes(cmd), name + ": unknown FigSmith command " + cmd);
    let fields = commands.get(cmd);
    if (nested.has(cmd)) {
      const sub = args.trim().split(/\s+/)[0];
      if (sub && !sub.startsWith("--")) {
        fields = nested.get(cmd).get(sub);
        assert.ok(fields !== undefined, name + ": unknown " + cmd + " operation " + sub);
      }
    }
    const flags = longFlags(fields);
    for (const [, flag] of args.matchAll(/(?:^|\s)--([\w-]+)/g)) {
      assert.ok(flags.has(flag) || globals.has(flag), name + ": invalid " + cmd + " --" + flag);
    }
    found.add(cmd);
    covered.add(cmd);
  }
  // The original MCP harness names the motion extension without a shell invocation.
  if (name === "figsmith-figure-harness" && body.includes("`motion`")) found.add("motion");
  assert.ok(found.size, name + ": no FigSmith command reference");
  return [...found].join(", ");
}

function checkLinks(body, file) {
  const links = body.matchAll(/(?:\]\(\s*|^\s*\[[^\]]+\]:\s*)(?:<([^>]+)>|([^)\s]+))/gm);
  for (const [, bracketed, bare] of links) {
    const href = bracketed ?? bare;
    if (/^(?:[a-z][\w+.-]*:|\/\/|#)/i.test(href)) continue;
    const path = decodeURIComponent(href.split(/[?#]/)[0]);
    assert.ok(existsSync(resolve(root, dirname(file), path)), file + ": broken link " + href);
  }
}

// Competitor names only. The artwork logo denylist also contains programming languages.
const competitors = /bio[\s_-]*render|mind[\s_-]*the[\s_-]*graph|graph[\s_-]*pad|adobe|illustrator|figma|canva\b|inkscape|affinity[\s_-]*designer|sci[\s_-]*draw|bio[\s_-]*icons/i;
for (const manifest of [plugin, marketplace]) {
  assert.doesNotMatch(JSON.stringify(manifest), competitors);
}
for (const dir of dirs) {
  const file = dir + "/SKILL.md";
  const name = dir.split("/").at(-1);
  const text = read(file);
  const body = frontmatter(text, name);
  assert.doesNotMatch(text, competitors, name + ": forbidden competitor name");
  checkLinks(body, file);
  console.log("PASS " + name + " (" + checkCommands(body, name) + ")");
}
assert.deepEqual(covered, new Set(supported), "Incomplete CLI coverage across the pack");
console.log("PASS " + dirs.length + " skills, 2 manifests, " + covered.size +
  " CLI commands, frontmatter, flags, trademarks and relative links");
