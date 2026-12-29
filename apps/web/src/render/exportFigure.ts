// Browser export path (TypeScript engine). Lowers the same display list the canvas
// paints — never a DOM screenshot. SVG: physical mm, userSpaceOnUse <defs> with unique
// instance-scoped IDs, live positioned <text>/<tspan>, zero foreignObject/class/var(.
// PNG: exact pixel grid at the requested DPI with a pHYs chunk.
import { creditText } from "../audit/presentation";
import { assets } from "../bridge/assets";
import { ensureIconSvg, hydrateWebCatalog, inlineIconSvg } from "../catalog/catalog";
import { recolorSvg } from "../color/recolor";
import {
  SUB_BASELINE_SHIFT_EM,
  SUB_SUP_LETTER_SPACING_EM,
  SUB_SUP_SCALE,
  SUPER_BASELINE_SHIFT_EM,
} from "../scene/geometry";
import { JOURNAL_SPECS, PT_TO_MM } from "../scene/registry";
import type { ArtboardSpec, Cmd, FigSmithDocV1, Hex, Id, MotionHook } from "../scene/types";
import {
  buildAmbientContactShadowPaths,
  tintSvg,
  type LocalDraw,
  type RichPaint,
  type TextDraw,
} from "./displayList";

const esc = (s: string) =>
  s
    .replace(/[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]/g, "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
const sanitizeStyleCss = (css: string) =>
  css
    .replace(/[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]/g, "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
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

async function inlineIcon(
  iconId: string,
  recolor: Parameters<typeof recolorSvg>[1] | null,
  tintHex: Hex | null | undefined,
  tintAmount: number | undefined,
  prefix: string,
): Promise<{ viewBox: string; body: string } | null> {
  let svg = inlineIconSvg(iconId);
  if (!svg) {
    await hydrateWebCatalog();
    svg = inlineIconSvg(iconId) ?? (await ensureIconSvg(iconId)) ?? undefined;
  }
  if (!svg) return null;
  if (recolor) svg = recolorSvg(svg, recolor);
  else if (tintHex && tintAmount) svg = tintSvg(svg, tintHex, tintAmount);
  const open = /<svg\b[^>]*>/.exec(svg);
  if (!open) return null;
  const vb = /viewBox="([^"]+)"/.exec(open[0])?.[1] ?? "0 0 128 128";
  let body = svg.slice(open.index + open[0].length, svg.lastIndexOf("</svg>"));
  // Scope every internal ID and URL/href reference uniquely to prevent cross-icon collisions
  body = body
    .replace(/\bid="([^"]+)"/g, `id="${prefix}$1"`)
    .replace(/url\(["']?#([^"')]+)["']?\)/g, `url(#${prefix}$1)`)
    .replace(/href="#([^"]+)"/g, `href="#${prefix}$1"`);
  return { viewBox: vb, body };
}

function flattenLinesWithSpace(lines: TextDraw["lines"]): TextDraw["lines"][0] {
  const out: TextDraw["lines"][0] = [];
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (i > 0 && out.length > 0 && line.length > 0) {
      const prev = out[out.length - 1];
      const next = line[0];
      if (!/\s$/.test(prev.text) && !/^\s/.test(next.text)) {
        out.push({ ...next, text: " " });
      }
    }
    for (const r of line) out.push(r);
  }
  return out;
}

function formatMotionHookAttrs(hook: MotionHook | undefined): string {
  if (!hook) return "";
  let out = ` data-motion-key="${esc(hook.key)}" data-motion-role="${esc(hook.role)}"`;
  if (hook.originMm) {
    out += ` data-origin="${n(hook.originMm[0])},${n(hook.originMm[1])}"`;
  }
  return out;
}

function sanitizePublicSourceFilename(raw: string): string {
  // Strip local filesystem directory prefixes (Unix `/` and Windows `\`) so private paths never leak into SVGs.
  const base = raw.replace(/^.*[/\\]/, "").trim();
  return base || "dataset";
}

function textSvg(d: TextDraw, defs: string[], nextTextPathId: () => string, motionHook?: MotionHook): string {
  const em = d.fontPt * PT_TO_MM;
  const lh = d.lineHeight ?? 1.2;
  const anchor = d.align === "left" ? "start" : d.align === "center" ? "middle" : "end";
  const fontFamily = d.fontFamily
    ? `'${esc(d.fontFamily)}', Arimo, 'STIX Two Math', Arial, Helvetica, sans-serif`
    : `Arimo, 'STIX Two Math', Arial, Helvetica, sans-serif`;
  const lsEm = d.letterSpacingEm && Math.abs(d.letterSpacingEm) > 1e-6 ? d.letterSpacingEm : 0;
  const outlinedAttr = d.outlined ? ' data-outlined="true"' : "";
  const outlinedNote = d.outlined ? "<!-- figsmith:outlined-text-requires-rust-export -->" : "";
  const hookAttrs = formatMotionHookAttrs(motionHook);

  if (d.textPath && d.textPath.cmds.length > 0) {
    const tpId = nextTextPathId();
    defs.push(`<path id="${tpId}" d="${pathD(d.textPath.cmds)}" fill="none"/>`);
    const haloAttrPath = d.haloHex
      ? ` stroke="${esc(d.haloHex)}" stroke-width="${n((d.haloPt ?? 1.5) * PT_TO_MM * d.scale)}" stroke-linejoin="round" paint-order="stroke fill"`
      : "";
    let cur = 0;
    const spans = flattenLinesWithSpace(d.lines)
      .map((r) => {
        const size = (r.baseline === "normal" ? em : em * SUB_SUP_SCALE) * d.scale;
        const shift = (r.baseline === "sub" ? SUB_BASELINE_SHIFT_EM * em : r.baseline === "super" ? SUPER_BASELINE_SHIFT_EM * em : 0) * d.scale;
        const dy = shift - cur;
        cur = shift;
        const spanLsEm = lsEm + (r.baseline === "normal" ? 0 : SUB_SUP_LETTER_SPACING_EM);
        const lsSpan = spanLsEm ? ` letter-spacing="${n(spanLsEm * size)}"` : "";
        return `<tspan font-size="${n(size)}"${lsSpan}${r.bold ? ' font-weight="700"' : ""}${r.italic ? ' font-style="italic"' : ""} fill="${esc(r.ink)}"${dy ? ` dy="${n(dy)}"` : ""}>${esc(r.text)}</tspan>`;
      })
      .join("");
    const startOffset = d.textPath.offset > 0 ? ` startOffset="${n(d.textPath.offset * 100)}%"` : "";
    return `${outlinedNote}<text font-family="${fontFamily}" text-anchor="${anchor}"${haloAttrPath}${outlinedAttr}${hookAttrs} xml:space="preserve"><textPath href="#${tpId}"${startOffset}>${spans}</textPath></text>`;
  }

  const haloAttr = d.haloHex
    ? ` stroke="${esc(d.haloHex)}" stroke-width="${n((d.haloPt ?? 1.5) * PT_TO_MM)}" stroke-linejoin="round" paint-order="stroke fill"`
    : "";
  const tf = d.matrix
    ? `matrix(${d.matrix.map(n).join(" ")})`
    : `translate(${n(d.at[0])} ${n(d.at[1])})${d.rotationDeg ? ` rotate(${n(d.rotationDeg)})` : ""}${d.scale !== 1 ? ` scale(${n(d.scale)})` : ""}`;
  const lines = d.lines
    .map((line, li) => {
      let cur = 0; // running baseline shift inside the line
      const spans = line
        .map((r) => {
          const size = r.baseline === "normal" ? em : em * SUB_SUP_SCALE;
          const shift = r.baseline === "sub" ? SUB_BASELINE_SHIFT_EM * em : r.baseline === "super" ? SUPER_BASELINE_SHIFT_EM * em : 0;
          const dy = shift - cur;
          cur = shift;
          const spanLsEm = lsEm + (r.baseline === "normal" ? 0 : SUB_SUP_LETTER_SPACING_EM);
          const lsSpan = spanLsEm ? ` letter-spacing="${n(spanLsEm * size)}"` : "";
          return `<tspan font-size="${n(size)}"${lsSpan}${r.bold ? ' font-weight="700"' : ""}${r.italic ? ' font-style="italic"' : ""} fill="${esc(r.ink)}"${dy ? ` dy="${n(dy)}"` : ""}>${esc(r.text)}</tspan>`;
        })
        .join("");
      return `<tspan x="0" y="${n(li * em * lh)}">${spans}</tspan>`;
    })
    .join("");
  return `${outlinedNote}<text transform="${tf}" font-family="${fontFamily}" text-anchor="${anchor}"${haloAttr}${outlinedAttr}${hookAttrs} xml:space="preserve">${lines}</text>`;
}

export async function exportSvg(
  doc: FigSmithDocV1,
  list: LocalDraw[],
  opts: { embedFonts?: string; transparent?: boolean; artboardId?: Id; redactMetadata?: boolean } = {},
): Promise<string> {
  let extraAb: ArtboardSpec | undefined;
  if (opts.artboardId !== undefined) {
    extraAb = doc.artboards?.find((a) => a.id === opts.artboardId);
    if (!extraAb) {
      throw new Error(`Unknown artboardId: "${opts.artboardId}"`);
    }
  }
  const abOriginX = extraAb ? extraAb.originMm[0] : 0;
  const abOriginY = extraAb ? extraAb.originMm[1] : 0;
  const abW = extraAb ? extraAb.widthMm : doc.artboard.widthMm;
  const abH = extraAb ? extraAb.heightMm : doc.artboard.heightMm;
  const abBg = extraAb ? extraAb.backgroundHex : doc.artboard.backgroundHex;
  const defs: string[] = [];
  const body: string[] = [];
  const patIds = new Map<string, string>();
  const usedIds = new Set<string>();
  let clipN = 0, iconN = 0, gradN = 0, patN = 0, tpN = 0;

  const allocGroupId = (raw: string): string => {
    let base = safeSvgId(raw);
    if (base.startsWith("fs_") || /^i\d+_/.test(base)) base = `node_${base}`;
    if (!usedIds.has(base)) {
      usedIds.add(base);
      return base;
    }
    let idx = 2;
    while (usedIds.has(`${base}_${idx}`)) idx++;
    const unique = `${base}_${idx}`;
    usedIds.add(unique);
    return unique;
  };

  /** Emit pure-vector 3-step AmbientContact shadow paths (ZERO <filter> / <feGaussianBlur>). */
  const emitPureVectorShadowForBox = (box: { x: number; y: number; w: number; h: number }) => {
    if (box.w <= 0 || box.h <= 0) return;
    for (const ring of buildAmbientContactShadowPaths(box, 0, 1.0)) {
      body.push(
        `<path d="${pathD(ring.cmds)}" fill="${esc(ring.fill)}" fill-opacity="${n(ring.fillOpacity)}" data-shader="ambient-contact-shadow"/>`,
      );
    }
  };

  const boundsOfCmds = (cmds: Cmd[]): { x: number; y: number; w: number; h: number } => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const add = (x: number, y: number) => {
      if (x < x0) x0 = x;
      if (y < y0) y0 = y;
      if (x > x1) x1 = x;
      if (y > y1) y1 = y;
    };
    for (const c of cmds) {
      if (c[0] === "M" || c[0] === "L") add(c[1], c[2]);
      else if (c[0] === "C") {
        add(c[1], c[2]);
        add(c[3], c[4]);
        add(c[5], c[6]);
      }
    }
    return Number.isFinite(x0) ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } : { x: 0, y: 0, w: 0, h: 0 };
  };

  const emitPaintDef = (p: RichPaint): string => {
    if (p.kind === "linear") {
      const id = `fs_lg${++gradN}`;
      const stops = p.stops
        .map((s) => `<stop offset="${n(s.offset * 100)}%" stop-color="${esc(s.color)}"${s.opacity !== undefined && s.opacity < 1 ? ` stop-opacity="${n(s.opacity)}"` : ""}/>`)
        .join("");
      const gtAttr = p.gradientTransform ? ` gradientTransform="matrix(${p.gradientTransform.map(n).join(" ")})"` : "";
      defs.push(`<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="${n(p.x1)}" y1="${n(p.y1)}" x2="${n(p.x2)}" y2="${n(p.y2)}"${gtAttr}>${stops}</linearGradient>`);
      return `url(#${id})`;
    }
    if (p.kind === "radial") {
      const id = `fs_rg${++gradN}`;
      const fx = p.fx ?? p.cx, fy = p.fy ?? p.cy;
      const stops = p.stops
        .map((s) => `<stop offset="${n(s.offset * 100)}%" stop-color="${esc(s.color)}"${s.opacity !== undefined && s.opacity < 1 ? ` stop-opacity="${n(s.opacity)}"` : ""}/>`)
        .join("");
      const gtAttr = p.gradientTransform ? ` gradientTransform="matrix(${p.gradientTransform.map(n).join(" ")})"` : "";
      defs.push(
        `<radialGradient id="${id}" gradientUnits="userSpaceOnUse" cx="${n(p.cx)}" cy="${n(p.cy)}" r="${n(Math.max(1e-4, p.r))}" fx="${n(fx)}" fy="${n(fy)}"${gtAttr}>${stops}</radialGradient>`,
      );
      return `url(#${id})`;
    }
    if (p.kind === "pattern") {
      const key = `pat|${p.patternKind}|${p.color}|${n(p.strokePt)}|${n(p.spacingMm)}|${p.background ?? ""}|${n(p.opacity ?? 1)}`;
      let id = patIds.get(key);
      if (!id) {
        id = `fs_pat${++patN}`;
        patIds.set(key, id);
        const s = Math.max(0.25, p.spacingMm);
        const sw = p.strokePt * PT_TO_MM;
        const bg = p.background ? `<rect width="${n(s)}" height="${n(s)}" fill="${esc(p.background)}"/>` : "";
        const sop = p.opacity !== undefined && p.opacity < 1 ? ` stroke-opacity="${n(p.opacity)}"` : "";
        const fop = p.opacity !== undefined && p.opacity < 1 ? ` fill-opacity="${n(p.opacity)}"` : "";
        const colEsc = esc(p.color);
        let inner = "";
        if (p.patternKind === "hatch45" || p.patternKind === "crosshatch") {
          inner += `<path d="M0 ${n(s)} L${n(s)} 0 M${n(-s * 0.25)} ${n(s * 0.25)} L${n(s * 0.25)} ${n(-s * 0.25)} M${n(s * 0.75)} ${n(s * 1.25)} L${n(s * 1.25)} ${n(s * 0.75)}" stroke="${colEsc}" stroke-width="${n(sw)}"${sop}/>`;
        }
        if (p.patternKind === "hatch135" || p.patternKind === "crosshatch") {
          inner += `<path d="M0 0 L${n(s)} ${n(s)} M${n(s * 0.75)} ${n(-s * 0.25)} L${n(s * 1.25)} ${n(s * 0.25)} M${n(-s * 0.25)} ${n(s * 0.75)} L${n(s * 0.25)} ${n(s * 1.25)}" stroke="${colEsc}" stroke-width="${n(sw)}"${sop}/>`;
        }
        if (p.patternKind === "horizontal") {
          inner += `<line x1="0" y1="${n(s * 0.5)}" x2="${n(s)}" y2="${n(s * 0.5)}" stroke="${colEsc}" stroke-width="${n(sw)}"${sop}/>`;
        }
        if (p.patternKind === "vertical") {
          inner += `<line x1="${n(s * 0.5)}" y1="0" x2="${n(s * 0.5)}" y2="${n(s)}" stroke="${colEsc}" stroke-width="${n(sw)}"${sop}/>`;
        }
        if (p.patternKind === "dots") {
          const r = Math.max(sw * 0.75, s * 0.14);
          inner += `<circle cx="${n(s * 0.5)}" cy="${n(s * 0.5)}" r="${n(r)}" fill="${colEsc}"${fop}/>`;
        }
        defs.push(`<pattern id="${id}" width="${n(s)}" height="${n(s)}" patternUnits="userSpaceOnUse">${bg}${inner}</pattern>`);
      }
      return `url(#${id})`;
    }
    // Hatch pattern (deduplicated by visual parameters, userSpaceOnUse)
    const key = `${p.style}|${p.stroke}|${n(p.strokePt)}|${n(p.spacingMm)}|${p.background ?? ""}|${n(p.opacity ?? 1)}`;
    let id = patIds.get(key);
    if (!id) {
      id = `fs_pat${++patN}`;
      patIds.set(key, id);
      const s = Math.max(0.25, p.spacingMm);
      const sw = p.strokePt * PT_TO_MM;
      const bg = p.background ? `<rect width="${n(s)}" height="${n(s)}" fill="${esc(p.background)}"/>` : "";
      const op = p.opacity !== undefined && p.opacity < 1 ? ` stroke-opacity="${n(p.opacity)}"` : "";
      const strokeEsc = esc(p.stroke);
      const diag1 = `<path d="M0 ${n(s)} L${n(s)} 0 M${n(-s * 0.25)} ${n(s * 0.25)} L${n(s * 0.25)} ${n(-s * 0.25)} M${n(s * 0.75)} ${n(s * 1.25)} L${n(s * 1.25)} ${n(s * 0.75)}" stroke="${strokeEsc}" stroke-width="${n(sw)}"${op}/>`;
      const diag2 =
        p.style === "crosshatch"
          ? `<path d="M0 0 L${n(s)} ${n(s)} M${n(s * 0.75)} ${n(-s * 0.25)} L${n(s * 1.25)} ${n(s * 0.25)} M${n(-s * 0.25)} ${n(s * 0.75)} L${n(s * 0.25)} ${n(s * 1.25)}" stroke="${strokeEsc}" stroke-width="${n(sw)}"${op}/>`
          : "";
      defs.push(`<pattern id="${id}" width="${n(s)}" height="${n(s)}" patternUnits="userSpaceOnUse">${bg}${diag1}${diag2}</pattern>`);
    }
    return `url(#${id})`;
  };

  const motionHooks = doc.motionHooks;
  const emittedHookNodeIds = new Set<string>();
  const flowRoleStack: Array<{ needsPathLength: boolean }> = [];
  const lookupHook = (nodeId: string | undefined): MotionHook | undefined => {
    if (!nodeId || !motionHooks) return undefined;
    if (Object.hasOwn(motionHooks, nodeId)) return motionHooks[nodeId];
    return undefined;
  };

  for (const d of list) {
    switch (d.op) {
      case "push": {
        let attrs = "";
        const gHook = !d.isLayer ? lookupHook(d.groupId) : undefined;
        if (d.groupId) attrs += ` id="${esc(allocGroupId(d.groupId))}"`;
        if (d.groupName) attrs += ` data-name="${esc(d.groupName)}"`;
        if (d.isLayer) {
          attrs += ` inkscape:groupmode="layer"`;
          if (d.groupName) attrs += ` inkscape:label="${esc(d.groupName)}"`;
        }
        if (gHook && d.groupId && !emittedHookNodeIds.has(d.groupId)) {
          emittedHookNodeIds.add(d.groupId);
          attrs += formatMotionHookAttrs(gHook);
        }
        const wantsFlowPathLength = Boolean(gHook && (gHook.role === "flow" || gHook.role === "reveal"));
        flowRoleStack.push({ needsPathLength: wantsFlowPathLength });
        if (d.opacity < 1) attrs += ` opacity="${n(d.opacity)}"`;
        if (d.blendMode && d.blendMode !== "normal") attrs += ` style="mix-blend-mode:${d.blendMode};isolation:isolate"`;
        if (d.booleanOp) attrs += ` data-boolean-op="${esc(d.booleanOp)}"`;
        if (d.clipCmds && d.clipCmds.length) {
          const id = `fs_clip${++clipN}`;
          const crAttr = d.clipRule === "evenodd" ? ' clip-rule="evenodd"' : "";
          defs.push(`<clipPath id="${id}"><path d="${pathD(d.clipCmds)}"${crAttr}/></clipPath>`);
          attrs += ` clip-path="url(#${id})"`;
        } else if (d.clip) {
          const id = `fs_clip${++clipN}`;
          defs.push(`<clipPath id="${id}"><path d="${pathD(d.clip.map((p, i) => [i ? "L" : "M", p[0], p[1]] as Cmd).concat([["Z"]]))}"/></clipPath>`);
          attrs += ` clip-path="url(#${id})"`;
        }
        body.push(`<g${attrs}>`);
        break;
      }
      case "pop":
        flowRoleStack.pop();
        body.push("</g>");
        break;
      case "path": {
        if (d.ui) break; // overlay-only placeholders never export
        const fillVal = d.fillPaint ? emitPaintDef(d.fillPaint) : d.fill ? esc(d.fill) : "none";
        const fOp = d.fillOpacity !== undefined && d.fillOpacity < 1 ? ` fill-opacity="${n(d.fillOpacity)}"` : "";
        const fillRuleAttr = d.fillRule === "evenodd" ? ' fill-rule="evenodd"' : "";
        const hasStroke = Boolean(d.stroke && d.strokePt > 0);
        const cap = esc(d.strokeCap ?? "round");
        const join = esc(d.strokeJoin ?? "round");
        const strokeAttrs = hasStroke
          ? ` stroke="${esc(d.stroke!)}" stroke-width="${n(d.strokePt * PT_TO_MM)}" stroke-linejoin="${join}" stroke-linecap="${cap}"${d.strokeOpacity !== undefined && d.strokeOpacity < 1 ? ` stroke-opacity="${n(d.strokeOpacity)}"` : ""}`
          : "";
        const dashAttr = hasStroke && d.dash ? ` stroke-dasharray="${d.dash.map((x) => n(x * PT_TO_MM)).join(" ")}"` : "";
        const shaderAttr = d.dataShader ? ` data-shader="${esc(d.dataShader)}"` : "";
        const blendAttr = d.blendMode && d.blendMode !== "normal" ? ` style="mix-blend-mode:${esc(d.blendMode)}"` : "";
        const pHook = !d.dataShader ? lookupHook(d.id) : undefined;
        let hookAttrs = "";
        let addPathLength = false;
        if (pHook && !emittedHookNodeIds.has(d.id)) {
          emittedHookNodeIds.add(d.id);
          hookAttrs = ` id="${esc(allocGroupId(d.id))}"${formatMotionHookAttrs(pHook)}`;
          if (pHook.role === "flow" || pHook.role === "reveal") addPathLength = true;
        } else if (hasStroke) {
          // Prefer stroked <path> elements inside a flow/reveal motionHook group
          for (let fi = flowRoleStack.length - 1; fi >= 0; fi--) {
            if (flowRoleStack[fi].needsPathLength) {
              flowRoleStack[fi].needsPathLength = false;
              addPathLength = true;
              break;
            }
          }
        }
        const pathLenAttr = addPathLength ? ' pathLength="1"' : "";
        if (d.shadow) emitPureVectorShadowForBox(boundsOfCmds(d.path));
        body.push(`<path${hookAttrs} d="${pathD(d.path)}" fill="${fillVal}"${fillRuleAttr}${fOp}${strokeAttrs}${dashAttr}${pathLenAttr}${shaderAttr}${blendAttr}/>`);
        break;
      }
      case "sprite": {
        if (d.shadow) emitPureVectorShadowForBox(d.box);
        let tfAttr: string;
        if (d.matrix) {
          tfAttr = `matrix(${d.matrix.map(n).join(" ")})`;
        } else {
          const tfParts: string[] = [`translate(${n(d.box.x)} ${n(d.box.y)})`];
          if (d.rotationDeg) tfParts.push(`rotate(${n(d.rotationDeg)})`);
          if (d.flipX || d.flipY) {
            tfParts.push(`translate(${n(d.flipX ? d.box.w : 0)} ${n(d.flipY ? d.box.h : 0)})`);
            tfParts.push(`scale(${d.flipX ? -1 : 1} ${d.flipY ? -1 : 1})`);
          }
          tfAttr = tfParts.join(" ");
        }
        const sHook = lookupHook(d.id);
        let sHookAttrs = "";
        if (sHook && !emittedHookNodeIds.has(d.id)) {
          emittedHookNodeIds.add(d.id);
          sHookAttrs = ` id="${esc(allocGroupId(d.id))}"${formatMotionHookAttrs(sHook)}`;
        }
        const wrapOpen = `<g${sHookAttrs} transform="${tfAttr}">`;
        if (d.media) {
          const blob = assets.get(d.media);
          if (blob) {
            const href = esc(await blobToDataUrl(blob));
            if (d.cropRect) {
              const cr = d.cropRect;
              const cid = `fs_clip${++clipN}`;
              defs.push(`<clipPath id="${cid}"><rect x="0" y="0" width="${n(d.box.w)}" height="${n(d.box.h)}"/></clipPath>`);
              const iw = d.box.w / cr.w;
              const ih = d.box.h / cr.h;
              const ix = -cr.x * iw;
              const iy = -cr.y * ih;
              body.push(`${wrapOpen}<g clip-path="url(#${cid})"><image x="${n(ix)}" y="${n(iy)}" width="${n(iw)}" height="${n(ih)}" preserveAspectRatio="none" href="${href}"/></g></g>`);
            } else {
              body.push(`${wrapOpen}<image x="0" y="0" width="${n(d.box.w)}" height="${n(d.box.h)}" preserveAspectRatio="none" href="${href}"/></g>`);
            }
          }
          break;
        }
        const icon = await inlineIcon(d.iconId, d.recolor, d.tintHex, d.tintAmount, `i${++iconN}_`);
        if (icon) {
          body.push(`${wrapOpen}<svg x="0" y="0" width="${n(d.box.w)}" height="${n(d.box.h)}" viewBox="${esc(icon.viewBox)}" preserveAspectRatio="none" overflow="visible">${icon.body}</svg></g>`);
        }
        break;
      }
      case "text": {
        const tHook = lookupHook(d.id);
        const hookToEmit = tHook && !emittedHookNodeIds.has(d.id) ? tHook : undefined;
        if (hookToEmit) emittedHookNodeIds.add(d.id);
        body.push(textSvg(d, defs, () => `fs_tp${++tpN}`, hookToEmit));
        break;
      }
    }
  }
  const credits = creditText(doc);
  const dataPlotMeta = Object.values(doc.nodes)
    .filter((node): node is Extract<typeof node, { type: "data_plot" }> => node.type === "data_plot")
    .map((dp) => {
      const safeSourceFile = !opts.redactMetadata && dp.sourceFile ? sanitizePublicSourceFilename(dp.sourceFile) : null;
      const safeSha = !opts.redactMetadata && dp.sourceSha256 ? dp.sourceSha256 : null;
      return `<figsmith:dataPlot xmlns:figsmith="https://figsmith.org/ns/1" id="${esc(dp.id)}" kind="${esc(dp.plotKind)}"${dp.title ? ` title="${esc(dp.title)}"` : ""}${safeSourceFile ? ` sourceFile="${esc(safeSourceFile)}"` : ""}${safeSha ? ` sourceSha256="${esc(safeSha)}"` : ""}/>`;
    })
    .join("");
  const meta = `<metadata><figsmith:document xmlns:figsmith="https://figsmith.org/ns/1" schema="figsmith-v1.0.0" preset="${esc(doc.journalPreset)}" title="${esc(doc.title)}"/>${dataPlotMeta}${credits ? `<figsmith:credits xmlns:figsmith="https://figsmith.org/ns/1">${esc(credits)}</figsmith:credits>` : ""}</metadata>`;
  const style = opts.embedFonts ? `<style>${sanitizeStyleCss(opts.embedFonts)}</style>` : "";
  const background =
    opts.transparent || abBg === "transparent"
      ? ""
      : `<rect x="${n(abOriginX)}" y="${n(abOriginY)}" width="${n(abW)}" height="${n(abH)}" fill="${esc(abBg)}"/>`;
  return `<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" width="${n(abW)}mm" height="${n(abH)}mm" viewBox="${n(abOriginX)} ${n(abOriginY)} ${n(abW)} ${n(abH)}"><title>${esc(doc.title)}</title>${meta}<defs>${style}${defs.join("")}</defs>${background}${body.join("")}</svg>\n`;
}

export async function exportArtboardSvg(
  doc: FigSmithDocV1,
  list: LocalDraw[],
  artboardId: Id,
  opts: { embedFonts?: string; transparent?: boolean } = {},
): Promise<string> {
  return exportSvg(doc, list, { ...opts, artboardId });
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

export async function exportPng(doc: FigSmithDocV1, list: LocalDraw[], dpi: number, transparent = false): Promise<Blob> {
  const [w, h] = rasterSize(doc, dpi);
  const needsMath = list.some((d) => d.op === "text" && d.lines.some((l) => l.some((r) => r.math)));
  const svg = await exportSvg(doc, list, { transparent, embedFonts: (await embeddedFontCss()) + (needsMath ? await stixFontCss() : "") });
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const ctx = c.getContext("2d")!;
    if (!transparent && doc.artboard.backgroundHex !== "transparent") {
      ctx.fillStyle = doc.artboard.backgroundHex;
      ctx.fillRect(0, 0, w, h);
    }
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
  const at = 8 + 25;
  const out = new Uint8Array(bytes.length + 21);
  out.set(bytes.subarray(0, at), 0);
  out.set(physChunk(dpi), at);
  out.set(bytes.subarray(at), at + 21);
  return new Blob([out], { type: "image/png" });
}
