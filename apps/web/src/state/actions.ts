// Studio actions: every button and command routes here and does real work
// (R-14: no stubs). Full-stack wired to pure-Rust figsmith-wasm (PDF/TIFF/.figsmithz/audit)
// and Tauri v2 Desktop IPC (lazy macOS NSPasteboard, Privacy Shield, native dialogs).
import { editsForFix, resequenceEdits } from "../audit/fixes";
import { buildAttributionMarkdown, creditText, legendCredits } from "../audit/presentation";
import { assets } from "../bridge/assets";
import { engine, reconcileDocumentAttribution, wasmRuntime } from "../bridge/engine";
import { base64ToBytes, bytesToBase64 as osiBytesToBase64, isOsiMobileHost, osiPlatform } from "../bridge/osiHost";
import {
  copyNativeClipboard,
  copyText,
  downloadBlob,
  env,
  getNativePrivacyPolicyStatus,
  getNativePrivacyTier,
  handoffSvgToExternalApp,
  listSystemFonts,
  openFile,
  saveFile,
  setNativePrivacyTier,
  type ExternalVectorAppId,
  type PrivacyTier,
} from "../bridge/platform";
import {
  creditFor,
  ensureIconSvg,
  iconById,
  inlineIconSvg,
  registerCustomSvgIcon,
  retainPlacedIconSvg,
  type CatalogIcon,
} from "../catalog/catalog";
import { buildImportedSvgIcon } from "../catalog/importSvg";
import {
  buildIllustratorSvg,
  copyForIllustrator,
  extractAdobeAiVectorStream,
  parseIllustratorSvgToNodes,
} from "../interop/illustratorBridge";
import {
  buildEpsFromSvg,
  buildPptxBytes,
  exportSvgToHighDpiJpeg,
  exportSvgToWebp,
} from "../interop/universalExport";
import { importVectorPdf } from "../interop/pdfVectorImport";
import {
  buildEditablePlotNodes,
  decodeTiffToPngDataUrl,
  detectImportKind,
  inspectPdfMetadata,
  parseEpsToNodes,
  parseTabularData,
  type PlotChartType,
} from "../interop/universalImport";
import { exportPng, exportSvg } from "../render/exportFigure";
import {
  breakApartSelection,
  canEmbedSelection,
  describeBreakApart,
  embedLinkedPanels,
  type BreakApartOptions,
  type BreakApartResolvers,
  type BreakApartResult,
  type LinkedSourceResolution,
} from "../scene/breakApart";
import {
  expandStroke,
  knifeSlicePath,
  makeCompoundPath,
  offsetPath,
  releaseCompoundPath,
  scissorsSplitAtPoint,
  shapeBuilderMerge,
  shapeBuilderPunch,
  VectorOpError,
  type PathLikeNode,
} from "../scene/compoundOps";
import { mm3, roundAway } from "../scene/canonical";
import {
  emptyDoc,
  insertEdits,
  makeConnector,
  makeDna,
  makeIcon,
  makeLabware,
  makeMembrane,
  makePanel,
  makePlate,
  makeShape,
  makeText,
  makeVectorPath,
  reseatDockEdits,
  uniqueId,
} from "../scene/factory";
import { apply as applyMat, hasPose, invert, paintOrder, parentMap, poseMatrix, worldBounds, worldMatrix, type ParentMap } from "../scene/geometry";
import { artboardFor, JOURNAL_SPECS, PALETTE_LABEL, PT_TO_MM, themeFor } from "../scene/registry";
import { generateJournalPlate, type PlateGeneratorConfig } from "../templates/plateGenerator";
import { applyEdits } from "../scene/store";
import type {
  ArtboardGuide,
  ArtboardSpec,
  Edit,
  FigSmithDocV1,
  Finding,
  GroupNode,
  Hex,
  IconNode,
  Id,
  LabwareKind,
  LinkedPanelNode,
  NormRect,
  Paint,
  Palette,
  PanelClipShape,
  PathAnchor,
  PathLineJoin,
  PlateFormat,
  Point,
  Preset,
  RepeatSpec,
  Report,
  SceneNode,
  ShapeNode,
  Source,
  TextNode,
  VectorPathNode,
} from "../scene/types";
import {
  addArtboardSpec,
  buildApplyRepeatEdits,
  buildCreateSymbolEdits,
  buildDetachSymbolEdits,
  buildExactGapDistributeEdits,
  buildGlobalRecolorWithSymbols,
  buildInstantiateSymbolEdits,
  buildKeyObjectAlignEdits,
  buildMakeClippingMaskEdits,
  buildPaletteHarmonizeMap,
  buildReleaseClippingMaskEdits,
  buildZoomLoupeEdits,
  extractDocumentColors,
  selectSame,
  type KeyObjectAlignMode,
  type SelectSameCriterion,
} from "./proActions";
import {
  booleanPaths,
  buildBracketPath,
  buildCalloutPath,
  buildEllipsePath,
  buildPolygonPath,
  buildRectPath,
  buildRoundedRectPath,
  buildStarPath,
  pathBoundsMm,
  type BooleanOp,
} from "../scene/vectorMath";
import type { ExportOutcome, ExportRequest } from "../ui/ExportHubDialog";
import { markOnboardingDone } from "../ui/OnboardingChecklist";
import type { VectorPathNodeSpec } from "../ui/VectorToolEngine";
import { docStore, openDocInNewTab, recordRecentDoc, studio, toast } from "./studio";
import { viewport } from "./viewport";

const doc = () => docStore.doc;

export function commit(edits: Edit[], label: string): boolean {
  if (!edits.length) return false;
  const r = docStore.commit(edits, label);
  if (!r.ok) {
    toast(`${label} rejected: ${r.error}`, "error");
    return false;
  }
  return true;
}

/** Topmost selected panel frame (drop target) or null. */
export function targetPanel(): Id | null {
  const d = doc();
  const pm = parentMap(d);
  for (const id of studio.get().selection) {
    let cur: Id | null = id;
    while (cur) {
      const n: SceneNode | undefined = d.nodes[cur];
      if (n?.type === "group" && n.panel) return cur;
      cur = pm.get(cur)?.parent ?? null;
    }
  }
  return null;
}

/** Placement point: center of the selected panel frame (local), else camera center (world). */
function placement(w: number, h: number): { origin: Point; parent: Id | null } {
  const d = doc();
  const panelId = targetPanel();
  if (panelId) {
    const g = d.nodes[panelId];
    if (g?.type === "group" && g.panel) {
      return { origin: [mm3(g.panel.frame.w / 2 - w / 2), mm3(g.panel.frame.h / 2 - h / 2)], parent: panelId };
    }
  }
  const c = viewport.get().camera;
  return { origin: [mm3(c.cx - w / 2), mm3(c.cy - h / 2)], parent: null };
}

export function placeIcon(icon: CatalogIcon, at?: { origin: Point; parent: Id | null }, widthMm = 16): boolean {
  const st = studio.get();
  if (st.zeroOnly && !icon.zero_attribution_eligible) {
    toast(`“${icon.title}” is ${icon.spdx}; Zero-Attribution mode admits CC0 / PD only.`, "warn");
    return false;
  }
  const h = (widthMm * icon.viewBox[1]) / icon.viewBox[0];
  const p = at ?? placement(widthMm, h);
  const node = makeIcon(doc(), icon, p.origin, widthMm);
  if (commit(insertEdits(doc(), node, p.parent), `Place ${icon.title}`)) {
    retainPlacedIconSvg(icon.id);
    void ensureIconSvg(icon.id).then((svg) => {
      if (svg) retainPlacedIconSvg(icon.id, svg);
    });
    studio.set({ selection: [node.id] });
    return true;
  }
  return false;
}

export type BrushKind =
  | "membrane"
  | "dna"
  | "plate"
  | "connector"
  | "scalebar"
  | LabwareKind
  | "panel"
  | "text"
  | "rect"
  | "ellipse"
  | "line"
  | "polygon"
  | "star"
  | "bracket"
  | "callout";

export function addBrush(kind: BrushKind, opts: { format?: PlateFormat } = {}) {
  const d = doc();
  let node: SceneNode;
  const size: Record<string, [number, number]> = {
    membrane: [80, 12],
    dna: [50, 6],
    plate: [42, 28],
    panel: [60, 45],
    text: [20, 4],
    rect: [20, 12],
    ellipse: [20, 12],
    line: [30, 0],
    polygon: [18, 18],
    star: [18, 18],
    bracket: [24, 6],
    callout: [28, 16],
  };
  const [w, h] = size[kind] ?? [10, 20];
  const p = placement(w, h);
  switch (kind) {
    case "membrane":
      node = makeMembrane(d, p.origin, w, 6);
      break;
    case "dna":
      node = makeDna(d, p.origin, w);
      break;
    case "plate":
      node = makePlate(d, p.origin, opts.format ?? 96, w);
      break;
    case "panel": {
      const spec = JOURNAL_SPECS[d.journalPreset];
      const count = Object.values(d.nodes).filter((n) => n.type === "group" && n.panel).length;
      node = makePanel(d, p.parent ? [0, 0] : p.origin, w, h, spec.labelCase === "upper" ? String.fromCharCode(65 + count) : String.fromCharCode(97 + count));
      if (p.parent) return toast("Panel frames cannot nest; deselect the frame first.", "warn");
      break;
    }
    case "text":
      node = makeText(d, [p.origin[0], mm3(p.origin[1] + 3)], "Label");
      break;
    case "rect":
    case "ellipse":
    case "line":
    case "polygon":
    case "star":
    case "bracket":
    case "callout":
      node = makeShape(d, p.origin, kind, w, h);
      break;
    case "connector": {
      const sel = studio.get().selection.filter((id) => d.nodes[id] && hasPose(d.nodes[id]));
      if (sel.length !== 2) return toast("Select exactly two objects to connect (or use the Connector tool, L).", "warn");
      node = makeConnector(d, { nodeId: sel[0], port: "E" }, { nodeId: sel[1], port: "W" }, studio.get().connectorKind);
      const pm = parentMap(d);
      const pa = pm.get(sel[0])?.parent ?? null,
        pb = pm.get(sel[1])?.parent ?? null;
      if (pa !== pb) return toast("Connector endpoints must share a parent (same panel or page).", "warn");
      if (commit(insertEdits(d, node, pa), "Connect")) studio.set({ selection: [node.id] });
      return;
    }
    case "scalebar": {
      const sel = studio.get().selection.map((id) => d.nodes[id]).find((n) => n?.type === "linked_panel") as LinkedPanelNode | undefined;
      const media = sel ? d.provenance[sel.sourceId]?.history.at(-1)?.media : undefined;
      if (!sel || !media?.umPerPx || !media.nativePx) return toast("Scale bars need a calibrated image panel (µm/px). Missing calibration disables bar creation.", "warn");
      const pm = parentMap(d);
      const id = uniqueId(d, "scalebar");
      node = { id, name: id, visible: true, locked: false, opacity: 1, creditIds: [], type: "scale_bar", panelId: sel.id, lengthUm: 50, unit: "µm", corner: "br", insetMm: [2, 2], ink: "#FFFFFF", strokePt: 2, fontPt: 7 };
      if (commit(insertEdits(d, node, pm.get(sel.id)?.parent ?? null), "Add scale bar")) studio.set({ selection: [id] });
      return;
    }
    default:
      node = makeLabware(d, p.origin, kind as LabwareKind);
  }
  if (commit(insertEdits(d, node, p.parent), `Add ${kind}`)) {
    if (kind === "membrane" || kind === "dna") markOnboardingDone("draw-vector-bio");
    studio.set({ selection: [node.id], tool: "select" });
  }
}

export function updateNode(node: SceneNode, label = "Edit") {
  const edits: Edit[] = [{ op: "put", node }];
  if (node.type === "parametric_membrane") edits.push(...reseatDockEdits({ ...doc(), nodes: { ...doc().nodes, [node.id]: node } }, node.id, node));
  return commit(edits, label);
}
export function previewNode(node: SceneNode | null) {
  docStore.preview(node ? [{ op: "put", node }] : null);
}

export function deleteSelection() {
  const d = doc();
  const ids = new Set(studio.get().selection.filter((id) => d.nodes[id] && !d.nodes[id].locked));
  if (!ids.size) return;
  const addDesc = (id: Id) => {
    const n = d.nodes[id];
    if (n?.type === "group") n.children.forEach((c) => (ids.add(c), addDesc(c)));
  };
  [...ids].forEach(addDesc);
  for (const n of Object.values(d.nodes)) {
    if (n.type === "connector" && (ids.has(n.from.nodeId) || ids.has(n.to.nodeId))) ids.add(n.id);
    if (n.type === "scale_bar" && ids.has(n.panelId)) ids.add(n.id);
  }
  const edits: Edit[] = [];
  for (const n of Object.values(d.nodes)) {
    if (n.type === "parametric_membrane" && !ids.has(n.id) && n.docks.some((k) => ids.has(k.iconId))) {
      edits.push({ op: "put", node: { ...n, docks: n.docks.filter((k) => !ids.has(k.iconId)) } });
    }
  }
  for (const id of ids) edits.push({ op: "remove", nodeId: id });
  if (commit(edits, `Delete ${ids.size} object${ids.size === 1 ? "" : "s"}`)) studio.set({ selection: [] });
}

export function duplicateSelection() {
  const d = doc();
  const pm = parentMap(d);
  const edits: Edit[] = [];
  const newIds: Id[] = [];
  let work = d;
  for (const id of studio.get().selection) {
    const n = work.nodes[id];
    if (!n || !hasPose(n) || n.type === "group") continue;
    const nid = uniqueId(work, n.type === "icon" ? "icon" : n.type.replace(/_/g, "-"));
    const copy = { ...n, id: nid, name: nid, originMm: [mm3(n.originMm[0] + 4), mm3(n.originMm[1] + 4)] as Point } as SceneNode;
    if (copy.type === "parametric_membrane") copy.docks = [];
    if (copy.type === "linked_panel") continue;
    const ins = insertEdits(work, copy, pm.get(id)?.parent ?? null);
    edits.push(...ins);
    work = applyEdits(work, ins, creditFor);
    newIds.push(nid);
  }
  if (commit(edits, "Duplicate")) studio.set({ selection: newIds });
}

export function nudge(dx: number, dy: number) {
  const d = doc();
  const edits: Edit[] = [];
  for (const id of studio.get().selection) {
    const n = d.nodes[id];
    if (!n || !hasPose(n) || n.locked) continue;
    if (d.nodes[id] && Object.values(d.nodes).some((m) => m.type === "parametric_membrane" && m.docks.some((k) => k.iconId === id))) continue;
    edits.push({ op: "put", node: { ...n, originMm: [mm3(n.originMm[0] + dx), mm3(n.originMm[1] + dy)] } });
    if (n.type === "parametric_membrane") {
      edits.push(...reseatDockEdits({ ...d, nodes: { ...d.nodes, [id]: { ...n, originMm: [mm3(n.originMm[0] + dx), mm3(n.originMm[1] + dy)] } } }, id));
    }
  }
  commit(edits, "Nudge");
}

function wrapRunsToWidth(runs: Extract<SceneNode, { type: "text" }>["runs"], fontPt: number, maxWidthMm: number): Extract<SceneNode, { type: "text" }>["runs"] {
  const fullText = runs.map((r) => r.text).join("");
  if (fullText.includes("\n")) return runs;
  // Conservative average advance width for Arimo (~0.56 em, slightly wider for bold)
  const hasBold = runs.some((r) => r.bold);
  const charMm = fontPt * PT_TO_MM * (hasBold ? 0.6 : 0.54);
  if (fullText.length * charMm <= maxWidthMm) return runs;

  // Build wrapped single-style or multi-run lines cleanly on word boundaries
  const maxChars = Math.max(8, Math.floor(maxWidthMm / charMm));
  const out: typeof runs = [];
  let lineLen = 0;
  for (const r of runs) {
    const tokens = r.text.split(/(\s+)/).filter(Boolean);
    let buf = "";
    for (const tok of tokens) {
      if (/^\s+$/.test(tok)) {
        if (lineLen > 0) {
          buf += " ";
          lineLen += 1;
        }
        continue;
      }
      if (lineLen > 0 && lineLen + tok.length > maxChars) {
        buf = buf.replace(/ +$/, "") + "\n" + tok;
        lineLen = tok.length;
      } else {
        buf += tok;
        lineLen += tok.length;
      }
    }
    if (buf.length > 0) out.push({ ...r, text: buf });
  }
  return out.length ? out : runs;
}

export function setPreset(preset: Preset) {
  const d = doc();
  const spec = JOURNAL_SPECS[preset];
  const oldW = d.artboard.widthMm;
  const oldH = d.artboard.heightMm;
  const fixed = spec.targetPx !== null || preset === "poster-48x36";
  const targetH = fixed ? spec.maxHeightMm : mm3(Math.min(oldH, spec.safeHeightMm));
  const bg = preset === "plos-pace" ? "#FFFFFF" : d.artboard.backgroundHex;
  const ab = artboardFor(preset, targetH, bg);

  const sx = ab.widthMm / (oldW || 1);
  const sy = ab.heightMm / (oldH || 1);
  const sIso = Math.min(sx, sy);
  const pm = parentMap(d);
  const minSafePt = spec.minFontPt + 1;

  // Precompute new panel frame dimensions so children clamp cleanly inside their reflowed frame
  const newPanelFrames = new Map<Id, { w: number; h: number }>();
  for (const n of Object.values(d.nodes)) {
    if (n.type === "group" && n.panel) {
      newPanelFrames.set(n.id, {
        w: mm3(Math.max(5, n.panel.frame.w * sx)),
        h: mm3(Math.max(5, n.panel.frame.h * sy)),
      });
    }
  }

  const clampNum = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v));
  const scalePt = (p: Point): Point => [mm3(p[0] * sx), mm3(p[1] * sy)];
  const scaleSpine = (sp: Extract<SceneNode, { type: "parametric_membrane" }>["spine"]) => ({
    ...sp,
    start: scalePt(sp.start),
    segments: sp.segments.map((seg) => ({
      c1: scalePt(seg.c1),
      c2: scalePt(seg.c2),
      end: scalePt(seg.end),
    })),
  });

  const edits: Edit[] = [{ op: "layout", preset, artboard: ab }];
  const reflowedNodes: Record<Id, SceneNode> = { ...d.nodes };

  for (const n of Object.values(d.nodes)) {
    if (n.locked) continue;
    const parentId = pm.get(n.id)?.parent ?? null;
    const pFrame = parentId ? newPanelFrames.get(parentId) ?? null : null;
    const boundW = pFrame ? pFrame.w : ab.widthMm;
    const boundH = pFrame ? pFrame.h : ab.heightMm;

    let next: SceneNode | null = null;
    switch (n.type) {
      case "group": {
        if (n.panel) {
          const nf = newPanelFrames.get(n.id)!;
          next = {
            ...n,
            originMm: scalePt(n.originMm),
            panel: {
              ...n.panel,
              frame: { x: mm3(n.panel.frame.x * sx), y: mm3(n.panel.frame.y * sy), w: nf.w, h: nf.h },
              labelPt: spec.labelPt,
              offsetMm: [1.5, mm3(Math.max(4, spec.labelPt * 0.45))],
            },
          };
        } else {
          next = { ...n, originMm: scalePt(n.originMm) };
        }
        break;
      }
      case "icon": {
        const w = mm3(clampNum(n.widthMm * sIso, 1, Math.max(1, boundW - 2)));
        const credit = d.attribution[n.iconId];
        const aspect = credit ? credit.viewBox[1] / credit.viewBox[0] : 1;
        const ox = mm3(clampNum(n.originMm[0] * sx, 0.5, Math.max(0.5, boundW - w - 0.5)));
        const oy = mm3(clampNum(n.originMm[1] * sy, 0.5, Math.max(0.5, boundH - w * aspect - 0.5)));
        next = { ...n, originMm: [ox, oy], widthMm: w };
        break;
      }
      case "parametric_membrane": {
        const thickness = mm3(clampNum(n.thicknessMm * sIso, 0.5, 12));
        const headR = mm3(clampNum(n.headRadiusMm * sIso, 0.1, Math.min(2, thickness / 2)));
        const spacing = mm3(clampNum(n.spacingMm * sIso, Math.max(0.2, headR * 2), 6));
        next = {
          ...n,
          originMm: scalePt(n.originMm),
          spine: scaleSpine(n.spine),
          thicknessMm: thickness,
          headRadiusMm: headR,
          spacingMm: spacing,
        };
        break;
      }
      case "parametric_dna": {
        next = {
          ...n,
          originMm: scalePt(n.originMm),
          spine: scaleSpine(n.spine),
          pitchMm: mm3(clampNum(n.pitchMm * sx, 1, 40)),
          amplitudeMm: mm3(clampNum(n.amplitudeMm * sIso, 0.1, 10)),
        };
        break;
      }
      case "microplate": {
        const w = mm3(clampNum(n.widthMm * sIso, 5, Math.max(5, boundW - 4)));
        const ox = mm3(clampNum(n.originMm[0] * sx, 1, Math.max(1, boundW - w - 1)));
        const oy = mm3(clampNum(n.originMm[1] * sy, 1, Math.max(1, boundH - w * 0.72 - 1)));
        next = { ...n, originMm: [ox, oy], widthMm: w };
        break;
      }
      case "labware": {
        const w = mm3(Math.max(1, n.widthMm * sIso));
        const h = mm3(Math.max(1, n.heightMm * sIso));
        next = { ...n, originMm: scalePt(n.originMm), widthMm: w, heightMm: h };
        break;
      }
      case "shape": {
        const w = mm3(n.kind === "line" ? n.widthMm * sx : Math.max(0.5, n.widthMm * sx));
        const h = mm3(n.kind === "line" ? n.heightMm * sy : Math.max(0.5, n.heightMm * sy));
        const r = n.kind === "rect" ? mm3(Math.min(n.radiusMm * sIso, w / 2, h / 2)) : 0;
        next = { ...n, originMm: scalePt(n.originMm), widthMm: w, heightMm: h, radiusMm: r };
        break;
      }
      case "vector_path": {
        next = {
          ...n,
          originMm: scalePt(n.originMm),
          anchors: n.anchors.map((a) => ({
            ...a,
            x: mm3(a.x * sx),
            y: mm3(a.y * sy),
            ...(a.inX !== undefined && a.inY !== undefined ? { inX: mm3(a.inX * sx), inY: mm3(a.inY * sy) } : {}),
            ...(a.outX !== undefined && a.outY !== undefined ? { outX: mm3(a.outX * sx), outY: mm3(a.outY * sy) } : {}),
          })),
        };
        break;
      }
      case "linked_panel": {
        const w = mm3(Math.max(1, n.widthMm * sIso));
        const h = mm3(Math.max(1, n.heightMm * sIso));
        next = { ...n, originMm: scalePt(n.originMm), widthMm: w, heightMm: h };
        break;
      }
      case "parametric_protein": {
        const w = mm3(Math.max(10, n.widthMm * sIso));
        const h = mm3(Math.max(10, n.heightMm * sIso));
        next = { ...n, originMm: scalePt(n.originMm), widthMm: w, heightMm: h };
        break;
      }
      case "text": {
        const nextPt = Math.max(n.fontPt, minSafePt);
        const rawOx = mm3(clampNum(n.originMm[0] * sx, 1.5, Math.max(1.5, boundW - 6)));
        const minTopY = pFrame ? Math.max(8, spec.labelPt * 0.8 + 2.5) : 3;
        const availW = Math.max(12, boundW - rawOx - 1.5);
        const wrappedRuns = pFrame ? wrapRunsToWidth(n.runs, nextPt, availW) : n.runs;
        const lineCount = wrappedRuns.map((r) => r.text).join("").split("\n").length;
        const lineH = nextPt * PT_TO_MM * 1.2;
        const maxBottomY = Math.max(minTopY, boundH - Math.max(2, (lineCount - 1) * lineH + nextPt * PT_TO_MM * 0.4));
        const oy = mm3(clampNum(n.originMm[1] * sy, minTopY, maxBottomY));
        next = { ...n, originMm: [rawOx, oy], fontPt: nextPt, runs: wrappedRuns };
        break;
      }
      default:
        break;
    }
    if (next) {
      reflowedNodes[n.id] = next;
      edits.push({ op: "put", node: next });
    }
  }

  const tmp: typeof d = { ...d, journalPreset: preset, artboard: ab, nodes: reflowedNodes };
  for (const n of Object.values(reflowedNodes)) {
    if (n.type === "parametric_membrane" && n.docks.length > 0) {
      edits.push(...reseatDockEdits(tmp, n.id, n));
    }
  }
  edits.push(...resequenceEdits(tmp));
  if (commit(edits, `Journal Reflow: ${spec.id}`)) {
    viewport.fit(ab.widthMm, ab.heightMm);
    toast(`Reflowed to ${spec.id} (${ab.widthMm}×${ab.heightMm} mm · ${spec.labelCase === "upper" ? "A, B, C" : "a, b, c"} ${spec.labelPt} pt · min ${spec.minFontPt} pt).`);
  }
}

export function generateAndApplyPlate(cfg: PlateGeneratorConfig): boolean {
  const nextDoc = generateJournalPlate(cfg);
  const res = docStore.commitReplace(nextDoc, `Generate ${cfg.preset} (${cfg.layout})`);
  if (!res.ok) {
    toast(`Plate generation rejected: ${res.error}`, "error");
    return false;
  }
  studio.set({
    view: "studio",
    hasActiveDoc: true,
    mode: "plate",
    selection: [],
    inspectorTab: "canvas",
    fileName: `${nextDoc.title}.figsmith`,
    started: true,
    reviewerOpen: false,
    motionDockOpen: false,
    motionSelectedBeatId: null,
    motionSelectedTrackNodeId: null,
  });
  viewport.fit(nextDoc.artboard.widthMm, nextDoc.artboard.heightMm);
  recordRecentDoc(nextDoc);
  toast(`Generated ${cfg.preset} plate (${nextDoc.artboard.widthMm}×${nextDoc.artboard.heightMm} mm) — single undo step.`);
  return true;
}
export function setHeight(heightMm: number) {
  const d = doc();
  commit([{ op: "layout", preset: d.journalPreset, artboard: { ...d.artboard, heightMm: mm3(Math.max(10, heightMm)) } }], "Artboard height");
}
export function setArtboardBackground(bg: "#FFFFFF" | "#0F172A" | "#0D1017" | "transparent") {
  const d = doc();
  const label =
    bg === "#FFFFFF"
      ? "Journal Print White"
      : bg === "transparent"
        ? "Transparent artboard"
        : "Dark Slide artboard";
  commit([{ op: "layout", preset: d.journalPreset, artboard: { ...d.artboard, backgroundHex: bg } }], label);
}
export function applyTheme(p: Palette) {
  commit([{ op: "theme", theme: themeFor(p) }], `Theme: ${p}`);
}
export function previewTheme(p: Palette | null) {
  docStore.preview(p ? [{ op: "theme", theme: themeFor(p) }] : null);
}
export function isProtectedVerbatimIcon(d: typeof docStore.doc, node: IconNode): boolean {
  const credit = d.attribution[node.iconId];
  return credit?.normalization_tier === "PreserveVerbatimSanitized" && credit?.source !== "Imported Vector SVG";
}

export function setIconStyle(style: "studio" | "original", scope: "selection" | "all") {
  const d = doc();
  const ids = scope === "all" ? Object.keys(d.nodes) : studio.get().selection;
  const edits: Edit[] = [];
  for (const id of ids) {
    const n = d.nodes[id];
    if (n?.type === "icon" && !n.locked && !isProtectedVerbatimIcon(d, n) && n.style !== style) {
      edits.push({ op: "put", node: { ...n, style } });
    }
  }
  if (!edits.length) return toast("No editable icons in scope.", "info");
  commit(edits, style === "original" ? "Original Artist Style" : "Studio Harmonized");
}

export function applyFix(report: Report, f: Finding) {
  const edits = editsForFix(doc(), report, f);
  if (!edits.length) return toast("Fix no longer applies (locked or changed).", "warn");
  commit(edits, `Fix ${f.rule} ${f.code}`);
}

export function focusFinding(nodeIds: Id[], box: { x: number; y: number; w: number; h: number } | null) {
  const d = doc();
  const b = box ?? (nodeIds[0] ? worldBounds(d, nodeIds[0]) : null);
  studio.set({ selection: nodeIds.filter((id) => d.nodes[id]), focusBox: b });
  if (b) {
    const v = viewport.get();
    const k = (96 / 25.4) * v.camera.zoom;
    const sx = (b.x + b.w / 2 - v.camera.cx) * k,
      sy = (b.y + b.h / 2 - v.camera.cy) * k;
    if (Math.abs(sx) > v.cssW / 2 - 40 || Math.abs(sy) > v.cssH / 2 - 40) {
      viewport.set({ camera: { ...v.camera, cx: b.x + b.w / 2, cy: b.y + b.h / 2 }, fitMode: false });
    }
  }
  window.setTimeout(() => studio.set({ focusBox: null }), 2400);
}

// ---------------- Privacy Shield ----------------
export async function updatePrivacyTier(tier: PrivacyTier): Promise<PrivacyTier> {
  const prevTier = studio.get().privacyTier;
  try {
    const authoritative = await setNativePrivacyTier(tier);
    const applied = authoritative ?? tier;
    studio.set({ privacyTier: applied });
    toast(`Privacy Shield set to ${applied}.`);
    return applied;
  } catch (err) {
    // Institutional env floor (e.g., FIGSMITH_MIN_PRIVACY_TIER=airgapped_local_only) rejected the change:
    // NEVER weaken client-side redaction state; re-sync authoritative tier from Rust (R13-FATAL-1).
    const status = await getNativePrivacyPolicyStatus();
    const fallback = status?.tier ?? (await getNativePrivacyTier()) ?? prevTier;
    studio.set({ privacyTier: fallback });
    const reason = err instanceof Error ? err.message : String(err);
    toast(
      `Privacy Shield locked at ${fallback}${status?.minFloor ? ` (min floor: ${status.minFloor})` : ""}: ${reason}`,
      "error",
    );
    return fallback;
  }
}

// ---------------- Vector Clipboard (R-10, R-11, R-13) ----------------
export async function copySelection(mode: "standard" | "editable_svg" | "png_300dpi") {
  const d = doc();
  const list = engine.frame(d, mediaFor, studio.get().renderStyle);
  const selIds = studio.get().selection;
  const selectionJson = JSON.stringify({
    v: 1,
    documentId: d.documentId,
    selectedIds: selIds,
    nodes: selIds.map((id) => d.nodes[id]).filter(Boolean),
  });

  try {
    const svgText = await exportSvg(d, list);
    const svgBytes = Array.from(new TextEncoder().encode(svgText));

    let pdfBytes: number[] | null = null;
    if (mode !== "png_300dpi" && wasmRuntime.isReady()) {
      try {
        const res = await wasmRuntime.exportFigure(d, { format: "pdf", dpi: null }, true);
        pdfBytes = Array.from(res.bytes);
      } catch {
        // If Reviewer #2 blocks PDF, still copy SVG/PNG cleanly
      }
    }

    let pngBytes: number[] | null = null;
    try {
      const pngBlob = await exportPng(d, list, 300);
      pngBytes = Array.from(new Uint8Array(await pngBlob.arrayBuffer()));
    } catch {
      // Optional PNG fallback
    }

    const nativeOk = await copyNativeClipboard(mode, {
      selectionJson,
      svgBytes,
      pdfBytes,
      pngBytes,
    });
    if (nativeOk) {
      const label =
        mode === "editable_svg"
          ? "Copied as Editable SVG (public.svg-image first)"
          : mode === "png_300dpi"
            ? "Copied as 300-DPI PNG"
            : "Copied vector selection (lazy NSPasteboard PDF + PNG)";
      toast(label);
      return;
    }

    // Browser Clipboard fallback (never writes raw <svg> to plain text in standard mode)
    if (mode === "png_300dpi" && pngBytes && typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
      const pngBlob = new Blob([new Uint8Array(pngBytes)], { type: "image/png" });
      await navigator.clipboard.write([new ClipboardItem({ "image/png": pngBlob })]);
      toast("Copied 300-DPI PNG to clipboard.");
      return;
    }
    if (mode === "editable_svg" && typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
      try {
        const svgBlob = new Blob([svgText], { type: "image/svg+xml" });
        await navigator.clipboard.write([new ClipboardItem({ "image/svg+xml": svgBlob })]);
        toast("Copied Editable SVG to clipboard.");
        return;
      } catch {
        // Some browsers restrict image/svg+xml clipboard writes; fall back to clean download
      }
    }
    if (pngBytes && typeof ClipboardItem !== "undefined" && navigator.clipboard?.write) {
      const pngBlob = new Blob([new Uint8Array(pngBytes)], { type: "image/png" });
      await navigator.clipboard.write([new ClipboardItem({ "image/png": pngBlob })]);
      toast("Copied PNG to browser clipboard (Desktop adds lazy PDF + SVG flavors).");
      return;
    }
    toast("Vector clipboard unavailable in this browser; use Export menu instead.", "warn");
  } catch (e) {
    toast(`Clipboard copy failed: ${(e as Error).message}`, "error");
  }
}

// ---------------- Files & Portable Bundles ----------------
/** Tauri commands reject with plain strings; browser and WASM calls reject with Errors. */
function errorText(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

function failedOutcome(message: string): ExportOutcome {
  toast(message, "error");
  return { status: "failed", message };
}

export async function saveDocument(saveAs = false): Promise<ExportOutcome> {
  const st = studio.get();
  try {
    const current = doc();
    const reconciled = await reconcileDocumentAttribution(current);
    const text = engine.save(reconciled);
    const blob = new Blob([text], { type: "application/vnd.figsmith.scene+json" });
    const out = await saveFile(
      blob,
      st.fileName.endsWith(".figsmith") ? st.fileName : `${st.fileName}.figsmith`,
      "figsmith",
      saveAs ? null : st.fileHandle,
    );
    if (out.kind === "cancelled") return { status: "cancelled" };
    if (out.kind === "disk") {
      docStore.markSaved();
      studio.set({ fileHandle: out.handle, fileName: out.name, saveState: "disk" });
      toast(`Saved ${out.name} (${text.length.toLocaleString()} bytes, canonical JSON).`);
      return { status: "done" };
    }
    studio.set({ saveState: "downloaded" });
    toast(`Downloaded ${out.name}. This browser cannot confirm an in-place disk save; the draft stays unsaved.`, "warn");
    return {
      status: "downloaded",
      message: `Download requested for ${out.name}. Check Downloads for the file; the draft stays unsaved.`,
    };
  } catch (e) {
    return failedOutcome(`Save failed: ${errorText(e)}`);
  }
}

export async function exportPortableBundle(): Promise<ExportOutcome> {
  const d = doc();
  const base = (studio.get().fileName || d.title).replace(/\.(figsmith|figsmithz)$/, "");
  try {
    const zipBytes = await wasmRuntime.savePortable(d);
    const out = await saveFile(
      new Blob([zipBytes as unknown as BlobPart], { type: "application/zip" }),
      `${base}.figsmithz`,
      "figsmithz",
    );
    if (out.kind === "cancelled") return { status: "cancelled" };
    if (out.kind === "download") {
      const message = `Download requested for ${out.name}. Check Downloads for the file.`;
      toast(message, "warn");
      return { status: "downloaded", message };
    }
    toast(`Exported portable bundle ${out.name} (${(zipBytes.byteLength / 1024).toFixed(1)} KB, offline ZIP with previews & icons).`);
    return { status: "done" };
  } catch (e) {
    return failedOutcome(`Portable .figsmithz export failed: ${errorText(e)}`);
  }
}

function ensureActiveStudioDoc(fallbackTitle: string) {
  if (studio.get().view === "home" || !studio.get().hasActiveDoc) {
    const blank = emptyDoc(`import-${Date.now().toString(36)}`, "nature-2col", 120, fallbackTitle || "Imported Figure");
    openDocInNewTab(blank, { fileName: `${blank.title}.figsmith`, saveState: "new" });
  }
}

function normalizeImportedPaint(p: string | null | undefined): Paint | null {
  if (!p) return null;
  if (p === "stroke" || /^slot[1-6]$/.test(p)) return p as Paint;
  if (/^#[0-9A-Fa-f]{6}$/.test(p)) return p.toUpperCase();
  return null;
}

function sanitizeImportedNode(raw: SceneNode | VectorPathNodeSpec, idMap: Map<string, string>, workDoc: typeof docStore.doc): SceneNode | null {
  const newId = idMap.get(raw.id) ?? raw.id;
  const baseFields = {
    id: newId,
    name: (raw.name || newId).slice(0, 120),
    visible: raw.visible ?? true,
    locked: raw.locked ?? false,
    opacity: Math.max(0, Math.min(1, roundAway(raw.opacity ?? 1, 4))),
    creditIds: [] as Id[],
  };
  if (raw.type === "vector_path") {
    const vp = raw as VectorPathNodeSpec;
    if (!vp.anchors || vp.anchors.length === 0) return null;
    const fill = normalizeImportedPaint(vp.fill);
    let stroke = normalizeImportedPaint(vp.stroke);
    let strokePt = Math.max(0, roundAway(vp.strokePt ?? 1, 3));
    if (fill === null && (stroke === null || strokePt <= 0)) {
      stroke = "#1A1917";
      strokePt = 0.75;
    }
    const anchors: PathAnchor[] = vp.anchors.slice(0, 4096).map((a) => {
      const out: PathAnchor = { x: mm3(a.x), y: mm3(a.y) };
      if (a.inX !== undefined && a.inY !== undefined) {
        out.inX = mm3(a.inX);
        out.inY = mm3(a.inY);
      }
      if (a.outX !== undefined && a.outY !== undefined) {
        out.outX = mm3(a.outX);
        out.outY = mm3(a.outY);
      }
      if (a.smooth !== undefined) out.smooth = Boolean(a.smooth);
      return out;
    });
    const node: VectorPathNode = {
      ...baseFields,
      originMm: [mm3(vp.originMm[0]), mm3(vp.originMm[1])],
      rotationDeg: roundAway(((((vp.rotationDeg ?? 0) + 180) % 360) + 360) % 360 - 180, 3),
      scale: Math.max(0.001, roundAway(vp.scale ?? 1, 6)),
      type: "vector_path",
      anchors,
      closed: Boolean(vp.closed),
      fill,
      stroke,
      strokePt,
    };
    const fullVp = raw as VectorPathNode;
    if (fullVp.blendMode) node.blendMode = fullVp.blendMode;
    if (fullVp.scaleX !== undefined) node.scaleX = fullVp.scaleX;
    if (fullVp.scaleY !== undefined) node.scaleY = fullVp.scaleY;
    if (fullVp.skewXDeg !== undefined) node.skewXDeg = fullVp.skewXDeg;
    if (fullVp.skewYDeg !== undefined) node.skewYDeg = fullVp.skewYDeg;
    if (fullVp.fillGradient) node.fillGradient = fullVp.fillGradient;
    if (fullVp.fillPattern) node.fillPattern = fullVp.fillPattern;
    if (fullVp.extraStrokes && fullVp.extraStrokes.length > 0) node.extraStrokes = fullVp.extraStrokes;
    if (fullVp.subpaths && fullVp.subpaths.length > 0) node.subpaths = fullVp.subpaths;
    if (fullVp.fillRule) node.fillRule = fullVp.fillRule;
    if (vp.dash && vp.dash.length > 0) node.dash = vp.dash.filter((v) => v > 0.001).slice(0, 32).map((v) => mm3(v));
    if (vp.lineCap) node.lineCap = vp.lineCap;
    if (vp.lineJoin) node.lineJoin = vp.lineJoin;
    if (vp.markerStart && vp.markerStart !== "none") node.markerStart = vp.markerStart;
    if (vp.markerEnd && vp.markerEnd !== "none") node.markerEnd = vp.markerEnd;
    if (vp.flipX) node.flipX = true;
    if (vp.flipY) node.flipY = true;
    return node;
  }
  if (raw.type === "shape") {
    const sh = raw as ShapeNode;
    const fill = normalizeImportedPaint(sh.fill);
    let stroke = normalizeImportedPaint(sh.stroke);
    let strokePt = Math.max(0, roundAway(sh.strokePt ?? 0.75, 3));
    const w = mm3(Math.max(sh.kind === "line" ? 0 : 0.2, Math.abs(sh.widthMm)));
    const h = mm3(Math.max(sh.kind === "line" ? 0 : 0.2, Math.abs(sh.heightMm)));
    if (sh.kind === "line") {
      if (w === 0 && h === 0) return null;
      if (stroke === null || strokePt <= 0) {
        stroke = "#1A1917";
        strokePt = 0.75;
      }
    } else if (fill === null && !sh.fillGradient && !sh.fillPattern && (stroke === null || strokePt <= 0)) {
      stroke = "#1A1917";
      strokePt = 0.75;
    }
    const maxR = Math.min(w, h) / 2;
    const r = sh.kind === "rect" || sh.kind === "callout" ? mm3(Math.max(0, Math.min(sh.radiusMm ?? 0, maxR))) : 0;
    const node: ShapeNode = {
      ...baseFields,
      originMm: [mm3(sh.originMm[0]), mm3(sh.originMm[1])],
      rotationDeg: roundAway(((((sh.rotationDeg ?? 0) + 180) % 360) + 360) % 360 - 180, 3),
      scale: Math.max(0.001, roundAway(sh.scale ?? 1, 6)),
      type: "shape",
      kind: sh.kind,
      widthMm: w,
      heightMm: h,
      radiusMm: r,
      fill: sh.kind === "line" ? null : fill,
      stroke,
      strokePt,
    };
    if (sh.blendMode) node.blendMode = sh.blendMode;
    if (sh.scaleX !== undefined) node.scaleX = sh.scaleX;
    if (sh.scaleY !== undefined) node.scaleY = sh.scaleY;
    if (sh.skewXDeg !== undefined) node.skewXDeg = sh.skewXDeg;
    if (sh.skewYDeg !== undefined) node.skewYDeg = sh.skewYDeg;
    if (sh.fillGradient) node.fillGradient = sh.fillGradient;
    if (sh.fillPattern) node.fillPattern = sh.fillPattern;
    if (sh.extraStrokes && sh.extraStrokes.length > 0) node.extraStrokes = sh.extraStrokes;
    if (sh.strokeDash) node.strokeDash = sh.strokeDash;
    if (sh.dash && sh.dash.length > 0) node.dash = sh.dash.filter((v) => v > 0.001).slice(0, 32).map((v) => mm3(v));
    if (sh.cornerRadiusMm && sh.cornerRadiusMm > 0) node.cornerRadiusMm = mm3(Math.min(sh.cornerRadiusMm, maxR));
    if (sh.sides) node.sides = Math.max(3, Math.min(64, Math.round(sh.sides)));
    if (sh.innerRadiusRatio) node.innerRadiusRatio = Math.max(0.05, Math.min(0.99, roundAway(sh.innerRadiusRatio, 4)));
    return node;
  }
  if (raw.type === "text") {
    const tx = raw as TextNode;
    const runs = tx.runs
      .filter((r) => r.text && r.text.length > 0)
      .map((r) => ({
        text: r.text,
        bold: Boolean(r.bold),
        italic: Boolean(r.italic),
        baseline: r.baseline ?? ("normal" as const),
        ink: normalizeImportedPaint(r.ink) ?? "#1A1917",
      }));
    if (runs.length === 0) return null;
    const node: TextNode = {
      ...baseFields,
      originMm: [mm3(tx.originMm[0]), mm3(tx.originMm[1])],
      rotationDeg: roundAway(((((tx.rotationDeg ?? 0) + 180) % 360) + 360) % 360 - 180, 3),
      scale: Math.max(0.001, roundAway(tx.scale ?? 1, 6)),
      type: "text",
      runs,
      fontPt: Math.max(2, roundAway(tx.fontPt ?? 7, 3)),
      align: tx.align ?? "left",
    };
    if (tx.blendMode) node.blendMode = tx.blendMode;
    if (tx.scaleX !== undefined) node.scaleX = tx.scaleX;
    if (tx.scaleY !== undefined) node.scaleY = tx.scaleY;
    if (tx.skewXDeg !== undefined) node.skewXDeg = tx.skewXDeg;
    if (tx.skewYDeg !== undefined) node.skewYDeg = tx.skewYDeg;
    if (tx.fontFamily && /^[A-Za-z0-9 _.\-+]{1,64}$/.test(tx.fontFamily) && tx.fontFamily.trim().length > 0) {
      node.fontFamily = tx.fontFamily;
    }
    if (tx.boxWidthMm !== undefined && tx.boxWidthMm > 0) node.boxWidthMm = mm3(tx.boxWidthMm);
    if (tx.lineHeight !== undefined) node.lineHeight = tx.lineHeight;
    if (tx.letterSpacingEm !== undefined) node.letterSpacingEm = tx.letterSpacingEm;
    if (tx.haloHex) node.haloHex = tx.haloHex;
    if (tx.haloPt !== undefined && tx.haloPt > 0) node.haloPt = tx.haloPt;
    if (tx.outlined) node.outlined = true;
    return node;
  }
  if (raw.type === "group") {
    const g = raw as GroupNode;
    return {
      ...baseFields,
      originMm: [mm3(g.originMm[0]), mm3(g.originMm[1])],
      rotationDeg: roundAway(((((g.rotationDeg ?? 0) + 180) % 360) + 360) % 360 - 180, 3),
      scale: Math.max(0.001, roundAway(g.scale ?? 1, 6)),
      type: "group",
      children: g.children.map((cid) => idMap.get(cid) ?? cid),
      panel: g.panel,
    };
  }
  void workDoc;
  return null;
}

function insertImportedNodeTree(
  nodesMap: Record<Id, SceneNode | VectorPathNodeSpec>,
  rootIds: Id[],
  label: string,
  offsetMm: Point = [0, 0],
): Id[] {
  let work = doc();
  const idMap = new Map<string, string>();
  for (const rawId of Object.keys(nodesMap)) {
    const raw = nodesMap[rawId];
    const prefix = raw.type === "vector_path" ? "path" : raw.type === "group" ? "group" : raw.type;
    const fresh = uniqueId(work, prefix);
    idMap.set(rawId, fresh);
    work = { ...work, nodes: { ...work.nodes, [fresh]: raw as SceneNode } };
  }
  const cleanNodes = new Map<Id, SceneNode>();
  for (const raw of Object.values(nodesMap)) {
    const sanitized = sanitizeImportedNode(raw, idMap, work);
    if (sanitized) cleanNodes.set(sanitized.id, sanitized);
  }
  // Prune missing children from groups
  for (const [id, n] of cleanNodes) {
    if (n.type === "group") {
      const validChildren = n.children.filter((cid) => cleanNodes.has(cid));
      cleanNodes.set(id, { ...n, children: validChildren });
    }
  }
  const mappedRoots = rootIds.map((rid) => idMap.get(rid)).filter((id): id is Id => Boolean(id && cleanNodes.has(id)));
  if (mappedRoots.length === 0) return [];
  if (offsetMm[0] !== 0 || offsetMm[1] !== 0) {
    for (const rid of mappedRoots) {
      const rn = cleanNodes.get(rid);
      if (rn && hasPose(rn)) {
        cleanNodes.set(rid, {
          ...rn,
          originMm: [mm3(rn.originMm[0] + offsetMm[0]), mm3(rn.originMm[1] + offsetMm[1])],
        } as SceneNode);
      }
    }
  }
  const d = doc();
  const targetLayer = d.layers.find((l) => !l.locked)?.id ?? d.layers[0].id;
  const edits: Edit[] = [];
  for (const n of cleanNodes.values()) edits.push({ op: "put", node: n });
  edits.push({
    op: "layers",
    layers: d.layers.map((l) => (l.id === targetLayer ? { ...l, roots: [...l.roots, ...mappedRoots] } : l)),
  });
  if (commit(edits, label)) {
    studio.set({ selection: mappedRoots, tool: "select" });
    return mappedRoots;
  }
  return [];
}

async function linkRasterBytesAsPanel(pngBytes: Uint8Array, fileName: string, umPerPx: number | null = null): Promise<boolean> {
  const blob = new Blob([pngBytes as unknown as BlobPart], { type: "image/png" });
  const bmp = await createImageBitmap(blob);
  const px: [number, number] = [bmp.width, bmp.height];
  bmp.close();
  if (px[0] * px[1] > 64e6) {
    toast("Image exceeds the 64-megapixel decode limit.", "error");
    return false;
  }
  const sha = await assets.put(blob);
  const d = doc();
  const panelId = targetPanel();
  const frame = panelId ? (d.nodes[panelId] as Extract<SceneNode, { type: "group" }>).panel!.frame : null;
  const maxW = frame ? frame.w - 4 : 72;
  const maxH = frame ? frame.h - 8 : 60;
  const s = Math.min(maxW / px[0], maxH / px[1]);
  const w = mm3(Math.max(4, px[0] * s));
  const h = mm3(Math.max(4, px[1] * s));
  const origin: Point = frame ? [mm3((frame.w - w) / 2), mm3(6 + (frame.h - 6 - h) / 2)] : placement(w, h).origin;
  const id = uniqueId(d, "image");
  const node: LinkedPanelNode = {
    id,
    name: fileName.replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9_.:-]/g, "_").slice(0, 120) || id,
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    type: "linked_panel",
    sourceId: id,
    widthMm: w,
    heightMm: h,
    originMm: origin,
    rotationDeg: 0,
    scale: 1,
  };
  const source: Source = {
    selector: { app: "local", file: fileName.replace(/[\\/:]/g, "_"), kind: "image", key: id },
    render: { preset: d.journalPreset, widthMm: w, heightMm: h, dpi: 300, format: "png" },
    history: [
      {
        sourceSha256: sha,
        rawInputSha256s: [],
        reproScriptSha256: null,
        appVersion: "local",
        modality: umPerPx ? "fluorescence" : "other",
        audit: null,
        media: { mime: "image/png", sha256: sha, bytes: pngBytes.byteLength, nativePx: px, umPerPx, embeddedBarVerified: false },
      },
    ],
  };
  const ins = insertEdits(d, node, panelId);
  if (commit([{ op: "bind", node, source }, ...ins.slice(1)], `Import ${fileName}`)) {
    studio.set({ selection: [id], tool: "select" });
    toast(`Imported ${fileName} (${px[0]}×${px[1]} px raster panel).`);
    return true;
  }
  return false;
}

async function rasterFileToPngBytes(file: File): Promise<Uint8Array> {
  if (file.type === "image/png" || /\.png$/i.test(file.name)) {
    return new Uint8Array(await file.arrayBuffer());
  }
  const bmp = await createImageBitmap(file);
  const c = document.createElement("canvas");
  c.width = bmp.width;
  c.height = bmp.height;
  const ctx = c.getContext("2d")!;
  ctx.drawImage(bmp, 0, 0);
  bmp.close();
  const pngBlob = await new Promise<Blob>((res, rej) => c.toBlob((b) => (b ? res(b) : rej(new Error("PNG convert failed"))), "image/png"));
  return new Uint8Array(await pngBlob.arrayBuffer());
}

export function importTabularAsEditablePlot(
  text: string,
  fileName: string,
  chartTypeOverride?: PlotChartType,
): boolean {
  const fmt = /\.tsv$/i.test(fileName) ? "tsv" : /\.json$/i.test(fileName) ? "json" : "auto";
  const table = parseTabularData(text, { format: fmt });
  if (table.rowCount === 0 || table.colCount === 0) {
    toast(`No tabular rows detected in ${fileName}.`, "warn");
    return false;
  }
  ensureActiveStudioDoc(fileName.replace(/\.[^.]+$/, ""));
  const headersLower = table.headers.map((h) => h.toLowerCase());
  const numCols = table.columns.filter((c) => c.kind === "numeric").length;
  const inferred: PlotChartType =
    chartTypeOverride ??
    (headersLower.some((h) => /log2|fold|fc|p_?val|fdr|padj/.test(h))
      ? "scatter_volcano"
      : headersLower.some((h) => /dose|conc|time|day|hour|min/.test(h))
        ? "line_dose"
        : numCols >= 4
          ? "heatmap"
          : "bar_sd");
  const w = 78;
  const h = 54;
  const p = placement(w, h);
  const res = buildEditablePlotNodes(table, inferred, p.origin, [w, h], {
    title: fileName.replace(/\.[^.]+$/, ""),
    badgeText: "Data",
  });
  const nodesMap: Record<Id, SceneNode | VectorPathNodeSpec> = {};
  for (const n of res.nodes) nodesMap[n.id] = n;
  const inserted = insertImportedNodeTree(nodesMap, [res.group.id], `Import ${fileName} (${inferred})`);
  if (inserted.length > 0) {
    toast(`Imported ${fileName} (${table.rowCount} rows) as editable ${inferred.replace(/_/g, " ")} plot.`);
    return true;
  }
  return false;
}

export async function pasteIllustratorSvg(svgText: string): Promise<boolean> {
  try {
    const d = doc();
    const parsed = parseIllustratorSvgToNodes(svgText, {
      widthMm: d.artboard.widthMm,
      heightMm: d.artboard.heightMm,
      fitMode: "preserve",
    });
    if (parsed.rootIds.length === 0) {
      return Boolean(await importExternalSvg(svgText, "pasted.svg"));
    }
    const inserted = insertImportedNodeTree(
      parsed.nodes as Record<Id, SceneNode | VectorPathNodeSpec>,
      parsed.rootIds,
      `Paste ${parsed.detectedSourceApp} SVG`,
    );
    if (inserted.length > 0) {
      const appLabel = parsed.detectedSourceApp === "unknown" ? "SVG" : parsed.detectedSourceApp;
      const dpiNote = parsed.detectedDpi ? ` (${parsed.detectedDpi} DPI → exact mm)` : "";
      toast(`Pasted ${inserted.length} editable object${inserted.length === 1 ? "" : "s"} from ${appLabel}${dpiNote}.`);
      return true;
    }
    return false;
  } catch {
    return Boolean(await importExternalSvg(svgText, "pasted.svg"));
  }
}

export async function openFilePayload(file: File, handle: import("../bridge/platform").FileSystemFileHandleLike | null = null) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const detected = detectImportKind(file.name, bytes);

  if (detected.kind === "figsmithz" || (bytes[0] === 0x50 && bytes[1] === 0x4b && bytes[2] === 0x03 && bytes[3] === 0x04)) {
    try {
      const d = await wasmRuntime.openPortable(bytes);
      openDocInNewTab(d, { fileName: file.name, fileHandle: handle, saveState: "opened", reuseIfSameDocId: true });
      markOnboardingDone("start-plate");
      toast(`Opened portable bundle ${file.name} via Rust WASM (100% offline verified).`);
    } catch (e) {
      toast(`Could not open portable bundle: ${(e as Error).message}`, "error");
    }
    return;
  }

  if (detected.kind === "figsmith") {
    try {
      const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
      const d = engine.open(text);
      openDocInNewTab(d, { fileName: file.name, fileHandle: handle, saveState: "opened", reuseIfSameDocId: true });
      markOnboardingDone("start-plate");
      const shas = Object.values(d.provenance).flatMap((s) => s.history.map((h) => h.media.sha256));
      const h = await assets.hydrate([...new Set(shas)]);
      toast(
        h.missing.length || h.mismatched.length
          ? `Opened ${file.name}. ${h.missing.length} media missing, ${h.mismatched.length} quarantined (hash mismatch); geometry kept intact.`
          : `Opened ${file.name}.`,
        h.missing.length || h.mismatched.length ? "warn" : "info",
      );
    } catch (e) {
      toast(`Could not open: ${(e as Error).message}`, "error");
    }
    return;
  }

  if (detected.kind === "svg") {
    const text = new TextDecoder("utf-8").decode(bytes);
    ensureActiveStudioDoc(file.name.replace(/\.svg$/i, "") || "Imported SVG");
    try {
      const parsed = parseIllustratorSvgToNodes(text, {
        widthMm: doc().artboard.widthMm,
        heightMm: doc().artboard.heightMm,
        fitMode: "preserve",
      });
      if (parsed.rootIds.length > 0) {
        const inserted = insertImportedNodeTree(
          parsed.nodes as Record<Id, SceneNode | VectorPathNodeSpec>,
          parsed.rootIds,
          `Import ${file.name}`,
        );
        if (inserted.length > 0) {
          toast(`Imported ${file.name} (${inserted.length} editable vector objects · ${parsed.detectedSourceApp}).`);
          return;
        }
      }
    } catch {
      // Fallback to sanitized icon SVG importer
    }
    await importExternalSvg(text, file.name);
    return;
  }

  if (detected.kind === "ai") {
    ensureActiveStudioDoc(file.name.replace(/\.ai$/i, "") || "Imported Illustrator");
    const res = await extractAdobeAiVectorStream(bytes);
    if (res.ok && res.nodes.length > 0) {
      const nodesMap: Record<Id, VectorPathNodeSpec> = {};
      const rootIds: Id[] = [];
      for (const n of res.nodes) {
        nodesMap[n.id] = n;
        rootIds.push(n.id);
      }
      insertImportedNodeTree(nodesMap, rootIds, `Import ${file.name}`);
      toast(`Imported ${res.nodes.length} vector paths from Adobe Illustrator file ${file.name}.`);
    } else {
      toast(res.error ?? `Could not extract vectors from ${file.name}. Re-save with "Create PDF Compatible File" or SVG.`, "warn");
    }
    return;
  }

  if (detected.kind === "eps") {
    ensureActiveStudioDoc(file.name.replace(/\.eps$/i, "") || "Imported EPS");
    const epsText = new TextDecoder("latin1").decode(bytes);
    const res = parseEpsToNodes(epsText);
    if (res.nodes.length > 0) {
      const nodesMap: Record<Id, SceneNode | VectorPathNodeSpec> = {};
      const rootIds: Id[] = [];
      for (const n of res.nodes) {
        nodesMap[n.id] = n;
        rootIds.push(n.id);
      }
      insertImportedNodeTree(nodesMap, rootIds, `Import ${file.name}`);
      toast(`Imported ${res.nodes.length} vector paths from EPS ${file.name}.`);
    } else {
      toast(`No drawable vector paths found in EPS ${file.name}.`, "warn");
    }
    return;
  }

  if (detected.kind === "pdf") {
    ensureActiveStudioDoc(file.name.replace(/\.pdf$/i, "") || "Imported PDF");
    const idPrefix =
      file.name
        .replace(/\.pdf$/i, "")
        .replace(/[^A-Za-z0-9_-]+/g, "-")
        .replace(/^[^A-Za-z0-9]+/, "")
        .slice(0, 32) || "pdf";
    let vectorErr: string | null = null;
    try {
      const pdfRes = importVectorPdf(bytes, { idPrefix });
      if (pdfRes.nodes.length > 0) {
        const nodesMap: Record<Id, SceneNode> = {};
        const rootIds: Id[] = [];
        for (const n of pdfRes.nodes) {
          nodesMap[n.id] = n;
          rootIds.push(n.id);
        }
        const inserted = insertImportedNodeTree(nodesMap, rootIds, `Import PDF ${file.name}`);
        if (inserted.length > 0) {
          const summary = `Imported ${pdfRes.stats.pathCount} paths & ${pdfRes.stats.textCount} text nodes from ${file.name} (${pdfRes.stats.pageCount} page${pdfRes.stats.pageCount === 1 ? "" : "s"}).`;
          if (pdfRes.stats.warnings.length > 0) {
            toast(`${summary} Note: ${pdfRes.stats.warnings[0]}`, "warn");
          } else {
            toast(summary);
          }
          return;
        }
      }
    } catch (e) {
      vectorErr = e instanceof Error ? e.message : String(e);
    }

    // Fallback: try Adobe AI stream extraction, then inspect metadata for honest guidance.
    const meta = inspectPdfMetadata(bytes);
    const aiRes = await extractAdobeAiVectorStream(bytes);
    if (aiRes.ok && aiRes.nodes.length > 0) {
      const nodesMap: Record<Id, VectorPathNodeSpec> = {};
      const rootIds: Id[] = [];
      for (const n of aiRes.nodes) {
        nodesMap[n.id] = n;
        rootIds.push(n.id);
      }
      insertImportedNodeTree(nodesMap, rootIds, `Import ${file.name}`);
      toast(`Extracted ${aiRes.nodes.length} editable vector paths from PDF (${meta.pageCount} page${meta.pageCount === 1 ? "" : "s"}).`);
    } else if (vectorErr) {
      toast(`PDF vector import fallback: ${vectorErr}`, "warn");
    } else {
      toast(
        `No editable vector nodes found in ${file.name} (${meta.pageCount} page${meta.pageCount === 1 ? "" : "s"}); export to SVG or PNG for raster-only PDFs.`,
        "warn",
      );
    }
    return;
  }

  if (detected.kind === "tiff") {
    ensureActiveStudioDoc(file.name.replace(/\.tiff?$/i, "") || "Imported TIFF");
    try {
      const decoded = decodeTiffToPngDataUrl(bytes);
      await linkRasterBytesAsPanel(decoded.pngBytes, file.name, null);
    } catch (e) {
      toast(`TIFF decode failed: ${(e as Error).message}`, "error");
    }
    return;
  }

  if (detected.kind === "png" || detected.kind === "jpeg" || detected.kind === "webp") {
    ensureActiveStudioDoc(file.name.replace(/\.[^.]+$/, "") || "Imported Image");
    try {
      const pngBytes = await rasterFileToPngBytes(file);
      await linkRasterBytesAsPanel(pngBytes, file.name, null);
    } catch (e) {
      toast(`Image import failed: ${(e as Error).message}`, "error");
    }
    return;
  }

  if (detected.kind === "csv" || detected.kind === "tsv" || detected.kind === "json") {
    const text = new TextDecoder("utf-8").decode(bytes);
    // Check if JSON is actually a .figsmith document
    if (detected.kind === "json" && text.includes('"schemaVersion"') && text.includes("figsmith-v1.0.0")) {
      try {
        const d = engine.open(text);
        openDocInNewTab(d, { fileName: file.name, fileHandle: handle, saveState: "opened", reuseIfSameDocId: true });
        toast(`Opened ${file.name}.`);
        return;
      } catch {
        // fall through to tabular data import
      }
    }
    importTabularAsEditablePlot(text, file.name);
    return;
  }

  // Final fallback: attempt to open as canonical .figsmith JSON
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    const d = engine.open(text);
    openDocInNewTab(d, { fileName: file.name, fileHandle: handle, saveState: "opened", reuseIfSameDocId: true });
    toast(`Opened ${file.name}.`);
  } catch (e) {
    toast(`Unsupported or invalid file (${file.name}): ${(e as Error).message}`, "error");
  }
}

export async function openDocument() {
  const picked = await openFile(
    ".figsmith,.figsmithz,.svg,.ai,.pdf,.eps,.tif,.tiff,.png,.jpg,.jpeg,.webp,.csv,.tsv,.json,application/json,application/zip,image/svg+xml,image/png,image/jpeg,image/webp,image/tiff,text/csv,text/tab-separated-values,application/pdf",
  );
  if (!picked) return;
  await openFilePayload(picked.file, picked.handle);
}

async function saveFigureFile(
  d: FigSmithDocV1,
  blob: Blob,
  name: string,
  kind: "svg" | "png" | "pdf" | "tiff" | "eps" | "pptx" | "jpeg" | "webp",
): Promise<boolean> {
  const attributionMarkdown = buildAttributionMarkdown(d, d.title || "figure");
  const saved = await saveFile(blob, name, kind, null, { attributionMarkdown });
  if (saved.kind === "cancelled") return false;
  // Native saves write the sibling file themselves. A browser picker grants access
  // only to the figure, so send credits to Downloads using the user's chosen name.
  if (attributionMarkdown && (saved.kind === "download" || saved.handle)) {
    downloadBlob(new Blob([attributionMarkdown], { type: "text/markdown" }), `${saved.name}.ATTRIBUTION.md`);
  }
  return true;
}

/** Read XResolution (tag 282) from a standard TIFF header to report actual stepped-down DPI. */
export function readTiffXResolutionDpi(bytes: Uint8Array): number | null {
  if (bytes.byteLength < 8) return null;
  const little = bytes[0] === 0x49 && bytes[1] === 0x49 && bytes[2] === 0x2a && bytes[3] === 0x00;
  const big = bytes[0] === 0x4d && bytes[1] === 0x4d && bytes[2] === 0x00 && bytes[3] === 0x2a;
  if (!little && !big) return null;
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const ifdOffset = view.getUint32(4, little);
  if (ifdOffset + 2 > bytes.byteLength) return null;
  const count = view.getUint16(ifdOffset, little);
  for (let i = 0; i < count; i++) {
    const entry = ifdOffset + 2 + i * 12;
    if (entry + 12 > bytes.byteLength) break;
    const tag = view.getUint16(entry, little);
    const type = view.getUint16(entry + 2, little);
    if (tag === 282 && type === 5) {
      const valOffset = view.getUint32(entry + 8, little);
      if (valOffset + 8 > bytes.byteLength) return null;
      const num = view.getUint32(valOffset, little);
      const den = view.getUint32(valOffset + 4, little);
      if (den > 0) return Math.round(num / den);
    }
  }
  return null;
}

const TIFF_STEP_DOWN_LADDER = [600, 450, 300] as const;

export async function exportFigure(
  format: "svg" | "png" | "pdf" | "tiff",
  dpi?: number,
  transparent = false,
  maxBytes?: number,
): Promise<ExportOutcome> {
  const d = doc();
  const targetDpi = dpi ?? (format === "tiff" ? 600 : 300);
  const base = (studio.get().fileName || d.title).replace(/\.(figsmith|figsmithz)$/, "");
  try {
    let saved: boolean;
    if (format === "pdf") {
      const { bytes } = await wasmRuntime.exportFigure(d, { format: "pdf", dpi: null }, true);
      saved = await saveFigureFile(
        d,
        new Blob([bytes as unknown as BlobPart], { type: "application/pdf" }),
        `${base}.pdf`,
        "pdf",
      );
      if (saved) {
        toast(`Exported Type-42 Vector PDF via Rust krilla (${(bytes.byteLength / 1024).toFixed(1)} KB, editable Arimo + STIX Two Math text).`);
      }
    } else if (format === "tiff") {
      let exported = await wasmRuntime.exportFigure(d, { format: "tiff", dpi: targetDpi }, true);
      let usedDpi = readTiffXResolutionDpi(exported.bytes) ?? targetDpi;
      // PLOS-PACE docs already step down inside Rust (`plos_tiff_step_down`); for other
      // presets invoked with an explicit size cap (e.g. Export Hub's <= 10 MB Auto card),
      // step down cleanly across 600 -> 450 -> 300 DPI so the cap holds universally.
      if (maxBytes && exported.bytes.byteLength > maxBytes) {
        for (const rung of TIFF_STEP_DOWN_LADDER) {
          if (rung >= usedDpi) continue;
          exported = await wasmRuntime.exportFigure(d, { format: "tiff", dpi: rung }, true);
          usedDpi = readTiffXResolutionDpi(exported.bytes) ?? rung;
          if (exported.bytes.byteLength <= maxBytes) break;
        }
      }
      const { bytes } = exported;
      saved = await saveFigureFile(
        d,
        new Blob([bytes as unknown as BlobPart], { type: "image/tiff" }),
        `${base}.tif`,
        "tiff",
      );
      if (saved) {
        toast(`Exported PLOS-PACE LZW TIFF via Rust (${usedDpi} DPI, ${(bytes.byteLength / 1024).toFixed(1)} KB, Predictor=2 RGB8).`);
      }
    } else if (format === "svg") {
      const list = engine.frame(d, mediaFor, studio.get().renderStyle);
      const svg = await exportSvg(d, list);
      saved = await saveFigureFile(
        d,
        new Blob([svg], { type: "image/svg+xml" }),
        `${base}.svg`,
        "svg",
      );
      if (saved) toast(`Exported SVG at ${d.artboard.widthMm} × ${d.artboard.heightMm} mm with embedded credits.`);
    } else {
      const list = engine.frame(d, mediaFor, studio.get().renderStyle);
      const png = await exportPng(d, list, targetDpi, transparent);
      saved = await saveFigureFile(d, png, `${base}.png`, "png");
      if (saved) toast(`Exported PNG at ${targetDpi} DPI (${(png.size / 1024).toFixed(0)} KB, pHYs set).`);
    }
    return { status: saved ? "done" : "cancelled" };
  } catch (e) {
    const text = errorText(e);
    if ((e as { code?: string } | null)?.code === "AUDIT_BLOCKED" || text.includes("AUDIT_BLOCKED")) {
      studio.set({ inspectorOpen: true });
      return failedOutcome(`Publication ${format.toUpperCase()} blocked by Reviewer #2 errors. Review and fix errors in the Inspector.`);
    }
    return failedOutcome(`Export failed: ${text}`);
  }
}

export async function copyCredits(kind: "ledger" | "legend") {
  const d = doc();
  const text = kind === "ledger" ? creditText(d) : legendCredits(d);
  if (!text) return toast("No credits required by placed assets.");
  toast(
    (await copyText(text))
      ? kind === "ledger"
        ? "Credit ledger copied. Copying does not certify compliance."
        : "Figure-legend credit copied."
      : "Clipboard unavailable in this context.",
    "info",
  );
}

export function mediaFor(sourceId: Id): { sha256: string } | null {
  const src = docStore.view.provenance[sourceId];
  const m = src?.history.at(-1)?.media;
  return m && assets.has(m.sha256) ? { sha256: m.sha256 } : null;
}

/** Local image link (Selector app "local", kind "image"): PNG snapshot via explicit file grant. */
export async function linkLocalImage(umPerPx: number | null) {
  const picked = await openFile("image/png");
  if (!picked) return;
  const bytes = await picked.file.arrayBuffer();
  if (new Uint8Array(bytes.slice(0, 4)).join() !== "137,80,78,71") return toast("Only lossless PNG panels can be linked in the browser.", "warn");
  const bmp = await createImageBitmap(new Blob([bytes]));
  const px: [number, number] = [bmp.width, bmp.height];
  bmp.close();
  if (px[0] * px[1] > 64e6) return toast("Image exceeds the 64-megapixel decode limit.", "error");
  const sha = await assets.put(new Blob([bytes], { type: "image/png" }));
  const d = doc();
  const panelId = targetPanel();
  const frame = panelId ? (d.nodes[panelId] as Extract<SceneNode, { type: "group" }>).panel!.frame : null;
  const maxW = frame ? frame.w - 4 : 60,
    maxH = frame ? frame.h - 8 : 60;
  const s = Math.min(maxW / px[0], maxH / px[1]);
  const w = mm3(px[0] * s),
    h = mm3(px[1] * s);
  const origin: Point = frame ? [mm3((frame.w - w) / 2), mm3(6 + (frame.h - 6 - h) / 2)] : placement(w, h).origin;
  const id = uniqueId(d, "image");
  const node: LinkedPanelNode = {
    id,
    name: picked.file.name.replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9_.:-]/g, "_").slice(0, 120) || id,
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    type: "linked_panel",
    sourceId: id,
    widthMm: w,
    heightMm: h,
    originMm: origin,
    rotationDeg: 0,
    scale: 1,
  };
  const source: Source = {
    selector: { app: "local", file: picked.file.name.replace(/[\\/:]/g, "_"), kind: "image", key: id },
    render: { preset: d.journalPreset, widthMm: w, heightMm: h, dpi: 300, format: "png" },
    history: [
      {
        sourceSha256: sha,
        rawInputSha256s: [],
        reproScriptSha256: null,
        appVersion: "local",
        modality: umPerPx ? "fluorescence" : "other",
        audit: null,
        media: { mime: "image/png", sha256: sha, bytes: bytes.byteLength, nativePx: px, umPerPx, embeddedBarVerified: false },
      },
    ],
  };
  const ins = insertEdits(d, node, panelId);
  if (commit([{ op: "bind", node, source }, ...ins.slice(1)], `Link ${picked.file.name}`)) {
    studio.set({ selection: [id] });
    toast(`Linked ${px[0]}×${px[1]} px PNG (sha256 ${sha.slice(0, 10)}…). Bytes stay in the local cache, never inside the .figsmith JSON.`);
  }
}

export function refreshLinkedPanels(): { nodeId: Id; state: "cached" | "missing" }[] {
  const d = doc();
  const out: { nodeId: Id; state: "cached" | "missing" }[] = [];
  for (const n of Object.values(d.nodes).sort((a, b) => (a.id < b.id ? -1 : 1))) {
    const sid = n.type === "linked_panel" ? n.sourceId : n.type === "microplate" ? n.sourceId : null;
    if (!sid) continue;
    const m = d.provenance[sid]?.history.at(-1)?.media;
    out.push({ nodeId: n.id, state: m && (m.mime === "application/json" || assets.has(m.sha256)) ? "cached" : "missing" });
  }
  const missing = out.filter((o) => o.state === "missing").length;
  toast(
    out.length
      ? `Refresh All: ${out.length - missing} cached, ${missing} missing. Live/CLI tiers need FigSmith Desktop.`
      : "No linked panels in this figure.",
    missing ? "warn" : "info",
  );
  return out;
}

export function placeIconById(id: string) {
  const icon = iconById(id);
  if (icon) placeIcon(icon);
}

// ---------------- Two-Way External SVG Import (Illustrator / Artcraft / Inkscape) ----------------
export async function importExternalSvg(
  svgText: string,
  filename?: string,
  at?: { origin: Point; parent: Id | null },
): Promise<IconNode | null> {
  try {
    const { icon, sanitizedSvg, defaultWidthMm } = await buildImportedSvgIcon(svgText, filename);
    registerCustomSvgIcon(icon, sanitizedSvg);
    const d = doc();
    const widthMm = mm3(defaultWidthMm);
    const heightMm = (widthMm * icon.viewBox[1]) / icon.viewBox[0];
    const p = at ?? placement(widthMm, heightMm);
    const node: IconNode = { ...makeIcon(d, icon, p.origin, widthMm), style: "original" };
    if (commit(insertEdits(d, node, p.parent), `Import SVG (${icon.title})`)) {
      studio.set({ selection: [node.id], tool: "select" });
      toast(`Imported “${icon.title}” as editable vector SVG (Original Artist style; toggle Studio Harmonized anytime).`);
      return node;
    }
    return null;
  } catch (e) {
    toast(`SVG import rejected: ${(e as Error).message}`, "error");
    return null;
  }
}

export async function importSvgFile(): Promise<IconNode | null> {
  const picked = await openFile(".svg,image/svg+xml");
  if (!picked) return null;
  const text = await picked.file.text();
  return importExternalSvg(text, picked.file.name);
}

// ---------------- Illustrator Canvas Ergonomics: Group / Ungroup, Z-Order, Align & Distribute ----------------
export type ArrangeDir = "forward" | "backward" | "front" | "back";
export type AlignAction =
  | "left"
  | "center-x"
  | "right"
  | "top"
  | "center-y"
  | "bottom"
  | "distribute-h"
  | "distribute-v";

export function groupSelection(): GroupNode | null {
  const d = doc();
  const pm = parentMap(d);
  const sel = [...new Set(studio.get().selection)].filter((id) => {
    const n = d.nodes[id];
    return n && !n.locked && !(n.type === "group" && n.panel !== null);
  });
  if (sel.length < 2) {
    toast("Select at least 2 unlocked objects to group.", "warn");
    return null;
  }
  const firstMeta = pm.get(sel[0]);
  if (!firstMeta) return null;
  const parentId = firstMeta.parent;
  const layerId = firstMeta.layer;
  if (!sel.every((id) => pm.get(id)?.parent === parentId && pm.get(id)?.layer === layerId)) {
    toast("Grouped objects must belong to the same layer or panel.", "warn");
    return null;
  }

  const siblingList = parentId
    ? (d.nodes[parentId] as GroupNode).children
    : d.layers.find((l) => l.id === layerId)?.roots ?? [];
  const selSet = new Set(sel);
  const orderedChildren = siblingList.filter((id) => selSet.has(id));
  if (orderedChildren.length < 2) return null;

  const posedChildren = orderedChildren.map((id) => d.nodes[id]).filter(hasPose);
  const gx = posedChildren.length ? mm3(Math.min(...posedChildren.map((n) => n.originMm[0]))) : 0;
  const gy = posedChildren.length ? mm3(Math.min(...posedChildren.map((n) => n.originMm[1]))) : 0;

  const groupId = uniqueId(d, "group");
  const group: GroupNode = {
    id: groupId,
    name: groupId,
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [gx, gy],
    rotationDeg: 0,
    scale: 1,
    type: "group",
    children: orderedChildren,
    panel: null,
  };

  const edits: Edit[] = [];
  for (const child of posedChildren) {
    edits.push({
      op: "put",
      node: {
        ...child,
        originMm: [mm3(child.originMm[0] - gx), mm3(child.originMm[1] - gy)],
      } as SceneNode,
    });
  }
  edits.push({ op: "put", node: group });

  const firstIdx = siblingList.findIndex((id) => selSet.has(id));
  const nextSiblings = siblingList.filter((id) => !selSet.has(id));
  nextSiblings.splice(firstIdx, 0, groupId);

  if (parentId) {
    const parentGroup = d.nodes[parentId] as GroupNode;
    edits.push({ op: "put", node: { ...parentGroup, children: nextSiblings } });
  } else {
    edits.push({
      op: "layers",
      layers: d.layers.map((l) => (l.id === layerId ? { ...l, roots: nextSiblings } : l)),
    });
  }

  if (commit(edits, `Group ${orderedChildren.length} objects`)) {
    studio.set({ selection: [groupId] });
    return group;
  }
  return null;
}

export function ungroupSelection(): Id[] {
  const d = doc();
  const pm = parentMap(d);
  const candidateGroups = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter((n): n is GroupNode => !!n && n.type === "group" && n.panel === null && !n.locked);

  const guardedSymbol = candidateGroups.filter((g) => g.symbolRef !== undefined);
  const guardedRepeat = candidateGroups.filter((g) => g.repeat !== undefined);
  const groups = candidateGroups.filter((g) => g.symbolRef === undefined && g.repeat === undefined);

  if (!groups.length) {
    if (guardedSymbol.length > 0 && guardedRepeat.length > 0) {
      toast("Detach symbol and clear repeat before ungrouping.", "warn");
    } else if (guardedSymbol.length > 0) {
      toast("Symbol instances cannot be ungrouped directly — use Detach Symbol first.", "warn");
    } else if (guardedRepeat.length > 0) {
      toast("Repeat groups cannot be ungrouped directly — use Clear Repeat first.", "warn");
    } else {
      toast("Select a group to ungroup (panel frames cannot be ungrouped).", "warn");
    }
    return [];
  }
  if (guardedSymbol.length > 0 || guardedRepeat.length > 0) {
    toast("Skipped symbol/repeat groups (detach symbol or clear repeat first).", "warn");
  }

  const edits: Edit[] = [];
  const released: Id[] = [];
  const layers = d.layers.map((l) => ({ ...l, roots: [...l.roots] }));
  const parentGroups = new Map<Id, GroupNode>();

  for (const g of groups) {
    const meta = pm.get(g.id);
    if (!meta) continue;
    const gm = poseMatrix(g);
    const gScale = g.scale;
    const gRot = g.rotationDeg;

    edits.push({ op: "remove", nodeId: g.id });

    for (const cid of g.children) {
      const child = d.nodes[cid];
      if (!child) continue;
      released.push(cid);
      if (hasPose(child)) {
        const nextOrigin = applyMat(gm, child.originMm);
        const rawRot = ((((child.rotationDeg + gRot + 180) % 360) + 360) % 360) - 180;
        const rot = roundAway(rawRot >= 180 ? rawRot - 360 : rawRot, 3);
        edits.push({
          op: "put",
          node: {
            ...child,
            originMm: [mm3(nextOrigin[0]), mm3(nextOrigin[1])],
            rotationDeg: rot,
            scale: roundAway(child.scale * gScale, 6),
          } as SceneNode,
        });
      }
    }

    if (meta.parent) {
      const pg = parentGroups.get(meta.parent) ?? { ...(d.nodes[meta.parent] as GroupNode) };
      const idx = pg.children.indexOf(g.id);
      const next = [...pg.children];
      if (idx >= 0) next.splice(idx, 1, ...g.children);
      else next.push(...g.children);
      parentGroups.set(meta.parent, { ...pg, children: next });
    } else {
      const layer = layers.find((l) => l.id === meta.layer);
      if (layer) {
        const idx = layer.roots.indexOf(g.id);
        if (idx >= 0) layer.roots.splice(idx, 1, ...g.children);
        else layer.roots.push(...g.children);
      }
    }
  }

  for (const pg of parentGroups.values()) edits.push({ op: "put", node: pg });
  if (groups.some((g) => !pm.get(g.id)?.parent)) edits.push({ op: "layers", layers });

  if (commit(edits, `Ungroup ${groups.length} group${groups.length === 1 ? "" : "s"}`)) {
    studio.set({ selection: released });
    return released;
  }
  return [];
}

function reorderList(list: Id[], selected: Set<Id>, dir: ArrangeDir): Id[] {
  const arr = [...list];
  if (dir === "front") {
    return [...arr.filter((id) => !selected.has(id)), ...arr.filter((id) => selected.has(id))];
  }
  if (dir === "back") {
    return [...arr.filter((id) => selected.has(id)), ...arr.filter((id) => !selected.has(id))];
  }
  if (dir === "forward") {
    for (let i = arr.length - 2; i >= 0; i--) {
      if (selected.has(arr[i]) && !selected.has(arr[i + 1])) {
        [arr[i], arr[i + 1]] = [arr[i + 1], arr[i]];
      }
    }
    return arr;
  }
  // backward
  for (let i = 1; i < arr.length; i++) {
    if (selected.has(arr[i]) && !selected.has(arr[i - 1])) {
      [arr[i - 1], arr[i]] = [arr[i], arr[i - 1]];
    }
  }
  return arr;
}

export function arrangeSelection(dir: ArrangeDir): boolean {
  const d = doc();
  const pm = parentMap(d);
  const sel = [...new Set(studio.get().selection)].filter((id) => d.nodes[id] && !d.nodes[id].locked);
  if (!sel.length) return false;
  const firstMeta = pm.get(sel[0]);
  if (!firstMeta) return false;
  const parentId = firstMeta.parent;
  const layerId = firstMeta.layer;
  const sameParent = sel.filter((id) => pm.get(id)?.parent === parentId && pm.get(id)?.layer === layerId);
  const selSet = new Set(sameParent);

  const label =
    dir === "front" ? "Bring to Front" : dir === "back" ? "Send to Back" : dir === "forward" ? "Bring Forward" : "Send Backward";

  if (parentId) {
    const pg = d.nodes[parentId] as GroupNode;
    const next = reorderList(pg.children, selSet, dir);
    if (next.every((id, i) => id === pg.children[i])) return false;
    return commit([{ op: "put", node: { ...pg, children: next } }], label);
  }
  const layer = d.layers.find((l) => l.id === layerId);
  if (!layer) return false;
  const next = reorderList(layer.roots, selSet, dir);
  if (next.every((id, i) => id === layer.roots[i])) return false;
  return commit(
    [{ op: "layers", layers: d.layers.map((l) => (l.id === layerId ? { ...l, roots: next } : l)) }],
    label,
  );
}

export function alignSelection(action: AlignAction): boolean {
  const d = doc();
  const pm = parentMap(d);
  const ids = studio.get().selection;
  const isDist = action.startsWith("distribute");
  if (ids.length < (isDist ? 3 : 1)) return false;
  const firstParent = pm.get(ids[0])?.parent ?? null;
  const items = ids
    .map((id) => ({ n: d.nodes[id], b: worldBounds(d, id, pm) }))
    .filter((x) => x.n && hasPose(x.n) && !x.n.locked && x.b && (pm.get(x.n.id)?.parent ?? null) === firstParent) as {
    n: Extract<SceneNode, { originMm: unknown }>;
    b: NonNullable<ReturnType<typeof worldBounds>>;
  }[];
  if (items.length < (isDist ? 3 : 1)) return false;

  // §3: Align to common parent for one object or selection bounds for many.
  let u: { x0: number; y0: number; x1: number; y1: number };
  if (items.length === 1 && !isDist) {
    if (firstParent) {
      const pb = worldBounds(d, firstParent, pm);
      u = pb ? { x0: pb.x, y0: pb.y, x1: pb.x + pb.w, y1: pb.y + pb.h } : { x0: 0, y0: 0, x1: d.artboard.widthMm, y1: d.artboard.heightMm };
    } else {
      u = { x0: 0, y0: 0, x1: d.artboard.widthMm, y1: d.artboard.heightMm };
    }
  } else {
    u = items.reduce(
      (a, x) => ({
        x0: Math.min(a.x0, x.b.x),
        y0: Math.min(a.y0, x.b.y),
        x1: Math.max(a.x1, x.b.x + x.b.w),
        y1: Math.max(a.y1, x.b.y + x.b.h),
      }),
      { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity },
    );
  }
  const shift = (x: (typeof items)[0], dx: number, dy: number): Edit => ({
    op: "put",
    node: { ...x.n, originMm: [mm3(x.n.originMm[0] + dx), mm3(x.n.originMm[1] + dy)] } as SceneNode,
  });

  let edits: Edit[];
  if (action === "distribute-h" || action === "distribute-v") {
    const h = action === "distribute-h";
    const sorted = [...items].sort((a, b) => (h ? a.b.x - b.b.x : a.b.y - b.b.y) || (a.n.id < b.n.id ? -1 : 1));
    const total = sorted.reduce((s, x) => s + (h ? x.b.w : x.b.h), 0);
    const gap = ((h ? u.x1 - u.x0 : u.y1 - u.y0) - total) / (sorted.length - 1);
    if (gap < 0) return false;
    let cur = h ? u.x0 : u.y0;
    edits = sorted.map((x) => {
      const e = h ? shift(x, cur - x.b.x, 0) : shift(x, 0, cur - x.b.y);
      cur += (h ? x.b.w : x.b.h) + gap;
      return e;
    });
  } else {
    edits = items.map((x) => {
      switch (action) {
        case "left":
          return shift(x, u.x0 - x.b.x, 0);
        case "right":
          return shift(x, u.x1 - (x.b.x + x.b.w), 0);
        case "center-x":
          return shift(x, (u.x0 + u.x1) / 2 - (x.b.x + x.b.w / 2), 0);
        case "top":
          return shift(x, 0, u.y0 - x.b.y);
        case "bottom":
          return shift(x, 0, u.y1 - (x.b.y + x.b.h));
        default:
          return shift(x, 0, (u.y0 + u.y1) / 2 - (x.b.y + x.b.h / 2));
      }
    });
  }
  return commit(edits, `Align ${action}`);
}

/** Deep-duplicate any node (including groups & internal connectors) with fresh IDs and remapped links (§3 Layers). */
export function duplicateNodeById(sourceId: Id): Id | null {
  const d = doc();
  const root = d.nodes[sourceId];
  if (!root || root.type === "linked_panel" || root.type === "connector" || root.type === "scale_bar") return null;
  const pm = parentMap(d);
  const parentId = pm.get(sourceId)?.parent ?? null;
  const idMap = new Map<Id, Id>();
  let work = d;

  const allocId = (n: SceneNode): Id => {
    const prefix = n.type === "icon" ? "icon" : n.type === "group" && n.panel ? "panel" : n.type.replace(/_/g, "-");
    const nid = uniqueId(work, prefix);
    work = { ...work, nodes: { ...work.nodes, [nid]: n } };
    idMap.set(n.id, nid);
    return nid;
  };

  const collectTree = (id: Id): SceneNode[] => {
    const n = d.nodes[id];
    if (!n) return [];
    const list: SceneNode[] = [n];
    if (n.type === "group") {
      for (const cid of n.children) list.push(...collectTree(cid));
    }
    return list;
  };

  const tree = collectTree(sourceId);
  for (const n of tree) allocId(n);

  const edits: Edit[] = [];
  for (const n of tree) {
    const nid = idMap.get(n.id)!;
    const isRoot = n.id === sourceId;
    let copy: SceneNode = { ...n, id: nid, name: `${n.name} copy` };
    if (hasPose(copy) && isRoot) {
      copy = { ...copy, originMm: [mm3(copy.originMm[0] + 4), mm3(copy.originMm[1] + 4)] };
    }
    if (copy.type === "group") {
      copy = { ...copy, children: copy.children.map((c) => idMap.get(c) ?? c) };
    } else if (copy.type === "connector") {
      copy = {
        ...copy,
        from: { ...copy.from, nodeId: idMap.get(copy.from.nodeId) ?? copy.from.nodeId },
        to: { ...copy.to, nodeId: idMap.get(copy.to.nodeId) ?? copy.to.nodeId },
      };
    } else if (copy.type === "parametric_membrane") {
      copy = {
        ...copy,
        docks: copy.docks
          .filter((dk) => idMap.has(dk.iconId))
          .map((dk) => ({ ...dk, iconId: idMap.get(dk.iconId)! })),
      };
    }
    edits.push({ op: "put", node: copy });
  }

  const newRootId = idMap.get(sourceId)!;
  if (parentId) {
    const pg = d.nodes[parentId] as GroupNode;
    edits.push({ op: "put", node: { ...pg, children: [...pg.children, newRootId] } });
  } else {
    const layerId = pm.get(sourceId)?.layer ?? d.layers[0].id;
    edits.push({
      op: "layers",
      layers: d.layers.map((l) => (l.id === layerId ? { ...l, roots: [...l.roots, newRootId] } : l)),
    });
  }

  if (commit(edits, `Duplicate ${root.name}`)) {
    studio.set({ selection: [newRootId] });
    return newRootId;
  }
  return null;
}

/** Reorder a node within its parent container (frontmost-first UI passes target back-to-front index or relative visual step). */
export function moveNodeVisualOrder(nodeId: Id, visualDelta: -1 | 1): boolean {
  // Visual list is frontmost-first, so moving UP visually (visualDelta = -1) means moving FORWARD (+1) in back-to-front array.
  const d = doc();
  const pm = parentMap(d);
  const meta = pm.get(nodeId);
  if (!meta) return false;
  const delta = -visualDelta;
  if (meta.parent) {
    const pg = d.nodes[meta.parent] as GroupNode;
    const arr = [...pg.children];
    const i = arr.indexOf(nodeId);
    const j = i + delta;
    if (i < 0 || j < 0 || j >= arr.length) return false;
    [arr[i], arr[j]] = [arr[j], arr[i]];
    return commit([{ op: "put", node: { ...pg, children: arr } }], "Reorder layer");
  }
  const layer = d.layers.find((l) => l.id === meta.layer);
  if (!layer) return false;
  const arr = [...layer.roots];
  const i = arr.indexOf(nodeId);
  const j = i + delta;
  if (i < 0 || j < 0 || j >= arr.length) return false;
  [arr[i], arr[j]] = [arr[j], arr[i]];
  return commit(
    [{ op: "layers", layers: d.layers.map((l) => (l.id === meta.layer ? { ...l, roots: arr } : l)) }],
    "Reorder layer",
  );
}

export function reorderNodeWithinParent(dragId: Id, targetId: Id): boolean {
  if (dragId === targetId) return false;
  const d = doc();
  const pm = parentMap(d);
  const mDrag = pm.get(dragId);
  const mTarget = pm.get(targetId);
  if (!mDrag || !mTarget || mDrag.parent !== mTarget.parent || mDrag.layer !== mTarget.layer) return false;
  const moveArr = (src: Id[]) => {
    const arr = src.filter((id) => id !== dragId);
    const tIdx = arr.indexOf(targetId);
    if (tIdx < 0) return src;
    arr.splice(tIdx, 0, dragId);
    return arr;
  };
  if (mDrag.parent) {
    const pg = d.nodes[mDrag.parent] as GroupNode;
    return commit([{ op: "put", node: { ...pg, children: moveArr(pg.children) } }], "Reorder layer");
  }
  return commit(
    [{ op: "layers", layers: d.layers.map((l) => (l.id === mDrag.layer ? { ...l, roots: moveArr(l.roots) } : l)) }],
    "Reorder layer",
  );
}

/** Insert a scientific symbol (including rich subscript runs like CO₂ / IC₅₀) into a text node. */
export function insertScientificSymbol(nodeId: Id, symbol: string): boolean {
  const d = doc();
  const n = d.nodes[nodeId];
  if (!n || n.type !== "text" || n.locked) return false;
  const last = n.runs[n.runs.length - 1] ?? { text: "", bold: false, italic: false, baseline: "normal" as const, ink: "#233044" };
  const makeRun = (text: string, baseline: "normal" | "sub" | "super" = "normal") => ({
    text,
    bold: last.bold,
    italic: last.italic,
    baseline,
    ink: last.ink,
  });
  let appended: typeof n.runs;
  if (symbol === "CO₂") {
    appended = [makeRun("CO", "normal"), makeRun("2", "sub")];
  } else if (symbol === "IC₅₀") {
    appended = [makeRun("IC", "normal"), makeRun("50", "sub")];
  } else {
    appended = [makeRun(symbol, "normal")];
  }
  const merged = [...n.runs];
  for (const r of appended) {
    const tail = merged[merged.length - 1];
    if (tail && tail.bold === r.bold && tail.italic === r.italic && tail.baseline === r.baseline && tail.ink === r.ink) {
      merged[merged.length - 1] = { ...tail, text: tail.text + r.text };
    } else {
      merged.push(r);
    }
  }
  return commit([{ op: "put", node: { ...n, runs: merged } }], `Insert ${symbol}`);
}

export const dirtyLabel = () => (docStore.dirty ? "Edited" : "Saved");
export { env };

// ---------------- Millimeter Artboard Guides ----------------
export function addArtboardGuide(guide: ArtboardGuide): boolean {
  const d = doc();
  const nextGuides = [...(d.artboard.guides ?? []).filter((g) => g.id !== guide.id), { ...guide, posMm: mm3(guide.posMm) }];
  return commit([{ op: "layout", preset: d.journalPreset, artboard: { ...d.artboard, guides: nextGuides } }], "Add guide");
}

export function updateArtboardGuide(id: string, posMm: number): boolean {
  const d = doc();
  const cur = d.artboard.guides ?? [];
  const nextGuides = cur.map((g) => (g.id === id ? { ...g, posMm: mm3(posMm) } : g));
  return commit([{ op: "layout", preset: d.journalPreset, artboard: { ...d.artboard, guides: nextGuides } }], "Move guide");
}

export function removeArtboardGuide(id: string): boolean {
  const d = doc();
  const nextGuides = (d.artboard.guides ?? []).filter((g) => g.id !== id);
  const nextAb = { ...d.artboard };
  if (nextGuides.length > 0) nextAb.guides = nextGuides;
  else delete nextAb.guides;
  return commit([{ op: "layout", preset: d.journalPreset, artboard: nextAb }], "Remove guide");
}

// ---------------- Vector Path Commit, Flip, Rotate, Shape->Path & Pathfinder ----------------
export function commitVectorPath(spec: VectorPathNodeSpec, parentId: Id | null = null): VectorPathNode | null {
  const d = doc();
  const node = makeVectorPath(d, spec.originMm, spec.anchors, {
    name: spec.name,
    closed: spec.closed,
    fill: (spec.fill as Paint | null) ?? null,
    stroke: (spec.stroke as Paint | null) ?? "stroke",
    strokePt: spec.strokePt,
    dash: spec.dash,
    lineCap: spec.lineCap,
    lineJoin: spec.lineJoin,
    markerStart: spec.markerStart,
    markerEnd: spec.markerEnd,
  });
  if (commit(insertEdits(d, node, parentId), `Draw ${node.name}`)) {
    markOnboardingDone("draw-vector-bio");
    studio.set({ selection: [node.id] });
    return node;
  }
  return null;
}

export function flipSelection(axis: "x" | "y"): boolean {
  const d = doc();
  const edits: Edit[] = [];
  for (const id of studio.get().selection) {
    const n = d.nodes[id];
    if (!n || !hasPose(n) || n.locked) continue;
    const next = axis === "x" ? { ...n, flipX: !n.flipX } : { ...n, flipY: !n.flipY };
    edits.push({ op: "put", node: next as SceneNode });
  }
  return commit(edits, axis === "x" ? "Flip Horizontal" : "Flip Vertical");
}

export function rotateSelectionBy(deltaDeg: -90 | 90): boolean {
  const d = doc();
  const edits: Edit[] = [];
  for (const id of studio.get().selection) {
    const n = d.nodes[id];
    if (!n || !hasPose(n) || n.locked || (n.type === "group" && n.panel)) continue;
    let deg = n.rotationDeg + deltaDeg;
    deg = roundAway(((((deg + 180) % 360) + 360) % 360) - 180, 3);
    if (deg >= 180) deg -= 360;
    edits.push({ op: "put", node: { ...n, rotationDeg: deg } as SceneNode });
  }
  return commit(edits, deltaDeg > 0 ? "Rotate +90°" : "Rotate −90°");
}

export function alignSelectionTo(action: AlignAction, reference: "selection" | "artboard"): boolean {
  if (reference === "selection") return alignSelection(action);
  const d = doc();
  const pm = parentMap(d);
  const ids = studio.get().selection;
  const items = ids
    .map((id) => ({ n: d.nodes[id], b: worldBounds(d, id, pm) }))
    .filter((x) => x.n && hasPose(x.n) && !x.n.locked && x.b) as {
    n: Extract<SceneNode, { originMm: unknown }>;
    b: NonNullable<ReturnType<typeof worldBounds>>;
  }[];
  if (!items.length) return false;
  if (action === "distribute-h" || action === "distribute-v") return alignSelection(action);
  const u = { x0: 0, y0: 0, x1: d.artboard.widthMm, y1: d.artboard.heightMm };
  const shift = (x: (typeof items)[0], dx: number, dy: number): Edit => ({
    op: "put",
    node: { ...x.n, originMm: [mm3(x.n.originMm[0] + dx), mm3(x.n.originMm[1] + dy)] } as SceneNode,
  });
  const edits = items.map((x) => {
    switch (action) {
      case "left":
        return shift(x, u.x0 - x.b.x, 0);
      case "right":
        return shift(x, u.x1 - (x.b.x + x.b.w), 0);
      case "center-x":
        return shift(x, (u.x0 + u.x1) / 2 - (x.b.x + x.b.w / 2), 0);
      case "top":
        return shift(x, 0, u.y0 - x.b.y);
      case "bottom":
        return shift(x, 0, u.y1 - (x.b.y + x.b.h));
      default:
        return shift(x, 0, (u.y0 + u.y1) / 2 - (x.b.y + x.b.h / 2));
    }
  });
  return commit(edits, `Align ${action} to Artboard`);
}

function shapeToLocalAnchors(n: ShapeNode): { anchors: PathAnchor[]; closed: boolean } {
  const r = n.cornerRadiusMm ?? n.radiusMm;
  switch (n.kind) {
    case "rect":
      return { anchors: r > 0 ? buildRoundedRectPath(n.widthMm, n.heightMm, r) : buildRectPath(n.widthMm, n.heightMm), closed: true };
    case "ellipse":
      return { anchors: buildEllipsePath(n.widthMm, n.heightMm), closed: true };
    case "polygon":
      return { anchors: buildPolygonPath(n.sides ?? 6, n.widthMm, n.heightMm), closed: true };
    case "star":
      return { anchors: buildStarPath(n.sides ?? 5, n.innerRadiusRatio ?? 0.45, n.widthMm, n.heightMm), closed: true };
    case "callout":
      return { anchors: buildCalloutPath(n.widthMm, n.heightMm, r > 0 ? r : 2.5), closed: true };
    case "bracket":
      return { anchors: buildBracketPath("curly", n.widthMm, n.heightMm), closed: false };
    case "line":
      return { anchors: [{ x: 0, y: 0, smooth: false }, { x: mm3(n.widthMm), y: mm3(n.heightMm), smooth: false }], closed: false };
  }
}

export function convertSelectionToPath(): Id[] {
  const d = doc();
  const pm = parentMap(d);
  const edits: Edit[] = [];
  const nextSel: Id[] = [];
  let work = d;
  for (const id of studio.get().selection) {
    const n = d.nodes[id];
    if (!n || n.type !== "shape" || n.locked) continue;
    const { anchors, closed } = shapeToLocalAnchors(n);
    const vp = makeVectorPath(work, n.originMm, anchors, {
      name: `${n.name} path`,
      closed,
      fill: n.kind === "line" || n.kind === "bracket" ? null : n.fill,
      stroke: n.stroke,
      strokePt: n.strokePt,
      dash: n.dash,
    });
    vp.rotationDeg = n.rotationDeg;
    vp.scale = n.scale;
    vp.opacity = n.opacity;
    if (n.flipX) vp.flipX = true;
    if (n.flipY) vp.flipY = true;
    work = { ...work, nodes: { ...work.nodes, [vp.id]: vp } };
    const meta = pm.get(id);
    edits.push({ op: "put", node: vp });
    if (meta?.parent) {
      const pg = d.nodes[meta.parent] as GroupNode;
      edits.push({ op: "put", node: { ...pg, children: pg.children.map((c) => (c === id ? vp.id : c)) } });
    } else if (meta) {
      edits.push({
        op: "layers",
        layers: d.layers.map((l) => (l.id === meta.layer ? { ...l, roots: l.roots.map((r) => (r === id ? vp.id : r)) } : l)),
      });
    }
    edits.push({ op: "remove", nodeId: id });
    nextSel.push(vp.id);
  }
  if (nextSel.length && commit(edits, "Convert to Vector Path")) {
    studio.set({ selection: nextSel, tool: "direct-select" });
    toast("Converted shape to editable cubic Bézier path (Direct Select A).");
  }
  return nextSel;
}

export function applyPathfinder(op: BooleanOp): Id | null {
  const d = doc();
  const pm = parentMap(d);
  const selNodes = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter((n): n is VectorPathNode | ShapeNode => Boolean(n && !n.locked && (n.type === "vector_path" || n.type === "shape")));
  if (selNodes.length < 2) {
    toast("Select at least 2 shapes or vector paths for Pathfinder boolean operations.", "warn");
    return null;
  }
  const toWorldAnchors = (n: VectorPathNode | ShapeNode): PathAnchor[] => {
    const raw = n.type === "vector_path" ? n.anchors : shapeToLocalAnchors(n).anchors;
    const m = poseMatrix(n);
    return raw.map((a) => {
      const p = applyMat(m, [a.x, a.y]);
      const out: PathAnchor = { x: mm3(p[0]), y: mm3(p[1]), smooth: a.smooth };
      if (a.inX !== undefined && a.inY !== undefined) {
        const inp = applyMat(m, [a.inX, a.inY]);
        out.inX = mm3(inp[0]);
        out.inY = mm3(inp[1]);
      }
      if (a.outX !== undefined && a.outY !== undefined) {
        const outp = applyMat(m, [a.outX, a.outY]);
        out.outX = mm3(outp[0]);
        out.outY = mm3(outp[1]);
      }
      return out;
    });
  };
  let acc = toWorldAnchors(selNodes[0]);
  for (let i = 1; i < selNodes.length; i++) {
    acc = booleanPaths(acc, toWorldAnchors(selNodes[i]), op);
    if (acc.length < 2) break;
  }
  if (acc.length < 2) {
    toast(`Pathfinder ${op} produced an empty region.`, "warn");
    return null;
  }
  const b = pathBoundsMm(acc, true);
  const localAnchors = acc.map((a) => ({
    x: mm3(a.x - b.x),
    y: mm3(a.y - b.y),
    ...(a.inX !== undefined && a.inY !== undefined ? { inX: mm3(a.inX - b.x), inY: mm3(a.inY - b.y) } : {}),
    ...(a.outX !== undefined && a.outY !== undefined ? { outX: mm3(a.outX - b.x), outY: mm3(a.outY - b.y) } : {}),
    ...(a.smooth !== undefined ? { smooth: a.smooth } : {}),
  }));
  const first = selNodes[0];
  const resultNode = makeVectorPath(d, [mm3(b.x), mm3(b.y)], localAnchors, {
    name: `Pathfinder ${op}`,
    closed: true,
    fill: first.fill ?? "#DE7454",
    stroke: first.stroke ?? "stroke",
    strokePt: first.strokePt || 0.75,
  });
  const parentId = pm.get(first.id)?.parent ?? null;
  const ins = insertEdits(d, resultNode, parentId);
  const edits: Edit[] = [...ins, ...selNodes.map((n) => ({ op: "remove" as const, nodeId: n.id }))];
  if (commit(edits, `Pathfinder ${op}`)) {
    studio.set({ selection: [resultNode.id], tool: "select" });
    toast(`Pathfinder ${op} complete.`);
    return resultNode.id;
  }
  return null;
}

// ---------------- Break Apart / Expand, Release Compound Path & Embed ----------------
function bytesToBase64(bytes: Uint8Array): string {
  if (typeof btoa === "function") {
    let bin = "";
    for (let i = 0; i < bytes.length; i += 0x8000) {
      bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    }
    return btoa(bin);
  }
  const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  let out = "";
  for (let i = 0; i < bytes.length; i += 3) {
    const b0 = bytes[i];
    const b1 = i + 1 < bytes.length ? bytes[i + 1] : 0;
    const b2 = i + 2 < bytes.length ? bytes[i + 2] : 0;
    out += chars[b0 >> 2];
    out += chars[((b0 & 3) << 4) | (b1 >> 4)];
    out += i + 1 < bytes.length ? chars[((b1 & 15) << 2) | (b2 >> 6)] : "=";
    out += i + 2 < bytes.length ? chars[b2 & 63] : "=";
  }
  return out;
}

function dataUrlToBlob(dataUrl: string, fallbackMime: string): Blob {
  const comma = dataUrl.indexOf(",");
  if (comma < 0) return new Blob([dataUrl], { type: fallbackMime });
  const header = dataUrl.slice(0, comma);
  const payload = dataUrl.slice(comma + 1);
  const mimeMatch = /^data:([^;,]+)/i.exec(header);
  const mime = mimeMatch ? mimeMatch[1] : fallbackMime;
  if (/;base64/i.test(header)) {
    const bin = typeof atob === "function" ? atob(payload) : "";
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new Blob([bytes], { type: mime });
  }
  try {
    return new Blob([decodeURIComponent(payload)], { type: mime });
  } catch {
    return new Blob([payload], { type: mime });
  }
}

async function blobToDataUrl(blob: Blob, fallbackMime: string): Promise<string> {
  const bytes = new Uint8Array(await blob.arrayBuffer());
  const mime = blob.type || fallbackMime;
  return `data:${mime};base64,${bytesToBase64(bytes)}`;
}

function buildBreakApartResolvers(d: typeof docStore.doc): BreakApartResolvers {
  return {
    async resolveIconSvg(iconId: string): Promise<string | null> {
      const cached = inlineIconSvg(iconId);
      if (cached) return cached;
      const ensured = await ensureIconSvg(iconId);
      if (ensured) {
        retainPlacedIconSvg(iconId, ensured);
        return ensured;
      }
      if (wasmRuntime.isReady()) {
        const fetched = await wasmRuntime.getIconSvgs([iconId]);
        const svg = fetched[iconId];
        if (svg) {
          retainPlacedIconSvg(iconId, svg);
          return svg;
        }
      }
      return null;
    },
    async resolveLinkedSource(node: LinkedPanelNode): Promise<LinkedSourceResolution | null> {
      const src = d.provenance[node.sourceId];
      const ev = src?.history.at(-1);
      if (!ev) return null;

      let blob = assets.get(ev.media.sha256);
      if (!blob) {
        await assets.hydrate([ev.media.sha256]);
        blob = assets.get(ev.media.sha256);
      }
      if (!blob) return null;

      const isSvg =
        ev.media.mime === "image/svg+xml" ||
        src?.render.format === "svg" ||
        blob.type === "image/svg+xml";

      if (isSvg) {
        const svgText = await blob.text();
        return {
          kind: "svg",
          svgText,
          mime: "image/svg+xml",
          nativePx: ev.media.nativePx,
          bytes: blob.size || ev.media.bytes,
          sha256: ev.media.sha256,
        };
      }

      const dataUrl = await blobToDataUrl(blob, "image/png");
      return {
        kind: "raster",
        dataUrl,
        mime: "image/png",
        nativePx: ev.media.nativePx,
        bytes: blob.size || ev.media.bytes,
        sha256: ev.media.sha256,
      };
    },
    async storeEmbeddedBlob(sha256: string, dataUrl: string, mime: string): Promise<void> {
      if (assets.has(sha256)) return;
      const blob = dataUrlToBlob(dataUrl, mime);
      await assets.put(blob);
    },
  };
}

function countExpandedEditablePieces(nextDoc: typeof docStore.doc, createdIds: readonly Id[]): number {
  if (createdIds.length === 1) {
    const only = nextDoc.nodes[createdIds[0]];
    if (only?.type === "group" && only.panel === null && only.children.length > 0) {
      return only.children.length;
    }
  }
  return createdIds.length;
}

export async function breakApartSelectionAction(options: BreakApartOptions = {}): Promise<BreakApartResult | null> {
  const d = doc();
  const sel = studio.get().selection;
  const cap = describeBreakApart(d, sel);
  if (!cap.canBreakApart) {
    toast(cap.disabledReason ?? "Selected objects cannot be broken apart.", "warn");
    return null;
  }

  const result = await breakApartSelection(d, sel, buildBreakApartResolvers(d), {
    renderStyle: studio.get().renderStyle,
    ...options,
  });

  if (result.nextDoc === d) {
    toast(result.warnings[0] ?? result.summary, "warn");
    return result;
  }

  const committed = docStore.commitReplace(result.nextDoc, result.summary);
  if (!committed.ok) {
    toast(`Break Apart rejected: ${committed.error}`, "error");
    return null;
  }

  studio.set({ selection: result.createdIds, tool: "select" });
  const undoHint = env.isMac ? "⌘Z" : "Ctrl+Z";
  const pieceCount = countExpandedEditablePieces(result.nextDoc, result.createdIds);
  if (cap.kind === "compound_path") {
    toast(`Released compound path into ${pieceCount} editable path${pieceCount === 1 ? "" : "s"} (${undoHint} to undo).`);
  } else if (cap.kind === "shape") {
    toast(`Converted shape into editable Bézier path (${undoHint} to undo).`);
  } else if (cap.kind === "group") {
    toast(`Broke apart group into ${pieceCount} editable object${pieceCount === 1 ? "" : "s"} (${undoHint} to undo).`);
  } else {
    toast(`Broke apart into ${pieceCount} editable vector${pieceCount === 1 ? "" : "s"} (${undoHint} to undo).`);
  }
  return result;
}

export async function embedSelectionAction(
  mode: "raster" | "vectors" = "raster",
  options: { flatten?: boolean } = {},
): Promise<BreakApartResult | null> {
  const d = doc();
  const sel = studio.get().selection;
  const cap = canEmbedSelection(d, sel);
  if (!cap.canEmbed) {
    toast(cap.disabledReason ?? "Select a linked panel to embed.", "warn");
    return null;
  }
  if (mode === "vectors" && !cap.canEmbedVectors) {
    toast("Selected linked panel is a raster image — use Embed Image instead.", "warn");
    return null;
  }

  const result = await embedLinkedPanels(d, cap.linkedPanelIds, buildBreakApartResolvers(d), {
    mode,
    flatten: options.flatten,
  });

  if (result.nextDoc === d) {
    toast(result.warnings[0] ?? result.summary, "warn");
    return result;
  }

  // Ensure any embedded raster blobs are also persisted in local asset cache
  if (result.embeddedMedia) {
    for (const media of Object.values(result.embeddedMedia)) {
      if (media.dataUrl && !assets.has(media.sha256)) {
        await assets.put(dataUrlToBlob(media.dataUrl, media.mime));
      }
    }
  }

  const committed = docStore.commitReplace(result.nextDoc, result.summary);
  if (!committed.ok) {
    toast(`Embed rejected: ${committed.error}`, "error");
    return null;
  }

  studio.set({ selection: result.createdIds.length ? result.createdIds : cap.linkedPanelIds });
  const undoHint = env.isMac ? "⌘Z" : "Ctrl+Z";
  if (mode === "vectors") {
    const pieceCount = countExpandedEditablePieces(result.nextDoc, result.createdIds);
    toast(`Embedded SVG as ${pieceCount} editable vector${pieceCount === 1 ? "" : "s"} (${undoHint} to undo).`);
  } else {
    const n = cap.linkedPanelIds.length;
    toast(`Embedded ${n} linked image${n === 1 ? "" : "s"} self-contained into document (${undoHint} to undo).`);
  }
  return result;
}

// ---------------- Two-Way Adobe Illustrator Clipboard & Universal Export Hub ----------------
export async function copyForIllustratorAction(): Promise<boolean> {
  const d = doc();
  const list = engine.frame(d, mediaFor, studio.get().renderStyle);
  const rawSvg = await exportSvg(d, list);
  const res = await copyForIllustrator(d, rawSvg, {
    widthMm: d.artboard.widthMm,
    heightMm: d.artboard.heightMm,
    title: d.title,
    journalPreset: d.journalPreset,
    preserveEditableText: true,
    includeInkscapeLayerAttrs: true,
    embedRoundtripMetadata: true,
  });
  if (res.ok) {
    markOnboardingDone("export-or-copy");
    toast(`Copied for Adobe Illustrator at exact 72 pt/in mm scale (${res.formatsWritten.join(" + ")}). Paste with ⌘V in Illustrator!`);
    return true;
  }
  toast(res.error ?? "Clipboard unavailable — download .ai.svg from Export Hub instead.", "warn");
  return false;
}

export async function openInExternalVectorApp(appId: ExternalVectorAppId): Promise<ExportOutcome> {
  const d = doc();
  const list = engine.frame(d, mediaFor, studio.get().renderStyle);
  const rawSvg = await exportSvg(d, list);
  const aiSvg = buildIllustratorSvg(d, rawSvg, {
    widthMm: d.artboard.widthMm,
    heightMm: d.artboard.heightMm,
    title: d.title,
    journalPreset: d.journalPreset,
    preserveEditableText: true,
    includeInkscapeLayerAttrs: true,
    embedRoundtripMetadata: true,
  });
  const stem = (studio.get().fileName || d.title || "figure")
    .replace(/\.(figsmith|figsmithz|svg)$/i, "")
    .replace(/[^A-Za-z0-9_-]+/g, "-")
    .replace(/^-+|-+$/g, "") || "figure";

  try {
    const res = await handoffSvgToExternalApp(appId, aiSvg, stem);
    if (res && !res.launched) return failedOutcome(`Could not launch ${res.displayName}.`);
    if (res) {
      markOnboardingDone("export-or-copy");
      toast(`Opened ${stem}.svg in ${res.displayName} at exact mm scale.`);
      return { status: "done" };
    }
  } catch (e) {
    return failedOutcome(`Could not launch ${appId}: ${errorText(e)}`);
  }
  // Web fallback: save Illustrator-calibrated SVG directly
  const saved = await saveFigureFile(d, new Blob([aiSvg], { type: "image/svg+xml" }), `${stem}.ai.svg`, "svg");
  if (!saved) return { status: "cancelled" };
  markOnboardingDone("export-or-copy");
  const message = `Exported ${stem}.ai.svg (72 pt/in Illustrator scale). It was not opened automatically, so open it in ${appId}.`;
  toast(message);
  return { status: "downloaded", message };
}

export async function runExportRequest(req: ExportRequest): Promise<ExportOutcome> {
  const d = doc();
  const base = (studio.get().fileName || d.title || "figure").replace(/\.(figsmith|figsmithz)$/, "");

  switch (req.format) {
    case "pdf":
    case "svg":
    case "png":
    case "tiff": {
      const outcome =
        req.format === "png"
          ? await exportFigure("png", req.dpi, req.transparent)
          : req.format === "tiff"
            ? await exportFigure("tiff", req.dpi ?? 600, false, req.maxMb ? req.maxMb * 1_000_000 : undefined)
            : await exportFigure(req.format);
      if (outcome.status === "done") markOnboardingDone("export-or-copy");
      return outcome;
    }
    case "figsmith":
    case "figsmithz": {
      const outcome = req.format === "figsmith" ? await saveDocument(false) : await exportPortableBundle();
      if (outcome.status === "done" || outcome.status === "downloaded") markOnboardingDone("export-or-copy");
      return outcome;
    }
    case "illustrator-svg": {
      const list = engine.frame(d, mediaFor, studio.get().renderStyle);
      const rawSvg = await exportSvg(d, list);
      const aiSvg = buildIllustratorSvg(d, rawSvg, {
        widthMm: d.artboard.widthMm,
        heightMm: d.artboard.heightMm,
        title: d.title,
        journalPreset: d.journalPreset,
        preserveEditableText: true,
        includeInkscapeLayerAttrs: true,
        embedRoundtripMetadata: true,
      });
      const saved = await saveFigureFile(d, new Blob([aiSvg], { type: "image/svg+xml" }), `${base}.ai.svg`, "svg");
      if (!saved) return { status: "cancelled" };
      markOnboardingDone("export-or-copy");
      toast(`Exported ${base}.ai.svg at exact 72 pt/in Adobe Illustrator scale.`);
      return { status: "done" };
    }
    case "eps": {
      let epsBlob: Blob;
      let viaRustWasm = false;
      if (wasmRuntime.isReady()) {
        try {
          const epsBytes = await wasmRuntime.exportEps(d, Boolean(req.cmyk));
          epsBlob = new Blob([epsBytes as unknown as BlobPart], { type: "application/postscript" });
          viaRustWasm = true;
        } catch {
          const list = engine.frame(d, mediaFor, studio.get().renderStyle);
          const rawSvg = await exportSvg(d, list);
          const eps = buildEpsFromSvg(rawSvg, d.artboard.widthMm, d.artboard.heightMm, {
            colorSpace: req.cmyk ? "cmyk" : "rgb",
            title: d.title,
            creator: "FigSmith Studio",
          });
          epsBlob = new Blob([eps], { type: "application/postscript" });
        }
      } else {
        const list = engine.frame(d, mediaFor, studio.get().renderStyle);
        const rawSvg = await exportSvg(d, list);
        const eps = buildEpsFromSvg(rawSvg, d.artboard.widthMm, d.artboard.heightMm, {
          colorSpace: req.cmyk ? "cmyk" : "rgb",
          title: d.title,
          creator: "FigSmith Studio",
        });
        epsBlob = new Blob([eps], { type: "application/postscript" });
      }
      const saved = await saveFigureFile(d, epsBlob, `${base}.eps`, "eps");
      if (!saved) return { status: "cancelled" };
      markOnboardingDone("export-or-copy");
      toast(
        `Exported vector EPS (${req.cmyk ? "CMYK" : "RGB"}${viaRustWasm ? ", Rust EPSF-3.0" : ""}) at ${d.artboard.widthMm}×${d.artboard.heightMm} mm.`,
      );
      return { status: "done" };
    }
    case "pptx": {
      const list = engine.frame(d, mediaFor, studio.get().renderStyle);
      const rawSvg = await exportSvg(d, list);
      const pngBlob = await exportPng(d, list, 300);
      const pngBytes = new Uint8Array(await pngBlob.arrayBuffer());
      const pptxBytes = buildPptxBytes({
        svgText: rawSvg,
        pngBytes,
        widthMm: d.artboard.widthMm,
        heightMm: d.artboard.heightMm,
        title: d.title,
        subtitle: `${d.journalPreset} · ${d.artboard.widthMm} × ${d.artboard.heightMm} mm`,
        creditsText: creditText(d) || undefined,
      });
      const saved = await saveFigureFile(
        d,
        new Blob([pptxBytes as unknown as BlobPart], {
          type: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        }),
        `${base}.pptx`,
        "pptx",
      );
      if (!saved) return { status: "cancelled" };
      markOnboardingDone("export-or-copy");
      toast(`Exported PowerPoint slide ${base}.pptx with embedded vector SVG + 300 DPI PNG fallback.`);
      return { status: "done" };
    }
    case "jpeg": {
      const list = engine.frame(d, mediaFor, studio.get().renderStyle);
      const rawSvg = await exportSvg(d, list);
      const jpgBlob = await exportSvgToHighDpiJpeg(rawSvg, d.artboard.widthMm, d.artboard.heightMm, {
        dpi: req.dpi,
        quality: req.quality,
        backgroundHex: d.artboard.backgroundHex,
      });
      const saved = await saveFigureFile(d, jpgBlob, `${base}.jpg`, "jpeg");
      if (!saved) return { status: "cancelled" };
      markOnboardingDone("export-or-copy");
      toast(`Exported ${req.dpi} DPI JPEG with JFIF physical DPI metadata.`);
      return { status: "done" };
    }
    case "webp": {
      const list = engine.frame(d, mediaFor, studio.get().renderStyle);
      const rawSvg = await exportSvg(d, list);
      const webpBlob = await exportSvgToWebp(rawSvg, d.artboard.widthMm, d.artboard.heightMm, {
        dpi: req.dpi,
        quality: req.quality,
        backgroundHex: d.artboard.backgroundHex,
      });
      const saved = await saveFigureFile(d, webpBlob, `${base}.webp`, "webp");
      if (!saved) return { status: "cancelled" };
      markOnboardingDone("export-or-copy");
      toast(`Exported ${req.dpi} DPI static WebP.`);
      return { status: "done" };
    }
  }
}

// ---------------- Open Science Infra Mobile Host: Incoming Handoffs, Vault Files & Share Sheet ----------------

export type ResolvedCalibration = {
  umPerPx: number | null;
  source: "umPerExportedPx" | "um_per_px" | "umPerPx" | "pixelSizeUm" | "uncalibrated" | "conflict";
  conflictWarning: string | null;
};

/**
 * Resolve canonical spatial calibration (`um_per_px`) from incoming handoff metadata (`P0-FS-6`):
 * - Prefers `umPerExportedPx` / `um_per_exported_px` when present (for resampled raster previews).
 * - Otherwise reads canonical `um_per_px`, with legacy compatibility for `umPerPx` and `pixelSizeUm`.
 * - Flags a conflict and returns `umPerPx: null` (never silently picks or fabricates `1.0`) if two
 *   non-exported calibration fields disagree by > 1%.
 */
export function resolveCalibrationUmPerPx(
  metadata: Record<string, unknown> | undefined | null,
): ResolvedCalibration {
  if (!metadata) {
    return { umPerPx: null, source: "uncalibrated", conflictWarning: null };
  }
  const positiveNum = (val: unknown): number | null =>
    typeof val === "number" && Number.isFinite(val) && val > 0 ? val : null;

  const exported =
    positiveNum(metadata.umPerExportedPx) ?? positiveNum(metadata.um_per_exported_px);
  if (exported !== null) {
    return { umPerPx: exported, source: "umPerExportedPx", conflictWarning: null };
  }

  const candidates: Array<{ key: "um_per_px" | "umPerPx" | "pixelSizeUm"; val: number }> = [];
  const canonical = positiveNum(metadata.um_per_px);
  if (canonical !== null) candidates.push({ key: "um_per_px", val: canonical });
  const camel = positiveNum(metadata.umPerPx);
  if (camel !== null) candidates.push({ key: "umPerPx", val: camel });
  const legacy = positiveNum(metadata.pixelSizeUm);
  if (legacy !== null) candidates.push({ key: "pixelSizeUm", val: legacy });

  if (candidates.length === 0) {
    return { umPerPx: null, source: "uncalibrated", conflictWarning: null };
  }
  const first = candidates[0];
  for (let i = 1; i < candidates.length; i++) {
    const other = candidates[i];
    const relDiff = Math.abs(first.val - other.val) / Math.max(first.val, other.val);
    if (relDiff > 0.01) {
      return {
        umPerPx: null,
        source: "conflict",
        conflictWarning: `Conflicting calibration metadata (${first.key}=${first.val} vs ${other.key}=${other.val} µm/px); scale bar refused until reconciled.`,
      };
    }
  }
  return { umPerPx: first.val, source: first.key, conflictWarning: null };
}

/**
 * Consume an incoming inter-studio handoff (e.g. a SigCurve plot SVG, Pixelogy
 * calibrated PNG/TIFF, BondSmith chemical structure SVG, or pStash plasmid map)
 * and place it onto the active FigSmith plate as a linked or editable panel.
 */
export async function consumeIncomingOsiHandoff(handoffId: string): Promise<boolean> {
  if (!handoffId || !isOsiMobileHost()) return false;
  try {
    const consumed = await osiPlatform.consumeHandoff(handoffId);
    if (!consumed || !consumed.bytesBase64 || !consumed.payload) {
      toast(`Handoff ${handoffId} was empty or already consumed.`, "warn");
      return false;
    }
    const { payload, bytesBase64 } = consumed;
    const bytes = base64ToBytes(bytesBase64);
    const mime = payload.mimeType || "application/octet-stream";
    const fileName = payload.fileName || `handoff-${payload.fromStudio || "studio"}.svg`;

    // Ensure there is an active studio canvas/plate ready to receive the handoff
    ensureActiveStudioDoc(payload.label || fileName.replace(/\.[^.]+$/, ""));

    // Resolve canonical µm/px calibration (preferring umPerExportedPx; refusing conflicts; never fabricating 1.0).
    const cal = resolveCalibrationUmPerPx(payload.metadata);
    if (cal.conflictWarning) {
      toast(cal.conflictWarning, "warn");
    }
    const umPerPxRaw = cal.umPerPx;
    if ((mime === "image/png" || /\.png$/i.test(fileName)) && bytes.byteLength > 8) {
      const ok = await linkRasterBytesAsPanel(bytes, fileName, umPerPxRaw);
      if (ok) {
        void osiPlatform.triggerHaptic("success");
        toast(`Placed ${payload.label || fileName} from ${payload.fromStudio} on active plate.`);
      }
      return ok;
    }

    const file = new File([bytes as unknown as BlobPart], fileName, { type: mime });
    await openFilePayload(file, null);
    void osiPlatform.triggerHaptic("success");
    toast(`Imported ${payload.label || fileName} from ${payload.fromStudio}.`);
    return true;
  } catch (err) {
    toast(`Could not consume handoff: ${(err as Error).message}`, "error");
    return false;
  }
}

/**
 * Open a vault file routed into FigSmith by the iOS host (`osi:open-file` or `pendingOpenFile`).
 */
export async function openOsiVaultFile(filePath: string): Promise<boolean> {
  if (!filePath || !isOsiMobileHost()) return false;
  try {
    const read = await osiPlatform.vaultReadBytes(filePath);
    if (!read?.bytesBase64) {
      toast(`Could not read vault file ${filePath}.`, "warn");
      return false;
    }
    const bytes = base64ToBytes(read.bytesBase64);
    const fileName = filePath.split("/").pop() || "figure.figsmith";
    const ext = fileName.split(".").pop()?.toLowerCase() ?? "";
    const mimeMap: Record<string, string> = {
      figsmith: "application/json",
      figsmithz: "application/zip",
      svg: "image/svg+xml",
      png: "image/png",
      jpg: "image/jpeg",
      jpeg: "image/jpeg",
      tif: "image/tiff",
      tiff: "image/tiff",
      csv: "text/csv",
      tsv: "text/tab-separated-values",
      json: "application/json",
    };
    const file = new File([bytes as unknown as BlobPart], fileName, {
      type: mimeMap[ext] ?? "application/octet-stream",
    });
    await openFilePayload(file, null);
    void osiPlatform.triggerHaptic("light");
    return true;
  } catch (err) {
    toast(`Could not open ${filePath}: ${(err as Error).message}`, "error");
    return false;
  }
}

/**
 * Quick Share Sheet action for the compact mobile host bar:
 * exports a 300 DPI publication PNG of the active figure directly to iOS Share Sheet
 * (AirDrop / Save to Files / Keynote / Mail) and falls back to opening Export Hub.
 */
export async function shareActiveDocumentMobile(): Promise<void> {
  if (!studio.get().hasActiveDoc) {
    studio.set({ exportHubOpen: true, exportHubTab: "journal" });
    return;
  }
  if (!isOsiMobileHost()) {
    studio.set({ exportHubOpen: true, exportHubTab: "journal" });
    return;
  }
  try {
    const d = doc();
    const list = engine.frame(d, mediaFor, studio.get().renderStyle);
    const pngBlob = await exportPng(d, list, 300);
    const bytes = new Uint8Array(await pngBlob.arrayBuffer());
    const base = (studio.get().fileName || d.title || "figure")
      .replace(/\.(figsmith|figsmithz)$/i, "")
      .replace(/[^A-Za-z0-9_-]+/g, "-") || "figure";
    const res = await osiPlatform.saveOrShareFile(
      `${base}-300dpi.png`,
      osiBytesToBase64(bytes),
      "image/png",
    );
    if (res && (res.shared || res.path)) {
      void osiPlatform.triggerHaptic("success");
      toast(`Shared ${base}-300dpi.png.`);
    }
  } catch {
    studio.set({ exportHubOpen: true, exportHubTab: "journal" });
  }
}

// ============================================================================
// Pro Illustrator Actions: Select Same, Global Recolor, Key-Object Align,
// Clipping Masks, Zoom Loupe, Symbols, Parametric Repeats, Compound Paths,
// Offset, Outline Stroke, Shape Builder, Scissors, Knife, Text Outlines,
// Isolation Mode, Multi-Artboards, CMYK Soft-Proof & System Fonts.
// ============================================================================

function uniqueSymbolId(d: FigSmithDocV1, base = "sym"): Id {
  const cleanBase = base.replace(/[^A-Za-z0-9_-]+/g, "-").replace(/^[^A-Za-z0-9]+/, "").slice(0, 48) || "sym";
  let idx = 1;
  while (
    Object.hasOwn(d.nodes, `${cleanBase}-${idx}`) ||
    (d.symbols && Object.hasOwn(d.symbols, `${cleanBase}-${idx}`))
  ) {
    idx++;
  }
  return `${cleanBase}-${idx}`;
}

function spliceParentEdits(
  workDoc: FigSmithDocV1,
  targetId: Id,
  insertIds: readonly Id[],
  replaceTarget: boolean,
): Edit[] {
  const pm = parentMap(workDoc);
  const meta = pm.get(targetId);
  if (!meta) return [];
  const spliceList = (list: readonly Id[]): Id[] => {
    const next = [...list];
    const idx = next.indexOf(targetId);
    if (idx >= 0) {
      next.splice(replaceTarget ? idx : idx + 1, replaceTarget ? 1 : 0, ...insertIds);
    } else {
      next.push(...insertIds);
    }
    return next;
  };
  if (meta.parent !== null) {
    const pg = workDoc.nodes[meta.parent];
    if (!pg || pg.type !== "group") return [];
    return [{ op: "put", node: { ...pg, children: spliceList(pg.children) } }];
  }
  return [
    {
      op: "layers",
      layers: workDoc.layers.map((l) => (l.id === meta.layer ? { ...l, roots: spliceList(l.roots) } : l)),
    },
  ];
}

function worldPointToParentFrame(d: FigSmithDocV1, parentId: Id | null, pt: Point): Point {
  if (parentId === null) return pt;
  const inv = invert(worldMatrix(d, parentId));
  return applyMat(inv, pt);
}

export function selectSameNodes(criterion: SelectSameCriterion): Id[] {
  const d = doc();
  const seedId = studio.get().selection[0];
  if (!seedId || !d.nodes[seedId]) {
    toast("Select an object first to match.", "warn");
    return [];
  }
  const matched = selectSame(d, seedId, criterion);
  studio.set({ selection: matched });
  toast(`Selected ${matched.length} object${matched.length === 1 ? "" : "s"} (same ${criterion}).`);
  return matched;
}

export function globalRecolor(
  colorMap: Record<Hex, Hex>,
  scopeNodeIds?: Id[],
  label = "Global Recolor Artwork",
): boolean {
  const d = doc();
  const { edits, symbols } = buildGlobalRecolorWithSymbols(d, colorMap, scopeNodeIds);
  const symbolsChanged =
    d.symbols !== undefined &&
    JSON.stringify(d.symbols) !== JSON.stringify(symbols);
  const allEdits: Edit[] = symbolsChanged
    ? [{ op: "symbols", symbols }, ...edits]
    : edits;
  if (allEdits.length === 0) {
    toast("No matching unlocked colors to recolor.", "info");
    return false;
  }
  if (commit(allEdits, label)) {
    const note = symbolsChanged
      ? `Recolored ${edits.length} object${edits.length === 1 ? "" : "s"} and symbols.`
      : `Recolored ${edits.length} object${edits.length === 1 ? "" : "s"}.`;
    toast(note);
    return true;
  }
  return false;
}

export function harmonizeColorsToActivePalette(scopeNodeIds?: Id[]): boolean {
  const d = doc();
  const entries = extractDocumentColors(d, scopeNodeIds);
  if (entries.length === 0) {
    toast("No recolorable colors found in scope.", "info");
    return false;
  }
  const map = buildPaletteHarmonizeMap(
    entries.map((e) => e.hex),
    d.theme.paletteId,
  );
  const paletteName = PALETTE_LABEL[d.theme.paletteId] ?? d.theme.paletteId;
  return globalRecolor(map, scopeNodeIds, `Harmonize Colors (${paletteName})`);
}

export function setKeyObject(id: Id | null): void {
  if (id === null) {
    studio.set({ keyObjectId: null });
    toast("Cleared key object.");
    return;
  }
  const n = doc().nodes[id];
  if (!n) {
    toast("Key object not found.", "warn");
    return;
  }
  const curSel = studio.get().selection;
  const nextSel = curSel.includes(id) ? curSel : [...curSel, id];
  studio.set({ selection: nextSel, keyObjectId: id });
  toast(`Key object set: ${n.name}.`);
}

export function alignSelectionToKeyObject(mode: KeyObjectAlignMode): boolean {
  const d = doc();
  const sel = studio.get().selection;
  const keyId = studio.get().keyObjectId ?? sel[0] ?? null;
  if (!keyId || sel.length < 2) {
    toast("Select at least 2 objects to align to a key object.", "warn");
    return false;
  }
  const edits = buildKeyObjectAlignEdits(d, sel, keyId, mode);
  if (edits.length === 0) {
    toast("Selection is already aligned to the key object.", "info");
    return false;
  }
  if (commit(edits, `Align ${mode} to Key Object`)) {
    toast(`Aligned ${edits.length} object${edits.length === 1 ? "" : "s"} to key object (${mode}).`);
    return true;
  }
  return false;
}

export function distributeSelectionWithExactGap(axis: "x" | "y", gapMm: number): boolean {
  const d = doc();
  const sel = studio.get().selection;
  if (sel.length < 2) {
    toast("Select at least 2 objects to distribute with an exact gap.", "warn");
    return false;
  }
  const edits = buildExactGapDistributeEdits(d, sel, studio.get().keyObjectId, axis, gapMm);
  if (edits.length === 0) {
    toast(`Objects already spaced at ${gapMm} mm.`, "info");
    return false;
  }
  const dir = axis === "x" ? "Horizontally" : "Vertically";
  if (commit(edits, `Distribute ${dir} (${gapMm} mm gap)`)) {
    toast(`Distributed ${dir.toLowerCase()} with ${gapMm} mm gap.`);
    return true;
  }
  return false;
}

export function makeClippingMask(): Id | null {
  const d = doc();
  const groupId = uniqueId(d, "clip-group");
  const edits = buildMakeClippingMaskEdits(d, studio.get().selection, groupId);
  if (edits.length === 0) {
    toast("Select at least 2 unlocked objects with a shape or vector path on top to create a clipping mask.", "warn");
    return null;
  }
  if (commit(edits, "Make Clipping Mask")) {
    studio.set({ selection: [groupId] });
    toast("Created clipping mask.");
    return groupId;
  }
  return null;
}

export function releaseClippingMask(): boolean {
  const d = doc();
  const maskedGroups = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter((n): n is GroupNode => Boolean(n && n.type === "group" && !n.locked && n.clipChildId !== undefined));
  if (maskedGroups.length === 0) {
    toast("Select a clipping mask group to release.", "warn");
    return false;
  }
  let work = d;
  const allEdits: Edit[] = [];
  const nextSelection: Id[] = [];
  for (const g of maskedGroups) {
    const step = buildReleaseClippingMaskEdits(work, g.id);
    if (step.length === 0) continue;
    allEdits.push(...step);
    work = applyEdits(work, step, creditFor);
    if (work.nodes[g.id]) nextSelection.push(g.id);
    else nextSelection.push(...g.children.filter((cid) => Boolean(work.nodes[cid])));
  }
  if (allEdits.length === 0) return false;
  if (commit(allEdits, "Release Clipping Mask")) {
    studio.set({ selection: nextSelection });
    toast("Released clipping mask.");
    return true;
  }
  return false;
}

export function createZoomLoupe(
  sourcePanelId: Id,
  rectNorm: NormRect,
  clipShape?: PanelClipShape,
): Id | null {
  const d = doc();
  const src = d.nodes[sourcePanelId];
  if (!src || src.type !== "linked_panel") {
    toast("Select a linked image panel to create a zoom loupe inset.", "warn");
    return null;
  }
  const insetId = uniqueId(d, "zoom-inset");
  const insetWidthMm = mm3(Math.max(12, Math.min(40, src.widthMm * 0.55)));
  let insetX = src.originMm[0] + src.widthMm + 6;
  if (insetX + insetWidthMm > d.artboard.widthMm) {
    insetX = Math.max(2, src.originMm[0] - insetWidthMm - 6);
  }
  const insetY = src.originMm[1];
  const edits = buildZoomLoupeEdits(
    d,
    sourcePanelId,
    rectNorm,
    [mm3(insetX), mm3(insetY)],
    insetWidthMm,
    insetId,
    clipShape,
  );
  if (edits.length === 0) {
    toast("Could not create zoom loupe inset (check source panel provenance and crop bounds).", "warn");
    return null;
  }
  if (commit(edits, "Create Zoom Loupe Inset")) {
    studio.set({ selection: [insetId], tool: "select" });
    toast("Created zoom loupe inset with callout links.");
    return insetId;
  }
  return null;
}

export function createSymbolFromSelection(name?: string): Id | null {
  const d = doc();
  const sel = studio.get().selection;
  if (sel.length === 0) {
    toast("Select one or more objects to create a live symbol.", "warn");
    return null;
  }
  const symbolId = uniqueSymbolId(d, "symbol");
  const instanceGroupId = uniqueId(d, "sym-inst");
  const fallbackName = sel.length === 1 ? d.nodes[sel[0]]?.name : undefined;
  const symbolName = name?.trim() || fallbackName || symbolId;
  const { symbols, edits } = buildCreateSymbolEdits(d, sel, symbolId, symbolName, instanceGroupId);
  if (edits.length === 0) {
    toast("Could not create symbol (selection must be unlocked with no external references).", "warn");
    return null;
  }
  // Apply `{ op: "symbols" }` before `{ op: "remove" }` edits so provenance/credits referenced inside the symbol stay intact.
  if (commit([{ op: "symbols", symbols }, ...edits], `Create Symbol “${symbolName}”`)) {
    studio.set({ selection: [instanceGroupId] });
    toast(`Created live symbol “${symbolName}”.`);
    return symbolId;
  }
  return null;
}

export function placeSymbolInstance(symbolId: Id, originMm?: Point): Id | null {
  const d = doc();
  const sym = d.symbols?.[symbolId];
  if (!sym) {
    toast("Symbol not found.", "warn");
    return null;
  }
  const origin = originMm ?? placement(sym.widthMm, sym.heightMm).origin;
  const instanceGroupId = uniqueId(d, "sym-inst");
  const edits = buildInstantiateSymbolEdits(d, symbolId, origin, instanceGroupId);
  if (edits.length === 0) return null;
  if (commit(edits, `Place Symbol “${sym.name}”`)) {
    studio.set({ selection: [instanceGroupId], tool: "select" });
    toast(`Placed symbol “${sym.name}”.`);
    return instanceGroupId;
  }
  return null;
}

export function detachSelectedSymbol(): boolean {
  const d = doc();
  const instances = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter((n): n is GroupNode => Boolean(n && n.type === "group" && !n.locked && n.symbolRef !== undefined));
  if (instances.length === 0) {
    toast("Select a symbol instance to detach.", "warn");
    return false;
  }
  let work = d;
  const allEdits: Edit[] = [];
  for (const g of instances) {
    const used = new Set<Id>(Object.keys(work.nodes));
    const step = buildDetachSymbolEdits(work, g.id, (base) => {
      const prefix = base.replace(/[^A-Za-z0-9_-]+/g, "-").replace(/^[^A-Za-z0-9]+/, "").slice(0, 40) || "node";
      let candidate = uniqueId(work, prefix);
      let idx = 1;
      while (used.has(candidate)) {
        candidate = `${prefix}-${idx++}`;
      }
      used.add(candidate);
      return candidate;
    });
    if (step.length === 0) continue;
    allEdits.push(...step);
    work = applyEdits(work, step, creditFor);
  }
  if (allEdits.length === 0) return false;
  if (commit(allEdits, "Detach Symbol Instance")) {
    toast(`Detached ${instances.length} symbol instance${instances.length === 1 ? "" : "s"} into editable objects.`);
    return true;
  }
  return false;
}

export function applyRepeatToSelection(repeat: RepeatSpec): Id | null {
  const d = doc();
  const sel = studio.get().selection;
  const groupId = uniqueId(d, "repeat-group");
  const edits = buildApplyRepeatEdits(d, sel, repeat, groupId);
  if (edits.length === 0) {
    toast("Select at least one unlocked object to apply a repeat.", "warn");
    return null;
  }
  const updatedExisting =
    edits.length === 1 && edits[0].op === "put" && edits[0].node.type === "group"
      ? edits[0].node.id
      : groupId;
  const kindLabel = repeat.kind.charAt(0).toUpperCase() + repeat.kind.slice(1);
  if (commit(edits, `Apply ${kindLabel} Repeat`)) {
    studio.set({ selection: [updatedExisting] });
    toast(`Applied ${repeat.kind} repeat.`);
    return updatedExisting;
  }
  return null;
}

export function clearRepeatFromSelection(): boolean {
  const d = doc();
  const repeatGroups = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter((n): n is GroupNode => Boolean(n && n.type === "group" && !n.locked && n.repeat !== undefined));
  if (repeatGroups.length === 0) {
    toast("Select a repeat group to clear its repeat.", "warn");
    return false;
  }
  const edits: Edit[] = repeatGroups.map((g) => {
    const next: GroupNode = { ...g };
    delete next.repeat;
    return { op: "put", node: next };
  });
  if (commit(edits, "Clear Parametric Repeat")) {
    toast("Cleared parametric repeat.");
    return true;
  }
  return false;
}

export function makeCompoundPathFromSelection(): Id | null {
  const d = doc();
  const pm = parentMap(d);
  const selSet = new Set(studio.get().selection);
  const ordered = paintOrder(d)
    .filter((id) => selSet.has(id))
    .map((id) => d.nodes[id])
    .filter((n): n is PathLikeNode => Boolean(n && !n.locked && (n.type === "vector_path" || n.type === "shape")));
  if (ordered.length < 2) {
    toast("Select at least 2 unlocked shapes or vector paths to make a compound path.", "warn");
    return null;
  }
  const firstMeta = pm.get(ordered[0].id);
  if (!firstMeta || !ordered.every((n) => pm.get(n.id)?.parent === firstMeta.parent && pm.get(n.id)?.layer === firstMeta.layer)) {
    toast("Compound path objects must belong to the same layer or group.", "warn");
    return null;
  }
  const id = uniqueId(d, "compound");
  let compound: VectorPathNode;
  try {
    compound = makeCompoundPath(ordered, id, "evenodd");
  } catch (e) {
    toast(e instanceof VectorOpError ? e.message : String(e), "warn");
    return null;
  }
  const spliceEdits = spliceParentEdits(d, ordered[ordered.length - 1].id, [compound.id], true);
  const edits: Edit[] = [
    { op: "put", node: compound },
    ...spliceEdits,
    ...ordered.map((n) => ({ op: "remove" as const, nodeId: n.id })),
  ];
  if (commit(edits, "Make Compound Path")) {
    studio.set({ selection: [compound.id], tool: "select" });
    toast("Created compound path (even-odd fill rule).");
    return compound.id;
  }
  return null;
}

export function releaseCompoundPathFromSelection(): Id[] {
  const d = doc();
  const compounds = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter((n): n is VectorPathNode => Boolean(n && n.type === "vector_path" && !n.locked && n.subpaths && n.subpaths.length > 0));
  if (compounds.length === 0) {
    toast("Select a compound path with subpaths to release.", "warn");
    return [];
  }
  let work = d;
  const allEdits: Edit[] = [];
  const releasedIds: Id[] = [];
  for (const cp of compounds) {
    const used = new Set<Id>(Object.keys(work.nodes));
    let pieces: VectorPathNode[];
    try {
      pieces = releaseCompoundPath(cp, () => {
        let nid = uniqueId(work, "path");
        let idx = 1;
        while (used.has(nid)) nid = `path-${idx++}`;
        used.add(nid);
        return nid;
      });
    } catch (e) {
      toast(e instanceof VectorOpError ? e.message : String(e), "warn");
      continue;
    }
    const pieceIds = pieces.map((p) => p.id);
    const step: Edit[] = [
      ...pieces.map((p) => ({ op: "put" as const, node: p })),
      ...spliceParentEdits(work, cp.id, pieceIds, true),
      { op: "remove", nodeId: cp.id },
    ];
    allEdits.push(...step);
    work = applyEdits(work, step, creditFor);
    releasedIds.push(...pieceIds);
  }
  if (allEdits.length === 0) return [];
  if (commit(allEdits, "Release Compound Path")) {
    studio.set({ selection: releasedIds, tool: "select" });
    toast(`Released compound path into ${releasedIds.length} editable paths.`);
    return releasedIds;
  }
  return [];
}

export function offsetSelectedPath(offsetMm: number, join: PathLineJoin = "miter"): Id[] {
  const d = doc();
  const targets = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter((n): n is PathLikeNode => Boolean(n && !n.locked && (n.type === "vector_path" || n.type === "shape")));
  if (targets.length === 0) {
    toast("Select a shape or vector path to offset.", "warn");
    return [];
  }
  let work = d;
  const allEdits: Edit[] = [];
  const createdIds: Id[] = [];
  for (const n of targets) {
    const nid = uniqueId(work, "offset");
    let res: VectorPathNode | null;
    try {
      res = offsetPath(n, offsetMm, join, 4, nid);
    } catch (e) {
      toast(e instanceof VectorOpError ? e.message : String(e), "warn");
      continue;
    }
    if (!res) continue;
    const step: Edit[] = [
      { op: "put", node: res },
      ...spliceParentEdits(work, n.id, [res.id], false),
    ];
    allEdits.push(...step);
    work = applyEdits(work, step, creditFor);
    createdIds.push(res.id);
  }
  if (createdIds.length === 0) {
    toast("Offset consumed the selected shape (try a smaller inward offset).", "warn");
    return [];
  }
  const sign = offsetMm >= 0 ? "+" : "";
  if (commit(allEdits, `Offset Path (${sign}${offsetMm} mm)`)) {
    studio.set({ selection: createdIds, tool: "select" });
    toast(`Created ${createdIds.length} offset path${createdIds.length === 1 ? "" : "s"} (${sign}${offsetMm} mm).`);
    return createdIds;
  }
  return [];
}

export function expandSelectedStroke(): Id[] {
  const d = doc();
  const targets = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter(
      (n): n is PathLikeNode =>
        Boolean(n && !n.locked && (n.type === "vector_path" || n.type === "shape") && n.stroke !== null && n.strokePt > 0),
    );
  if (targets.length === 0) {
    toast("Select a stroked shape or vector path to outline its stroke.", "warn");
    return [];
  }
  let work = d;
  const allEdits: Edit[] = [];
  const createdIds: Id[] = [];
  const nextSelection: Id[] = [];
  for (const n of targets) {
    const outlineId = uniqueId(work, "stroke-outline");
    let outlined: VectorPathNode | null;
    try {
      outlined = expandStroke(n, outlineId);
    } catch (e) {
      toast(e instanceof VectorOpError ? e.message : String(e), "warn");
      continue;
    }
    if (!outlined) continue;
    const canFillNode = n.type === "vector_path" || (n.kind !== "line" && n.kind !== "bracket");
    const hasVisibleFill =
      canFillNode && (n.fill !== null || n.fillGradient !== undefined || n.fillPattern !== undefined);

    let step: Edit[];
    if (hasVisibleFill) {
      // Preserve a filled copy without stroke underneath the newly expanded stroke outline.
      const fillCopy = { ...n, stroke: null, strokePt: 0 } as SceneNode;
      step = [
        { op: "put", node: fillCopy },
        { op: "put", node: outlined },
        ...spliceParentEdits(work, n.id, [outlined.id], false),
      ];
      nextSelection.push(n.id, outlined.id);
    } else {
      step = [
        { op: "put", node: outlined },
        ...spliceParentEdits(work, n.id, [outlined.id], true),
        { op: "remove", nodeId: n.id },
      ];
      nextSelection.push(outlined.id);
    }
    allEdits.push(...step);
    work = applyEdits(work, step, creditFor);
    createdIds.push(outlined.id);
  }
  if (createdIds.length === 0) return [];
  if (commit(allEdits, "Outline Stroke")) {
    studio.set({ selection: nextSelection, tool: "select" });
    toast(`Outlined ${createdIds.length} stroke${createdIds.length === 1 ? "" : "s"} into filled vector path${createdIds.length === 1 ? "" : "s"}.`);
    return createdIds;
  }
  return [];
}

export function applyShapeBuilderMerge(dragPolylineMm: readonly Point[]): Id | null {
  const d = doc();
  const pm = parentMap(d);
  const selSet = new Set(studio.get().selection);
  const ordered = paintOrder(d)
    .filter((id) => selSet.has(id))
    .map((id) => d.nodes[id])
    .filter((n): n is PathLikeNode => Boolean(n && !n.locked && (n.type === "vector_path" || n.type === "shape")));
  if (ordered.length === 0) {
    toast("Select shapes or paths before dragging with Shape Builder.", "warn");
    return null;
  }
  const parentId = pm.get(ordered[0].id)?.parent ?? null;
  const sameParent = ordered.filter((n) => (pm.get(n.id)?.parent ?? null) === parentId);
  const localPoly = dragPolylineMm.map((pt) => worldPointToParentFrame(d, parentId, pt));
  const mergedId = uniqueId(d, "merged");
  let res: ReturnType<typeof shapeBuilderMerge>;
  try {
    res = shapeBuilderMerge(sameParent, localPoly, mergedId);
  } catch (e) {
    toast(e instanceof VectorOpError ? e.message : String(e), "warn");
    return null;
  }
  if (!res || !res.merged) return null;

  const anchorTargetId = sameParent[sameParent.length - 1].id;
  const edits: Edit[] = [
    { op: "put", node: res.merged },
    ...spliceParentEdits(d, anchorTargetId, [res.merged.id], false),
    ...res.updated.map((u) => ({ op: "put" as const, node: u })),
    ...res.removedIds.map((rid) => ({ op: "remove" as const, nodeId: rid })),
  ];
  if (commit(edits, "Shape Builder Merge")) {
    const removedSet = new Set(res.removedIds);
    const remaining = studio.get().selection.filter((id) => !removedSet.has(id));
    studio.set({ selection: [...remaining, res.merged.id] });
    return res.merged.id;
  }
  return null;
}

export function applyShapeBuilderPunch(clickPtMm: Point): boolean {
  const d = doc();
  const pm = parentMap(d);
  const selSet = new Set(studio.get().selection);
  const ordered = paintOrder(d)
    .filter((id) => selSet.has(id))
    .map((id) => d.nodes[id])
    .filter((n): n is PathLikeNode => Boolean(n && !n.locked && (n.type === "vector_path" || n.type === "shape")));
  if (ordered.length === 0) {
    toast("Select shapes or paths before Alt-clicking with Shape Builder.", "warn");
    return false;
  }
  const parentId = pm.get(ordered[0].id)?.parent ?? null;
  const sameParent = ordered.filter((n) => (pm.get(n.id)?.parent ?? null) === parentId);
  const localPt = worldPointToParentFrame(d, parentId, clickPtMm);
  let res: ReturnType<typeof shapeBuilderPunch>;
  try {
    res = shapeBuilderPunch(sameParent, localPt);
  } catch (e) {
    toast(e instanceof VectorOpError ? e.message : String(e), "warn");
    return false;
  }
  if (!res || (res.updated.length === 0 && res.removedIds.length === 0)) return false;

  const edits: Edit[] = [
    ...res.updated.map((u) => ({ op: "put" as const, node: u })),
    ...res.removedIds.map((rid) => ({ op: "remove" as const, nodeId: rid })),
  ];
  if (commit(edits, "Shape Builder Erase")) {
    const removedSet = new Set(res.removedIds);
    studio.set({ selection: studio.get().selection.filter((id) => !removedSet.has(id)) });
    return true;
  }
  return false;
}

/**
 * Returns `true` ONLY when `nodeId` exists, is unlocked and visible, its owning layer is visible
 * and unlocked, no ancestor group is locked or hidden, and (when `isolatedGroupId` is active)
 * `nodeId` is a strict descendant of `isolatedGroupId`.
 */
export function isNodeEditableInScope(
  d: FigSmithDocV1,
  nodeId: Id,
  isolatedGroupId: Id | null,
  pm: ParentMap = parentMap(d),
): boolean {
  const node = d.nodes[nodeId];
  if (!node || node.locked || node.visible === false) return false;
  const meta = pm.get(nodeId);
  if (!meta) return false;
  const layer = d.layers.find((l) => l.id === meta.layer);
  if (!layer || !layer.visible || layer.locked) return false;

  let cur: Id | null = meta.parent;
  let insideIsolated = false;
  while (cur !== null) {
    const ancestor = d.nodes[cur];
    if (!ancestor || ancestor.locked || ancestor.visible === false) return false;
    if (isolatedGroupId !== null && cur === isolatedGroupId) {
      insideIsolated = true;
    }
    cur = pm.get(cur)?.parent ?? null;
  }

  if (isolatedGroupId !== null) {
    const isoNode = d.nodes[isolatedGroupId];
    if (!isoNode || isoNode.type !== "group") return false;
    if (!insideIsolated) return false;
  }

  return true;
}

export function applyScissorsCut(nodeId: Id, worldPtMm: Point): Id[] {
  const d = doc();
  const pm = parentMap(d);
  const isoId = studio.get().isolatedGroupId;
  const n = d.nodes[nodeId];
  if (!n || (n.type !== "vector_path" && n.type !== "shape") || !isNodeEditableInScope(d, nodeId, isoId, pm)) {
    toast("Click an unlocked shape or vector path to cut with Scissors.", "warn");
    return [];
  }
  const parentId = pm.get(nodeId)?.parent ?? null;
  const localPt = worldPointToParentFrame(d, parentId, worldPtMm);
  const used = new Set<Id>(Object.keys(d.nodes));
  let pieces: VectorPathNode[];
  try {
    pieces = scissorsSplitAtPoint(n, localPt, () => {
      let nid = uniqueId(d, "path");
      let idx = 1;
      while (used.has(nid)) nid = `path-${idx++}`;
      used.add(nid);
      return nid;
    });
  } catch (e) {
    toast(e instanceof VectorOpError ? e.message : String(e), "warn");
    return [];
  }
  if (pieces.length === 0) {
    toast("Click along a path segment or interior anchor to cut.", "info");
    return [];
  }
  const extraIds = pieces.slice(1).map((p) => p.id);
  const edits: Edit[] = [
    ...pieces.map((p) => ({ op: "put" as const, node: p })),
    ...(extraIds.length > 0 ? spliceParentEdits(d, nodeId, extraIds, false) : []),
  ];
  if (commit(edits, "Scissors Cut")) {
    const ids = pieces.map((p) => p.id);
    studio.set({ selection: ids });
    toast(`Cut path into ${ids.length} piece${ids.length === 1 ? "" : "s"}.`);
    return ids;
  }
  return [];
}

export function applyKnifeCut(cutPolylineMm: readonly Point[]): Id[] {
  const d = doc();
  if (cutPolylineMm.length < 2) return [];
  const pm = parentMap(d);
  const isoId = studio.get().isolatedGroupId;
  const selNodes = studio
    .get()
    .selection.filter((id) => isNodeEditableInScope(d, id, isoId, pm))
    .map((id) => d.nodes[id])
    .filter((n): n is PathLikeNode => Boolean(n && (n.type === "vector_path" || n.type === "shape")));

  const targets: PathLikeNode[] =
    selNodes.length > 0
      ? selNodes
      : paintOrder(d)
          .filter((id) => isNodeEditableInScope(d, id, isoId, pm))
          .map((id) => d.nodes[id])
          .filter((n): n is PathLikeNode => Boolean(n && (n.type === "vector_path" || n.type === "shape")));

  if (targets.length === 0) return [];

  let work = d;
  const allEdits: Edit[] = [];
  const slicedIds: Id[] = [];
  for (const n of targets) {
    const parentId = pm.get(n.id)?.parent ?? null;
    const localPoly = cutPolylineMm.map((pt) => worldPointToParentFrame(d, parentId, pt));
    const used = new Set<Id>(Object.keys(work.nodes));
    let pieces: VectorPathNode[];
    try {
      pieces = knifeSlicePath(n, localPoly, () => {
        let nid = uniqueId(work, "slice");
        let idx = 1;
        while (used.has(nid)) nid = `slice-${idx++}`;
        used.add(nid);
        return nid;
      });
    } catch (e) {
      toast(e instanceof VectorOpError ? e.message : String(e), "warn");
      continue;
    }
    if (pieces.length === 0) continue;
    const extraIds = pieces.slice(1).map((p) => p.id);
    const step: Edit[] = [
      ...pieces.map((p) => ({ op: "put" as const, node: p })),
      ...(extraIds.length > 0 ? spliceParentEdits(work, n.id, extraIds, false) : []),
    ];
    allEdits.push(...step);
    work = applyEdits(work, step, creditFor);
    slicedIds.push(...pieces.map((p) => p.id));
  }
  if (allEdits.length === 0) return [];
  if (commit(allEdits, "Knife Slice")) {
    studio.set({ selection: slicedIds });
    toast(`Sliced into ${slicedIds.length} closed piece${slicedIds.length === 1 ? "" : "s"}.`);
    return slicedIds;
  }
  return [];
}

export function toggleSelectedTextOutlined(): boolean {
  const d = doc();
  const texts = studio
    .get()
    .selection.map((id) => d.nodes[id])
    .filter((n): n is TextNode => Boolean(n && n.type === "text" && !n.locked));
  if (texts.length === 0) {
    toast("Select a text object to toggle Create Outlines.", "warn");
    return false;
  }
  const nextOutlined = texts.some((t) => !t.outlined);
  const edits: Edit[] = texts.map((t) => {
    const next: TextNode = { ...t };
    if (nextOutlined) next.outlined = true;
    else delete next.outlined;
    return { op: "put", node: next };
  });
  if (commit(edits, nextOutlined ? "Create Text Outlines" : "Restore Editable Text")) {
    toast(
      nextOutlined
        ? `Outlined ${texts.length} text object${texts.length === 1 ? "" : "s"} for vector export.`
        : `Restored ${texts.length} text object${texts.length === 1 ? "" : "s"} to live editable text.`,
    );
    return true;
  }
  return false;
}

export function enterIsolationMode(groupId: Id): boolean {
  const g = doc().nodes[groupId];
  if (!g || g.type !== "group" || g.locked) {
    toast("Select an unlocked group to enter Isolation Mode.", "warn");
    return false;
  }
  studio.set({ isolatedGroupId: groupId, selection: [] });
  toast(`Entered Isolation Mode: ${g.name} (Esc to exit).`);
  return true;
}

export function exitIsolationMode(): void {
  const prevId = studio.get().isolatedGroupId;
  if (prevId === null) return;
  const stillExists = Boolean(doc().nodes[prevId]);
  studio.set({
    isolatedGroupId: null,
    selection: stillExists ? [prevId] : [],
  });
  toast("Exited Isolation Mode.");
}

export function addSecondaryArtboard(preset: Preset, name?: string): ArtboardSpec | null {
  const d = doc();
  const spec = addArtboardSpec(d, preset, name);
  const next = [...(d.artboards ?? []), spec];
  if (commit([{ op: "artboards", artboards: next }], `Add Artboard “${spec.name}”`)) {
    studio.set({ activeArtboardId: spec.id });
    toast(`Added artboard “${spec.name}” (${spec.widthMm}×${spec.heightMm} mm).`);
    return spec;
  }
  return null;
}

export function removeSecondaryArtboard(id: Id): boolean {
  if (id === "primary") {
    toast("The primary artboard cannot be removed.", "warn");
    return false;
  }
  const d = doc();
  const cur = d.artboards ?? [];
  const next = cur.filter((ab) => ab.id !== id);
  if (next.length === cur.length) return false;
  if (commit([{ op: "artboards", artboards: next.length > 0 ? next : undefined }], "Remove Secondary Artboard")) {
    if (studio.get().activeArtboardId === id) {
      studio.set({ activeArtboardId: null });
    }
    toast("Removed secondary artboard.");
    return true;
  }
  return false;
}

export function setActiveArtboard(id: Id | null): void {
  if (id !== null && id !== "primary") {
    const exists = (doc().artboards ?? []).some((ab) => ab.id === id);
    if (!exists) return;
  }
  studio.set({ activeArtboardId: id });
}

export function toggleCmykSoftProof(): boolean {
  const next = !studio.get().cmykSoftProof;
  studio.set({
    cmykSoftProof: next,
    proof: next ? "cmyk" : studio.get().proof === "cmyk" ? "off" : studio.get().proof,
  });
  toast(next ? "CMYK Soft-Proof enabled (print gamut estimate)." : "CMYK Soft-Proof off.");
  return next;
}

let systemFontsPromise: Promise<string[]> | null = null;
export function loadSystemFonts(): Promise<string[]> {
  systemFontsPromise ??= listSystemFonts().then((fonts) => {
    studio.set({ systemFonts: fonts });
    return fonts;
  });
  return systemFontsPromise;
}
