// Local media store keyed by exact SHA-256 (R-03: blobs never live inside the
// .figsmith JSON). Memory first, IndexedDB best-effort for browser drafts; Safari
// Private Browsing falls back to volatile memory with an explicit loss warning.
import { sha256Hex } from "./platform";

const mem = new Map<string, Blob>();
let idb: Promise<IDBDatabase | null> | null = null;
let persistent: boolean | null = null;
const listeners = new Set<() => void>();

function db(): Promise<IDBDatabase | null> {
  idb ??= new Promise((resolve) => {
    try {
      const req = indexedDB.open("figsmith-assets", 1);
      req.onupgradeneeded = () => req.result.createObjectStore("blobs");
      req.onsuccess = () => {
        persistent = true;
        resolve(req.result);
      };
      req.onerror = () => {
        persistent = false;
        resolve(null);
      };
    } catch {
      persistent = false;
      resolve(null);
    }
  });
  return idb;
}

export const assets = {
  has(sha: string): boolean {
    return mem.has(sha);
  },
  get(sha: string): Blob | undefined {
    return mem.get(sha);
  },
  /** Store bytes; returns the verified digest. */
  async put(blob: Blob): Promise<string> {
    const sha = await sha256Hex(await blob.arrayBuffer());
    mem.set(sha, blob);
    listeners.forEach((l) => l());
    const d = await db();
    if (d) {
      try {
        d.transaction("blobs", "readwrite").objectStore("blobs").put(blob, sha);
      } catch {
        /* quota or private mode: memory only */
      }
    }
    return sha;
  },
  /** Rehydrate digests referenced by an opened document; verifies bytes against the digest. */
  async hydrate(shas: string[]): Promise<{ restored: string[]; missing: string[]; mismatched: string[] }> {
    const d = await db();
    const out = { restored: [] as string[], missing: [] as string[], mismatched: [] as string[] };
    for (const sha of shas) {
      if (mem.has(sha)) {
        out.restored.push(sha);
        continue;
      }
      const blob: Blob | undefined = d
        ? await new Promise((res) => {
            try {
              const r = d.transaction("blobs").objectStore("blobs").get(sha);
              r.onsuccess = () => res(r.result as Blob | undefined);
              r.onerror = () => res(undefined);
            } catch {
              res(undefined);
            }
          })
        : undefined;
      if (!blob) out.missing.push(sha);
      else if ((await sha256Hex(await blob.arrayBuffer())) !== sha) out.mismatched.push(sha);
      else {
        mem.set(sha, blob);
        out.restored.push(sha);
      }
    }
    listeners.forEach((l) => l());
    return out;
  },
  persistence(): "indexeddb" | "memory" | "unknown" {
    return persistent === null ? "unknown" : persistent ? "indexeddb" : "memory";
  },
  /** Drop volatile in-memory blob references on iOS `osi:memory-warning` (IndexedDB remains intact). */
  clearMemoryCache(keepShas?: Set<string>): number {
    let cleared = 0;
    for (const key of [...mem.keys()]) {
      if (keepShas && keepShas.has(key)) continue;
      mem.delete(key);
      cleared++;
    }
    if (cleared > 0) listeners.forEach((l) => l());
    return cleared;
  },
  subscribe(fn: () => void) {
    listeners.add(fn);
    return () => listeners.delete(fn);
  },
};
