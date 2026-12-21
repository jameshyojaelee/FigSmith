// Zero-dependency pure-TypeScript Animated GIF89a encoder:
// Median-cut 256-color global palette + 2x2 Bayer ordered dither + LZW + NETSCAPE2.0 loop.
// Supports both array encoding (`encodeAnimatedGif`) and low-memory streaming (`StreamingGifEncoder`)
// with cumulative centisecond delay distribution (0% duration drift at 30/24/15 fps).

export type GifFrameInput = {
  rgba: Uint8Array;
  delayMs: number;
};

class ByteSink {
  private buf: Uint8Array;
  private len = 0;

  constructor(initialCap = 65536) {
    this.buf = new Uint8Array(initialCap);
  }

  private ensure(extra: number) {
    if (this.len + extra <= this.buf.length) return;
    let cap = this.buf.length * 2;
    while (cap < this.len + extra) cap *= 2;
    const next = new Uint8Array(cap);
    next.set(this.buf.subarray(0, this.len));
    this.buf = next;
  }

  byte(b: number) {
    this.ensure(1);
    this.buf[this.len++] = b & 0xff;
  }

  u16(v: number) {
    this.ensure(2);
    this.buf[this.len++] = v & 0xff;
    this.buf[this.len++] = (v >> 8) & 0xff;
  }

  bytes(arr: Uint8Array | number[]) {
    this.ensure(arr.length);
    if (arr instanceof Uint8Array) {
      this.buf.set(arr, this.len);
      this.len += arr.length;
    } else {
      for (let i = 0; i < arr.length; i++) this.buf[this.len++] = arr[i] & 0xff;
    }
  }

  ascii(s: string) {
    this.ensure(s.length);
    for (let i = 0; i < s.length; i++) this.buf[this.len++] = s.charCodeAt(i) & 0xff;
  }

  finish(): Uint8Array {
    return this.buf.slice(0, this.len);
  }
}

type RgbBox = {
  samples: Uint32Array;
  start: number;
  end: number;
  rMin: number;
  rMax: number;
  gMin: number;
  gMax: number;
  bMin: number;
  bMax: number;
};

function computeBox(samples: Uint32Array, start: number, end: number): RgbBox {
  let rMin = 255, rMax = 0, gMin = 255, gMax = 0, bMin = 255, bMax = 0;
  for (let i = start; i < end; i++) {
    const c = samples[i];
    const r = (c >> 16) & 255;
    const g = (c >> 8) & 255;
    const b = c & 255;
    if (r < rMin) rMin = r;
    if (r > rMax) rMax = r;
    if (g < gMin) gMin = g;
    if (g > gMax) gMax = g;
    if (b < bMin) bMin = b;
    if (b > bMax) bMax = b;
  }
  return { samples, start, end, rMin, rMax, gMin, gMax, bMin, bMax };
}

/** Build a 256-entry RGB palette (768 bytes) via median-cut across sampled RGBA frames. */
export function buildMedianCutPalette(rgbaSamples: Uint8Array[], width: number, height: number): Uint8Array {
  const pixelCount = width * height;
  const maxSamples = 32768;
  const perFrameBudget = Math.max(256, Math.floor(maxSamples / Math.max(1, rgbaSamples.length)));
  const stride = Math.max(1, Math.floor(pixelCount / perFrameBudget));

  const raw: number[] = [];
  for (const d of rgbaSamples) {
    for (let p = 0; p < pixelCount; p += stride) {
      const i = p * 4;
      raw.push((d[i] << 16) | (d[i + 1] << 8) | d[i + 2]);
    }
  }

  const palette = new Uint8Array(256 * 3);
  if (raw.length === 0) return palette;

  const samples = Uint32Array.from(raw);
  const boxes: RgbBox[] = [computeBox(samples, 0, samples.length)];

  while (boxes.length < 256) {
    let bestIdx = -1;
    let bestScore = -1;
    for (let i = 0; i < boxes.length; i++) {
      const b = boxes[i];
      const count = b.end - b.start;
      if (count < 2) continue;
      const range = Math.max(b.rMax - b.rMin, b.gMax - b.gMin, b.bMax - b.bMin);
      if (range === 0) continue;
      const score = range * Math.sqrt(count);
      if (score > bestScore) {
        bestScore = score;
        bestIdx = i;
      }
    }
    if (bestIdx < 0) break;

    const box = boxes[bestIdx];
    const rRange = box.rMax - box.rMin;
    const gRange = box.gMax - box.gMin;
    const bRange = box.bMax - box.bMin;
    const shift = rRange >= gRange && rRange >= bRange ? 16 : gRange >= bRange ? 8 : 0;

    const slice = samples.subarray(box.start, box.end);
    slice.sort((a, b) => ((a >> shift) & 255) - ((b >> shift) & 255));
    const mid = box.start + ((box.end - box.start) >> 1);
    if (mid <= box.start || mid >= box.end) break;

    const left = computeBox(samples, box.start, mid);
    const right = computeBox(samples, mid, box.end);
    boxes.splice(bestIdx, 1, left, right);
  }

  for (let i = 0; i < boxes.length && i < 256; i++) {
    const b = boxes[i];
    let sr = 0, sg = 0, sb = 0;
    const cnt = Math.max(1, b.end - b.start);
    for (let j = b.start; j < b.end; j++) {
      const c = b.samples[j];
      sr += (c >> 16) & 255;
      sg += (c >> 8) & 255;
      sb += c & 255;
    }
    palette[i * 3] = Math.round(sr / cnt);
    palette[i * 3 + 1] = Math.round(sg / cnt);
    palette[i * 3 + 2] = Math.round(sb / cnt);
  }
  return palette;
}

/** 2x2 Bayer ordered dither offsets centered around 0 (range [-6, +6]). */
const BAYER_2X2 = [
  [-6, 2],
  [6, -2],
];

function buildRgb555Lookup(palette: Uint8Array, colorCount: number): Uint8Array {
  const lut = new Uint8Array(32768);
  const count = Math.min(256, Math.max(1, colorCount));
  for (let r5 = 0; r5 < 32; r5++) {
    const r = (r5 << 3) | (r5 >> 2);
    for (let g5 = 0; g5 < 32; g5++) {
      const g = (g5 << 3) | (g5 >> 2);
      for (let b5 = 0; b5 < 32; b5++) {
        const b = (b5 << 3) | (b5 >> 2);
        let best = 0;
        let bestDist = Infinity;
        for (let i = 0; i < count; i++) {
          const dr = r - palette[i * 3];
          const dg = g - palette[i * 3 + 1];
          const db = b - palette[i * 3 + 2];
          const dist = dr * dr * 2 + dg * dg * 4 + db * db * 3;
          if (dist < bestDist) {
            bestDist = dist;
            best = i;
            if (dist === 0) break;
          }
        }
        lut[(r5 << 10) | (g5 << 5) | b5] = best;
      }
    }
  }
  return lut;
}

function quantizeFrameWithBayer(
  rgba: Uint8Array,
  width: number,
  height: number,
  lut: Uint8Array,
  outIndices: Uint8Array,
): void {
  let pi = 0;
  let ri = 0;
  for (let y = 0; y < height; y++) {
    const row = BAYER_2X2[y & 1];
    for (let x = 0; x < width; x++) {
      const d = row[x & 1];
      let r = rgba[ri] + d;
      let g = rgba[ri + 1] + d;
      let b = rgba[ri + 2] + d;
      r = r < 0 ? 0 : r > 255 ? 255 : r;
      g = g < 0 ? 0 : g > 255 ? 255 : g;
      b = b < 0 ? 0 : b > 255 ? 255 : b;
      outIndices[pi++] = lut[((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)];
      ri += 4;
    }
  }
}

/** Standard GIF LZW encoder (minCodeSize = 8, clear=256, eoi=257, max code=4095). */
function writeLzwData(sink: ByteSink, indices: Uint8Array): void {
  const minCodeSize = 8;
  const clearCode = 1 << minCodeSize; // 256
  const eoiCode = clearCode + 1;      // 257
  sink.byte(minCodeSize);

  const HASH_SIZE = 8192;
  const HASH_MASK = HASH_SIZE - 1;
  const keys = new Int32Array(HASH_SIZE);
  const vals = new Int16Array(HASH_SIZE);
  keys.fill(-1);

  const subBlock = new Uint8Array(255);
  let subLen = 0;
  let bitBuf = 0;
  let bitCount = 0;

  const flushSubBlock = () => {
    if (subLen === 0) return;
    sink.byte(subLen);
    sink.bytes(subBlock.subarray(0, subLen));
    subLen = 0;
  };

  const emitCode = (code: number, size: number) => {
    bitBuf |= code << bitCount;
    bitCount += size;
    while (bitCount >= 8) {
      subBlock[subLen++] = bitBuf & 0xff;
      bitBuf >>= 8;
      bitCount -= 8;
      if (subLen === 255) flushSubBlock();
    }
  };

  let codeSize = minCodeSize + 1; // 9
  let nextCode = eoiCode + 1;     // 258
  emitCode(clearCode, codeSize);

  if (indices.length > 0) {
    let prefix = indices[0];
    for (let i = 1; i < indices.length; i++) {
      const k = indices[i];
      const key = (prefix << 8) | k;
      let h = ((key * 2654435761) >>> 19) & HASH_MASK;
      let found = -1;
      while (keys[h] !== -1) {
        if (keys[h] === key) {
          found = vals[h];
          break;
        }
        h = (h + 1) & HASH_MASK;
      }

      if (found !== -1) {
        prefix = found;
      } else {
        emitCode(prefix, codeSize);
        if (nextCode < 4096) {
          keys[h] = key;
          vals[h] = nextCode;
          if (nextCode === (1 << codeSize) && codeSize < 12) {
            codeSize++;
          }
          nextCode++;
        } else {
          emitCode(clearCode, codeSize);
          keys.fill(-1);
          codeSize = minCodeSize + 1;
          nextCode = eoiCode + 1;
        }
        prefix = k;
      }
    }
    emitCode(prefix, codeSize);
  }

  emitCode(eoiCode, codeSize);
  if (bitCount > 0) {
    subBlock[subLen++] = bitBuf & 0xff;
  }
  flushSubBlock();
  sink.byte(0x00); // Block terminator
}

/**
 * Low-memory streaming Animated GIF89a encoder.
 * Encodes one RGBA frame at a time into LZW bytes without retaining raw RGBA buffers in RAM,
 * and distributes centisecond delays cumulatively for zero cumulative duration drift.
 */
export class StreamingGifEncoder {
  private readonly sink: ByteSink;
  private readonly lut: Uint8Array;
  private readonly indices: Uint8Array;
  private readonly expectedBytes: number;
  private targetCumMs = 0;
  private emittedCumCs = 0;
  private frameCount = 0;
  private finished = false;

  constructor(
    private readonly width: number,
    private readonly height: number,
    palette: Uint8Array,
    opts?: { loop?: boolean },
  ) {
    if (width <= 0 || height <= 0) throw new Error("GIF dimensions must be positive");
    if (palette.length !== 256 * 3) throw new Error("GIF palette must be 768 bytes");
    this.expectedBytes = width * height * 4;
    this.lut = buildRgb555Lookup(palette, 256);
    this.indices = new Uint8Array(width * height);
    this.sink = new ByteSink(Math.max(65536, width * height));

    // 1. Header
    this.sink.ascii("GIF89a");
    // 2. Logical Screen Descriptor (Global Color Table Flag=1, ColorRes=7, Sort=0, Size=7 => 256 colors)
    this.sink.u16(width);
    this.sink.u16(height);
    this.sink.byte(0xf7);
    this.sink.byte(0x00);
    this.sink.byte(0x00);
    // 3. Global Color Table (768 bytes)
    this.sink.bytes(palette);
    // 4. NETSCAPE2.0 Application Extension (only when loop !== false)
    if (opts?.loop !== false) {
      this.sink.byte(0x21);
      this.sink.byte(0xff);
      this.sink.byte(0x0b);
      this.sink.ascii("NETSCAPE2.0");
      this.sink.byte(0x03);
      this.sink.byte(0x01);
      this.sink.u16(0x0000); // 0 = infinite loop
      this.sink.byte(0x00);
    }
  }

  addFrame(rgba: Uint8Array, delayMs: number): void {
    if (this.finished) throw new Error("GIF encoder already finished");
    if (rgba.length !== this.expectedBytes) {
      throw new Error(`GIF frame ${this.frameCount} byte length ${rgba.length} != ${this.expectedBytes}`);
    }

    // Cumulative centisecond delay distribution: prevents 10% speed drift at 30fps (33.33ms -> 3/3/4 cs)
    this.targetCumMs += Math.max(20, Number.isFinite(delayMs) ? delayMs : 67);
    const delayCs = Math.max(2, Math.round(this.targetCumMs / 10) - this.emittedCumCs);
    this.emittedCumCs += delayCs;

    // Graphic Control Extension
    this.sink.byte(0x21);
    this.sink.byte(0xf9);
    this.sink.byte(0x04);
    this.sink.byte(0x04); // Disposal method 1 (do not dispose)
    this.sink.u16(delayCs);
    this.sink.byte(0x00);
    this.sink.byte(0x00);

    // Image Descriptor
    this.sink.byte(0x2c);
    this.sink.u16(0);
    this.sink.u16(0);
    this.sink.u16(this.width);
    this.sink.u16(this.height);
    this.sink.byte(0x00);

    // Quantize + Bayer dither + LZW
    quantizeFrameWithBayer(rgba, this.width, this.height, this.lut, this.indices);
    writeLzwData(this.sink, this.indices);
    this.frameCount++;
  }

  finish(): Uint8Array {
    if (this.finished) throw new Error("GIF encoder already finished");
    if (this.frameCount === 0) throw new Error("GIF requires at least 1 frame");
    this.finished = true;
    this.sink.byte(0x3b); // GIF Trailer
    return this.sink.finish();
  }
}

/** Encode an array of RGBA frames into a spec-compliant Animated GIF89a Uint8Array. */
export function encodeAnimatedGif(
  frames: GifFrameInput[],
  width: number,
  height: number,
  opts?: { loop?: boolean },
): Uint8Array {
  if (width <= 0 || height <= 0) throw new Error("GIF dimensions must be positive");
  if (frames.length === 0) throw new Error("GIF requires at least 1 frame");
  const expectedBytes = width * height * 4;
  for (let i = 0; i < frames.length; i++) {
    if (frames[i].rgba.length !== expectedBytes) {
      throw new Error(`GIF frame ${i} byte length ${frames[i].rgba.length} != ${expectedBytes}`);
    }
  }
  const palette = buildMedianCutPalette(frames.map((f) => f.rgba), width, height);
  const enc = new StreamingGifEncoder(width, height, palette, opts);
  for (const f of frames) {
    enc.addFrame(f.rgba, f.delayMs);
  }
  return enc.finish();
}
