// Transactional document store: atomic multi-edit commits, revision counter,
// one-step undo/redo per commit, transient previews (§1 runtime revision rules).
import { validateDoc, ValidationError } from "./validate";
import type { Credit, Edit, FigSmithDocV1, Id, SceneNode } from "./types";
import { PALETTE_LABEL } from "./registry";

export type CreditResolver = (iconOrCreditId: Id) => Credit | undefined;

export type CommitResult = { ok: true; changed: Id[]; rev: number } | { ok: false; error: string; pointer: string; currentRev: number };

type HistoryEntry = { doc: FigSmithDocV1; label: string; squashKey?: string };

export type DocStoreSnapshot = {
  doc: FigSmithDocV1;
  rev: number;
  savedRev: number;
  undoStack: HistoryEntry[];
  redoStack: HistoryEntry[];
};

export function applyEdits(base: FigSmithDocV1, edits: Edit[], resolveCredit: CreditResolver): FigSmithDocV1 {
  const doc: FigSmithDocV1 = {
    ...base,
    nodes: { ...base.nodes },
    layers: base.layers,
    provenance: { ...base.provenance },
    attribution: { ...base.attribution },
  };
  let themeChanged = false;
  for (const e of edits) {
    switch (e.op) {
      case "put":
        doc.nodes[e.node.id] = e.node;
        break;
      case "bind":
        doc.nodes[e.node.id] = e.node;
        doc.provenance[e.node.id] = e.source;
        break;
      case "remove": {
        delete doc.nodes[e.nodeId];
        delete doc.provenance[e.nodeId];
        doc.layers = doc.layers.map((l) => (l.roots.includes(e.nodeId) ? { ...l, roots: l.roots.filter((r) => r !== e.nodeId) } : l));
        for (const n of Object.values(doc.nodes)) {
          if (n.type === "group" && n.children.includes(e.nodeId)) doc.nodes[n.id] = { ...n, children: n.children.filter((c) => c !== e.nodeId) };
        }
        if (doc.motion) {
          const prunedTracks = doc.motion.tracks.filter((tr) => tr.nodeId !== e.nodeId);
          const prunedBeats = doc.motion.beats.map((b) => {
            if (!b.spotlight || !b.spotlight.nodeIds.includes(e.nodeId)) return b;
            const rest = b.spotlight.nodeIds.filter((id) => id !== e.nodeId);
            return { ...b, spotlight: rest.length ? { ...b.spotlight, nodeIds: rest } : null };
          });
          doc.motion = { ...doc.motion, tracks: prunedTracks, beats: prunedBeats };
        }
        break;
      }
      case "layers":
        doc.layers = e.layers;
        break;
      case "layout":
        doc.journalPreset = e.preset;
        doc.artboard = e.artboard;
        break;
      case "theme":
        doc.theme = e.theme;
        themeChanged = true;
        break;
      case "title":
        doc.title = e.title;
        break;
      case "caption":
        doc.captionPanelRefs = e.refs;
        break;
      case "motion":
        if (e.motion === null) {
          delete doc.motion;
        } else {
          doc.motion = e.motion;
        }
        break;
    }
  }
  // Credit ledger: referenced records only; core resolves new icon credits.
  const referenced = new Set<Id>();
  for (const n of Object.values(doc.nodes)) n.creditIds.forEach((c) => referenced.add(c));
  const ledger: Record<Id, Credit> = {};
  for (const id of [...referenced].sort()) {
    const c = doc.attribution[id] ?? base.attribution[id] ?? resolveCredit(id);
    if (c) ledger[id] = c;
  }
  if (themeChanged) {
    const note = `Recolored to ${PALETTE_LABEL[doc.theme.paletteId]} palette (Studio Harmonized)`;
    for (const n of Object.values(doc.nodes)) {
      if (n.type !== "icon" || n.style !== "studio") continue;
      const c = ledger[n.iconId];
      if (!c || c.normalization_tier === "PreserveVerbatimSanitized") continue;
      if (c.modifications_history[c.modifications_history.length - 1] !== note) ledger[n.iconId] = { ...c, modifications_history: [...c.modifications_history, note] };
    }
  }
  doc.attribution = ledger;
  return doc;
}

function changedIds(a: FigSmithDocV1, b: FigSmithDocV1): Id[] {
  const ids = new Set([...Object.keys(a.nodes), ...Object.keys(b.nodes)]);
  const out: Id[] = [];
  const themeChanged = a.theme !== b.theme;
  for (const id of ids) {
    const x = a.nodes[id], y = b.nodes[id];
    if (x !== y && JSON.stringify(x) !== JSON.stringify(y)) out.push(id);
    else if (themeChanged && y) out.push(id);
  }
  return out.sort();
}

export class DocStore {
  private _doc: FigSmithDocV1;
  private _rev = 0;
  private _preview: FigSmithDocV1 | null = null;
  private undoStack: HistoryEntry[] = [];
  private redoStack: HistoryEntry[] = [];
  private listeners = new Set<() => void>();
  private savedRev = 0;
  private snapshot: { doc: FigSmithDocV1; rev: number; preview: boolean } ;

  constructor(doc: FigSmithDocV1, private readonly resolveCredit: CreditResolver) {
    this._doc = validateDoc(doc);
    this.snapshot = { doc: this._doc, rev: 0, preview: false };
  }

  get doc(): FigSmithDocV1 {
    return this._doc;
  }
  /** What the canvas shows: transient preview if any, else committed doc. */
  get view(): FigSmithDocV1 {
    return this._preview ?? this._doc;
  }
  get rev(): number {
    return this._rev;
  }
  get dirty(): boolean {
    return this._rev !== this.savedRev;
  }
  get canUndo(): boolean {
    return this.undoStack.length > 0;
  }
  get canRedo(): boolean {
    return this.redoStack.length > 0;
  }
  get undoLabel(): string | null {
    return this.undoStack[this.undoStack.length - 1]?.label ?? null;
  }
  get redoLabel(): string | null {
    return this.redoStack[this.redoStack.length - 1]?.label ?? null;
  }

  subscribe = (fn: () => void): (() => void) => {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  };
  getSnapshot = () => this.snapshot;
  private emit() {
    this.snapshot = { doc: this.view, rev: this._rev, preview: this._preview !== null };
    this.listeners.forEach((l) => l());
  }

  /** Atomic commit. Validates the entire candidate before mutation; stale base revision rejects. */
  commit(edits: Edit[], label: string, baseRev: number = this._rev): CommitResult {
    if (baseRev !== this._rev) return { ok: false, error: "REVISION_CONFLICT", pointer: "", currentRev: this._rev };
    let next: FigSmithDocV1;
    try {
      next = validateDoc(applyEdits(this._doc, edits, this.resolveCredit));
    } catch (e) {
      const ve = e instanceof ValidationError ? e : null;
      return { ok: false, error: ve ? ve.message : String(e), pointer: ve?.pointer ?? "", currentRev: this._rev };
    }
    const changed = changedIds(this._doc, next);
    const motionChanged =
      this._doc.motion !== next.motion &&
      JSON.stringify(this._doc.motion ?? null) !== JSON.stringify(next.motion ?? null);
    const meta =
      this._doc.title !== next.title ||
      this._doc.journalPreset !== next.journalPreset ||
      this._doc.artboard !== next.artboard ||
      this._doc.layers !== next.layers ||
      this._doc.captionPanelRefs !== next.captionPanelRefs ||
      this._doc.theme !== next.theme ||
      motionChanged;
    this._preview = null;
    if (!changed.length && !meta) {
      this.emit();
      return { ok: true, changed: [], rev: this._rev }; // no-op leaves revision unchanged
    }
    this.undoStack.push({ doc: this._doc, label });
    if (this.undoStack.length > 200) this.undoStack.shift();
    this.redoStack = [];
    this._doc = next;
    this._rev++;
    this.emit();
    return { ok: true, changed, rev: this._rev };
  }

  /** Transient preview without commit (drag, hover theme preview). Null clears. */
  preview(edits: Edit[] | null): boolean {
    if (!edits) {
      if (this._preview) {
        this._preview = null;
        this.emit();
      }
      return true;
    }
    try {
      this._preview = applyEdits(this._doc, edits, this.resolveCredit);
      this.emit();
      return true;
    } catch {
      return false;
    }
  }

  undo(): boolean {
    const e = this.undoStack.pop();
    if (!e) return false;
    this.redoStack.push({ doc: this._doc, label: e.label });
    this._doc = e.doc;
    this._preview = null;
    this._rev++;
    this.emit();
    return true;
  }
  redo(): boolean {
    const e = this.redoStack.pop();
    if (!e) return false;
    this.undoStack.push({ doc: this._doc, label: e.label });
    this._doc = e.doc;
    this._preview = null;
    this._rev++;
    this.emit();
    return true;
  }

  /** Replace the document as ONE undoable step (e.g. 1-Click Journal Plate Generator or live Copilot stream). */
  commitReplace(doc: FigSmithDocV1, label: string, squashKey?: string): CommitResult {
    let next: FigSmithDocV1;
    try {
      next = validateDoc(doc);
    } catch (e) {
      const ve = e instanceof ValidationError ? e : null;
      return { ok: false, error: ve ? ve.message : String(e), pointer: ve?.pointer ?? "", currentRev: this._rev };
    }
    this._preview = null;
    const top = this.undoStack[this.undoStack.length - 1];
    if (squashKey && top && top.squashKey === squashKey) {
      top.label = label;
    } else {
      this.undoStack.push({ doc: this._doc, label, squashKey });
      if (this.undoStack.length > 200) this.undoStack.shift();
    }
    this.redoStack = [];
    this._doc = next;
    this._rev++;
    this.emit();
    return { ok: true, changed: Object.keys(next.nodes).sort(), rev: this._rev };
  }

  /** Replace the document (open/new). Revision restarts at 0, history clears. */
  replace(doc: FigSmithDocV1): void {
    this._doc = validateDoc(doc);
    this._rev = 0;
    this.savedRev = 0;
    this._preview = null;
    this.undoStack = [];
    this.redoStack = [];
    this.emit();
  }
  exportSnapshot(): DocStoreSnapshot {
    return {
      doc: this._doc,
      rev: this._rev,
      savedRev: this.savedRev,
      undoStack: [...this.undoStack],
      redoStack: [...this.redoStack],
    };
  }
  restoreSnapshot(snap: DocStoreSnapshot): void {
    this._doc = validateDoc(snap.doc);
    this._rev = snap.rev;
    this.savedRev = snap.savedRev;
    this._preview = null;
    this.undoStack = [...snap.undoStack];
    this.redoStack = [...snap.redoStack];
    this.emit();
  }
  markSaved(): void {
    this.savedRev = this._rev;
    this.emit();
  }

  node(id: Id): SceneNode | undefined {
    return this._doc.nodes[id];
  }
}
