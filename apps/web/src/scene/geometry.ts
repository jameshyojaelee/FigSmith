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

/** Weight-compensated sub/superscript metrics (exact mirror of Rust `bio_typeset.rs`). */
export const SUB_SUP_SCALE = 0.74;
export const SUB_BASELINE_SHIFT_EM = 0.18;
export const SUPER_BASELINE_SHIFT_EM = -0.31;
export const SUB_SUP_LETTER_SPACING_EM = 0.015;

/** Lines of a text node (explicit LF breaks), each a list of runs. */
export type TextLineRun = { text: string; bold: boolean; italic: boolean; baseline: "normal" | "sub" | "super"; ink: string };

// ---- Deterministic Scientific Nomenclature Lexer (exact mirror of Wave B Rust `BioTypesetLexer`) ----
const BIO_UNICODE_MINUS = "\u2212";
const BIO_UNICODE_TIMES = "\u00D7";
const BIO_UNICODE_THIN_SPACE = "\u2009";
const BIO_UNICODE_MICRO = "\u00B5";

type NormalizedSpeciesMode =
  | "auto"
  | "human_hgnc"
  | "mouse_mgi"
  | "bacterial"
  | "zebrafish_zfin"
  | "drosophila_flybase"
  | "wormbase_celegans"
  | "yeast_sgd";

const BIO_LATIN_PHRASES: readonly string[][] = [
  "Escherichia coli",
  "E. coli",
  "Mus musculus",
  "M. musculus",
  "Homo sapiens",
  "H. sapiens",
  "Drosophila melanogaster",
  "D. melanogaster",
  "Saccharomyces cerevisiae",
  "S. cerevisiae",
  "Caenorhabditis elegans",
  "C. elegans",
  "Danio rerio",
  "D. rerio",
  "Arabidopsis thaliana",
  "A. thaliana",
  "Rattus norvegicus",
  "R. norvegicus",
  "Bacillus subtilis",
  "B. subtilis",
  "Staphylococcus aureus",
  "S. aureus",
  "Pseudomonas aeruginosa",
  "P. aeruginosa",
  "Mycobacterium tuberculosis",
  "M. tuberculosis",
  "Xenopus laevis",
  "X. laevis",
  "Plasmodium falciparum",
  "P. falciparum",
  "Candida albicans",
  "C. albicans",
  "Salmonella enterica",
  "S. enterica",
  "in vivo",
  "in vitro",
  "ex vivo",
  "in situ",
  "in silico",
  "in utero",
  "de novo",
  "ad libitum",
  "a priori",
  "a posteriori",
  "sensu stricto",
  "sensu lato",
]
  .map((p) => p.split(" "))
  .sort((a, b) => b.length - a.length);

const BIO_SI_UNITS = new Set([
  "km", "m", "cm", "mm", "µm", "\u03BCm", "um", "nm", "pm", "Å",
  "kg", "g", "mg", "µg", "\u03BCg", "ug", "ng", "pg", "fg", "Da", "kDa", "MDa",
  "M", "mM", "µM", "\u03BCM", "uM", "nM", "pM", "fM", "mol", "mmol", "µmol", "\u03BCmol", "umol", "nmol", "pmol",
  "L", "mL", "ml", "µL", "\u03BCL", "uL", "ul", "µl", "nL", "pL", "fL",
  "s", "ms", "µs", "\u03BCs", "us", "ns", "ps", "min", "h", "hr", "d",
  "kcal", "cal", "J", "kJ", "eV", "keV", "MeV", "K", "°C", "Pa", "kPa", "MPa", "GPa", "bar", "mbar", "mmHg",
  "Hz", "kHz", "MHz", "GHz", "V", "mV", "µV", "\u03BCV", "uV", "A", "mA", "µA", "\u03BCA", "uA", "nA", "pA",
  "W", "mW", "µW", "\u03BCW", "uW", "Ω", "kΩ", "MΩ",
  "bp", "kb", "Mb", "Gb", "nt", "aa", "rpm", "cfu", "CFU", "PFU", "OD", "AU", "RFU", "MFI", "Gy", "Sv",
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
  CaCl2: [["CaCl", "normal"], ["2", "sub"]],
  MgCl2: [["MgCl", "normal"], ["2", "sub"]],
  H2SO4: [["H", "normal"], ["2", "sub"], ["SO", "normal"], ["4", "sub"]],
  H3PO4: [["H", "normal"], ["3", "sub"], ["PO", "normal"], ["4", "sub"]],
  HNO3: [["HNO", "normal"], ["3", "sub"]],
  Na2HPO4: [["Na", "normal"], ["2", "sub"], ["HPO", "normal"], ["4", "sub"]],
  KH2PO4: [["KH", "normal"], ["2", "sub"], ["PO", "normal"], ["4", "sub"]],
  K2HPO4: [["K", "normal"], ["2", "sub"], ["HPO", "normal"], ["4", "sub"]],
  NaHCO3: [["NaHCO", "normal"], ["3", "sub"]],
  Na2CO3: [["Na", "normal"], ["2", "sub"], ["CO", "normal"], ["3", "sub"]],
  NH4Cl: [["NH", "normal"], ["4", "sub"], ["Cl", "normal"]],
  CH3COOH: [["CH", "normal"], ["3", "sub"], ["COOH", "normal"]],
  C6H12O6: [["C", "normal"], ["6", "sub"], ["H", "normal"], ["12", "sub"], ["O", "normal"], ["6", "sub"]],
  "O2•-": [["O", "normal"], ["2", "sub"], [`•${BIO_UNICODE_MINUS}`, "super"]],
  "O2•\u2212": [["O", "normal"], ["2", "sub"], [`•${BIO_UNICODE_MINUS}`, "super"]],
  "O2.-": [["O", "normal"], ["2", "sub"], [`•${BIO_UNICODE_MINUS}`, "super"]],
  "O2^•-": [["O", "normal"], ["2", "sub"], [`•${BIO_UNICODE_MINUS}`, "super"]],
  "NAD+": [["NAD", "normal"], ["+", "super"]], "NAD^+": [["NAD", "normal"], ["+", "super"]],
  "NADP+": [["NADP", "normal"], ["+", "super"]], "NADP^+": [["NADP", "normal"], ["+", "super"]],
  FADH2: [["FADH", "normal"], ["2", "sub"]],
};

const BIO_ISOTOPES: readonly [string, string][] = [
  ["13", "C"], ["14", "C"], ["15", "N"], ["18", "O"], ["18", "F"],
  ["2", "H"], ["3", "H"], ["32", "P"], ["33", "P"], ["35", "S"],
  ["45", "Ca"], ["51", "Cr"], ["125", "I"], ["131", "I"],
];

const BIO_GENE_CUES = new Set([
  "gene", "genes", "mrna", "transcript", "transcripts", "expression", "transcription",
  "allele", "alleles", "locus", "loci", "knockout", "ko", "knockdown", "kd", "knock-in", "knockin",
  "mutation", "mutations", "mutant", "deletion", "amplification", "silencing", "promoter", "enhancer",
  "exon", "intron", "sirna", "shrna", "sgrna", "crispr", "crispri", "crispra", "genotype", "cdna",
  "rna", "rna-seq", "scrna-seq", "qpcr", "rt-qpcr",
]);

const BIO_PROTEIN_CUES = new Set([
  "protein", "proteins", "peptide", "peptides", "antibody", "antibodies", "western", "blot",
  "immunoblot", "kinase", "phosphatase", "enzyme", "receptor", "ligand", "cytokine", "complex",
  "dimer", "tetramer", "monomer", "subunit", "phosphorylation", "phosphorylated", "phospho",
  "ubiquitination", "acetylation", "cleavage", "cleaved", "domain", "residue", "binding", "inhibitor",
  "agonist", "antagonist", "immunostaining", "immunofluorescence", "staining", "stain",
  "chip", "chip-seq", "elisa", "ihc", "if", "facs", "purified", "recombinant", "total",
]);

const BIO_KNOWN_HUMAN_GENES = new Set([
  "TP53", "BRCA1", "BRCA2", "SOX9", "SOX2", "CDKN2A", "CDKN1A", "EGFR", "KRAS", "NRAS", "HRAS",
  "BRAF", "MYC", "MYCN", "PTEN", "PIK3CA", "RB1", "APC", "VEGFA", "HIF1A", "STAT3", "FOXP3",
  "GATA3", "ACTB", "GAPDH", "MKI67", "CASP3", "BCL2", "BAX", "MDM2", "ATM", "ATR", "CHEK2",
  "ERBB2", "HER2", "ALK", "MET", "RET", "ROS1", "IDH1", "IDH2", "TERT", "ESR1", "CD274",
  "PDCD1", "CTLA4", "LAG3", "TIGIT", "CTNNB1", "SMAD4", "NOTCH1", "JAK2", "AKT1", "MAPK1",
  "MAPK3", "NFKB1", "RELA", "IFNG", "IL6", "IL2", "IL1B", "CCL2", "CXCL10", "LGR5", "POU5F1",
  "NANOG", "KLF4", "TET2", "DNMT3A", "ASXL1", "NPM1", "FLT3", "RUNX1", "PALB2", "VHL",
  "CDK4", "CDK6", "FGFR1", "FGFR2", "FGFR3", "ARID1A", "NF1", "NF2", "MTOR", "AR",
]);

const BIO_KNOWN_MOUSE_GENES = new Set([
  "Trp53", "Kras", "Nras", "Hras", "Brca1", "Brca2", "Sox9", "Sox2", "Cdkn2a", "Cdkn1a", "Pten",
  "Apc", "Myc", "Braf", "Egfr", "Erbb2", "Rosa26", "Vegfa", "Hif1a", "Stat3", "Foxp3", "Gata3",
  "Actb", "Gapdh", "Mki67", "Casp3", "Bcl2", "Bax", "Mdm2", "Ctnnb1", "Smad4", "Lgr5", "Olfm4",
  "Il6", "Tnf", "Ifng", "Notch1", "Jak2", "Mtor", "Akt1", "Pou5f1", "Nanog", "Klf4", "Tet2",
  "Dnmt3a", "Rb1", "Pik3ca", "Cd274", "Pdcd1", "Ctla4", "Cre", "Myh9", "Atm", "Vhl", "Idh1",
  "Oct4", "Pax6",
]);

const BIO_KNOWN_BACTERIAL_GENES = new Set([
  "recA", "recB", "recC", "recD", "lacZ", "lacI", "lacY", "lacA", "dnaA", "dnaB", "dnaE",
  "dnaG", "dnaJ", "dnaK", "gyrA", "gyrB", "rpoA", "rpoB", "rpoC", "rpoD", "rpoH", "rpoS",
  "ampR", "kanR", "tetR", "tetA", "araB", "araC", "trpA", "trpE", "galK", "hisD", "hisG",
  "ompA", "ompC", "ompF", "ompR", "ftsA", "ftsI", "ftsZ", "uvrA", "uvrB", "uvrC", "lexA",
  "cheY", "fliC", "groEL", "groES", "secY", "malE", "phoA", "mutS", "polA", "ligA", "tolC",
  "acrA", "acrB", "cas9",
]);

const BIO_NON_BACTERIAL_CAMEL = new Set([
  "adjP", "logP", "rawP", "figA", "figB", "figC", "figD", "colA", "colB", "rowA", "rowB",
  "preB", "proB", "subA", "subB", "setA", "setB", "armA", "armB", "boxA", "boxB", "dayA",
  "grpA", "tagA", "runA", "expA",
]);

const BIO_KNOWN_ZEBRAFISH_GENES = new Set([
  "tp53", "sox9a", "sox9b", "gata1a", "gata1b", "shha", "shhb", "kdrl", "fli1a", "myod1",
  "pax2a", "tbxta", "ntl", "fgf8a", "bmp2b", "bmp4", "vegfaa", "notch1a", "rag1", "rag2",
  "myl7", "cmlc2", "runx1", "cmyb", "ptena", "ptenb", "kras", "braf", "myca", "her4",
]);

const BIO_KNOWN_DROSOPHILA_GENES = new Set([
  "dpp", "wg", "ey", "en", "hh", "ubx", "Ubx", "abd-A", "Abd-B", "Notch", "Delta", "Toll",
  "white", "eyeless", "wingless", "decapentaplegic", "hedgehog", "engrailed", "armadillo",
  "smoothened", "patched", "cactus", "dorsal", "twist", "snail", "eve", "ftz", "kr", "hb",
  "bcd", "nos", "osk", "hid", "rpr", "grim", "diap1", "yki", "wts", "hpo", "sav", "bantam",
  "elav", "repo", "pros", "ase", "dpn",
]);

const BIO_KNOWN_WORMBASE_PREFIXES = new Set([
  "unc", "daf", "let", "lin", "ced", "egl", "glp", "pie", "par", "skn", "pha", "hlh", "mec",
  "eat", "age", "rol", "dpy", "lon", "sma", "bli", "sqt", "mig", "vab", "mab", "him", "fog",
  "fem", "tra", "her", "xol", "sdc", "mex", "oma", "gld", "fbf", "nos", "pgl", "ama", "nhr",
  "elt", "end", "med", "tbx", "ceh", "snb", "snt", "rab", "cat", "tph", "ser", "dop", "dat",
  "acr", "lev", "gar", "avr", "glr", "nmr", "osm", "che", "odr", "tax", "dyf", "ins", "akt",
  "sgk", "pdk", "mpk", "mek", "sek", "pmk", "jnk", "tir", "tol", "dbl",
]);

const BIO_KNOWN_YEAST_GENES = new Set([
  "RAD51", "RAD52", "URA3", "LEU2", "HIS3", "TRP1", "CDC28", "GAL1", "GAL4", "ACT1", "TUB1",
  "SNF2", "HOG1", "TOR1", "TOR2", "GCN4", "YFG1", "ADE2", "LYS2", "MET15", "CAN1", "CYC1",
]);

const BIO_MIXED_NON_GENE_ACRONYMS = new Set([
  "DEGs", "PBMCs", "ChIP", "tSNE", "EGFP", "mCherry", "Cas9", "Cas12a", "Cas13", "sgRNA",
  "shRNA", "siRNA", "mRNA", "miRNA", "lncRNA", "rRNA", "tRNA", "cDNA", "gDNA", "ssDNA",
  "dsDNA", "IgG", "IgM", "IgA", "IgE", "cGAS", "mTOR", "mTORC1", "mTORC2",
]);

const BIO_NON_GENE_ACRONYMS = new Set([
  "PDAC", "GBM", "AML", "ALL", "CLL", "CML", "HCC", "NSCLC", "SCLC", "CRC", "TNBC", "FFPE",
  "DEG", "DEGS", "ICU", "OS", "PFS", "DFS", "ORR", "DCR", "CR", "PR", "SD", "PD", "BMI", "ECG",
  "DNA", "RNA", "PCR", "QPCR", "RTQPCR", "PBS", "TBS", "BSA", "GFP", "RFP", "YFP", "CFP", "BFP",
  "EGFP", "MCHERRY", "DAPI", "ATP", "ADP", "AMP", "GTP", "GDP", "NAD", "NADH", "FAD", "DMSO",
  "EDTA", "SDS", "PAGE", "ELISA", "FACS", "MACS", "CYTOF", "IHC", "SEM", "TEM", "AFM", "MRI",
  "PET", "SPECT", "CT", "FDA", "NIH", "NSF", "CDC", "WHO", "USA", "WT", "KO", "KD", "KI", "KM",
  "OE", "CTRL", "PFA", "FBS", "DMEM", "RPMI", "HEPES", "TRIS", "HCL", "NACL", "LNP", "AAV", "HIV",
  "CRISPR", "CAS9", "CAS12A", "CAS13", "HDR", "NHEJ", "QC", "FC", "LFC", "GWAS", "QTL", "EQTL",
  "PQTL", "SNP", "SNPS", "CNV", "CNVS", "UMI", "UMIS", "TPM", "FPKM", "RPKM", "CPM", "PBMC",
  "PBMCS", "HEK", "HEK293", "HEK293T", "CHO", "IPSC", "IPSCS", "ESC", "ESCS", "MSC", "HSC",
  "NPC", "CAR", "TCR", "BCR", "MHC", "HLA", "IGG", "IGM", "IGA", "IGE", "NK", "DC", "TME", "ECM",
  "ROS", "UPR", "EMT", "MET", "ANOVA", "FDR", "AUC", "ROC", "PCA", "UMAP", "TSNE", "GO", "KEGG",
  "GSEA", "ATAC", "SCATAC", "SCRNA", "SNRNA", "CHIP", "WGS", "WES", "WGBS", "RRBS", "MRNA",
  "MIRNA", "LNCRNA", "TRNA", "RRNA", "CDNA", "GDNA", "SSDNA", "DSDNA", "SIRNA", "SHRNA", "SGRNA",
  "GRNA", "RNAI", "ORF", "UTR", "TSS", "TES", "TAD", "LAD", "FIG", "FIGS", "PANEL", "TABLE",
  "SUPP", "DATA", "IL", "IFN", "TNF", "TGF", "VEGF", "PDGF", "EGF", "FGF", "NGF", "BDNF", "NF",
  "MAPK", "ERK", "AKT", "PI3K", "JAK", "STAT", "WNT", "SHH", "BMP", "TLR", "NLR", "RIG", "STING",
  "CGAS", "AMPK", "MTOR", "MTORC1", "MTORC2", "PINK1", "PARP", "HDAC", "DNMT", "TET", "PRC2",
  "SWI", "SNF",
]);

const BIO_RESTRICTION_ENZYMES = new Set([
  "EcoRI", "EcoRV", "BamHI", "HindIII", "XhoI", "NotI", "SalI", "PstI",
  "SmaI", "KpnI", "SacI", "XbaI", "SpeI", "NdeI", "NcoI", "BglII",
]);

const BIO_COMPARATORS = new Set(["=", "<", ">", "<=", ">=", "≤", "≥", "≈", "~", "≠"]);
const BIO_POTENCY_QUANTILES = new Set(["10", "20", "25", "50", "75", "80", "90", "95", "99"]);
const BIO_SURFACE_MARKER_STEMS = new Set([
  "HER2", "ER", "PR", "PD-L1", "PDL1", "Ki67", "Foxp3", "FOXP3", "EpCAM", "MHC", "HLA",
  "NK1.1", "Ly6G", "Ly6C", "F4/80", "Gr1", "c-Kit", "Sca1",
]);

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

function bioLooksLikeNumberOrRange(s: string): boolean {
  if (bioLooksLikeNumber(s)) return true;
  return /^[+\-\u2212]?\d+(?:\.\d+)?[-\u2013]\d+(?:\.\d+)?$/.test(s);
}

function bioFormatNumericRange(s: string): string | null {
  const m = /^([+\-\u2212]?\d+(?:\.\d+)?)[-\u2013](\d+(?:\.\d+)?)$/.exec(s);
  if (!m) return null;
  const lhs = m[1].startsWith("-") ? BIO_UNICODE_MINUS + m[1].slice(1) : m[1];
  return `${lhs}\u2013${m[2]}`;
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

function bioIsAlwaysUprightProtein(s: string): boolean {
  return (
    s.startsWith("IL-") ||
    s.startsWith("IFN-") ||
    s.startsWith("TNF-") ||
    s.startsWith("TGF-") ||
    ["p53", "p21", "p16", "p27", "p38", "p65", "pRB"].includes(s)
  );
}

function bioIsNonGeneAcronym(s: string): boolean {
  if (BIO_MIXED_NON_GENE_ACRONYMS.has(s)) return true;
  if (s === "cas9") return false;
  return BIO_NON_GENE_ACRONYMS.has(s);
}

function bioIsProteinVariant(core: string): boolean {
  if (core.startsWith("p.") && core.length >= 4) return true;
  if (/^[ACDEFGHIKLMNPQRSTVWY]\d+_[ACDEFGHIKLMNPQRSTVWY]?\d*(?:del|ins|dup)/.test(core)) return true;
  if (/^[ACDEFGHIKLMNPQRSTVWY]\d{1,5}(?:[ACDEFGHIKLMNPQRSTVWY*])$/.test(core)) return true;
  if (/^[ACDEFGHIKLMNPQRSTVWY]\d{1,5}(?:[ACDEFGHIKLMNPQRSTVWY]?(?:fs(?:\*\d+)?|del|ins|dup))$/.test(core)) return true;
  return false;
}

function bioIsSurfaceMarkerStem(stem: string): boolean {
  if (/^CD\d[A-Za-z0-9]{0,5}$/.test(stem)) return true;
  return BIO_SURFACE_MARKER_STEMS.has(stem);
}

function bioIsBacterialGeneStem(
  s: string,
  species: NormalizedSpeciesMode,
  ctx: "auto" | "gene" | "protein",
): boolean {
  if (BIO_KNOWN_BACTERIAL_GENES.has(s)) return true;
  if (!(species === "bacterial" || ctx === "gene")) return false;
  if (BIO_NON_BACTERIAL_CAMEL.has(s)) return false;
  return /^[a-z]{3}[A-Z]{1,2}$/.test(s);
}

function bioIsZebrafishGene(s: string): boolean {
  if (BIO_KNOWN_ZEBRAFISH_GENES.has(s)) return true;
  return /^[a-z][a-z0-9]{2,9}$/.test(s) && /\d/.test(s) && (s.match(/[a-z]/g)?.length ?? 0) >= 2;
}

function bioIsWormbaseGene(s: string): boolean {
  const m = /^([a-z]{3,4})-(\d{1,4}[a-z]?)$/.exec(s);
  if (!m) return false;
  const nonWorm = new Set([
    "cis", "pre", "pro", "sub", "non", "iso", "bis", "tri", "fig", "day", "hrs",
    "min", "sec", "log", "col", "row", "set", "run", "arm", "box", "rep", "exp",
    "pos", "neg", "top", "mid", "low", "all", "one", "two", "six", "ten", "anti",
    "post", "meta", "para", "semi", "over", "step", "part",
  ]);
  return !nonWorm.has(m[1]);
}

function bioIsYeastProtein(s: string): boolean {
  return /^[A-Z][a-z]{2}\d+p$/.test(s);
}

function bioIsYeastDeletionAllele(s: string): boolean {
  return /^[a-z]{3}\d+Δ\d*$/.test(s);
}

function bioIsYeastMutant(s: string): boolean {
  if (bioIsYeastDeletionAllele(s)) return true;
  const stem = s.split("-")[0];
  return /^[a-z]{3}\d+$/.test(stem);
}

function bioIsExtendedHgnc(s: string): boolean {
  if (bioIsAlwaysUprightProtein(s) || bioIsNonGeneAcronym(s)) return false;
  if (/^C[0-9XY]+orf\d+$/.test(s)) return true;
  if (/^MT-[A-Z0-9]{2,8}$/.test(s)) return true;
  if (/^HLA-[A-Z0-9]{1,6}(?:\*[0-9:]+)?$/.test(s)) return true;
  if (["H2A.Z", "H2A.X", "H2AFX", "H2AFZ"].includes(s)) return true;
  const hy = /^([A-Z0-9]{1,8})-([A-Z0-9]{1,8})$/.exec(s);
  if (
    hy &&
    /[A-Z]/.test(hy[1]) &&
    !["IL", "IFN", "TNF", "TGF", "PD", "COVID", "SARS", "RNA", "DNA", "RT"].includes(hy[1]) &&
    (/\d/.test(hy[1]) || /\d/.test(hy[2]))
  ) {
    return true;
  }
  return false;
}

function bioIsGenericHgnc(s: string): boolean {
  if (bioIsProteinVariant(s) || bioIsNonGeneAcronym(s) || bioIsAlwaysUprightProtein(s)) return false;
  if (!/^[A-Z][A-Z0-9]{1,9}$/.test(s)) return false;
  if (BIO_SI_UNITS.has(s) || BIO_GENE_CUES.has(s.toLowerCase()) || BIO_PROTEIN_CUES.has(s.toLowerCase())) return false;
  const letters = (s.match(/[A-Z]/g) ?? []).length;
  const digits = (s.match(/\d/g) ?? []).length;
  return letters >= 2 && (s.length >= 3 || digits >= 1);
}

function bioIsGenericMgi(s: string): boolean {
  return /^[A-Z][a-z][a-z0-9]{1,8}$/.test(s) && (/\d/.test(s) || BIO_KNOWN_MOUSE_GENES.has(s));
}

function bioIsGenotypeOnlySuffix(rest: string): boolean {
  return ["-/-", "+/-", "-/+", "+/+", "\u2212/\u2212", "+/\u2212", "\u2212/+", "fl/fl", "flox/flox"].includes(rest);
}

function bioFormatAlleleSup(allele: string): string {
  // Replace '-' with Unicode minus only for null alleles (-/-, +/-, fl/-), preserving structural hyphens in LSL-G12D/+!
  if (bioIsGenotypeOnlySuffix(allele)) {
    return allele.replace(/-/g, BIO_UNICODE_MINUS);
  }
  let out = "";
  for (let i = 0; i < allele.length; i++) {
    const c = allele[i];
    if (c === "-") {
      const prev = i > 0 ? allele[i - 1] : undefined;
      const next = i + 1 < allele.length ? allele[i + 1] : undefined;
      const nullAllele = (prev === undefined || prev === "/") && (next === undefined || next === "/");
      out += nullAllele ? BIO_UNICODE_MINUS : "-";
    } else {
      out += c;
    }
  }
  return out;
}

function bioDetectSpeciesFromText(input: string): NormalizedSpeciesMode | null {
  const lower = input.toLowerCase();
  if (lower.includes("danio rerio") || lower.includes("d. rerio") || lower.includes("zebrafish")) return "zebrafish_zfin";
  if (lower.includes("drosophila melanogaster") || lower.includes("d. melanogaster") || lower.includes("drosophila")) return "drosophila_flybase";
  if (lower.includes("caenorhabditis elegans") || lower.includes("c. elegans")) return "wormbase_celegans";
  if (lower.includes("saccharomyces cerevisiae") || lower.includes("s. cerevisiae") || lower.includes("budding yeast")) return "yeast_sgd";
  if (lower.includes("escherichia coli") || lower.includes("e. coli") || lower.includes("bacillus subtilis") || lower.includes("b. subtilis")) return "bacterial";
  return null;
}

function normalizeSpeciesMode(mode?: SpeciesMode | string): NormalizedSpeciesMode {
  const m = (mode ?? "auto").toLowerCase();
  if (m === "human" || m === "human_hgnc" || m === "hgnc") return "human_hgnc";
  if (m === "mouse" || m === "mouse_mgi" || m === "mgi") return "mouse_mgi";
  if (m === "bacterial" || m === "prokaryotic") return "bacterial";
  if (m === "zebrafish_zfin" || m === "zfin" || m === "zebrafish") return "zebrafish_zfin";
  if (m === "drosophila_flybase" || m === "flybase" || m === "drosophila") return "drosophila_flybase";
  if (m === "wormbase_celegans" || m === "wormbase" || m === "celegans") return "wormbase_celegans";
  if (m === "yeast_sgd" || m === "sgd" || m === "yeast") return "yeast_sgd";
  return "auto";
}

function bioTypesetLineText(
  lineText: string,
  speciesMode: NormalizedSpeciesMode,
  bold: boolean,
  ink: string,
  explicitContext: "auto" | "gene" | "protein" = "auto",
): TextLineRun[] {
  if (!lineText) return [];
  const effectiveSpecies: NormalizedSpeciesMode =
    speciesMode === "auto" ? (bioDetectSpeciesFromText(lineText) ?? "auto") : speciesMode;
  const rawTokens = lineText.match(/\s+|\S+/g) ?? [];
  const wordIndices: number[] = [];
  rawTokens.forEach((t, idx) => {
    if (!/^\s+$/.test(t)) wordIndices.push(idx);
  });

  // Check if entire line is an ALL-CAPS heading (except 2-word `TP53 KO` / `TP53 KD`)
  const alphaWords: string[] = [];
  let anyLower = false;
  for (const wi of wordIndices) {
    const [, c] = bioPeelPunct(rawTokens[wi]);
    if (/[a-z]/.test(c)) anyLower = true;
    if (/[A-Z]/.test(c)) alphaWords.push(c);
  }
  const shortGenoTags = new Set(["KO", "KD", "KI", "WT", "OE", "CTRL"]);
  const isAllCapsHeader =
    !anyLower &&
    alphaWords.length >= 2 &&
    !(
      alphaWords.length === 2 &&
      ((BIO_KNOWN_HUMAN_GENES.has(alphaWords[0]) && shortGenoTags.has(alphaWords[1])) ||
        (shortGenoTags.has(alphaWords[0]) && BIO_KNOWN_HUMAN_GENES.has(alphaWords[1])))
    );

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
    if (explicitContext !== "auto") return explicitContext;
    const pos = wordIndices.indexOf(tokIdx);
    if (pos < 0) return "auto";
    // Search immediate window +-3 first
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
    // Propagate gene-list context across comma / "and" / "or" chains ("Expression of TP53, BRCA1, SOX9, and PTEN")
    const isListConnector = (w: string) => w === "and" || w === "or" || w === "of" || w === "&";
    let leftPos = pos - 1;
    let steps = 0;
    while (leftPos >= 0 && steps < 10) {
      const rawLeft = rawTokens[wordIndices[leftPos]];
      const [, lc] = bioPeelPunct(rawLeft);
      const lLow = lc.toLowerCase();
      if (BIO_GENE_CUES.has(lLow)) return "gene";
      if (BIO_PROTEIN_CUES.has(lLow)) return "protein";
      if (rawLeft.endsWith(",") || isListConnector(lLow)) {
        leftPos--;
        steps++;
        continue;
      }
      break;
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

  const shouldItalicizeGene = (core: string, localCtx: "auto" | "gene" | "protein", lead: string): boolean => {
    if (
      localCtx === "protein" ||
      bioIsAlwaysUprightProtein(core) ||
      bioIsProteinVariant(core) ||
      bioIsNonGeneAcronym(core) ||
      bioIsYeastProtein(core)
    ) {
      return false;
    }
    if (isAllCapsHeader && explicitContext === "auto") return false;
    if (lead.endsWith("p-") || core.startsWith("p-")) return false;

    switch (effectiveSpecies) {
      case "human_hgnc":
        return localCtx === "gene" && (BIO_KNOWN_HUMAN_GENES.has(core) || bioIsExtendedHgnc(core) || bioIsGenericHgnc(core));
      case "mouse_mgi":
        return localCtx === "gene" && (BIO_KNOWN_MOUSE_GENES.has(core) || bioIsGenericMgi(core));
      case "bacterial":
        return localCtx === "gene" && bioIsBacterialGeneStem(core, "bacterial", localCtx);
      case "zebrafish_zfin":
        return bioIsZebrafishGene(core) && (localCtx === "gene" || BIO_KNOWN_ZEBRAFISH_GENES.has(core));
      case "drosophila_flybase":
        return localCtx === "gene" && BIO_KNOWN_DROSOPHILA_GENES.has(core);
      case "wormbase_celegans":
        return bioIsWormbaseGene(core);
      case "yeast_sgd":
        if (bioIsYeastMutant(core)) return true;
        return localCtx === "gene" && (BIO_KNOWN_YEAST_GENES.has(core) || bioIsGenericHgnc(core));
      case "auto":
      default: {
        if (bioIsWormbaseGene(core)) {
          const pref = core.split("-")[0];
          if (localCtx === "gene" || BIO_KNOWN_WORMBASE_PREFIXES.has(pref)) return true;
        }
        if (localCtx === "gene") {
          return (
            BIO_KNOWN_HUMAN_GENES.has(core) ||
            BIO_KNOWN_MOUSE_GENES.has(core) ||
            bioIsExtendedHgnc(core) ||
            BIO_KNOWN_ZEBRAFISH_GENES.has(core) ||
            BIO_KNOWN_DROSOPHILA_GENES.has(core) ||
            bioIsGenericHgnc(core)
          );
        }
        return false;
      }
    }
  };

  let ti = 0;
  while (ti < rawTokens.length) {
    const tok = rawTokens[ti];
    if (/^\s+$/.test(tok)) {
      if (tok === " " && ti > 0 && ti + 1 < rawTokens.length) {
        const [, pc, pt] = bioPeelPunct(rawTokens[ti - 1]);
        const [nl, nc] = bioPeelPunct(rawTokens[ti + 1]);
        if (!pt && !nl && bioLooksLikeNumberOrRange(pc) && bioIsSiUnit(nc)) {
          push(BIO_UNICODE_THIN_SPACE, false, "normal");
          ti++;
          continue;
        }
      }
      push(tok, false, "normal");
      ti++;
      continue;
    }

    // 1. Multi-word Latin phrases (et al. is upright per Nature/Cell house style!)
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

      // Always-upright cytokines/proteins & post-2003 upright restriction enzymes
      if (bioIsAlwaysUprightProtein(core) || BIO_RESTRICTION_ENZYMES.has(core)) {
        push(core, false, "normal");
        handled = true;
      }
      // Standalone SI unit after number or numeric range (e.g. `10-20 uM` -> `10–20 µM`)
      if (!handled && pWord && bioLooksLikeNumberOrRange(pWord) && bioIsSiUnit(core)) {
        push(bioNormalizeMicro(core), false, "normal");
        handled = true;
      }
      // Numeric range preceding an SI unit (e.g. `10-20` before `uM`)
      if (!handled && nWord && bioIsSiUnit(nWord)) {
        const rng = bioFormatNumericRange(core);
        if (rng) {
          push(rng, false, "normal");
          handled = true;
        }
      }
      // Attached number or range + multi-char SI unit (`50um`, `10mM`, `10-20uM`, `-5°C`).
      // NEVER split single-letter attached units (`16s`, `40K`, `1A`, `1d`, `50K`, `10M`, `3d`, `2g`)!
      if (!handled) {
        const mNumUnit = /^([+\-\u2212]?\d+(?:\.\d+)?(?:[-\u2013]\d+(?:\.\d+)?)?)([A-Za-zµ\u03BC°/]+)$/.exec(core);
        if (mNumUnit && mNumUnit[2].length >= 2 && bioIsSiUnit(mNumUnit[2])) {
          const formattedNum =
            bioFormatNumericRange(mNumUnit[1]) ??
            (mNumUnit[1].startsWith("-") ? BIO_UNICODE_MINUS + mNumUnit[1].slice(1) : mNumUnit[1]);
          push(`${formattedNum}${BIO_UNICODE_THIN_SPACE}${bioNormalizeMicro(mNumUnit[2])}`, false, "normal");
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
      // IUPAC biological isotopes (13C, 15N, 32P, 13C-glucose)
      if (!handled) {
        for (const [mass, elem] of BIO_ISOTOPES) {
          if (core.startsWith(mass + elem)) {
            const rest = core.slice(mass.length + elem.length);
            if (rest === "" || rest.startsWith("-")) {
              push(mass, false, "super");
              push(elem + rest, false, "normal");
              handled = true;
              break;
            }
          }
        }
      }
      // Biophysical & statistical symbols
      if (!handled) {
        const followedByCmp = Boolean(nWord && BIO_COMPARATORS.has(nWord));
        const mIc = /^(IC|EC|LD|ED|GI|CC|LC|TCID)(\d+)$/.exec(core);
        if (mIc && BIO_POTENCY_QUANTILES.has(mIc[2])) {
          push(mIc[1], false, "normal");
          push(mIc[2], false, "sub");
          handled = true;
        } else if (core === "Kd" || (core === "KD" && followedByCmp)) {
          push("K", true, "normal");
          push(core === "KD" ? "D" : "d", false, "sub");
          handled = true;
        } else if (core === "Ki" || (core === "KI" && followedByCmp)) {
          push("K", true, "normal");
          push(core === "KI" ? "I" : "i", false, "sub");
          handled = true;
        } else if (core === "Km" || (core === "KM" && followedByCmp)) {
          push("K", true, "normal");
          push(core === "KM" ? "M" : "m", false, "sub");
          handled = true;
        } else if (core === "kcat" || core === "Kcat") {
          push("k", true, "normal");
          push("cat", false, "sub");
          handled = true;
        } else if (core === "kcat/Km" || core === "kcat/KM" || core === "Kcat/Km") {
          push("k", true, "normal");
          push("cat", false, "sub");
          push("/", false, "normal");
          push("K", true, "normal");
          push("m", false, "sub");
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
          // Preserve input casing (`p-value` -> `*p*-value`, `P-value` -> `*P*-value`)
          push(core[0], true, "normal");
          push("-value", false, "normal");
          handled = true;
        } else if (followedByCmp) {
          if (["p", "P", "n", "N", "r", "t", "F", "z", "Z"].includes(core)) {
            push(core, true, "normal");
            handled = true;
          } else if (core === "R2") {
            push("R", true, "normal");
            push("2", false, "super");
            handled = true;
          }
        } else if ((core === "p" || core === "P") && pWord?.toLowerCase() === "adjusted") {
          push(core, true, "normal");
          handled = true;
        }
        if (!handled) {
          const mCmp = /^(p|P|n|N|r|t|F|R\^2|R2|Kd|KD|Ki|KI|Km|KM)(<=|>=|≤|≥|<|>|=)(.+)$/.exec(core);
          if (mCmp) {
            const [, lhs, cmp, rhs] = mCmp;
            if (lhs === "R^2" || lhs === "R2") {
              push("R", true, "normal");
              push("2", false, "super");
            } else if (lhs === "Kd" || lhs === "KD" || lhs === "Ki" || lhs === "KI" || lhs === "Km" || lhs === "KM") {
              push("K", true, "normal");
              push(lhs[1], false, "sub");
            } else {
              push(lhs, true, "normal");
            }
            push(cmp, false, "normal");
            const mRhsNumUnit = /^([+\-\u2212]?\d+(?:\.\d+)?)([A-Za-zµ\u03BC°/]{2,})$/.exec(rhs);
            const mRhsSci = /^([+\-\u2212]?)(\d+(?:\.\d+)?)[eE]([+\-\u2212]?)(\d+)$/.exec(rhs);
            if (mRhsNumUnit && bioIsSiUnit(mRhsNumUnit[2])) {
              const ns = mRhsNumUnit[1].startsWith("-") ? BIO_UNICODE_MINUS + mRhsNumUnit[1].slice(1) : mRhsNumUnit[1];
              push(`${ns}${BIO_UNICODE_THIN_SPACE}${bioNormalizeMicro(mRhsNumUnit[2])}`, false, "normal");
            } else if (mRhsSci) {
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
      // Epigenetic marks (`m6A`, `m5C`, `m1A`, `m7G`, `m6Am`) and surface markers (`CD8^+`, `CD8+`, `CD4+CD25+Foxp3+`, `HER2+`)
      if (!handled) {
        if (core === "m6A" || core === "m6Am" || core === "m5C" || core === "m1A" || core === "m7G") {
          push("m", false, "normal");
          push(core[1], false, "super");
          push(core.slice(2), false, "normal");
          handled = true;
        } else if (core.includes("^")) {
          const [stem, supRaw] = core.split("^");
          // Surface marker caret (`CD8^+`, `HER2^+`, `CD8^-`)
          if (bioIsSurfaceMarkerStem(stem) && (supRaw === "+" || supRaw === "-" || supRaw === BIO_UNICODE_MINUS)) {
            push(stem, false, "normal");
            push(supRaw === "+" ? "+" : BIO_UNICODE_MINUS, false, "super");
            handled = true;
          } else {
            // Numeric & SI-unit caret exponents (`10^6`, `10^-3`, `cm^2`, `s^-1`, `M^-1`)
            const mExp = /^([+\-\u2212]?)(\d+)$/.exec(supRaw);
            if (mExp && (bioLooksLikeNumber(stem) || bioIsSiUnit(stem))) {
              const fmtBase = bioIsSiUnit(stem)
                ? bioNormalizeMicro(stem)
                : stem.startsWith("-")
                  ? BIO_UNICODE_MINUS + stem.slice(1)
                  : stem;
              const fmtExp = mExp[1] === "-" || mExp[1] === BIO_UNICODE_MINUS ? `${BIO_UNICODE_MINUS}${mExp[2]}` : mExp[2];
              push(fmtBase, false, "normal");
              push(fmtExp, false, "super");
              handled = true;
            }
          }
        } else if (core.endsWith("+") || core.endsWith("-")) {
          // Chained surface markers (`CD8+`, `CD4+CD25+Foxp3+`, `PD-L1+`, `HER2+`)
          const parts: Array<[string, string]> = [];
          let rest = core;
          let validChain = true;
          while (rest.length > 0) {
            const mPd = /^(PD-L1)([+-])(.*)$/.exec(rest);
            if (mPd) {
              parts.push([mPd[1], mPd[2]]);
              rest = mPd[3];
              continue;
            }
            const mPart = /^([^+-]+)([+-])(.*)$/.exec(rest);
            if (!mPart || !bioIsSurfaceMarkerStem(mPart[1])) {
              validChain = false;
              break;
            }
            parts.push([mPart[1], mPart[2]]);
            rest = mPart[3];
          }
          if (validChain && parts.length > 0) {
            for (const [st, sg] of parts) {
              push(st, false, "normal");
              push(sg === "+" ? "+" : BIO_UNICODE_MINUS, false, "super");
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
      // Alleles (yeast deletion `rad51Δ`, CreERT2, caret gene alleles, MGI/HGNC alleles)
      if (!handled) {
        if (ctx !== "protein" && bioIsYeastDeletionAllele(core)) {
          push(core, true, "normal");
          handled = true;
        } else if (core === "CreERT2" || core === "CreER" || core === "Cre-ERT2") {
          push(core, true, "normal");
          handled = true;
        } else if (core.includes("^")) {
          const idx = core.indexOf("^");
          const stem = core.slice(0, idx);
          const allele = core.slice(idx + 1);
          const isGeneStem =
            BIO_KNOWN_MOUSE_GENES.has(stem) ||
            BIO_KNOWN_HUMAN_GENES.has(stem) ||
            bioIsExtendedHgnc(stem) ||
            bioIsBacterialGeneStem(stem, effectiveSpecies, "gene") ||
            bioIsGenericMgi(stem);
          if (stem && allele && !bioIsNonGeneAcronym(stem) && isGeneStem) {
            push(stem, true, "normal");
            push(bioFormatAlleleSup(allele), false, "super");
            handled = true;
          }
        } else {
          for (const stem of BIO_KNOWN_MOUSE_GENES) {
            if (core.startsWith(stem) && core.length > stem.length) {
              const rest = core.slice(stem.length);
              if (
                bioIsGenotypeOnlySuffix(rest) ||
                rest.includes("/") ||
                rest.startsWith("LSL-") ||
                ["fl", "flox", "CreERT2", "Cre", "GFP", "YFP", "tdTomato", "Min"].includes(rest)
              ) {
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
                if (bioIsGenotypeOnlySuffix(rest)) {
                  push(stem, true, "normal");
                  push(bioFormatAlleleSup(rest), false, "super");
                  handled = true;
                  break;
                }
              }
            }
          }
          if (!handled && (core.endsWith("-CreERT2") || core.endsWith("-Cre"))) {
            const pref = core.split("-")[0];
            if (BIO_KNOWN_MOUSE_GENES.has(pref)) {
              push(core, true, "normal");
              handled = true;
            }
          }
        }
      }
      // Clinical / assay / pathway acronyms stay upright
      if (!handled && bioIsNonGeneAcronym(core)) {
        push(core, false, "normal");
        handled = true;
      }
      // Bacterial gene locus (recA, lacZ+, gyrA, dnaK, ompF, groEL, cas9 — NOT adjP/logP/preB!)
      if (!handled && (effectiveSpecies === "bacterial" || effectiveSpecies === "auto") && ctx !== "protein") {
        const hasPlus = core.endsWith("+");
        const hasMinus = core.endsWith("-");
        const stem = hasPlus || hasMinus ? core.slice(0, -1) : core;
        if (bioIsBacterialGeneStem(stem, effectiveSpecies, ctx)) {
          push(stem, true, "normal");
          if (hasPlus) push("+", false, "super");
          else if (hasMinus) push(BIO_UNICODE_MINUS, false, "super");
          handled = true;
        }
      }
      // Slash-joined gene pairs (`TP53/RB1`, `BRCA1/2`, `Myh9/10`)
      if (!handled && core.includes("/") && ctx !== "protein") {
        const slashParts = core.split("/");
        if (slashParts.length === 2 && slashParts[0] && slashParts[1] && shouldItalicizeGene(slashParts[0], ctx, lead)) {
          if (shouldItalicizeGene(slashParts[1], ctx, "") || /^\d+$/.test(slashParts[1])) {
            push(slashParts[0], true, "normal");
            push("/", false, "normal");
            push(slashParts[1], true, "normal");
            handled = true;
          }
        }
      }
      // Species-aware gene vs protein italicization
      if (!handled && shouldItalicizeGene(core, ctx, lead)) {
        push(core, true, "normal");
        handled = true;
      }
      if (!handled) push(core, false, "normal");
    }

    if (trail) push(trail, false, "normal");
    ti++;
  }
  return out;
}

/** Apply deterministic scientific nomenclature typesetting to `TextNode.runs` (matches Wave B Rust `BioTypesetLexer`). */
export function bioTypesetRuns(
  runs: readonly Run[],
  speciesMode?: SpeciesMode | string,
  context: "auto" | "gene" | "protein" = "auto",
): TextLineRun[] {
  const sp = normalizeSpeciesMode(speciesMode);
  // Preserve cross-run gene/protein context when runs are split on uniform plain text
  const fullText = runs.map((r) => r.text).join("");
  const effectiveSp: NormalizedSpeciesMode = sp === "auto" ? (bioDetectSpeciesFromText(fullText) ?? "auto") : sp;
  const lowerWords = fullText.toLowerCase().split(/[^a-z0-9-]+/).filter(Boolean);
  const crossRunCtx: "auto" | "gene" | "protein" =
    context !== "auto"
      ? context
      : runs.length > 1 && lowerWords.some((w) => BIO_GENE_CUES.has(w)) && !lowerWords.some((w) => BIO_PROTEIN_CUES.has(w))
        ? "gene"
        : context;

  const out: TextLineRun[] = [];
  for (const r of runs) {
    if (r.italic || r.baseline !== "normal") {
      out.push({ ...r });
      continue;
    }
    const parts = r.text.split("\n");
    parts.forEach((part, idx) => {
      if (idx > 0) out.push({ text: "\n", bold: r.bold, italic: false, baseline: "normal", ink: r.ink });
      if (part) out.push(...bioTypesetLineText(part, effectiveSp, r.bold, r.ink, crossRunCtx));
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

/**
 * Project pinned residue anchor ports for a `ParametricProteinNode` using its actual 3D C-alpha
 * coordinates, Hamilton quaternion `cameraQuat`, and rotation-invariant bounding radius (matching
 * Rust `figsmith-bio::protein::ribbon::ViewportProjector` whenever WASM cache is not yet populated).
 */
export function projectProteinResiduePorts(n: ParametricProteinNode): ProjectedResiduePort[] {
  const cached = getProteinProjectionCache(n)?.ports;
  if (cached && cached.length > 0) return cached;
  if (!n.pinnedResidues || n.pinnedResidues.length === 0) return [];

  const w = n.widthMm ?? DEFAULT_PROTEIN_SIZE_MM;
  const h = n.heightMm ?? w;
  const zoom = Math.max(0.05, Math.min(20.0, n.zoom ?? 1.0));
  const rawQ: [number, number, number, number] = n.cameraQuat ?? [1, 0, 0, 0];
  const maxAbsQ = Math.max(Math.abs(rawQ[0]), Math.abs(rawQ[1]), Math.abs(rawQ[2]), Math.abs(rawQ[3]));
  const sq = maxAbsQ > 1e-12 ? rawQ.map((v) => v / maxAbsQ) : [1, 0, 0, 0];
  const qNorm = Math.hypot(sq[0], sq[1], sq[2], sq[3]) || 1;
  const qw = sq[0] / qNorm, qx = sq[1] / qNorm, qy = sq[2] / qNorm, qz = sq[3] / qNorm;

  const rotateQuat = (p: [number, number, number]): [number, number, number] => {
    const tx = 2 * (qy * p[2] - qz * p[1]);
    const ty = 2 * (qz * p[0] - qx * p[2]);
    const tz = 2 * (qx * p[1] - qy * p[0]);
    return [
      p[0] + qw * tx + (qy * tz - qz * ty),
      p[1] + qw * ty + (qz * tx - qx * tz),
      p[2] + qw * tz + (qx * ty - qy * tx),
    ];
  };

  type CaAtom = { x: number; y: number; z: number; chain: string; resName: string; seq: number };
  const atoms: CaAtom[] = [];
  const lines = (n.pdbOrCif ?? "").split(/\r?\n/);
  for (const line of lines) {
    if (line.startsWith("ATOM  ") && line.length >= 54) {
      if (line.slice(12, 16).trim() !== "CA") continue;
      const resName = (line.slice(17, 20).trim() || "ALA").toUpperCase();
      const chain = (line.slice(21, 22).trim() || "A").toUpperCase();
      const seq = parseInt(line.slice(22, 26).trim(), 10) || atoms.length + 1;
      const x = parseFloat(line.slice(30, 38));
      const y = parseFloat(line.slice(38, 46));
      const z = parseFloat(line.slice(46, 54));
      if (Number.isFinite(x) && Number.isFinite(y) && Number.isFinite(z)) {
        atoms.push({ x, y, z, chain, resName, seq });
      }
    } else if (line.startsWith("ATOM ") && line.includes(" CA ")) {
      const cols = line.trim().split(/\s+/);
      if (cols.includes("CA") && cols.length >= 13) {
        const resName = (cols[5] ?? "ALA").toUpperCase();
        const chain = (cols[6] ?? "A").toUpperCase();
        const seq = parseInt(cols[8] ?? "", 10) || atoms.length + 1;
        const x = parseFloat(cols[10]);
        const y = parseFloat(cols[11]);
        const z = parseFloat(cols[12]);
        if (Number.isFinite(x) && Number.isFinite(y) && Number.isFinite(z)) {
          atoms.push({ x, y, z, chain, resName, seq });
        }
      }
    }
  }

  if (atoms.length === 0) {
    // Deterministic 3D fallback fold (still rotates smoothly with cameraQuat!)
    for (let i = 0; i < 28; i++) {
      const t = i / 27;
      atoms.push({
        x: Math.cos(t * Math.PI * 2) * 9,
        y: Math.sin(t * Math.PI * 2) * 5,
        z: Math.sin(t * Math.PI) * 3,
        chain: "A",
        resName: "ALA",
        seq: i + 1,
      });
    }
  }

  let cx = 0, cy = 0, cz = 0;
  for (const a of atoms) {
    cx += a.x;
    cy += a.y;
    cz += a.z;
  }
  cx /= atoms.length;
  cy /= atoms.length;
  cz /= atoms.length;

  let boundingRadius = 1.0;
  for (const a of atoms) {
    const r = Math.hypot(a.x - cx, a.y - cy, a.z - cz);
    if (r > boundingRadius) boundingRadius = r;
  }
  // Match Rust `ViewportProjector`: margin = 0.08, pad_angstrom = 1.4
  const rEff = Math.max(boundingRadius + 1.4, 1.5);
  const availHalf = 0.5 * Math.min(w, h) * (1.0 - 2.0 * 0.08);
  const scaleMm = (availHalf / rEff) * zoom;

  const parseQuery = (q: string): { chain?: string; seq?: number; resName?: string } => {
    const trimmed = q.trim().toUpperCase();
    const parts = trimmed.split(":");
    let chain: string | undefined;
    let body = trimmed;
    if (parts.length >= 2) {
      chain = parts[0].trim() || undefined;
      body = parts.slice(1).join("").trim();
    }
    const m = /^([A-Z]{0,3})\s*(-?\d+)/.exec(body);
    if (m) {
      return { chain, resName: m[1] || undefined, seq: parseInt(m[2], 10) };
    }
    return { chain };
  };

  return n.pinnedResidues.map((resId, idx) => {
    const parsed = parseQuery(resId);
    let matched: CaAtom | undefined;
    if (parsed.seq !== undefined) {
      matched =
        atoms.find(
          (a) =>
            a.seq === parsed.seq &&
            (!parsed.chain || a.chain === parsed.chain) &&
            (!parsed.resName || a.resName === parsed.resName),
        ) ??
        atoms.find((a) => a.seq === parsed.seq && (!parsed.chain || a.chain === parsed.chain)) ??
        atoms.find((a) => a.seq === parsed.seq);
    }
    if (!matched) {
      matched = atoms[idx % atoms.length];
    }
    const rot = rotateQuat([matched.x - cx, matched.y - cy, matched.z - cz]);
    const xMm = w * 0.5 + rot[0] * scaleMm;
    const yMm = h * 0.5 - rot[1] * scaleMm;
    const norm2Len = Math.hypot(rot[0], -rot[1]) || 1;
    return {
      id: resId,
      xMm,
      yMm,
      occluded: rot[2] < 0,
      normal2d: [rot[0] / norm2Len, -rot[1] / norm2Len],
    };
  });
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
    for (const p of projectProteinResiduePorts(n)) {
      standard.push({ name: p.id, point: apply(m, [p.xMm, p.yMm]) });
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
