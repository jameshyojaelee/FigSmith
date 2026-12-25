// UI bindings for Reviewer #2 and the attribution ledger (pure, unit-tested).
import { RULE_TITLE } from "./reviewer";
import type { Box, Credit, FigSmithDocV1, Finding, Id, License, Metric, Report } from "../scene/types";

export type DrawerRow = {
  key: string;
  rule: string;
  title: string;
  severity: "error" | "warning" | "info" | "incomplete";
  code: string;
  object: string;
  observed: string;
  threshold: string;
  focus: { nodeIds: Id[]; boundsMm: Box | null } | null;
  fixId: string | null;
  fixLabel: string | null;
  remediationHint?: string | null;
};

const UNIT: Record<Metric["unit"], string> = { pt: "pt", mm: "mm", mm2: "mm²", dpi: "dpi", ratio: "∶1", deltaE: "ΔE", bytes: "B", count: "", px: "px" };
const fmt = (v: number) => (Math.abs(v) >= 100 ? v.toFixed(0) : Number(v.toFixed(2)).toString());
const REL: Record<Metric["relation"], string> = { lt: "<", gt: ">", ne: "≠", observed: "" };
const FIX_LABEL = { font_floor: "Raise to floor + 1 pt", stroke_floor: "Raise stroke to 0.5 pt", resequence: "Re-letter panels", isotropic: "Restore aspect" } as const;
const REASON = { pending: "Checking…", missing_source: "Source not reachable from browser", missing_engine: "Needs the native/WASM engine", privacy: "Blocked by privacy policy", unsupported: "Upstream app reports no audit" } as const;

/** Errors, warnings and incomplete checks before information (§3 Reviewer #2). */
export function drawerRows(doc: FigSmithDocV1, report: Report): DrawerRow[] {
  const row = (f: Finding): DrawerRow => {
    const m = f.metrics[0];
    const names = f.nodeIds.map((id) => doc.nodes[id]?.name ?? id);
    return {
      key: `${f.rule}|${f.code}|${f.nodeIds.join(",")}`,
      rule: f.rule,
      title: RULE_TITLE[f.rule],
      severity: f.severity,
      code: f.code,
      object: names.length ? names.join(", ") : "Document",
      observed: m ? `${fmt(m.value)} ${UNIT[m.unit]}`.trim() : "—",
      threshold: m && m.limit !== null ? `${REL[m.relation]} ${fmt(m.limit)} ${UNIT[m.unit]}`.trim() : "—",
      focus: f.nodeIds.length ? { nodeIds: f.nodeIds, boundsMm: f.boundsMm } : null,
      fixId: f.fix?.id ?? null,
      fixLabel: f.fix ? FIX_LABEL[f.fix.action] : null,
      remediationHint: f.remediation?.hint ?? null,
    };
  };
  const incomplete: DrawerRow[] = report.checks
    .filter((c) => c.status === "incomplete")
    .map((c) => ({
      key: `${c.rule}|incomplete`,
      rule: c.rule,
      title: RULE_TITLE[c.rule],
      severity: "incomplete",
      code: "INCOMPLETE",
      object: "Document",
      observed: REASON[c.reason ?? "pending"],
      threshold: "—",
      focus: null,
      fixId: null,
      fixLabel: null,
    }));
  return [...report.errors.map(row), ...report.warnings.map(row), ...incomplete, ...report.info.map(row)];
}

export function gateLabel(r: Report): string {
  switch (r.status) {
    case "blocked":
      return `Blocked · ${r.errors.length} error${r.errors.length === 1 ? "" : "s"}`;
    case "incomplete":
      return "Incomplete · some checks need the native engine";
    case "review":
      return `Review · ${r.warnings.length} warning${r.warnings.length === 1 ? "" : "s"}`;
    case "pass":
      return "Pass";
  }
}

const ZERO_ATTRIBUTION_SPDX = new Set<License>(["CC0-1.0", "PDM-1.0", "US-Gov-PD"]);

/** Authoritative zero-attribution check derived strictly from SPDX license (never trusts persisted flag). */
export function isZeroAttributionSpdx(spdx: License): boolean {
  return ZERO_ATTRIBUTION_SPDX.has(spdx);
}

const MOD_HISTORY_RE = /\b(normaliz|recolor|canonicaliz|stripped|modif|harmoniz|tier=)/i;

/** Detect whether a credit asset was normalized/modified beyond verbatim pass-through. */
export function isCreditModified(c: Credit): boolean {
  if (c.modifications_history.length > 1) return true;
  if (c.modifications_history.some((entry) => MOD_HISTORY_RE.test(entry))) return true;
  return c.normalization_tier !== "PreserveVerbatimSanitized";
}

/** Distinct placed assets per license, including hidden layers, nested groups, and symbols. */
export function creditsInUse(doc: FigSmithDocV1): Credit[] {
  const ids = new Set<Id>();
  for (const n of Object.values(doc.nodes)) n.creditIds.forEach((c) => ids.add(c));
  if (doc.symbols) {
    for (const sym of Object.values(doc.symbols)) {
      for (const n of Object.values(sym.nodes)) n.creditIds.forEach((c) => ids.add(c));
    }
  }
  return [...ids]
    .sort()
    .map((id) => (Object.hasOwn(doc.attribution, id) ? doc.attribution[id] : undefined))
    .filter((c): c is Credit => Boolean(c));
}

/** Non-dismissible CC-BY-3.0 banner state (R-17): count distinct assets. */
export function ccBy3Banner(doc: FigSmithDocV1): { show: boolean; count: number } {
  const count = creditsInUse(doc).filter((c) => c.spdx === "CC-BY-3.0").length;
  return { show: count > 0, count };
}

/** Markdown callout block warning about CC-BY-3.0 strict attribution requirements (matches Rust CLI/MCP). */
export function ccBy3NoticeMarkdown(doc: FigSmithDocV1): string {
  const banner = ccBy3Banner(doc);
  if (!banner.show) return "";
  return [
    `> **CC-BY-3.0 Strict Attribution Notice (${banner.count} asset${banner.count === 1 ? "" : "s"}):**`,
    "> CC BY 3.0 has no 30-day automatic cure period. Preserve the title, author, source URL, license link (https://creativecommons.org/licenses/by/3.0/), and indication of modifications wherever this figure or animation is distributed.",
    "",
  ].join("\n");
}

/** One LF-terminated line per nonzero-credit asset (§4 credit text). */
export function creditText(doc: FigSmithDocV1): string {
  return creditsInUse(doc)
    .filter((c) => !isZeroAttributionSpdx(c.spdx))
    .map((c) => `${c.title} | ${c.author} | ${c.source_url} | ${c.spdx} | ${c.notice} | ${c.modifications_history.join(" → ")}\n`)
    .join("");
}

/** Copy-paste Methods / figure-legend sentence. */
export function legendCredits(doc: FigSmithDocV1): string {
  const credits = creditsInUse(doc);
  if (!credits.length) return "";
  const by = credits.filter((c) => !isZeroAttributionSpdx(c.spdx));
  const pd = credits.length - by.length;
  const parts = by.map((c) => `“${c.title}” by ${c.author} (${c.source}${c.source_url ? `, ${c.source_url}` : ""}), ${c.spdx.replace("CC-BY-", "CC BY ")}${isCreditModified(c) ? ", modified (recolored/normalized)" : ""}`);
  const lead = by.length ? `Illustrations adapted from ${parts.join("; ")}.` : "";
  const tail = pd ? ` ${pd} additional public-domain/CC0 asset${pd === 1 ? "" : "s"} require no attribution.` : "";
  return (lead + tail).trim() + " Figure assembled with FigSmith (MIT).";
}

export function buildAttributionMarkdown(doc: FigSmithDocV1, base: string): string | null {
  const rawCredits = creditText(doc);
  if (!rawCredits) return null;
  const ccBy3Notice = ccBy3NoticeMarkdown(doc);
  const legend = legendCredits(doc);
  return [
    `# Attribution & Asset Credits — ${base}`,
    "",
    ...(ccBy3Notice ? [ccBy3Notice.trimEnd(), ""] : []),
    legend,
    "",
    "## Required Non-CC0 Asset Ledger",
    "",
    "```text",
    rawCredits.trimEnd(),
    "```",
    "",
  ].join("\n");
}
