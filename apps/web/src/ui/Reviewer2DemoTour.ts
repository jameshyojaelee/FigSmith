// Interactive `?demo=reviewer2` Landing Fixer Tour (Track C2).
// Builds a real, schema-validated `figsmith-v1.0.0` Nature 2-column 3-panel manuscript
// figure with 4 realistic publication flaws caught immediately by `runReviewer`
// (`FIG-001`, `FIG-004`, `FIG-005`, `FIG-015`) and provides a deterministic, single-step
// undoable safe auto-fix transitioning from Blocked (<70/100) to 100/100 Pass (0E · 0W).

import { editsForFix } from "../audit/fixes";
import { panelSequence, runReviewer, type AuditContext } from "../audit/reviewer";
import { wasmRuntime } from "../bridge/engine";
import { isGreen, isRed } from "../color/color";
import { mm3 } from "../scene/canonical";
import { emptyDoc, makeConnector, makePanel, makeShape, makeText } from "../scene/factory";
import { interArea, parentMap, worldBounds } from "../scene/geometry";
import { themeFor } from "../scene/registry";
import { applyEdits, type CommitResult, type DocStore } from "../scene/store";
import type {
  ConnectorNode,
  Edit,
  FigSmithDocV1,
  GroupNode,
  Id,
  Report,
  Rule,
  SceneNode,
  ShapeNode,
  Target,
  TextNode,
} from "../scene/types";
import { validateDoc } from "../scene/validate";

export const REVIEWER2_DEMO_QUERY_KEY = "demo";
export const REVIEWER2_DEMO_QUERY_VALUE = "reviewer2";
export const REVIEWER2_DEMO_DOC_ID = "demo-reviewer2-nature-2col";

export const REVIEWER2_DEMO_SVG_TARGET: Target = { format: "svg", dpi: null };
const DEFAULT_AUDIT_CTX: AuditContext = { hasMedia: () => true };

export type Reviewer2DemoFlawId = "FIG-001" | "FIG-004" | "FIG-005" | "FIG-015";

export type Reviewer2DemoFlawDescriptor = {
  rule: Reviewer2DemoFlawId;
  shortLabel: string;
  summary: string;
};

export const REVIEWER2_DEMO_FLAWS: readonly Reviewer2DemoFlawDescriptor[] = [
  {
    rule: "FIG-001",
    shortLabel: "4.5 pt text",
    summary: "Annotation below Nature 5 pt print floor",
  },
  {
    rule: "FIG-004",
    shortLabel: "Red–green CVD",
    summary: "CVD-colliding categorical bars & pathway arrows",
  },
  {
    rule: "FIG-005",
    shortLabel: "Label overlap",
    summary: "Colliding readout text labels in panel c",
  },
  {
    rule: "FIG-015",
    shortLabel: "Missing ref (c)",
    summary: "Caption omits visible panel c",
  },
] as const;

export type Reviewer2DemoAuditSummary = {
  report: Report;
  errorCount: number;
  warningCount: number;
  /**
   * Authoritative Reviewer #2 score from `report.score`: strictly `null` whenever any rule
   * is `incomplete` (e.g., TS fallback without Rust `FIG-002` font shaping) so an incomplete
   * audit is NEVER misrepresented as a synthetic `100/100 Pass` (R15-MAJOR-5).
   */
  effectiveScore: number | null;
  /** Indicative local formula score (`max(0, 100 - 10E - 2W)`) used only for Before/After progress display. */
  estimatedScore: number;
  statusLabel: "Blocked" | "Incomplete" | "Review" | "Pass";
  isCleanPass: boolean;
  /** Rules whose check status is `"incomplete"`. */
  incompleteRules: Rule[];
  /** Distinct rule codes currently failing (errors + warnings). */
  failingRules: Rule[];
};

/**
 * Detects `?demo=reviewer2` in a URL query string (or full URL).
 * Case-insensitive on the value and resilient to extra parameters.
 */
export function shouldLaunchReviewer2Demo(search: string): boolean {
  if (!search) return false;
  let query = search.trim();
  const qIdx = query.indexOf("?");
  if (qIdx >= 0) {
    query = query.slice(qIdx + 1);
  }
  const hashIdx = query.indexOf("#");
  if (hashIdx >= 0) {
    query = query.slice(0, hashIdx);
  }
  const params = new URLSearchParams(query);
  const val = params.get(REVIEWER2_DEMO_QUERY_KEY);
  return val !== null && val.trim().toLowerCase() === REVIEWER2_DEMO_QUERY_VALUE;
}

/**
 * Run the live Reviewer #2 audit engine on a document and derive a clean summary
 * suitable for both the floating demo banner and test assertions.
 */
export function runReviewer2Audit(
  doc: FigSmithDocV1,
  rev = 0,
  target: Target = REVIEWER2_DEMO_SVG_TARGET,
  ctx: AuditContext = DEFAULT_AUDIT_CTX,
): Report {
  return runReviewer(doc, rev, target, ctx);
}

export function summarizeReviewer2Audit(report: Report): Reviewer2DemoAuditSummary {
  const errorCount = report.errors.length;
  const warningCount = report.warnings.length;
  const incompleteRules = report.checks
    .filter((c) => c.status === "incomplete")
    .map((c) => c.rule);
  const hasIncomplete =
    incompleteRules.length > 0 || report.status === "incomplete" || report.score === null;
  const effectiveScore = hasIncomplete ? null : report.score;
  const estimatedScore =
    report.score !== null
      ? report.score
      : Math.max(0, 100 - 10 * errorCount - 2 * warningCount);
  const isCleanPass =
    errorCount === 0 &&
    warningCount === 0 &&
    !hasIncomplete &&
    report.status === "pass" &&
    effectiveScore !== null;
  const statusLabel: Reviewer2DemoAuditSummary["statusLabel"] =
    errorCount > 0
      ? "Blocked"
      : hasIncomplete
        ? "Incomplete"
        : warningCount > 0
          ? "Review"
          : "Pass";
  const failingRules = [
    ...new Set<Rule>([
      ...report.errors.map((e) => e.rule),
      ...report.warnings.map((w) => w.rule),
    ]),
  ].sort();

  return {
    report,
    errorCount,
    warningCount,
    effectiveScore,
    estimatedScore,
    statusLabel,
    isCleanPass,
    incompleteRules,
    failingRules,
  };
}

export function auditReviewer2DemoDoc(
  doc: FigSmithDocV1,
  rev = 0,
  target: Target = REVIEWER2_DEMO_SVG_TARGET,
  ctx: AuditContext = DEFAULT_AUDIT_CTX,
): Reviewer2DemoAuditSummary {
  return summarizeReviewer2Audit(runReviewer2Audit(doc, rev, target, ctx));
}

/**
 * Authoritative async Reviewer #2 demo audit: runs pure-Rust `wasmRuntime.audit` (all 15 rules
 * including `FIG-002` font shaping) whenever WASM is loaded, falling back honestly to the TS
 * `runReviewer` report (`statusLabel: "Incomplete"`, `effectiveScore: null`) when offline.
 */
export async function auditReviewer2DemoDocAsync(
  doc: FigSmithDocV1,
  rev = 0,
  target: Target = REVIEWER2_DEMO_SVG_TARGET,
  ctx: AuditContext = DEFAULT_AUDIT_CTX,
): Promise<Reviewer2DemoAuditSummary> {
  if (wasmRuntime.isReady()) {
    try {
      const wasmReport = await wasmRuntime.audit(doc, target);
      return summarizeReviewer2Audit(wasmReport);
    } catch {
      // Fall back honestly to TS auditor below
    }
  }
  return summarizeReviewer2Audit(runReviewer2Audit(doc, rev, target, ctx));
}

/**
 * Build a realistic Nature 2-column (183 × 112 mm) 3-panel manuscript figure (`a`, `b`, `c`)
 * that passes strict `validateDoc` schema validation while carrying 4 intentional publication
 * flaws caught immediately by Reviewer #2:
 *  1. `FIG-001` — sub-floor `4.5 pt` statistical annotation text
 *  2. `FIG-004` — red–green CVD-colliding categorical bar & connector pair (`#CC2222` / `#22A822`)
 *  3. `FIG-005` — overlapping readout text label pair in panel `c`
 *  4. `FIG-015` — `captionPanelRefs: ["a", "b"]` omitting visible panel `c`
 */
export function buildFlawedReviewer2DemoDoc(): FigSmithDocV1 {
  const doc = emptyDoc(
    REVIEWER2_DEMO_DOC_ID,
    "nature-2col",
    112,
    "Kinase blockade suppresses ERK1/2 signaling (Reviewer #2 Demo)",
  );

  // Helper to place a node cleanly into doc.nodes and either a panel group or the main root layer
  const nodes: Record<Id, SceneNode> = {};
  const rootIds: Id[] = [];

  const addRoot = <T extends SceneNode>(n: T): T => {
    nodes[n.id] = n;
    rootIds.push(n.id);
    return n;
  };
  const addChild = <T extends SceneNode>(panel: GroupNode, n: T): T => {
    nodes[n.id] = n;
    panel.children.push(n.id);
    return n;
  };

  // Header title (9 pt bold, high contrast, strictly clear of panels y >= 14)
  const figTitle: TextNode = {
    ...makeText(doc, [5, 9], [{ text: "ERK1/2 kinase blockade in patient-derived organoids", bold: true, italic: false, baseline: "normal", ink: "#0F172A" }], 9, "left"),
    id: "demo-title",
    name: "Figure title",
  };
  addRoot(figTitle);

  // Three aligned row-major Nature panels: a, b, c (54 × 88 mm each, 5.5 mm gutter, 5 mm outer margin)
  const panelA: GroupNode = {
    ...makePanel(doc, [5, 14], 54, 88, "a"),
    id: "panel-a",
    name: "Panel a · Signaling cascade",
  };
  const panelB: GroupNode = {
    ...makePanel(doc, [64.5, 14], 54, 88, "b"),
    id: "panel-b",
    name: "Panel b · Cohort quantitation",
  };
  const panelC: GroupNode = {
    ...makePanel(doc, [124, 14], 54, 88, "c"),
    id: "panel-c",
    name: "Panel c · Target engagement",
  };
  addRoot(panelA);
  addRoot(panelB);
  addRoot(panelC);

  // ---------------- Panel a: Signaling pathway with Red/Green CVD connectors (FIG-004) ----------------
  addChild(panelA, {
    ...makeText(doc, [8, 9], [{ text: "Signaling cascade", bold: true, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "left"),
    id: "panel-a-title",
    name: "Panel a heading",
  });

  const nodeLigand: ShapeNode = {
    ...makeShape(doc, [12, 18], "rect", 30, 12, { fill: null, stroke: "stroke", strokePt: 0.75, cornerRadiusMm: 2 }),
    id: "node-ligand",
    name: "EGF ligand node",
  };
  const nodeEgfr: ShapeNode = {
    ...makeShape(doc, [12, 42], "rect", 30, 12, { fill: null, stroke: "stroke", strokePt: 0.75, cornerRadiusMm: 2 }),
    id: "node-egfr",
    name: "EGFR kinase node",
  };
  const nodeErk: ShapeNode = {
    ...makeShape(doc, [12, 66], "rect", 30, 12, { fill: null, stroke: "stroke", strokePt: 0.75, cornerRadiusMm: 2 }),
    id: "node-erk",
    name: "p-ERK1/2 node",
  };
  addChild(panelA, nodeLigand);
  addChild(panelA, nodeEgfr);
  addChild(panelA, nodeErk);

  addChild(panelA, {
    ...makeText(doc, [27, 25], [{ text: "EGF ligand", bold: false, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "center"),
    id: "label-ligand",
    name: "EGF ligand label",
  });
  addChild(panelA, {
    ...makeText(doc, [27, 49], [{ text: "EGFR kinase", bold: false, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "center"),
    id: "label-egfr",
    name: "EGFR kinase label",
  });
  addChild(panelA, {
    ...makeText(doc, [27, 73], [{ text: "p-ERK1/2", bold: false, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "center"),
    id: "label-erk",
    name: "p-ERK1/2 label",
  });

  // Intentional Flaw #2a (FIG-004): red/green pathway connectors (canonical cardinal ports)
  const connActivate: ConnectorNode = {
    ...makeConnector(
      doc,
      { nodeId: nodeLigand.id, port: "south" },
      { nodeId: nodeEgfr.id, port: "north" },
      "activation",
      "straight",
      { stroke: "#CC2222", strokePt: 1.0 },
    ),
    id: "conn-activate",
    name: "Activation connector (red)",
  };
  const connInhibit: ConnectorNode = {
    ...makeConnector(
      doc,
      { nodeId: nodeEgfr.id, port: "south" },
      { nodeId: nodeErk.id, port: "north" },
      "inhibition",
      "straight",
      { stroke: "#22A822", strokePt: 1.0 },
    ),
    id: "conn-inhibit",
    name: "Inhibition connector (green)",
  };
  addChild(panelA, connActivate);
  addChild(panelA, connInhibit);

  // ---------------- Panel b: Red/Green bars (FIG-004) + 4.5 pt annotation (FIG-001) ----------------
  addChild(panelB, {
    ...makeText(doc, [8, 9], [{ text: "Cohort response", bold: true, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "left"),
    id: "panel-b-title",
    name: "Panel b heading",
  });

  // Clean axes
  addChild(panelB, {
    ...makeShape(doc, [10, 20], "line", 0, 44, { fill: null, stroke: "stroke", strokePt: 0.75 }),
    id: "axis-y",
    name: "Y-axis",
  });
  addChild(panelB, {
    ...makeShape(doc, [10, 64], "line", 38, 0, { fill: null, stroke: "stroke", strokePt: 0.75 }),
    id: "axis-x",
    name: "X-axis",
  });

  // Intentional Flaw #2b (FIG-004): red/green CVD-colliding categorical bars
  addChild(panelB, {
    ...makeShape(doc, [16, 26], "rect", 10, 38, { fill: "#CC2222", stroke: "stroke", strokePt: 0.6, cornerRadiusMm: 0.8 }),
    id: "bar-vehicle",
    name: "Vehicle bar (red)",
  });
  addChild(panelB, {
    ...makeShape(doc, [32, 46], "rect", 10, 18, { fill: "#22A822", stroke: "stroke", strokePt: 0.6, cornerRadiusMm: 0.8 }),
    id: "bar-treated",
    name: "Drug X bar (green)",
  });

  addChild(panelB, {
    ...makeText(doc, [21, 70], [{ text: "Vehicle", bold: false, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "center"),
    id: "label-bar-vehicle",
    name: "Vehicle bar label",
  });
  addChild(panelB, {
    ...makeText(doc, [37, 70], [{ text: "Drug X", bold: false, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "center"),
    id: "label-bar-treated",
    name: "Drug X bar label",
  });

  // Intentional Flaw #1 (FIG-001): sub-floor 4.5 pt statistical annotation (< 5 pt Nature minimum)
  addChild(panelB, {
    ...makeText(doc, [29, 80], [{ text: "p = 0.0012 (n = 6)", bold: false, italic: true, baseline: "normal", ink: "#0F172A" }], 4.5, "center"),
    id: "text-subfloor-stat",
    name: "Sub-floor 4.5 pt p-value annotation",
  });

  // ---------------- Panel c: Overlapping text labels (FIG-005) ----------------
  addChild(panelC, {
    ...makeText(doc, [8, 9], [{ text: "Target engagement", bold: true, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "left"),
    id: "panel-c-title",
    name: "Panel c heading",
  });

  addChild(panelC, {
    ...makeShape(doc, [6, 18], "rect", 42, 58, { fill: null, stroke: "stroke", strokePt: 0.75, cornerRadiusMm: 2 }),
    id: "card-readout",
    name: "Readout summary card",
  });

  // Intentional Flaw #3 (FIG-005): two visible text labels colliding inside panel c
  addChild(panelC, {
    ...makeText(doc, [10, 34], [{ text: "IC50 = 14.2 nM", bold: true, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "left"),
    id: "text-overlap-ic50",
    name: "IC50 readout label",
  });
  addChild(panelC, {
    ...makeText(doc, [12, 35], [{ text: "Hill slope = -1.1", bold: false, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "left"),
    id: "text-overlap-hill",
    name: "Hill slope readout label (overlapping)",
  });

  addChild(panelC, {
    ...makeText(doc, [10, 62], [{ text: "Selectivity > 80x", bold: false, italic: false, baseline: "normal", ink: "#0F172A" }], 7, "left"),
    id: "text-selectivity",
    name: "Selectivity summary label",
  });

  // Intentional Flaw #4 (FIG-015): captionPanelRefs omits visible panel "c"
  const assembled: FigSmithDocV1 = {
    ...doc,
    layers: [{ id: "main", name: "Main", visible: true, locked: false, roots: rootIds }],
    nodes,
    captionPanelRefs: ["a", "b"],
  };

  return validateDoc(assembled);
}

/**
 * Compute deterministic safe edits resolving FIG-001, FIG-004, FIG-005, and FIG-015
 * findings in one atomic transaction:
 *  - FIG-001: applies standard `editsForFix` (`font_floor` -> `minFontPt + 1`)
 *  - FIG-004: switches to `okabe-ito` CVD-safe theme and remaps red/green or colliding
 *             categorical fills & strokes onto high-contrast Okabe-Ito slots (`slot1`, `slot2`)
 *  - FIG-005: separates overlapping text labels vertically within their panel frame
 *  - FIG-015: synchronizes `captionPanelRefs` 1:1 with visible row-major panels
 */
export function buildReviewer2DemoFixEdits(doc: FigSmithDocV1): Edit[] {
  const report = runReviewer2Audit(doc, 0, REVIEWER2_DEMO_SVG_TARGET, DEFAULT_AUDIT_CTX);
  const allFindings = [...report.errors, ...report.warnings];
  const nodeUpdates = new Map<Id, SceneNode>();
  const edits: Edit[] = [];

  const currentNode = (id: Id): SceneNode | undefined => nodeUpdates.get(id) ?? doc.nodes[id];

  // 1. Apply all engine-provided safe fixes (FIG-001 font_floor, FIG-007 resequence, FIG-008 stroke_floor, etc.)
  for (const f of allFindings) {
    if (!f.fix) continue;
    for (const edit of editsForFix(doc, report, f)) {
      if (edit.op === "put") {
        nodeUpdates.set(edit.node.id, edit.node);
      } else {
        edits.push(edit);
      }
    }
  }

  // 2. FIG-004 CVD-safe remediation: adopt Okabe-Ito theme and remap colliding red/green categorical paints
  const hasCvdFinding = allFindings.some((f) => f.rule === "FIG-004");
  if (hasCvdFinding) {
    const okabe = themeFor("okabe-ito");
    edits.push({ op: "theme", theme: okabe });

    const cvdNodeIds = new Set<Id>();
    for (const f of allFindings) {
      if (f.rule === "FIG-004") {
        for (const nid of f.nodeIds) cvdNodeIds.add(nid);
      }
    }

    const colorSlotMap = new Map<string, "slot1" | "slot2" | "slot4" | "slot6">();
    const safeSlots: readonly ("slot1" | "slot2" | "slot4" | "slot6")[] = ["slot1", "slot2", "slot4", "slot6"];
    let nextSlotIdx = 0;

    const assignSafeSlot = (hex: string): "slot1" | "slot2" | "slot4" | "slot6" => {
      const upper = hex.toUpperCase();
      const existing = colorSlotMap.get(upper);
      if (existing) return existing;
      if (isRed(upper) && ![...colorSlotMap.values()].includes("slot1")) {
        colorSlotMap.set(upper, "slot1");
        return "slot1";
      }
      if (isGreen(upper) && ![...colorSlotMap.values()].includes("slot2")) {
        colorSlotMap.set(upper, "slot2");
        return "slot2";
      }
      const chosen = safeSlots[nextSlotIdx % safeSlots.length];
      nextSlotIdx++;
      colorSlotMap.set(upper, chosen);
      return chosen;
    };

    for (const nid of [...cvdNodeIds].sort()) {
      const n = currentNode(nid);
      if (!n || n.locked) continue;
      if (n.type === "shape" && n.fill && n.fill.startsWith("#")) {
        nodeUpdates.set(n.id, { ...n, fill: assignSafeSlot(n.fill) });
      } else if (n.type === "connector" && n.stroke.startsWith("#")) {
        nodeUpdates.set(n.id, { ...n, stroke: assignSafeSlot(n.stroke) });
      }
    }
  }

  // 3. FIG-005 deterministic label de-overlap (respects parent panel bounds)
  const overlapFindings = allFindings.filter((f) => f.rule === "FIG-005" && f.code === "OVERLAP");
  if (overlapFindings.length > 0) {
    // Work on a temporary merged copy so updated font sizes from step 1 are accounted for
    const workingDoc: FigSmithDocV1 = {
      ...doc,
      nodes: { ...doc.nodes, ...Object.fromEntries(nodeUpdates) },
    };
    const pm = parentMap(workingDoc);
    const clearanceMm = 2.4;

    for (const f of overlapFindings) {
      if (f.nodeIds.length < 2) continue;
      const sortedTexts = f.nodeIds
        .map((id) => workingDoc.nodes[id])
        .filter((n): n is TextNode => Boolean(n && n.type === "text" && !n.locked));
      if (sortedTexts.length < 2) continue;

      // Keep the upper label fixed; shift the lower/secondary label below it
      sortedTexts.sort((a, b) =>
        a.originMm[1] !== b.originMm[1]
          ? a.originMm[1] - b.originMm[1]
          : a.id < b.id
            ? -1
            : 1,
      );

      for (let i = 1; i < sortedTexts.length; i++) {
        const anchor = sortedTexts[i - 1];
        const mover = sortedTexts[i];
        const boxA = worldBounds(workingDoc, anchor.id, pm);
        const boxB = worldBounds(workingDoc, mover.id, pm);
        if (!boxA || !boxB) continue;
        if (interArea(boxA, boxB) <= 0) continue;

        const neededDeltaY = boxA.y + boxA.h + clearanceMm - boxB.y;
        const shifted: TextNode = {
          ...mover,
          originMm: [mm3(mover.originMm[0]), mm3(mover.originMm[1] + neededDeltaY)],
        };
        workingDoc.nodes[shifted.id] = shifted;
        nodeUpdates.set(shifted.id, shifted);
      }
    }
  }

  // 4. FIG-015 caption panel reference sync
  const hasCaptionFinding = allFindings.some((f) => f.rule === "FIG-015" && f.code === "CAPTION");
  if (hasCaptionFinding) {
    const visibleLetters = panelSequence(doc).map((g) => g.panel!.letter);
    edits.push({ op: "caption", refs: visibleLetters });
  }

  for (const node of nodeUpdates.values()) {
    edits.push({ op: "put", node });
  }

  return edits;
}

/**
 * Pure deterministic auto-fix: returns a validated `FigSmithDocV1` transitioning the
 * flawed demo figure from Blocked (<70/100) to 100/100 Pass (0 errors, 0 warnings).
 * When applied via `DocStore.commitReplace` or `commitReviewer2DemoAutoFix`, it forms
 * a single Undoable state transition.
 */
export function applyReviewer2DemoAutoFix(doc: FigSmithDocV1): FigSmithDocV1 {
  const edits = buildReviewer2DemoFixEdits(doc);
  if (edits.length === 0) return doc;
  const fixed = applyEdits(doc, edits, () => undefined);
  return validateDoc(fixed);
}

/**
 * Apply the Reviewer #2 demo auto-fix to a `DocStore` as ONE atomic Undoable commit.
 */
export function commitReviewer2DemoAutoFix(store: DocStore): CommitResult {
  const edits = buildReviewer2DemoFixEdits(store.doc);
  return store.commit(edits, "Reviewer #2 1-Click Auto-Fix");
}
