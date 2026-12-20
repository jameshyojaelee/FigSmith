import { describe, expect, it, vi } from "vitest";
import { CHROMIUM_CAP_BYTES, MIB, SpriteCache, WEBKIT_CAP_BYTES, cacheCapFor, lodFor, type Closable } from "../render/spriteCache";

class FakeBitmap implements Closable {
  closed = false;
  close = vi.fn(() => {
    this.closed = true;
  });
  constructor(readonly width: number, readonly height: number) {}
}

function deferredDecoder() {
  const pending: { key: string; resolve: (b: FakeBitmap) => void; px: { w: number; h: number } }[] = [];
  const decode = (key: string, _lod: number, px: { w: number; h: number }) =>
    new Promise<FakeBitmap>((resolve) => pending.push({ key, resolve, px }));
  const flushOne = async () => {
    const p = pending.shift()!;
    const b = new FakeBitmap(p.px.w, p.px.h);
    p.resolve(b);
    await Promise.resolve();
    await Promise.resolve();
    return b;
  };
  return { decode, pending, flushOne };
}

describe("sprite LRU cache (R-12)", () => {
  it("caps at 96 MiB on WebKit/WKWebView and 128 MiB on Chromium", () => {
    expect(WEBKIT_CAP_BYTES).toBe(96 * MIB);
    expect(CHROMIUM_CAP_BYTES).toBe(128 * MIB);
    expect(cacheCapFor("Mozilla/5.0 (Macintosh; Intel Mac OS X 15_6) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15")).toBe(WEBKIT_CAP_BYTES);
    expect(cacheCapFor("Mozilla/5.0 (Macintosh) AppleWebKit/605.1.15 (KHTML, like Gecko)")).toBe(WEBKIT_CAP_BYTES); // WKWebView
    expect(cacheCapFor("Mozilla/5.0 (Macintosh) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36")).toBe(CHROMIUM_CAP_BYTES);
  });
  it("LOD is the next power of two clamped to 64..1024", () => {
    expect(lodFor(10)).toBe(64);
    expect(lodFor(65)).toBe(128);
    expect(lodFor(512)).toBe(512);
    expect(lodFor(5000)).toBe(1024);
  });
  it("closes a decode that resolves after cacheEpoch advanced and never inserts it", async () => {
    const d = deferredDecoder();
    const cache = new SpriteCache<FakeBitmap>({ capBytes: 128 * MIB, decode: d.decode });
    cache.request("icon-a", 256, 256, 256);
    expect(cache.epoch).toBe(0);
    cache.invalidate(); // supersession → epoch 1
    expect(cache.epoch).toBe(1);
    const late = await d.flushOne();
    expect(late.close).toHaveBeenCalledTimes(1);
    expect(cache.get("icon-a", 256)).toBeUndefined();
    const s = cache.stats();
    expect(s.staleClosed).toBe(1);
    expect(s.live).toBe(0);
    expect(s.reservedBytes).toBe(0);
  });
  it("charges w×h×4, evicts LRU first and closes evicted bitmaps", async () => {
    const d = deferredDecoder();
    const cap = 3 * 256 * 256 * 4; // room for exactly three 256² sprites
    const cache = new SpriteCache<FakeBitmap>({ capBytes: cap, decode: d.decode });
    const bmps: FakeBitmap[] = [];
    for (const k of ["a", "b", "c"]) {
      cache.request(k, 256, 256, 256);
      bmps.push(await d.flushOne());
    }
    expect(cache.stats().usedBytes).toBe(cap);
    cache.get("a", 256); // touch a → b is now least recently used
    cache.request("d", 256, 256, 256);
    expect(bmps[1].close).toHaveBeenCalledTimes(1); // b evicted to reserve before decode
    expect(bmps[0].closed || bmps[2].closed).toBe(false);
    await d.flushOne();
    expect(cache.get("b", 256)).toBeUndefined();
    expect(cache.get("d", 256)).toBeDefined();
    expect(cache.stats().usedBytes).toBeLessThanOrEqual(cap);
  });
  it("runs at most four decodes in flight and reserves bytes before decoding", async () => {
    const d = deferredDecoder();
    const cache = new SpriteCache<FakeBitmap>({ capBytes: 128 * MIB, decode: d.decode });
    for (let i = 0; i < 10; i++) cache.request(`k${i}`, 128, 128, 128);
    expect(d.pending.length).toBe(4);
    expect(cache.stats().reservedBytes).toBe(4 * 128 * 128 * 4);
    expect(cache.stats().queued).toBe(6);
    await d.flushOne();
    expect(d.pending.length).toBe(4);
  });
  it("closes every bitmap on teardown and ignores late resolutions (zero leaks)", async () => {
    const d = deferredDecoder();
    const cache = new SpriteCache<FakeBitmap>({ capBytes: 128 * MIB, decode: d.decode });
    for (let i = 0; i < 6; i++) cache.request(`k${i}`, 128, 128, 128);
    await d.flushOne();
    await d.flushOne();
    cache.dispose();
    while (d.pending.length) await d.flushOne();
    const s = cache.stats();
    expect(s.created).toBe(s.closed);
    expect(s.live).toBe(0);
    expect(s.entries).toBe(0);
  });
  it("reuses the nearest LOD while a final LOD is pending", async () => {
    const d = deferredDecoder();
    const cache = new SpriteCache<FakeBitmap>({ capBytes: 128 * MIB, decode: d.decode });
    cache.request("icon", 128, 128, 128);
    await d.flushOne();
    expect(cache.nearest("icon", 512)?.lod).toBe(128);
  });
});
