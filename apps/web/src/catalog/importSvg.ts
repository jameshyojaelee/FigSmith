// Strict sanitizer & physical-aspect parser for external vector SVGs
// imported, dropped, or pasted from Adobe Illustrator, Artcraft, Inkscape, or Affinity.
// Strips scripts, event handlers, foreignObject, DTD/ENTITY, and remote/unsafe URIs.
import { sha256Hex } from "../bridge/platform";
import type { CatalogIcon } from "./catalog";

export type ParsedExternalSvg = {
  sanitizedSvg: string;
  viewBox: [number, number];
  defaultWidthMm: number;
  title: string;
};

const DANGEROUS_ELEMENTS = [
  "script",
  "foreignObject",
  "iframe",
  "object",
  "embed",
  "audio",
  "video",
  "meta",
  "base",
  "applet",
];

function parseUnitToMm(raw: string | undefined): number | null {
  if (!raw) return null;
  const m = /^\s*([0-9]+(?:\.[0-9]+)?)\s*(mm|cm|in|pt|pc|px)?\s*$/i.exec(raw);
  if (!m) return null;
  const val = Number(m[1]);
  if (!Number.isFinite(val) || val <= 0) return null;
  const unit = (m[2] ?? "px").toLowerCase();
  switch (unit) {
    case "mm":
      return val;
    case "cm":
      return val * 10;
    case "in":
      return val * 25.4;
    case "pt":
      return (val * 25.4) / 72;
    case "pc":
      return (val * 25.4) / 6;
    default:
      return (val * 25.4) / 96;
  }
}

function parseUnitToPx(raw: string | undefined): number | null {
  const mm = parseUnitToMm(raw);
  return mm !== null ? (mm * 96) / 25.4 : null;
}

function cleanTitle(filename?: string): string {
  if (!filename) return "Imported Vector SVG";
  const base = filename.split(/[\\/]/).pop() ?? filename;
  const stem = base.replace(/\.svg$/i, "").replace(/[^\w\s.-]+/g, " ").trim();
  return stem ? stem.slice(0, 80) : "Imported Vector SVG";
}

function hasDrawableContent(body: string): boolean {
  return /<(?:path|rect|circle|ellipse|line|polyline|polygon|text|g|use|symbol|image)\b/i.test(body);
}

/**
 * Strictly sanitize an incoming SVG string (Illustrator / Artcraft / Inkscape / Affinity).
 * Throws an Error with a user-facing reason if the payload is empty, invalid, or unsafe-only.
 */
export function sanitizeExternalSvg(rawSvg: string, filename?: string): ParsedExternalSvg {
  if (typeof rawSvg !== "string" || !rawSvg.trim()) {
    throw new Error("Empty SVG payload.");
  }

  let s = rawSvg.trim();

  // Strip XML declarations, processing instructions (e.g. xml-stylesheet), DTD / ENTITY blocks, and comments
  s = s.replace(/<\?[\s\S]*?\?>/g, "");
  s = s.replace(/<!DOCTYPE\b[^>]*\[[\s\S]*?\]\s*>/gi, "");
  s = s.replace(/<!DOCTYPE\b[^>]*>/gi, "");
  s = s.replace(/<!ENTITY\b[^>]*>/gi, "");
  s = s.replace(/<!--[\s\S]*?-->/g, "");

  // Extract root <svg>...</svg>
  const startIdx = s.search(/<svg\b/i);
  const endIdx = s.search(/<\/svg\s*>/i);
  if (startIdx < 0 || endIdx < 0 || endIdx <= startIdx) {
    throw new Error("Not a valid SVG document (missing <svg> root element).");
  }
  const endMatch = /<\/svg\s*>/i.exec(s.slice(endIdx));
  s = s.slice(startIdx, endIdx + (endMatch ? endMatch[0].length : 6));

  // Remove dangerous elements (paired and self-closing, iterative to defeat nested obfuscation)
  for (let pass = 0; pass < 3; pass++) {
    for (const tag of DANGEROUS_ELEMENTS) {
      const paired = new RegExp(`<${tag}\\b[^>]*>[\\s\\S]*?<\\/${tag}\\s*>`, "gi");
      const selfClosing = new RegExp(`<${tag}\\b[^>]*\\/?>`, "gi");
      s = s.replace(paired, "").replace(selfClosing, "");
    }
  }

  // Strip inline event handler attributes (onload, onclick, onmouseover, etc.)
  s = s.replace(/\s+on[a-z]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, "");

  // Strip unsafe href / xlink:href / src / action / formaction attributes (allow only local #fragment refs or safe raster data:image/png|jpeg)
  s = s.replace(
    /\s+(?:xlink:)?(?:href|src|action|formaction)\s*=\s*(?:"([^"]*)"|'([^']*)')/gi,
    (full, dq: string | undefined, sq: string | undefined) => {
      const val = (dq ?? sq ?? "").trim();
      const lower = val.toLowerCase().replace(/[\x00-\x20]+/g, "");
      if (lower.startsWith("#")) return full;
      if (/^data:image\/(?:png|jpeg|jpg|webp);base64,/i.test(lower)) return full;
      // Reject javascript:, vbscript:, data:text/html, data:image/svg+xml, http(s)://, file://, //
      return "";
    },
  );

  // Neutralize dangerous CSS inside <style> blocks or style="..." attributes
  s = s.replace(/<style\b[^>]*>([\s\S]*?)<\/style\s*>/gi, (_m, css: string) => {
    const cleaned = css
      .replace(/@import\b[^;]*;?/gi, "")
      .replace(/url\s*\(\s*["']?\s*(?:https?:|javascript:|vbscript:|data:|\/\/)[^)]*\)/gi, "none")
      .replace(/expression\s*\([^)]*\)/gi, "none");
    return `<style>${cleaned}</style>`;
  });
  s = s.replace(/\sstyle\s*=\s*(?:"([^"]*)"|'([^']*)')/gi, (_m, dq: string | undefined, sq: string | undefined) => {
    const css = (dq ?? sq ?? "")
      .replace(/url\s*\(\s*["']?\s*(?:https?:|javascript:|vbscript:|data:|\/\/)[^)]*\)/gi, "none")
      .replace(/expression\s*\([^)]*\)/gi, "none")
      .replace(/javascript:/gi, "");
    return ` style="${css.replace(/"/g, "'")}"`;
  });

  // Final check on root <svg> tag and non-empty drawable body
  const openMatch = /^<svg\b([^>]*)>/i.exec(s);
  if (!openMatch) {
    throw new Error("Malformed <svg> opening tag.");
  }
  const openAttrs = openMatch[1];
  const innerBody = s.slice(openMatch[0].length, s.lastIndexOf("</svg>")).trim();
  if (!hasDrawableContent(innerBody)) {
    throw new Error("SVG contains no drawable vector elements after sanitization.");
  }

  // Parse viewBox or physical width/height to determine exact aspect ratio
  const vbMatch = /\bviewBox\s*=\s*["']\s*(-?[0-9.eE+-]+)[,\s]+(-?[0-9.eE+-]+)[,\s]+([0-9.eE+-]+)[,\s]+([0-9.eE+-]+)\s*["']/i.exec(openAttrs);
  const wAttr = /\bwidth\s*=\s*["']([^"']+)["']/i.exec(openAttrs)?.[1];
  const hAttr = /\bheight\s*=\s*["']([^"']+)["']/i.exec(openAttrs)?.[1];

  let vbW = 128;
  let vbH = 128;
  let updatedAttrs = openAttrs;

  if (vbMatch) {
    const w = Number(vbMatch[3]);
    const h = Number(vbMatch[4]);
    if (Number.isFinite(w) && w > 0 && Number.isFinite(h) && h > 0) {
      vbW = Number(w.toFixed(4));
      vbH = Number(h.toFixed(4));
    }
  } else {
    const pw = parseUnitToPx(wAttr) ?? 128;
    const ph = parseUnitToPx(hAttr) ?? 128;
    vbW = Number(pw.toFixed(4));
    vbH = Number(ph.toFixed(4));
    updatedAttrs = `${updatedAttrs} viewBox="0 0 ${vbW} ${vbH}"`;
  }

  if (!/\bxmlns\s*=/.test(updatedAttrs)) {
    updatedAttrs = ` xmlns="http://www.w3.org/2000/svg"${updatedAttrs}`;
  }

  const physW = parseUnitToMm(wAttr);
  const defaultWidthMm = physW !== null ? Math.max(8, Math.min(90, Number(physW.toFixed(2)))) : 32;

  const sanitizedSvg = `<svg${updatedAttrs}>${innerBody}</svg>`;
  return {
    sanitizedSvg,
    viewBox: [vbW, vbH],
    defaultWidthMm,
    title: cleanTitle(filename),
  };
}

/** Build a CatalogIcon + SHA-256 hash from a sanitized external SVG. */
export async function buildImportedSvgIcon(rawSvg: string, filename?: string): Promise<{ icon: CatalogIcon; sanitizedSvg: string; defaultWidthMm: number }> {
  const parsed = sanitizeExternalSvg(rawSvg, filename);
  const bytes = new TextEncoder().encode(parsed.sanitizedSvg);
  const hash = await sha256Hex(bytes);
  const [vbW, vbH] = parsed.viewBox;
  const id = `imported_${hash.slice(0, 12)}`;
  const icon: CatalogIcon = {
    id,
    title: parsed.title,
    source: "Imported Vector SVG",
    sourceKey: "imported_svg",
    source_url: "local://imported-svg",
    author: "User Artwork",
    spdx: "CC0-1.0",
    zero_attribution_eligible: true,
    normalization_tier: "PreserveVerbatimSanitized",
    sha256_norm: hash,
    bytes: bytes.length,
    viewBox: [vbW, vbH],
    ports: [
      { name: "N", x: Number((vbW / 2).toFixed(2)), y: 0 },
      { name: "S", x: Number((vbW / 2).toFixed(2)), y: vbH },
      { name: "E", x: vbW, y: Number((vbH / 2).toFixed(2)) },
      { name: "W", x: 0, y: Number((vbH / 2).toFixed(2)) },
    ],
    category: "Imported",
    ontology: [],
    aliases: [parsed.title.toLowerCase(), "imported", "illustrator", "artcraft", "inkscape"],
    publicTags: ["Imported SVG"],
    modifications_history: ["Sanitized and imported into FigSmith"],
    notice: "CC0-1.0 (https://creativecommons.org/publicdomain/zero/1.0/)",
    hasLocalSvgFile: false,
  };
  return { icon, sanitizedSvg: parsed.sanitizedSvg, defaultWidthMm: parsed.defaultWidthMm };
}
