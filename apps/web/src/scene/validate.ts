// Runtime validation of FigSmithDocV1 against identical shapes and semantic
// constraints (§1: "TS must validate runtime JSON ... before use").
// Closed records: unknown or missing keys reject before mutation. No repair.
import { escapePointer, fractionDigits } from "./canonical";
import { JOURNAL_SPECS, PALETTES } from "./registry";
import type { FigSmithDocV1, SceneNode } from "./types";

export class ValidationError extends Error {
  constructor(message: string, readonly pointer: string) {
    super(`${message} (${pointer || "/"})`);
  }
}

type Spec = (v: unknown, p: string) => void;
const fail = (msg: string, p: string): never => {
  throw new ValidationError(msg, p);
};

const ID_RE = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/;
const HEX_RE = /^#[0-9A-F]{6}$/;
const TINT_HEX_RE = /^#[0-9A-Fa-f]{6}$/;
const HASH_RE = /^[0-9a-f]{64}$/;
const PAINT_RE = /^(#[0-9A-F]{6}|slot[1-6]|stroke)$/;
const CTRL_RE = /[\x00-\x1F\x7F]/;
const MAX_ABS = 100000;

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

const str: Spec = (v, p) => {
  if (typeof v !== "string") fail("expected string", p);
};
const bool: Spec = (v, p) => {
  if (typeof v !== "boolean") fail("expected boolean", p);
};
const id: Spec = (v, p) => {
  if (typeof v !== "string" || !ID_RE.test(v)) fail("invalid id", p);
};
const hex: Spec = (v, p) => {
  if (typeof v !== "string" || !HEX_RE.test(v)) fail("invalid #RRGGBB color", p);
};
const tintHex: Spec = (v, p) => {
  if (typeof v !== "string" || !TINT_HEX_RE.test(v)) fail("invalid tint #RRGGBB color", p);
};
const cleanStr = (maxChars: number): Spec => (v, p) => {
  if (typeof v !== "string") fail("expected string", p);
  const s = v as string;
  if ([...s].length > maxChars || CTRL_RE.test(s)) fail("invalid string value", p);
};
const hash: Spec = (v, p) => {
  if (typeof v !== "string" || !HASH_RE.test(v)) fail("invalid sha256", p);
};
const paint: Spec = (v, p) => {
  if (typeof v !== "string" || !PAINT_RE.test(v)) fail("invalid paint", p);
};
const num = (opts: { min?: number; max?: number; places?: number; minExclusive?: boolean } = {}): Spec => (v, p) => {
  if (typeof v !== "number" || !Number.isFinite(v)) return fail("expected finite number", p);
  if (Object.is(v, -0)) fail("negative zero", p);
  const places = opts.places ?? 6;
  if (!Number.isInteger(v) && fractionDigits(v) > places) fail(`more than ${places} fractional digits`, p);
  if (opts.min !== undefined && (opts.minExclusive ? v <= opts.min : v < opts.min)) fail(`below minimum ${opts.min}`, p);
  if (opts.max !== undefined && v > opts.max) fail(`above maximum ${opts.max}`, p);
};
const int = (min = 0, max = 2147483647): Spec => (v, p) => {
  if (typeof v !== "number" || !Number.isInteger(v)) return fail("expected integer", p);
  if (v < min || v > max) fail("integer out of range", p);
};
const mm = num({ min: -MAX_ABS, max: MAX_ABS, places: 3 });
const mmPos = num({ min: 0, max: MAX_ABS, places: 3, minExclusive: true });
const mmNonNeg = num({ min: 0, max: MAX_ABS, places: 3 });
const pt = num({ min: 0, max: 10000, places: 3, minExclusive: true });
const deg = num({ min: -180, max: 179.999, places: 3 });
const unit = num({ min: 0, max: 1 });
const lit = (...vals: unknown[]): Spec => (v, p) => {
  if (!vals.includes(v)) fail(`expected one of ${vals.map(String).join("|")}`, p);
};
const nullable = (s: Spec): Spec => (v, p) => {
  if (v !== null) s(v, p);
};
const arr = (s: Spec, min = 0, max = Infinity): Spec => (v, p) => {
  if (!Array.isArray(v)) return fail("expected array", p);
  if (v.length < min || v.length > max) fail(`array length outside ${min}..${max}`, p);
  v.forEach((x, i) => s(x, `${p}/${i}`));
};
const tuple = (...specs: Spec[]): Spec => (v, p) => {
  if (!Array.isArray(v) || v.length !== specs.length) return fail(`expected ${specs.length}-tuple`, p);
  specs.forEach((s, i) => s(v[i], `${p}/${i}`));
};
const uniqueSorted: Spec = (v, p) => {
  const a = v as string[];
  for (let i = 1; i < a.length; i++) if (!(a[i - 1] < a[i])) fail("set array must be unique and sorted", p);
};
function obj(shape: Record<string, Spec>, optional: string[] = []): Spec {
  const keys = Object.keys(shape);
  return (v, p) => {
    if (!isObj(v)) return fail("expected object", p);
    for (const k of Object.keys(v)) if (!(k in shape)) fail(`unknown field "${k}"`, `${p}/${escapePointer(k)}`);
    for (const k of keys) {
      if (!(k in v)) {
        if (optional.includes(k)) continue;
        fail(`missing field "${k}"`, `${p}/${escapePointer(k)}`);
      }
      shape[k](v[k], `${p}/${escapePointer(k)}`);
    }
  };
}
const record = (s: Spec): Spec => (v, p) => {
  if (!isObj(v)) return fail("expected map", p);
  for (const [k, x] of Object.entries(v)) {
    id(k, `${p}/${escapePointer(k)}`);
    s(x, `${p}/${escapePointer(k)}`);
  }
};

const point = tuple(mm, mm);
const box = obj({ x: mm, y: mm, w: mmNonNeg, h: mmNonNeg });
const size = tuple(int(1), int(1));
const base = { id, name: str, visible: bool, locked: bool, opacity: unit, creditIds: (v: unknown, p: string) => { arr(id)(v, p); uniqueSorted(v, p); } };
const pose = { originMm: point, rotationDeg: deg, scale: num({ min: 0.000001, max: 10000, minExclusive: false }), flipX: bool, flipY: bool, shadow: bool };
const POSE_OPT = ["flipX", "flipY", "shadow"];
const spine = obj({
  start: point,
  segments: arr(obj({ c1: point, c2: point, end: point }), 1, 256),
  closed: bool,
});
const endpoint = obj({ nodeId: id, port: id });
const run = obj({ text: (v, p) => { str(v, p); if ((v as string).length === 0) fail("empty run", p); }, bold: bool, italic: bool, baseline: lit("normal", "sub", "super"), ink: paint });
const overrideKeys = ["slot1", "slot2", "slot3", "slot4", "slot5", "slot6", "stroke"];
const overrides: Spec = (v, p) => {
  if (!isObj(v)) return fail("expected object", p);
  for (const [k, x] of Object.entries(v)) {
    if (!overrideKeys.includes(k)) fail(`unknown override "${k}"`, `${p}/${k}`);
    hex(x, `${p}/${k}`);
  }
};
const well = obj({ value: nullable(num({ min: -1e9, max: 1e9 })), status: lit("ok", "missing", "overflow", "undetermined"), fill: nullable(paint) });
const colorRamp = obj({ low: hex, high: hex, min: num({ min: -1e9, max: 1e9 }), max: num({ min: -1e9, max: 1e9 }) }, ["min", "max"]);

const NODE_SPECS: Record<SceneNode["type"], Spec> = {
  icon: obj(
    {
      ...base, ...pose, type: lit("icon"), iconId: id, widthMm: mmPos, style: lit("studio", "original"), overrides,
      tintHex, tintAmount: num({ min: 0, max: 0.25 }),
    },
    [...POSE_OPT, "tintHex", "tintAmount"],
  ),
  parametric_membrane: obj(
    {
      ...base, ...pose, type: lit("parametric_membrane"), spine,
      thicknessMm: num({ min: 0.5, max: 12, places: 3 }), headRadiusMm: num({ min: 0.1, max: 2, places: 3 }), spacingMm: num({ min: 0.2, max: 6, places: 3 }),
      head: paint, tail: paint,
      docks: arr(obj({ iconId: id, t: unit, gapMm: num({ min: 0.1, max: 20, places: 3 }), side: lit("left", "right") })),
    },
    POSE_OPT,
  ),
  parametric_dna: obj(
    {
      ...base, ...pose, type: lit("parametric_dna"), spine, pitchMm: num({ min: 1, max: 40, places: 3 }), amplitudeMm: num({ min: 0.1, max: 10, places: 3 }),
      phaseDeg: lit(130), bpPerTurn: lit(10.5), rungs: bool, strands: tuple(paint, paint),
    },
    POSE_OPT,
  ),
  microplate: obj(
    {
      ...base,
      ...pose,
      type: lit("microplate"),
      format: lit(6, 12, 24, 48, 96, 384),
      widthMm: mmPos,
      wells: arr(well, 0, 384),
      sourceId: nullable(id),
      colorEncoding: lit("categorical", "continuous"),
      colorRamp,
      showColorbar: bool,
      units: cleanStr(64),
    },
    [...POSE_OPT, "colorEncoding", "colorRamp", "showColorbar", "units"],
  ),
  labware: obj(
    { ...base, ...pose, type: lit("labware"), kind: lit("tube", "flask", "beaker", "syringe", "dish"), widthMm: mmPos, heightMm: mmPos, fraction: unit, liquid: paint },
    POSE_OPT,
  ),
  connector: obj(
    {
      ...base, type: lit("connector"), from: endpoint, to: endpoint,
      kind: lit("activation", "inhibition", "catalysis", "transport", "binding", "bidirectional", "stimulation", "modulation", "necessary_stimulation"),
      route: lit("straight", "orthogonal", "curve"), stroke: paint, strokePt: pt,
      bendMm: num({ min: -120, max: 120, places: 6 }),
      badge: cleanStr(24),
    },
    ["bendMm", "badge"],
  ),
  text: obj({ ...base, ...pose, type: lit("text"), runs: arr(run, 1, 256), fontPt: pt, align: lit("left", "center", "right") }, POSE_OPT),
  shape: obj(
    {
      ...base, ...pose, type: lit("shape"), kind: lit("rect", "ellipse", "line"),
      widthMm: mmNonNeg, heightMm: mmNonNeg, radiusMm: mmNonNeg,
      fill: nullable(paint), stroke: nullable(paint), strokePt: num({ min: 0, max: 10000, places: 3 }),
      strokeDash: lit("solid", "dashed", "dotted"),
    },
    [...POSE_OPT, "strokeDash"],
  ),
  linked_panel: obj({ ...base, ...pose, type: lit("linked_panel"), sourceId: id, widthMm: mmPos, heightMm: mmPos }, POSE_OPT),
  group: obj({ ...base, ...pose, type: lit("group"), children: arr(id), panel: nullable(obj({ frame: box, letter: str, labelPt: pt, offsetMm: point })) }, POSE_OPT),
  scale_bar: obj({
    ...base, type: lit("scale_bar"), panelId: id, lengthUm: num({ min: 0.000001, max: 1e9, minExclusive: false }), unit: lit("nm", "µm", "mm"),
    corner: lit("tl", "tr", "bl", "br"), insetMm: point, ink: paint, strokePt: pt, fontPt: pt,
  }),
};

const node: Spec = (v, p) => {
  if (!isObj(v)) return fail("expected node object", p);
  const t = v.type as SceneNode["type"];
  const s = NODE_SPECS[t];
  if (!s) fail(`unknown node type "${String(t)}"`, `${p}/type`);
  s(v, p);
};

const license = lit("CC0-1.0", "PDM-1.0", "US-Gov-PD", "MIT", "BSD-2-Clause", "BSD-3-Clause", "CC-BY-3.0", "CC-BY-4.0");
const credit = obj({
  id, title: str, source: str, source_url: str, author: str, spdx: license, zero_attribution_eligible: bool,
  normalization_tier: lit("HarmonizeFull", "HarmonizePreserveShading", "CompositeMultiSlot", "PreserveVerbatimSanitized"),
  sha256_raw: hash, sha256_norm: hash, sha256_verbatim: hash, modifications_history: arr(str),
  tags: arr(str), viewBox: tuple(num({ min: 0, minExclusive: true }), num({ min: 0, minExclusive: true })),
  ports: arr(obj({ name: id, x: num(), y: num() })), notice: str,
});
const selector = obj({ app: lit("pstash", "flowcyto", "sigcurve", "pixelogy", "local"), file: str, kind: lit("map", "gate", "plot", "plate", "panel", "image"), key: id });
const presetSpec = lit(...Object.keys(JOURNAL_SPECS));
const media = obj({ mime: lit("image/svg+xml", "image/png", "application/json"), sha256: hash, bytes: int(), nativePx: nullable(size), umPerPx: nullable(num({ min: 0, minExclusive: true })), embeddedBarVerified: bool });
const evidence = obj({
  sourceSha256: hash, rawInputSha256s: arr(hash), reproScriptSha256: nullable(hash), appVersion: str,
  modality: lit("plot", "map", "plate", "blot", "fluorescence", "brightfield", "histology", "em", "spatial_if", "other"),
  audit: nullable(arr(obj({ code: id, severity: lit("error", "warning") }))), media,
});
const source = obj({
  selector,
  render: obj({ preset: presetSpec, widthMm: mmPos, heightMm: mmPos, dpi: int(1), format: lit("svg", "png", "plate") }),
  history: arr(evidence, 1),
});

const docShape = obj({
  schemaVersion: lit("figsmith-v1.0.0"), documentId: id, title: str, journalPreset: presetSpec,
  artboard: obj({ unit: lit("mm"), widthMm: mmPos, heightMm: mmPos, bleedMm: mmNonNeg, backgroundHex: lit("#FFFFFF", "#0F172A") }),
  theme: obj({ paletteId: lit(...Object.keys(PALETTES)), slots: tuple(hex, hex, hex, hex, hex, hex), stroke: hex }),
  layers: arr(obj({ id, name: str, visible: bool, locked: bool, roots: arr(id) }), 1),
  nodes: record(node), attribution: record(credit), provenance: record(source),
  captionPanelRefs: nullable(arr(str)),
});

/** Validate shape + semantic constraints. Throws ValidationError with a JSON pointer. */
export function validateDoc(v: unknown): FigSmithDocV1 {
  if (!isObj(v)) fail("document must be an object", "");
  if ((v as Record<string, unknown>).schemaVersion !== "figsmith-v1.0.0") fail("unsupported schemaVersion", "/schemaVersion");
  docShape(v, "");
  const doc = v as FigSmithDocV1;
  checkSemantics(doc);
  return doc;
}

export function checkSemantics(doc: FigSmithDocV1): void {
  const seenLayer = new Set<string>();
  const placed = new Map<string, string>();
  for (const [k, n] of Object.entries(doc.nodes)) if (n.id !== k) fail("map key must equal node id", `/nodes/${escapePointer(k)}/id`);
  const visit = (nid: string, p: string, depth: number) => {
    if (depth > 64) fail("depth exceeds 64", p);
    if (!(nid in doc.nodes)) fail(`dangling reference "${nid}"`, p);
    if (placed.has(nid)) fail(`node "${nid}" placed more than once`, p);
    placed.set(nid, p);
    const n = doc.nodes[nid];
    if (n.type === "group") n.children.forEach((c, i) => visit(c, `/nodes/${escapePointer(nid)}/children/${i}`, depth + 1));
  };
  doc.layers.forEach((l, li) => {
    if (seenLayer.has(l.id)) fail("duplicate layer id", `/layers/${li}/id`);
    seenLayer.add(l.id);
    l.roots.forEach((r, ri) => visit(r, `/layers/${li}/roots/${ri}`, 1));
  });
  for (const k of Object.keys(doc.nodes)) if (!placed.has(k)) fail(`node "${k}" is not placed in any layer`, `/nodes/${escapePointer(k)}`);
  for (const n of Object.values(doc.nodes)) {
    const p = `/nodes/${escapePointer(n.id)}`;
    for (const c of n.creditIds) if (!(c in doc.attribution)) fail(`credit "${c}" missing from attribution ledger`, `${p}/creditIds`);
    if (n.type === "icon") {
      if (!n.creditIds.includes(n.iconId)) fail("icon credit must be listed in creditIds", `${p}/creditIds`);
    }
    if (n.type === "connector") {
      for (const e of [n.from, n.to]) if (!(e.nodeId in doc.nodes)) fail("connector endpoint dangling", `${p}`);
      if (n.from.nodeId === n.to.nodeId && n.from.port === n.to.port) fail("connector endpoints must be distinct", p);
    }
    if (n.type === "scale_bar" && !(n.panelId in doc.nodes)) fail("scale bar panel dangling", `${p}/panelId`);
    if (n.type === "linked_panel" && !(n.sourceId in doc.provenance)) fail("linked panel source missing", `${p}/sourceId`);
    if (n.type === "microplate") {
      if (n.sourceId !== null && !(n.sourceId in doc.provenance)) fail("plate source missing", `${p}/sourceId`);
      if (n.wells.length !== 0 && n.wells.length !== n.format) fail("well count must equal format", `${p}/wells`);
      n.wells.forEach((w, i) => {
        if ((w.status === "ok") !== (w.value !== null)) fail("only ok wells carry a value", `${p}/wells/${i}`);
      });
      if (n.colorRamp) {
        const min = n.colorRamp.min ?? 0;
        const max = n.colorRamp.max ?? 1;
        if (!(min < max)) fail("colorRamp min must be less than max", `${p}/colorRamp`);
      }
    }
    if (n.type === "parametric_membrane") {
      if (n.headRadiusMm * 2 > n.thicknessMm || n.headRadiusMm * 2 > n.spacingMm + 1e-9) fail("head diameter must be ≤ thickness and spacing", `${p}/headRadiusMm`);
      const seen = new Set<string>();
      n.docks.forEach((d, i) => {
        if (seen.has(d.iconId)) fail("at most one dock per icon", `${p}/docks/${i}`);
        seen.add(d.iconId);
        if (doc.nodes[d.iconId]?.type !== "icon") fail("dock must reference an icon node", `${p}/docks/${i}/iconId`);
      });
    }
    if (n.type === "shape") {
      const visibleStroke = n.stroke !== null && n.strokePt > 0;
      if (n.kind === "line") {
        if (!visibleStroke) fail("line requires a visible stroke", `${p}/stroke`);
        if (n.widthMm === 0 && n.heightMm === 0) fail("line cannot have zero length", `${p}/widthMm`);
      } else {
        if (n.fill === null && !visibleStroke) fail("shape requires a visible fill or stroke", p);
        if (n.widthMm === 0 || n.heightMm === 0) fail("only lines may have a zero dimension", p);
      }
      if (n.kind !== "rect" && n.radiusMm !== 0) fail("radius only for rectangles", `${p}/radiusMm`);
      if (n.radiusMm > Math.min(n.widthMm, n.heightMm) / 2 + 1e-9) fail("radius exceeds half the shorter side", `${p}/radiusMm`);
    }
    if (n.type === "text" && !n.runs.some((r) => r.text.length > 0)) fail("text needs a nonempty run", `${p}/runs`);
  }
  for (const [k, s] of Object.entries(doc.provenance)) {
    if (!(k in doc.nodes)) fail("provenance key must match an owning node", `/provenance/${escapePointer(k)}`);
    void s;
  }
}
