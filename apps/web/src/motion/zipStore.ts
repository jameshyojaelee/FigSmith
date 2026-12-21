// Zero-dependency pure-TypeScript Store-mode ZIP archive builder
// (for PNG frame sequence + encode_mp4.sh + ATTRIBUTION.md export).

export type ZipEntryInput = {
  name: string;
  data: Uint8Array | string;
};

const utf8 = new TextEncoder();

// Standard IEEE 802.3 CRC-32 lookup table
const CRC_TABLE = new Uint32Array(256);
for (let i = 0; i < 256; i++) {
  let c = i;
  for (let j = 0; j < 8; j++) {
    c = (c & 1) !== 0 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  }
  CRC_TABLE[i] = c >>> 0;
}

export function crc32(bytes: Uint8Array): number {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i++) {
    c = CRC_TABLE[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function writeU16(view: DataView, off: number, v: number) {
  view.setUint16(off, v & 0xffff, true);
}

function writeU32(view: DataView, off: number, v: number) {
  view.setUint32(off, v >>> 0, true);
}

/** Build a valid uncompressed (STORE method 0) ZIP archive from entries. */
export function buildZipStore(entries: ZipEntryInput[]): Uint8Array {
  const prepared = entries.map((e) => {
    const nameBytes = utf8.encode(e.name.replace(/^\/+/, ""));
    const dataBytes = typeof e.data === "string" ? utf8.encode(e.data) : e.data;
    const crc = crc32(dataBytes);
    return { nameBytes, dataBytes, crc, localOffset: 0 };
  });

  let localTotal = 0;
  let cdTotal = 0;
  for (const item of prepared) {
    item.localOffset = localTotal;
    localTotal += 30 + item.nameBytes.length + item.dataBytes.length;
    cdTotal += 46 + item.nameBytes.length;
  }
  const eocdSize = 22;
  const out = new Uint8Array(localTotal + cdTotal + eocdSize);
  const view = new DataView(out.buffer);

  // 1. Local File Headers + Data
  let pos = 0;
  for (const item of prepared) {
    writeU32(view, pos, 0x04034b50); // PK\x03\x04
    writeU16(view, pos + 4, 20);     // Version needed: 2.0
    writeU16(view, pos + 6, 0x0800); // UTF-8 filename flag
    writeU16(view, pos + 8, 0);      // Compression: STORE (0)
    writeU16(view, pos + 10, 0);     // Mod time
    writeU16(view, pos + 12, 0x21);  // Mod date (1980-01-01)
    writeU32(view, pos + 14, item.crc);
    writeU32(view, pos + 18, item.dataBytes.length);
    writeU32(view, pos + 22, item.dataBytes.length);
    writeU16(view, pos + 26, item.nameBytes.length);
    writeU16(view, pos + 28, 0);     // Extra field length
    out.set(item.nameBytes, pos + 30);
    out.set(item.dataBytes, pos + 30 + item.nameBytes.length);
    pos += 30 + item.nameBytes.length + item.dataBytes.length;
  }

  // 2. Central Directory Headers
  const cdOffset = pos;
  for (const item of prepared) {
    writeU32(view, pos, 0x02014b50); // PK\x01\x02
    writeU16(view, pos + 4, 20);     // Version made by
    writeU16(view, pos + 6, 20);     // Version needed
    writeU16(view, pos + 8, 0x0800); // UTF-8 filename flag
    writeU16(view, pos + 10, 0);     // Compression: STORE
    writeU16(view, pos + 12, 0);     // Mod time
    writeU16(view, pos + 14, 0x21);  // Mod date
    writeU32(view, pos + 16, item.crc);
    writeU32(view, pos + 20, item.dataBytes.length);
    writeU32(view, pos + 24, item.dataBytes.length);
    writeU16(view, pos + 28, item.nameBytes.length);
    writeU16(view, pos + 30, 0);     // Extra len
    writeU16(view, pos + 32, 0);     // Comment len
    writeU16(view, pos + 34, 0);     // Disk number start
    writeU16(view, pos + 36, 0);     // Internal file attrs
    writeU32(view, pos + 38, 0);     // External file attrs
    writeU32(view, pos + 42, item.localOffset);
    out.set(item.nameBytes, pos + 46);
    pos += 46 + item.nameBytes.length;
  }

  // 3. End of Central Directory Record (EOCD)
  writeU32(view, pos, 0x06054b50); // PK\x05\x06
  writeU16(view, pos + 4, 0);      // Disk number
  writeU16(view, pos + 6, 0);      // Start disk
  writeU16(view, pos + 8, prepared.length);
  writeU16(view, pos + 10, prepared.length);
  writeU32(view, pos + 12, cdTotal);
  writeU32(view, pos + 16, cdOffset);
  writeU16(view, pos + 20, 0);     // Comment length

  return out;
}
