// §5 Hybrid Tri-Layer Canvas RPC types (one Dedicated Worker per web document).
import type { BlobRef, Camera, Edit, Failure, FigSmithDocV1, Frame, Hash, Hit, Id, Int, LinkedPanelNode, MicroplateNode, Mm, Point, Report, Source, Stamp, Target } from "../scene/types";

export type Empty = Record<string, never>;
export type WorkerOps = {
  open: [{ file: BlobRef; assets: BlobRef[] }, { document: FigSmithDocV1 }];
  link: [{ nodeId: Id; source: Source; media: BlobRef }, { changed: Id[] }];
  asset: [{ blob: BlobRef }, { stored: Hash }];
  edit: [{ edits: Edit[]; preview: boolean }, { changed: Id[]; frame: Frame | null }];
  frame: [{ camera: Camera; selected: Id[] }, Frame];
  hit: [{ at: Point; toleranceMm: Mm }, { ids: Id[] }];
  decode: [{ key: Hash }, { blob: BlobRef }];
  search: [{ query: string; zeroOnly: boolean; limit: Int }, { items: Hit[] }];
  audit: [{ target: Target }, Report];
  export: [{ target: Target; allowWarnings: boolean }, { file: BlobRef; report: Report }];
  save: [{ portable: boolean }, { file: BlobRef }];
  cancel: [{ requestId: Int }, { cancelled: boolean }];
  close: [Empty, Empty];
};
export type RequestV1 = { [K in keyof WorkerOps]: Stamp & { method: K; params: WorkerOps[K][0] } }[keyof WorkerOps];
export type ResponseV1 = { [K in keyof WorkerOps]: Stamp & { method: K } & ({ ok: true; result: WorkerOps[K][1] } | { ok: false; error: Failure }) }[keyof WorkerOps];
/** Structured-clone envelope: JSON metadata + transfer list in exact array order. */
export type WireMessage = { json: string; buffers: ArrayBuffer[] };

export type { FigSmithDocV1, Hit, Id, Report, Stamp, Target, LinkedPanelNode, MicroplateNode };
