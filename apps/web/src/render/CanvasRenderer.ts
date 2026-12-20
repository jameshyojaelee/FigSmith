// Layer 2 of the Hybrid Tri-Layer canvas: Canvas2D, demand-driven rAF, 0 Hz idle.
// Paints paper, then the ordered world-mm display list. Icon/media sprites come
// from the multi-LOD ImageBitmap LRU (spriteCache.ts) with cacheEpoch guards.
import { iconUrl, inlineIconSvg } from "../catalog/catalog";
import { recolorSvg } from "../color/recolor";
import { assets } from "../bridge/assets";
import { PT_TO_MM } from "../scene/registry";
import type { Artboard, Cmd } from "../scene/types";
import type { LocalDraw, RecolorSpec, SpriteDraw, TextDraw } from "./displayList";
import { SpriteCache, cacheCapFor, lodFor } from "./spriteCache";

export type CameraState = { cx: number; cy: number; zoom: number }; // world center (mm), zoom 1 = 96 CSS px/in
export const BASE_PX_PER_MM = 96 / 25.4;
export const MIN_ZOOM = 0.01;
export const MAX_ZOOM = 64;

const svgText = new Map<string, Promise<string>>();
function fetchSvg(iconId: string): Promise<string> {
  const inline = inlineIconSvg(iconId);
  if (inline) return Promise.resolve(inline);
  let p = svgText.get(iconId);
  if (!p) {
    p = fetch(iconUrl(iconId)).then((r) => {
      if (!r.ok) throw new Error(`icon ${iconId}: HTTP ${r.status}`);
      return r.text();
    });
    p.catch(() => svgText.delete(iconId));
    svgText.set(iconId, p);
  }
  return p;
}

async function rasterize(src: Blob, w: number, h: number): Promise<ImageBitmap> {
  const url = URL.createObjectURL(src);
  try {
    const img = new Image();
    img.decoding = "async";
    img.src = url;
    await img.decode();
    const c = document.createElement("canvas");
    c.width = w;
    c.height = h;
    const ctx = c.getContext("2d")!;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(img, 0, 0, w, h);
    return await createImageBitmap(c);
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** Resolve a sprite base key to pixels: icon SVG (optionally recolored) or a media blob. */
type SpriteSource = { iconId: string; recolor: RecolorSpec | null; media?: string };

export type PaintStats = { frames: number; lastFrameMs: number; draws: number };

export class CanvasRenderer {
  readonly cache: SpriteCache<ImageBitmap>;
  private ctx: CanvasRenderingContext2D;
  private raf = 0;
  private dirty = false;
  private list: LocalDraw[] = [];
  private artboard: Artboard | null = null;
  private sources = new Map<string, SpriteSource>();
  private settleTimer = 0;
  private interacting = false;
  private cssW = 0;
  private cssH = 0;
  private dpr = 1;
  camera: CameraState = { cx: 90, cy: 70, zoom: 1 };
  stats: PaintStats = { frames: 0, lastFrameMs: 0, draws: 0 };
  onFrame: (() => void) | null = null;

  constructor(private canvas: HTMLCanvasElement) {
    this.ctx = canvas.getContext("2d", { alpha: true })!;
    this.cache = new SpriteCache<ImageBitmap>({
      capBytes: cacheCapFor(navigator.userAgent),
      decode: (baseKey, _lod, px) => this.decode(baseKey, px),
      onReady: () => this.invalidate(),
    });
  }

  private async decode(baseKey: string, px: { w: number; h: number }): Promise<ImageBitmap> {
    const src = this.sources.get(baseKey);
    if (!src) throw new Error("unknown sprite");
    if (src.media) {
      const blob = assets.get(src.media);
      if (!blob) throw new Error("media unavailable");
      return createImageBitmap(blob, { resizeWidth: px.w, resizeHeight: px.h, resizeQuality: "high" });
    }
    let svg = await fetchSvg(src.iconId);
    if (src.recolor) svg = recolorSvg(svg, src.recolor);
    svg = svg.replace(/<svg([^>]*?)\swidth="[^"]*"/, "<svg$1").replace(/<svg([^>]*?)\sheight="[^"]*"/, "<svg$1").replace("<svg", `<svg width="${px.w}" height="${px.h}" preserveAspectRatio="none"`);
    return rasterize(new Blob([svg], { type: "image/svg+xml" }), px.w, px.h);
  }

  get pxPerMm(): number {
    return BASE_PX_PER_MM * this.camera.zoom;
  }
  get size(): { w: number; h: number } {
    return { w: this.cssW, h: this.cssH };
  }

  resize(cssW: number, cssH: number, dpr: number): void {
    this.cssW = cssW;
    this.cssH = cssH;
    this.dpr = dpr;
    const bw = Math.max(1, Math.round(cssW * dpr));
    const bh = Math.max(1, Math.round(cssH * dpr));
    if (this.canvas.width !== bw || this.canvas.height !== bh) {
      this.canvas.width = bw;
      this.canvas.height = bh;
    }
    this.invalidate();
  }

  setScene(list: LocalDraw[], artboard: Artboard): void {
    this.list = list;
    this.artboard = artboard;
    for (const d of list) if (d.op === "sprite" && !this.sources.has(d.key)) this.sources.set(d.key, { iconId: d.iconId, recolor: d.recolor, media: d.media });
    this.invalidate();
  }

  setCamera(c: CameraState, interacting = false): void {
    this.camera = { ...c, zoom: Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, c.zoom)) };
    if (interacting) {
      this.interacting = true;
      clearTimeout(this.settleTimer);
      this.settleTimer = window.setTimeout(() => {
        this.interacting = false;
        this.invalidate(); // request final LOD after 50 ms settle
      }, 50);
    }
    this.invalidate();
  }

  worldToScreen(x: number, y: number): [number, number] {
    const k = this.pxPerMm;
    return [(x - this.camera.cx) * k + this.cssW / 2, (y - this.camera.cy) * k + this.cssH / 2];
  }
  screenToWorld(sx: number, sy: number): [number, number] {
    const k = this.pxPerMm;
    return [(sx - this.cssW / 2) / k + this.camera.cx, (sy - this.cssH / 2) / k + this.camera.cy];
  }

  invalidate(): void {
    this.dirty = true;
    if (!this.raf) this.raf = requestAnimationFrame(this.paint);
  }

  private paint = (): void => {
    this.raf = 0;
    if (!this.dirty) return; // stop rAF when clean (0 Hz idle)
    this.dirty = false;
    const t0 = performance.now();
    const ctx = this.ctx;
    const k = this.pxPerMm * this.dpr;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    ctx.setTransform(k, 0, 0, k, (this.cssW / 2 - this.camera.cx * this.pxPerMm) * this.dpr, (this.cssH / 2 - this.camera.cy * this.pxPerMm) * this.dpr);
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    const ab = this.artboard;
    if (ab) {
      ctx.save();
      ctx.shadowColor = "rgba(0,0,0,0.35)";
      ctx.shadowBlur = 40 * this.dpr;
      ctx.shadowOffsetY = 12 * this.dpr;
      ctx.fillStyle = ab.backgroundHex;
      ctx.fillRect(-ab.bleedMm, -ab.bleedMm, ab.widthMm + 2 * ab.bleedMm, ab.heightMm + 2 * ab.bleedMm);
      ctx.restore();
      ctx.fillStyle = ab.backgroundHex; // paper is opaque byte RGB, no filters
      ctx.fillRect(-ab.bleedMm, -ab.bleedMm, ab.widthMm + 2 * ab.bleedMm, ab.heightMm + 2 * ab.bleedMm);
    }
    let draws = 0;
    for (const d of this.list) {
      draws++;
      switch (d.op) {
        case "push":
          ctx.save();
          if (d.opacity < 1) ctx.globalAlpha *= d.opacity;
          if (d.clip) {
            ctx.beginPath();
            d.clip.forEach((p, i) => (i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])));
            ctx.closePath();
            ctx.clip();
          }
          break;
        case "pop":
          ctx.restore();
          break;
        case "path":
          this.drawPath(d.path, d.fill, d.stroke, d.strokePt, d.dash);
          break;
        case "sprite":
          this.drawSprite(d, k);
          break;
        case "text":
          this.drawText(d);
          break;
      }
    }
    this.stats = { frames: this.stats.frames + 1, lastFrameMs: performance.now() - t0, draws };
    this.onFrame?.();
  };

  private drawPath(cmds: Cmd[], fill: string | null, stroke: string | null, strokePt: number, dash?: number[]) {
    const ctx = this.ctx;
    const p = new Path2D();
    for (const c of cmds) {
      if (c[0] === "M") p.moveTo(c[1], c[2]);
      else if (c[0] === "L") p.lineTo(c[1], c[2]);
      else if (c[0] === "C") p.bezierCurveTo(c[1], c[2], c[3], c[4], c[5], c[6]);
      else p.closePath();
    }
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill(p, "nonzero");
    }
    if (stroke && strokePt > 0) {
      ctx.strokeStyle = stroke;
      ctx.lineWidth = strokePt * PT_TO_MM;
      ctx.setLineDash(dash ? dash.map((x) => x * PT_TO_MM) : []);
      ctx.stroke(p);
      ctx.setLineDash([]);
    }
  }

  private drawSprite(d: SpriteDraw, k: number) {
    const ctx = this.ctx;
    const longest = Math.max(d.box.w, d.box.h) * k;
    const lod = lodFor(longest);
    const exact = this.cache.get(d.key, lod);
    let bmp = exact;
    if (!exact) {
      const near = this.cache.nearest(d.key, lod);
      bmp = near?.bmp;
      // During pan/pinch reuse the nearest LOD; request the final LOD after settle.
      if (!near || !this.interacting) {
        const aspect = d.box.h / d.box.w || 1;
        const w = aspect <= 1 ? lod : Math.max(1, Math.round(lod / aspect));
        const h = aspect <= 1 ? Math.max(1, Math.round(lod * aspect)) : lod;
        this.cache.request(d.key, lod, w, h);
      }
    }
    ctx.save();
    ctx.translate(d.box.x, d.box.y);
    if (d.rotationDeg) ctx.rotate((d.rotationDeg * Math.PI) / 180);
    if (bmp) ctx.drawImage(bmp, 0, 0, d.box.w, d.box.h);
    else {
      ctx.fillStyle = "rgba(148,163,184,0.18)";
      ctx.fillRect(0, 0, d.box.w, d.box.h);
    }
    ctx.restore();
  }

  private drawText(d: TextDraw) {
    const ctx = this.ctx;
    const em = d.fontPt * PT_TO_MM;
    ctx.save();
    ctx.translate(d.at[0], d.at[1]);
    if (d.rotationDeg) ctx.rotate((d.rotationDeg * Math.PI) / 180);
    if (d.scale !== 1) ctx.scale(d.scale, d.scale);
    ctx.textBaseline = "alphabetic";
    d.lines.forEach((line, li) => {
      const font = (r: TextDraw["lines"][0][0]) => {
        const size = r.baseline === "normal" ? em : em * 0.7;
        return `${r.italic ? "italic " : ""}${r.bold ? "700" : "400"} ${size}px Arimo, "STIX Two Math", sans-serif`;
      };
      let width = 0;
      for (const r of line) {
        ctx.font = font(r);
        width += ctx.measureText(r.text).width;
      }
      let x = d.align === "left" ? 0 : d.align === "center" ? -width / 2 : -width;
      const y = li * em * 1.2;
      for (const r of line) {
        ctx.font = font(r);
        ctx.fillStyle = r.ink;
        const shift = r.baseline === "sub" ? 0.2 * em : r.baseline === "super" ? -0.35 * em : 0;
        ctx.fillText(r.text, x, y + shift);
        x += ctx.measureText(r.text).width;
      }
    });
    ctx.restore();
  }

  /** Read back paper pixels for Proof (never exported, never in undo). */
  readPaper(): { data: ImageData; x: number; y: number } | null {
    const ab = this.artboard;
    if (!ab) return null;
    const [sx, sy] = this.worldToScreen(0, 0);
    const [ex, ey] = this.worldToScreen(ab.widthMm, ab.heightMm);
    const x = Math.max(0, Math.floor(sx * this.dpr)), y = Math.max(0, Math.floor(sy * this.dpr));
    const w = Math.min(this.canvas.width, Math.ceil(ex * this.dpr)) - x;
    const h = Math.min(this.canvas.height, Math.ceil(ey * this.dpr)) - y;
    if (w <= 0 || h <= 0) return null;
    return { data: this.ctx.getImageData(x, y, w, h), x, y };
  }

  dispose(): void {
    cancelAnimationFrame(this.raf);
    clearTimeout(this.settleTimer);
    this.cache.dispose();
  }
}

/** Arimo text measurer (canvas) for overlay bounds; Rust layout is authoritative on export. */
export function canvasMeasurer(): (text: string, fontPt: number, bold: boolean, italic: boolean) => number {
  const c = document.createElement("canvas").getContext("2d")!;
  return (text, fontPt, bold, italic) => {
    c.font = `${italic ? "italic " : ""}${bold ? "700" : "400"} 100px Arimo, "STIX Two Math", sans-serif`;
    return (c.measureText(text).width / 100) * fontPt * PT_TO_MM;
  };
}
