// Universal Browser & Desktop Figure Export Helpers.
// Pure TypeScript, zero server or external runtime dependencies:
// - OOXML PowerPoint (.pptx) generator with dual editable SVG (<a16:svgBlip>) + PNG fallback & speaker notes
// - Vector EPS (%!PS-Adobe-3.0 EPSF-3.0) generator from SVG with RGB/CMYK color spaces & exact %%HiResBoundingBox
// - High-DPI JPEG (300/600 DPI with JFIF APP0 DPI header) & Static WebP (q=0.92) raster helpers
// - LaTeX, Markdown, BibTeX attribution, and complete Slides Bundle ZIP generators

import { buildZipStore } from "../motion/zipStore";
import type { Credit, Preset } from "../scene/types";

const MM_TO_PT = 72 / 25.4;
const MM_TO_EMU = 36000; // 914400 EMU/in ÷ 25.4 mm/in = 36000 EMU/mm exactly
const MAX_ARTBOARD_MM = 50_000;
const MAX_CANVAS_SIDE_PX = 16_384;

function escXml(s: string): string {
  return s
    .replace(/[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]/g, "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

/**
 * Strip active script/animation elements, inline `on*` event handlers, unsafe URL schemes,
 * and illegal XML 1.0 control chars from SVG before embedding into `.pptx`.
 */
function sanitizeEmbeddedSvg(svgText: string): string {
  let out = svgText.replace(/[\x00-\x08\x0B\x0C\x0E-\x1F\uFFFE\uFFFF]/g, "");
  const blocked = "script|foreignobject|animate|set|animatetransform|animatemotion|animatecolor|handler|iframe|object|embed|applet";
  // Strip paired blocked elements (loop until fixed point to neutralize nested tags)
  const pairedRe = new RegExp(`<\\s*(?:[A-Za-z_][\\w.-]*:)?(?:${blocked})(?=[\\s/>])[^>]*>[\\s\\S]*?<\\s*\\/\\s*(?:[A-Za-z_][\\w.-]*:)?(?:${blocked})\\s*>`, "gi");
  let prev = "";
  while (out !== prev) {
    prev = out;
    out = out.replace(pairedRe, "");
  }
  // Strip self-closing or unclosed blocked tags
  const singleRe = new RegExp(`<\\s*\\/?\\s*(?:[A-Za-z_][\\w.-]*:)?(?:${blocked})(?=[\\s/>])[^>]*>`, "gi");
  out = out.replace(singleRe, "");
  // Strip inline on* event handler attributes (case-insensitive)
  out = out.replace(/\s+(?:[A-Za-z_][\w.-]*:)?on[a-z][a-z0-9_-]*\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'=<>`]+)/gi, "");
  // Allow ONLY #fragment or safe raster data:image/(png|jpeg) in href/xlink:href/src attributes
  out = out.replace(
    /\s+(?:[A-Za-z_][\w.-]*:)?(?:href|src|action|formaction)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))/gi,
    (full, q1: string | undefined, q2: string | undefined, q3: string | undefined) => {
      const val = (q1 ?? q2 ?? q3 ?? "").replace(/[\x00-\x20]+/g, "").toLowerCase();
      if (val.startsWith("#") || /^data:image\/(?:png|jpeg)(?:;charset=[^;,]+)?;base64,[a-z0-9+/=]+$/i.test(val)) {
        return full;
      }
      return "";
    },
  );
  return out;
}

function fmt(v: number, digits = 4): string {
  if (!Number.isFinite(v)) return "0";
  const r = Number(v.toFixed(digits));
  return Object.is(r, -0) ? "0" : r.toString();
}

function clamp(v: number, lo: number, hi: number): number {
  return Math.max(lo, Math.min(hi, v));
}

// ---- Color Utilities (RGB / Hex / Named / CMYK) ----

const NAMED_COLORS: Record<string, [number, number, number]> = {
  black: [0, 0, 0],
  white: [1, 1, 1],
  red: [1, 0, 0],
  green: [0, 0.502, 0],
  blue: [0, 0, 1],
  gray: [0.502, 0.502, 0.502],
  grey: [0.502, 0.502, 0.502],
  silver: [0.753, 0.753, 0.753],
  yellow: [1, 1, 0],
  cyan: [0, 1, 1],
  magenta: [1, 0, 1],
  orange: [1, 0.647, 0],
  navy: [0, 0, 0.502],
  teal: [0, 0.502, 0.502],
  purple: [0.502, 0, 0.502],
};

/** Parse a CSS hex, rgb(), or basic named color into normalized [r, g, b] in 0..1. Returns null for "none"/"transparent". */
export function parseCssColorToRgb(raw: string | null | undefined): [number, number, number] | null {
  if (!raw) return null;
  const s = raw.trim().toLowerCase();
  if (!s || s === "none" || s === "transparent" || s.startsWith("url(")) return null;
  if (s in NAMED_COLORS) return NAMED_COLORS[s];

  if (s.startsWith("#")) {
    const hex = s.slice(1);
    if (hex.length === 3 || hex.length === 4) {
      const r = parseInt(hex[0] + hex[0], 16) / 255;
      const g = parseInt(hex[1] + hex[1], 16) / 255;
      const b = parseInt(hex[2] + hex[2], 16) / 255;
      if (Number.isFinite(r) && Number.isFinite(g) && Number.isFinite(b)) return [r, g, b];
    } else if (hex.length === 6 || hex.length === 8) {
      const r = parseInt(hex.slice(0, 2), 16) / 255;
      const g = parseInt(hex.slice(2, 4), 16) / 255;
      const b = parseInt(hex.slice(4, 6), 16) / 255;
      if (Number.isFinite(r) && Number.isFinite(g) && Number.isFinite(b)) return [r, g, b];
    }
    return null;
  }

  const rgbMatch = /^rgba?\(\s*([\d.]+%?)(?:\s*,\s*|\s+)([\d.]+%?)(?:\s*,\s*|\s+)([\d.]+%?)/.exec(s);
  if (rgbMatch) {
    const parseCh = (tok: string) =>
      tok.endsWith("%") ? clamp(parseFloat(tok) / 100, 0, 1) : clamp(parseFloat(tok) / 255, 0, 1);
    return [parseCh(rgbMatch[1]), parseCh(rgbMatch[2]), parseCh(rgbMatch[3])];
  }
  return null;
}

/** Convert normalized sRGB [0..1] to device CMYK [0..1] with clean black separation. */
export function rgbToCmyk(r: number, g: number, b: number): [number, number, number, number] {
  const rr = clamp(r, 0, 1);
  const gg = clamp(g, 0, 1);
  const bb = clamp(b, 0, 1);
  const k = 1 - Math.max(rr, gg, bb);
  if (k >= 1 - 1e-6) return [0, 0, 0, 1];
  const inv = 1 / (1 - k);
  return [(1 - rr - k) * inv, (1 - gg - k) * inv, (1 - bb - k) * inv, k];
}

// ---- 1. Browser-Native PowerPoint (.pptx) Generator ----

export interface PptxExportOptions {
  svgText: string;
  pngBytes: Uint8Array;
  widthMm: number;
  heightMm: number;
  title?: string;
  subtitle?: string;
  creditsText?: string;
  slideAspect?: "16:9" | "4:3";
}

/**
 * Produce a genuine OOXML `.pptx` presentation (16:9 widescreen default) directly in-browser.
 * Embeds BOTH editable vector `ppt/media/image1.svg` (via `<a16:svgBlip>`) AND high-DPI
 * `ppt/media/image1.png` fallback, plus speaker notes containing figure metadata & credits.
 */
export function buildPptxBytes(opts: PptxExportOptions): Uint8Array {
  const aspect = opts.slideAspect ?? "16:9";
  const slideW = aspect === "4:3" ? 9144000 : 12192000; // 10 in or 13.333 in
  const slideH = 6858000; // 7.5 in
  const title = (opts.title ?? "FigSmith Figure").trim();
  const figWmm = clamp(Number.isFinite(opts.widthMm) ? opts.widthMm : 183, 1, MAX_ARTBOARD_MM);
  const figHmm = clamp(Number.isFinite(opts.heightMm) ? opts.heightMm : 120, 1, MAX_ARTBOARD_MM);

  // Fit figure cleanly inside slide safe margins while preserving exact aspect ratio
  const marginX = 457200; // 0.5 in
  const topReserved = title ? 914400 : 457200; // 1.0 in if title banner shown
  const marginBottom = 365760; // 0.4 in
  const availW = slideW - marginX * 2;
  const availH = slideH - topReserved - marginBottom;

  const nativeW = figWmm * MM_TO_EMU;
  const nativeH = figHmm * MM_TO_EMU;
  const scale = Math.min(availW / nativeW, availH / nativeH);
  const picW = Math.max(1, Math.round(nativeW * scale));
  const picH = Math.max(1, Math.round(nativeH * scale));
  const picX = Math.round((slideW - picW) / 2);
  const picY = Math.round(topReserved + (availH - picH) / 2);

  const nowIso = new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
  const notesBody = [
    `${title} (${fmt(figWmm, 1)} × ${fmt(figHmm, 1)} mm)`,
    opts.subtitle ? opts.subtitle : "",
    opts.creditsText ? `Attribution & Credits:\n${opts.creditsText}` : "Generated with FigSmith (editable vector SVG + high-DPI PNG fallback embedded).",
  ]
    .filter(Boolean)
    .join("\n\n");

  const contentTypesXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="png" ContentType="image/png"/>
  <Default Extension="svg" ContentType="image/svg+xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
  <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
  <Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>
  <Override PartName="/ppt/notesSlides/notesSlide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
</Types>`;

  const rootRelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>`;

  const coreXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>${escXml(title)}</dc:title>
  <dc:creator>FigSmith</dc:creator>
  <dcterms:created xsi:type="dcterms:W3CDTF">${nowIso}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">${nowIso}</dcterms:modified>
</cp:coreProperties>`;

  const appXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">
  <Application>FigSmith Web Studio</Application>
  <Slides>1</Slides>
  <Notes>1</Notes>
  <PresentationFormat>${aspect === "4:3" ? "On-screen Show (4:3)" : "Widescreen"}</PresentationFormat>
</Properties>`;

  const presentationXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>
  <p:sldIdLst><p:sldId id="256" r:id="rId2"/></p:sldIdLst>
  <p:sldSz cx="${slideW}" cy="${slideH}"${aspect === "4:3" ? ' type="screen4x3"' : ""}/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>`;

  const presentationRelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>
</Relationships>`;

  const slideMasterXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>
</p:sldMaster>`;

  const slideMasterRelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>`;

  const slideLayoutXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">
  <p:cSld name="Blank">
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>`;

  const slideLayoutRelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>`;

  const themeXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="FigSmith Editorial">
  <a:themeElements>
    <a:clrScheme name="FigSmith Editorial">
      <a:dk1><a:srgbClr val="1A1917"/></a:dk1>
      <a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="4B4843"/></a:dk2>
      <a:lt2><a:srgbClr val="F8F6F1"/></a:lt2>
      <a:accent1><a:srgbClr val="C85A3A"/></a:accent1>
      <a:accent2><a:srgbClr val="3E6B8E"/></a:accent2>
      <a:accent3><a:srgbClr val="2D7A5F"/></a:accent3>
      <a:accent4><a:srgbClr val="E69F00"/></a:accent4>
      <a:accent5><a:srgbClr val="CC79A7"/></a:accent5>
      <a:accent6><a:srgbClr val="56B4E9"/></a:accent6>
      <a:hlink><a:srgbClr val="3E6B8E"/></a:hlink>
      <a:folHlink><a:srgbClr val="706B63"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="FigSmith Sans">
      <a:majorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>
      <a:minorFont><a:latin typeface="Arial"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="FigSmith"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst><a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="19050"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="25400"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst><a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst><a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst></a:fmtScheme>
  </a:themeElements>
</a:theme>`;

  const titleShapeXml = title
    ? `
      <p:sp>
        <p:nvSpPr><p:cNvPr id="2" name="Title"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>
        <p:spPr>
          <a:xfrm><a:off x="${marginX}" y="228600"/><a:ext cx="${availW}" cy="548640"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
          <a:noFill/>
        </p:spPr>
        <p:txBody>
          <a:bodyPr wrap="square" anchor="ctr"/>
          <a:lstStyle/>
          <a:p>
            <a:r>
              <a:rPr lang="en-US" sz="2200" b="1" dirty="0"><a:solidFill><a:srgbClr val="1A1917"/></a:solidFill></a:rPr>
              <a:t>${escXml(title)}</a:t>
            </a:r>
          </a:p>
        </p:txBody>
      </p:sp>`
    : "";

  const slide1Xml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>${titleShapeXml}
      <p:pic>
        <p:nvPicPr>
          <p:cNvPr id="3" name="${escXml(title)}" descr="${escXml(`${title} (${fmt(figWmm, 1)}x${fmt(figHmm, 1)} mm)`)}" />
          <p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr>
          <p:nvPr/>
        </p:nvPicPr>
        <p:blipFill>
          <a:blip r:embed="rId2">
            <a:extLst>
              <a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">
                <a16:svgBlip xmlns:a16="http://schemas.microsoft.com/office/drawing/2016/SVG/main" r:embed="rId3"/>
              </a:ext>
            </a:extLst>
          </a:blip>
          <a:stretch><a:fillRect/></a:stretch>
        </p:blipFill>
        <p:spPr>
          <a:xfrm><a:off x="${picX}" y="${picY}"/><a:ext cx="${picW}" cy="${picH}"/></a:xfrm>
          <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        </p:spPr>
      </p:pic>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>`;

  const slide1RelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image1.png"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/image1.svg"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide" Target="../notesSlides/notesSlide1.xml"/>
</Relationships>`;

  const notesParagraphs = notesBody
    .split(/\r?\n/)
    .map(
      (line) =>
        `<a:p><a:r><a:rPr lang="en-US" sz="1200" dirty="0"/><a:t>${escXml(line)}</a:t></a:r></a:p>`,
    )
    .join("");

  const notesSlide1Xml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:notes xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
      <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
      <p:sp>
        <p:nvSpPr><p:cNvPr id="2" name="Notes Placeholder"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>
        <p:spPr><a:xfrm><a:off x="685800" y="4572000"/><a:ext cx="5486400" cy="3657600"/></a:xfrm></p:spPr>
        <p:txBody><a:bodyPr/><a:lstStyle/>${notesParagraphs}</p:txBody>
      </p:sp>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:notes>`;

  const notesSlide1RelsXml = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="../slides/slide1.xml"/>
</Relationships>`;

  return buildZipStore([
    { name: "[Content_Types].xml", data: contentTypesXml },
    { name: "_rels/.rels", data: rootRelsXml },
    { name: "docProps/core.xml", data: coreXml },
    { name: "docProps/app.xml", data: appXml },
    { name: "ppt/presentation.xml", data: presentationXml },
    { name: "ppt/_rels/presentation.xml.rels", data: presentationRelsXml },
    { name: "ppt/slideMasters/slideMaster1.xml", data: slideMasterXml },
    { name: "ppt/slideMasters/_rels/slideMaster1.xml.rels", data: slideMasterRelsXml },
    { name: "ppt/slideLayouts/slideLayout1.xml", data: slideLayoutXml },
    { name: "ppt/slideLayouts/_rels/slideLayout1.xml.rels", data: slideLayoutRelsXml },
    { name: "ppt/theme/theme1.xml", data: themeXml },
    { name: "ppt/slides/slide1.xml", data: slide1Xml },
    { name: "ppt/slides/_rels/slide1.xml.rels", data: slide1RelsXml },
    { name: "ppt/notesSlides/notesSlide1.xml", data: notesSlide1Xml },
    { name: "ppt/notesSlides/_rels/notesSlide1.xml.rels", data: notesSlide1RelsXml },
    { name: "ppt/media/image1.png", data: opts.pngBytes },
    { name: "ppt/media/image1.svg", data: sanitizeEmbeddedSvg(opts.svgText) },
  ]);
}

// ---- 2. Browser-Native Vector EPS (.eps) Generator from SVG ----

export interface EpsExportOptions {
  colorSpace?: "rgb" | "cmyk";
  title?: string;
  creator?: string;
}

type Mat2D = [number, number, number, number, number, number];

function mulMat(m1: Mat2D, m2: Mat2D): Mat2D {
  return [
    m1[0] * m2[0] + m1[2] * m2[1],
    m1[1] * m2[0] + m1[3] * m2[1],
    m1[0] * m2[2] + m1[2] * m2[3],
    m1[1] * m2[2] + m1[3] * m2[3],
    m1[0] * m2[4] + m1[2] * m2[5] + m1[4],
    m1[1] * m2[4] + m1[3] * m2[5] + m1[5],
  ];
}

function applyMat(m: Mat2D, x: number, y: number): [number, number] {
  return [m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]];
}

function parseSvgTransform(raw?: string): Mat2D {
  let m: Mat2D = [1, 0, 0, 1, 0, 0];
  if (!raw) return m;
  const re = /(matrix|translate|scale|rotate)\s*\(([^)]*)\)/g;
  let match: RegExpExecArray | null;
  while ((match = re.exec(raw)) !== null) {
    const fn = match[1];
    const nums = match[2]
      .trim()
      .split(/[\s,]+/)
      .filter(Boolean)
      .map(Number);
    if (fn === "translate") {
      const tx = nums[0] ?? 0;
      const ty = nums[1] ?? 0;
      m = mulMat(m, [1, 0, 0, 1, tx, ty]);
    } else if (fn === "scale") {
      const sx = nums[0] ?? 1;
      const sy = nums[1] ?? sx;
      m = mulMat(m, [sx, 0, 0, sy, 0, 0]);
    } else if (fn === "rotate") {
      const deg = nums[0] ?? 0;
      const rad = (deg * Math.PI) / 180;
      const c = Math.cos(rad);
      const s = Math.sin(rad);
      if (nums.length >= 3) {
        const cx = nums[1];
        const cy = nums[2];
        m = mulMat(m, [1, 0, 0, 1, cx, cy]);
        m = mulMat(m, [c, s, -s, c, 0, 0]);
        m = mulMat(m, [1, 0, 0, 1, -cx, -cy]);
      } else {
        m = mulMat(m, [c, s, -s, c, 0, 0]);
      }
    } else if (fn === "matrix" && nums.length >= 6) {
      m = mulMat(m, [nums[0], nums[1], nums[2], nums[3], nums[4], nums[5]]);
    }
  }
  return m;
}

function parseAttributes(attrText: string): Record<string, string> {
  const attrs: Record<string, string> = {};
  const re = /([A-Za-z_:][A-Za-z0-9_.:-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(attrText)) !== null) {
    attrs[m[1]] = m[2] ?? m[3] ?? "";
  }
  // Merge inline style="..." declarations
  if (attrs.style) {
    for (const part of attrs.style.split(";")) {
      const colon = part.indexOf(":");
      if (colon <= 0) continue;
      const k = part.slice(0, colon).trim();
      const v = part.slice(colon + 1).trim();
      if (k && v && !(k in attrs)) attrs[k] = v;
    }
  }
  return attrs;
}

interface SvgInheritState {
  mat: Mat2D;
  fill: string;
  stroke: string;
  strokeWidth: number;
  lineCap: string;
  lineJoin: string;
  dash: string;
  fontSize: number;
}

type PsPathCmd =
  | ["M", number, number]
  | ["L", number, number]
  | ["C", number, number, number, number, number, number]
  | ["Z"];

function parseSvgPathD(d: string): PsPathCmd[] {
  const cmds: PsPathCmd[] = [];
  const tokens = d.match(/[a-zA-Z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/g);
  if (!tokens) return cmds;

  let i = 0;
  let cmd = "";
  let cx = 0;
  let cy = 0;
  let sx = 0;
  let sy = 0;
  let lastC2x = 0;
  let lastC2y = 0;
  let lastQcx = 0;
  let lastQcy = 0;
  let prevCmd = "";

  const nextNum = (): number => {
    const v = Number(tokens[i++]);
    return Number.isFinite(v) ? v : 0;
  };
  const hasNum = (): boolean => i < tokens.length && !/^[a-zA-Z]$/.test(tokens[i]);

  while (i < tokens.length) {
    if (/^[a-zA-Z]$/.test(tokens[i])) {
      cmd = tokens[i++];
    } else if (!cmd) {
      i++;
      continue;
    }

    switch (cmd) {
      case "M":
      case "m": {
        let first = true;
        while (hasNum()) {
          let x = nextNum();
          let y = nextNum();
          if (cmd === "m") {
            x += cx;
            y += cy;
          }
          if (first) {
            cmds.push(["M", x, y]);
            sx = x;
            sy = y;
            first = false;
          } else {
            cmds.push(["L", x, y]);
          }
          cx = x;
          cy = y;
        }
        prevCmd = cmd;
        cmd = cmd === "m" ? "l" : "L";
        break;
      }
      case "L":
      case "l": {
        while (hasNum()) {
          let x = nextNum();
          let y = nextNum();
          if (cmd === "l") {
            x += cx;
            y += cy;
          }
          cmds.push(["L", x, y]);
          cx = x;
          cy = y;
        }
        prevCmd = cmd;
        break;
      }
      case "H":
      case "h": {
        while (hasNum()) {
          let x = nextNum();
          if (cmd === "h") x += cx;
          cmds.push(["L", x, cy]);
          cx = x;
        }
        prevCmd = cmd;
        break;
      }
      case "V":
      case "v": {
        while (hasNum()) {
          let y = nextNum();
          if (cmd === "v") y += cy;
          cmds.push(["L", cx, y]);
          cy = y;
        }
        prevCmd = cmd;
        break;
      }
      case "C":
      case "c": {
        while (hasNum()) {
          let x1 = nextNum();
          let y1 = nextNum();
          let x2 = nextNum();
          let y2 = nextNum();
          let x = nextNum();
          let y = nextNum();
          if (cmd === "c") {
            x1 += cx;
            y1 += cy;
            x2 += cx;
            y2 += cy;
            x += cx;
            y += cy;
          }
          cmds.push(["C", x1, y1, x2, y2, x, y]);
          lastC2x = x2;
          lastC2y = y2;
          cx = x;
          cy = y;
        }
        prevCmd = cmd;
        break;
      }
      case "S":
      case "s": {
        while (hasNum()) {
          const x1 = prevCmd === "C" || prevCmd === "c" || prevCmd === "S" || prevCmd === "s" ? 2 * cx - lastC2x : cx;
          const y1 = prevCmd === "C" || prevCmd === "c" || prevCmd === "S" || prevCmd === "s" ? 2 * cy - lastC2y : cy;
          let x2 = nextNum();
          let y2 = nextNum();
          let x = nextNum();
          let y = nextNum();
          if (cmd === "s") {
            x2 += cx;
            y2 += cy;
            x += cx;
            y += cy;
          }
          cmds.push(["C", x1, y1, x2, y2, x, y]);
          lastC2x = x2;
          lastC2y = y2;
          cx = x;
          cy = y;
          prevCmd = cmd;
        }
        break;
      }
      case "Q":
      case "q": {
        while (hasNum()) {
          let qx = nextNum();
          let qy = nextNum();
          let x = nextNum();
          let y = nextNum();
          if (cmd === "q") {
            qx += cx;
            qy += cy;
            x += cx;
            y += cy;
          }
          // Elevate quadratic Bezier to exact cubic
          const c1x = cx + (2 / 3) * (qx - cx);
          const c1y = cy + (2 / 3) * (qy - cy);
          const c2x = x + (2 / 3) * (qx - x);
          const c2y = y + (2 / 3) * (qy - y);
          cmds.push(["C", c1x, c1y, c2x, c2y, x, y]);
          lastQcx = qx;
          lastQcy = qy;
          cx = x;
          cy = y;
          prevCmd = cmd;
        }
        break;
      }
      case "T":
      case "t": {
        while (hasNum()) {
          const qx = prevCmd === "Q" || prevCmd === "q" || prevCmd === "T" || prevCmd === "t" ? 2 * cx - lastQcx : cx;
          const qy = prevCmd === "Q" || prevCmd === "q" || prevCmd === "T" || prevCmd === "t" ? 2 * cy - lastQcy : cy;
          let x = nextNum();
          let y = nextNum();
          if (cmd === "t") {
            x += cx;
            y += cy;
          }
          const c1x = cx + (2 / 3) * (qx - cx);
          const c1y = cy + (2 / 3) * (qy - cy);
          const c2x = x + (2 / 3) * (qx - x);
          const c2y = y + (2 / 3) * (qy - y);
          cmds.push(["C", c1x, c1y, c2x, c2y, x, y]);
          lastQcx = qx;
          lastQcy = qy;
          cx = x;
          cy = y;
          prevCmd = cmd;
        }
        break;
      }
      case "A":
      case "a": {
        while (hasNum()) {
          nextNum(); // rx
          nextNum(); // ry
          nextNum(); // rot
          nextNum(); // largeArc
          nextNum(); // sweep
          let x = nextNum();
          let y = nextNum();
          if (cmd === "a") {
            x += cx;
            y += cy;
          }
          cmds.push(["L", x, y]);
          cx = x;
          cy = y;
        }
        prevCmd = cmd;
        break;
      }
      case "Z":
      case "z": {
        cmds.push(["Z"]);
        cx = sx;
        cy = sy;
        prevCmd = cmd;
        cmd = "";
        break;
      }
      default:
        cmd = "";
        break;
    }
  }

  return cmds;
}

function ellipseToPath(cx: number, cy: number, rx: number, ry: number): PsPathCmd[] {
  const k = 0.5522847498;
  const ox = rx * k;
  const oy = ry * k;
  return [
    ["M", cx + rx, cy],
    ["C", cx + rx, cy + oy, cx + ox, cy + ry, cx, cy + ry],
    ["C", cx - ox, cy + ry, cx - rx, cy + oy, cx - rx, cy],
    ["C", cx - rx, cy - oy, cx - ox, cy - ry, cx, cy - ry],
    ["C", cx + ox, cy - ry, cx + rx, cy - oy, cx + rx, cy],
    ["Z"],
  ];
}

function rectToPath(x: number, y: number, w: number, h: number, rxRaw: number, ryRaw: number): PsPathCmd[] {
  const rx = Math.min(Math.max(0, rxRaw), w / 2);
  const ry = Math.min(Math.max(0, ryRaw || rxRaw), h / 2);
  if (rx <= 0 || ry <= 0) {
    return [
      ["M", x, y],
      ["L", x + w, y],
      ["L", x + w, y + h],
      ["L", x, y + h],
      ["Z"],
    ];
  }
  const k = 0.5522847498;
  const ox = rx * k;
  const oy = ry * k;
  return [
    ["M", x + rx, y],
    ["L", x + w - rx, y],
    ["C", x + w - rx + ox, y, x + w, y + ry - oy, x + w, y + ry],
    ["L", x + w, y + h - ry],
    ["C", x + w, y + h - ry + oy, x + w - rx + ox, y + h, x + w - rx, y + h],
    ["L", x + rx, y + h],
    ["C", x + rx - ox, y + h, x, y + h - ry + oy, x, y + h - ry],
    ["L", x, y + ry],
    ["C", x, y + ry - oy, x + rx - ox, y, x + rx, y],
    ["Z"],
  ];
}

const psUtf8Encoder = new TextEncoder();

/** Sanitize a string for PostScript DSC header comments (single-line printable 7-bit ASCII). */
function sanitizeDsc(s: string): string {
  let out = "";
  for (let i = 0; i < s.length; i++) {
    const code = s.charCodeAt(i);
    if (code === 0x0d || code === 0x0a) {
      out += " ";
    } else if (code >= 0x20 && code <= 0x7e) {
      out += s[i];
    } else {
      out += "?";
    }
  }
  return out.replace(/\s+/g, " ").trim();
}

/** Escape a PostScript literal string strictly for `%%DocumentData: Clean7Bit` safety. */
function escapePsString(s: string): string {
  const bytes = psUtf8Encoder.encode(s);
  let out = "";
  for (let i = 0; i < bytes.length; i++) {
    const b = bytes[i];
    if (b === 0x5c) out += "\\\\"; // \
    else if (b === 0x28) out += "\\("; // (
    else if (b === 0x29) out += "\\)"; // )
    else if (b < 0x20 || b >= 0x7f) {
      out += `\\${b.toString(8).padStart(3, "0")}`;
    } else {
      out += String.fromCharCode(b);
    }
  }
  return out;
}

/**
 * Convert an SVG string into clean `%!PS-Adobe-3.0 EPSF-3.0` vector PostScript with
 * exact `%%HiResBoundingBox` and optional CMYK color separation.
 */
export function buildEpsFromSvg(
  svgText: string,
  widthMm: number,
  heightMm: number,
  opts: EpsExportOptions = {},
): string {
  const colorSpace = opts.colorSpace ?? "rgb";
  const wMm = clamp(Number.isFinite(widthMm) ? widthMm : 100, 1, MAX_ARTBOARD_MM);
  const hMm = clamp(Number.isFinite(heightMm) ? heightMm : 100, 1, MAX_ARTBOARD_MM);
  const wPt = wMm * MM_TO_PT;
  const hPt = hMm * MM_TO_PT;

  // Determine SVG viewBox -> PostScript pt coordinate mapping
  const svgOpen = /<svg\b([^>]*)>/i.exec(svgText);
  const svgAttrs = svgOpen ? parseAttributes(svgOpen[1]) : {};
  let vbX = 0;
  let vbY = 0;
  let vbW = wMm;
  let vbH = hMm;
  if (svgAttrs.viewBox) {
    const parts = svgAttrs.viewBox.trim().split(/[\s,]+/).map(Number);
    if (parts.length === 4 && parts.every(Number.isFinite) && parts[2] > 0 && parts[3] > 0) {
      [vbX, vbY, vbW, vbH] = parts;
    }
  }
  const scaleX = wPt / vbW;
  const scaleY = hPt / vbH;
  const uniformScale = (scaleX + scaleY) / 2;

  const toPs = (xSvg: number, ySvg: number): [number, number] => [
    (xSvg - vbX) * scaleX,
    hPt - (ySvg - vbY) * scaleY,
  ];

  const colorCmd = (rgb: [number, number, number]): string => {
    if (colorSpace === "cmyk") {
      const [c, m, y, k] = rgbToCmyk(rgb[0], rgb[1], rgb[2]);
      return `${fmt(c, 4)} ${fmt(m, 4)} ${fmt(y, 4)} ${fmt(k, 4)} setcmykcolor`;
    }
    return `${fmt(rgb[0], 4)} ${fmt(rgb[1], 4)} ${fmt(rgb[2], 4)} setrgbcolor`;
  };

  const lines: string[] = [
    "%!PS-Adobe-3.0 EPSF-3.0",
    `%%Creator: ${sanitizeDsc(opts.creator ?? "FigSmith Web Studio") || "FigSmith Web Studio"}`,
    `%%Title: ${sanitizeDsc(opts.title ?? "FigSmith Figure") || "FigSmith Figure"}`,
    `%%BoundingBox: 0 0 ${Math.ceil(wPt)} ${Math.ceil(hPt)}`,
    `%%HiResBoundingBox: 0.0000 0.0000 ${fmt(wPt, 4)} ${fmt(hPt, 4)}`,
    "%%LanguageLevel: 2",
    "%%DocumentData: Clean7Bit",
    `%%DocumentProcessColors: ${colorSpace === "cmyk" ? "Cyan Magenta Yellow Black" : "(atend)"}`,
    "%%EndComments",
    "gsave",
  ];

  // Strip <defs>, <metadata>, <style>, <title>, comments so we only paint visible geometry
  const cleanedSvg = svgText
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/<(defs|metadata|style|title|desc)\b[\s\S]*?<\/\1>/gi, "");

  const stateStack: SvgInheritState[] = [
    {
      mat: [1, 0, 0, 1, 0, 0],
      fill: "#000000",
      stroke: "none",
      strokeWidth: 1 / uniformScale,
      lineCap: "butt",
      lineJoin: "miter",
      dash: "",
      fontSize: 8 / uniformScale,
    },
  ];

  const emitPath = (cmds: PsPathCmd[], st: SvgInheritState) => {
    if (cmds.length === 0) return;
    const fillRgb = parseCssColorToRgb(st.fill);
    const strokeRgb = parseCssColorToRgb(st.stroke);
    if (!fillRgb && !strokeRgb) return;

    lines.push("newpath");
    for (const c of cmds) {
      if (c[0] === "M" || c[0] === "L") {
        const [sx, sy] = applyMat(st.mat, c[1], c[2]);
        const [px, py] = toPs(sx, sy);
        lines.push(`${fmt(px)} ${fmt(py)} ${c[0] === "M" ? "moveto" : "lineto"}`);
      } else if (c[0] === "C") {
        const [s1x, s1y] = applyMat(st.mat, c[1], c[2]);
        const [s2x, s2y] = applyMat(st.mat, c[3], c[4]);
        const [s3x, s3y] = applyMat(st.mat, c[5], c[6]);
        const [p1x, p1y] = toPs(s1x, s1y);
        const [p2x, p2y] = toPs(s2x, s2y);
        const [p3x, p3y] = toPs(s3x, s3y);
        lines.push(`${fmt(p1x)} ${fmt(p1y)} ${fmt(p2x)} ${fmt(p2y)} ${fmt(p3x)} ${fmt(p3y)} curveto`);
      } else if (c[0] === "Z") {
        lines.push("closepath");
      }
    }

    const emitStrokeStyle = () => {
      const matScale = Math.hypot(st.mat[0], st.mat[1]) || 1;
      const lwPt = Math.max(0.1, st.strokeWidth * matScale * uniformScale);
      lines.push(`${fmt(lwPt, 3)} setlinewidth`);
      const cap = st.lineCap === "round" ? 1 : st.lineCap === "square" ? 2 : 0;
      const join = st.lineJoin === "round" ? 1 : st.lineJoin === "bevel" ? 2 : 0;
      lines.push(`${cap} setlinecap ${join} setlinejoin`);
      if (st.dash && st.dash !== "none") {
        const parts = st.dash
          .trim()
          .split(/[\s,]+/)
          .map((n) => Number(n) * matScale * uniformScale)
          .filter((n) => Number.isFinite(n) && n > 0);
        if (parts.length > 0) {
          lines.push(`[${parts.map((n) => fmt(n, 3)).join(" ")}] 0 setdash`);
        }
      } else {
        lines.push("[] 0 setdash");
      }
    };

    if (fillRgb && strokeRgb) {
      lines.push("gsave");
      lines.push(colorCmd(fillRgb));
      lines.push("fill");
      lines.push("grestore");
      lines.push(colorCmd(strokeRgb));
      emitStrokeStyle();
      lines.push("stroke");
    } else if (fillRgb) {
      lines.push(colorCmd(fillRgb));
      lines.push("fill");
    } else if (strokeRgb) {
      lines.push(colorCmd(strokeRgb));
      emitStrokeStyle();
      lines.push("stroke");
    }
  };

  // Walk SVG tags sequentially (handles <g>, </g>, <path>, <rect>, <circle>, <ellipse>, <line>, <polyline>, <polygon>, <text>)
  const tagRe = /<(\/?)([a-zA-Z][a-zA-Z0-9:-]*)\b([^>]*?)(\/?)>/g;
  let tagMatch: RegExpExecArray | null;
  while ((tagMatch = tagRe.exec(cleanedSvg)) !== null) {
    const isClose = tagMatch[1] === "/";
    const tag = tagMatch[2].toLowerCase();
    const attrStr = tagMatch[3];
    const selfClosing = tagMatch[4] === "/";

    if (isClose) {
      if (tag === "g" && stateStack.length > 1) stateStack.pop();
      continue;
    }

    const parent = stateStack[stateStack.length - 1];
    const attrs = parseAttributes(attrStr);
    const localMat = attrs.transform ? mulMat(parent.mat, parseSvgTransform(attrs.transform)) : parent.mat;
    const cur: SvgInheritState = {
      mat: localMat,
      fill: attrs.fill ?? parent.fill,
      stroke: attrs.stroke ?? parent.stroke,
      strokeWidth: attrs["stroke-width"] !== undefined ? Number(attrs["stroke-width"]) || parent.strokeWidth : parent.strokeWidth,
      lineCap: attrs["stroke-linecap"] ?? parent.lineCap,
      lineJoin: attrs["stroke-linejoin"] ?? parent.lineJoin,
      dash: attrs["stroke-dasharray"] ?? parent.dash,
      fontSize: attrs["font-size"] !== undefined ? parseFloat(attrs["font-size"]) || parent.fontSize : parent.fontSize,
    };

    if (tag === "g") {
      if (!selfClosing) stateStack.push(cur);
      continue;
    }

    if (tag === "path" && attrs.d) {
      emitPath(parseSvgPathD(attrs.d), cur);
    } else if (tag === "rect") {
      const x = Number(attrs.x ?? 0);
      const y = Number(attrs.y ?? 0);
      const w = Number(attrs.width ?? 0);
      const h = Number(attrs.height ?? 0);
      const rx = Number(attrs.rx ?? 0);
      const ry = Number(attrs.ry ?? rx);
      if (w > 0 && h > 0) emitPath(rectToPath(x, y, w, h, rx, ry), cur);
    } else if (tag === "circle") {
      const cx = Number(attrs.cx ?? 0);
      const cy = Number(attrs.cy ?? 0);
      const r = Number(attrs.r ?? 0);
      if (r > 0) emitPath(ellipseToPath(cx, cy, r, r), cur);
    } else if (tag === "ellipse") {
      const cx = Number(attrs.cx ?? 0);
      const cy = Number(attrs.cy ?? 0);
      const rx = Number(attrs.rx ?? 0);
      const ry = Number(attrs.ry ?? 0);
      if (rx > 0 && ry > 0) emitPath(ellipseToPath(cx, cy, rx, ry), cur);
    } else if (tag === "line") {
      const x1 = Number(attrs.x1 ?? 0);
      const y1 = Number(attrs.y1 ?? 0);
      const x2 = Number(attrs.x2 ?? 0);
      const y2 = Number(attrs.y2 ?? 0);
      emitPath(
        [
          ["M", x1, y1],
          ["L", x2, y2],
        ],
        { ...cur, fill: "none" },
      );
    } else if (tag === "polyline" || tag === "polygon") {
      const nums = (attrs.points ?? "")
        .trim()
        .split(/[\s,]+/)
        .filter(Boolean)
        .map(Number);
      const cmds: PsPathCmd[] = [];
      for (let i = 0; i + 1 < nums.length; i += 2) {
        cmds.push([i === 0 ? "M" : "L", nums[i], nums[i + 1]]);
      }
      if (tag === "polygon" && cmds.length >= 2) cmds.push(["Z"]);
      emitPath(cmds, cur);
    } else if (tag === "text" && !selfClosing) {
      const closeIdx = cleanedSvg.indexOf("</text>", tagRe.lastIndex);
      if (closeIdx > tagRe.lastIndex) {
        const inner = cleanedSvg.slice(tagRe.lastIndex, closeIdx).replace(/<[^>]+>/g, "").trim();
        if (inner) {
          const tx = Number(attrs.x ?? 0);
          const ty = Number(attrs.y ?? 0);
          const [sx, sy] = applyMat(cur.mat, tx, ty);
          const [px, py] = toPs(sx, sy);
          const fontPt = Math.max(4, cur.fontSize * uniformScale);
          const fillRgb = parseCssColorToRgb(cur.fill) ?? [0, 0, 0];
          lines.push(colorCmd(fillRgb));
          lines.push(`/Helvetica findfont ${fmt(fontPt, 2)} scalefont setfont`);
          lines.push(`${fmt(px)} ${fmt(py)} moveto (${escapePsString(inner)}) show`);
        }
        tagRe.lastIndex = closeIdx + 7;
      }
    }
  }

  lines.push("grestore");
  lines.push("showpage");
  lines.push("%%EOF");
  return `${lines.join("\n")}\n`;
}

// ---- 3. High-DPI JPEG (JFIF APP0 DPI Header) & Static WebP Helpers ----

/**
 * Inject or update a JFIF APP0 DPI header inside JPEG bytes (e.g., 300 or 600 DPI)
 * so journals, Photoshop, and InDesign read exact physical millimeter dimensions.
 */
export function injectJfifDpi(jpegBytes: Uint8Array, dpi: number): Uint8Array {
  if (jpegBytes.length < 2 || jpegBytes[0] !== 0xff || jpegBytes[1] !== 0xd8) {
    throw new Error("Invalid JPEG: missing SOI (FF D8) marker");
  }
  const clampedDpi = clamp(Math.round(dpi), 1, 65535);
  const dpiHi = (clampedDpi >>> 8) & 0xff;
  const dpiLo = clampedDpi & 0xff;

  // Check if JFIF APP0 already exists immediately after SOI
  if (
    jpegBytes.length >= 20 &&
    jpegBytes[2] === 0xff &&
    jpegBytes[3] === 0xe0 &&
    jpegBytes[6] === 0x4a && // J
    jpegBytes[7] === 0x46 && // F
    jpegBytes[8] === 0x49 && // I
    jpegBytes[9] === 0x46 && // F
    jpegBytes[10] === 0x00
  ) {
    const out = new Uint8Array(jpegBytes);
    out[13] = 1; // units: dots per inch
    out[14] = dpiHi;
    out[15] = dpiLo;
    out[16] = dpiHi;
    out[17] = dpiLo;
    return out;
  }

  // Insert canonical 18-byte JFIF APP0 header right after SOI
  const app0 = new Uint8Array([
    0xff, 0xe0, // APP0 marker
    0x00, 0x10, // length = 16
    0x4a, 0x46, 0x49, 0x46, 0x00, // "JFIF\0"
    0x01, 0x01, // version 1.1
    0x01, // density units = 1 (DPI)
    dpiHi, dpiLo, // Xdensity
    dpiHi, dpiLo, // Ydensity
    0x00, 0x00, // thumbnail 0x0
  ]);

  const out = new Uint8Array(jpegBytes.length + app0.length);
  out.set(jpegBytes.subarray(0, 2), 0);
  out.set(app0, 2);
  out.set(jpegBytes.subarray(2), 2 + app0.length);
  return out;
}

/** Read the JFIF APP0 DPI density header from JPEG bytes. */
export function readJfifDpi(jpegBytes: Uint8Array): { xDpi: number; yDpi: number; units: number } | null {
  if (jpegBytes.length < 20 || jpegBytes[0] !== 0xff || jpegBytes[1] !== 0xd8) return null;
  let pos = 2;
  while (pos + 4 < jpegBytes.length && jpegBytes[pos] === 0xff) {
    const marker = jpegBytes[pos + 1];
    if (marker === 0xda || marker === 0xd9) break; // SOS or EOI
    const segLen = (jpegBytes[pos + 2] << 8) | jpegBytes[pos + 3];
    if (segLen < 2 || pos + 2 + segLen > jpegBytes.length) break;
    if (
      marker === 0xe0 &&
      segLen >= 16 &&
      jpegBytes[pos + 4] === 0x4a &&
      jpegBytes[pos + 5] === 0x46 &&
      jpegBytes[pos + 6] === 0x49 &&
      jpegBytes[pos + 7] === 0x46 &&
      jpegBytes[pos + 8] === 0x00
    ) {
      const units = jpegBytes[pos + 11];
      const xDensity = (jpegBytes[pos + 12] << 8) | jpegBytes[pos + 13];
      const yDensity = (jpegBytes[pos + 14] << 8) | jpegBytes[pos + 15];
      if (units === 2) {
        return { xDpi: Math.round(xDensity * 2.54), yDpi: Math.round(yDensity * 2.54), units };
      }
      return { xDpi: xDensity, yDpi: yDensity, units };
    }
    pos += 2 + segLen;
  }
  return null;
}

async function rasterizeSvgToCanvas(
  svgText: string,
  widthMm: number,
  heightMm: number,
  dpi: number,
  backgroundHex = "#FFFFFF",
): Promise<HTMLCanvasElement> {
  if (typeof document === "undefined" || typeof Image === "undefined") {
    throw new Error("Canvas SVG rasterization requires a browser DOM environment.");
  }
  const pxW = Math.max(1, Math.round((widthMm * dpi) / 25.4));
  const pxH = Math.max(1, Math.round((heightMm * dpi) / 25.4));
  if (!Number.isFinite(pxW) || !Number.isFinite(pxH) || pxW > MAX_CANVAS_SIDE_PX || pxH > MAX_CANVAS_SIDE_PX) {
    throw new Error(`Raster canvas dimensions ${pxW}x${pxH} exceed maximum allowed ${MAX_CANVAS_SIDE_PX}x${MAX_CANVAS_SIDE_PX} px.`);
  }
  const url = URL.createObjectURL(new Blob([svgText], { type: "image/svg+xml" }));
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = pxW;
    canvas.height = pxH;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Failed to acquire 2D canvas context.");
    ctx.fillStyle = backgroundHex;
    ctx.fillRect(0, 0, pxW, pxH);
    ctx.drawImage(img, 0, 0, pxW, pxH);
    return canvas;
  } finally {
    URL.revokeObjectURL(url);
  }
}

/** Export a rendered HTMLCanvasElement to High-DPI JPEG (300/600 DPI with JFIF APP0 header). */
export async function exportCanvasToHighDpiJpeg(
  canvas: HTMLCanvasElement,
  opts: { dpi?: number; quality?: number } = {},
): Promise<Blob> {
  const dpi = opts.dpi ?? 300;
  const rawQ = opts.quality ?? 0.95;
  const quality = clamp(rawQ > 1 ? rawQ / 100 : rawQ, 0.1, 1);
  const blob = await new Promise<Blob>((resolve, reject) => {
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("JPEG canvas encoding failed"))), "image/jpeg", quality);
  });
  const bytes = new Uint8Array(await blob.arrayBuffer());
  const withDpi = injectJfifDpi(bytes, dpi);
  return new Blob([withDpi.buffer as ArrayBuffer], { type: "image/jpeg" });
}

/** Rasterize an SVG figure directly to a High-DPI JPEG (300/600 DPI) with JFIF APP0 DPI header. */
export async function exportSvgToHighDpiJpeg(
  svgText: string,
  widthMm: number,
  heightMm: number,
  opts: { dpi?: number; quality?: number; backgroundHex?: string } = {},
): Promise<Blob> {
  const dpi = opts.dpi ?? 300;
  const canvas = await rasterizeSvgToCanvas(svgText, widthMm, heightMm, dpi, opts.backgroundHex ?? "#FFFFFF");
  return exportCanvasToHighDpiJpeg(canvas, { dpi, quality: opts.quality });
}

/** Export a rendered HTMLCanvasElement to Static WebP (default q=0.92). */
export async function exportCanvasToWebp(canvas: HTMLCanvasElement, quality = 0.92): Promise<Blob> {
  const q = clamp(quality > 1 ? quality / 100 : quality, 0.1, 1);
  return new Promise<Blob>((resolve, reject) => {
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("WebP canvas encoding failed"))), "image/webp", q);
  });
}

/** Rasterize an SVG figure directly to Static WebP (default q=0.92, 300 DPI). */
export async function exportSvgToWebp(
  svgText: string,
  widthMm: number,
  heightMm: number,
  opts: { dpi?: number; quality?: number; backgroundHex?: string } = {},
): Promise<Blob> {
  const dpi = opts.dpi ?? 300;
  const canvas = await rasterizeSvgToCanvas(svgText, widthMm, heightMm, dpi, opts.backgroundHex ?? "#FFFFFF");
  return exportCanvasToWebp(canvas, opts.quality ?? 0.92);
}

// ---- 4. LaTeX / Markdown / BibTeX / Slides Bundle Generators ----

export interface LatexSnippetOptions {
  fileName: string;
  widthMm: number;
  caption: string;
  label?: string;
  journalPreset?: Preset;
  twoColumn?: boolean;
  creditsText?: string;
}

const TWO_COL_PRESETS = new Set<Preset>(["nature-2col", "science-2col", "science-3col", "cell-2col", "pnas", "elife", "nih-r01", "biorxiv"]);

function escapeLatex(s: string): string {
  return s
    .replace(/\\/g, "\\textbackslash{}")
    .replace(/([&%$#_{}])/g, "\\$1")
    .replace(/~/g, "\\textasciitilde{}")
    .replace(/\^/g, "\\textasciicircum{}");
}

function slugify(s: string): string {
  return (
    s
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "") || "figure"
  );
}

function sanitizeLatexFileName(raw: string): string {
  const cleaned = raw
    .replace(/[\r\n]/g, "")
    .replace(/[^A-Za-z0-9._/-]/g, "")
    .replace(/\.{2,}/g, ".")
    .replace(/^\/+/, "");
  return cleaned || "figure.eps";
}

function sanitizeLatexLabel(raw: string): string {
  const cleaned = raw
    .replace(/[\r\n]/g, "")
    .replace(/[^A-Za-z0-9._:/-]/g, "")
    .replace(/\.{2,}/g, ".");
  return cleaned || "fig:figure";
}

/** Generate a publication-ready LaTeX figure snippet with exact physical width in mm. */
export function buildLatexSnippet(opts: LatexSnippetOptions): string {
  const isTwoCol = opts.twoColumn ?? (opts.journalPreset ? TWO_COL_PRESETS.has(opts.journalPreset) : opts.widthMm > 110);
  const env = isTwoCol ? "figure*" : "figure";
  const safeFile = sanitizeLatexFileName(opts.fileName);
  const label = sanitizeLatexLabel(opts.label ?? `fig:${slugify(safeFile.replace(/\.[^.]+$/, ""))}`);
  const safePreset = String(opts.journalPreset ?? "custom")
    .replace(/[\r\n]+/g, " ")
    .replace(/[^A-Za-z0-9._ -]/g, "")
    .trim() || "custom";
  const widthStr = `${fmt(clamp(Number.isFinite(opts.widthMm) ? opts.widthMm : 89, 10, MAX_ARTBOARD_MM), 1)}mm`;
  const lines = [
    `% Generated by FigSmith (${safePreset} · ${widthStr})`,
    `\\begin{${env}}[t]`,
    "  \\centering",
    `  \\includegraphics[width=${widthStr}]{${safeFile}}`,
    `  \\caption{${escapeLatex(opts.caption)}}`,
    `  \\label{${label}}`,
    `\\end{${env}}`,
  ];
  if (opts.creditsText?.trim()) {
    lines.push(`% Attribution: ${opts.creditsText.replace(/\s+/g, " ").trim()}`);
  }
  return `${lines.join("\n")}\n`;
}

export interface MarkdownSnippetOptions {
  fileName: string;
  title: string;
  caption?: string;
  widthMm?: number;
  creditsText?: string;
}

/** Generate a clean Markdown / Quarto / BioSuite figure snippet. */
export function buildMarkdownSnippet(opts: MarkdownSnippetOptions): string {
  const alt = opts.title.replace(/[\[\]]/g, "");
  const widthHint = opts.widthMm ? `{width=${fmt(opts.widthMm, 1)}mm}` : "";
  const parts = [`![${alt}](${opts.fileName})${widthHint}`];
  if (opts.caption?.trim()) {
    parts.push("", `**${opts.title}.** ${opts.caption.trim()}`);
  }
  if (opts.creditsText?.trim()) {
    parts.push("", `*Credits: ${opts.creditsText.trim()}*`);
  }
  return `${parts.join("\n")}\n`;
}

export interface BibtexOptions {
  title?: string;
  year?: number;
  credits?: Array<Pick<Credit, "id" | "title" | "author" | "source" | "source_url" | "spdx" | "zero_attribution_eligible">>;
  includeFigSmithSoftware?: boolean;
}

function escapeBibtex(s: string): string {
  return s
    .replace(/[\r\n]+/g, " ")
    .replace(/\\/g, "\\\\")
    .replace(/([{}%])/g, "\\$1");
}

/** Generate BibTeX attribution entries for FigSmith and all non-CC0 / attributed icons in a figure. */
export function buildAttributionBibtex(opts: BibtexOptions = {}): string {
  const year = opts.year ?? new Date().getFullYear();
  const entries: string[] = [];

  if (opts.includeFigSmithSoftware !== false) {
    entries.push(
      [
        `@software{figsmith_${year},`,
        `  title        = {{FigSmith}: Publication-Grade Scientific Figure Studio},`,
        `  year         = {${year}},`,
        `  note         = {Prepared figure: ${escapeBibtex(opts.title ?? "Scientific Figure")}},`,
        `}`,
      ].join("\n"),
    );
  }

  const seenKeys = new Set<string>();
  for (const credit of opts.credits ?? []) {
    if (credit.zero_attribution_eligible) continue;
    const baseKey = `asset_${slugify(credit.id || credit.title).replace(/-/g, "_")}`;
    let key = baseKey;
    let n = 2;
    while (seenKeys.has(key)) key = `${baseKey}_${n++}`;
    seenKeys.add(key);

    entries.push(
      [
        `@misc{${key},`,
        `  author       = {${escapeBibtex(credit.author || credit.source || "Unknown")}},`,
        `  title        = {{${escapeBibtex(credit.title)}}},`,
        `  howpublished = {${escapeBibtex(credit.source)}${credit.source_url ? `, \\url{${escapeBibtex(credit.source_url)}}` : ""}},`,
        `  year         = {${year}},`,
        `  note         = {License: ${escapeBibtex(credit.spdx)}},`,
        `}`,
      ].join("\n"),
    );
  }

  return `${entries.join("\n\n")}\n`;
}

export interface SlidesBundleOptions {
  slug?: string;
  title: string;
  caption?: string;
  svgText: string;
  pngBytes: Uint8Array;
  widthMm: number;
  heightMm: number;
  journalPreset?: Preset;
  creditsText?: string;
  credits?: BibtexOptions["credits"];
  epsColorSpace?: "rgb" | "cmyk";
}

/**
 * Package a complete presentation & manuscript handoff ZIP directly in-browser:
 * `.pptx` (editable SVG + PNG + speaker notes), `.svg`, `.eps`, `.png`, `.tex`, `.md`, `references.bib`, and `ATTRIBUTION.md`.
 */
export function buildSlidesBundleZip(opts: SlidesBundleOptions): Uint8Array {
  const slug = slugify(opts.slug ?? opts.title);
  const caption = opts.caption ?? `${opts.title} (${fmt(opts.widthMm, 1)} × ${fmt(opts.heightMm, 1)} mm).`;

  const pptxBytes = buildPptxBytes({
    svgText: opts.svgText,
    pngBytes: opts.pngBytes,
    widthMm: opts.widthMm,
    heightMm: opts.heightMm,
    title: opts.title,
    creditsText: opts.creditsText,
  });

  const epsText = buildEpsFromSvg(opts.svgText, opts.widthMm, opts.heightMm, {
    colorSpace: opts.epsColorSpace ?? "rgb",
    title: opts.title,
  });

  const latexText = buildLatexSnippet({
    fileName: `${slug}.eps`,
    widthMm: opts.widthMm,
    caption,
    journalPreset: opts.journalPreset,
    creditsText: opts.creditsText,
  });

  const mdText = buildMarkdownSnippet({
    fileName: `${slug}.svg`,
    title: opts.title,
    caption,
    widthMm: opts.widthMm,
    creditsText: opts.creditsText,
  });

  const bibText = buildAttributionBibtex({
    title: opts.title,
    credits: opts.credits,
  });

  const attributionMd = [
    `# ${opts.title}`,
    "",
    `- Dimensions: ${fmt(opts.widthMm, 1)} × ${fmt(opts.heightMm, 1)} mm`,
    opts.journalPreset ? `- Journal Preset: \`${opts.journalPreset}\`` : "",
    "",
    "## Included Files",
    `- \`${slug}.pptx\` — PowerPoint 16:9 slide with embedded editable SVG + PNG fallback & speaker notes`,
    `- \`${slug}.svg\` — Editable physical-millimeter vector SVG`,
    `- \`${slug}.eps\` — Vector PostScript EPS (${(opts.epsColorSpace ?? "rgb").toUpperCase()})`,
    `- \`${slug}.png\` — High-DPI raster PNG`,
    `- \`${slug}.tex\` — LaTeX figure inclusion snippet`,
    `- \`${slug}.md\` — Markdown / Quarto snippet`,
    `- \`references.bib\` — BibTeX attribution entries`,
    "",
    "## Attribution",
    opts.creditsText?.trim() || "All elements are original or CC0 public domain.",
    "",
  ]
    .filter((l, idx, arr) => !(l === "" && arr[idx - 1] === ""))
    .join("\n");

  return buildZipStore([
    { name: `${slug}.pptx`, data: pptxBytes },
    { name: `${slug}.svg`, data: opts.svgText },
    { name: `${slug}.eps`, data: epsText },
    { name: `${slug}.png`, data: opts.pngBytes },
    { name: `${slug}.tex`, data: latexText },
    { name: `${slug}.md`, data: mdText },
    { name: "references.bib", data: bibText },
    { name: "ATTRIBUTION.md", data: attributionMd },
  ]);
}
