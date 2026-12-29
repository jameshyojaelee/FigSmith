// Reviewer #2 · Live Preflight (docs/SCENE_SCHEMA_V1.md §8), TypeScript engine.
// Always emits all 15 checks in rule order. Anything this engine cannot compute
// in the browser (glyph coverage, Pixelogy integrity scan, encoded PDF/TIFF bytes)
// is reported `incomplete` with a reason — never displayed as passed.
import { PLATE_GRID } from "../bio/primitives";
import { contrastRatio, deltaE2000, hexToLab, hexToOklab, isGreen, isRed, oklabToHex, simulateHex } from "../color/color";
import { resolvePaint } from "../render/displayList";
import { connectorEnds, interArea, intersects, minScale, parentMap, paintOrder, union, worldBounds, worldMatrix, type ParentMap } from "../scene/geometry";
import { JOURNAL_SPECS } from "../scene/registry";
import type { Box, Check, CheckReason, FigSmithDocV1, Finding, Fix, GroupNode, Hex, Id, Metric, Point, RemediationHint, Report, Rule, SceneNode, Severity, Target } from "../scene/types";

export const RULES: Rule[] = ["FIG-001", "FIG-002", "FIG-003", "FIG-004", "FIG-005", "FIG-006", "FIG-007", "FIG-008", "FIG-009", "FIG-010", "FIG-011", "FIG-012", "FIG-013", "FIG-014", "FIG-015"];

export const RULE_TITLE: Record<Rule, string> = {
  "FIG-001": "Effective type size",
  "FIG-002": "Glyph coverage",
  "FIG-003": "Raster resolution",
  "FIG-004": "Color-vision safety",
  "FIG-005": "Label overlap & clipping",
  "FIG-006": "Journal page geometry",
  "FIG-007": "Panel letters & grid",
  "FIG-008": "Line weight & contrast",
  "FIG-009": "Microscopy scale bars",
  "FIG-010": "Licenses & credits",
  "FIG-011": "Linked media integrity",
  "FIG-012": "Upstream audit",
  "FIG-013": "Image integrity scan",
  "FIG-014": "Target format",
  "FIG-015": "Distortion, crossings & caption",
};

export type AuditContext = {
  /** True when media bytes for the digest are present and verified locally. */
  hasMedia: (sha256: string) => boolean;
  /** Encoded byte count of the last export for this target, if known. */
  encodedBytes?: number | null;
};

type Draft = { rule: Rule; severity: Severity; code: string; nodeIds: Id[]; metrics: Metric[]; fixAction: Fix["action"] | null };

const MICROSCOPY = new Set(["fluorescence", "brightfield", "histology", "em", "spatial_if"]);
const r6 = (v: number) => Math.round(v * 1e6) / 1e6;
const r3 = (v: number) => Math.round(v * 1e3) / 1e3;

export function runReviewer(doc: FigSmithDocV1, rev: number, target: Target, ctx: AuditContext): Report {
  const spec = JOURNAL_SPECS[doc.journalPreset];
  const pm = parentMap(doc);
  const order = paintOrder(doc);
  const drafts: Draft[] = [];
  const status = new Map<Rule, { s: Check["status"]; reason: CheckReason | null }>();
  const set = (rule: Rule, s: Check["status"], reason: CheckReason | null = null) => {
    const prev = status.get(rule);
    // incomplete dominates complete, complete dominates not_applicable
    const rank = { not_applicable: 0, complete: 1, incomplete: 2 } as const;
    if (!prev || rank[s] > rank[prev.s]) status.set(rule, { s, reason: s === "incomplete" ? reason : null });
  };
  const add = (d: Draft) => drafts.push(d);
  const nodes = order.map((id) => doc.nodes[id]).filter(Boolean) as SceneNode[];
  const of = <T extends SceneNode["type"]>(t: T) => nodes.filter((n): n is Extract<SceneNode, { type: T }> => n.type === t);
  const texts = of("text");
  const panels = of("linked_panel");
  const groups = of("group").filter((g) => g.panel);
  const effScale = (id: Id) => minScale(worldMatrix(doc, id, pm));
  const lastEvidence = (sourceId: Id) => {
    const h = doc.provenance[sourceId]?.history;
    return h ? h[h.length - 1] : undefined;
  };

  // FIG-001 effective type size
  if (!texts.length && !groups.length) set("FIG-001", "not_applicable");
  else {
    set("FIG-001", "complete");
    for (const t of texts) {
      const eff = t.fontPt * effScale(t.id);
      if (eff < spec.minFontPt) add({ rule: "FIG-001", severity: "error", code: "SMALL_TYPE", nodeIds: [t.id], metrics: [{ name: "effective_pt", value: r6(eff), unit: "pt", relation: "lt", limit: spec.minFontPt }], fixAction: t.locked ? null : "font_floor" });
      else if (eff < spec.minFontPt + 1) add({ rule: "FIG-001", severity: "warning", code: "NEAR_FLOOR", nodeIds: [t.id], metrics: [{ name: "effective_pt", value: r6(eff), unit: "pt", relation: "lt", limit: spec.minFontPt + 1 }], fixAction: t.locked ? null : "font_floor" });
    }
    if (panels.some((p) => lastEvidence(p.sourceId)?.media.mime === "image/svg+xml")) set("FIG-001", "incomplete", "missing_engine");
  }

  // FIG-002 glyph coverage needs the Rust shaper (harfrust + bundled fonts).
  if (!texts.length && !groups.length) set("FIG-002", "not_applicable");
  else set("FIG-002", "incomplete", "missing_engine");

  // FIG-003 raster resolution
  const rasters = panels.filter((p) => lastEvidence(p.sourceId)?.media.mime === "image/png");
  if (!rasters.length) set("FIG-003", "not_applicable");
  for (const p of rasters) {
    const ev = lastEvidence(p.sourceId)!;
    const px = ev.media.nativePx;
    if (!px) {
      set("FIG-003", "incomplete", "missing_source");
      continue;
    }
    set("FIG-003", "complete");
    const s = effScale(p.id);
    const wMm = p.widthMm * s, hMm = p.heightMm * s;
    const dpiX = (px[0] * 25.4) / wMm, dpiY = (px[1] * 25.4) / hMm;
    const dmin = Math.min(dpiX, dpiY);
    if (dmin < spec.minDpi) add({ rule: "FIG-003", severity: "error", code: "LOW_DPI", nodeIds: [p.id], metrics: [{ name: "dpi", value: r6(dmin), unit: "dpi", relation: "lt", limit: spec.minDpi }], fixAction: null });
    if (Math.abs(dpiX / dpiY - 1) > 0.02) add({ rule: "FIG-003", severity: "error", code: "STRETCH", nodeIds: [p.id], metrics: [{ name: "dpi_ratio", value: r6(dpiX / dpiY), unit: "ratio", relation: "ne", limit: 1 }], fixAction: p.locked ? null : "isotropic" });
    if (doc.journalPreset === "plos-pace" && Math.max(dpiX, dpiY) > 600) add({ rule: "FIG-003", severity: "error", code: "PLOS_HIGH", nodeIds: [p.id], metrics: [{ name: "dpi", value: r6(Math.max(dpiX, dpiY)), unit: "dpi", relation: "gt", limit: 600 }], fixAction: null });
    if (ev.modality === "plot" && dmin < 600) add({ rule: "FIG-003", severity: "warning", code: "LINE_DPI", nodeIds: [p.id], metrics: [{ name: "dpi", value: r6(dmin), unit: "dpi", relation: "lt", limit: 600 }], fixAction: null });
  }

  // FIG-004 color-vision safety: semantic categorical encoding scope + independent RED_GREEN checks
  {
    const sev: Severity = /^(nature|cell|nih)/.test(doc.journalPreset) ? "error" : "warning";
    const encodings = new Map<string, Map<Hex, Set<Id>>>();
    const recordEncoding = (groupKey: string, hex: Hex, nodeId: Id) => {
      let colors = encodings.get(groupKey);
      if (!colors) {
        colors = new Map();
        encodings.set(groupKey, colors);
      }
      let users = colors.get(hex);
      if (!users) {
        users = new Set();
        colors.set(hex, users);
      }
      users.add(nodeId);
    };

    const touchEntries: { id: Id; hasRed: boolean; hasGreen: boolean; box: Box }[] = [];
    const strokeRgReds = new Set<Id>();
    const strokeRgGreens = new Set<Id>();
    let anyColored = false;

    for (const n of nodes) {
      if (!n.visible) continue;
      const nodeFills: Hex[] = [];
      const isAchromaticStroke = (hex: Hex): boolean => {
        const na = parseInt(hex.slice(1), 16);
        const r = (na >> 16) & 255;
        const g = (na >> 8) & 255;
        const b = na & 255;
        return Math.max(r, g, b) - Math.min(r, g, b) <= 45;
      };
      switch (n.type) {
        case "shape": {
          const hasFill = n.kind !== "line" && n.kind !== "bracket" && Boolean(n.fill);
          if (hasFill && n.fill) {
            const h = resolvePaint(doc.theme, n.fill);
            recordEncoding("categorical", h, n.id);
            nodeFills.push(h);
          }
          if (n.strokePt > 0 && n.stroke) {
            const h = resolvePaint(doc.theme, n.stroke);
            if (isRed(h)) strokeRgReds.add(n.id);
            if (isGreen(h)) strokeRgGreens.add(n.id);
            if (!hasFill && !isAchromaticStroke(h)) recordEncoding(`stroke:shape:${n.kind}`, h, n.id);
            nodeFills.push(h);
          }
          break;
        }
        case "vector_path": {
          const hasFill = Boolean(n.fill);
          if (n.fill) {
            const h = resolvePaint(doc.theme, n.fill);
            recordEncoding("categorical", h, n.id);
            nodeFills.push(h);
          }
          if (n.strokePt > 0 && n.stroke) {
            const h = resolvePaint(doc.theme, n.stroke);
            if (isRed(h)) strokeRgReds.add(n.id);
            if (isGreen(h)) strokeRgGreens.add(n.id);
            if (!hasFill && !isAchromaticStroke(h)) recordEncoding("stroke:vector_path", h, n.id);
            nodeFills.push(h);
          }
          break;
        }
        case "connector":
          if (n.strokePt > 0 && n.stroke) {
            const h = resolvePaint(doc.theme, n.stroke);
            if (isRed(h)) strokeRgReds.add(n.id);
            if (isGreen(h)) strokeRgGreens.add(n.id);
            if (!isAchromaticStroke(h)) recordEncoding(`stroke:connector:${n.kind}`, h, n.id);
            nodeFills.push(h);
          }
          break;
        case "labware": {
          const h = resolvePaint(doc.theme, n.liquid);
          recordEncoding("categorical", h, n.id);
          nodeFills.push(h);
          break;
        }
        case "parametric_membrane": {
          // Structural membrane head belongs to its own single-color encoding; check touching RED_GREEN only.
          const h = resolvePaint(doc.theme, n.head);
          nodeFills.push(h);
          break;
        }
        case "parametric_dna": {
          // Compare the two B-DNA strands internally in their own structural encoding.
          const s0 = resolvePaint(doc.theme, n.strands[0]);
          const s1 = resolvePaint(doc.theme, n.strands[1]);
          recordEncoding(`dna:${n.id}`, s0, n.id);
          recordEncoding(`dna:${n.id}`, s1, n.id);
          nodeFills.push(s0, s1);
          break;
        }
        case "microplate": {
          const ramp = n.colorRamp;
          const rampMin = ramp?.min ?? 0;
          const rampMax = ramp?.max ?? 1;
          const hasValidContinuousRamp = n.colorEncoding === "continuous" && !!ramp && rampMin < rampMax;
          const resolvedWells: (Hex | null)[] = [];
          for (const w of n.wells) {
            const h = w.fill !== null ? resolvePaint(doc.theme, w.fill) : w.status === "ok" ? doc.theme.slots[0] : null;
            resolvedWells.push(h);
            if (!h) continue;
            nodeFills.push(h);
            if (hasValidContinuousRamp && w.status === "ok" && w.value !== null) {
              const t = Math.max(0, Math.min(1, (w.value - rampMin) / (rampMax - rampMin)));
              const expected = oklabLerpHex(ramp!.low, ramp!.high, t);
              if (withinRgbTolerance(h, expected, 1)) continue; // verified continuous ramp well
            }
            // Categorical well, discrete status class with explicit fill, or non-ramp fill on continuous plate
            recordEncoding("categorical", h, n.id);
          }
          // Independent RED_GREEN check on 4-connected adjacent wells inside the plate
          const [rows, cols] = PLATE_GRID[n.format];
          if (resolvedWells.length === rows * cols) {
            let plateRg = false;
            for (let r = 0; r < rows && !plateRg; r++) {
              for (let c = 0; c < cols && !plateRg; c++) {
                const a = resolvedWells[r * cols + c];
                if (!a) continue;
                const right = c + 1 < cols ? resolvedWells[r * cols + c + 1] : null;
                const down = r + 1 < rows ? resolvedWells[(r + 1) * cols + c] : null;
                for (const b of [right, down]) {
                  if (b && ((isRed(a) && isGreen(b)) || (isGreen(a) && isRed(b)))) {
                    add({ rule: "FIG-004", severity: sev, code: "RED_GREEN", nodeIds: [n.id], metrics: [], fixAction: null });
                    plateRg = true;
                    break;
                  }
                }
              }
            }
          }
          break;
        }
        case "data_plot": {
          for (const s of n.series) {
            if (!s.color || !/^#[0-9A-Fa-f]{6}$/.test(s.color)) continue;
            const h = s.color.toUpperCase() as Hex;
            recordEncoding(`data_plot:${n.id}`, h, n.id);
            recordEncoding("categorical", h, n.id);
            nodeFills.push(h);
          }
          break;
        }
        default:
          break;
      }

      if (nodeFills.length > 0) {
        anyColored = true;
        const box = worldBounds(doc, n.id, pm);
        if (box) {
          touchEntries.push({
            id: n.id,
            hasRed: nodeFills.some(isRed),
            hasGreen: nodeFills.some(isGreen),
            box,
          });
        }
      }
    }

    if (!anyColored) {
      set("FIG-004", "not_applicable");
    } else {
      set("FIG-004", "complete");
      // Compare distinct classes within each shared encoding (including across panels sharing a legend)
      for (const colorsMap of encodings.values()) {
        const colors = [...colorsMap.keys()].sort();
        for (let i = 0; i < colors.length; i++) {
          for (let j = i + 1; j < colors.length; j++) {
            const a = colors[i], b = colors[j];
            const ids = [...new Set([...colorsMap.get(a)!, ...colorsMap.get(b)!])].sort();
            if ((isRed(a) && isGreen(b)) || (isGreen(a) && isRed(b))) {
              add({ rule: "FIG-004", severity: sev, code: "RED_GREEN", nodeIds: ids, metrics: [], fixAction: null });
            }
            const worst = Math.min(
              deltaE2000(hexToLab(simulateHex("protanopia", a)), hexToLab(simulateHex("protanopia", b))),
              deltaE2000(hexToLab(simulateHex("deuteranopia", a)), hexToLab(simulateHex("deuteranopia", b))),
            );
            if (worst < 12) {
              add({ rule: "FIG-004", severity: sev, code: "COLOR_PAIR", nodeIds: ids, metrics: [{ name: "cvd_delta_e", value: r6(worst), unit: "deltaE", relation: "lt", limit: 12 }], fixAction: null });
            }
            if (doc.journalPreset === "nih-r01") {
              const g = deltaE2000(hexToLab(simulateHex("grayscale", a)), hexToLab(simulateHex("grayscale", b)));
              if (g < 8) {
                add({ rule: "FIG-004", severity: sev, code: "COLOR_PAIR", nodeIds: ids, metrics: [{ name: "gray_delta_e", value: r6(g), unit: "deltaE", relation: "lt", limit: 8 }], fixAction: null });
              }
            }
          }
        }
      }
      // Independent RED_GREEN check on touching/overlapping fills across all visible colored nodes
      const grow = (x: Box): Box => ({ x: x.x - 0.5, y: x.y - 0.5, w: x.w + 1, h: x.h + 1 });
      for (let i = 0; i < touchEntries.length; i++) {
        for (let j = i + 1; j < touchEntries.length; j++) {
          const a = touchEntries[i], b = touchEntries[j];
          if (!((a.hasRed && b.hasGreen) || (a.hasGreen && b.hasRed))) continue;
          if (!intersects(grow(a.box), grow(b.box))) continue;
          add({ rule: "FIG-004", severity: sev, code: "RED_GREEN", nodeIds: [a.id, b.id].sort(), metrics: [], fixAction: null });
        }
      }
      if (strokeRgReds.size > 0 && strokeRgGreens.size > 0) {
        const ids = [...new Set([...strokeRgReds, ...strokeRgGreens])].sort();
        add({ rule: "FIG-004", severity: sev, code: "RED_GREEN", nodeIds: ids, metrics: [], fixAction: null });
      }
    }
  }

  // FIG-005 label overlap / clipping
  if (texts.length === 0) set("FIG-005", "not_applicable");
  else {
    set("FIG-005", "complete");
    const boxes = texts.filter((t) => t.visible).map((t) => ({ t, b: worldBounds(doc, t.id, pm)! })).filter((x) => x.b);
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        const A = boxes[i].b, B = boxes[j].b;
        const inter = interArea(A, B);
        const iou = inter / (A.w * A.h + B.w * B.h - inter || 1);
        if (inter > 0.25 || iou > 0.02) add({ rule: "FIG-005", severity: "error", code: "OVERLAP", nodeIds: [boxes[i].t.id, boxes[j].t.id].sort(), metrics: [{ name: "overlap_area", value: r6(inter), unit: "mm2", relation: "gt", limit: 0.25 }], fixAction: null });
      }
      const frame = panelFrameOf(doc, boxes[i].t.id, pm);
      if (frame) {
        const b = boxes[i].b;
        const over = Math.max(frame.x - b.x, frame.y - b.y, b.x + b.w - (frame.x + frame.w), b.y + b.h - (frame.y + frame.h));
        if (over > 0.2) add({ rule: "FIG-005", severity: "error", code: "CLIP", nodeIds: [boxes[i].t.id], metrics: [{ name: "overflow", value: r6(over), unit: "mm", relation: "gt", limit: 0.2 }], fixAction: null });
      }
    }
  }

  // FIG-006 page geometry
  set("FIG-006", "complete");
  const ab = doc.artboard;
  if (doc.journalPreset === "plos-pace") {
    // PLOS-PACE permits any figure width in [66.8, 190.5] mm (matching Rust auditor.rs)
    if (ab.widthMm < 66.8 - 0.5 || ab.widthMm > 190.5 + 0.5) {
      add({ rule: "FIG-006", severity: "error", code: "WIDTH", nodeIds: [], metrics: [{ name: "width", value: ab.widthMm, unit: "mm", relation: "ne", limit: spec.widthMm }], fixAction: null });
    }
  } else if (Math.abs(ab.widthMm - spec.widthMm) > 0.5) {
    add({ rule: "FIG-006", severity: "error", code: "WIDTH", nodeIds: [], metrics: [{ name: "width", value: ab.widthMm, unit: "mm", relation: "ne", limit: spec.widthMm }], fixAction: null });
  }
  const fixedH = spec.targetPx !== null || doc.journalPreset === "poster-48x36";
  if (ab.heightMm > spec.maxHeightMm + 1e-9 || (fixedH && Math.abs(ab.heightMm - spec.maxHeightMm) > 0.5)) add({ rule: "FIG-006", severity: "error", code: "HEIGHT", nodeIds: [], metrics: [{ name: "height", value: ab.heightMm, unit: "mm", relation: fixedH ? "ne" : "gt", limit: spec.maxHeightMm }], fixAction: null });
  else if (ab.heightMm > spec.safeHeightMm + 1e-9) add({ rule: "FIG-006", severity: "warning", code: "CAPTION_SPACE", nodeIds: [], metrics: [{ name: "height", value: ab.heightMm, unit: "mm", relation: "gt", limit: spec.safeHeightMm }], fixAction: null });
  for (const n of nodes) {
    if (!n.visible) continue;
    const parent = pm.get(n.id)?.parent;
    if (parent && doc.nodes[parent]?.type === "group" && (doc.nodes[parent] as GroupNode).panel) continue; // clipped by frame
    const b = worldBounds(doc, n.id, pm);
    if (!b) continue;
    const e = ab.bleedMm + 0.01;
    if (b.x < -e || b.y < -e || b.x + b.w > ab.widthMm + e || b.y + b.h > ab.heightMm + e) {
      const over = Math.max(-b.x, -b.y, b.x + b.w - ab.widthMm, b.y + b.h - ab.heightMm) - ab.bleedMm;
      add({ rule: "FIG-006", severity: "error", code: "OUTSIDE", nodeIds: [n.id], metrics: [{ name: "overflow", value: r6(over), unit: "mm", relation: "gt", limit: 0 }], fixAction: null });
    }
  }

  // FIG-007 panel letters & grid
  if (!groups.length) set("FIG-007", "not_applicable");
  else {
    set("FIG-007", "complete");
    const seq = panelSequence(doc, pm);
    seq.forEach((g, i) => {
      const expected = panelLetter(i, spec.labelCase);
      if (g.panel!.letter !== expected) add({ rule: "FIG-007", severity: "error", code: "LETTER", nodeIds: [g.id], metrics: [{ name: "position", value: i + 1, unit: "count", relation: "observed", limit: null }], fixAction: "resequence" });
      const eff = g.panel!.labelPt * effScale(g.id);
      if (Math.abs(eff - spec.labelPt) > 0.05) add({ rule: "FIG-007", severity: "warning", code: "LABEL_SIZE", nodeIds: [g.id], metrics: [{ name: "label_pt", value: r6(eff), unit: "pt", relation: "ne", limit: spec.labelPt }], fixAction: "resequence" });
    });
    const frames = seq.map((g) => ({ g, b: worldBounds(doc, g.id, pm)! }));
    for (let i = 0; i < frames.length; i++) {
      for (let j = i + 1; j < frames.length; j++) {
        const A = frames[i].b, B = frames[j].b;
        const overlapX = Math.min(A.x + A.w, B.x + B.w) - Math.max(A.x, B.x) > 0;
        const overlapY = Math.min(A.y + A.h, B.y + B.h) - Math.max(A.y, B.y) > 0;
        const dy = Math.abs(A.y - B.y), dx = Math.abs(A.x - B.x);
        if (overlapY && dy > 0.25 && dy < 3.5) add({ rule: "FIG-007", severity: "warning", code: "GRID", nodeIds: [frames[i].g.id, frames[j].g.id].sort(), metrics: [{ name: "row_offset", value: r6(dy), unit: "mm", relation: "observed", limit: null }], fixAction: null });
        if (overlapX && dx > 0.25 && dx < 3.5) add({ rule: "FIG-007", severity: "warning", code: "GRID", nodeIds: [frames[i].g.id, frames[j].g.id].sort(), metrics: [{ name: "column_offset", value: r6(dx), unit: "mm", relation: "observed", limit: null }], fixAction: null });
      }
    }
  }

  // FIG-008 line weight & text contrast (includes Shape, VectorPath, Connector, ScaleBar & extraStrokes)
  const stroked = nodes.filter(
    (n) =>
      ((n.type === "shape" || n.type === "vector_path") &&
        ((n.stroke && n.strokePt > 0) || Boolean(n.extraStrokes?.some((es) => es.strokePt > 0)))) ||
      n.type === "connector" ||
      n.type === "scale_bar",
  );
  if (!stroked.length && !texts.length) set("FIG-008", "not_applicable");
  else {
    set("FIG-008", "complete");
    for (const n of stroked) {
      const scaleFactor = n.type === "connector" ? 1 : n.type === "scale_bar" ? effScale(n.panelId) : effScale(n.id);
      const strokeCandidates: number[] = [];
      if (n.type === "shape" || n.type === "vector_path") {
        if (n.stroke && n.strokePt > 0) strokeCandidates.push(n.strokePt * scaleFactor);
        if (n.extraStrokes) {
          for (const es of n.extraStrokes) {
            if (es.strokePt > 0) strokeCandidates.push(es.strokePt * scaleFactor);
          }
        }
      } else {
        strokeCandidates.push((n as { strokePt: number }).strokePt * scaleFactor);
      }
      if (strokeCandidates.length === 0) continue;
      const pt = Math.min(...strokeCandidates);
      const fixable =
        !n.locked &&
        (n.type === "shape" || n.type === "vector_path" || n.type === "connector" || n.type === "scale_bar");
      if (pt < 0.25) add({ rule: "FIG-008", severity: "error", code: "HAIRLINE", nodeIds: [n.id], metrics: [{ name: "stroke_pt", value: r6(pt), unit: "pt", relation: "lt", limit: 0.25 }], fixAction: fixable ? "stroke_floor" : null });
      else if (pt < 0.5) add({ rule: "FIG-008", severity: "warning", code: "THIN", nodeIds: [n.id], metrics: [{ name: "stroke_pt", value: r6(pt), unit: "pt", relation: "lt", limit: 0.5 }], fixAction: fixable ? "stroke_floor" : null });
    }
    for (const t of texts) {
      if (!t.visible) continue;
      const tb = worldBounds(doc, t.id, pm);
      const bg = tb ? backgroundBehind(doc, t.id, tb, pm, order) : doc.artboard.backgroundHex;
      let worst = Infinity;
      for (const r of t.runs) worst = Math.min(worst, contrastRatio(resolvePaint(doc.theme, r.ink), bg));
      if (worst < 3) add({ rule: "FIG-008", severity: "error", code: "CONTRAST", nodeIds: [t.id], metrics: [{ name: "contrast", value: r6(worst), unit: "ratio", relation: "lt", limit: 3 }], fixAction: null });
      else if (worst < 4.5) add({ rule: "FIG-008", severity: "warning", code: "LOW_CONTRAST", nodeIds: [t.id], metrics: [{ name: "contrast", value: r6(worst), unit: "ratio", relation: "lt", limit: 4.5 }], fixAction: null });
    }
  }

  // FIG-009 scale bars on microscopy
  const micro = panels.filter((p) => MICROSCOPY.has(lastEvidence(p.sourceId)?.modality ?? ""));
  const bars = of("scale_bar");
  if (!micro.length && !bars.length) set("FIG-009", "not_applicable");
  else {
    set("FIG-009", "complete");
    for (const p of micro) {
      const ev = lastEvidence(p.sourceId)!;
      const hasBar = bars.some((b) => b.panelId === p.id) || ev.media.embeddedBarVerified;
      if (!hasBar) add({ rule: "FIG-009", severity: "error", code: "NO_BAR", nodeIds: [p.id], metrics: [], fixAction: null });
    }
    for (const b of bars) {
      const p = doc.nodes[b.panelId];
      const ev = p?.type === "linked_panel" ? lastEvidence(p.sourceId) : undefined;
      if (!ev?.media.umPerPx || !ev.media.nativePx) add({ rule: "FIG-009", severity: "error", code: "BAD_BAR", nodeIds: [b.id], metrics: [], fixAction: null });
    }
  }

  // FIG-010 licenses & credits (hidden placements & symbol nodes included)
  const allNodes: SceneNode[] = [
    ...Object.values(doc.nodes),
    ...Object.values(doc.symbols ?? {}).flatMap((sym) => Object.values(sym.nodes)),
  ];
  if (!allNodes.some((n) => n.creditIds.length)) set("FIG-010", "not_applicable");
  else {
    set("FIG-010", "complete");
    const ZERO = new Set(["CC0-1.0", "PDM-1.0", "US-Gov-PD"]);
    for (const n of allNodes) {
      for (const cid of n.creditIds) {
        const c = doc.attribution[cid];
        if (!c) {
          add({ rule: "FIG-010", severity: "error", code: "CREDIT", nodeIds: [n.id], metrics: [], fixAction: null });
          continue;
        }
        if (c.zero_attribution_eligible && !ZERO.has(c.spdx)) add({ rule: "FIG-010", severity: "error", code: "CREDIT", nodeIds: [n.id], metrics: [], fixAction: null });
        if (c.spdx.startsWith("CC-BY") && !/creativecommons\.org\/licenses\/by\//.test(c.notice)) add({ rule: "FIG-010", severity: "error", code: "CREDIT", nodeIds: [n.id], metrics: [], fixAction: null });
        if (!c.modifications_history.length) add({ rule: "FIG-010", severity: "error", code: "CREDIT", nodeIds: [n.id], metrics: [], fixAction: null });
      }
    }
    if (Object.keys(doc.attribution).length) add({ rule: "FIG-010", severity: "info", code: "CREDITS_PRESENT", nodeIds: [], metrics: [{ name: "credits", value: Object.keys(doc.attribution).length, unit: "count", relation: "observed", limit: null }], fixAction: null });
  }

  // FIG-011 linked media integrity; FIG-012 upstream audit
  const bound = [...panels.map((p) => ({ id: p.id, src: p.sourceId })), ...of("microplate").filter((m) => m.sourceId).map((m) => ({ id: m.id, src: m.sourceId! }))];
  if (!bound.length) {
    set("FIG-011", "not_applicable");
    set("FIG-012", "not_applicable");
  }
  for (const b of bound) {
    const ev = lastEvidence(b.src);
    if (!ev) continue;
    if (ev.media.mime !== "application/json" && !ctx.hasMedia(ev.media.sha256)) {
      set("FIG-011", "complete");
      add({ rule: "FIG-011", severity: "error", code: "MISSING_MEDIA", nodeIds: [b.id], metrics: [], fixAction: null });
    } else {
      // The browser has no granted workspace to re-hash the source file.
      set("FIG-011", "incomplete", "missing_source");
    }
    if (ev.audit === null) set("FIG-012", "incomplete", "unsupported");
    else {
      set("FIG-012", "complete");
      for (const a of ev.audit) add({ rule: "FIG-012", severity: a.severity, code: a.severity === "error" ? "UPSTREAM_ERROR" : "UPSTREAM_WARNING", nodeIds: [b.id], metrics: [], fixAction: null });
    }
  }

  // FIG-013 integrity scan needs Pixelogy's local scanner.
  if (!rasters.length) set("FIG-013", "not_applicable");
  else {
    set("FIG-013", "incomplete", "missing_engine");
    const byHash = new Map<string, Id[]>();
    for (const p of rasters) {
      const h = lastEvidence(p.sourceId)!.media.sha256;
      byHash.set(h, [...(byHash.get(h) ?? []), p.id]);
    }
    for (const ids of byHash.values()) if (ids.length > 1) add({ rule: "FIG-013", severity: "error", code: "DUPLICATE", nodeIds: ids.sort(), metrics: [{ name: "identical_assets", value: ids.length, unit: "count", relation: "observed", limit: null }], fixAction: null });
  }

  // FIG-014 target format
  {
    const bad = (code: string) => add({ rule: "FIG-014", severity: "error", code, nodeIds: [], metrics: [], fixAction: null });
    set("FIG-014", "complete");
    if (target.format === "svg" || target.format === "pdf") {
      if (target.dpi !== null) bad("FORMAT");
    } else {
      const dpi = target.dpi ?? 0;
      if (dpi < spec.minDpi || (spec.maxDpi !== null && dpi > spec.maxDpi)) bad("FORMAT");
      if (spec.targetPx && dpi !== 300) bad("FORMAT");
    }
    if (target.format === "pdf" || target.format === "tiff") set("FIG-014", "incomplete", "missing_engine");
    if (spec.maxBytes !== null) {
      if (ctx.encodedBytes == null) set("FIG-014", "incomplete", "pending");
      else if (ctx.encodedBytes > spec.maxBytes) add({ rule: "FIG-014", severity: "error", code: "SIZE", nodeIds: [], metrics: [{ name: "bytes", value: ctx.encodedBytes, unit: "bytes", relation: "gt", limit: spec.maxBytes }], fixAction: null });
    }
  }

  // FIG-015 distortion, crossings, caption
  {
    set("FIG-015", "complete");
    for (const p of panels) {
      const px = lastEvidence(p.sourceId)?.media.nativePx;
      if (!px) continue;
      const r = p.widthMm / p.heightMm / (px[0] / px[1]);
      if (Math.abs(r - 1) > 0.03) add({ rule: "FIG-015", severity: "warning", code: "DISTORTION", nodeIds: [p.id], metrics: [{ name: "aspect_ratio", value: r6(r), unit: "ratio", relation: "ne", limit: 1 }], fixAction: null });
    }
    const conns = of("connector");
    const segs = conns.map((c) => ({ c, b: worldBounds(doc, c.id, pm) }));
    let crossings = 0;
    const crossIds = new Set<Id>();
    for (let i = 0; i < segs.length; i++) {
      for (let j = i + 1; j < segs.length; j++) {
        const A = segs[i], B = segs[j];
        const shared = [A.c.from.nodeId, A.c.to.nodeId].some((x) => x === B.c.from.nodeId || x === B.c.to.nodeId);
        if (shared || !A.b || !B.b) continue;
        if (segmentsCross(doc, A.c, B.c, pm)) {
          crossings++;
          crossIds.add(A.c.id).add(B.c.id);
        }
      }
    }
    if (crossings > 4) add({ rule: "FIG-015", severity: "warning", code: "CROSSINGS", nodeIds: [...crossIds].sort(), metrics: [{ name: "crossings", value: crossings, unit: "count", relation: "gt", limit: 4 }], fixAction: null });
    if (doc.captionPanelRefs) {
      const visibleGroups = groups.filter((g) => g.visible);
      const letterCounts = new Map<string, Id[]>();
      for (const g of visibleGroups) {
        const l = g.panel!.letter;
        letterCounts.set(l, [...(letterCounts.get(l) ?? []), g.id]);
      }
      const refs = new Set(doc.captionPanelRefs);
      const missingIds: Id[] = [];
      let dupExtra = 0;
      for (const [l, ids] of letterCounts.entries()) {
        if (!refs.has(l)) missingIds.push(...ids);
        if (ids.length > 1) dupExtra += ids.length - 1;
      }
      const dangling = [...refs].filter((l) => !letterCounts.has(l)).length;
      const diff = missingIds.length + dangling + dupExtra;
      if (diff) add({ rule: "FIG-015", severity: "warning", code: "CAPTION", nodeIds: missingIds, metrics: [{ name: "mismatched_refs", value: diff, unit: "count", relation: "observed", limit: null }], fixAction: null });
    }
  }

  return finalize(doc, rev, target, drafts, status, pm);
}

function finalize(doc: FigSmithDocV1, rev: number, target: Target, drafts: Draft[], status: Map<Rule, { s: Check["status"]; reason: CheckReason | null }>, pm: ParentMap): Report {
  // One finding per rule/code/unique sorted node set; keep worst metric per name.
  const merged = new Map<string, Draft>();
  for (const d of drafts) {
    const ids = [...new Set(d.nodeIds)].sort();
    const key = `${d.rule}|${d.code}|${ids.join(",")}`;
    const prev = merged.get(key);
    if (!prev) {
      merged.set(key, { ...d, nodeIds: ids });
      continue;
    }
    for (const m of d.metrics) {
      const i = prev.metrics.findIndex((x) => x.name === m.name);
      if (i < 0) prev.metrics.push(m);
      else if ((m.relation === "lt" && m.value < prev.metrics[i].value) || (m.relation === "gt" && m.value > prev.metrics[i].value)) prev.metrics[i] = m;
    }
  }
  const cmpIds = (a: Id[], b: Id[]) => {
    for (let i = 0; i < Math.min(a.length, b.length); i++) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
    return a.length - b.length;
  };
  const all = [...merged.values()].sort((a, b) => (a.rule !== b.rule ? (a.rule < b.rule ? -1 : 1) : a.code !== b.code ? (a.code < b.code ? -1 : 1) : cmpIds(a.nodeIds, b.nodeIds)));
  const toFinding = (d: Draft): Finding => {
    let box: Box | null = null;
    for (const id of d.nodeIds) {
      const b = worldBounds(doc, id, pm);
      if (b) box = box ? union(box, b) : b;
    }
    return { rule: d.rule, severity: d.severity, code: d.code, nodeIds: d.nodeIds, boundsMm: box && { x: r3(box.x), y: r3(box.y), w: r3(box.w), h: r3(box.h) }, metrics: [...d.metrics].sort((a, b) => (a.name < b.name ? -1 : 1)), fix: null };
  };
  const errors = all.filter((d) => d.severity === "error").map(toFinding);
  const warnings = all.filter((d) => d.severity === "warning").map(toFinding);
  const info = all.filter((d) => d.severity === "info").map(toFinding);
  let ordinal = 0;
  const allFindings = [...errors, ...warnings, ...info];
  const draftByFinding = new Map(allFindings.map((f) => [f, all.find((d) => d.rule === f.rule && d.code === f.code && cmpIds(d.nodeIds, f.nodeIds) === 0)!]));
  for (const f of allFindings) {
    ordinal++;
    const action = draftByFinding.get(f)?.fixAction ?? null;
    if (action) f.fix = { id: `fix-${f.rule.slice(4)}-${ordinal}`, action };
    f.remediation = buildRemediationHint(doc, target, f);
  }
  const checks: Check[] = RULES.map((rule) => {
    const s = status.get(rule) ?? { s: "not_applicable" as const, reason: null };
    return { rule, status: s.s, reason: s.s === "incomplete" ? s.reason ?? "pending" : null };
  });
  const anyIncomplete = checks.some((c) => c.status === "incomplete");
  const st: Report["status"] = errors.length ? "blocked" : anyIncomplete ? "incomplete" : warnings.length ? "review" : "pass";
  const score = anyIncomplete ? null : Math.max(0, 100 - 10 * errors.length - 2 * warnings.length);
  return { v: 1, documentId: doc.documentId, rev, preset: doc.journalPreset, target, checks, errors, warnings, info, score, status: st };
}

export function panelLetter(i: number, letterCase: "lower" | "upper"): string {
  let s = "";
  let n = i;
  do {
    s = String.fromCharCode(97 + (n % 26)) + s;
    n = Math.floor(n / 26) - 1;
  } while (n >= 0);
  return letterCase === "upper" ? s.toUpperCase() : s;
}

/** Panel groups in row-major order by world top (0.25 mm row tolerance matching FIG-007 GRID), left, ID. */
export function panelSequence(doc: FigSmithDocV1, pm: ParentMap = parentMap(doc)): GroupNode[] {
  const gs = Object.values(doc.nodes).filter((n): n is GroupNode => n.type === "group" && n.panel !== null && n.visible);
  const withB = gs.map((g) => ({ g, b: worldBounds(doc, g.id, pm)! })).filter((x) => Boolean(x.b));
  withB.sort((a, b) => (a.b.y !== b.b.y ? a.b.y - b.b.y : a.b.x !== b.b.x ? a.b.x - b.b.x : a.g.id < b.g.id ? -1 : 1));
  const rows: { anchorY: number; items: typeof withB }[] = [];
  for (const item of withB) {
    const last = rows[rows.length - 1];
    if (last && Math.abs(item.b.y - last.anchorY) <= 0.25 + 1e-9) {
      last.items.push(item);
    } else {
      rows.push({ anchorY: item.b.y, items: [item] });
    }
  }
  const out: GroupNode[] = [];
  for (const row of rows) {
    row.items.sort((a, b) => (Math.abs(a.b.x - b.b.x) > 1e-9 ? a.b.x - b.b.x : a.b.y !== b.b.y ? a.b.y - b.b.y : a.g.id < b.g.id ? -1 : 1));
    for (const item of row.items) out.push(item.g);
  }
  return out;
}

export function buildRemediationHint(doc: FigSmithDocV1, target: Target, f: Finding): RemediationHint {
  const spec = JOURNAL_SPECS[doc.journalPreset];
  const autoFixable = Boolean(f.fix);
  switch (f.rule) {
    case "FIG-001":
      return {
        autoFixable,
        tool: autoFixable ? "apply_audit_fixes" : "update_node",
        parameter: "fontPt",
        suggestedValue: spec.minFontPt + 1,
        hint: autoFixable
          ? `Apply auto-fix ${f.fix!.id} to raise fontPt to >= ${spec.minFontPt + 1} pt.`
          : `Set fontPt >= ${spec.minFontPt + 1} pt (accounting for group scale) to clear the ${spec.minFontPt} pt preset floor.`,
      };
    case "FIG-002":
      return {
        autoFixable: false,
        tool: "update_node",
        parameter: "fontFamily",
        suggestedValue: "Arimo",
        hint: "Use bundled portable fonts (Arimo or STIX Two Math) for full glyph coverage.",
      };
    case "FIG-003":
      return f.code === "STRETCH"
        ? {
            autoFixable,
            tool: autoFixable ? "apply_audit_fixes" : "update_node",
            parameter: "heightMm",
            suggestedValue: f.fix?.id ?? null,
            hint: "Restore isotropic native aspect ratio (<= 2% X/Y DPI difference) on the raster panel.",
          }
        : {
            autoFixable: false,
            tool: "link_biosuite_panel",
            parameter: "dpi",
            suggestedValue: f.code === "LINE_DPI" ? 600 : spec.minDpi,
            hint: `Re-export raster source at >= ${f.code === "LINE_DPI" ? 600 : spec.minDpi} DPI or reduce physical panel dimensions.`,
          };
    case "FIG-004":
      return {
        autoFixable: false,
        tool: "apply_theme",
        parameter: "paletteId",
        suggestedValue: "okabe-ito",
        hint: "Apply Okabe-Ito CVD-safe palette (paletteId=\"okabe-ito\") or separate red/green categorical fills and strokes.",
      };
    case "FIG-005":
      return {
        autoFixable: false,
        tool: "update_node",
        parameter: "originMm",
        suggestedValue: null,
        hint: "Reposition overlapping or clipped text labels so glyph clearance is >= 0.2 mm.",
      };
    case "FIG-006":
      return {
        autoFixable: false,
        tool: f.code === "OUTSIDE" ? "update_node" : "create_journal_plate",
        parameter: f.code === "WIDTH" ? "widthMm" : f.code === "OUTSIDE" ? "originMm" : "heightMm",
        suggestedValue: f.code === "WIDTH" ? spec.widthMm : f.code === "CAPTION_SPACE" ? spec.safeHeightMm : spec.maxHeightMm,
        hint: `Adjust artboard or node bounds to fit ${doc.journalPreset} (${spec.widthMm} x <= ${spec.maxHeightMm} mm).`,
      };
    case "FIG-007":
      return {
        autoFixable,
        tool: autoFixable ? "apply_audit_fixes" : "align_distribute",
        parameter: f.code === "GRID" ? "action" : "panel.letter",
        suggestedValue: f.fix?.id ?? "align_top",
        hint: autoFixable
          ? `Apply auto-fix ${f.fix!.id} to resequence row-major panel badges at ${spec.labelPt} pt.`
          : "Align panel frames within <= 0.25 mm row/column tolerance.",
      };
    case "FIG-008":
      return f.code.includes("CONTRAST")
        ? {
            autoFixable: false,
            tool: "update_node",
            parameter: "haloHex",
            suggestedValue: doc.artboard.backgroundHex,
            hint: `Increase text-to-background contrast (>= 4.5:1) or add haloHex="${doc.artboard.backgroundHex}".`,
          }
        : {
            autoFixable,
            tool: autoFixable ? "apply_audit_fixes" : "update_node",
            parameter: "strokePt",
            suggestedValue: 0.5,
            hint: "Raise stroke weight to >= 0.5 pt effective print width.",
          };
    case "FIG-009":
      return {
        autoFixable: false,
        tool: "add_scale_bar",
        parameter: "lengthUm",
        suggestedValue: null,
        hint: "Attach a calibrated microscopy scale bar (positive finite umPerPx + nativePx) that fits within the panel.",
      };
    case "FIG-010":
      return {
        autoFixable: false,
        tool: "generate_attribution_credit",
        parameter: "attribution",
        suggestedValue: null,
        hint: "Include the generated SPDX attribution ledger lines in the manuscript figure legend.",
      };
    case "FIG-011":
      return {
        autoFixable: false,
        tool: "refresh_linked_panels",
        parameter: "nodeIds",
        suggestedValue: f.nodeIds,
        hint: "Refresh linked panels to re-verify SHA-256 media integrity and upstream source provenance.",
      };
    case "FIG-012":
      return {
        autoFixable: false,
        tool: "refresh_linked_panels",
        parameter: "nodeIds",
        suggestedValue: f.nodeIds,
        hint: "Resolve upstream scientific QC findings in the source studio and refresh the linked panel.",
      };
    case "FIG-013":
      return {
        autoFixable: false,
        tool: "update_node",
        parameter: "zoomSource",
        suggestedValue: f.nodeIds,
        hint: "Replace duplicate raster media or declare zoomSource + strict cropRect for intentional zoom insets.",
      };
    case "FIG-014":
      return {
        autoFixable: false,
        tool: "export_figure",
        parameter: "target",
        suggestedValue: doc.journalPreset === "plos-pace" ? { format: "tiff", dpi: 300 } : target,
        hint: `Select a ${doc.journalPreset}-compliant target format and DPI within the venue file-size cap.`,
      };
    case "FIG-015":
      return {
        autoFixable: false,
        tool: f.code === "CROSSINGS" ? "connect_nodes" : "update_node",
        parameter: f.code === "DISTORTION" ? "heightMm" : f.code === "CAPTION" ? "captionPanelRefs" : "route",
        suggestedValue: f.code === "CROSSINGS" ? "orthogonal" : null,
        hint:
          f.code === "DISTORTION"
            ? "Restore native aspect ratio (<= 3% distortion) on the plot panel."
            : f.code === "CAPTION"
              ? "Synchronize captionPanelRefs 1:1 with visible unique panel letters."
              : "Reroute connectors orthogonally or reorder nodes to keep crossings <= 4.",
      };
  }
}

function panelFrameOf(doc: FigSmithDocV1, id: Id, pm: ParentMap): Box | null {
  let cur = pm.get(id)?.parent ?? null;
  while (cur) {
    const n = doc.nodes[cur];
    if (n?.type === "group" && n.panel) return worldBounds(doc, cur, pm);
    cur = pm.get(cur)?.parent ?? null;
  }
  return null;
}

function oklabLerpHex(low: Hex, high: Hex, t: number): Hex {
  const c = Math.max(0, Math.min(1, t));
  const lo = hexToOklab(low), hi = hexToOklab(high);
  return oklabToHex([
    lo[0] + (hi[0] - lo[0]) * c,
    lo[1] + (hi[1] - lo[1]) * c,
    lo[2] + (hi[2] - lo[2]) * c,
  ]);
}

function withinRgbTolerance(a: Hex, b: Hex, tol = 1): boolean {
  const na = parseInt(a.slice(1), 16);
  const nb = parseInt(b.slice(1), 16);
  return (
    Math.abs(((na >> 16) & 255) - ((nb >> 16) & 255)) <= tol &&
    Math.abs(((na >> 8) & 255) - ((nb >> 8) & 255)) <= tol &&
    Math.abs((na & 255) - (nb & 255)) <= tol
  );
}

function blendHex(fg: Hex, bg: Hex, alpha: number): Hex {
  if (alpha >= 1) return fg;
  if (alpha <= 0) return bg;
  const f = parseInt(fg.slice(1), 16), b = parseInt(bg.slice(1), 16);
  const mix = (fc: number, bc: number) => Math.round(fc * alpha + bc * (1 - alpha));
  const r = mix((f >> 16) & 255, (b >> 16) & 255);
  const g = mix((f >> 8) & 255, (b >> 8) & 255);
  const bl = mix(f & 255, b & 255);
  return ("#" + [r, g, bl].map((c) => c.toString(16).padStart(2, "0")).join("")).toUpperCase();
}

function backgroundBehind(doc: FigSmithDocV1, id: Id, tb: Box, pm: ParentMap, order: Id[]): Hex {
  let bg: Hex = doc.artboard.backgroundHex;
  const idx = order.indexOf(id);
  for (let i = 0; i < idx; i++) {
    const n = doc.nodes[order[i]];
    if (n?.type !== "shape" || !n.fill || !n.visible || n.kind === "line") continue;
    const b = worldBounds(doc, n.id, pm);
    if (b && b.x <= tb.x && b.y <= tb.y && b.x + b.w >= tb.x + tb.w && b.y + b.h >= tb.y + tb.h) {
      bg = blendHex(resolvePaint(doc.theme, n.fill), bg, n.opacity);
    }
  }
  return bg;
}

function segmentsCross(doc: FigSmithDocV1, a: Extract<SceneNode, { type: "connector" }>, b: Extract<SceneNode, { type: "connector" }>, pm: ParentMap): boolean {
  const ea = connectorEnds(doc, a, pm), eb = connectorEnds(doc, b, pm);
  if (!ea || !eb) return false;
  const [p1, p2] = ea, [q1, q2] = eb;
  const orient = (a: Point, b: Point, c: Point) => Math.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
  return orient(p1, p2, q1) * orient(p1, p2, q2) < 0 && orient(q1, q2, p1) * orient(q1, q2, p2) < 0;
}

