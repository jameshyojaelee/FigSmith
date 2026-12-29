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
const CTRL_RE = /[\x00-\x1F\x7F-\x9F]/;
const MULTILINE_CTRL_RE = /[\x00-\x09\x0B-\x1F\x7F-\x9F]/;
const FONT_FAMILY_RE = /^[A-Za-z0-9 _.\-+]{1,64}$/;
const MAX_ABS = 100000;
/** Maximum total expanded nodes across nested repeats and symbol references (matches Rust `instances::MAX_EXPANDED_NODES`). */
export const MAX_EXPANDED_NODES = 20_000;
export const MAX_EXPANDED_INSTANCES = MAX_EXPANDED_NODES;
/** Maximum total points across all series in a single DataBoundPlotNode. */
export const MAX_DATA_PLOT_POINTS = 20_000;

function ownGet<T>(map: Record<string, T> | undefined, key: string): T | undefined {
  return map && Object.hasOwn(map, key) ? map[key] : undefined;
}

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
const cleanMultilineStr = (maxChars: number): Spec => (v, p) => {
  if (typeof v !== "string") fail("expected string", p);
  const s = v as string;
  if ([...s].length > maxChars || MULTILINE_CTRL_RE.test(s)) fail("invalid multiline string value", p);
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
    for (const k of Object.keys(v)) if (!Object.hasOwn(shape, k)) fail(`unknown field "${k}"`, `${p}/${escapePointer(k)}`);
    for (const k of keys) {
      if (!Object.hasOwn(v, k)) {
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
const blendMode = lit("normal", "multiply", "screen", "overlay", "darken", "lighten");
const visualRole = lit("context", "support", "focal", "control");
const editorialShader = lit("ambient_contact", "rim_bevel", "stipple");
const booleanOp = lit("unite", "subtract", "intersect", "exclude");
const VALID_SPECIES_MODES = new Set([
  "auto",
  "human",
  "human_hgnc",
  "hgnc",
  "mouse",
  "mouse_mgi",
  "mgi",
  "bacterial",
  "prokaryotic",
  "zebrafish_zfin",
  "zebrafish",
  "zfin",
  "drosophila_flybase",
  "drosophila",
  "flybase",
  "wormbase_celegans",
  "wormbase",
  "celegans",
  "yeast_sgd",
  "yeast",
  "sgd",
]);
const VALID_PROTEIN_FORMATS = new Set(["pdb", "mmcif", "cif"]);
const STUDIO_SLUG_RE = /^[a-z0-9][a-z0-9-]{0,63}$/;
const MOTION_TOKEN_RE = /^[a-z0-9][a-z0-9._-]{0,63}$/;

const speciesMode: Spec = (v, p) => {
  if (typeof v !== "string" || !VALID_SPECIES_MODES.has(v.toLowerCase())) fail("invalid speciesMode", p);
};
const proteinFormat: Spec = (v, p) => {
  if (typeof v !== "string" || !VALID_PROTEIN_FORMATS.has(v.toLowerCase())) fail("invalid protein format", p);
};
const studioSlugSpec: Spec = (v, p) => {
  if (typeof v !== "string" || !STUDIO_SLUG_RE.test(v)) fail("invalid studio slug", p);
};
const motionTokenSpec: Spec = (v, p) => {
  if (typeof v !== "string" || !MOTION_TOKEN_RE.test(v)) fail("invalid motion hook token", p);
};
const backgroundHexSpec = lit("#FFFFFF", "#0F172A", "#0D1017", "transparent");
const proteinRenderStyle = lit("cartoon_ribbon", "goodsell_silhouette", "backbone_tube", "surface_dots");
const proteinColorMode = lit("secondary_structure", "alphafold_plddt", "chain", "hydrophobicity", "monochrome");
const base = {
  id, name: str, visible: bool, locked: bool, opacity: unit,
  creditIds: (v: unknown, p: string) => { arr(id)(v, p); uniqueSorted(v, p); },
  blendMode,
  visualRole,
  editorialShader,
};
const BASE_OPT = ["blendMode", "visualRole", "editorialShader"];
const pose = {
  originMm: point,
  rotationDeg: deg,
  scale: num({ min: 0.000001, max: 10000, minExclusive: false }),
  scaleX: num({ min: 0, max: 1000, minExclusive: true }),
  scaleY: num({ min: 0, max: 1000, minExclusive: true }),
  skewXDeg: num({ min: -80, max: 80, places: 3 }),
  skewYDeg: num({ min: -80, max: 80, places: 3 }),
  flipX: bool,
  flipY: bool,
  shadow: bool,
};
const POSE_OPT = [...BASE_OPT, "scaleX", "scaleY", "skewXDeg", "skewYDeg", "flipX", "flipY", "shadow"];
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
const pathAnchor = obj(
  { x: mm, y: mm, inX: mm, inY: mm, outX: mm, outY: mm, smooth: bool },
  ["inX", "inY", "outX", "outY", "smooth"],
);
const strokeMarker = lit("none", "arrow", "tbar", "circle", "diamond");
const dashArr = arr(num({ min: 0.001, max: 1000, places: 3 }), 1, 64);
const artboardGuide = obj({ id, axis: lit("x", "y"), posMm: mm });

const gradientStop = obj({ offset: unit, color: paint, opacity: unit }, ["opacity"]);
const gradientStops: Spec = (v, p) => {
  arr(gradientStop, 2, 16)(v, p);
  const stops = v as { offset: number }[];
  for (let i = 1; i < stops.length; i++) {
    if (stops[i].offset < stops[i - 1].offset) fail("gradient stop offsets must be monotonic non-decreasing", `${p}/${i}/offset`);
  }
};
const linearGradientSpec = obj({
  kind: lit("linear"),
  angleDeg: num({ min: -180, max: 360, places: 3 }),
  stops: gradientStops,
});
const radialGradientSpec = obj(
  {
    kind: lit("radial"),
    cx: unit,
    cy: unit,
    fx: unit,
    fy: unit,
    r: num({ min: 0, max: 1, minExclusive: true }),
    stops: gradientStops,
  },
  ["cx", "cy", "fx", "fy", "r"],
);
const fillGradient: Spec = (v, p) => {
  if (!isObj(v)) return fail("expected gradient object", p);
  if (v.kind === "linear") linearGradientSpec(v, p);
  else if (v.kind === "radial") radialGradientSpec(v, p);
  else fail(`unknown fillGradient kind "${String(v.kind)}"`, `${p}/kind`);
};
const fillPattern = obj(
  {
    kind: lit("hatch45", "hatch135", "crosshatch", "dots", "horizontal", "vertical"),
    color: paint,
    background: nullable(paint),
    spacingMm: num({ min: 0, max: 20, places: 3, minExclusive: true }),
    strokePt: pt,
  },
  ["background", "strokePt"],
);
const extraStroke = obj(
  {
    stroke: paint,
    strokePt: pt,
    dash: arr(num({ min: 0.001, max: 1000, places: 3 }), 0, 16),
    opacity: unit,
    underFill: bool,
  },
  ["dash", "opacity", "underFill"],
);
const extraStrokes = arr(extraStroke, 0, 8);
const normRectBase = obj({
  x: unit,
  y: unit,
  w: num({ min: 0, max: 1, minExclusive: true }),
  h: num({ min: 0, max: 1, minExclusive: true }),
});
const normRect: Spec = (v, p) => {
  normRectBase(v, p);
  const r = v as { x: number; y: number; w: number; h: number };
  if (r.x + r.w > 1.0001) fail("normRect x + w exceeds 1", p);
  if (r.y + r.h > 1.0001) fail("normRect y + h exceeds 1", p);
};
const zoomSource = obj(
  {
    panelId: id,
    rectNorm: normRect,
    showCalloutLines: bool,
    stroke: paint,
    strokePt: pt,
  },
  ["showCalloutLines", "stroke", "strokePt"],
);
const subPath = obj({ anchors: arr(pathAnchor, 2, 4096), closed: bool });
const widthStop = obj({ t: unit, leftMm: mmNonNeg, rightMm: mmNonNeg });
const widthProfile: Spec = (v, p) => {
  arr(widthStop, 2, 128)(v, p);
  const stops = v as { t: number }[];
  for (let i = 1; i < stops.length; i++) {
    if (stops[i].t < stops[i - 1].t) fail("widthProfile stop t must be monotonic non-decreasing", `${p}/${i}/t`);
  }
};
const nibAngleDeg = num({ min: -180, max: 180, places: 6 });
const PDB_CTRL_RE = /[\x00-\x08\x0B\x0C\x0E-\x1F]/;
const pdbOrCifSpec: Spec = (v, p) => {
  if (typeof v !== "string") fail("expected string", p);
  const s = v as string;
  if (s.trim().length === 0) fail("pdbOrCif must be non-empty", p);
  if (s.length > 16_000_000 || PDB_CTRL_RE.test(s)) fail("invalid pdbOrCif payload", p);
};
const finiteF64 = (opts: { min?: number; max?: number } = {}): Spec => (v, p) => {
  if (typeof v !== "number" || !Number.isFinite(v)) return fail("expected finite number", p);
  if (Object.is(v, -0)) fail("negative zero", p);
  if (opts.min !== undefined && v < opts.min) fail(`below minimum ${opts.min}`, p);
  if (opts.max !== undefined && v > opts.max) fail(`above maximum ${opts.max}`, p);
};
const cameraQuatSpec: Spec = (v, p) => {
  tuple(finiteF64(), finiteF64(), finiteF64(), finiteF64())(v, p);
  const q = v as [number, number, number, number];
  const norm2 = q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3];
  const norm = Math.sqrt(norm2);
  if (!Number.isFinite(norm2) || !Number.isFinite(norm) || norm <= 1e-9) {
    fail("cameraQuat must have non-zero finite norm", p);
  }
};
const proteinZoomSpec = finiteF64({ min: 0.05, max: 20 });
const nonEmptyCleanStr = (maxChars: number): Spec => (v, p) => {
  cleanStr(maxChars)(v, p);
  if ((v as string).trim().length === 0) fail("expected non-empty string", p);
};
const fontFamilySpec: Spec = (v, p) => {
  if (typeof v !== "string" || !FONT_FAMILY_RE.test(v) || v.trim().length === 0) {
    fail("invalid fontFamily", p);
  }
};
const repeatRadialSpec = obj(
  {
    kind: lit("radial"),
    count: int(2, 64),
    radiusMm: mmNonNeg,
    startAngleDeg: num({ min: -180, max: 360, places: 3 }),
    rotateItems: bool,
  },
  ["startAngleDeg", "rotateItems"],
);
const repeatGridBase = obj({
  kind: lit("grid"),
  rows: int(1, 32),
  cols: int(1, 32),
  gapXMm: num({ min: -1000, max: 1000, places: 3 }),
  gapYMm: num({ min: -1000, max: 1000, places: 3 }),
});
const repeatGridSpec: Spec = (v, p) => {
  repeatGridBase(v, p);
  const g = v as { rows: number; cols: number };
  if (g.rows * g.cols > 256) fail("grid repeat rows * cols exceeds 256", p);
};
const repeatPathSpec = obj(
  {
    kind: lit("path"),
    pathId: id,
    count: int(2, 64),
    alignTangent: bool,
  },
  ["alignTangent"],
);
const repeatSpec: Spec = (v, p) => {
  if (!isObj(v)) return fail("expected repeat object", p);
  if (v.kind === "radial") repeatRadialSpec(v, p);
  else if (v.kind === "grid") repeatGridSpec(v, p);
  else if (v.kind === "path") repeatPathSpec(v, p);
  else fail(`unknown repeat kind "${String(v.kind)}"`, `${p}/kind`);
};

const dataPlotKind = lit(
  "scatter",
  "volcano",
  "dot_plot",
  "violin_box",
  "kaplan_meier",
  "dose_response",
  "bar_points",
);
const dataPlotShape = lit("circle", "square", "triangle", "diamond");
const dataPlotRange = tuple(finiteF64(), finiteF64());
const dataPlotPoint = obj(
  {
    x: finiteF64(),
    y: finiteF64(),
    size: finiteF64({ min: 0 }),
    label: cleanStr(256),
    highlight: bool,
    yLow: finiteF64(),
    yHigh: finiteF64(),
  },
  ["size", "label", "highlight", "yLow", "yHigh"],
);
const dataPlotSeries = obj(
  {
    id,
    label: cleanStr(256),
    color: tintHex,
    shape: dataPlotShape,
    points: arr(dataPlotPoint, 0, MAX_DATA_PLOT_POINTS),
  },
  ["shape"],
);
const dataPlotRefLine = obj(
  {
    axis: lit("x", "y"),
    value: finiteF64(),
    label: cleanStr(256),
    dashed: bool,
    color: tintHex,
  },
  ["label", "dashed", "color"],
);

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
  parametric_protein: obj(
    {
      ...base,
      ...pose,
      type: lit("parametric_protein"),
      pdbOrCif: pdbOrCifSpec,
      widthMm: mmPos,
      heightMm: mmPos,
      format: proteinFormat,
      renderStyle: proteinRenderStyle,
      colorMode: proteinColorMode,
      cameraQuat: cameraQuatSpec,
      zoom: proteinZoomSpec,
      pinnedResidues: arr(nonEmptyCleanStr(64), 0, 256),
    },
    [
      ...POSE_OPT,
      "format",
      "renderStyle",
      "colorMode",
      "cameraQuat",
      "zoom",
      "pinnedResidues",
    ],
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
      route: lit("straight", "orthogonal", "curve", "auto_orthogonal", "auto_organic"), stroke: paint, strokePt: pt,
      bendMm: num({ min: -120, max: 120, places: 6 }),
      badge: cleanStr(24),
    },
    [...BASE_OPT, "bendMm", "badge"],
  ),
  text: obj(
    {
      ...base, ...pose, type: lit("text"), runs: arr(run, 1, 256), fontPt: pt, align: lit("left", "center", "right"),
      fontFamily: fontFamilySpec,
      boxWidthMm: mmPos,
      lineHeight: num({ min: 0.8, max: 3.0 }),
      letterSpacingEm: num({ min: -0.2, max: 1.0 }),
      pathId: id,
      pathOffset: unit,
      haloHex: hex,
      haloPt: pt,
      outlined: bool,
      bioTypeset: bool,
      speciesMode,
    },
    [...POSE_OPT, "fontFamily", "boxWidthMm", "lineHeight", "letterSpacingEm", "pathId", "pathOffset", "haloHex", "haloPt", "outlined", "bioTypeset", "speciesMode"],
  ),
  shape: obj(
    {
      ...base, ...pose, type: lit("shape"), kind: lit("rect", "ellipse", "line", "polygon", "star", "callout", "bracket"),
      widthMm: mmNonNeg, heightMm: mmNonNeg, radiusMm: mmNonNeg,
      cornerRadiusMm: mmNonNeg,
      fill: nullable(paint),
      fillGradient,
      fillPattern,
      stroke: nullable(paint), strokePt: num({ min: 0, max: 10000, places: 3 }),
      extraStrokes,
      strokeDash: lit("solid", "dashed", "dotted"),
      dash: dashArr,
      sides: int(3, 64),
      innerRadiusRatio: num({ min: 0.05, max: 0.99, places: 6 }),
    },
    [...POSE_OPT, "cornerRadiusMm", "fillGradient", "fillPattern", "extraStrokes", "strokeDash", "dash", "sides", "innerRadiusRatio"],
  ),
  vector_path: obj(
    {
      ...base,
      ...pose,
      type: lit("vector_path"),
      anchors: arr(pathAnchor, 2, 4096),
      closed: bool,
      fill: nullable(paint),
      fillGradient,
      fillPattern,
      stroke: nullable(paint),
      strokePt: num({ min: 0, max: 10000, places: 3 }),
      extraStrokes,
      dash: dashArr,
      lineCap: lit("butt", "round", "square"),
      lineJoin: lit("miter", "round", "bevel"),
      markerStart: strokeMarker,
      markerEnd: strokeMarker,
      subpaths: arr(subPath, 0, 64),
      fillRule: lit("nonzero", "evenodd"),
      widthProfile,
      nibAngleDeg,
    },
    [...POSE_OPT, "fillGradient", "fillPattern", "extraStrokes", "dash", "lineCap", "lineJoin", "markerStart", "markerEnd", "subpaths", "fillRule", "widthProfile", "nibAngleDeg"],
  ),
  linked_panel: obj(
    {
      ...base, ...pose, type: lit("linked_panel"), sourceId: id, widthMm: mmPos, heightMm: mmPos,
      cropRect: normRect,
      clipShape: lit("rect", "circle", "rounded_rect"),
      clipRadiusMm: mmNonNeg,
      zoomSource,
    },
    [...POSE_OPT, "cropRect", "clipShape", "clipRadiusMm", "zoomSource"],
  ),
  group: obj(
    {
      ...base, ...pose, type: lit("group"), children: arr(id),
      panel: nullable(obj({ frame: box, letter: str, labelPt: pt, offsetMm: point })),
      clipChildId: id,
      symbolRef: id,
      repeat: repeatSpec,
      booleanOp,
    },
    [...POSE_OPT, "clipChildId", "symbolRef", "repeat", "booleanOp"],
  ),
  scale_bar: obj(
    {
      ...base, type: lit("scale_bar"), panelId: id, lengthUm: num({ min: 0.000001, max: 1e9, minExclusive: false }), unit: lit("nm", "µm", "mm"),
      corner: lit("tl", "tr", "bl", "br"), insetMm: point, ink: paint, strokePt: pt, fontPt: pt,
    },
    BASE_OPT,
  ),
  data_plot: obj(
    {
      ...base,
      ...pose,
      type: lit("data_plot"),
      widthMm: mmPos,
      heightMm: mmPos,
      plotKind: dataPlotKind,
      title: cleanStr(256),
      xLabel: cleanStr(256),
      yLabel: cleanStr(256),
      showIndividuals: bool,
      showLegend: bool,
      showTrend: bool,
      xRange: dataPlotRange,
      yRange: dataPlotRange,
      series: arr(dataPlotSeries, 0, 64),
      referenceLines: arr(dataPlotRefLine, 0, 64),
      sourceFile: cleanStr(1024),
      sourceSha256: hash,
      fontSizePt: pt,
    },
    [
      ...POSE_OPT,
      "title",
      "xLabel",
      "yLabel",
      "showIndividuals",
      "showLegend",
      "showTrend",
      "xRange",
      "yRange",
      "referenceLines",
      "sourceFile",
      "sourceSha256",
      "fontSizePt",
    ],
  ),
};

const node: Spec = (v, p) => {
  if (!isObj(v)) return fail("expected node object", p);
  const t = v.type;
  const s = typeof t === "string" && Object.hasOwn(NODE_SPECS, t) ? NODE_SPECS[t as SceneNode["type"]] : undefined;
  if (!s) return fail(`unknown node type "${String(t)}"`, `${p}/type`);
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
const selector = obj(
  { app: studioSlugSpec, file: str, kind: lit("map", "gate", "plot", "plate", "panel", "image"), key: id, artifactId: id },
  ["artifactId"],
);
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

const motionPreset = lit(
  "tweet-16x9",
  "social-square-1x1",
  "reel-9x16",
  "journal-abstract-16x9",
  "talk-slide-16x9",
);
const motionBackdrop = lit("paper", "obsidian", "warm-desk");
const motionEasing = lit("linear", "ease_out", "ease_in_out", "spring");
const motionCamera = tuple(mm, mm, num({ min: 1.0, max: 8.0 }));
const motionCitation = obj({ title: nullable(cleanStr(240)), doi: nullable(cleanStr(255)) });
const motionSpotlight = obj({ nodeIds: arr(id, 1, 4096), dimOpacity: num({ min: 0.1, max: 1.0 }) });
const motionBeat = obj({
  id,
  title: cleanStr(80),
  caption: cleanMultilineStr(180),
  startS: num({ min: 0, max: 120 }),
  endS: num({ min: 0, max: 120, minExclusive: true }),
  camera: nullable(motionCamera),
  spotlight: nullable(motionSpotlight),
});
const motionTiming = {
  startS: num({ min: 0, max: 120 }),
  durationS: num({ min: 0, max: 120, minExclusive: true }),
  easing: motionEasing,
};
const clipRevealDirection = lit("left_to_right", "right_to_left", "bottom_to_top", "top_to_bottom");
const moveOffsetMm = num({ min: -500, max: 500, places: 3 });
const staggerS = num({ min: 0, max: 30 });
const MOTION_ACTION_SPECS: Record<string, Spec> = {
  reveal: obj({ ...motionTiming, kind: lit("reveal") }),
  fade_in: obj({ ...motionTiming, kind: lit("fade_in"), staggerS }, ["staggerS"]),
  fade_out: obj(
    {
      ...motionTiming,
      kind: lit("fade_out"),
      toOpacity: unit,
      scaleEnd: num({ min: 0.05, max: 2.0 }),
      holdEnd: bool,
      staggerS,
    },
    ["toOpacity", "scaleEnd", "holdEnd", "staggerS"],
  ),
  move_to: obj(
    {
      ...motionTiming,
      kind: lit("move_to"),
      dxMm: moveOffsetMm,
      dyMm: moveOffsetMm,
      fromDxMm: moveOffsetMm,
      fromDyMm: moveOffsetMm,
      arcMm: moveOffsetMm,
      holdEnd: bool,
      staggerS,
    },
    ["fromDxMm", "fromDyMm", "arcMm", "holdEnd", "staggerS"],
  ),
  clip_reveal: obj(
    {
      ...motionTiming,
      kind: lit("clip_reveal"),
      direction: clipRevealDirection,
      staggerS,
    },
    ["direction", "staggerS"],
  ),
  draw_connector: obj({ ...motionTiming, kind: lit("draw_connector") }),
  scale_pop: obj({ ...motionTiming, kind: lit("scale_pop"), fromScale: num({ min: 0.05, max: 4.0 }), staggerS }, ["staggerS"]),
  slide_in: obj({ ...motionTiming, kind: lit("slide_in"), offsetMm: tuple(mm, mm) }),
  pulse_highlight: obj({ ...motionTiming, kind: lit("pulse_highlight"), strength: num({ min: 0, max: 1.0 }), staggerS }, ["staggerS"]),
  focus_spotlight: obj({ ...motionTiming, kind: lit("focus_spotlight"), dimOpacity: num({ min: 0.1, max: 1.0 }) }),
  style_toggle: obj({ ...motionTiming, kind: lit("style_toggle"), to: lit("editorial", "studio") }),
  caption_type: obj({ ...motionTiming, kind: lit("caption_type"), beatId: id }),
  camera_move: obj({ ...motionTiming, kind: lit("camera_move"), camera: motionCamera }),
};
const motionAction: Spec = (v, p) => {
  if (!isObj(v)) return fail("expected motion action object", p);
  const k = v.kind;
  const s = typeof k === "string" && Object.hasOwn(MOTION_ACTION_SPECS, k) ? MOTION_ACTION_SPECS[k] : undefined;
  if (!s) return fail(`unknown motion action kind "${String(k)}"`, `${p}/kind`);
  s(v, p);
};
const nodeTrack = obj({ nodeId: id, actions: arr(motionAction, 1, 16384) });
const motionSpec = obj({
  version: lit(1),
  preset: motionPreset,
  durationS: num({ min: 1.0, max: 120.0 }),
  seamlessLoop: bool,
  backdrop: motionBackdrop,
  citation: nullable(motionCitation),
  beats: arr(motionBeat, 0, 128),
  tracks: arr(nodeTrack, 0, 4096),
});

const artboardSpec = obj(
  {
    id,
    name: cleanStr(120),
    preset: presetSpec,
    originMm: point,
    widthMm: mmPos,
    heightMm: mmPos,
    bleedMm: mmNonNeg,
    backgroundHex: backgroundHexSpec,
    guides: arr(artboardGuide, 0, 256),
  },
  ["guides"],
);
const symbolDef = obj({
  id,
  name: cleanStr(120),
  widthMm: mmPos,
  heightMm: mmPos,
  nodes: record(node),
  rootIds: arr(id),
});
const motionHookSpec = obj(
  {
    key: motionTokenSpec,
    role: motionTokenSpec,
    originMm: point,
  },
  ["originMm"],
);

const docShape = obj(
  {
    schemaVersion: lit("figsmith-v1.0.0"), documentId: id, title: str, journalPreset: presetSpec,
    artboard: obj(
      { unit: lit("mm"), widthMm: mmPos, heightMm: mmPos, bleedMm: mmNonNeg, backgroundHex: backgroundHexSpec, guides: arr(artboardGuide, 0, 256) },
      ["guides"],
    ),
    theme: obj({ paletteId: lit(...Object.keys(PALETTES)), slots: tuple(hex, hex, hex, hex, hex, hex), stroke: hex }),
    layers: arr(obj({ id, name: str, visible: bool, locked: bool, roots: arr(id) }), 1),
    nodes: record(node), attribution: record(credit), provenance: record(source),
    captionPanelRefs: nullable(arr(str)),
    motion: motionSpec,
    artboards: arr(artboardSpec, 0, 64),
    symbols: record(symbolDef),
    motionHooks: record(motionHookSpec),
  },
  ["motion", "artboards", "symbols", "motionHooks"],
);

/** Validate shape + semantic constraints. Throws ValidationError with a JSON pointer. */
export function validateDoc(v: unknown): FigSmithDocV1 {
  if (!isObj(v)) fail("document must be an object", "");
  if ((v as Record<string, unknown>).schemaVersion !== "figsmith-v1.0.0") fail("unsupported schemaVersion", "/schemaVersion");
  docShape(v, "");
  const doc = v as FigSmithDocV1;
  checkSemantics(doc);
  return doc;
}

function validateNodeSemantics(
  doc: FigSmithDocV1,
  nodeMap: Record<string, SceneNode>,
  ptrPrefix: string,
  allowDocFallback: boolean,
): void {
  const resolvePathTarget = (pathId: string): SceneNode | undefined =>
    ownGet(nodeMap, pathId) ?? (allowDocFallback ? ownGet(doc.nodes, pathId) : undefined);

  for (const n of Object.values(nodeMap)) {
    const p = `${ptrPrefix}/${escapePointer(n.id)}`;
    if (n.type !== "connector" && n.type !== "scale_bar") {
      if (n.skewXDeg !== undefined && n.skewYDeg !== undefined) {
        const det = 1 - Math.tan((n.skewXDeg * Math.PI) / 180) * Math.tan((n.skewYDeg * Math.PI) / 180);
        if (det <= 0.05) {
          fail("skewXDeg and skewYDeg produce near-singular transform", p);
        }
      }
    }
    for (const c of n.creditIds) {
      if (!Object.hasOwn(doc.attribution, c)) fail(`credit "${c}" missing from attribution ledger`, `${p}/creditIds`);
    }
    if (n.type === "icon") {
      if (!n.creditIds.includes(n.iconId)) fail("icon credit must be listed in creditIds", `${p}/creditIds`);
    }
    if (n.type === "connector") {
      for (const e of [n.from, n.to]) if (!Object.hasOwn(nodeMap, e.nodeId)) fail("connector endpoint dangling", `${p}`);
      if (n.from.nodeId === n.to.nodeId && n.from.port === n.to.port) fail("connector endpoints must be distinct", p);
    }
    if (n.type === "scale_bar" && !Object.hasOwn(nodeMap, n.panelId)) fail("scale bar panel dangling", `${p}/panelId`);
    if (n.type === "linked_panel") {
      if (!Object.hasOwn(doc.provenance, n.sourceId)) fail("linked panel source missing", `${p}/sourceId`);
      if (n.zoomSource) {
        const srcPanel = ownGet(nodeMap, n.zoomSource.panelId);
        if (!srcPanel || srcPanel.type !== "linked_panel") {
          fail("zoomSource.panelId must reference a linked_panel node", `${p}/zoomSource/panelId`);
        }
      }
    }
    if (n.type === "group") {
      if (n.clipChildId !== undefined) {
        if (!n.children.includes(n.clipChildId)) {
          fail("clipChildId must be in group children", `${p}/clipChildId`);
        }
        const clipTarget = ownGet(nodeMap, n.clipChildId);
        if (!clipTarget || (clipTarget.type !== "shape" && clipTarget.type !== "vector_path")) {
          fail("clipChildId must reference a shape or vector_path", `${p}/clipChildId`);
        }
      }
      if (n.symbolRef !== undefined) {
        if (!doc.symbols || !Object.hasOwn(doc.symbols, n.symbolRef)) {
          fail(`symbolRef "${n.symbolRef}" missing from doc.symbols`, `${p}/symbolRef`);
        }
      }
      if (n.repeat?.kind === "path") {
        const pathNode = resolvePathTarget(n.repeat.pathId);
        if (!pathNode || (pathNode.type !== "vector_path" && pathNode.type !== "shape")) {
          fail("repeat.pathId must reference a vector_path or shape", `${p}/repeat/pathId`);
        }
      }
    }
    if (n.type === "microplate") {
      if (n.sourceId !== null && !Object.hasOwn(doc.provenance, n.sourceId)) fail("plate source missing", `${p}/sourceId`);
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
        if (ownGet(nodeMap, d.iconId)?.type !== "icon") fail("dock must reference an icon node", `${p}/docks/${i}/iconId`);
      });
    }
    if (n.type === "shape") {
      const visibleFill = n.fill !== null || n.fillGradient !== undefined || n.fillPattern !== undefined;
      const visibleStroke = (n.stroke !== null && n.strokePt > 0) || Boolean(n.extraStrokes?.some((es) => es.strokePt > 0));
      if (n.kind === "line") {
        if (!visibleStroke) fail("line requires a visible stroke", `${p}/stroke`);
        if (n.widthMm === 0 && n.heightMm === 0) fail("line cannot have zero length", `${p}/widthMm`);
      } else {
        if (!visibleFill && !visibleStroke) fail("shape requires a visible fill or stroke", p);
        if (n.widthMm === 0 || n.heightMm === 0) fail("only lines may have a zero dimension", p);
      }
      if (n.kind !== "rect" && n.kind !== "callout" && n.radiusMm !== 0) fail("radius only for rectangles", `${p}/radiusMm`);
      if (n.radiusMm > Math.min(n.widthMm, n.heightMm) / 2 + 1e-9) fail("radius exceeds half the shorter side", `${p}/radiusMm`);
    }
    if (n.type === "vector_path") {
      const visibleFill = n.fill !== null || n.fillGradient !== undefined || n.fillPattern !== undefined;
      const visibleStroke = (n.stroke !== null && n.strokePt > 0) || Boolean(n.extraStrokes?.some((es) => es.strokePt > 0));
      if (!visibleFill && !visibleStroke) fail("vector_path requires a visible fill or stroke", p);
    }
    if (n.type === "text") {
      if (!n.runs.some((r) => r.text.length > 0)) fail("text needs a nonempty run", `${p}/runs`);
      if (n.pathId !== undefined) {
        const pathNode = resolvePathTarget(n.pathId);
        if (!pathNode || (pathNode.type !== "vector_path" && pathNode.type !== "shape")) {
          fail("text.pathId must reference a vector_path or shape", `${p}/pathId`);
        }
      }
    }
    if (n.type === "data_plot") {
      if (n.xRange && !(n.xRange[0] < n.xRange[1])) {
        fail("data_plot xRange[0] must be less than xRange[1]", `${p}/xRange`);
      }
      if (n.yRange && !(n.yRange[0] < n.yRange[1])) {
        fail("data_plot yRange[0] must be less than yRange[1]", `${p}/yRange`);
      }
      const seenSeries = new Set<string>();
      let totalPoints = 0;
      n.series.forEach((s, si) => {
        if (seenSeries.has(s.id)) {
          fail(`duplicate data_plot series id "${s.id}"`, `${p}/series/${si}/id`);
        }
        seenSeries.add(s.id);
        totalPoints += s.points.length;
        if (totalPoints > MAX_DATA_PLOT_POINTS) {
          fail(`data_plot total point count exceeds ${MAX_DATA_PLOT_POINTS}`, `${p}/series/${si}/points`);
        }
        s.points.forEach((ptVal, pi) => {
          if (ptVal.yLow !== undefined && ptVal.yHigh !== undefined && ptVal.yLow > ptVal.yHigh) {
            fail("data_plot point yLow must be <= yHigh", `${p}/series/${si}/points/${pi}`);
          }
        });
      });
    }
  }
}

export function checkSemantics(doc: FigSmithDocV1): void {
  const seenLayer = new Set<string>();
  const placed = new Map<string, string>();
  for (const [k, n] of Object.entries(doc.nodes)) if (n.id !== k) fail("map key must equal node id", `/nodes/${escapePointer(k)}/id`);
  const visit = (nid: string, p: string, depth: number) => {
    if (depth > 64) fail("depth exceeds 64", p);
    if (!Object.hasOwn(doc.nodes, nid)) fail(`dangling reference "${nid}"`, p);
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

  validateNodeSemantics(doc, doc.nodes, "/nodes", false);

  const symbolNodeIds = new Set<string>();
  if (doc.symbols) {
    for (const [sk, sym] of Object.entries(doc.symbols)) {
      const sp = `/symbols/${escapePointer(sk)}`;
      if (sym.id !== sk) fail("symbol map key must equal symbol id", `${sp}/id`);
      for (const [nk, n] of Object.entries(sym.nodes)) {
        if (n.id !== nk) fail("symbol node map key must equal node id", `${sp}/nodes/${escapePointer(nk)}/id`);
        symbolNodeIds.add(nk);
      }
      const symPlaced = new Set<string>();
      const visitSym = (nid: string, p: string, depth: number) => {
        if (depth > 64) fail("symbol node depth exceeds 64", p);
        if (!Object.hasOwn(sym.nodes, nid)) fail(`dangling symbol node reference "${nid}"`, p);
        if (symPlaced.has(nid)) fail(`symbol node "${nid}" placed more than once`, p);
        symPlaced.add(nid);
        const n = sym.nodes[nid];
        if (n.type === "group") {
          n.children.forEach((c, i) => visitSym(c, `${sp}/nodes/${escapePointer(nid)}/children/${i}`, depth + 1));
        }
      };
      sym.rootIds.forEach((rid, ri) => visitSym(rid, `${sp}/rootIds/${ri}`, 1));
      for (const nk of Object.keys(sym.nodes)) {
        if (!symPlaced.has(nk)) fail(`symbol node "${nk}" is not placed in rootIds`, `${sp}/nodes/${escapePointer(nk)}`);
      }
      validateNodeSemantics(doc, sym.nodes, `${sp}/nodes`, true);
    }
    // Cycle detection across symbols
    const visiting = new Set<string>();
    const visited = new Set<string>();
    const checkCycle = (symId: string, ptr: string) => {
      if (visited.has(symId)) return;
      if (visiting.has(symId)) fail(`recursive symbol cycle involving "${symId}"`, ptr);
      visiting.add(symId);
      const sym = ownGet(doc.symbols, symId);
      if (sym) {
        for (const n of Object.values(sym.nodes)) {
          if (n.type === "group" && n.symbolRef) {
            checkCycle(n.symbolRef, `/symbols/${escapePointer(symId)}/nodes/${escapePointer(n.id)}/symbolRef`);
          }
        }
      }
      visiting.delete(symId);
      visited.add(symId);
    };
    for (const symId of Object.keys(doc.symbols)) {
      checkCycle(symId, `/symbols/${escapePointer(symId)}`);
    }
  }

  const referencedSourceIds = new Set<string>();
  const collectRefs = (nodeMap: Record<string, SceneNode>) => {
    for (const n of Object.values(nodeMap)) {
      if (n.type === "linked_panel") referencedSourceIds.add(n.sourceId);
      if (n.type === "microplate" && n.sourceId) referencedSourceIds.add(n.sourceId);
    }
  };
  collectRefs(doc.nodes);
  if (doc.symbols) {
    for (const sym of Object.values(doc.symbols)) collectRefs(sym.nodes);
  }
  for (const [k, s] of Object.entries(doc.provenance)) {
    if (!Object.hasOwn(doc.nodes, k) && !symbolNodeIds.has(k) && !referencedSourceIds.has(k)) {
      fail("provenance key must match an owning node", `/provenance/${escapePointer(k)}`);
    }
    void s;
  }

  // Expanded node DoS budget across nested repeats and symbol references (exact 1:1 match with displayList & Rust 20,000 cap).
  const capAdd = (a: number, b: number) => Math.min(MAX_EXPANDED_NODES + 1, a + b);
  const capMul = (a: number, b: number) => Math.min(MAX_EXPANDED_NODES + 1, a * b);
  const repeatFactor = (n: SceneNode): number => {
    if (n.type !== "group" || !n.repeat) return 1;
    if (n.repeat.kind === "grid") return n.repeat.rows * n.repeat.cols;
    return n.repeat.count;
  };
  const symCostCache = new Map<string, number>();
  const nodeExpandedCost = (nid: string, nodeMap: Record<string, SceneNode>): number => {
    const n = ownGet(nodeMap, nid);
    if (!n) return 0;
    if (n.type !== "group") return 1;
    let inner = 0;
    for (const c of n.children) inner = capAdd(inner, nodeExpandedCost(c, nodeMap));
    if (n.symbolRef) {
      inner = capAdd(inner, symbolExpandedCost(n.symbolRef));
    }
    const rep = repeatFactor(n);
    return capAdd(1, capMul(rep, inner));
  };
  const symbolExpandedCost = (symId: string): number => {
    const cached = symCostCache.get(symId);
    if (cached !== undefined) return cached;
    const sym = ownGet(doc.symbols, symId);
    if (!sym) return 0;
    let cost = 0;
    for (const rid of sym.rootIds) cost = capAdd(cost, nodeExpandedCost(rid, sym.nodes));
    symCostCache.set(symId, cost);
    return cost;
  };
  if (doc.symbols) {
    for (const symId of Object.keys(doc.symbols)) {
      if (symbolExpandedCost(symId) > MAX_EXPANDED_NODES) {
        fail(`expanded repeat/symbol node count exceeds ${MAX_EXPANDED_NODES}`, `/symbols/${escapePointer(symId)}`);
      }
    }
  }
  let totalExpanded = 0;
  for (let li = 0; li < doc.layers.length; li++) {
    const l = doc.layers[li];
    for (let ri = 0; ri < l.roots.length; ri++) {
      totalExpanded = capAdd(totalExpanded, nodeExpandedCost(l.roots[ri], doc.nodes));
      if (totalExpanded > MAX_EXPANDED_NODES) {
        fail(`expanded repeat/symbol node count exceeds ${MAX_EXPANDED_NODES}`, `/layers/${li}/roots/${ri}`);
      }
    }
  }

  if (doc.artboards) {
    const seenAb = new Set<string>();
    doc.artboards.forEach((ab, i) => {
      if (seenAb.has(ab.id)) fail(`duplicate artboard id "${ab.id}"`, `/artboards/${i}/id`);
      seenAb.add(ab.id);
      if (ab.guides) {
        const seenG = new Set<string>();
        ab.guides.forEach((g, gi) => {
          if (seenG.has(g.id)) fail(`duplicate guide id "${g.id}"`, `/artboards/${i}/guides/${gi}/id`);
          seenG.add(g.id);
        });
      }
    });
  }
  if (doc.motionHooks) {
    const seenHookKeys = new Set<string>();
    for (const [nid, hook] of Object.entries(doc.motionHooks)) {
      const hp = `/motionHooks/${escapePointer(nid)}`;
      if (!Object.hasOwn(doc.nodes, nid)) fail(`motionHook references unknown node "${nid}"`, hp);
      if (seenHookKeys.has(hook.key)) fail(`duplicate motionHook key "${hook.key}"`, `${hp}/key`);
      seenHookKeys.add(hook.key);
    }
  }
  if (doc.motion) {
    const m = doc.motion;
    const beatIds = new Set<string>();
    let prevEnd = -1;
    m.beats.forEach((b, i) => {
      const bp = `/motion/beats/${i}`;
      if (beatIds.has(b.id)) fail(`duplicate beat id "${b.id}"`, `${bp}/id`);
      beatIds.add(b.id);
      if (!(b.startS < b.endS)) fail("beat startS must be less than endS", bp);
      if (b.endS > m.durationS + 1e-6) fail("beat endS exceeds motion durationS", `${bp}/endS`);
      if (b.startS < prevEnd - 1e-6) fail("beats must be sorted and non-overlapping", `${bp}/startS`);
      prevEnd = b.endS;
      if (b.spotlight) {
        const seenSpot = new Set<string>();
        b.spotlight.nodeIds.forEach((nid, j) => {
          if (seenSpot.has(nid)) fail(`duplicate spotlight node "${nid}"`, `${bp}/spotlight/nodeIds/${j}`);
          seenSpot.add(nid);
          if (!Object.hasOwn(doc.nodes, nid)) fail(`spotlight references dangling node "${nid}"`, `${bp}/spotlight/nodeIds/${j}`);
        });
      }
    });
    const seenTrackNodes = new Set<string>();
    let totalActions = 0;
    m.tracks.forEach((tr, i) => {
      const tp = `/motion/tracks/${i}`;
      if (seenTrackNodes.has(tr.nodeId)) fail(`duplicate motion track for node "${tr.nodeId}"`, `${tp}/nodeId`);
      seenTrackNodes.add(tr.nodeId);
      const targetNode = ownGet(doc.nodes, tr.nodeId);
      if (!targetNode) return fail(`motion track references dangling node "${tr.nodeId}"`, `${tp}/nodeId`);
      tr.actions.forEach((a, j) => {
        totalActions++;
        const ap = `${tp}/actions/${j}`;
        const stagger =
          a.kind === "fade_in" ||
          a.kind === "fade_out" ||
          a.kind === "move_to" ||
          a.kind === "clip_reveal" ||
          a.kind === "scale_pop" ||
          a.kind === "pulse_highlight"
            ? a.staggerS
            : undefined;
        const effectiveEnd =
          stagger !== undefined && stagger > 0 && targetNode.type === "group" && targetNode.children.length > 0
            ? a.startS + (targetNode.children.length - 1) * stagger + a.durationS
            : a.startS + a.durationS;
        if (effectiveEnd > m.durationS + 1e-6) {
          fail("motion action exceeds motion durationS", ap);
        }
        if (a.kind === "caption_type" && !beatIds.has(a.beatId)) {
          fail(`caption_type references unknown beat "${a.beatId}"`, `${ap}/beatId`);
        }
        if (
          a.kind === "draw_connector" &&
          targetNode.type !== "connector" &&
          targetNode.type !== "parametric_membrane" &&
          targetNode.type !== "parametric_dna"
        ) {
          fail(`draw_connector requires a connector or spine node`, `${ap}/kind`);
        }
        if (targetNode.type === "scale_bar" && (a.kind === "scale_pop" || a.kind === "slide_in" || a.kind === "move_to")) {
          fail(`independent transform "${a.kind}" is forbidden on scale_bar`, `${ap}/kind`);
        }
        if (targetNode.type === "scale_bar" && a.kind === "fade_out" && a.scaleEnd !== undefined && Math.abs(a.scaleEnd - 1.0) > 1e-6) {
          fail(`fade_out scaleEnd != 1 is forbidden on scale_bar`, `${ap}/scaleEnd`);
        }
      });
    });
    if (totalActions > 16384) fail("total motion actions exceed 16384", "/motion/tracks");
  }
}
