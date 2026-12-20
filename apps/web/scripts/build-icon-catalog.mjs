#!/usr/bin/env node
// Builds the bundled Day-1 icon catalog for the Web Studio from the verified
// corpus ingest (corpus/ingest_report.json + corpus/raw/manifest_v1_raw.json +
// corpus/normalized/*.svg). Falls back to spike/out when the corpus is absent.
//
// Output (committed, so a fresh clone builds without the gitignored corpus):
//   apps/web/public/icons/<id>.svg          sanitized + normalized SVG bytes, copied verbatim
//   apps/web/src/catalog/catalog.json        metadata, licenses, hashes, ontology aliases, ports
//
// Usage: node scripts/build-icon-catalog.mjs [--max 280] [--max-bytes 24000]
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const web = resolve(here, "..");
const root = resolve(web, "..", "..");
const args = process.argv.slice(2);
const argVal = (name, dflt) => {
  const i = args.indexOf(name);
  return i >= 0 ? Number(args[i + 1]) : dflt;
};
const MAX = argVal("--max", 280);
const MAX_BYTES = argVal("--max-bytes", 24000);

const corpusReport = join(root, "corpus", "ingest_report.json");
const corpusManifest = join(root, "corpus", "raw", "manifest_v1_raw.json");
const corpusDir = join(root, "corpus", "normalized");
const spikeReport = join(root, "spike", "out", "spike_report.json");
const spikeDir = join(root, "spike", "out", "normalized");

const SOURCE_LABEL = {
  niaid_bioart: "NIAID BioArt",
  reactome: "Reactome",
  healthicons: "Health Icons",
  scidraw: "SciDraw",
  bioicons_community: "Bioicons",
  bioicons_servier: "Servier Medical Art (Bioicons)",
};
const LICENSE_URL = {
  "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
  "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
  MIT: "https://opensource.org/license/mit",
};
const ZERO = new Set(["CC0-1.0", "PDM-1.0", "US-Gov-PD"]);

// Template-critical and high-value biology first, then fill by per-source quota.
const PRIORITY = [
  /\bt[ -]?cell\b/i, /receptor/i, /antibod/i, /nucleus/i, /cas9|crispr/i, /\bmouse\b/i, /well plate/i,
  /syringe/i, /pipet/i, /microscope/i, /\bdna\b/i, /\brna\b/i, /virus|phage/i, /mitochond/i,
  /ribosome/i, /neuron/i, /macrophage/i, /\bcell\b/i, /plasmid/i, /tube/i, /flask/i, /petri|dish/i,
  /kinase/i, /enzyme/i, /protein/i, /bacteri|e\.? ?coli/i, /zebrafish|drosophila|fly|rat\b/i,
  /lung|kidney|liver|heart|brain/i, /channel|transporter|pump/i, /sequenc|flow cytom/i,
];
// Template-critical icons admitted even above the per-icon byte budget (≤ 64 KB).
const FORCE = [
  "reactome_r_ico_012595", "reactome_r_ico_012426", "reactome_r_ico_012427", "reactome_r_ico_012618",
  "niaid_352", "healthicons_body_enzyme", "bioicons_community_jaiganesh_endoplasmic_reticulum",
  "niaid_651", "reactome_r_ico_012594", "bioicons_community_marcel_tisch_crispr_cas9", "bioicons_servier_servier_antibody_1",
];
const MEMBRANE_PORT = /receptor|channel|transporter|pump|integrin|gpcr|porin|cotransporter/i;

function sha256(buf) {
  return createHash("sha256").update(buf).digest("hex");
}

function load() {
  if (existsSync(corpusReport) && existsSync(corpusDir)) {
    const report = JSON.parse(readFileSync(corpusReport, "utf8"));
    const meta = new Map();
    if (existsSync(corpusManifest)) {
      for (const row of JSON.parse(readFileSync(corpusManifest, "utf8"))) meta.set(row.meta.id, row);
    }
    return { origin: "corpus", dir: corpusDir, icons: report.icons, meta };
  }
  if (existsSync(spikeReport) && existsSync(spikeDir)) {
    const report = JSON.parse(readFileSync(spikeReport, "utf8"));
    return { origin: "spike", dir: spikeDir, icons: report.icons, meta: new Map() };
  }
  return null;
}

const src = load();
if (!src) {
  console.error("No corpus/ or spike/out/ found; keeping the committed catalog unchanged.");
  process.exit(0);
}

const available = src.icons.filter((i) => existsSync(join(src.dir, `${i.id}.svg`)) && i.norm_bytes <= MAX_BYTES);
const chosen = new Map();
for (const id of FORCE) {
  const icon = src.icons.find((i) => i.id === id);
  if (icon && icon.norm_bytes <= 65536 && existsSync(join(src.dir, `${icon.id}.svg`))) chosen.set(icon.id, icon);
}
for (const re of PRIORITY) {
  let n = 0;
  for (const icon of available) {
    if (chosen.size >= MAX || n >= 6) break;
    if (!chosen.has(icon.id) && re.test(icon.title)) {
      chosen.set(icon.id, icon);
      n++;
    }
  }
}
// Fill remaining slots round-robin across sources so every license family is represented.
const bySource = new Map();
for (const icon of available) {
  if (chosen.has(icon.id)) continue;
  if (!bySource.has(icon.source)) bySource.set(icon.source, []);
  bySource.get(icon.source).push(icon);
}
const queues = [...bySource.values()];
let progressed = true;
while (chosen.size < MAX && progressed) {
  progressed = false;
  for (const q of queues) {
    const next = q.shift();
    if (next && chosen.size < MAX) {
      chosen.set(next.id, next);
      progressed = true;
    }
  }
}

const outIcons = join(web, "public", "icons");
rmSync(outIcons, { recursive: true, force: true });
mkdirSync(outIcons, { recursive: true });

const items = [];
let totalBytes = 0;
for (const icon of [...chosen.values()].sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))) {
  const bytes = readFileSync(join(src.dir, `${icon.id}.svg`));
  totalBytes += bytes.length;
  writeFileSync(join(outIcons, `${icon.id}.svg`), bytes);
  const m = src.meta.get(icon.id);
  const [vw, vh] = String(icon.viewbox).split("x").map(Number);
  const ports = [
    { name: "N", x: vw / 2, y: 0 },
    { name: "E", x: vw, y: vh / 2 },
    { name: "S", x: vw / 2, y: vh },
    { name: "W", x: 0, y: vh / 2 },
  ];
  if (MEMBRANE_PORT.test(icon.title)) ports.push({ name: "membrane_mid", x: vw / 2, y: vh / 2 });
  const spdx = icon.spdx;
  const author = m?.meta?.author || SOURCE_LABEL[icon.source] || icon.source;
  const sourceUrl = m?.meta?.source_url || "";
  const notice = LICENSE_URL[spdx]
    ? `${spdx} ${LICENSE_URL[spdx]}`
    : spdx === "US-Gov-PD"
      ? "Public domain (US Government work, NIAID Visual & Medical Arts)"
      : "Public domain dedication (CC0 1.0)";
  items.push({
    id: icon.id,
    title: icon.title,
    source: SOURCE_LABEL[icon.source] || icon.source,
    sourceKey: icon.source,
    source_url: sourceUrl,
    author,
    spdx,
    zero_attribution_eligible: ZERO.has(spdx) && icon.zero_attribution_eligible === true,
    normalization_tier: icon.tier,
    sha256_norm: sha256(bytes),
    bytes: bytes.length,
    viewBox: [vw, vh],
    ports,
    category: m?.meta?.category || null,
    ontology: (m?.semantics?.ontology_ids || []).slice(0, 8),
    aliases: [...new Set([...(m?.semantics?.synonyms || []), ...(m?.semantics?.hidden_search_aliases || [])])].slice(0, 24),
    modifications_history: [...(m?.meta?.prior_modifications || []), `Normalized by FigSmith ingest (${icon.tier})`],
    notice,
  });
}

const catalog = {
  schema: "figsmith.web-core-catalog.v1",
  origin: src.origin,
  count: items.length,
  totalBytes,
  items,
};
mkdirSync(join(web, "src", "catalog"), { recursive: true });
writeFileSync(join(web, "src", "catalog", "catalog.json"), JSON.stringify(catalog) + "\n");
const lic = {};
for (const i of items) lic[i.spdx] = (lic[i.spdx] || 0) + 1;
console.log(`catalog: ${items.length} icons from ${src.origin}, ${(totalBytes / 1e6).toFixed(2)} MB svg`, lic);
