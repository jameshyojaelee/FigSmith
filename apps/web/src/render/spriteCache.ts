// Multi-LOD ImageBitmap sprite cache (R-12, docs/SCENE_SCHEMA_V1.md §5.3).
//
// - Charge width × height × 4 bytes per entry; LRU cap 96 MiB on WebKit/WKWebView,
//   128 MiB elsewhere. Bytes are reserved *before* a decode starts.
// - At most 4 decodes in flight.
// - Monotonic `cacheEpoch`: invalidation bumps it; any decode that resolves for an
//   older epoch is closed immediately and never inserted (Apple Silicon UMA leak guard).
// - Bitmaps are closed on eviction, invalidation and teardown.

export const MIB = 1024 * 1024;
export const WEBKIT_CAP_BYTES = 96 * MIB;
export const CHROMIUM_CAP_BYTES = 128 * MIB;
export const MAX_IN_FLIGHT = 4;

export interface Closable {
  readonly width: number;
  readonly height: number;
  close(): void;
}

export type Decoder<B extends Closable> = (baseKey: string, lod: number, px: { w: number; h: number }) => Promise<B>;

type Entry<B> = { key: string; baseKey: string; lod: number; bmp: B; bytes: number };
type Pending = { key: string; baseKey: string; lod: number; w: number; h: number };

export function isWebKitEngine(ua: string): boolean {
  return /AppleWebKit/.test(ua) && !/(Chrome|Chromium|CriOS|Edg|OPR|Android)/.test(ua);
}
export function cacheCapFor(ua: string): number {
  return isWebKitEngine(ua) ? WEBKIT_CAP_BYTES : CHROMIUM_CAP_BYTES;
}
/** LOD = next power of two of the longest on-screen backing edge, clamped to 64..1024. */
export function lodFor(longestBackingPx: number): number {
  const v = Math.max(64, Math.min(1024, longestBackingPx));
  return 2 ** Math.ceil(Math.log2(v));
}

export class SpriteCache<B extends Closable> {
  private entries = new Map<string, Entry<B>>(); // insertion order = LRU order
  private inFlight = new Map<string, { epoch: number; reserved: number }>();
  private queue: Pending[] = [];
  private used = 0;
  private reserved = 0;
  private active = 0; // decodes actually running, including superseded ones
  private _epoch = 0;
  private disposed = false;
  /** Bitmaps handed to `close()` by this cache (for leak accounting in tests/soak). */
  closedCount = 0;
  createdCount = 0;
  staleClosed = 0;

  constructor(
    private readonly opts: {
      capBytes: number;
      decode: Decoder<B>;
      maxInFlight?: number;
      onReady?: (key: string) => void;
    },
  ) {}

  get epoch(): number {
    return this._epoch;
  }
  get capBytes(): number {
    return this.opts.capBytes;
  }

  static key(baseKey: string, lod: number): string {
    return `${baseKey}@${lod}`;
  }

  get(baseKey: string, lod: number): B | undefined {
    const k = SpriteCache.key(baseKey, lod);
    const e = this.entries.get(k);
    if (!e) return undefined;
    this.entries.delete(k);
    this.entries.set(k, e); // touch
    return e.bmp;
  }

  /** Nearest available LOD for the base key (reused while panning/pinching). */
  nearest(baseKey: string, lod: number): { bmp: B; lod: number } | undefined {
    let best: Entry<B> | undefined;
    for (const e of this.entries.values()) {
      if (e.baseKey !== baseKey) continue;
      if (!best || Math.abs(Math.log2(e.lod / lod)) < Math.abs(Math.log2(best.lod / lod))) best = e;
    }
    return best ? { bmp: best.bmp, lod: best.lod } : undefined;
  }

  has(baseKey: string, lod: number): boolean {
    return this.entries.has(SpriteCache.key(baseKey, lod));
  }

  /** Queue a decode at the given LOD. `w`/`h` are the expected backing pixels. */
  request(baseKey: string, lod: number, w: number, h: number): void {
    if (this.disposed) return;
    const key = SpriteCache.key(baseKey, lod);
    if (this.entries.has(key) || this.inFlight.get(key)?.epoch === this._epoch || this.queue.some((q) => q.key === key)) return;
    this.queue.push({ key, baseKey, lod, w: Math.max(1, Math.round(w)), h: Math.max(1, Math.round(h)) });
    this.pump();
  }

  private pump(): void {
    const max = this.opts.maxInFlight ?? MAX_IN_FLIGHT;
    while (this.active < max && this.queue.length) {
      const job = this.queue.shift()!;
      const need = job.w * job.h * 4;
      if (need > this.opts.capBytes) continue; // can never fit
      this.evictUntil(need);
      if (this.used + this.reserved + need > this.opts.capBytes) {
        // Everything left is reserved by in-flight work; retry later.
        this.queue.unshift(job);
        return;
      }
      this.reserved += need;
      this.active++;
      const epoch = this._epoch;
      this.inFlight.set(job.key, { epoch, reserved: need });
      this.opts
        .decode(job.baseKey, job.lod, { w: job.w, h: job.h })
        .then(
          (bmp) => this.resolve(job, epoch, need, bmp),
          () => this.release(job.key, epoch, need),
        );
    }
  }

  private release(key: string, epoch: number, need: number): void {
    const f = this.inFlight.get(key);
    if (f && f.epoch === epoch) this.inFlight.delete(key);
    this.reserved -= need;
    this.active--;
    this.pump();
  }

  private resolve(job: Pending, epoch: number, need: number, bmp: B): void {
    this.createdCount++;
    this.release(job.key, epoch, need);
    if (this.disposed || epoch !== this._epoch) {
      // Stale resolution: close immediately (R-12).
      bmp.close();
      this.closedCount++;
      this.staleClosed++;
      return;
    }
    const bytes = bmp.width * bmp.height * 4;
    this.evictUntil(bytes);
    if (this.used + this.reserved + bytes > this.opts.capBytes) {
      bmp.close();
      this.closedCount++;
      return;
    }
    const prev = this.entries.get(job.key);
    if (prev) this.drop(prev);
    this.entries.set(job.key, { key: job.key, baseKey: job.baseKey, lod: job.lod, bmp, bytes });
    this.used += bytes;
    this.opts.onReady?.(job.key);
  }

  private evictUntil(need: number): void {
    for (const e of this.entries.values()) {
      if (this.used + this.reserved + need <= this.opts.capBytes) return;
      this.drop(e);
    }
  }

  private drop(e: Entry<B>): void {
    if (!this.entries.has(e.key)) return;
    this.entries.delete(e.key);
    this.used -= e.bytes;
    e.bmp.close();
    this.closedCount++;
  }

  /** Supersede every cached and in-flight decode (theme, document or asset change). */
  invalidate(): void {
    this._epoch++;
    this.queue = [];
    for (const e of [...this.entries.values()]) this.drop(e);
  }

  /** Drop all LODs of one base key (e.g. a single icon recolor). */
  invalidateKey(baseKey: string): void {
    this.queue = this.queue.filter((q) => q.baseKey !== baseKey);
    for (const e of [...this.entries.values()]) if (e.baseKey === baseKey) this.drop(e);
  }

  dispose(): void {
    this.disposed = true;
    this.invalidate();
  }

  stats() {
    return {
      epoch: this._epoch,
      entries: this.entries.size,
      usedBytes: this.used,
      reservedBytes: this.reserved,
      inFlight: this.active,
      queued: this.queue.length,
      created: this.createdCount,
      closed: this.closedCount,
      staleClosed: this.staleClosed,
      live: this.createdCount - this.closedCount,
    };
  }
}
