// Shared Motion HUD & Backdrop painter used identically by both live Stage Canvas
// and offline 2x supersampled Export Canvas — guarantees 100% pixel parity.
import type { Artboard, Hex } from "../scene/types";
import { splitGraphemes } from "./evaluator";
import type { EvaluatedFrame, MotionBackdrop } from "./types";

export type HudViewportRect = {
  x: number;
  y: number;
  w: number;
  h: number;
};

export type HudSurface = {
  widthPx: number;   // backing canvas width in px
  heightPx: number;  // backing canvas height in px
  pxPerMm: number;   // backing px per world mm
  cameraCxMm: number;
  cameraCyMm: number;
  dpr: number;
  /** Optional broadcast framing rectangle in backing px (used by live Stage so HUD clips inside framing guide). */
  viewportRect?: HudViewportRect | null;
};

function hexToRgba(hex: Hex, alpha: number): string {
  const clean = hex.startsWith("#") ? hex.slice(1) : hex;
  const n = parseInt(clean.length === 6 ? clean : "DE7454", 16);
  const r = (n >> 16) & 255;
  const g = (n >> 8) & 255;
  const b = n & 255;
  return `rgba(${r},${g},${b},${Math.max(0, Math.min(1, alpha))})`;
}

function roundRectPath(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number): void {
  const rr = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + rr, y);
  ctx.lineTo(x + w - rr, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rr);
  ctx.lineTo(x + w, y + h - rr);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rr, y + h);
  ctx.lineTo(x + rr, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rr);
  ctx.lineTo(x, y + rr);
  ctx.quadraticCurveTo(x, y, x + rr, y);
  ctx.closePath();
}

/**
 * Grapheme-safe word wrapper that handles `maxLines === 1`, multiline `\n` paragraphs
 * without dropping lines on overflow, breaks oversized tokens (URLs/DOIs) across lines,
 * and applies clean ellipsis only when text truly exceeds `maxLines`.
 */
export function wrapTextLines(
  ctx: Pick<CanvasRenderingContext2D, "measureText">,
  text: string,
  maxWidthPx: number,
  maxLines: number,
): string[] {
  const trimmed = text.trim();
  if (!trimmed || maxLines <= 0) return [];
  const limitW = Math.max(24, maxWidthPx);

  const paragraphs = trimmed.split(/\r?\n/);
  const tokens: { text: string; breakBefore?: boolean }[] = [];
  paragraphs.forEach((para, pi) => {
    const words = para.trim().split(/\s+/).filter(Boolean);
    words.forEach((w, wi) => {
      tokens.push({ text: w, breakBefore: pi > 0 && wi === 0 });
    });
  });

  const ellipsizeToWidth = (s: string): string => {
    if (ctx.measureText(s).width <= limitW) return s;
    const gs = splitGraphemes(s);
    while (gs.length > 1 && ctx.measureText(gs.join("") + "…").width > limitW) {
      gs.pop();
    }
    return gs.join("").trimEnd() + "…";
  };

  const lines: string[] = [];
  let cur = "";
  let overflowed = false;

  const pushOversizedWord = (word: string): boolean => {
    const gs = splitGraphemes(word);
    let part = "";
    for (let i = 0; i < gs.length; i++) {
      const next = part + gs[i];
      if (ctx.measureText(next).width <= limitW || !part) {
        part = next;
      } else {
        if (lines.length + 1 >= maxLines) {
          lines.push(ellipsizeToWidth(part + gs.slice(i).join("")));
          return true;
        }
        lines.push(part);
        part = gs[i];
      }
    }
    cur = part;
    return false;
  };

  for (let i = 0; i < tokens.length; i++) {
    const tok = tokens[i];
    if (tok.breakBefore && cur) {
      if (lines.length + 1 >= maxLines) {
        // Last line reached on an explicit newline: preserve `cur` + ellipsized remainder (never drop `cur`!)
        const rest = tokens.slice(i).map((t) => t.text).join(" ");
        lines.push(ellipsizeToWidth(`${cur} ${rest}`));
        cur = "";
        overflowed = true;
        break;
      }
      lines.push(cur);
      cur = "";
    }
    const candidate = cur ? `${cur} ${tok.text}` : tok.text;
    if (ctx.measureText(candidate).width <= limitW) {
      cur = candidate;
      continue;
    }

    if (cur) {
      if (lines.length + 1 >= maxLines) {
        const rest = tokens.slice(i).map((t) => t.text).join(" ");
        lines.push(ellipsizeToWidth(`${cur} ${rest}`));
        cur = "";
        overflowed = true;
        break;
      }
      lines.push(cur);
      cur = "";
    }

    if (ctx.measureText(tok.text).width > limitW) {
      if (lines.length + 1 >= maxLines) {
        const rest = tokens.slice(i).map((t) => t.text).join(" ");
        lines.push(ellipsizeToWidth(rest));
        cur = "";
        overflowed = true;
        break;
      }
      if (pushOversizedWord(tok.text)) {
        overflowed = true;
        cur = "";
        break;
      }
    } else {
      cur = tok.text;
    }
  }

  if (cur && !overflowed) {
    if (lines.length < maxLines) {
      lines.push(ctx.measureText(cur).width > limitW ? ellipsizeToWidth(cur) : cur);
    } else if (lines.length > 0) {
      lines[lines.length - 1] = ellipsizeToWidth(`${lines[lines.length - 1]} ${cur}`);
    }
  }
  return lines.slice(0, maxLines);
}

/**
 * Format a single credit line within `maxLines` guaranteeing mandatory SPDX + `modified` notice
 * is NEVER ellipsized off even when `maxLines === 1` on narrow vertical 9:16 viewports.
 */
function wrapCreditEntryPreservingLicense(
  ctx: Pick<CanvasRenderingContext2D, "measureText">,
  rawLine: string,
  maxWidthPx: number,
  maxLines: number,
): string[] {
  const standard = wrapTextLines(ctx, rawLine, maxWidthPx, maxLines);
  const hasLicense = /\bCC BY\s+[0-9.]+/i.test(rawLine);
  if (!hasLicense || standard.join(" ").includes("CC BY")) {
    return standard;
  }
  // Extract mandatory "CC BY X.X (· modified)" tag and protect it as an un-truncated suffix
  const m = rawLine.match(/·\s*(CC BY\s+[0-9.]+(?:\s*·\s*modified)?)/i);
  if (!m) return standard;
  const suffix = ` · ${m[1].trim()}`;
  const prefixRaw = rawLine.slice(0, m.index ?? rawLine.length).trim();
  const suffixW = ctx.measureText(suffix).width;
  const availPrefixW = Math.max(24, maxWidthPx - suffixW);
  const shortPrefix = wrapTextLines(ctx, prefixRaw, availPrefixW, 1)[0] ?? "";
  return [`${shortPrefix}${suffix}`];
}

/** Build up to 2 lines of persistent CC-BY attribution with explicit `+ N more` notice on overflow. */
function buildPersistentAttributionLines(
  ctx: Pick<CanvasRenderingContext2D, "measureText">,
  entries: string[],
  maxWidthPx: number,
): string[] {
  if (!entries.length) return [];
  const fullText = `Credits: ${entries.join(" ; ")}`;
  const fullWrapped = wrapTextLines(ctx, fullText, maxWidthPx, 2);
  // Check if all entries fit without ellipsis truncation
  if (!fullWrapped[fullWrapped.length - 1]?.endsWith("…")) {
    return fullWrapped;
  }
  // Pack as many complete entries as fit in 2 lines while reserving an explicit `+ N more — see .ATTRIBUTION.md` tail
  for (let keep = entries.length - 1; keep >= 1; keep--) {
    const rem = entries.length - keep;
    const candidate = `Credits: ${entries.slice(0, keep).join(" ; ")} ; +${rem} more — see .ATTRIBUTION.md`;
    const wrapped = wrapTextLines(ctx, candidate, maxWidthPx, 2);
    if (!wrapped[wrapped.length - 1]?.endsWith("…")) {
      return wrapped;
    }
  }
  const firstSafe = wrapCreditEntryPreservingLicense(ctx, entries[0], maxWidthPx, 1)[0] ?? entries[0];
  const tail = entries.length > 1 ? `+${entries.length - 1} more attributed asset(s) — see .ATTRIBUTION.md` : "";
  return tail ? [firstSafe, wrapTextLines(ctx, tail, maxWidthPx, 1)[0] ?? tail] : [firstSafe];
}

/** Slice pre-wrapped full-text lines by grapheme budget so `caption_type` never jitters card width or height. */
function sliceWrappedLinesByGraphemes(fullLines: string[], typedGraphemeCount: number): string[] {
  let rem = Math.max(0, typedGraphemeCount);
  const out: string[] = [];
  for (let i = 0; i < fullLines.length; i++) {
    if (rem <= 0) {
      out.push("");
      continue;
    }
    const gs = splitGraphemes(fullLines[i]);
    if (rem >= gs.length) {
      out.push(fullLines[i]);
      rem -= gs.length;
      if (i < fullLines.length - 1 && rem > 0) rem -= 1;
    } else {
      out.push(gs.slice(0, rem).join(""));
      rem = 0;
    }
  }
  return out;
}

/** Paint broadcast backdrop behind the artboard paper (used during motion playback & video export). */
export function paintMotionBackdrop(
  ctx: CanvasRenderingContext2D,
  backdrop: MotionBackdrop,
  widthPx: number,
  heightPx: number,
  artboard: Artboard,
  pxPerMm: number,
  cameraCxMm: number,
  cameraCyMm: number,
): void {
  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);

  if (backdrop === "paper") {
    ctx.fillStyle = artboard.backgroundHex;
    ctx.fillRect(0, 0, widthPx, heightPx);
    ctx.restore();
    return;
  }

  if (backdrop === "warm-desk") {
    const grad = ctx.createRadialGradient(
      widthPx * 0.5,
      heightPx * 0.45,
      widthPx * 0.08,
      widthPx * 0.5,
      heightPx * 0.5,
      Math.max(widthPx, heightPx) * 0.78,
    );
    grad.addColorStop(0, "#F5F2EB");
    grad.addColorStop(1, "#E5E0D5");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, widthPx, heightPx);
  } else {
    const grad = ctx.createRadialGradient(
      widthPx * 0.5,
      heightPx * 0.44,
      widthPx * 0.05,
      widthPx * 0.5,
      heightPx * 0.5,
      Math.max(widthPx, heightPx) * 0.8,
    );
    grad.addColorStop(0, "#201E1B");
    grad.addColorStop(1, "#141311");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, widthPx, heightPx);
  }

  const tx = widthPx / 2 - cameraCxMm * pxPerMm;
  const ty = heightPx / 2 - cameraCyMm * pxPerMm;
  const ax = tx - artboard.bleedMm * pxPerMm;
  const ay = ty - artboard.bleedMm * pxPerMm;
  const aw = (artboard.widthMm + 2 * artboard.bleedMm) * pxPerMm;
  const ah = (artboard.heightMm + 2 * artboard.bleedMm) * pxPerMm;
  const s = heightPx / 1080;

  ctx.save();
  ctx.shadowColor = backdrop === "warm-desk" ? "rgba(26, 25, 23, 0.16)" : "rgba(10, 9, 7, 0.56)";
  ctx.shadowBlur = 34 * s;
  ctx.shadowOffsetY = 12 * s;
  ctx.fillStyle = artboard.backgroundHex;
  ctx.fillRect(ax, ay, aw, ah);
  ctx.restore();

  ctx.restore();
}

/** Paint world-space spotlight focus rings + screen-space lower-third caption + automatic CC-BY credit slate. */
export function paintMotionHud(
  ctx: CanvasRenderingContext2D,
  frame: EvaluatedFrame,
  surface: HudSurface,
): void {
  const { widthPx, heightPx, pxPerMm, cameraCxMm, cameraCyMm } = surface;
  if (widthPx <= 0 || heightPx <= 0) return;

  // ---- Pass 1: World-space Spotlight Focus Rings ----
  ctx.save();
  ctx.setTransform(
    pxPerMm,
    0,
    0,
    pxPerMm,
    widthPx / 2 - cameraCxMm * pxPerMm,
    heightPx / 2 - cameraCyMm * pxPerMm,
  );
  for (const nm of frame.nodes.values()) {
    const ring = nm.highlightRing;
    const box = nm.worldBoxMm;
    if (!ring || ring.intensity <= 0.01 || !box || box.w <= 0 || box.h <= 0) continue;

    const pulseMm = 0.35 * Math.sin(ring.phase);
    const pad = 2.2 + pulseMm;
    const x = box.x - pad;
    const y = box.y - pad;
    const w = box.w + pad * 2;
    const h = box.h + pad * 2;
    const rx = Math.min(2.6, w / 4, h / 4);
    const invK = 1 / Math.max(0.5, pxPerMm);

    roundRectPath(ctx, x, y, w, h, rx);
    ctx.strokeStyle = hexToRgba(ring.color, 0.24 * ring.intensity);
    ctx.lineWidth = 5.0 * invK;
    ctx.stroke();

    roundRectPath(ctx, x, y, w, h, rx);
    ctx.strokeStyle = hexToRgba(ring.color, 0.86 * ring.intensity);
    ctx.lineWidth = 1.5 * invK;
    ctx.stroke();

    const bLen = Math.min(4.2, Math.max(1.4, Math.min(w, h) * 0.24));
    const bx0 = x - 0.6;
    const by0 = y - 0.6;
    const bx1 = x + w + 0.6;
    const by1 = y + h + 0.6;
    ctx.strokeStyle = hexToRgba(ring.color, 0.96 * ring.intensity);
    ctx.lineWidth = 2.1 * invK;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(bx0, by0 + bLen);
    ctx.lineTo(bx0, by0);
    ctx.lineTo(bx0 + bLen, by0);
    ctx.moveTo(bx1 - bLen, by0);
    ctx.lineTo(bx1, by0);
    ctx.lineTo(bx1, by0 + bLen);
    ctx.moveTo(bx1, by1 - bLen);
    ctx.lineTo(bx1, by1);
    ctx.lineTo(bx1 - bLen, by1);
    ctx.moveTo(bx0 + bLen, by1);
    ctx.lineTo(bx0, by1);
    ctx.lineTo(bx0, by1 - bLen);
    ctx.stroke();
  }
  ctx.restore();

  // ---- Screen-space HUD setup (clipped to broadcast viewportRect & centered inside safe rectangle!) ----
  const vp: HudViewportRect =
    surface.viewportRect && surface.viewportRect.w > 16 && surface.viewportRect.h > 16
      ? surface.viewportRect
      : { x: 0, y: 0, w: widthPx, h: heightPx };

  const viewW = vp.w;
  const viewH = vp.h;
  const s = Math.min(viewW, viewH) / 1080;
  const scaleX = viewW / frame.preset.widthPx;
  const scaleY = viewH / frame.preset.heightPx;
  const [mTop, mRight, mBottom, mLeft] = frame.preset.safeMarginsPx;
  const safeTop = mTop * scaleY;
  const safeRight = mRight * scaleX;
  const safeBottom = mBottom * scaleY;
  const safeLeft = mLeft * scaleX;
  // Asymmetric-safe bounding box (critical for reel-9x16 [180, 144, 320, 72]!)
  const safeX = safeLeft;
  const safeY = safeTop;
  const safeW = Math.max(80, viewW - safeLeft - safeRight);
  const safeH = Math.max(80, viewH - safeTop - safeBottom);
  const safeCenterX = safeX + safeW / 2;
  const isLight = frame.isLightSurface;

  ctx.save();
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.beginPath();
  ctx.rect(vp.x, vp.y, viewW, viewH);
  ctx.clip();
  ctx.translate(vp.x, vp.y);

  // Reserve vertical space at bottom of safe box for mandatory persistent CC-BY attribution bar (seamless loops)
  let persistentAttrH = 0;
  if (frame.persistentAttribution && (!frame.creditSlate || frame.creditSlate.alpha < 0.85)) {
    const attrFontPx = Math.max(9, Math.round(13 * s));
    const attrLineH = Math.round(attrFontPx * 1.32);
    const barPadX = 14 * s;
    const barPadY = 7 * s;
    const maxAttrW = Math.max(60, safeW - barPadX * 2);
    ctx.font = `500 ${attrFontPx}px Arimo, "STIX Two Math", sans-serif`;
    const attrLines = buildPersistentAttributionLines(ctx, frame.persistentAttribution.lines, maxAttrW);
    if (attrLines.length > 0) {
      const barH = attrLines.length * attrLineH + barPadY * 2;
      const maxLineW = attrLines.reduce((acc, l) => Math.max(acc, ctx.measureText(l).width), 0);
      const barW = Math.min(safeW, maxLineW + barPadX * 2);
      const barX = safeX + (safeW - barW) / 2;
      const barY = safeY + safeH - barH;
      persistentAttrH = barH + 10 * s;

      ctx.save();
      roundRectPath(ctx, barX, barY, barW, barH, 8 * s);
      ctx.fillStyle = isLight ? "rgba(255, 255, 255, 0.95)" : "rgba(29, 27, 24, 0.92)";
      ctx.fill();
      ctx.strokeStyle = isLight ? "rgba(200, 90, 58, 0.30)" : "rgba(222, 116, 84, 0.32)";
      ctx.lineWidth = Math.max(1, 1 * s);
      ctx.stroke();

      ctx.font = `500 ${attrFontPx}px Arimo, "STIX Two Math", sans-serif`;
      ctx.fillStyle = isLight ? "#1A1917" : "#F4F1EA";
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      let ay = barY + barPadY;
      for (const line of attrLines) {
        ctx.fillText(line, safeCenterX, ay);
        ay += attrLineH;
      }
      ctx.restore();
    }
  }

  // ---- Pass 2: Screen-space Beat Lower-Third Caption (centered strictly inside safe box, zero jitter) ----
  if (frame.caption && frame.caption.alpha > 0.01 && (frame.caption.fullText || frame.caption.title)) {
    const cap = frame.caption;
    ctx.save();
    ctx.globalAlpha = cap.alpha;

    const maxCardW = Math.max(120, Math.min(safeW, 1180 * s));
    const padX = Math.max(10, 24 * s);
    const padY = Math.max(8, 16 * s);
    const badgeFontPx = Math.max(9, Math.round(14 * s));
    const titleFontPx = Math.max(11, Math.round(21 * s));
    const bodyFontPx = Math.max(10, Math.round(18 * s));
    const lineH = Math.round(bodyFontPx * 1.32);

    const badgeText = `${String(cap.beatIndex + 1).padStart(2, "0")} / ${String(Math.max(1, cap.beatCount)).padStart(2, "0")}`;
    ctx.font = `700 ${badgeFontPx}px ui-monospace, SFMono-Regular, Menlo, monospace`;
    const badgeW = ctx.measureText(badgeText).width + 18 * s;

    // Pre-wrap `cap.fullText` for stable card dimensions during `caption_type`
    ctx.font = `400 ${bodyFontPx}px Arimo, "STIX Two Math", sans-serif`;
    const innerTextW = Math.max(80, maxCardW - padX * 2);
    const fullBodyLines = cap.fullText ? wrapTextLines(ctx, cap.fullText, innerTextW, 3) : [];
    const typedCount = splitGraphemes(cap.text).length;
    const drawnBodyLines =
      cap.typingProgress >= 0.999
        ? fullBodyLines
        : sliceWrappedLinesByGraphemes(fullBodyLines, typedCount);

    // Ellipsize beat title cleanly via wrapTextLines instead of squashing glyphs horizontally on 9:16!
    ctx.font = `700 ${titleFontPx}px Arimo, "STIX Two Math", sans-serif`;
    const maxAvailTitleW = Math.max(40, innerTextW - badgeW - 14 * s);
    const drawnTitle = cap.title ? (wrapTextLines(ctx, cap.title, maxAvailTitleW, 1)[0] ?? cap.title) : "";
    const titleW = drawnTitle ? ctx.measureText(drawnTitle).width : 0;
    const headerW = badgeW + (drawnTitle ? 14 * s + titleW : 0);

    ctx.font = `400 ${bodyFontPx}px Arimo, "STIX Two Math", sans-serif`;
    const maxBodyLineW = fullBodyLines.reduce((acc, l) => Math.max(acc, ctx.measureText(l).width), 0);

    const cardW = Math.min(maxCardW, Math.max(headerW, maxBodyLineW) + padX * 2);
    const headerH = Math.max(badgeFontPx + 10 * s, titleFontPx * 1.2);
    const bodyBlockH = fullBodyLines.length > 0 ? 8 * s + fullBodyLines.length * lineH : 0;
    const cardH = padY * 2 + headerH + bodyBlockH;

    const cardX = safeX + (safeW - cardW) / 2;
    const anchorY = safeY + safeH - persistentAttrH - cardH;
    const cardY = Math.max(safeY, anchorY + cap.slideYPx * s);

    roundRectPath(ctx, cardX, cardY, cardW, cardH, 12 * s);
    ctx.fillStyle = isLight ? "rgba(255, 255, 255, 0.95)" : "rgba(29, 27, 24, 0.92)";
    ctx.fill();
    ctx.strokeStyle = isLight ? "rgba(26, 25, 23, 0.14)" : "rgba(244, 241, 234, 0.15)";
    ctx.lineWidth = Math.max(1, 1.2 * s);
    ctx.stroke();

    const bx = cardX + padX;
    const by = cardY + padY;
    const bh = badgeFontPx + 10 * s;
    roundRectPath(ctx, bx, by, badgeW, bh, 6 * s);
    ctx.fillStyle = isLight ? "rgba(200, 90, 58, 0.12)" : "rgba(222, 116, 84, 0.18)";
    ctx.fill();
    ctx.font = `700 ${badgeFontPx}px ui-monospace, SFMono-Regular, Menlo, monospace`;
    ctx.fillStyle = isLight ? "#A54326" : "#DE7454";
    ctx.textBaseline = "middle";
    ctx.textAlign = "center";
    ctx.fillText(badgeText, bx + badgeW / 2, by + bh / 2);

    if (drawnTitle) {
      ctx.font = `700 ${titleFontPx}px Arimo, "STIX Two Math", sans-serif`;
      ctx.fillStyle = isLight ? "#1A1917" : "#F4F1EA";
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      ctx.fillText(drawnTitle, bx + badgeW + 14 * s, by + bh / 2);
    }

    if (drawnBodyLines.length > 0) {
      ctx.font = `400 ${bodyFontPx}px Arimo, "STIX Two Math", sans-serif`;
      ctx.fillStyle = isLight ? "#4B4843" : "#C8C2B8";
      ctx.textAlign = "left";
      ctx.textBaseline = "top";
      let ly = by + headerH + 8 * s;
      for (const line of drawnBodyLines) {
        if (line) ctx.fillText(line, bx, ly);
        ly += lineH;
      }
    }

    ctx.restore();
  }

  // ---- Pass 3: Citation Footer (always anchored at safeTop right inside the title-safe box!) ----
  if (frame.citationFooter && frame.citationFooter.alpha > 0.01 && (!frame.creditSlate || frame.creditSlate.alpha < 0.4)) {
    const cf = frame.citationFooter;
    const rawCite = [cf.title, cf.doi ? `DOI: ${cf.doi}` : null].filter(Boolean).join(" · ");
    if (rawCite) {
      ctx.save();
      ctx.globalAlpha = cf.alpha * 0.9;
      const fontPx = Math.max(9, Math.round(13 * s));
      ctx.font = `500 ${fontPx}px Arimo, sans-serif`;
      ctx.fillStyle = isLight ? "#4B4843" : "#C8C2B8";
      ctx.textAlign = "right";
      ctx.textBaseline = "top";
      const drawnCite = wrapTextLines(ctx, rawCite, safeW, 1)[0] ?? rawCite;
      ctx.fillText(drawnCite, safeX + safeW, safeY);
      ctx.restore();
    }
  }

  // ---- Pass 4: Automatic CC-BY & Citation Credit Slate (centered strictly inside safe box!) ----
  if (frame.creditSlate && frame.creditSlate.alpha > 0.01) {
    const cs = frame.creditSlate;
    ctx.save();
    ctx.globalAlpha = cs.alpha;

    ctx.fillStyle = isLight ? "rgba(248, 246, 241, 0.96)" : "rgba(22, 21, 19, 0.94)";
    ctx.fillRect(0, 0, viewW, viewH);

    const maxCardW = Math.max(160, Math.min(safeW, 1120 * s));
    const maxCardH = Math.max(120, safeH);
    const padX = Math.max(14, 42 * s);
    const padY = Math.max(12, 34 * s);
    const innerW = Math.max(120, maxCardW - padX * 2);

    const titleFontPx = Math.max(13, Math.round(30 * s));
    const titleLineH = Math.round(titleFontPx * 1.25);
    const doiFontPx = Math.max(10, Math.round(15 * s));
    const lineFontPx = Math.max(10, Math.round(15 * s));
    const lineH = Math.round(lineFontPx * 1.42);
    const footerFontPx = Math.max(9, Math.round(13 * s));

    ctx.font = `700 ${titleFontPx}px Arimo, "STIX Two Math", sans-serif`;
    const titleLines = wrapTextLines(ctx, cs.title, innerW, 2);

    const headerH =
      titleLines.length * titleLineH +
      (cs.doi ? doiFontPx * 1.45 : 0) +
      20 * s;
    const footerBlockH =
      (cs.cc0Count > 0 ? footerFontPx * 1.6 : 0) +
      footerFontPx * 1.6 +
      10 * s;

    const availCreditH = Math.max(0, maxCardH - padY * 2 - headerH - footerBlockH - 12 * s);
    const maxCreditLines = Math.max(1, Math.min(10, Math.floor(availCreditH / Math.max(1, lineH))));

    ctx.font = `400 ${lineFontPx}px Arimo, "STIX Two Math", sans-serif`;
    const wrappedCredits: string[] = [];
    let shownAssets = 0;

    for (let i = 0; i < cs.ccByLines.length; i++) {
      const remainingAssets = cs.ccByLines.length - i;
      const linesLeft = maxCreditLines - wrappedCredits.length;
      if (linesLeft <= 0) break;
      const reserveOverflowLine = remainingAssets > 1 && linesLeft === 1;
      if (reserveOverflowLine) break;

      const budget = Math.min(2, linesLeft - (remainingAssets > 1 ? 1 : 0));
      const assetLines = wrapCreditEntryPreservingLicense(ctx, cs.ccByLines[i], innerW, Math.max(1, budget));
      if (wrappedCredits.length + assetLines.length > maxCreditLines) break;
      wrappedCredits.push(...assetLines);
      shownAssets++;
    }

    const hiddenAssets = cs.ccByLines.length - shownAssets;
    if (hiddenAssets > 0) {
      const notice = `+ ${hiddenAssets} additional attributed asset${hiddenAssets === 1 ? "" : "s"} — see .ATTRIBUTION.md`;
      const wrappedNotice = wrapTextLines(ctx, notice, innerW, 1)[0] ?? notice;
      if (wrappedCredits.length < maxCreditLines) {
        wrappedCredits.push(wrappedNotice);
      } else if (wrappedCredits.length > 0) {
        wrappedCredits[wrappedCredits.length - 1] = wrappedNotice;
      }
    }

    const creditBlockH = wrappedCredits.length > 0 ? wrappedCredits.length * lineH + 12 * s : 0;
    const contentH = headerH + creditBlockH + footerBlockH;
    const cardW = maxCardW;
    const cardH = Math.min(maxCardH, contentH + padY * 2);
    const cardX = safeX + (safeW - cardW) / 2;
    const cardY = safeY + (safeH - cardH) / 2;

    roundRectPath(ctx, cardX, cardY, cardW, cardH, 16 * s);
    ctx.fillStyle = isLight ? "#FFFFFF" : "rgba(29, 27, 24, 0.97)";
    ctx.fill();
    ctx.strokeStyle = isLight ? "rgba(26, 25, 23, 0.13)" : "rgba(244, 241, 234, 0.14)";
    ctx.lineWidth = Math.max(1, 1.5 * s);
    ctx.stroke();

    ctx.save();
    roundRectPath(ctx, cardX, cardY, cardW, cardH, 16 * s);
    ctx.clip();

    let curY = cardY + padY;

    ctx.font = `700 ${titleFontPx}px Arimo, "STIX Two Math", sans-serif`;
    ctx.fillStyle = isLight ? "#1A1917" : "#F4F1EA";
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (const tl of titleLines) {
      ctx.fillText(tl, safeCenterX, curY);
      curY += titleLineH;
    }

    if (cs.doi) {
      ctx.font = `500 ${doiFontPx}px ui-monospace, SFMono-Regular, Menlo, monospace`;
      ctx.fillStyle = isLight ? "#C85A3A" : "#DE7454";
      const drawnDoi = wrapTextLines(ctx, `DOI: ${cs.doi}`, innerW, 1)[0] ?? `DOI: ${cs.doi}`;
      ctx.fillText(drawnDoi, safeCenterX, curY);
      curY += doiFontPx * 1.45;
    }

    curY += 5 * s;
    ctx.fillStyle = isLight ? "#C85A3A" : "#DE7454";
    ctx.fillRect(safeCenterX - 42 * s, curY, 84 * s, Math.max(2, 3 * s));
    curY += 15 * s;

    const footerAreaTop = cardY + cardH - padY - footerBlockH;

    if (wrappedCredits.length > 0) {
      ctx.font = `400 ${lineFontPx}px Arimo, "STIX Two Math", sans-serif`;
      ctx.fillStyle = isLight ? "#4B4843" : "#E5E0D6";
      ctx.textAlign = "center";
      for (const line of wrappedCredits) {
        if (curY + lineH > footerAreaTop + 2) break;
        ctx.fillText(line, safeCenterX, curY);
        curY += lineH;
      }
    }

    let fy = footerAreaTop + 6 * s;
    if (cs.cc0Count > 0) {
      ctx.font = `400 ${footerFontPx}px Arimo, sans-serif`;
      ctx.fillStyle = isLight ? "#706B63" : "#958F84";
      ctx.fillText(
        `${cs.cc0Count} public-domain / CC0 asset${cs.cc0Count === 1 ? "" : "s"} included`,
        safeCenterX,
        fy,
        innerW,
      );
      fy += footerFontPx * 1.55;
    }

    ctx.font = `600 ${footerFontPx}px ui-monospace, SFMono-Regular, Menlo, monospace`;
    ctx.fillStyle = isLight ? "#A54326" : "#DE7454";
    ctx.fillText(cs.footer, safeCenterX, fy, innerW);

    ctx.restore();
    ctx.restore();
  }

  ctx.restore();
}
