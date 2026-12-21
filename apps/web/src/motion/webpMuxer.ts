// Zero-dependency pure-TypeScript RIFF Animated WebP muxer (VP8X + ANIM + ANMF).
// Extracts VP8 / VP8L (+ optional ALPH) payloads from per-frame WebP blobs and muxes
// an exact-duration animated WebP RIFF container.

export type WebpFrameInput = {
  webp: Uint8Array;
  durationMs: number;
};

export type ExtractedWebpFrame = {
  kind: "VP8 " | "VP8L";
  data: Uint8Array;
  alpha?: Uint8Array;
};

function readFourCC(bytes: Uint8Array, offset: number): string {
  return String.fromCharCode(
    bytes[offset],
    bytes[offset + 1],
    bytes[offset + 2],
    bytes[offset + 3],
  );
}

function readU32LE(bytes: Uint8Array, offset: number): number {
  return (
    (bytes[offset] |
      (bytes[offset + 1] << 8) |
      (bytes[offset + 2] << 16) |
      (bytes[offset + 3] << 24)) >>>
    0
  );
}

function writeFourCC(out: Uint8Array, offset: number, fourcc: string): void {
  out[offset] = fourcc.charCodeAt(0) & 0xff;
  out[offset + 1] = fourcc.charCodeAt(1) & 0xff;
  out[offset + 2] = fourcc.charCodeAt(2) & 0xff;
  out[offset + 3] = fourcc.charCodeAt(3) & 0xff;
}

function writeU16LE(out: Uint8Array, offset: number, val: number): void {
  out[offset] = val & 0xff;
  out[offset + 1] = (val >> 8) & 0xff;
}

function writeU24LE(out: Uint8Array, offset: number, val: number): void {
  out[offset] = val & 0xff;
  out[offset + 1] = (val >> 8) & 0xff;
  out[offset + 2] = (val >> 16) & 0xff;
}

function writeU32LE(out: Uint8Array, offset: number, val: number): void {
  out[offset] = val & 0xff;
  out[offset + 1] = (val >> 8) & 0xff;
  out[offset + 2] = (val >> 16) & 0xff;
  out[offset + 3] = (val >>> 24) & 0xff;
}

function makeChunk(fourcc: string, payload: Uint8Array): Uint8Array {
  const pad = payload.length & 1;
  const out = new Uint8Array(8 + payload.length + pad);
  writeFourCC(out, 0, fourcc);
  writeU32LE(out, 4, payload.length);
  out.set(payload, 8);
  return out;
}

/** Check whether a byte buffer starts with a valid RIFF....WEBP signature. */
export function isWebpContainer(bytes: Uint8Array): boolean {
  return (
    bytes.length >= 12 &&
    readFourCC(bytes, 0) === "RIFF" &&
    readFourCC(bytes, 8) === "WEBP"
  );
}

/** Helper to wrap a single VP8/VP8L payload chunk into a valid single-frame RIFF WEBP container. */
export function wrapSingleWebpChunk(fourcc: "VP8 " | "VP8L", payload: Uint8Array): Uint8Array {
  const chunk = makeChunk(fourcc, payload);
  const out = new Uint8Array(12 + chunk.length);
  writeFourCC(out, 0, "RIFF");
  writeU32LE(out, 4, 4 + chunk.length);
  writeFourCC(out, 8, "WEBP");
  out.set(chunk, 12);
  return out;
}

/** Extract the bitstream chunk (VP8 / VP8L + optional ALPH) from a single-frame WebP RIFF file. */
export function extractWebpFramePayload(singleWebp: Uint8Array): ExtractedWebpFrame {
  if (!isWebpContainer(singleWebp)) {
    throw new Error("Input is not a RIFF WEBP container");
  }
  let pos = 12;
  let alpha: Uint8Array | undefined;
  while (pos + 8 <= singleWebp.length) {
    const fourcc = readFourCC(singleWebp, pos);
    const size = readU32LE(singleWebp, pos + 4);
    const dataStart = pos + 8;
    const dataEnd = dataStart + size;
    if (dataEnd > singleWebp.length) {
      throw new Error(`Truncated WebP chunk "${fourcc}"`);
    }
    if (fourcc === "ALPH") {
      alpha = singleWebp.subarray(dataStart, dataEnd);
    } else if (fourcc === "VP8 " || fourcc === "VP8L") {
      return { kind: fourcc, data: singleWebp.subarray(dataStart, dataEnd), alpha };
    }
    pos = dataEnd + (size & 1);
  }
  throw new Error("WebP container did not contain a VP8 or VP8L bitstream chunk");
}

/**
 * Mux single-frame WebP frames into a spec-compliant Animated WebP RIFF container
 * (`VP8X` + `ANIM` + `ANMF` chunks) with exact cumulative duration ms preservation.
 */
export function muxAnimatedWebp(
  frames: WebpFrameInput[],
  width: number,
  height: number,
  opts?: { loopCount?: number; bgColor?: [number, number, number, number] },
): Uint8Array {
  if (width <= 0 || height <= 0 || width > 16777216 || height > 16777216) {
    throw new Error("WebP dimensions out of 24-bit bounds");
  }
  if (frames.length === 0) {
    throw new Error("Animated WebP requires at least 1 frame");
  }

  const extracted = frames.map((f) => extractWebpFramePayload(f.webp));
  const hasAlpha = extracted.some((e) => Boolean(e.alpha));

  // Distribute fractional frame durations cumulatively so sum(anmfDurations) === Math.round(sum(inputDurations))
  let targetCumMs = 0;
  let emittedCumMs = 0;
  const durationsMs: number[] = [];
  for (let i = 0; i < frames.length; i++) {
    targetCumMs += Math.max(1, frames[i].durationMs);
    const d = Math.max(1, Math.round(targetCumMs) - emittedCumMs);
    emittedCumMs += d;
    durationsMs.push(d);
  }

  // 1. VP8X chunk (10 bytes)
  const vp8xPayload = new Uint8Array(10);
  vp8xPayload[0] = 0x02 | (hasAlpha ? 0x10 : 0x00); // Animation flag + optional Alpha flag
  writeU24LE(vp8xPayload, 4, width - 1);
  writeU24LE(vp8xPayload, 7, height - 1);
  const vp8xChunk = makeChunk("VP8X", vp8xPayload);

  // 2. ANIM chunk (6 bytes: BGRA background + u16le loopCount)
  const animPayload = new Uint8Array(6);
  const bg = opts?.bgColor ?? [0, 0, 0, 255]; // [B, G, R, A]
  animPayload[0] = bg[0] & 0xff;
  animPayload[1] = bg[1] & 0xff;
  animPayload[2] = bg[2] & 0xff;
  animPayload[3] = bg[3] & 0xff;
  writeU16LE(animPayload, 4, opts?.loopCount ?? 0);
  const animChunk = makeChunk("ANIM", animPayload);

  // 3. ANMF chunks
  const anmfChunks: Uint8Array[] = [];
  let totalChunkBytes = vp8xChunk.length + animChunk.length;

  for (let i = 0; i < extracted.length; i++) {
    const frame = extracted[i];
    const alphChunk = frame.alpha ? makeChunk("ALPH", frame.alpha) : null;
    const imgChunk = makeChunk(frame.kind, frame.data);
    const bodyLen = 16 + (alphChunk ? alphChunk.length : 0) + imgChunk.length;
    const anmfPayload = new Uint8Array(bodyLen);

    // 16-byte ANMF header
    writeU24LE(anmfPayload, 0, 0);              // Frame X / 2
    writeU24LE(anmfPayload, 3, 0);              // Frame Y / 2
    writeU24LE(anmfPayload, 6, width - 1);      // Frame Width - 1
    writeU24LE(anmfPayload, 9, height - 1);     // Frame Height - 1
    writeU24LE(anmfPayload, 12, durationsMs[i]); // Frame Duration ms (24-bit)
    anmfPayload[15] = 0x02;                     // Do not blend (replace canvas cleanly)

    let off = 16;
    if (alphChunk) {
      anmfPayload.set(alphChunk, off);
      off += alphChunk.length;
    }
    anmfPayload.set(imgChunk, off);

    const chunk = makeChunk("ANMF", anmfPayload);
    anmfChunks.push(chunk);
    totalChunkBytes += chunk.length;
  }

  // 4. Assemble final RIFF container
  const out = new Uint8Array(12 + totalChunkBytes);
  writeFourCC(out, 0, "RIFF");
  writeU32LE(out, 4, 4 + totalChunkBytes);
  writeFourCC(out, 8, "WEBP");
  let pos = 12;
  out.set(vp8xChunk, pos);
  pos += vp8xChunk.length;
  out.set(animChunk, pos);
  pos += animChunk.length;
  for (const chunk of anmfChunks) {
    out.set(chunk, pos);
    pos += chunk.length;
  }
  return out;
}
