#!/usr/bin/env node
/**
 * Copy guide and showcase media into the built web app.
 *
 *   node scripts/stage_guide_media.mjs [--dist <dir>]
 *
 * Run after `npm run build:web`. Media lives once in the repository and is
 * staged into both dist/guide/media/ and dist/showcase/media/, so page sources
 * can refer to ./media/<file>. A missing required file is an error; the
 * validation contact sheet is optional.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const flag = process.argv.indexOf("--dist");
if (flag !== -1 && !process.argv[flag + 1]) {
  console.error("error: --dist needs a directory");
  process.exit(1);
}
const dist = flag === -1 ? path.join(root, "apps/web/dist") : path.resolve(process.argv[flag + 1]);

const required = [
  "assets/guide-demos/demo-bioprimitives-icons.webp",
  "assets/guide-demos/demo-journal-plate-handoff.webp",
  "assets/guide-demos/demo-reviewer2-autofix.webp",
  "assets/guide-demos/demo-motion-studio-export.webp",
  "assets/guide-demos/figsmith-guide-walkthrough.mp4",
];
const optional = ["corpus/qa/public_validation_showcase.png"];

if (!fs.existsSync(path.join(dist, "index.html"))) {
  console.error(`error: no web build at ${dist}. Run npm run build:web first.`);
  process.exit(1);
}

const missing = required.filter((f) => !fs.existsSync(path.join(root, f)));
if (missing.length) {
  console.error(`error: missing media:\n  ${missing.join("\n  ")}`);
  console.error("Render the demos with: python3 scripts/render_figsmith_guide_media.py");
  process.exit(1);
}

/* Anything else dropped into guide-demos/ (posters, captions) ships too. */
const demoDir = path.join(root, "assets/guide-demos");
const extra = fs
  .readdirSync(demoDir, { withFileTypes: true })
  .filter((e) => e.isFile() && !e.name.startsWith("."))
  .map((e) => `assets/guide-demos/${e.name}`);
const files = [...new Set([...required, ...extra, ...optional.filter((f) => fs.existsSync(path.join(root, f)))])];

for (const page of ["guide", "showcase"]) {
  const out = path.join(dist, page, "media");
  fs.mkdirSync(out, { recursive: true });
  let bytes = 0;
  for (const file of files) {
    const target = path.join(out, path.basename(file));
    fs.copyFileSync(path.join(root, file), target);
    bytes += fs.statSync(target).size;
  }
  console.log(`${page}/media: ${files.length} files, ${(bytes / 1048576).toFixed(1)} MiB`);
}
