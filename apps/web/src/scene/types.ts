// FigSmithDocV1 — TypeScript mirror of docs/SCENE_SCHEMA_V1.md §2–§5 and §8.
// Every field is required, even when nullable. Records are closed except explicit maps.
import type {
  Motion,
  MotionAction,
  MotionBackdrop,
  MotionBeat,
  MotionCitation,
  MotionEasing,
  MotionPreset,
  MotionSpotlight,
  MotionTiming,
  NodeTrack,
} from "../motion/types";

export type {
  Motion,
  MotionAction,
  MotionBackdrop,
  MotionBeat,
  MotionCitation,
  MotionEasing,
  MotionPreset,
  MotionSpotlight,
  MotionTiming,
  NodeTrack,
};

export type Id = string;
export type Hash = string;
export type Hex = string;
export type Int = number;
export type Mm = number;
export type Pt = number;
export type Unit = number;
export type Point = [Mm, Mm];
export type Box = { x: Mm; y: Mm; w: Mm; h: Mm };
export type Size = [Int, Int];

export type Preset =
  | "nature-1col" | "nature-2col" | "science-1col" | "science-compact-1col"
  | "science-2col" | "science-3col" | "cell-1col" | "cell-2col" | "cell-graphical-abstract"
  | "elsevier-graphical-abstract" | "pnas" | "elife" | "plos-pace" | "nih-r01" | "biorxiv" | "poster-48x36"
  | "card-16x10" | "card-4x5";

export type ArtboardBackground = "#FFFFFF" | "#0F172A" | "#0D1017" | "transparent";
export type ArtboardGuide = { id: Id; axis: "x" | "y"; posMm: Mm };
export type Artboard = { unit: "mm"; widthMm: Mm; heightMm: Mm; bleedMm: Mm; backgroundHex: ArtboardBackground; guides?: ArtboardGuide[] };
export type ArtboardSpec = {
  id: Id;
  name: string;
  preset: Preset;
  originMm: Point;
  widthMm: Mm;
  heightMm: Mm;
  bleedMm: Mm;
  backgroundHex: ArtboardBackground;
  guides?: ArtboardGuide[];
};
export type MotionHook = { key: string; role: string; originMm?: Point };

export type BlendMode = "normal" | "multiply" | "screen" | "overlay" | "darken" | "lighten";

export type GradientStop = {
  offset: Unit;
  color: Paint;
  opacity?: Unit;
};

export type FillGradient =
  | {
      kind: "linear";
      angleDeg: number;
      stops: GradientStop[];
    }
  | {
      kind: "radial";
      cx?: Unit;
      cy?: Unit;
      fx?: Unit;
      fy?: Unit;
      r?: Unit;
      stops: GradientStop[];
    };

export type PatternKind = "hatch45" | "hatch135" | "crosshatch" | "dots" | "horizontal" | "vertical";
export type FillPattern = {
  kind: PatternKind;
  color: Paint;
  background?: Paint | null;
  spacingMm: Mm;
  strokePt?: Pt;
};

export type ExtraStroke = {
  stroke: Paint;
  strokePt: Pt;
  dash?: number[];
  opacity?: Unit;
  underFill?: boolean;
};

export type NormRect = { x: Unit; y: Unit; w: Unit; h: Unit };
export type PanelClipShape = "rect" | "circle" | "rounded_rect";
export type ZoomSource = {
  panelId: Id;
  rectNorm: NormRect;
  showCalloutLines?: boolean;
  stroke?: Paint;
  strokePt?: Pt;
};

export type SubPath = {
  anchors: PathAnchor[];
  closed: boolean;
};
export type FillRule = "nonzero" | "evenodd";

export type SymbolDef = {
  id: Id;
  name: string;
  widthMm: Mm;
  heightMm: Mm;
  nodes: Record<Id, SceneNode>;
  rootIds: Id[];
};

export type RepeatSpec =
  | {
      kind: "radial";
      count: Int;
      radiusMm: Mm;
      startAngleDeg?: number;
      rotateItems?: boolean;
    }
  | {
      kind: "grid";
      rows: Int;
      cols: Int;
      gapXMm: Mm;
      gapYMm: Mm;
    }
  | {
      kind: "path";
      pathId: Id;
      count: Int;
      alignTangent?: boolean;
    };

export type JournalSpec = {
  id: Preset; widthMm: Mm; maxHeightMm: Mm; safeHeightMm: Mm; targetPx: Size | null;
  minFontPt: Pt; bodyPt: Pt; labelPt: Pt; labelCase: "lower" | "upper";
  minDpi: Int; targetDpi: Int; maxDpi: Int | null; maxBytes: Int | null;
};

export type Palette = "editorial" | "classic" | "nature-pastel" | "cell-vibrant" | "okabe-ito" | "monochrome" | "dark-presentation";
export type Theme = { paletteId: Palette; slots: [Hex, Hex, Hex, Hex, Hex, Hex]; stroke: Hex };
export type Slot = "slot1" | "slot2" | "slot3" | "slot4" | "slot5" | "slot6";
export type Paint = Hex | Slot | "stroke";
export type Layer = { id: Id; name: string; visible: boolean; locked: boolean; roots: Id[] };

export type FigSmithDocV1 = {
  schemaVersion: "figsmith-v1.0.0"; documentId: Id; title: string; journalPreset: Preset;
  artboard: Artboard; theme: Theme; layers: Layer[]; nodes: Record<Id, SceneNode>;
  attribution: Record<Id, Credit>; provenance: Record<Id, Source>;
  captionPanelRefs: string[] | null;
  motion?: Motion;
  artboards?: ArtboardSpec[];
  symbols?: Record<Id, SymbolDef>;
  motionHooks?: Record<Id, MotionHook>;
};

export type VisualRole = "context" | "support" | "focal" | "control";
export type EditorialShader = "ambient_contact" | "rim_bevel" | "stipple";
export type BooleanOp = "unite" | "subtract" | "intersect" | "exclude";
export type WidthStop = { t: Unit; leftMm: Mm; rightMm: Mm };
export type ConnectorRouting = "straight" | "orthogonal" | "curve" | "auto_orthogonal" | "auto_organic";
export type SpeciesMode =
  | "auto"
  | "human"
  | "human_hgnc"
  | "hgnc"
  | "mouse"
  | "mouse_mgi"
  | "mgi"
  | "bacterial"
  | "prokaryotic"
  | "zebrafish_zfin"
  | "zfin"
  | "drosophila_flybase"
  | "flybase"
  | "wormbase_celegans"
  | "wormbase"
  | "yeast_sgd"
  | "sgd";
export type ProteinFormat = "pdb" | "mmcif" | "cif" | "PDB" | "MMCIF" | "CIF";
export type ProteinRenderStyle = "cartoon_ribbon" | "goodsell_silhouette" | "backbone_tube" | "surface_dots";
export type ProteinColorMode = "secondary_structure" | "alphafold_plddt" | "chain" | "hydrophobicity" | "monochrome";
export type ProjectedProteinPath = {
  d: string;
  fill?: Hex | null;
  fillOpacity?: Unit;
  stroke?: Hex | null;
  strokeWidthMm?: Mm;
  token?: string;
};
export type ProjectedResiduePort = {
  id: Id;
  xMm: Mm;
  yMm: Mm;
  occluded?: boolean;
  normal2d?: [number, number];
};

export type Base = {
  id: Id;
  name: string;
  visible: boolean;
  locked: boolean;
  opacity: Unit;
  creditIds: Id[];
  blendMode?: BlendMode;
  visualRole?: VisualRole;
  editorialShader?: EditorialShader;
};
export type BaseNode = Base;
export type Pose = {
  originMm: Point; rotationDeg: number; scale: number;
  scaleX?: number; scaleY?: number; skewXDeg?: number; skewYDeg?: number;
  flipX?: boolean; flipY?: boolean; shadow?: boolean;
};
export type Segment = { c1: Point; c2: Point; end: Point };
export type Spine = { start: Point; segments: Segment[]; closed: boolean };
export type Endpoint = { nodeId: Id; port: Id };
export type Run = { text: string; bold: boolean; italic: boolean; baseline: "normal" | "sub" | "super"; ink: Paint };
export type OverrideKey = Slot | "stroke";
export type StrokeDash = "solid" | "dashed" | "dotted";

export type IconNode = Base & Pose & {
  type: "icon"; iconId: Id; widthMm: Mm; style: "studio" | "original";
  overrides: Partial<Record<OverrideKey, Hex>>;
  tintHex?: Hex; tintAmount?: number;
};
export type Dock = { iconId: Id; t: Unit; gapMm: Mm; side: "left" | "right" };
export type ParametricMembraneNode = Base & Pose & {
  type: "parametric_membrane"; spine: Spine; thicknessMm: Mm; headRadiusMm: Mm; spacingMm: Mm;
  head: Paint; tail: Paint; docks: Dock[];
};
export type ParametricDnaNode = Base & Pose & {
  type: "parametric_dna"; spine: Spine; pitchMm: Mm; amplitudeMm: Mm; phaseDeg: 130; bpPerTurn: 10.5;
  rungs: boolean; strands: [Paint, Paint];
};
export type ParametricProteinNode = Base & Pose & {
  type: "parametric_protein";
  pdbOrCif: string;
  widthMm: Mm;
  heightMm: Mm;
  format?: ProteinFormat;
  renderStyle?: ProteinRenderStyle;
  colorMode?: ProteinColorMode;
  cameraQuat?: [number, number, number, number];
  zoom?: number;
  pinnedResidues?: string[];
};
export type Well = { value: number | null; status: "ok" | "missing" | "overflow" | "undetermined"; fill: Paint | null };
export type PlateFormat = 6 | 12 | 24 | 48 | 96 | 384;
export type ColorEncoding = "categorical" | "continuous";
export type ColorRamp = { low: Hex; high: Hex; min?: number; max?: number };
export type MicroplateNode = Base & Pose & {
  type: "microplate"; format: PlateFormat; widthMm: Mm; wells: Well[]; sourceId: Id | null;
  colorEncoding?: ColorEncoding; colorRamp?: ColorRamp;
  showColorbar?: boolean; units?: string;
};
export type LabwareKind = "tube" | "flask" | "beaker" | "syringe" | "dish";
export type LabwareNode = Base & Pose & {
  type: "labware"; kind: LabwareKind; widthMm: Mm; heightMm: Mm; fraction: Unit; liquid: Paint;
};
export type ConnectorKind =
  | "activation" | "inhibition" | "catalysis" | "transport" | "binding" | "bidirectional"
  | "stimulation" | "modulation" | "necessary_stimulation";
export type ConnectorNode = Base & {
  type: "connector"; from: Endpoint; to: Endpoint; kind: ConnectorKind;
  route: ConnectorRouting; stroke: Paint; strokePt: Pt;
  bendMm?: Mm; badge?: string;
};
export type TextNode = Base & Pose & {
  type: "text";
  runs: Run[];
  fontPt: Pt;
  align: "left" | "center" | "right";
  fontFamily?: string;
  boxWidthMm?: Mm;
  lineHeight?: number;
  letterSpacingEm?: number;
  pathId?: Id;
  pathOffset?: Unit;
  haloHex?: Hex;
  haloPt?: Pt;
  outlined?: boolean;
  bioTypeset?: boolean;
  speciesMode?: SpeciesMode;
};
export type PathAnchor = {
  x: Mm;
  y: Mm;
  inX?: Mm;
  inY?: Mm;
  outX?: Mm;
  outY?: Mm;
  smooth?: boolean;
};
export type StrokeMarker = "none" | "arrow" | "tbar" | "circle" | "diamond";
export type PathLineCap = "butt" | "round" | "square";
export type PathLineJoin = "miter" | "round" | "bevel";

export type VectorPathNode = Base & Pose & {
  type: "vector_path";
  anchors: PathAnchor[];
  closed: boolean;
  fill: Paint | null;
  fillGradient?: FillGradient;
  fillPattern?: FillPattern;
  stroke: Paint | null;
  strokePt: Pt;
  extraStrokes?: ExtraStroke[];
  dash?: number[];
  lineCap?: PathLineCap;
  lineJoin?: PathLineJoin;
  markerStart?: StrokeMarker;
  markerEnd?: StrokeMarker;
  subpaths?: SubPath[];
  fillRule?: FillRule;
  widthProfile?: WidthStop[];
  nibAngleDeg?: number;
};

export type ShapeKind = "rect" | "ellipse" | "line" | "polygon" | "star" | "callout" | "bracket";
export type ShapeNode = Base & Pose & {
  type: "shape";
  kind: ShapeKind;
  widthMm: Mm;
  heightMm: Mm;
  radiusMm: Mm;
  cornerRadiusMm?: Mm;
  fill: Paint | null;
  fillGradient?: FillGradient;
  fillPattern?: FillPattern;
  stroke: Paint | null;
  strokePt: Pt;
  extraStrokes?: ExtraStroke[];
  strokeDash?: StrokeDash;
  dash?: number[];
  sides?: Int;
  innerRadiusRatio?: Unit;
};
export type LinkedPanelNode = Base & Pose & {
  type: "linked_panel";
  sourceId: Id;
  widthMm: Mm;
  heightMm: Mm;
  cropRect?: NormRect;
  clipShape?: PanelClipShape;
  clipRadiusMm?: Mm;
  zoomSource?: ZoomSource;
};
export type Panel = { frame: Box; letter: string; labelPt: Pt; offsetMm: Point };
export type GroupNode = Base & Pose & {
  type: "group";
  children: Id[];
  panel: Panel | null;
  clipChildId?: Id;
  symbolRef?: Id;
  repeat?: RepeatSpec;
  booleanOp?: BooleanOp;
};
export type ScaleBarNode = Base & {
  type: "scale_bar"; panelId: Id; lengthUm: number; unit: "nm" | "µm" | "mm";
  corner: "tl" | "tr" | "bl" | "br"; insetMm: Point; ink: Paint; strokePt: Pt; fontPt: Pt;
};
export type DataPlotKind =
  | "scatter"
  | "volcano"
  | "dot_plot"
  | "violin_box"
  | "kaplan_meier"
  | "dose_response"
  | "bar_points";

export type DataPlotShape = "circle" | "square" | "triangle" | "diamond";

export interface DataPlotPoint {
  x: number;
  y: number;
  size?: number;
  label?: string;
  highlight?: boolean;
  yLow?: number;
  yHigh?: number;
}

export interface DataPlotSeries {
  id: string;
  label: string;
  color: Hex;
  shape?: DataPlotShape;
  points: DataPlotPoint[];
}

export interface DataPlotRefLine {
  axis: "x" | "y";
  value: number;
  label?: string;
  dashed?: boolean;
  color?: Hex;
}

export interface DataBoundPlotNode extends BaseNode, Pose {
  type: "data_plot";
  widthMm: Mm;
  heightMm: Mm;
  plotKind: DataPlotKind;
  title?: string;
  xLabel?: string;
  yLabel?: string;
  showIndividuals?: boolean;
  showLegend?: boolean;
  showTrend?: boolean;
  xRange?: [number, number];
  yRange?: [number, number];
  series: DataPlotSeries[];
  referenceLines?: DataPlotRefLine[];
  sourceFile?: string;
  sourceSha256?: string;
  fontSizePt?: number;
}

export type SceneNode =
  | IconNode | ParametricMembraneNode | ParametricDnaNode | ParametricProteinNode | MicroplateNode | LabwareNode
  | ConnectorNode | TextNode | ShapeNode | VectorPathNode | LinkedPanelNode | GroupNode | ScaleBarNode | DataBoundPlotNode;
export type NodeType = SceneNode["type"];
export type PosedNode = Exclude<SceneNode, ConnectorNode | ScaleBarNode>;

// §4 Attribution and provenance
export type License = "CC0-1.0" | "PDM-1.0" | "US-Gov-PD" | "MIT" | "BSD-2-Clause" | "BSD-3-Clause" | "CC-BY-3.0" | "CC-BY-4.0";
export type Tier = "HarmonizeFull" | "HarmonizePreserveShading" | "CompositeMultiSlot" | "PreserveVerbatimSanitized";
export type Credit = {
  id: Id; title: string; source: string; source_url: string; author: string; spdx: License;
  zero_attribution_eligible: boolean; normalization_tier: Tier;
  sha256_raw: Hash; sha256_norm: Hash; sha256_verbatim: Hash; modifications_history: string[];
  tags: string[]; viewBox: [number, number]; ports: { name: Id; x: number; y: number }[]; notice: string;
};
export type App =
  | "pstash"
  | "flowcyto"
  | "sigcurve"
  | "pixelogy"
  | "bondsmith"
  | "cytocount"
  | "lab-skills"
  | "local"
  | (string & {});
export type Selector = {
  app: App;
  file: string;
  kind: "map" | "gate" | "plot" | "plate" | "panel" | "image";
  key: Id;
  artifactId?: Id;
};
export type Media = {
  mime: "image/svg+xml" | "image/png" | "application/json"; sha256: Hash;
  bytes: Int; nativePx: Size | null; umPerPx: number | null; embeddedBarVerified: boolean;
};
export type Modality = "plot" | "map" | "plate" | "blot" | "fluorescence" | "brightfield" | "histology" | "em" | "spatial_if" | "other";
export type Evidence = {
  sourceSha256: Hash; rawInputSha256s: Hash[]; reproScriptSha256: Hash | null; appVersion: string;
  modality: Modality; audit: { code: Id; severity: "error" | "warning" }[] | null; media: Media;
};
export type RenderSpec = { preset: Preset; widthMm: Mm; heightMm: Mm; dpi: Int; format: "svg" | "png" | "plate" };
export type Source = { selector: Selector; render: RenderSpec; history: Evidence[] };

// §5 Worker RPC
export type FailureCode =
  | "INVALID_INPUT" | "UNSUPPORTED_VERSION" | "REVISION_CONFLICT" | "NOT_FOUND" | "LOCKED" | "FORBIDDEN"
  | "UNAVAILABLE" | "HASH_MISMATCH" | "AUDIT_BLOCKED" | "CANCELLED" | "PRIVACY_PIXEL_REDACTED"
  | "PRIVACY_AIRGAP_CLOUD_CLI_BLOCKED" | "LIMIT" | "IO";
export type Failure = { code: FailureCode; pointer: string; currentRev: Int | null };
export type Stamp = { v: 1; id: Int; documentId: Id; rev: Int; cacheEpoch: Int };
export type BlobRef = { index: Int; bytes: Int; sha256: Hash; mime: string };
export type Target = { format: "svg" | "pdf" | "png" | "tiff"; dpi: Int | null };
export type Edit =
  | { op: "bind"; node: LinkedPanelNode | MicroplateNode; source: Source }
  | { op: "put"; node: SceneNode }
  | { op: "remove"; nodeId: Id }
  | { op: "layers"; layers: Layer[] }
  | { op: "layout"; preset: Preset; artboard: Artboard }
  | { op: "theme"; theme: Theme }
  | { op: "title"; title: string }
  | { op: "caption"; refs: string[] | null }
  | { op: "motion"; motion: Motion | null }
  | { op: "motionHooks"; motionHooks: Record<Id, MotionHook> | undefined }
  | { op: "provenance"; provenance: Record<Id, Source> }
  | { op: "symbols"; symbols: Record<Id, SymbolDef> | undefined }
  | { op: "artboards"; artboards: ArtboardSpec[] | undefined };
export type Camera = { world: Box; cssPx: Size; dpr: number };
export type Cmd = ["M" | "L", number, number] | ["C", number, number, number, number, number, number] | ["Z"];
export type Draw =
  | { op: "push"; opacity: Unit; clip: Point[] | null }
  | { op: "pop" }
  | { op: "path"; id: Id; path: Cmd[]; fill: Hex | null; stroke: Hex | null; strokePt: Pt }
  | { op: "sprite"; id: Id; key: Hash; box: Box; rotationDeg: number; lod: Int }
  | { op: "tile"; id: Id; key: Hash; box: Box; rotationDeg: number; level: Int; x: Int; y: Int };
export type Frame = { draw: Draw[]; ports: { id: Id; name: Id; point: Point }[]; baselines: { id: Id; at: Point }[] };
export type Hit = { iconId: Id; title: string; spdx: License; viewBox: [number, number]; ports: Id[]; tier: Tier };

// §8 Reviewer #2
export type Rule =
  | "FIG-001" | "FIG-002" | "FIG-003" | "FIG-004" | "FIG-005" | "FIG-006" | "FIG-007"
  | "FIG-008" | "FIG-009" | "FIG-010" | "FIG-011" | "FIG-012" | "FIG-013" | "FIG-014" | "FIG-015";
export type Severity = "error" | "warning" | "info";
export type Metric = {
  name: Id; value: number; unit: "pt" | "mm" | "mm2" | "dpi" | "ratio" | "deltaE" | "bytes" | "count" | "px";
  relation: "lt" | "gt" | "ne" | "observed"; limit: number | null;
};
export type Fix = { id: Id; action: "font_floor" | "stroke_floor" | "resequence" | "isotropic" };
export type RemediationHint = {
  autoFixable: boolean;
  tool: string | null;
  parameter: string | null;
  suggestedValue: unknown;
  hint: string;
};
export type Finding = {
  rule: Rule;
  severity: Severity;
  code: Id;
  nodeIds: Id[];
  boundsMm: Box | null;
  metrics: Metric[];
  fix: Fix | null;
  remediation?: RemediationHint | null;
};
export type CheckReason = "pending" | "missing_source" | "missing_engine" | "privacy" | "unsupported";
export type Check = { rule: Rule; status: "complete" | "incomplete" | "not_applicable"; reason: CheckReason | null };
export type Report = {
  v: 1; documentId: Id; rev: Int; preset: Preset; target: Target;
  checks: Check[]; errors: Finding[]; warnings: Finding[]; info: Finding[];
  score: Int | null; status: "blocked" | "incomplete" | "review" | "pass";
};

export type LinkState = "live" | "cli" | "cached" | "stale" | "missing" | "blocked";
export type Privacy = "open_local_default" | "metrics_only_redaction" | "airgapped_local_only";
