// Browser export path (TypeScript engine). Lowers the same display list the canvas
// paints — never a DOM screenshot. SVG: physical mm, positioned tspans, credits in
// <metadata>. PNG: exact pixel grid at the requested DPI with a pHYs chunk.
// figsmith-export (Rust) supersedes this for PDF/TIFF and verified publication output.
import { creditText } from "../audit/presentation";
import { iconUrl, inlineIconSvg } from "../catalog/catalog";
import { recolorSvg } from "../color/recolor";
import { assets } from "../bridge/assets";
import { JOURNAL_SPECS, PT_TO_MM } from "../scene/registry";
import type { Cmd, FigSmithDocV1 } from "../scene/types";
import type { LocalDraw, TextDraw } from "./displayList";

const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const n = (v: number) => Number(v.toFixed(4)).toString();
const safeSvgId = (raw: string) => raw.replace(/[^A-Za-z0-9_.-]+/g, "_").replace(/^([^A-Za-z_])/, "_$1");

function pathD(cmds: Cmd[]): string {
  return cmds.map((c) => (c[0] === "Z" ? "Z" : c[0] + c.slice(1).map((v) => n(v as number)).join(" "))).join("");
}

async function blobToDataUrl(b: Blob): Promise<string> {
  const buf = new Uint8Array(await b.arrayBuffer());
  let s = "";
  for (let i = 0; i < buf.length; i += 0x8000) s += String.fromCharCode(...buf.subarray(i, i + 0x8000));
  return `data:${b.type || "application/octet-stream"};base64,${btoa(s)}`;
}

async function inlineIcon(iconId: string, recolor: Parameters<typeof recolorSvg>[1] | null, prefix: string): Promise<{ viewBox: string; body: string } | null> {
  let svg = inlineIconSvg(iconId);
  if (!svg) {
    const r = await fetch(iconUrl(iconId));
    if (!r.ok) return null;
    svg = await r.text();
  }
  if (recolor) svg = recolorSvg(svg, recolor);
  const open = /<svg\b[^>]*>/.exec(svg);
  if (!open) return null;
  const vb = /viewBox="([^"]+)"/.exec(open[0])?.[1] ?? "0 0 128 128";
  let body = svg.slice(open.index + open[0].length, svg.lastIndexOf("</svg>"));
  body = body.replace(/\bid="([^"]+)"/g, `id="${prefix}$1"`).replace(/url\(#([^)]+)\)/g, `url(#${prefix}$1)`).replace(/href="#([^"]+)"/g, `href="#${prefix}$1"`);
  return { viewBox: vb, body };
}

function textSvg(d: TextDraw): string {
  const em = d.fontPt * PT_TO_MM;
  const anchor = d.align === "left" ? "start" : d.align === "center" ? "middle" : "end";
  const tf = `translate(${n(d.at[0])} ${n(d.at[1])})${d.rotationDeg ? ` rotate(${n(d.rotationDeg)})` : ""}${d.scale !== 1 ? ` scale(${n(d.scale)})` : ""}`;
  const lines = d.lines
    .map((line, li) => {
      let cur = 0; // running baseline shift inside the line
      const spans = line
        .map((r) => {
          const size = r.baseline === "normal" ? em : em * 0.7;
          const shift = r.baseline === "sub" ? 0.2 * em : r.baseline === "super" ? -0.35 * em : 0;
          const dy = shift - cur;
          cur = shift;
          return `<tspan font-size="${n(size)}"${r.bold ? ' font-weight="700"' : ""}${r.italic ? ' font-style="italic"' : ""} fill="${r.ink}"${dy ? ` dy="${n(dy)}"` : ""}>${esc(r.text)}</tspan>`;
        })
        .join("");
      return `<tspan x="0" y="${n(li * em * 1.2)}">${spans}</tspan>`;
    })
    .join("");
  return `<text transform="${tf}" font-family="Arimo, 'STIX Two Math', Arial, Helvetica, sans-serif" text-anchor="${anchor}" xml:space="preserve">${lines}</text>`;
}

export async function exportSvg(doc: FigSmithDocV1, list: LocalDraw[], opts: { embedFonts?: string } = {}): Promise<string> {
  const ab = doc.artboard;
  const defs: string[] = [];
  const body: string[] = [];
  let clipN = 0, iconN = 0;
  for (const d of list) {
    switch (d.op) {
      case "push": {
        let attrs = "";
        if (d.groupId) attrs += ` id="${esc(safeSvgId(d.groupId))}"`;
        if (d.groupName) attrs += ` data-name="${esc(d.groupName)}"`;
        if (d.isLayer) {
          attrs += ` inkscape:groupmode="layer"`;
          if (d.groupName) attrs += ` inkscape:label="${esc(d.groupName)}"`;
        }
        if (d.opacity < 1) attrs += ` opacity="${n(d.opacity)}"`;
        if (d.clip) {
          const id = `clip${++clipN}`;
          defs.push(`<clipPath id="${id}"><path d="${pathD(d.clip.map((p, i) => [i ? "L" : "M", p[0], p[1]] as Cmd).concat([["Z"]]))}"/></clipPath>`);
          attrs += ` clip-path="url(#${id})"`;
        }
        body.push(`<g${attrs}>`);
        break;
      }
      case "pop":
        body.push("</g>");
        break;
      case "path":
        if (d.ui) break; // overlay-only placeholders never export
        body.push(`<path d="${pathD(d.path)}" fill="${d.fill ?? "none"}"${d.stroke ? ` stroke="${d.stroke}" stroke-width="${n(d.strokePt * PT_TO_MM)}" stroke-linejoin="round" stroke-linecap="round"` : ""}${d.dash ? ` stroke-dasharray="${d.dash.map((x) => n(x * PT_TO_MM)).join(" ")}"` : ""}/>`);
        break;
      case "sprite": {
        const rot = d.rotationDeg ? ` transform="rotate(${n(d.rotationDeg)} ${n(d.box.x)} ${n(d.box.y)})"` : "";
        if (d.media) {
          const blob = assets.get(d.media);
          if (blob) body.push(`<image x="${n(d.box.x)}" y="${n(d.box.y)}" width="${n(d.box.w)}" height="${n(d.box.h)}" preserveAspectRatio="none" href="${await blobToDataUrl(blob)}"${rot}/>`);
          break;
        }
        const icon = await inlineIcon(d.iconId, d.recolor, `i${++iconN}_`);
        if (icon) body.push(`<svg x="${n(d.box.x)}" y="${n(d.box.y)}" width="${n(d.box.w)}" height="${n(d.box.h)}" viewBox="${icon.viewBox}" preserveAspectRatio="none" overflow="visible"${rot}>${icon.body}</svg>`);
        break;
      }
      case "text":
        body.push(textSvg(d));
        break;
    }
  }
  const credits = creditText(doc);
  const meta = `<metadata><figsmith:document xmlns:figsmith="https://figsmith.org/ns/1" schema="figsmith-v1.0.0" preset="${doc.journalPreset}" title="${esc(doc.title)}"/>${credits ? `<figsmith:credits xmlns:figsmith="https://figsmith.org/ns/1">${esc(credits)}</figsmith:credits>` : ""}</metadata>`;
  const style = opts.embedFonts ? `<style>${opts.embedFonts}</style>` : "";
  return `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="${n(ab.widthMm)}mm" height="${n(ab.heightMm)}mm" viewBox="0 0 ${n(ab.widthMm)} ${n(ab.heightMm)}"><title>${esc(doc.title)}</title>${meta}<defs>${style}${defs.join("")}</defs><rect x="0" y="0" width="${n(ab.widthMm)}" height="${n(ab.heightMm)}" fill="${ab.backgroundHex}"/>${body.join("")}</svg>\n`;
}

/** Pixel grid for a raster target: pixel presets are exact, others round mm × DPI / 25.4. */
export function rasterSize(doc: FigSmithDocV1, dpi: number): [number, number] {
  const spec = JOURNAL_SPECS[doc.journalPreset];
  if (spec.targetPx) return spec.targetPx;
  return [Math.max(1, Math.round((doc.artboard.widthMm * dpi) / 25.4)), Math.max(1, Math.round((doc.artboard.heightMm * dpi) / 25.4))];
}

let stixCss: Promise<string> | null = null;
function stixFontCss(): Promise<string> {
  stixCss ??= (async () => {
    const r = await fetch(`${import.meta.env.BASE_URL}fonts/STIXTwoMath-Regular.ttf`);
    return r.ok ? `@font-face{font-family:"STIX Two Math";src:url(${await blobToDataUrl(new Blob([await r.arrayBuffer()], { type: "font/ttf" }))}) format("truetype");}` : "";
  })();
  return stixCss;
}
let fontCss: Promise<string> | null = null;
function embeddedFontCss(): Promise<string> {
  fontCss ??= (async () => {
    const faces: [string, string, string][] = [["Arimo-Regular.ttf", "400", "normal"], ["Arimo-Bold.ttf", "700", "normal"], ["Arimo-Italic.ttf", "400", "italic"], ["Arimo-BoldItalic.ttf", "700", "italic"]];
    const parts = await Promise.all(
      faces.map(async ([f, w, s]) => {
        const r = await fetch(`${import.meta.env.BASE_URL}fonts/${f}`);
        if (!r.ok) return "";
        return `@font-face{font-family:Arimo;font-weight:${w};font-style:${s};src:url(${await blobToDataUrl(new Blob([await r.arrayBuffer()], { type: "font/ttf" }))}) format("truetype");}`;
      }),
    );
    return parts.join("");
  })();
  return fontCss;
}

export async function exportPng(doc: FigSmithDocV1, list: LocalDraw[], dpi: number): Promise<Blob> {
  const [w, h] = rasterSize(doc, dpi);
  const needsMath = list.some((d) => d.op === "text" && d.lines.some((l) => l.some((r) => r.math)));
  const svg = await exportSvg(doc, list, { embedFonts: (await embeddedFontCss()) + (needsMath ? await stixFontCss() : "") });
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const ctx = c.getContext("2d")!;
    ctx.fillStyle = doc.artboard.backgroundHex;
    ctx.fillRect(0, 0, w, h);
    ctx.drawImage(img, 0, 0, w, h);
    const png = await new Promise<Blob>((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error("PNG encode failed"))), "image/png"));
    return withPhys(png, dpi);
  } finally {
    URL.revokeObjectURL(url);
  }
}

// ---- PNG pHYs chunk (physical DPI) ----
const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[i] = c >>> 0;
  }
  return t;
})();
export function crc32(bytes: Uint8Array): number {
  let c = 0xffffffff;
  for (const b of bytes) c = CRC_TABLE[(c ^ b) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}
export function physChunk(dpi: number): Uint8Array {
  const ppm = Math.round(dpi / 0.0254);
  const chunk = new Uint8Array(4 + 4 + 9 + 4);
  const dv = new DataView(chunk.buffer);
  dv.setUint32(0, 9);
  chunk.set([0x70, 0x48, 0x59, 0x73], 4); // "pHYs"
  dv.setUint32(8, ppm);
  dv.setUint32(12, ppm);
  chunk[16] = 1; // unit: metre
  dv.setUint32(17, crc32(chunk.subarray(4, 17)));
  return chunk;
}
export async function withPhys(png: Blob, dpi: number): Promise<Blob> {
  const bytes = new Uint8Array(await png.arrayBuffer());
  // Insert right after IHDR (8-byte signature + 25-byte IHDR chunk).
  const at = 8 + 25;
  const out = new Uint8Array(bytes.length + 21);
  out.set(bytes.subarray(0, at), 0);
  out.set(physChunk(dpi), at);
  out.set(bytes.subarray(at), at + 21);
  return new Blob([out], { type: "image/png" });
}
