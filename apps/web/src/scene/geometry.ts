// World transforms, bounds and ports (§3). Coordinates in mm, y down, clockwise degrees.
import type {
  Box,
  Cmd,
  ConnectorNode,
  Credit,
  FigSmithDocV1,
  GroupNode,
  Id,
  ParametricProteinNode,
  PathAnchor,
  Point,
  PosedNode,
  ProjectedProteinPath,
  ProjectedResiduePort,
  Run,
  SceneNode,
  ShapeNode,
  SpeciesMode,
  Spine,
  TextNode,
  VectorPathNode,
} from "./types";
import { buildBracketPath, buildCalloutPath, buildPolygonPath, buildStarPath, pathBoundsMm } from "./vectorMath";

function ownGet<T>(map: Record<string, T> | undefined, key: string): T | undefined {
  return map && Object.hasOwn(map, key) ? map[key] : undefined;
}

export type Mat = [number, number, number, number, number, number]; // a b c d e f
export const IDENTITY: Mat = [1, 0, 0, 1, 0, 0];

export function mul(m: Mat, n: Mat): Mat {
  return [
    m[0] * n[0] + m[2] * n[1], m[1] * n[0] + m[3] * n[1],
    m[0] * n[2] + m[2] * n[3], m[1] * n[2] + m[3] * n[3],
    m[0] * n[4] + m[2] * n[5] + m[4], m[1] * n[4] + m[3] * n[5] + m[5],
  ];
}
export function apply(m: Mat, p: Point): Point {
  return [m[0] * p[0] + m[2] * p[1] + m[4], m[1] * p[0] + m[3] * p[1] + m[5]];
}
export function invert(m: Mat): Mat {
  const det = m[0] * m[3] - m[1] * m[2];
  if (det === 0) return IDENTITY;
  const a = m[3] / det, b = -m[1] / det, c = -m[2] / det, d = m[0] / det;
  return [a, b, c, d, -(a * m[4] + c * m[5]), -(b * m[4] + d * m[5])];
}
export function poseMatrix(n: {
  originMm: Point;
  rotationDeg: number;
  scale: number;
  scaleX?: number;
  scaleY?: number;
  skewXDeg?: number;
  skewYDeg?: number;
}): Mat {
  const r = (n.rotationDeg * Math.PI) / 180;
  if (n.scaleX === undefined && n.scaleY === undefined && !n.skewXDeg && !n.skewYDeg) {
    const c = Math.cos(r) * n.scale, s = Math.sin(r) * n.scale;
    return [c, s, -s, c, n.originMm[0], n.originMm[1]];
  }
  const cos = Math.cos(r);
  const sin = Math.sin(r);
  const sx = n.scale * (n.scaleX ?? 1);
  const sy = n.scale * (n.scaleY ?? 1);
  const tx = n.skewXDeg ? Math.tan((n.skewXDeg * Math.PI) / 180) : 0;
  const ty = n.skewYDeg ? Math.tan((n.skewYDeg * Math.PI) / 180) : 0;
  // Translate(originMm) * Rotate(rotationDeg) * Skew(skewXDeg, skewYDeg) * Scale(sx, sy)
  return [
    (cos - sin * ty) * sx,
    (sin + cos * ty) * sx,
    (cos * tx - sin) * sy,
    (sin * tx + cos) * sy,
    n.originMm[0],
    n.originMm[1],
  ];
}
/** Minimum singular scale of the linear part (for effective pt). */
export function minScale(m: Mat): number {
  const a = m[0], b = m[1], c = m[2], d = m[3];
  const s1 = a * a + b * b + c * c + d * d;
  const det = Math.abs(a * d - b * c);
  const disc = Math.sqrt(Math.max(0, s1 * s1 - 4 * det * det));
  return Math.sqrt(Math.max(0, (s1 - disc) / 2));
}

export function hasPose(n: SceneNode): n is PosedNode {
  return n.type !== "connector" && n.type !== "scale_bar";
}

export type ParentMap = Map<Id, { parent: Id | null; layer: Id }>;
export function parentMap(doc: FigSmithDocV1): ParentMap {
  const map: ParentMap = new Map();
  const walk = (id: Id, parent: Id | null, layer: Id) => {
    map.set(id, { parent, layer });
    const n = ownGet(doc.nodes, id);
    if (n?.type === "group") n.children.forEach((c) => walk(c, id, layer));
  };
  doc.layers.forEach((l) => l.roots.forEach((r) => walk(r, null, l.id)));
  return map;
}

/** Paint traversal order: layers back to front, depth first. */
export function paintOrder(doc: FigSmithDocV1): Id[] {
  const out: Id[] = [];
  const walk = (id: Id) => {
    out.push(id);
    const n = ownGet(doc.nodes, id);
    if (n?.type === "group") n.children.forEach(walk);
  };
  doc.layers.forEach((l) => l.roots.forEach(walk));
  return out;
}

export function worldMatrix(doc: FigSmithDocV1, id: Id, pm: ParentMap = parentMap(doc)): Mat {
  const chain: SceneNode[] = [];
  let cur: Id | null = id;
  while (cur) {
    const n: SceneNode | undefined = ownGet(doc.nodes, cur);
    if (!n) break;
    chain.unshift(n);
    cur = pm.get(cur)?.parent ?? null;
  }
  let m: Mat = IDENTITY;
  for (const n of chain) if (hasPose(n)) m = mul(m, poseMatrix(n));
  return m;
}
export function parentWorld(doc: FigSmithDocV1, id: Id, pm: ParentMap = parentMap(doc)): Mat {
  const p = pm.get(id)?.parent;
  return p ? worldMatrix(doc, p, pm) : IDENTITY;
}

// ---- Spines ----
export function cubic(p0: Point, c1: Point, c2: Point, p3: Point, t: number): Point {
  const u = 1 - t;
  return [
    u * u * u * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t * t * t * p3[0],
    u * u * u * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t * t * t * p3[1],
  ];
}
export type SpineSample = { pts: Point[]; cum: number[]; length: number };
export function sampleSpine(sp: Spine, perSeg = 48): SpineSample {
  const pts: Point[] = [sp.start];
  let prev = sp.start;
  for (const seg of sp.segments) {
    for (let i = 1; i <= perSeg; i++) pts.push(cubic(prev, seg.c1, seg.c2, seg.end, i / perSeg));
    prev = seg.end;
  }
  const cum = [0];
  for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  return { pts, cum, length: cum[cum.length - 1] };
}
/** Point and unit tangent at arc length s. Normal "left" = [-dy, dx]. */
export function atLength(s: SpineSample, d: number): { p: Point; t: Point } {
  const L = s.length;
  d = Math.max(0, Math.min(L, d));
  let lo = 0, hi = s.cum.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (s.cum[mid] < d) lo = mid;
    else hi = mid;
  }
  const seg = s.cum[hi] - s.cum[lo] || 1;
  const f = (d - s.cum[lo]) / seg;
  const a = s.pts[lo], b = s.pts[hi];
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const len = Math.hypot(dx, dy) || 1;
  return { p: [a[0] + dx * f, a[1] + dy * f], t: [dx / len, dy / len] };
}

// ---- Bounds & Protein Projection Cache ----
export const PLATE_ASPECT = 85.48 / 127.76;
export const DEFAULT_PROTEIN_SIZE_MM = 48;
export const DEFAULT_DATA_PLOT_WIDTH_MM = 76;
export const DEFAULT_DATA_PLOT_HEIGHT_MM = 54;

export type CachedProteinProjection = {
  paths: ProjectedProteinPath[];
  ports: ProjectedResiduePort[];
};

const MAX_PROTEIN_CACHE_ENTRIES = 64;
const proteinProjectionCache = new Map<string, CachedProteinProjection>();

function hashPdbPayload(s: string): string {
  let h1 = 0x811c9dc5;
  let h2 = 0x9e3779b9;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    h1 = Math.imul(h1 ^ c, 0x01000193);
    h2 = Math.imul(h2 ^ (c + i), 0x85ebca6b);
  }
  return `${s.length.toString(16)}_${(h1 >>> 0).toString(16).padStart(8, "0")}${(h2 >>> 0).toString(16).padStart(8, "0")}`;
}

/** Deterministic LRU cache key for transient WASM protein projection output. */
export function proteinProjectionCacheKey(n: ParametricProteinNode): string {
  const q = n.cameraQuat ?? [1, 0, 0, 0];
  const quatKey = q.map((v) => (Number.isFinite(v) ? v.toPrecision(12) : "0")).join(",");
  const zoom = n.zoom ?? 1;
  const style = n.renderStyle ?? "cartoon_ribbon";
  const color = n.colorMode ?? "secondary_structure";
  const w = n.widthMm ?? DEFAULT_PROTEIN_SIZE_MM;
  const h = n.heightMm ?? w;
  const pinned = n.pinnedResidues && n.pinnedResidues.length > 0 ? n.pinnedResidues.join("|") : "";
  return `${n.id}|${hashPdbPayload(n.pdbOrCif)}|${quatKey}|${zoom.toPrecision(10)}|${style}|${color}|${w}|${h}|${pinned}`;
}

export function getProteinProjectionCache(n: ParametricProteinNode): CachedProteinProjection | undefined {
  const key = proteinProjectionCacheKey(n);
  const entry = proteinProjectionCache.get(key);
  if (!entry) return undefined;
  // Refresh LRU recency
  proteinProjectionCache.delete(key);
  proteinProjectionCache.set(key, entry);
  return entry;
}

export function setProteinProjectionCache(n: ParametricProteinNode, entry: CachedProteinProjection): void {
  const key = proteinProjectionCacheKey(n);
  if (proteinProjectionCache.has(key)) proteinProjectionCache.delete(key);
  proteinProjectionCache.set(key, entry);
  while (proteinProjectionCache.size > MAX_PROTEIN_CACHE_ENTRIES) {
    const oldest = proteinProjectionCache.keys().next().value;
    if (oldest === undefined) break;
    proteinProjectionCache.delete(oldest);
  }
}

export function clearProteinProjectionCache(nodeId?: Id): void {
  if (!nodeId) {
    proteinProjectionCache.clear();
    return;
  }
  const prefix = `${nodeId}|`;
  for (const key of [...proteinProjectionCache.keys()]) {
    if (key.startsWith(prefix)) proteinProjectionCache.delete(key);
  }
}

export function iconHeight(widthMm: number, credit: Pick<Credit, "viewBox"> | undefined): number {
  const vb = credit?.viewBox ?? [128, 128];
  return (widthMm * vb[1]) / vb[0];
}

export type TextMeasurer = (text: string, fontPt: number, bold: boolean, italic: boolean) => number; // width mm
export const approxMeasure: TextMeasurer = (text, fontPt, bold) => text.length * fontPt * 0.3528 * (bold ? 0.58 : 0.54);
let measurer: TextMeasurer = approxMeasure;
export function setTextMeasurer(m: TextMeasurer) {
  measurer = m;
}
export function measureText(text: string, fontPt: number, bold: boolean, italic: boolean): number {
  return measurer(text, fontPt, bold, italic);
}

/** Lines of a text node (explicit LF breaks), each a list of runs. */
export type TextLineRun = { text: string; bold: boolean; italic: boolean; baseline: "normal" | "sub" | "super"; ink: string };

// ---- Lightweight Deterministic Scientific Nomenclature Lexer (mirrors Rust `BioTypesetLexer`) ----
const BIO_UNICODE_MINUS = "\u2212";
const BIO_UNICODE_TIMES = "\u00D7";
const BIO_UNICODE_THIN_SPACE = "\u2009";
const BIO_UNICODE_MICRO = "\u00B5";

const BIO_LATIN_PHRASES: readonly string[][] = [
  "Escherichia coli",
  "Homo sapiens",
  "Mus musculus",
  "Saccharomyces cerevisiae",
  "Drosophila melanogaster",
  "Caenorhabditis elegans",
  "Arabidopsis thaliana",
  "Danio rerio",
  "Staphylococcus aureus",
  "Pseudomonas aeruginosa",
  "Bacillus subtilis",
  "E. coli",
  "S. cerevisiae",
  "D. melanogaster",
  "C. elegans",
  "A. thaliana",
  "in vitro",
  "in vivo",
  "ex vivo",
  "in situ",
  "in silico",
  "de novo",
  "et al.",
  "ad libitum",
  "per se",
  "sensu stricto",
  "sensu lato",
]
  .map((p) => p.split(" "))
  .sort((a, b) => b.length - a.length);

const BIO_SI_UNITS = new Set([
  "m", "mm", "cm", "nm", "pm", "km", "um", "µm", "\u03BCm",
  "M", "mM", "uM", "µM", "\u03BCM", "nM", "pM", "fM",
  "L", "mL", "ml", "uL", "ul", "µL", "µl", "\u03BCL", "nL", "pL",
  "g", "mg", "ug", "µg", "\u03BCg", "ng", "pg", "fg", "kg",
  "s", "ms", "us", "µs", "\u03BCs", "ns", "ps", "min", "h", "hr", "d",
  "Hz", "kHz", "MHz", "GHz", "Pa", "kPa", "MPa", "bar", "mbar",
  "V", "mV", "uV", "µV", "A", "mA", "uA", "µA", "W", "mW", "uW", "µW",
  "J", "kJ", "kcal", "cal", "mol", "mmol", "umol", "µmol", "nmol", "pmol",
  "Da", "kDa", "MDa", "bp", "kb", "Mb", "Gb", "nt", "aa", "°C", "K", "rpm",
]);

const BIO_CHEMICALS: Record<string, Array<[string, "normal" | "sub" | "super"]>> = {
  "Ca2+": [["Ca", "normal"], ["2+", "super"]], "Ca^2+": [["Ca", "normal"], ["2+", "super"]],
  "Mg2+": [["Mg", "normal"], ["2+", "super"]], "Mg^2+": [["Mg", "normal"], ["2+", "super"]],
  "Fe2+": [["Fe", "normal"], ["2+", "super"]], "Fe^2+": [["Fe", "normal"], ["2+", "super"]],
  "Fe3+": [["Fe", "normal"], ["3+", "super"]], "Fe^3+": [["Fe", "normal"], ["3+", "super"]],
  "Zn2+": [["Zn", "normal"], ["2+", "super"]], "Zn^2+": [["Zn", "normal"], ["2+", "super"]],
  "Cu2+": [["Cu", "normal"], ["2+", "super"]], "Cu^2+": [["Cu", "normal"], ["2+", "super"]],
  "Mn2+": [["Mn", "normal"], ["2+", "super"]], "Mn^2+": [["Mn", "normal"], ["2+", "super"]],
  "H+": [["H", "normal"], ["+", "super"]], "H^+": [["H", "normal"], ["+", "super"]],
  "Na+": [["Na", "normal"], ["+", "super"]], "Na^+": [["Na", "normal"], ["+", "super"]],
  "K+": [["K", "normal"], ["+", "super"]], "K^+": [["K", "normal"], ["+", "super"]],
  "Li+": [["Li", "normal"], ["+", "super"]], "Li^+": [["Li", "normal"], ["+", "super"]],
  "Cl-": [["Cl", "normal"], [BIO_UNICODE_MINUS, "super"]], "Cl^-": [["Cl", "normal"], [BIO_UNICODE_MINUS, "super"]],
  "OH-": [["OH", "normal"], [BIO_UNICODE_MINUS, "super"]], "OH^-": [["OH", "normal"], [BIO_UNICODE_MINUS, "super"]],
  CO2: [["CO", "normal"], ["2", "sub"]],
  O2: [["O", "normal"], ["2", "sub"]],
  N2: [["N", "normal"], ["2", "sub"]],
  H2: [["H", "normal"], ["2", "sub"]],
  H2O: [["H", "normal"], ["2", "sub"], ["O", "normal"]],
  H2O2: [["H", "normal"], ["2", "sub"], ["O", "normal"], ["2", "sub"]],
  NH3: [["NH", "normal"], ["3", "sub"]],
  "NH4+": [["NH", "normal"], ["4", "sub"], ["+", "super"]],
  "NH4^+": [["NH", "normal"], ["4", "sub"], ["+", "super"]],
  CH4: [["CH", "normal"], ["4", "sub"]],
  NO2: [["NO", "normal"], ["2", "sub"]],
  "NO3-": [["NO", "normal"], ["3", "sub"], [BIO_UNICODE_MINUS, "super"]],
  "NO3^-": [["NO", "normal"], ["3", "sub"], [BIO_UNICODE_MINUS, "super"]],
  SO2: [["SO", "normal"], ["2", "sub"]],
  "SO4^2-": [["SO", "normal"], ["4", "sub"], [`2${BIO_UNICODE_MINUS}`, "super"]],
  "SO42-": [["SO", "normal"], ["4", "sub"], [`2${BIO_UNICODE_MINUS}`, "super"]],
  "PO4^3-": [["PO", "normal"], ["4", "sub"], [`3${BIO_UNICODE_MINUS}`, "super"]],
  "PO43-": [["PO", "normal"], ["4", "sub"], [`3${BIO_UNICODE_MINUS}`, "super"]],
  "HPO4^2-": [["HPO", "normal"], ["4", "sub"], [`2${BIO_UNICODE_MINUS}`, "super"]],
  "HPO42-": [["HPO", "normal"], ["4", "sub"], [`2${BIO_UNICODE_MINUS}`, "super"]],
  "H2PO4-": [["H", "normal"], ["2", "sub"], ["PO", "normal"], ["4", "sub"], [BIO_UNICODE_MINUS, "super"]],
  "H2PO4^-": [["H", "normal"], ["2", "sub"], ["PO", "normal"], ["4", "sub"], [BIO_UNICODE_MINUS, "super"]],
  "HCO3-": [["HCO", "normal"], ["3", "sub"], [BIO_UNICODE_MINUS, "super"]],
  "HCO3^-": [["HCO", "normal"], ["3", "sub"], [BIO_UNICODE_MINUS, "super"]],
  "CO3^2-": [["CO", "normal"], ["3", "sub"], [`2${BIO_UNICODE_MINUS}`, "super"]],
  "CO32-": [["CO", "normal"], ["3", "sub"], [`2${BIO_UNICODE_MINUS}`, "super"]],
};

const BIO_RESTRICTION_ENZYMES: Record<string, [string, string]> = {
  EcoRI: ["Eco", "RI"], EcoRV: ["Eco", "RV"], BamHI: ["Bam", "HI"], HindIII: ["Hind", "III"],
  XhoI: ["Xho", "I"], NotI: ["Not", "I"], SalI: ["Sal", "I"], PstI: ["Pst", "I"],
  KpnI: ["Kpn", "I"], SmaI: ["Sma", "I"], BglII: ["Bgl", "II"], NdeI: ["Nde", "I"],
  NcoI: ["Nco", "I"], SacI: ["Sac", "I"], SpeI: ["Spe", "I"], XbaI: ["Xba", "I"],
};

const BIO_GENE_CUES = new Set([
  "gene", "genes", "mrna", "transcript", "transcripts", "expression", "allele", "alleles",
  "locus", "loci", "knockout", "ko", "knockdown", "kd", "mutation", "mutations", "mutant",
  "deletion", "amplification", "promoter", "enhancer", "exon", "intron", "sirna", "shrna",
  "sgrna", "crispr", "genotype", "cdna", "rna", "rna-seq", "qpcr", "rt-qpcr",
]);

const BIO_PROTEIN_CUES = new Set([
  "protein", "proteins", "peptide", "peptides", "antibody", "antibodies", "western", "blot",
  "immunoblot", "kinase", "phosphatase", "enzyme", "receptor", "ligand", "complex", "dimer",
  "phosphorylation", "phosphorylated", "phospho", "ubiquitination", "acetylation", "cleavage",
  "domain", "residue", "binding", "inhibitor", "agonist", "antagonist", "immunostaining",
]);

const BIO_KNOWN_HUMAN_GENES = new Set([
  "TP53", "BRCA1", "BRCA2", "KRAS", "NRAS", "HRAS", "BRAF", "EGFR", "ERBB2", "PIK3CA",
  "PTEN", "AKT1", "MYC", "RB1", "APC", "SMAD4", "CDKN2A", "CDK4", "CDK6", "MDM2", "ATM",
  "ATR", "CHEK2", "PALB2", "VHL", "IDH1", "IDH2", "TERT", "ALK", "ROS1", "MET", "RET",
  "FGFR1", "FGFR2", "FGFR3", "JAK2", "STAT3", "NOTCH1", "CTNNB1", "ARID1A", "NF1", "NF2",
  "CD274", "PDCD1", "CTLA4", "GAPDH", "ACTB", "VEGFA", "HIF1A", "MTOR", "ESR1", "AR",
]);

const BIO_KNOWN_MOUSE_GENES = new Set([
  "Trp53", "Brca1", "Brca2", "Kras", "Nras", "Hras", "Braf", "Egfr", "Erbb2", "Pik3ca",
  "Pten", "Akt1", "Myc", "Rb1", "Apc", "Smad4", "Cdkn2a", "Mdm2", "Atm", "Vhl", "Idh1",
  "Rosa26", "Lgr5", "Sox2", "Oct4", "Pou5f1", "Nanog", "Pax6", "Foxp3", "Cd274", "Pdcd1",
  "Gapdh", "Actb", "Vegfa", "Hif1a", "Mtor",
]);

const BIO_UPRIGHT_PROTEINS = new Set([
  "p53", "p21", "p16", "p27", "p38", "p65", "IL-2", "IL-6", "IL-10", "IL-12", "TNF",
  "IFN", "IgG", "IgM", "IgA", "ATP", "ADP", "AMP", "GTP", "GDP", "NAD", "NADH", "DNA", "RNA", "PBS", "DMSO",
]);

const BIO_COMPARATORS = new Set(["=", "<", ">", "<=", ">=", "≤", "≥", "≈", "~", "≠"]);

function bioIsSiUnit(u: string): boolean {
  if (BIO_SI_UNITS.has(u)) return true;
  const slash = u.indexOf("/");
  if (slash > 0 && slash < u.length - 1) {
    const num = u.slice(0, slash);
    const den = u.slice(slash + 1);
    return (BIO_SI_UNITS.has(num) || ["cells", "U", "IU", "copies", "reads"].includes(num)) && BIO_SI_UNITS.has(den);
  }
  return false;
}

function bioNormalizeMicro(u: string): string {
  const slash = u.indexOf("/");
  if (slash > 0 && slash < u.length - 1) {
    return `${bioNormalizeMicro(u.slice(0, slash))}/${bioNormalizeMicro(u.slice(slash + 1))}`;
  }
  if (u.startsWith("\u03BC")) return BIO_UNICODE_MICRO + u.slice(1);
  if (/^u(?:m|M|L|l|g|s|A|V|W|N|J|mol|Mol)$/.test(u)) return BIO_UNICODE_MICRO + u.slice(1);
  return u;
}

function bioLooksLikeNumber(s: string): boolean {
  return /^[+\-\u2212±]?(?:\d+(?:\.\d+)?)(?:[eE][+\-\u2212]?\d+)?$/.test(s);
}

function bioPeelPunct(tok: string): [string, string, string] {
  let start = 0;
  while (start < tok.length && "([{\"'“‘".includes(tok[start])) start++;
  let end = tok.length;
  while (end > start) {
    const ch = tok[end - 1];
    if (")]}\",;:!?'”’".includes(ch)) {
      end--;
    } else if (ch === ".") {
      const prefix = tok.slice(start, end - 1);
      if (prefix.length === 1 && /^[A-Z]$/.test(prefix)) break;
      end--;
    } else {
      break;
    }
  }
  return [tok.slice(0, start), tok.slice(start, end), tok.slice(end)];
}

function bioFormatAlleleSup(s: string): string {
  return s.replace(/-/g, BIO_UNICODE_MINUS);
}

function normalizeSpeciesMode(mode?: SpeciesMode | string): "auto" | "human_hgnc" | "mouse_mgi" | "bacterial" {
  const m = (mode ?? "auto").toLowerCase();
  if (m === "human" || m === "human_hgnc" || m === "hgnc") return "human_hgnc";
  if (m === "mouse" || m === "mouse_mgi" || m === "mgi") return "mouse_mgi";
  if (m === "bacterial" || m === "prokaryotic") return "bacterial";
  return "auto";
}

function bioTypesetLineText(
  lineText: string,
  speciesMode: "auto" | "human_hgnc" | "mouse_mgi" | "bacterial",
  bold: boolean,
  ink: string,
): TextLineRun[] {
  if (!lineText) return [];
  const rawTokens = lineText.match(/\s+|\S+/g) ?? [];
  const wordIndices: number[] = [];
  rawTokens.forEach((t, idx) => {
    if (!/^\s+$/.test(t)) wordIndices.push(idx);
  });

  const out: TextLineRun[] = [];
  const push = (text: string, italic: boolean, baseline: "normal" | "sub" | "super") => {
    if (!text) return;
    const prev = out[out.length - 1];
    if (prev && prev.bold === bold && prev.italic === italic && prev.baseline === baseline && prev.ink === ink) {
      prev.text += text;
    } else {
      out.push({ text, bold, italic, baseline, ink });
    }
  };

  const inferLocalCtx = (tokIdx: number): "auto" | "gene" | "protein" => {
    const pos = wordIndices.indexOf(tokIdx);
    if (pos < 0) return "auto";
    for (let dist = 1; dist <= 3; dist++) {
      let geneHit = false;
      let protHit = false;
      if (pos + dist < wordIndices.length) {
        const c = bioPeelPunct(rawTokens[wordIndices[pos + dist]])[1].toLowerCase();
        if (BIO_GENE_CUES.has(c)) geneHit = true;
        if (BIO_PROTEIN_CUES.has(c)) protHit = true;
      }
      if (pos - dist >= 0) {
        const c = bioPeelPunct(rawTokens[wordIndices[pos - dist]])[1].toLowerCase();
        if (BIO_GENE_CUES.has(c)) geneHit = true;
        if (BIO_PROTEIN_CUES.has(c)) protHit = true;
      }
      if (protHit && !geneHit) return "protein";
      if (geneHit && !protHit) return "gene";
    }
    return "auto";
  };

  const prevCore = (idx: number): string | null => {
    for (let j = idx - 1; j >= 0; j--) if (!/^\s+$/.test(rawTokens[j])) return bioPeelPunct(rawTokens[j])[1];
    return null;
  };
  const nextCore = (idx: number): string | null => {
    for (let j = idx + 1; j < rawTokens.length; j++) if (!/^\s+$/.test(rawTokens[j])) return bioPeelPunct(rawTokens[j])[1];
    return null;
  };

  let ti = 0;
  while (ti < rawTokens.length) {
    const tok = rawTokens[ti];
    if (/^\s+$/.test(tok)) {
      if (tok === " " && ti > 0 && ti + 1 < rawTokens.length) {
        const [, pc, pt] = bioPeelPunct(rawTokens[ti - 1]);
        const [nl, nc] = bioPeelPunct(rawTokens[ti + 1]);
        if (!pt && !nl && bioLooksLikeNumber(pc) && bioIsSiUnit(nc)) {
          push(BIO_UNICODE_THIN_SPACE, false, "normal");
          ti++;
          continue;
        }
      }
      push(tok, false, "normal");
      ti++;
      continue;
    }

    // 1. Multi-word Latin phrases
    let matchedLatin = false;
    for (const phrase of BIO_LATIN_PHRASES) {
      const endIdx = ti + (phrase.length - 1) * 2;
      if (endIdx >= rawTokens.length) continue;
      let ok = true;
      let lead = "";
      let trail = "";
      const words: string[] = [];
      for (let w = 0; w < phrase.length; w++) {
        const idx = ti + w * 2;
        if (w > 0 && rawTokens[idx - 1] !== " ") {
          ok = false;
          break;
        }
        const rawW = rawTokens[idx];
        let l = "";
        let c = rawW;
        let tr = "";
        if (w === 0) {
          const m = /^([([{"'“‘]*)(.*)$/.exec(rawW);
          if (m) {
            l = m[1];
            c = m[2];
          }
          lead = l;
        }
        if (w === phrase.length - 1) {
          let e = c.length;
          while (e > 0) {
            const ch = c[e - 1];
            if (")]}\",;:!?'”’".includes(ch)) e--;
            else if (ch === "." && c.slice(0, e).toLowerCase() !== "al.") e--;
            else break;
          }
          tr = c.slice(e);
          c = c.slice(0, e);
          trail = tr;
        }
        if (c.toLowerCase() !== phrase[w].toLowerCase()) {
          ok = false;
          break;
        }
        words.push(c);
      }
      if (ok) {
        if (lead) push(lead, false, "normal");
        push(words.join(" "), true, "normal");
        if (trail) push(trail, false, "normal");
        ti = endIdx + 1;
        matchedLatin = true;
        break;
      }
    }
    if (matchedLatin) continue;

    // 2. Single token
    const [lead, core, trail] = bioPeelPunct(tok);
    if (lead) push(lead, false, "normal");

    if (core) {
      const pWord = prevCore(ti);
      const nWord = nextCore(ti);
      const ctx = inferLocalCtx(ti);
      let handled = false;

      if (BIO_UPRIGHT_PROTEINS.has(core)) {
        push(core, false, "normal");
        handled = true;
      }
      // Standalone SI unit after number
      if (!handled && pWord && bioLooksLikeNumber(pWord) && bioIsSiUnit(core)) {
        push(bioNormalizeMicro(core), false, "normal");
        handled = true;
      }
      // Attached number + SI unit (e.g. 50um, 10mM, -5°C)
      if (!handled) {
        const mNumUnit = /^([+\-\u2212]?\d+(?:\.\d+)?)([A-Za-zµ\u03BC°/]+)$/.exec(core);
        if (mNumUnit && bioIsSiUnit(mNumUnit[2])) {
          const numStr = mNumUnit[1].startsWith("-") ? BIO_UNICODE_MINUS + mNumUnit[1].slice(1) : mNumUnit[1];
          push(`${numStr}${BIO_UNICODE_THIN_SPACE}${bioNormalizeMicro(mNumUnit[2])}`, false, "normal");
          handled = true;
        }
      }
      // Scientific notation (e.g. 1.8e-9, -3.2e-5)
      if (!handled) {
        const mSci = /^([+\-\u2212]?)(\d+(?:\.\d+)?)[eE]([+\-\u2212]?)(\d+)$/.exec(core);
        if (mSci) {
          const sign = mSci[1] === "-" || mSci[1] === BIO_UNICODE_MINUS ? BIO_UNICODE_MINUS : mSci[1];
          const expSign = mSci[3] === "-" || mSci[3] === BIO_UNICODE_MINUS ? BIO_UNICODE_MINUS : "";
          push(`${sign}${mSci[2]}${BIO_UNICODE_THIN_SPACE}${BIO_UNICODE_TIMES}${BIO_UNICODE_THIN_SPACE}10`, false, "normal");
          push(`${expSign}${mSci[4]}`, false, "super");
          handled = true;
        }
      }
      // Negative number -> Unicode minus
      if (!handled && core.startsWith("-") && bioLooksLikeNumber(core.slice(1)) && !core.startsWith("--") && !core.startsWith("-+")) {
        push(BIO_UNICODE_MINUS + core.slice(1), false, "normal");
        handled = true;
      }
      // cis- / trans- prefix
      if (!handled) {
        const mLat = /^(cis|trans)(-.*)$/i.exec(core);
        if (mLat) {
          push(mLat[1], true, "normal");
          push(mLat[2], false, "normal");
          handled = true;
        }
      }
      // Biophysical & statistical symbols
      if (!handled) {
        const mIc = /^(IC|EC|LD|ED|GI|CC|LC|TCID)(\d+)$/.exec(core);
        if (mIc) {
          push(mIc[1], false, "normal");
          push(mIc[2], false, "sub");
          handled = true;
        } else if (core === "Kd" || core === "KD") {
          push("K", true, "normal");
          push(core === "KD" ? "D" : "d", false, "sub");
          handled = true;
        } else if (core === "Ki" || core === "KI") {
          push("K", true, "normal");
          push(core === "KI" ? "I" : "i", false, "sub");
          handled = true;
        } else if (core === "Km" || core === "KM") {
          push("K", true, "normal");
          push(core === "KM" ? "M" : "m", false, "sub");
          handled = true;
        } else if (core === "kcat" || core === "Kcat") {
          push("k", true, "normal");
          push("cat", false, "sub");
          handled = true;
        } else if (core === "kon" || core === "koff") {
          push("k", true, "normal");
          push(core.slice(1), false, "sub");
          handled = true;
        } else if (core === "Vmax") {
          push("V", true, "normal");
          push("max", false, "sub");
          handled = true;
        } else if (core === "pKa") {
          push("p", false, "normal");
          push("K", true, "normal");
          push("a", false, "sub");
          handled = true;
        } else if (core === "t1/2") {
          push("t", true, "normal");
          push("1/2", false, "sub");
          handled = true;
        } else if (core === "R^2" || core === "r^2") {
          push(core[0], true, "normal");
          push("2", false, "super");
          handled = true;
        } else if (core === "p-value" || core === "P-value") {
          push("P", true, "normal");
          push("-value", false, "normal");
          handled = true;
        } else if (nWord && BIO_COMPARATORS.has(nWord)) {
          if (core === "p" || core === "P") {
            push("P", true, "normal");
            handled = true;
          } else if (["n", "N", "r", "t", "F", "z", "Z"].includes(core)) {
            push(core, true, "normal");
            handled = true;
          } else if (core === "R2") {
            push("R", true, "normal");
            push("2", false, "super");
            handled = true;
          }
        }
        if (!handled) {
          const mCmp = /^(p|P|n|N|r|t|F|R\^2|R2)(<=|>=|≤|≥|<|>|=)(.+)$/.exec(core);
          if (mCmp) {
            const [, lhs, cmp, rhs] = mCmp;
            if (lhs === "p" || lhs === "P") push("P", true, "normal");
            else if (lhs === "R^2" || lhs === "R2") {
              push("R", true, "normal");
              push("2", false, "super");
            } else push(lhs, true, "normal");
            push(cmp, false, "normal");
            const mRhsSci = /^([+\-\u2212]?)(\d+(?:\.\d+)?)[eE]([+\-\u2212]?)(\d+)$/.exec(rhs);
            if (mRhsSci) {
              const s = mRhsSci[1] === "-" || mRhsSci[1] === BIO_UNICODE_MINUS ? BIO_UNICODE_MINUS : mRhsSci[1];
              const es = mRhsSci[3] === "-" || mRhsSci[3] === BIO_UNICODE_MINUS ? BIO_UNICODE_MINUS : "";
              push(`${s}${mRhsSci[2]}${BIO_UNICODE_THIN_SPACE}${BIO_UNICODE_TIMES}${BIO_UNICODE_THIN_SPACE}10`, false, "normal");
              push(`${es}${mRhsSci[4]}`, false, "super");
            } else if (rhs.startsWith("-") && bioLooksLikeNumber(rhs.slice(1))) {
              push(BIO_UNICODE_MINUS + rhs.slice(1), false, "normal");
            } else {
              push(rhs, false, "normal");
            }
            handled = true;
          }
        }
      }
      // Chemicals
      if (!handled && Object.hasOwn(BIO_CHEMICALS, core)) {
        for (const [txt, bl] of BIO_CHEMICALS[core]) push(txt, false, bl);
        handled = true;
      }
      // Restriction enzymes
      if (!handled && Object.hasOwn(BIO_RESTRICTION_ENZYMES, core)) {
        const [gen, tail] = BIO_RESTRICTION_ENZYMES[core];
        push(gen, true, "normal");
        push(tail, false, "normal");
        handled = true;
      }
      // Alleles
      if (!handled) {
        if (core === "CreERT2" || core === "CreER" || core === "Cre-ERT2") {
          push(core, true, "normal");
          handled = true;
        } else if (core.includes("^")) {
          const idx = core.indexOf("^");
          const stem = core.slice(0, idx);
          const allele = core.slice(idx + 1);
          if (stem && allele && /^[A-Za-z][A-Za-z0-9-]{1,15}$/.test(stem)) {
            push(stem, true, "normal");
            push(bioFormatAlleleSup(allele), false, "super");
            handled = true;
          }
        } else {
          for (const stem of BIO_KNOWN_MOUSE_GENES) {
            if (core.startsWith(stem) && core.length > stem.length) {
              const rest = core.slice(stem.length);
              if (/^(?:fl\/fl|flox\/flox|fl\/\+|LSL-[A-Z0-9]+\/\+|[A-Z]\d+[A-Z]\/\+|Min\/\+|-\/-|\+\/-|\+\/\+)$/.test(rest)) {
                push(stem, true, "normal");
                push(bioFormatAlleleSup(rest), false, "super");
                handled = true;
                break;
              }
            }
          }
          if (!handled) {
            for (const stem of BIO_KNOWN_HUMAN_GENES) {
              if (core.startsWith(stem) && core.length > stem.length) {
                const rest = core.slice(stem.length);
                if (/^(?:-\/-|\+\/-|\+\/\+)$/.test(rest)) {
                  push(stem, true, "normal");
                  push(bioFormatAlleleSup(rest), false, "super");
                  handled = true;
                  break;
                }
              }
            }
          }
        }
      }
      // Bacterial gene locus (recA, lacZ+, gyrA)
      if (!handled && (speciesMode === "bacterial" || speciesMode === "auto") && ctx !== "protein") {
        const mBac = /^([a-z]{3}[A-Z])([+-])?$/.exec(core);
        if (mBac) {
          push(mBac[1], true, "normal");
          if (mBac[2]) push(mBac[2] === "-" ? BIO_UNICODE_MINUS : "+", false, "super");
          handled = true;
        }
      }
      // Species-aware gene vs protein italicization
      if (!handled && ctx !== "protein" && !core.startsWith("p-") && !lead.endsWith("p-")) {
        const isGenericHgnc = /^[A-Z][A-Z0-9]{2,9}$/.test(core) && /\d/.test(core);
        const isGenericMgi = /^[A-Z][a-z]{2,8}\d+[a-z0-9]*$/.test(core);
        const italicize =
          ctx === "gene" &&
          (speciesMode === "human_hgnc"
            ? BIO_KNOWN_HUMAN_GENES.has(core) || isGenericHgnc
            : speciesMode === "mouse_mgi"
              ? BIO_KNOWN_MOUSE_GENES.has(core) || isGenericMgi
              : speciesMode === "bacterial"
                ? /^[a-z]{3}[A-Z]?$/.test(core)
                : BIO_KNOWN_HUMAN_GENES.has(core) || BIO_KNOWN_MOUSE_GENES.has(core) || isGenericHgnc);
        if (italicize) {
          push(core, true, "normal");
          handled = true;
        }
      }
      if (!handled) push(core, false, "normal");
    }

    if (trail) push(trail, false, "normal");
    ti++;
  }
  return out;
}

/** Apply deterministic scientific nomenclature typesetting to `TextNode.runs` (matches Rust `BioTypesetLexer`). */
export function bioTypesetRuns(runs: readonly Run[], speciesMode?: SpeciesMode | string): TextLineRun[] {
  const sp = normalizeSpeciesMode(speciesMode);
  const out: TextLineRun[] = [];
  for (const r of runs) {
    if (r.italic || r.baseline !== "normal") {
      out.push({ ...r });
      continue;
    }
    const parts = r.text.split("\n");
    parts.forEach((part, idx) => {
      if (idx > 0) out.push({ text: "\n", bold: r.bold, italic: false, baseline: "normal", ink: r.ink });
      if (part) out.push(...bioTypesetLineText(part, sp, r.bold, r.ink));
    });
  }
  return out;
}

export function textLines(n: TextNode): TextLineRun[][] {
  const effectiveRuns: readonly TextLineRun[] = n.bioTypeset ? bioTypesetRuns(n.runs, n.speciesMode) : n.runs;
  const lines: TextLineRun[][] = [[]];
  for (const r of effectiveRuns) {
    const parts = r.text.split("\n");
    parts.forEach((part, i) => {
      if (i > 0) lines.push([]);
      if (part) lines[lines.length - 1].push({ ...r, text: part });
    });
  }
  return lines;
}

function measureRunWidthMm(
  text: string,
  fontPt: number,
  bold: boolean,
  italic: boolean,
  baseline: "normal" | "sub" | "super",
  letterSpacingEm = 0,
): number {
  const pt = baseline === "normal" ? fontPt : fontPt * 0.7;
  const base = measureText(text, pt, bold, italic);
  if (!letterSpacingEm || text.length === 0) return base;
  return base + letterSpacingEm * (pt * (25.4 / 72)) * text.length;
}

/** Word-wrap lines of a text node to fit within `boxWidthMm` (preserving explicit LF breaks, run styles, and keeping cross-run words intact). */
export function wrapTextLines(n: TextNode, boxWidthMm: number | undefined = n.boxWidthMm): TextLineRun[][] {
  const rawLines = textLines(n);
  if (!boxWidthMm || boxWidthMm <= 0) return rawLines;
  const ls = n.letterSpacingEm ?? 0;
  const out: TextLineRun[][] = [];

  const pushMerged = (line: TextLineRun[], run: TextLineRun) => {
    const prev = line[line.length - 1];
    if (prev && prev.bold === run.bold && prev.italic === run.italic && prev.baseline === run.baseline && prev.ink === run.ink) {
      prev.text += run.text;
    } else {
      line.push({ ...run });
    }
  };

  type WrapAtom = { isSpace: boolean; runs: TextLineRun[]; widthMm: number };

  for (const rawLine of rawLines) {
    if (rawLine.length === 0) {
      out.push([]);
      continue;
    }
    const atoms: WrapAtom[] = [];
    for (const r of rawLine) {
      const tokens = r.text.split(/(\s+)/).filter((t) => t.length > 0);
      for (const tok of tokens) {
        const isSpace = /^\s+$/.test(tok);
        const tokW = measureRunWidthMm(tok, n.fontPt, r.bold, r.italic, r.baseline, ls);
        const seg: TextLineRun = { ...r, text: tok };
        const prev = atoms[atoms.length - 1];
        if (prev && prev.isSpace === isSpace) {
          pushMerged(prev.runs, seg);
          prev.widthMm += tokW;
        } else {
          atoms.push({ isSpace, runs: [seg], widthMm: tokW });
        }
      }
    }

    let curLine: TextLineRun[] = [];
    let curW = 0;

    for (const atom of atoms) {
      if (curLine.length > 0 && !atom.isSpace && curW + atom.widthMm > boxWidthMm + 1e-6) {
        // Trim trailing whitespace from finished line
        while (curLine.length > 0 && /^\s+$/.test(curLine[curLine.length - 1].text)) {
          curLine.pop();
        }
        if (curLine.length > 0) {
          curLine[curLine.length - 1].text = curLine[curLine.length - 1].text.replace(/\s+$/, "");
        }
        out.push(curLine);
        curLine = [];
        curW = 0;
      }
      if (curLine.length === 0 && atom.isSpace) continue;
      for (const seg of atom.runs) pushMerged(curLine, seg);
      curW += atom.widthMm;
    }
    out.push(curLine);
  }
  return out;
}

export function textLocalBox(n: TextNode): Box {
  const em = n.fontPt * (25.4 / 72);
  const ls = n.letterSpacingEm ?? 0;
  const lh = n.lineHeight ?? 1.2;
  const lines = n.boxWidthMm ? wrapTextLines(n, n.boxWidthMm) : textLines(n);
  let w = 0;
  for (const line of lines) {
    let lw = 0;
    for (const r of line) lw += measureRunWidthMm(r.text, n.fontPt, r.bold, r.italic, r.baseline, ls);
    w = Math.max(w, lw);
  }
  if (n.boxWidthMm) w = Math.max(w, n.boxWidthMm);
  const h = em * lh * (lines.length - 1) + em * 1.0;
  const x = n.align === "left" ? 0 : n.align === "center" ? -w / 2 : -w;
  // Origin is the first baseline at the alignment anchor.
  return { x, y: -em * 0.8, w, h };
}

// ---- Path sampling (for Text-on-Path & Path Repeats) ----
const CIRCLE_K = 0.5522847498;

export function anchorsToPathCmds(anchors: readonly PathAnchor[], closed: boolean): Cmd[] {
  if (anchors.length === 0) return [];
  const cmds: Cmd[] = [["M", anchors[0].x, anchors[0].y]];
  const segCount = closed ? anchors.length : anchors.length - 1;
  for (let i = 0; i < segCount; i++) {
    const a = anchors[i];
    const b = anchors[(i + 1) % anchors.length];
    const hasOut = a.outX !== undefined && a.outY !== undefined && (Math.abs(a.outX - a.x) > 1e-6 || Math.abs(a.outY - a.y) > 1e-6);
    const hasIn = b.inX !== undefined && b.inY !== undefined && (Math.abs(b.inX - b.x) > 1e-6 || Math.abs(b.inY - b.y) > 1e-6);
    if (hasOut || hasIn) {
      cmds.push(["C", a.outX ?? a.x, a.outY ?? a.y, b.inX ?? b.x, b.inY ?? b.y, b.x, b.y]);
    } else {
      cmds.push(["L", b.x, b.y]);
    }
  }
  if (closed) cmds.push(["Z"]);
  return cmds;
}

export function shapeOrPathLocalCmds(n: ShapeNode | VectorPathNode): Cmd[] {
  if (n.type === "vector_path") {
    const cmds = anchorsToPathCmds(n.anchors, n.closed);
    if (n.subpaths) {
      for (const sp of n.subpaths) {
        if (sp.anchors.length > 0) cmds.push(...anchorsToPathCmds(sp.anchors, sp.closed));
      }
    }
    return cmds;
  }
  const w = n.widthMm;
  const h = n.heightMm;
  const cornerR = n.cornerRadiusMm ?? n.radiusMm;
  switch (n.kind) {
    case "rect": {
      const r = Math.min(cornerR, w / 2, h / 2);
      if (r <= 0) return [["M", 0, 0], ["L", w, 0], ["L", w, h], ["L", 0, h], ["Z"]];
      const k = CIRCLE_K * r;
      return [
        ["M", r, 0], ["L", w - r, 0], ["C", w - r + k, 0, w, r - k, w, r],
        ["L", w, h - r], ["C", w, h - r + k, w - r + k, h, w - r, h],
        ["L", r, h], ["C", r - k, h, 0, h - r + k, 0, h - r],
        ["L", 0, r], ["C", 0, r - k, r - k, 0, r, 0], ["Z"],
      ];
    }
    case "ellipse": {
      const cx = w / 2, cy = h / 2, rx = w / 2, ry = h / 2;
      const kx = CIRCLE_K * rx, ky = CIRCLE_K * ry;
      return [
        ["M", cx + rx, cy],
        ["C", cx + rx, cy + ky, cx + kx, cy + ry, cx, cy + ry],
        ["C", cx - kx, cy + ry, cx - rx, cy + ky, cx - rx, cy],
        ["C", cx - rx, cy - ky, cx - kx, cy - ry, cx, cy - ry],
        ["C", cx + kx, cy - ry, cx + rx, cy - ky, cx + rx, cy],
        ["Z"],
      ];
    }
    case "line":
      return [["M", 0, 0], ["L", w, h]];
    case "polygon":
      return anchorsToPathCmds(buildPolygonPath(n.sides ?? 6, w, h), true);
    case "star":
      return anchorsToPathCmds(buildStarPath(n.sides ?? 5, n.innerRadiusRatio ?? 0.45, w, h), true);
    case "callout":
      return anchorsToPathCmds(buildCalloutPath(w, h, cornerR > 0 ? cornerR : 2.5), true);
    case "bracket":
      return anchorsToPathCmds(buildBracketPath("curly", w, h), false);
  }
}

export type PathArcSample = { pts: Point[]; cum: number[]; isJump?: boolean[]; length: number };

export function sampleCmdsArcLength(cmds: readonly Cmd[], perCubic = 32): PathArcSample {
  const pts: Point[] = [];
  const isJump: boolean[] = [];
  let cur: Point = [0, 0];
  let subStart: Point = [0, 0];
  for (const c of cmds) {
    if (c[0] === "M") {
      cur = [c[1], c[2]];
      subStart = cur;
      isJump.push(pts.length > 0);
      pts.push(cur);
    } else if (c[0] === "L") {
      cur = [c[1], c[2]];
      isJump.push(false);
      pts.push(cur);
    } else if (c[0] === "C") {
      const p0 = cur, c1: Point = [c[1], c[2]], c2: Point = [c[3], c[4]], p3: Point = [c[5], c[6]];
      for (let i = 1; i <= perCubic; i++) {
        isJump.push(false);
        pts.push(cubic(p0, c1, c2, p3, i / perCubic));
      }
      cur = p3;
    } else if (c[0] === "Z") {
      if (Math.hypot(subStart[0] - cur[0], subStart[1] - cur[1]) > 1e-6) {
        isJump.push(false);
        pts.push(subStart);
        cur = subStart;
      }
    }
  }
  const cum: number[] = [];
  if (pts.length > 0) cum.push(0);
  for (let i = 1; i < pts.length; i++) {
    const segLen = isJump[i] ? 0 : Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    cum.push(cum[i - 1] + segLen);
  }
  return { pts, cum, isJump, length: cum[cum.length - 1] ?? 0 };
}

export function sampleAtDistance(sample: PathArcSample, distMm: number): { point: Point; tangent: Point; angleDeg: number } {
  if (sample.pts.length === 0) return { point: [0, 0], tangent: [1, 0], angleDeg: 0 };
  if (sample.pts.length === 1 || sample.length <= 1e-9) return { point: sample.pts[0], tangent: [1, 0], angleDeg: 0 };
  const d = Math.max(0, Math.min(sample.length, distMm));
  let lo = 0, hi = sample.cum.length - 1;
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (sample.cum[mid] < d) lo = mid;
    else hi = mid;
  }
  // Never interpolate across M (moveto) jumps or zero-length segments
  if (sample.isJump?.[hi] || sample.cum[hi] - sample.cum[lo] <= 1e-12) {
    let idx = hi;
    while (idx < sample.pts.length - 1 && (sample.isJump?.[idx + 1] || sample.cum[idx + 1] - sample.cum[idx] <= 1e-12)) {
      idx++;
    }
    if (idx < sample.pts.length - 1 && !sample.isJump?.[idx + 1] && sample.cum[idx + 1] - sample.cum[idx] > 1e-12) {
      lo = idx;
      hi = idx + 1;
    } else {
      idx = lo;
      while (idx > 0 && (sample.isJump?.[idx] || sample.cum[idx] - sample.cum[idx - 1] <= 1e-12)) {
        idx--;
      }
      if (idx > 0 && !sample.isJump?.[idx] && sample.cum[idx] - sample.cum[idx - 1] > 1e-12) {
        lo = idx - 1;
        hi = idx;
      }
    }
  }
  const seg = sample.cum[hi] - sample.cum[lo] || 1;
  const f = Math.max(0, Math.min(1, (d - sample.cum[lo]) / seg));
  const a = sample.pts[lo], b = sample.pts[hi];
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const len = Math.hypot(dx, dy) || 1;
  const tx = dx / len, ty = dy / len;
  return {
    point: [a[0] + dx * f, a[1] + dy * f],
    tangent: [tx, ty],
    angleDeg: (Math.atan2(ty, tx) * 180) / Math.PI,
  };
}

export function transformCmds(m: Mat, cmds: readonly Cmd[]): Cmd[] {
  return cmds.map((c) => {
    if (c[0] === "Z") return c;
    if (c[0] === "C") {
      const a = apply(m, [c[1], c[2]]), b = apply(m, [c[3], c[4]]), d = apply(m, [c[5], c[6]]);
      return ["C", a[0], a[1], b[0], b[1], d[0], d[1]];
    }
    const p = apply(m, [c[1], c[2]]);
    return [c[0], p[0], p[1]];
  });
}

/** Sample world-mm point and unit tangent along a VectorPathNode or ShapeNode at normalized t in [0, 1]. */
export function samplePathPointAndTangent(
  doc: FigSmithDocV1,
  pathId: Id,
  t: number,
  pm: ParentMap = parentMap(doc),
): { point: Point; tangent: Point; angleDeg: number; totalLengthMm: number } | null {
  const n = ownGet(doc.nodes, pathId);
  if (!n || (n.type !== "vector_path" && n.type !== "shape")) return null;
  const lb = localBox(doc, n);
  const m = mul(worldMatrix(doc, pathId, pm), localFlipMatrix(lb, n.flipX, n.flipY));
  const worldCmds = transformCmds(m, shapeOrPathLocalCmds(n));
  const sample = sampleCmdsArcLength(worldCmds);
  const clamped = Math.max(0, Math.min(1, t));
  const res = sampleAtDistance(sample, clamped * sample.length);
  return { ...res, totalLengthMm: sample.length };
}

/** Single-instance local bounding box of a GroupNode (honoring panel, clipChildId, symbolRef, and children). */
export function groupBaseLocalBox(doc: FigSmithDocV1, n: GroupNode): Box {
  if (n.panel) return { ...n.panel.frame };
  if (n.clipChildId) {
    const clipChild = ownGet(doc.nodes, n.clipChildId);
    if (clipChild && hasPose(clipChild)) {
      return transformBox(poseMatrix(clipChild), localBox(doc, clipChild));
    }
  }
  let acc: Box | null = null;
  const sym = n.symbolRef ? ownGet(doc.symbols, n.symbolRef) : undefined;
  if (sym) {
    acc = { x: 0, y: 0, w: sym.widthMm, h: sym.heightMm };
  }
  for (const c of n.children) {
    const child = ownGet(doc.nodes, c);
    if (!child) continue;
    const b = hasPose(child) ? transformBox(poseMatrix(child), localBox(doc, child)) : null;
    if (b) acc = acc ? union(acc, b) : b;
  }
  return acc ?? { x: 0, y: 0, w: 0, h: 0 };
}

/** World-space instance matrices for a GroupNode with `repeat` (used by worldBounds and hitTest). */
export function repeatInstanceWorldMatrices(
  doc: FigSmithDocV1,
  n: GroupNode,
  pm: ParentMap = parentMap(doc),
): Mat[] {
  const base = groupBaseLocalBox(doc, n);
  const wm = worldMatrix(doc, n.id, pm);
  const gm = mul(wm, localFlipMatrix(base, n.flipX, n.flipY));
  if (!n.repeat) return [gm];
  const mats: Mat[] = [];
  if (n.repeat.kind === "radial") {
    const count = n.repeat.count;
    const radius = n.repeat.radiusMm;
    const startDeg = n.repeat.startAngleDeg ?? 0;
    const rotateItems = n.repeat.rotateItems ?? true;
    for (let i = 0; i < count; i++) {
      const angleDeg = startDeg + (360 * i) / count;
      const rad = (angleDeg * Math.PI) / 180;
      const itemM = poseMatrix({ originMm: [Math.cos(rad) * radius, Math.sin(rad) * radius], rotationDeg: rotateItems ? angleDeg : 0, scale: 1 });
      mats.push(mul(gm, itemM));
    }
  } else if (n.repeat.kind === "grid") {
    const { rows, cols, gapXMm, gapYMm } = n.repeat;
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        mats.push(mul(gm, [1, 0, 0, 1, c * gapXMm, r * gapYMm]));
      }
    }
  } else if (n.repeat.kind === "path") {
    const pathNode = ownGet(doc.nodes, n.repeat.pathId);
    if (!pathNode || (pathNode.type !== "vector_path" && pathNode.type !== "shape")) return [gm];
    const plb = localBox(doc, pathNode);
    const pmMat = mul(worldMatrix(doc, pathNode.id, pm), localFlipMatrix(plb, pathNode.flipX, pathNode.flipY));
    const worldCmds = transformCmds(pmMat, shapeOrPathLocalCmds(pathNode));
    const closed = pathNode.type === "vector_path" ? pathNode.closed : pathNode.kind !== "line" && pathNode.kind !== "bracket";
    const sample = sampleCmdsArcLength(worldCmds);
    const count = n.repeat.count;
    const alignTangent = n.repeat.alignTangent ?? true;
    const pWorld = parentWorld(doc, n.id, pm);
    const pScale = Math.hypot(pWorld[0], pWorld[1]);
    const flipM = localFlipMatrix(base, n.flipX, n.flipY);
    for (let i = 0; i < count; i++) {
      const t = closed ? i / count : count > 1 ? i / (count - 1) : 0.5;
      const pt = sampleAtDistance(sample, t * sample.length);
      if (alignTangent) {
        const instM = mul(
          poseMatrix({
            originMm: pt.point,
            rotationDeg: pt.angleDeg,
            scale: n.scale * pScale,
            scaleX: n.scaleX,
            scaleY: n.scaleY,
            skewXDeg: n.skewXDeg,
            skewYDeg: n.skewYDeg,
          }),
          flipM,
        );
        mats.push(instM);
      } else {
        mats.push([gm[0], gm[1], gm[2], gm[3], pt.point[0], pt.point[1]]);
      }
    }
  }
  return mats.length > 0 ? mats : [gm];
}

/** Local (pre-pose) bounding box of a posed node. */
export function localBox(doc: FigSmithDocV1, n: PosedNode): Box {
  switch (n.type) {
    case "icon":
      return { x: 0, y: 0, w: n.widthMm, h: iconHeight(n.widthMm, ownGet(doc.attribution, n.iconId)) };
    case "microplate":
      return { x: 0, y: 0, w: n.widthMm, h: n.widthMm * PLATE_ASPECT };
    case "labware":
    case "shape":
    case "linked_panel":
      return { x: 0, y: 0, w: n.widthMm, h: n.heightMm };
    case "vector_path": {
      let acc: Box = pathBoundsMm(n.anchors, n.closed);
      if (n.subpaths && n.subpaths.length > 0) {
        for (const sp of n.subpaths) {
          if (sp.anchors.length === 0) continue;
          const sb = pathBoundsMm(sp.anchors, sp.closed);
          acc = n.anchors.length === 0 && acc.w === 0 && acc.h === 0 ? sb : union(acc, sb);
        }
      }
      return { x: acc.x, y: acc.y, w: acc.w, h: acc.h };
    }
    case "text":
      return textLocalBox(n);
    case "parametric_membrane":
    case "parametric_dna": {
      const pad = n.type === "parametric_membrane" ? n.thicknessMm / 2 : n.amplitudeMm;
      const s = sampleSpine(n.spine, 16);
      const b = boundsOf(s.pts);
      return { x: b.x - pad, y: b.y - pad, w: b.w + 2 * pad, h: b.h + 2 * pad };
    }
    case "parametric_protein": {
      const w = n.widthMm ?? DEFAULT_PROTEIN_SIZE_MM;
      const h = n.heightMm ?? w;
      return { x: 0, y: 0, w, h };
    }
    case "data_plot": {
      const w = n.widthMm ?? DEFAULT_DATA_PLOT_WIDTH_MM;
      const h = n.heightMm ?? DEFAULT_DATA_PLOT_HEIGHT_MM;
      return { x: 0, y: 0, w, h };
    }
    case "group":
      return groupBaseLocalBox(doc, n);
  }
}

export function boundsOf(pts: Point[]): Box {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of pts) {
    if (x < x0) x0 = x;
    if (y < y0) y0 = y;
    if (x > x1) x1 = x;
    if (y > y1) y1 = y;
  }
  if (!Number.isFinite(x0)) return { x: 0, y: 0, w: 0, h: 0 };
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}
export function corners(b: Box): Point[] {
  return [[b.x, b.y], [b.x + b.w, b.y], [b.x + b.w, b.y + b.h], [b.x, b.y + b.h]];
}
export function transformBox(m: Mat, b: Box): Box {
  return boundsOf(corners(b).map((p) => apply(m, p)));
}
export function union(a: Box, b: Box): Box {
  const x = Math.min(a.x, b.x), y = Math.min(a.y, b.y);
  return { x, y, w: Math.max(a.x + a.w, b.x + b.w) - x, h: Math.max(a.y + a.h, b.y + b.h) - y };
}
export function intersects(a: Box, b: Box): boolean {
  return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
}
export function interArea(a: Box, b: Box): number {
  const w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
  const h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
  return w > 0 && h > 0 ? w * h : 0;
}

const PORT_ALIAS: Record<string, string> = {
  N: "north", north: "N",
  E: "east", east: "E",
  S: "south", south: "S",
  W: "west", west: "W",
};

/** Local flip matrix around the center of a local bounding box (keeps bounds invariant). */
export function localFlipMatrix(b: Box, flipX?: boolean, flipY?: boolean): Mat {
  if (!flipX && !flipY) return IDENTITY;
  const sx = flipX ? -1 : 1;
  const sy = flipY ? -1 : 1;
  const tx = flipX ? 2 * b.x + b.w : 0;
  const ty = flipY ? 2 * b.y + b.h : 0;
  return [sx, 0, 0, sy, tx, ty];
}

/** Standard + manifest ports of a node in world mm (canonical `north`/`east`/`south`/`west`). */
export function nodePorts(doc: FigSmithDocV1, id: Id, pm?: ParentMap): { name: Id; point: Point }[] {
  const n = ownGet(doc.nodes, id);
  if (!n || !hasPose(n)) return [];
  const b = localBox(doc, n);
  const m = mul(worldMatrix(doc, id, pm), localFlipMatrix(b, n.flipX, n.flipY));
  if (n.type === "icon") {
    const c = ownGet(doc.attribution, n.iconId);
    const vb = c?.viewBox ?? [128, 128];
    const k = n.widthMm / vb[0];
    const ports = c?.ports?.length ? c.ports : [
      { name: "north", x: vb[0] / 2, y: 0 }, { name: "east", x: vb[0], y: vb[1] / 2 },
      { name: "south", x: vb[0] / 2, y: vb[1] }, { name: "west", x: 0, y: vb[1] / 2 },
    ];
    return ports.map((p) => ({ name: p.name, point: apply(m, [p.x * k, p.y * k]) }));
  }
  if (n.type === "parametric_protein") {
    const standard: { name: Id; point: Point }[] = [
      { name: "north", point: apply(m, [b.x + b.w / 2, b.y]) },
      { name: "east", point: apply(m, [b.x + b.w, b.y + b.h / 2]) },
      { name: "south", point: apply(m, [b.x + b.w / 2, b.y + b.h]) },
      { name: "west", point: apply(m, [b.x, b.y + b.h / 2]) },
    ];
    const cachedPorts = getProteinProjectionCache(n)?.ports;
    if (cachedPorts && cachedPorts.length > 0) {
      for (const p of cachedPorts) {
        standard.push({ name: p.id, point: apply(m, [p.xMm, p.yMm]) });
      }
    } else if (n.pinnedResidues && n.pinnedResidues.length > 0) {
      const cx = b.x + b.w * 0.5;
      const cy = b.y + b.h * 0.5;
      const rx = b.w * 0.34;
      const ry = b.h * 0.34;
      n.pinnedResidues.forEach((resId, i) => {
        const angle = (i / Math.max(1, n.pinnedResidues!.length)) * Math.PI * 2 - Math.PI / 4;
        standard.push({
          name: resId,
          point: apply(m, [cx + Math.cos(angle) * rx, cy + Math.sin(angle) * ry]),
        });
      });
    }
    return standard;
  }
  return [
    { name: "north", point: apply(m, [b.x + b.w / 2, b.y]) },
    { name: "east", point: apply(m, [b.x + b.w, b.y + b.h / 2]) },
    { name: "south", point: apply(m, [b.x + b.w / 2, b.y + b.h]) },
    { name: "west", point: apply(m, [b.x, b.y + b.h / 2]) },
  ];
}
export function portPoint(doc: FigSmithDocV1, id: Id, port: Id, pm?: ParentMap): Point | null {
  const ports = nodePorts(doc, id, pm);
  const exact = ports.find((p) => p.name === port);
  if (exact) return exact.point;
  const alt = ownGet(PORT_ALIAS, port);
  return alt ? ports.find((p) => p.name === alt)?.point ?? null : null;
}

export function connectorEnds(doc: FigSmithDocV1, c: ConnectorNode, pm?: ParentMap): [Point, Point] | null {
  const a = portPoint(doc, c.from.nodeId, c.from.port, pm);
  const b = portPoint(doc, c.to.nodeId, c.to.port, pm);
  return a && b ? [a, b] : null;
}

// ---- Obstacle-Aware & Curved Connector Routing (shared by worldBounds, hitTest & displayList) ----

const CONN_OUTWARD: Record<string, Point> = {
  N: [0, -1], north: [0, -1],
  S: [0, 1], south: [0, 1],
  E: [1, 0], east: [1, 0],
  W: [-1, 0], west: [-1, 0],
};

const CONN_TEXT_STANDOFF_MM = 0.8;

function connPolyline(pts: readonly Point[]): Cmd[] {
  return pts.map((p, i) => [i ? "L" : "M", p[0], p[1]] as Cmd);
}

function connToward(p: Point, q: Point, d: number): Point {
  const dx = q[0] - p[0];
  const dy = q[1] - p[1];
  const len = Math.hypot(dx, dy) || 1;
  return [p[0] + (dx / len) * d, p[1] + (dy / len) * d];
}

function segmentHitsBox(p0: Point, p1: Point, b: Box): boolean {
  const minX = Math.min(p0[0], p1[0]);
  const maxX = Math.max(p0[0], p1[0]);
  const minY = Math.min(p0[1], p1[1]);
  const maxY = Math.max(p0[1], p1[1]);
  if (maxX < b.x || minX > b.x + b.w || maxY < b.y || minY > b.y + b.h) return false;
  const dx = p1[0] - p0[0];
  const dy = p1[1] - p0[1];
  let t0 = 0;
  let t1 = 1;
  const clip = (p: number, q: number): boolean => {
    if (Math.abs(p) <= 1e-9) return q >= 0;
    const r = q / p;
    if (p < 0) {
      if (r > t1) return false;
      if (r > t0) t0 = r;
    } else {
      if (r < t0) return false;
      if (r < t1) t1 = r;
    }
    return true;
  };
  return (
    clip(-dx, p0[0] - b.x) &&
    clip(dx, b.x + b.w - p0[0]) &&
    clip(-dy, p0[1] - b.y) &&
    clip(dy, b.y + b.h - p0[1]) &&
    t0 <= t1
  );
}

function simplifyOrthoPolyline(pts: Point[]): Point[] {
  const dedup: Point[] = [];
  for (const p of pts) {
    const prev = dedup[dedup.length - 1];
    if (!prev || Math.hypot(p[0] - prev[0], p[1] - prev[1]) > 1e-4) {
      dedup.push(p);
    }
  }
  if (dedup.length <= 2) return dedup;
  const out: Point[] = [dedup[0]];
  for (let i = 1; i < dedup.length - 1; i++) {
    const a = out[out.length - 1];
    const b = dedup[i];
    const c = dedup[i + 1];
    const collinearX = Math.abs(a[0] - b[0]) < 1e-4 && Math.abs(b[0] - c[0]) < 1e-4;
    const collinearY = Math.abs(a[1] - b[1]) < 1e-4 && Math.abs(b[1] - c[1]) < 1e-4;
    if (!collinearX && !collinearY) out.push(b);
  }
  out.push(dedup[dedup.length - 1]);
  return out;
}

/**
 * Obstacle-aware AutoOrthogonal / AutoOrganic connector router matching Rust `figsmith-geom`.
 */
export function routeConnectorAuto(
  doc: FigSmithDocV1,
  c: ConnectorNode,
  a: Point,
  b: Point,
  pm: ParentMap = parentMap(doc),
): { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point } {
  const pad = 2.5;
  const excluded = new Set<Id>([c.from.nodeId, c.to.nodeId]);
  for (const startId of [c.from.nodeId, c.to.nodeId]) {
    let cur = pm.get(startId)?.parent ?? null;
    while (cur) {
      excluded.add(cur);
      cur = pm.get(cur)?.parent ?? null;
    }
  }
  const obstacles: Box[] = [];
  for (const n of Object.values(doc.nodes)) {
    if (!n.visible || !hasPose(n) || excluded.has(n.id)) continue;
    if (n.type === "group" && n.panel) continue;
    const wb = worldBounds(doc, n.id, pm);
    if (!wb || wb.w <= 0 || wb.h <= 0) continue;
    obstacles.push({ x: wb.x - pad, y: wb.y - pad, w: wb.w + 2 * pad, h: wb.h + 2 * pad });
  }

  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const chord = Math.hypot(dx, dy) || 1;
  const stub = Math.min(6, Math.max(2.5, chord * 0.14));
  const dirA = ownGet(CONN_OUTWARD, c.from.port);
  const dirB = ownGet(CONN_OUTWARD, c.to.port);
  const sA: Point = dirA ? [a[0] + dirA[0] * stub, a[1] + dirA[1] * stub] : a;
  const sB: Point = dirB ? [b[0] + dirB[0] * stub, b[1] + dirB[1] * stub] : b;

  const mx = (sA[0] + sB[0]) * 0.5;
  const my = (sA[1] + sB[1]) * 0.5;

  const candidates: Point[][] = [
    simplifyOrthoPolyline([a, sA, [mx, sA[1]], [mx, sB[1]], sB, b]),
    simplifyOrthoPolyline([a, sA, [sA[0], my], [sB[0], my], sB, b]),
    simplifyOrthoPolyline([a, [b[0], a[1]], b]),
    simplifyOrthoPolyline([a, [a[0], b[1]], b]),
  ];

  const corrX0 = Math.min(a[0], b[0]) - pad * 2;
  const corrX1 = Math.max(a[0], b[0]) + pad * 2;
  const corrY0 = Math.min(a[1], b[1]) - pad * 2;
  const corrY1 = Math.max(a[1], b[1]) + pad * 2;
  for (const obs of obstacles) {
    if (obs.x + obs.w < corrX0 || obs.x > corrX1 || obs.y + obs.h < corrY0 || obs.y > corrY1) continue;
    const topY = obs.y - 1.0;
    const botY = obs.y + obs.h + 1.0;
    const leftX = obs.x - 1.0;
    const rightX = obs.x + obs.w + 1.0;
    candidates.push(
      simplifyOrthoPolyline([a, sA, [sA[0], topY], [sB[0], topY], sB, b]),
      simplifyOrthoPolyline([a, sA, [sA[0], botY], [sB[0], botY], sB, b]),
      simplifyOrthoPolyline([a, sA, [leftX, sA[1]], [leftX, sB[1]], sB, b]),
      simplifyOrthoPolyline([a, sA, [rightX, sA[1]], [rightX, sB[1]], sB, b]),
    );
  }

  const scorePoly = (pts: Point[]): number => {
    let collisions = 0;
    let totalLen = 0;
    for (let i = 0; i < pts.length - 1; i++) {
      totalLen += Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
      for (const obs of obstacles) {
        if (segmentHitsBox(pts[i], pts[i + 1], obs)) collisions++;
      }
    }
    const turns = Math.max(0, pts.length - 2);
    return collisions * 10000 + turns * 6 + totalLen;
  };

  let bestPts = candidates[0];
  let bestScore = scorePoly(bestPts);
  for (let i = 1; i < candidates.length; i++) {
    const sc = scorePoly(candidates[i]);
    if (sc < bestScore) {
      bestScore = sc;
      bestPts = candidates[i];
    }
  }

  if (c.route === "auto_orthogonal") {
    const p0 = bestPts[1] ?? b;
    const pN = bestPts[bestPts.length - 2] ?? a;
    return { a, b, path: connPolyline(bestPts), tangentFrom: p0, tangentTo: pN };
  }

  const directClear = !obstacles.some((obs) => segmentHitsBox(a, b, obs));
  if (directClear) {
    const d = chord / 3;
    const c1: Point = dirA ? [a[0] + dirA[0] * d, a[1] + dirA[1] * d] : [a[0] + dx * 0.33, a[1] + dy * 0.33];
    const c2: Point = dirB ? [b[0] + dirB[0] * d, b[1] + dirB[1] * d] : [b[0] - dx * 0.33, b[1] - dy * 0.33];
    return {
      a,
      b,
      path: [["M", a[0], a[1]], ["C", c1[0], c1[1], c2[0], c2[1], b[0], b[1]]],
      tangentFrom: c1,
      tangentTo: c2,
    };
  }

  const cmds: Cmd[] = [["M", bestPts[0][0], bestPts[0][1]]];
  let firstCtrl: Point = bestPts[1] ?? b;
  let lastCtrl: Point = bestPts[bestPts.length - 2] ?? a;
  for (let i = 0; i < bestPts.length - 1; i++) {
    const p0 = bestPts[Math.max(0, i - 1)];
    const p1 = bestPts[i];
    const p2 = bestPts[i + 1];
    const p3 = bestPts[Math.min(bestPts.length - 1, i + 2)];
    const c1: Point = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2: Point = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    if (i === 0) firstCtrl = c1;
    if (i === bestPts.length - 2) lastCtrl = c2;
    cmds.push(["C", c1[0], c1[1], c2[0], c2[1], p2[0], p2[1]]);
  }
  return { a, b, path: cmds, tangentFrom: firstCtrl, tangentTo: lastCtrl };
}

export function routeConnectorBetween(
  doc: FigSmithDocV1,
  c: ConnectorNode,
  a: Point,
  b: Point,
  pm: ParentMap = parentMap(doc),
): { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point } {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const chord = Math.hypot(dx, dy) || 1;
  const unitNormal: Point = [-dy / chord, dx / chord];

  const quadToCubic = (bendMm: number) => {
    const qx = (a[0] + b[0]) * 0.5 + 2 * bendMm * unitNormal[0];
    const qy = (a[1] + b[1]) * 0.5 + 2 * bendMm * unitNormal[1];
    const c1: Point = [a[0] + (2 / 3) * (qx - a[0]), a[1] + (2 / 3) * (qy - a[1])];
    const c2: Point = [b[0] + (2 / 3) * (qx - b[0]), b[1] + (2 / 3) * (qy - b[1])];
    return {
      a,
      b,
      path: [["M", a[0], a[1]], ["C", c1[0], c1[1], c2[0], c2[1], b[0], b[1]]] as Cmd[],
      tangentFrom: c1,
      tangentTo: c2,
    };
  };

  if (c.route === "straight") {
    if (c.bendMm && Math.abs(c.bendMm) > 1e-4) return quadToCubic(c.bendMm);
    return { a, b, path: connPolyline([a, b]), tangentFrom: b, tangentTo: a };
  }
  if (c.route === "orthogonal") {
    if (Math.abs(a[0] - b[0]) < 1e-4 || Math.abs(a[1] - b[1]) < 1e-4) {
      return { a, b, path: connPolyline([a, b]), tangentFrom: b, tangentTo: a };
    }
    const mx = (a[0] + b[0]) / 2;
    return { a, b, path: connPolyline([a, [mx, a[1]], [mx, b[1]], b]), tangentFrom: [mx, a[1]], tangentTo: [mx, b[1]] };
  }
  if (c.route === "auto_orthogonal" || c.route === "auto_organic") {
    return routeConnectorAuto(doc, c, a, b, pm);
  }
  if (c.bendMm !== undefined) {
    if (Math.abs(c.bendMm) <= 1e-4) return { a, b, path: connPolyline([a, b]), tangentFrom: b, tangentTo: a };
    return quadToCubic(c.bendMm);
  }
  const dirA = ownGet(CONN_OUTWARD, c.from.port);
  const dirB = ownGet(CONN_OUTWARD, c.to.port);
  if (dirA && dirB && Math.abs(dirA[0] * dirB[0] + dirA[1] * dirB[1]) < 0.25) {
    const d = chord / 3;
    const c1: Point = [a[0] + dirA[0] * d, a[1] + dirA[1] * d];
    const c2: Point = [b[0] + dirB[0] * d, b[1] + dirB[1] * d];
    return { a, b, path: [["M", a[0], a[1]], ["C", c1[0], c1[1], c2[0], c2[1], b[0], b[1]]], tangentFrom: c1, tangentTo: c2 };
  }
  const midX = (a[0] + b[0]) * 0.5;
  const midY = (a[1] + b[1]) * 0.5;
  const cx = doc.artboard.widthMm * 0.5;
  const cy = doc.artboard.heightMm * 0.5;
  const awayDot = (midX - cx) * unitNormal[0] + (midY - cy) * unitNormal[1];
  const sign = awayDot >= 0 ? 1 : -1;
  const autoBend = sign * Math.min(chord * 0.12, 10);
  return quadToCubic(autoBend);
}

export function connectorPath(
  doc: FigSmithDocV1,
  c: ConnectorNode,
  pm: ParentMap = parentMap(doc),
): { a: Point; b: Point; path: Cmd[]; tangentFrom: Point; tangentTo: Point } | null {
  const ends = connectorEnds(doc, c, pm);
  if (!ends) return null;
  const raw = routeConnectorBetween(doc, c, ends[0], ends[1], pm);
  const a = ownGet(doc.nodes, c.from.nodeId)?.type === "text" ? connToward(raw.a, raw.tangentFrom, CONN_TEXT_STANDOFF_MM) : raw.a;
  const b = ownGet(doc.nodes, c.to.nodeId)?.type === "text" ? connToward(raw.b, raw.tangentTo, CONN_TEXT_STANDOFF_MM) : raw.b;
  return a === raw.a && b === raw.b ? raw : routeConnectorBetween(doc, c, a, b, pm);
}

/** World AABB of any node. */
export function worldBounds(doc: FigSmithDocV1, id: Id, pm: ParentMap = parentMap(doc)): Box | null {
  const n = ownGet(doc.nodes, id);
  if (!n) return null;
  if (n.type === "connector") {
    if (n.route === "auto_orthogonal" || n.route === "auto_organic") {
      const geo = connectorPath(doc, n, pm);
      if (geo) {
        const sample = sampleCmdsArcLength(geo.path, 12);
        if (sample.pts.length > 0) return boundsOf(sample.pts);
      }
    }
    const e = connectorEnds(doc, n, pm);
    return e ? boundsOf(e) : null;
  }
  if (n.type === "scale_bar") {
    const pb = worldBounds(doc, n.panelId, pm);
    return pb ? { x: pb.x, y: pb.y + pb.h - 6, w: Math.min(20, pb.w), h: 6 } : null;
  }
  if (n.type === "text" && n.pathId) {
    const pathNode = ownGet(doc.nodes, n.pathId);
    if (pathNode && (pathNode.type === "vector_path" || pathNode.type === "shape")) {
      const plb = localBox(doc, pathNode);
      const pmMat = mul(worldMatrix(doc, pathNode.id, pm), localFlipMatrix(plb, pathNode.flipX, pathNode.flipY));
      const worldCmds = transformCmds(pmMat, shapeOrPathLocalCmds(pathNode));
      const sample = sampleCmdsArcLength(worldCmds, 16);
      const pb = boundsOf(sample.pts);
      const em = n.fontPt * (25.4 / 72) * Math.max(0.01, minScale(worldMatrix(doc, id, pm)));
      return { x: pb.x - em, y: pb.y - em, w: pb.w + 2 * em, h: pb.h + 2 * em };
    }
  }
  if (n.type === "group") {
    if (n.panel) {
      return transformBox(worldMatrix(doc, id, pm), n.panel.frame);
    }
    if (n.clipChildId) {
      const clipBox = worldBounds(doc, n.clipChildId, pm);
      if (clipBox) return clipBox;
    }
    if (n.repeat) {
      const base = groupBaseLocalBox(doc, n);
      const mats = repeatInstanceWorldMatrices(doc, n, pm);
      let acc: Box | null = null;
      for (const im of mats) {
        const b = transformBox(im, base);
        acc = acc ? union(acc, b) : b;
      }
      return acc ?? transformBox(worldMatrix(doc, id, pm), base);
    }
    let acc: Box | null = null;
    const sym = n.symbolRef ? ownGet(doc.symbols, n.symbolRef) : undefined;
    if (sym) {
      acc = transformBox(worldMatrix(doc, id, pm), { x: 0, y: 0, w: sym.widthMm, h: sym.heightMm });
    }
    for (const c of n.children) {
      const cb = worldBounds(doc, c, pm);
      if (cb) acc = acc ? union(acc, cb) : cb;
    }
    return acc ?? transformBox(worldMatrix(doc, id, pm), groupBaseLocalBox(doc, n));
  }
  return transformBox(worldMatrix(doc, id, pm), localBox(doc, n));
}
