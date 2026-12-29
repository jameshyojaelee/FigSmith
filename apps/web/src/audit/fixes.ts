// Safe Reviewer #2 fixes: preview the edits, apply once, re-audit (§8 Fix).
// Only listed, unlocked native edits. Never touches scientific pixels.
import { mm3, roundAway } from "../scene/canonical";
import { minScale, parentMap, worldMatrix } from "../scene/geometry";
import { JOURNAL_SPECS } from "../scene/registry";
import type { Edit, FigSmithDocV1, Finding, Report } from "../scene/types";
import { panelLetter, panelSequence } from "./reviewer";

export function editsForFix(doc: FigSmithDocV1, report: Report, f: Finding): Edit[] {
  if (!f.fix || report.documentId !== doc.documentId) return [];
  const spec = JOURNAL_SPECS[doc.journalPreset];
  const pm = parentMap(doc);
  const out: Edit[] = [];
  switch (f.fix.action) {
    case "font_floor":
      for (const id of f.nodeIds) {
        const n = doc.nodes[id];
        if (n?.type !== "text" || n.locked) continue;
        const s = minScale(worldMatrix(doc, id, pm)) || 1;
        out.push({ op: "put", node: { ...n, fontPt: roundAway((spec.minFontPt + 1) / s, 3) } });
      }
      break;
    case "stroke_floor":
      for (const id of f.nodeIds) {
        const n = doc.nodes[id];
        if (!n || n.locked) continue;
        if (n.type === "shape" || n.type === "vector_path") {
          const floor = roundAway(0.5 / (minScale(worldMatrix(doc, id, pm)) || 1), 3);
          const nextExtra = n.extraStrokes?.map((es) => (es.strokePt < floor ? { ...es, strokePt: floor } : es));
          out.push({
            op: "put",
            node: {
              ...n,
              strokePt: n.stroke && n.strokePt > 0 ? Math.max(floor, n.strokePt) : n.strokePt,
              ...(nextExtra ? { extraStrokes: nextExtra } : {}),
            },
          });
        }
        if (n.type === "connector") out.push({ op: "put", node: { ...n, strokePt: 0.5 } });
        if (n.type === "scale_bar") out.push({ op: "put", node: { ...n, strokePt: Math.max(0.5, n.strokePt) } });
      }
      break;
    case "resequence":
      return resequenceEdits(doc);
    case "isotropic":
      for (const id of f.nodeIds) {
        const n = doc.nodes[id];
        if (n?.type !== "linked_panel" || n.locked) continue;
        const px = doc.provenance[n.sourceId]?.history.at(-1)?.media.nativePx;
        if (px) out.push({ op: "put", node: { ...n, heightMm: mm3((n.widthMm * px[1]) / px[0]) } });
      }
      break;
  }
  return out;
}

/** Re-letter every editable panel badge in row-major order and reset labelPt to the preset. */
export function resequenceEdits(doc: FigSmithDocV1): Edit[] {
  const spec = JOURNAL_SPECS[doc.journalPreset];
  const pm = parentMap(doc);
  const out: Edit[] = [];
  panelSequence(doc, pm).forEach((g, i) => {
    if (g.locked || !g.panel) return;
    const s = minScale(worldMatrix(doc, g.id, pm)) || 1;
    const letter = panelLetter(i, spec.labelCase);
    const labelPt = roundAway(spec.labelPt / s, 3);
    if (g.panel.letter !== letter || g.panel.labelPt !== labelPt) out.push({ op: "put", node: { ...g, panel: { ...g.panel, letter, labelPt } } });
  });
  return out;
}
