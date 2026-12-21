// Searchable In-App Interactive Field Guide (⌘/ or ?).
// 2-pane editorial modal in locked Editorial Terracotta & Warm Stone tokens.
import {
  ArrowLeft,
  ArrowRight,
  ArrowRightLeft,
  BookOpen,
  Check,
  Copy,
  Keyboard,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  GUIDE_CHAPTERS,
  ILLUSTRATOR_CHEATSHEET,
  getChapterById,
  searchAllShortcuts,
  searchGuideChapters,
  searchIllustratorCheatsheet,
  type GuideActionId,
  type GuideChapter,
  type GuideChapterId,
  type GuideIllustrationKind,
  type IllustratorRowCategory,
} from "./guidebookContent";

export type GuidebookTab = GuideChapterId | "illustrator-cheatsheet" | "all-shortcuts";

export interface GuidebookModalProps {
  open: boolean;
  initialChapter?: GuidebookTab;
  onClose: () => void;
  onAction: (actionId: GuideActionId) => void;
}

const AI_CATEGORIES: readonly { id: IllustratorRowCategory | "all"; label: string }[] = [
  { id: "all", label: "All" },
  { id: "tools", label: "Tools" },
  { id: "arrange", label: "Arrange & Edit" },
  { id: "pathfinder", label: "Pathfinder" },
  { id: "interop", label: "Interop & View" },
];

function ChapterIllustration({ kind }: { kind: GuideIllustrationKind }) {
  const frameStyle = {
    width: "100%",
    height: "auto",
    display: "block",
    borderRadius: 8,
    border: "1px solid var(--line)",
    background: "var(--well)",
  } as const;

  switch (kind) {
    case "quickstart-plate":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="Nature 2-column journal plate diagram">
          <rect x="28" y="22" width="388" height="120" rx="6" fill="var(--panel)" stroke="var(--rim)" />
          <line x1="28" y1="12" x2="416" y2="12" stroke="var(--accent)" strokeWidth="1.4" />
          <line x1="28" y1="8" x2="28" y2="16" stroke="var(--accent)" strokeWidth="1.4" />
          <line x1="416" y1="8" x2="416" y2="16" stroke="var(--accent)" strokeWidth="1.4" />
          <rect x="178" y="4" width="88" height="15" rx="3" fill="var(--well)" />
          <text x="222" y="15" textAnchor="middle" fill="var(--accent-text)" fontSize="10" fontFamily="var(--mono)" fontWeight="600">
            183.0 mm
          </text>
          {/* Panel a */}
          <rect x="40" y="34" width="124" height="96" rx="4" fill="var(--lift)" stroke="var(--line)" />
          <text x="48" y="48" fill="var(--text)" fontSize="11" fontWeight="700" fontFamily="var(--ui)">a</text>
          <path d="M54 96 C78 62, 114 62, 148 96" fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
          <circle cx="101" cy="70" r="10" fill="var(--secondary-accent)" fillOpacity="0.28" stroke="var(--secondary-accent)" strokeWidth="1.6" />
          <line x1="56" y1="116" x2="90" y2="116" stroke="var(--text)" strokeWidth="2" />
          <text x="73" y="125" textAnchor="middle" fill="var(--muted)" fontSize="8" fontFamily="var(--mono)">20 µm</text>
          {/* Panel b */}
          <rect x="174" y="34" width="110" height="96" rx="4" fill="var(--lift)" stroke="var(--line)" />
          <text x="182" y="48" fill="var(--text)" fontSize="11" fontWeight="700" fontFamily="var(--ui)">b</text>
          <rect x="190" y="92" width="14" height="24" rx="2" fill="var(--secondary-accent)" />
          <rect x="210" y="72" width="14" height="44" rx="2" fill="var(--accent)" />
          <rect x="230" y="58" width="14" height="58" rx="2" fill="var(--green)" />
          <rect x="250" y="80" width="14" height="36" rx="2" fill="var(--muted)" />
          <line x1="184" y1="116" x2="274" y2="116" stroke="var(--rim)" />
          {/* Panel c */}
          <rect x="294" y="34" width="110" height="96" rx="4" fill="var(--lift)" stroke="var(--line)" />
          <text x="302" y="48" fill="var(--text)" fontSize="11" fontWeight="700" fontFamily="var(--ui)">c</text>
          <path d="M308 106 Q334 104 348 80 T390 54" fill="none" stroke="var(--green)" strokeWidth="2.2" />
          <circle cx="322" cy="102" r="2.8" fill="var(--accent)" />
          <circle cx="348" cy="80" r="2.8" fill="var(--accent)" />
          <circle cx="372" cy="61" r="2.8" fill="var(--accent)" />
          {/* Right Audit Card */}
          <rect x="440" y="26" width="172" height="112" rx="6" fill="var(--panel)" stroke="var(--accent-border)" />
          <text x="454" y="48" fill="var(--muted)" fontSize="9.5" fontFamily="var(--mono)" letterSpacing="0.8">REVIEWER #2</text>
          <text x="454" y="72" fill="var(--green)" fontSize="18" fontWeight="700" fontFamily="var(--mono)">100 PASS</text>
          <text x="454" y="92" fill="var(--sub)" fontSize="10.5" fontFamily="var(--ui)">Nature 2-col · 7 pt Arimo</text>
          <text x="454" y="109" fill="var(--sub)" fontSize="10.5" fontFamily="var(--ui)">300 DPI · CVD ΔE OK</text>
          <rect x="454" y="118" width="84" height="12" rx="3" fill="var(--accent-soft)" />
          <text x="496" y="127" textAnchor="middle" fill="var(--accent-text)" fontSize="8.5" fontFamily="var(--mono)">Type-42 PDF</text>
        </svg>
      );

    case "vector-bezier":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="Cubic Bézier anchors, Pathfinder booleans, and millimeter rulers">
          {/* Top mm ruler */}
          <rect x="0" y="0" width="640" height="20" fill="var(--panel)" />
          <line x1="0" y1="20" x2="640" y2="20" stroke="var(--rim)" />
          {[40, 80, 120, 160, 200, 240, 280, 320, 360, 400, 440, 480, 520, 560, 600].map((x, idx) => (
            <g key={x}>
              <line x1={x} y1={idx % 2 === 0 ? 10 : 14} x2={x} y2="20" stroke="var(--muted)" strokeWidth="1" />
              {idx % 2 === 0 && (
                <text x={x + 3} y="12" fill="var(--muted)" fontSize="8" fontFamily="var(--mono)">
                  {idx * 10}
                </text>
              )}
            </g>
          ))}
          {/* Guide line */}
          <line x1="200" y1="20" x2="200" y2="164" stroke="var(--secondary-accent)" strokeDasharray="4 3" strokeOpacity="0.7" />
          {/* Cubic Bezier Path */}
          <path d="M56 124 C 102 42, 168 42, 214 96 C 254 142, 314 134, 346 66" fill="none" stroke="var(--text)" strokeWidth="2.4" />
          {/* Handle tangents */}
          <line x1="140" y1="54" x2="278" y2="132" stroke="var(--accent)" strokeWidth="1.2" />
          <circle cx="140" cy="54" r="4" fill="var(--well)" stroke="var(--accent)" strokeWidth="1.8" />
          <circle cx="278" cy="132" r="4" fill="var(--well)" stroke="var(--accent)" strokeWidth="1.8" />
          {/* Anchors */}
          <rect x="52" y="120" width="8" height="8" fill="var(--panel)" stroke="var(--accent)" strokeWidth="1.8" />
          <rect x="210" y="92" width="8" height="8" fill="var(--accent)" stroke="var(--well)" strokeWidth="1.4" />
          <rect x="342" y="62" width="8" height="8" fill="var(--panel)" stroke="var(--accent)" strokeWidth="1.8" />
          <text x="56" y="148" fill="var(--muted)" fontSize="9.5" fontFamily="var(--mono)">Pen (P) · Anchors (A) · Snap Guides (⌘R)</text>
          {/* Pathfinder Boolean preview */}
          <rect x="412" y="34" width="204" height="114" rx="6" fill="var(--panel)" stroke="var(--line)" />
          <text x="426" y="53" fill="var(--muted)" fontSize="9" fontFamily="var(--mono)" letterSpacing="0.8">PATHFINDER BOOLEANS</text>
          {/* Unite */}
          <g transform="translate(432 66)">
            <circle cx="16" cy="20" r="14" fill="var(--accent)" fillOpacity="0.28" stroke="var(--accent)" strokeWidth="1.6" />
            <circle cx="32" cy="20" r="14" fill="var(--accent)" fillOpacity="0.28" stroke="var(--accent)" strokeWidth="1.6" />
            <text x="24" y="48" textAnchor="middle" fill="var(--sub)" fontSize="9" fontFamily="var(--ui)">Unite</text>
          </g>
          {/* Subtract */}
          <g transform="translate(496 66)">
            <circle cx="16" cy="20" r="14" fill="var(--secondary-accent)" fillOpacity="0.28" stroke="var(--secondary-accent)" strokeWidth="1.6" />
            <circle cx="32" cy="20" r="14" fill="var(--panel)" stroke="var(--rim)" strokeDasharray="3 2" strokeWidth="1.3" />
            <text x="24" y="48" textAnchor="middle" fill="var(--sub)" fontSize="9" fontFamily="var(--ui)">Subtract</text>
          </g>
          {/* Intersect */}
          <g transform="translate(556 66)">
            <circle cx="14" cy="20" r="13" fill="none" stroke="var(--rim)" strokeWidth="1.2" />
            <circle cx="28" cy="20" r="13" fill="none" stroke="var(--rim)" strokeWidth="1.2" />
            <ellipse cx="21" cy="20" rx="6" ry="11" fill="var(--green)" fillOpacity="0.4" stroke="var(--green)" strokeWidth="1.4" />
            <text x="21" y="48" textAnchor="middle" fill="var(--sub)" fontSize="9" fontFamily="var(--ui)">Intersect</text>
          </g>
        </svg>
      );

    case "bio-primitives":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="Phospholipid bilayer with docked receptor, 130 degree B-DNA helix, and SBGN connectors">
          {/* Bilayer spine + lipids with exclusion gap for receptor */}
          {[42, 56, 70, 84, 98, 152, 166, 180, 194, 208].map((x) => (
            <g key={x}>
              <circle cx={x} cy="62" r="4.6" fill="var(--accent)" />
              <line x1={x - 1.6} y1="67" x2={x - 1.6} y2="82" stroke="var(--muted)" strokeWidth="1.2" />
              <line x1={x + 1.6} y1="67" x2={x + 1.6} y2="82" stroke="var(--muted)" strokeWidth="1.2" />
              <circle cx={x} cy="102" r="4.6" fill="var(--accent)" />
              <line x1={x - 1.6} y1="84" x2={x - 1.6} y2="97" stroke="var(--muted)" strokeWidth="1.2" />
              <line x1={x + 1.6} y1="84" x2={x + 1.6} y2="97" stroke="var(--muted)" strokeWidth="1.2" />
            </g>
          ))}
          {/* Docked transmembrane receptor */}
          <rect x="111" y="42" width="28" height="80" rx="12" fill="var(--secondary-accent)" fillOpacity="0.32" stroke="var(--secondary-accent)" strokeWidth="2" />
          <path d="M111 46 C111 32, 139 32, 139 46" fill="none" stroke="var(--secondary-accent)" strokeWidth="2" />
          <text x="125" y="143" textAnchor="middle" fill="var(--sub)" fontSize="9.5" fontFamily="var(--mono)">Bilayer + Docked Receptor (M)</text>

          {/* 130° B-DNA Helix */}
          <g transform="translate(264 26)">
            <path d="M12 22 C 36 22, 42 78, 66 78 C 90 78, 96 22, 120 22 C 144 22, 150 78, 174 78" fill="none" stroke="var(--secondary-accent)" strokeWidth="2.4" />
            <path d="M12 72 C 30 72, 52 22, 78 22 C 104 22, 118 72, 144 72 C 160 72, 166 48, 174 36" fill="none" stroke="var(--accent)" strokeWidth="2.4" />
            {[28, 46, 68, 92, 114, 136, 156].map((x, idx) => (
              <line key={x} x1={x} y1={idx % 2 === 0 ? 32 : 42} x2={x} y2={idx % 2 === 0 ? 68 : 60} stroke="var(--rim)" strokeWidth="1.5" />
            ))}
            <text x="94" y="117" textAnchor="middle" fill="var(--sub)" fontSize="9.5" fontFamily="var(--mono)">130° B-DNA (D)</text>
          </g>

          {/* Microplate + SBGN */}
          <g transform="translate(476 26)">
            <rect x="0" y="8" width="136" height="82" rx="6" fill="var(--panel)" stroke="var(--rim)" />
            {[0, 1, 2, 3].map((row) =>
              [0, 1, 2, 3, 4, 5].map((col) => (
                <circle
                  key={`${row}-${col}`}
                  cx={18 + col * 20}
                  cy={24 + row * 17}
                  r="5.2"
                  fill={
                    (row + col) % 4 === 0
                      ? "var(--accent)"
                      : (row + col) % 3 === 0
                        ? "var(--secondary-accent)"
                        : "var(--lift)"
                  }
                  fillOpacity={(row + col) % 4 === 0 || (row + col) % 3 === 0 ? 0.72 : 1}
                  stroke="var(--rim)"
                  strokeWidth="1"
                />
              )),
            )}
            <text x="68" y="117" textAnchor="middle" fill="var(--sub)" fontSize="9.5" fontFamily="var(--mono)">96/384-Well &amp; SBGN (L)</text>
          </g>
        </svg>
      );

    case "styles-cc0":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="Editorial Flat vs Studio 3D styles and 1-Click CC0 Zero-Attribution">
          <defs>
            <radialGradient id="fs-studio-orb" cx="35%" cy="32%" r="65%">
              <stop offset="0%" stopColor="#F4B299" />
              <stop offset="55%" stopColor="#DE7454" />
              <stop offset="100%" stopColor="#7C341F" />
            </radialGradient>
          </defs>
          {/* Editorial Flat */}
          <rect x="28" y="24" width="174" height="116" rx="6" fill="var(--panel)" stroke="var(--line)" />
          <text x="42" y="45" fill="var(--muted)" fontSize="9.5" fontFamily="var(--mono)">EDITORIAL FLAT</text>
          <circle cx="115" cy="84" r="24" fill="var(--accent-soft)" stroke="var(--accent)" strokeWidth="2.2" />
          <circle cx="115" cy="84" r="9" fill="var(--secondary-accent)" fillOpacity="0.3" stroke="var(--secondary-accent)" strokeWidth="1.6" />
          <text x="115" y="128" textAnchor="middle" fill="var(--sub)" fontSize="10" fontFamily="var(--ui)">Crisp journal strokes · CC0</text>
          {/* Studio 3D */}
          <rect x="220" y="24" width="174" height="116" rx="6" fill="var(--panel)" stroke="var(--line)" />
          <text x="234" y="45" fill="var(--muted)" fontSize="9.5" fontFamily="var(--mono)">STUDIO 3D SHADED</text>
          <circle cx="307" cy="84" r="25" fill="url(#fs-studio-orb)" />
          <ellipse cx="299" cy="75" rx="7" ry="4" fill="#FFF7F2" fillOpacity="0.45" transform="rotate(-24 299 75)" />
          <text x="307" y="128" textAnchor="middle" fill="var(--sub)" fontSize="10" fontFamily="var(--ui)">Depth-shaded models · CC0</text>
          {/* Zero-Attribution Card */}
          <rect x="414" y="24" width="198" height="116" rx="6" fill="var(--lift)" stroke="var(--accent-border)" />
          <rect x="430" y="40" width="98" height="20" rx="10" fill="var(--green)" fillOpacity="0.18" stroke="var(--green)" strokeWidth="1.2" />
          <text x="479" y="53" textAnchor="middle" fill="var(--green)" fontSize="9.5" fontFamily="var(--mono)" fontWeight="600">CC0 · PD ONLY</text>
          <text x="430" y="82" fill="var(--text)" fontSize="12" fontWeight="600" fontFamily="var(--ui)">1-Click Zero-Attribution</text>
          <text x="430" y="100" fill="var(--sub)" fontSize="10" fontFamily="var(--ui)">Admits CC0-1.0, PDM-1.0, US-Gov-PD.</text>
          <text x="430" y="116" fill="var(--muted)" fontSize="9.5" fontFamily="var(--mono)">Blocks NC / SA / ND / GPL</text>
        </svg>
      );

    case "illustrator-roundtrip":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="Adobe Illustrator to FigSmith lossless millimeter round-trip">
          {/* FigSmith side */}
          <rect x="28" y="24" width="196" height="116" rx="6" fill="var(--panel)" stroke="var(--accent-border)" />
          <text x="44" y="46" fill="var(--accent-text)" fontSize="10" fontFamily="var(--mono)" fontWeight="600">FIGSMITH STUDIO</text>
          <text x="44" y="68" fill="var(--text)" fontSize="13" fontWeight="600" fontFamily="var(--ui)">183.00 × 120.00 mm</text>
          <rect x="44" y="80" width="164" height="20" rx="4" fill="var(--lift)" />
          <text x="52" y="93" fill="var(--sub)" fontSize="9.5" fontFamily="var(--mono)">g#Layer_Panels · Arimo</text>
          <text x="44" y="122" fill="var(--muted)" fontSize="9.5" fontFamily="var(--mono)">metadata#figsmith-roundtrip</text>
          {/* Bidirectional arrows */}
          <line x1="238" y1="64" x2="394" y2="64" stroke="var(--accent)" strokeWidth="2" />
          <polygon points="402,64 392,59 392,69" fill="var(--accent)" />
          <rect x="256" y="42" width="128" height="17" rx="3" fill="var(--well)" />
          <text x="320" y="54" textAnchor="middle" fill="var(--accent-text)" fontSize="9.5" fontFamily="var(--mono)">⌘⇧C · 72 pt/in SVG</text>
          <line x1="402" y1="100" x2="246" y2="100" stroke="var(--secondary-accent)" strokeWidth="2" />
          <polygon points="238,100 248,95 248,105" fill="var(--secondary-accent)" />
          <rect x="256" y="106" width="128" height="17" rx="3" fill="var(--well)" />
          <text x="320" y="118" textAnchor="middle" fill="var(--secondary-accent)" fontSize="9.5" fontFamily="var(--mono)">.ai / .svg Import (⌘V)</text>
          {/* Illustrator side */}
          <rect x="416" y="24" width="196" height="116" rx="6" fill="var(--panel)" stroke="var(--rim)" />
          <text x="432" y="46" fill="var(--secondary-accent)" fontSize="10" fontFamily="var(--mono)" fontWeight="600">ADOBE ILLUSTRATOR</text>
          <text x="432" y="68" fill="var(--text)" fontSize="13" fontWeight="600" fontFamily="var(--ui)">183.00 × 120.00 mm</text>
          <rect x="432" y="80" width="164" height="20" rx="4" fill="var(--lift)" />
          <text x="440" y="93" fill="var(--sub)" fontSize="9.5" fontFamily="var(--mono)">100.0% physical scale</text>
          <text x="432" y="122" fill="var(--green)" fontSize="9.5" fontFamily="var(--mono)">0% 72-vs-96 DPI drift</text>
        </svg>
      );

    case "data-format-hub":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="Universal scientific data import and publication export hub">
          {/* Inputs */}
          {[
            { y: 24, title: "CSV / TSV Tables", sub: "Vector auto-plots" },
            { y: 66, title: "TIFF / PNG Blots", sub: "µm/px calibrated" },
            { y: 108, title: "BioSuite :47861", sub: "pStash · FlowCyto · SigCurve" },
          ].map((item) => (
            <g key={item.title}>
              <rect x="24" y={item.y} width="170" height="34" rx="5" fill="var(--panel)" stroke="var(--line)" />
              <text x="36" y={item.y + 15} fill="var(--text)" fontSize="10.5" fontWeight="600" fontFamily="var(--ui)">{item.title}</text>
              <text x="36" y={item.y + 27} fill="var(--muted)" fontSize="9" fontFamily="var(--mono)">{item.sub}</text>
              <line x1="194" y1={item.y + 17} x2="246" y2="82" stroke="var(--rim)" strokeWidth="1.4" />
            </g>
          ))}
          {/* Center Hub */}
          <rect x="248" y="42" width="144" height="80" rx="8" fill="var(--lift)" stroke="var(--accent-border)" strokeWidth="1.5" />
          <text x="320" y="72" textAnchor="middle" fill="var(--accent-text)" fontSize="10" fontFamily="var(--mono)" fontWeight="600">FIGSMITH HUB</text>
          <text x="320" y="92" textAnchor="middle" fill="var(--text)" fontSize="12" fontWeight="600" fontFamily="var(--ui)">Canonical Scene</text>
          <text x="320" y="108" textAnchor="middle" fill="var(--muted)" fontSize="9" fontFamily="var(--mono)">.figsmith · .figsmithz</text>
          {/* Outputs */}
          {[
            { y: 24, title: "Type-42 PDF & EPS", color: "var(--accent)" },
            { y: 66, title: "Editable PPTX & SVG", color: "var(--secondary-accent)" },
            { y: 108, title: "PLOS TIFF & CMYK JPG", color: "var(--green)" },
          ].map((out) => (
            <g key={out.title}>
              <line x1="392" y1="82" x2="444" y2={out.y + 17} stroke={out.color} strokeWidth="1.5" />
              <rect x="446" y={out.y} width="170" height="34" rx="5" fill="var(--panel)" stroke="var(--rim)" />
              <circle cx="460" cy={out.y + 17} r="4" fill={out.color} />
              <text x="472" y={out.y + 20} fill="var(--text)" fontSize="10.5" fontWeight="600" fontFamily="var(--ui)">{out.title}</text>
            </g>
          ))}
        </svg>
      );

    case "byo-ai-privacy":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="Bring Your Own AI subscription and 3 privacy tiers">
          {/* CLI providers */}
          {["Claude Code", "OpenAI Codex", "Gemini CLI", "Local Ollama"].map((name, idx) => (
            <g key={name}>
              <rect x="26" y={20 + idx * 32} width="132" height="24" rx="4" fill="var(--panel)" stroke="var(--line)" />
              <circle cx="40" cy={32 + idx * 32} r="3.5" fill={idx === 3 ? "var(--green)" : "var(--accent)"} />
              <text x="50" y={36 + idx * 32} fill="var(--text)" fontSize="10.5" fontFamily="var(--ui)">{name}</text>
              <line x1="158" y1={32 + idx * 32} x2="210" y2="82" stroke="var(--rim)" strokeWidth="1.2" />
            </g>
          ))}
          {/* Local MCP Gate */}
          <rect x="212" y="42" width="144" height="80" rx="7" fill="var(--lift)" stroke="var(--accent-border)" />
          <text x="284" y="66" textAnchor="middle" fill="var(--accent-text)" fontSize="9.5" fontFamily="var(--mono)" fontWeight="600">LOCAL MCP :47861</text>
          <text x="284" y="86" textAnchor="middle" fill="var(--text)" fontSize="12" fontWeight="600" fontFamily="var(--ui)">34 Schema Tools</text>
          <text x="284" y="105" textAnchor="middle" fill="var(--green)" fontSize="9.5" fontFamily="var(--mono)">$0 FigSmith AI fees</text>
          {/* 3 Privacy Tiers */}
          <line x1="356" y1="82" x2="394" y2="82" stroke="var(--accent)" strokeWidth="1.8" />
          {[
            { y: 22, title: "1. Open Local Default", desc: "Full local CLI access", accent: "var(--secondary-accent)" },
            { y: 64, title: "2. Metrics-Only Redaction", desc: "Strips unpublished text & media", accent: "var(--amber)" },
            { y: 106, title: "3. Air-Gapped Local Only", desc: "Strict local Ollama only", accent: "var(--green)" },
          ].map((tier) => (
            <g key={tier.title}>
              <rect x="396" y={tier.y} width="218" height="34" rx="5" fill="var(--panel)" stroke="var(--line)" />
              <rect x="396" y={tier.y} width="4" height="34" rx="2" fill={tier.accent} />
              <text x="410" y={tier.y + 14} fill="var(--text)" fontSize="10.5" fontWeight="600" fontFamily="var(--ui)">{tier.title}</text>
              <text x="410" y={tier.y + 27} fill="var(--muted)" fontSize="9" fontFamily="var(--mono)">{tier.desc}</text>
            </g>
          ))}
        </svg>
      );

    case "motion-beats":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="4-beat Motion Studio timeline with playhead and video export formats">
          {/* Time ruler */}
          <rect x="24" y="20" width="592" height="22" rx="4" fill="var(--panel)" stroke="var(--line)" />
          {[
            { x: 40, label: "00:00" },
            { x: 180, label: "00:04 · Beat 2" },
            { x: 330, label: "00:08 · Beat 3" },
            { x: 480, label: "00:12 · Beat 4" },
          ].map((t) => (
            <text key={t.label} x={t.x} y="34" fill="var(--muted)" fontSize="9" fontFamily="var(--mono)">{t.label}</text>
          ))}
          {/* 4 track lanes */}
          <rect x="24" y="50" width="142" height="18" rx="4" fill="var(--accent-soft)" stroke="var(--accent-border)" />
          <text x="34" y="62" fill="var(--accent-text)" fontSize="9.5" fontFamily="var(--mono)">Beat 1 · Enter</text>
          <rect x="148" y="74" width="166" height="18" rx="4" fill="var(--secondary-accent)" fillOpacity="0.22" stroke="var(--secondary-accent)" />
          <text x="158" y="86" fill="var(--text)" fontSize="9.5" fontFamily="var(--mono)">Beat 2 · Draw Connector</text>
          <rect x="296" y="98" width="168" height="18" rx="4" fill="var(--green)" fillOpacity="0.22" stroke="var(--green)" />
          <text x="306" y="110" fill="var(--text)" fontSize="9.5" fontFamily="var(--mono)">Beat 3 · Zoom Spotlight</text>
          <rect x="444" y="122" width="172" height="18" rx="4" fill="var(--lift)" stroke="var(--rim)" />
          <text x="454" y="134" fill="var(--sub)" fontSize="9.5" fontFamily="var(--mono)">Beat 4 · Seamless Loop</text>
          {/* Terracotta 60Hz Playhead */}
          <line x1="274" y1="18" x2="274" y2="146" stroke="var(--accent)" strokeWidth="2" />
          <polygon points="268,18 280,18 274,26" fill="var(--accent)" />
          {/* Export badge */}
          <rect x="470" y="50" width="146" height="24" rx="5" fill="var(--panel)" stroke="var(--rim)" />
          <text x="543" y="65" textAnchor="middle" fill="var(--text)" fontSize="9.5" fontFamily="var(--mono)">MP4 · WebP · GIF</text>
        </svg>
      );

    case "reviewer-export":
      return (
        <svg viewBox="0 0 640 164" style={frameStyle} role="img" aria-label="Reviewer #2 15-rule preflight score and journal export formats">
          {/* Audit list */}
          <rect x="26" y="20" width="320" height="124" rx="6" fill="var(--panel)" stroke="var(--line)" />
          <text x="42" y="42" fill="var(--muted)" fontSize="9.5" fontFamily="var(--mono)">REVIEWER #2 · 15 RULES</text>
          <text x="278" y="42" fill="var(--green)" fontSize="11" fontWeight="700" fontFamily="var(--mono)">100 PASS</text>
          {[
            { code: "FIG-001", label: "Print font floor >= 5 pt", y: 64 },
            { code: "FIG-004", label: "Viénot/Brettel CVD ΔE >= 12", y: 86 },
            { code: "FIG-009", label: "Calibrated microscopy scale bar", y: 108 },
            { code: "FIG-014", label: "PLOS-PACE LZW TIFF <= 10 MB", y: 130 },
          ].map((r) => (
            <g key={r.code}>
              <circle cx="46" cy={r.y - 3} r="4.5" fill="var(--green)" />
              <text x="58" y={r.y} fill="var(--accent-text)" fontSize="9.5" fontFamily="var(--mono)">{r.code}</text>
              <text x="116" y={r.y} fill="var(--sub)" fontSize="10.5" fontFamily="var(--ui)">{r.label}</text>
            </g>
          ))}
          {/* Arrow */}
          <line x1="354" y1="82" x2="394" y2="82" stroke="var(--accent)" strokeWidth="2" />
          <polygon points="402,82 392,77 392,87" fill="var(--accent)" />
          {/* Export Cards */}
          {[
            { x: 412, y: 22, title: "Type-42 PDF", sub: "Editable Arimo" },
            { x: 518, y: 22, title: "EPS Vector", sub: "PostScript" },
            { x: 412, y: 86, title: "Native PPTX", sub: "Editable slides" },
            { x: 518, y: 86, title: "PLOS TIFF", sub: "300/600 DPI" },
          ].map((card) => (
            <g key={card.title}>
              <rect x={card.x} y={card.y} width="98" height="54" rx="6" fill="var(--lift)" stroke="var(--rim)" />
              <text x={card.x + 10} y={card.y + 24} fill="var(--text)" fontSize="10.5" fontWeight="600" fontFamily="var(--ui)">{card.title}</text>
              <text x={card.x + 10} y={card.y + 40} fill="var(--muted)" fontSize="9" fontFamily="var(--mono)">{card.sub}</text>
            </g>
          ))}
        </svg>
      );
  }
}

export function GuidebookModal({ open, initialChapter, onClose, onAction }: GuidebookModalProps) {
  const [activeTab, setActiveTab] = useState<GuidebookTab>(initialChapter ?? "quickstart");
  const [query, setQuery] = useState("");
  const [aiCategory, setAiCategory] = useState<IllustratorRowCategory | "all">("all");
  const [copiedCode, setCopiedCode] = useState<string | null>(null);
  const searchRef = useRef<HTMLInputElement | null>(null);
  const bodyRef = useRef<HTMLDivElement | null>(null);
  const prevFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (open) {
      prevFocusRef.current = document.activeElement as HTMLElement | null;
      setActiveTab(initialChapter ?? "quickstart");
      setQuery("");
      setAiCategory("all");
      requestAnimationFrame(() => searchRef.current?.focus({ preventScroll: true }));
    }
  }, [open, initialChapter]);

  const handleClose = useCallback(() => {
    onClose();
    prevFocusRef.current?.focus?.();
  }, [onClose]);

  const matchedChapters = useMemo(() => searchGuideChapters(query), [query]);
  const matchedIllustrator = useMemo(
    () => searchIllustratorCheatsheet(query, aiCategory),
    [query, aiCategory],
  );
  const allIllustratorMatches = useMemo(() => searchIllustratorCheatsheet(query, "all"), [query]);
  const matchedShortcutGroups = useMemo(() => searchAllShortcuts(query), [query]);
  const matchedShortcutCount = useMemo(
    () => matchedShortcutGroups.reduce((sum, g) => sum + g.items.length, 0),
    [matchedShortcutGroups],
  );

  // Ordered navigable tabs for keyboard ArrowUp / ArrowDown navigation
  const visibleTabs = useMemo<GuidebookTab[]>(() => {
    const list: GuidebookTab[] = matchedChapters.map((c) => c.id);
    if (!query.trim() || allIllustratorMatches.length > 0) {
      list.push("illustrator-cheatsheet");
    }
    if (!query.trim() || matchedShortcutCount > 0) {
      list.push("all-shortcuts");
    }
    return list;
  }, [matchedChapters, query, allIllustratorMatches.length, matchedShortcutCount]);

  // If the current tab gets filtered out by search, auto-select the first matching tab
  useEffect(() => {
    if (!open || !query.trim()) return;
    if (visibleTabs.length > 0 && !visibleTabs.includes(activeTab)) {
      setActiveTab(visibleTabs[0]);
    }
  }, [open, query, visibleTabs, activeTab]);

  // Reset right-pane scroll when switching tabs
  useEffect(() => {
    if (bodyRef.current) {
      bodyRef.current.scrollTop = 0;
    }
  }, [activeTab]);

  // Keyboard handling: Escape to close, Cmd/Ctrl+F to search, ArrowUp/ArrowDown to step chapters
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        handleClose();
        return;
      }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "f") {
        e.preventDefault();
        searchRef.current?.focus();
        searchRef.current?.select();
        return;
      }
      if (
        (e.key === "ArrowDown" || e.key === "ArrowUp") &&
        visibleTabs.length > 0 &&
        document.activeElement !== bodyRef.current
      ) {
        const activeEl = document.activeElement as HTMLElement | null;
        const inSearchOrNav =
          activeEl === searchRef.current || activeEl?.getAttribute("role") === "tab";
        if (inSearchOrNav) {
          e.preventDefault();
          const idx = visibleTabs.indexOf(activeTab);
          const next =
            e.key === "ArrowDown"
              ? (idx + 1) % visibleTabs.length
              : (idx - 1 + visibleTabs.length) % visibleTabs.length;
          setActiveTab(visibleTabs[next]);
        }
      }
    };
    window.addEventListener("keydown", onKeyDown, true);
    return () => window.removeEventListener("keydown", onKeyDown, true);
  }, [open, handleClose, visibleTabs, activeTab]);

  const handleCopy = useCallback(async (code: string) => {
    try {
      await navigator.clipboard?.writeText(code);
    } catch {
      // Ignore clipboard permission errors in headless/sandbox environments
    }
    setCopiedCode(code);
    window.setTimeout(() => {
      setCopiedCode((curr) => (curr === code ? null : curr));
    }, 1600);
  }, []);

  const triggerAction = useCallback(
    (actionId: GuideActionId) => {
      handleClose();
      onAction(actionId);
    },
    [handleClose, onAction],
  );

  if (!open) return null;

  const isIllustratorTab = activeTab === "illustrator-cheatsheet";
  const isShortcutsTab = activeTab === "all-shortcuts";
  const activeChapter: GuideChapter | null =
    !isIllustratorTab && !isShortcutsTab ? getChapterById(activeTab) : null;

  const chapterIndex = activeChapter
    ? GUIDE_CHAPTERS.findIndex((c) => c.id === activeChapter.id)
    : -1;
  const prevChapter = chapterIndex > 0 ? GUIDE_CHAPTERS[chapterIndex - 1] : null;
  const nextChapter =
    chapterIndex >= 0 && chapterIndex < GUIDE_CHAPTERS.length - 1
      ? GUIDE_CHAPTERS[chapterIndex + 1]
      : null;

  return (
    <div
      className="curtain"
      onClick={handleClose}
      style={{ zIndex: 95 }}
    >
      <div
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-label="FigSmith Interactive Field Guide"
        data-modal-open="true"
        onClick={(e) => e.stopPropagation()}
        style={{
          width: "min(960px, 95vw)",
          maxWidth: 960,
          height: "min(680px, 88dvh)",
          background: "var(--panel)",
          border: "1px solid var(--rim)",
          borderRadius: 10,
          boxShadow: "var(--shadow)",
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
        }}
      >
        {/* Top Modal Header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
            padding: "12px 16px",
            borderBottom: "1px solid var(--line)",
            background: "var(--panel)",
            flex: "none",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
            <div
              style={{
                width: 28,
                height: 28,
                borderRadius: 7,
                background: "var(--accent-soft)",
                border: "1px solid var(--accent-border)",
                color: "var(--accent-text)",
                display: "grid",
                placeItems: "center",
                flexShrink: 0,
              }}
            >
              <BookOpen size={15} />
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <h3 style={{ fontSize: 14, fontWeight: 600, color: "var(--text)" }}>
                  FigSmith Field Guide
                </h3>
                <span
                  style={{
                    fontSize: 10,
                    fontFamily: "var(--mono)",
                    color: "var(--accent-text)",
                    background: "var(--accent-soft)",
                    border: "1px solid var(--accent-border)",
                    borderRadius: 99,
                    padding: "1px 7px",
                  }}
                >
                  9 Chapters
                </span>
              </div>
              <small style={{ fontSize: 11, color: "var(--muted)" }}>
                Practical workflows, Adobe Illustrator translation, and live shortcuts
              </small>
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <kbd>⌘/</kbd>
            <button
              type="button"
              aria-label="Close Field Guide"
              onClick={handleClose}
              style={{
                width: 28,
                height: 28,
                padding: 0,
                borderRadius: 6,
                border: "1px solid var(--line)",
                color: "var(--sub)",
              }}
            >
              <X size={15} />
            </button>
          </div>
        </div>

        {/* 2-Pane Body */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "268px minmax(0, 1fr)",
            flex: "1 1 auto",
            minHeight: 0,
            overflow: "hidden",
          }}
        >
          {/* Left Navigation Sidebar */}
          <aside
            style={{
              display: "flex",
              flexDirection: "column",
              minHeight: 0,
              borderRight: "1px solid var(--line)",
              background: "var(--well)",
            }}
          >
            {/* Instant Search Box */}
            <div style={{ padding: "10px 10px 8px", borderBottom: "1px solid var(--line)" }}>
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 7,
                  padding: "6px 9px",
                  borderRadius: 6,
                  background: "var(--panel)",
                  border: "1px solid var(--rim)",
                }}
              >
                <Search size={13} style={{ color: "var(--muted)", flexShrink: 0 }} />
                <input
                  ref={searchRef}
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search tools, Illustrator, EPS, CSV plots, shortcuts…"
                  aria-label="Search Field Guide"
                  style={{
                    border: "none",
                    outline: "none",
                    background: "transparent",
                    color: "var(--text)",
                    fontSize: 12,
                    width: "100%",
                  }}
                />
                {query && (
                  <button
                    type="button"
                    aria-label="Clear search"
                    onClick={() => setQuery("")}
                    style={{ padding: 2, borderRadius: 4, color: "var(--muted)" }}
                  >
                    <X size={12} />
                  </button>
                )}
              </div>
            </div>

            {/* Chapter & Reference Tab List */}
            <nav
              role="tablist"
              aria-label="Field Guide chapters"
              aria-orientation="vertical"
              className="scroll"
              style={{
                flex: "1 1 auto",
                padding: "10px 8px 14px",
                display: "flex",
                flexDirection: "column",
                gap: 2,
              }}
            >
              <div
                style={{
                  padding: "2px 8px 5px",
                  fontSize: 10,
                  fontWeight: 600,
                  letterSpacing: "0.9px",
                  textTransform: "uppercase",
                  color: "var(--muted)",
                }}
              >
                Chapters ({matchedChapters.length}/{GUIDE_CHAPTERS.length})
              </div>

              {matchedChapters.map((ch) => {
                const selected = activeTab === ch.id;
                return (
                  <button
                    key={ch.id}
                    type="button"
                    role="tab"
                    aria-selected={selected}
                    onClick={() => setActiveTab(ch.id)}
                    style={{
                      width: "100%",
                      justifyContent: "flex-start",
                      gap: 9,
                      padding: "7px 9px",
                      borderRadius: 6,
                      textAlign: "left",
                      background: selected ? "var(--accent-soft)" : "transparent",
                      border: selected
                        ? "1px solid var(--accent-border)"
                        : "1px solid transparent",
                      color: selected ? "var(--text)" : "var(--sub)",
                      fontWeight: selected ? 600 : 500,
                    }}
                  >
                    <span
                      style={{
                        fontFamily: "var(--mono)",
                        fontSize: 10,
                        color: selected ? "var(--accent-text)" : "var(--muted)",
                        flexShrink: 0,
                      }}
                    >
                      {ch.number}
                    </span>
                    <span className="truncate" style={{ fontSize: 12.5 }}>
                      {ch.shortTitle}
                    </span>
                  </button>
                );
              })}

              {matchedChapters.length === 0 && (
                <div style={{ padding: "8px 10px", fontSize: 11.5, color: "var(--muted)" }}>
                  No chapters match &ldquo;{query}&rdquo;.
                </div>
              )}

              <div
                style={{
                  marginTop: 10,
                  padding: "8px 8px 5px",
                  borderTop: "1px solid var(--line)",
                  fontSize: 10,
                  fontWeight: 600,
                  letterSpacing: "0.9px",
                  textTransform: "uppercase",
                  color: "var(--muted)",
                }}
              >
                Quick Reference
              </div>

              <button
                type="button"
                role="tab"
                aria-selected={isIllustratorTab}
                onClick={() => setActiveTab("illustrator-cheatsheet")}
                style={{
                  width: "100%",
                  justifyContent: "space-between",
                  gap: 8,
                  padding: "7px 9px",
                  borderRadius: 6,
                  background: isIllustratorTab ? "var(--accent-soft)" : "transparent",
                  border: isIllustratorTab
                    ? "1px solid var(--accent-border)"
                    : "1px solid transparent",
                  color: isIllustratorTab ? "var(--text)" : "var(--sub)",
                  fontWeight: isIllustratorTab ? 600 : 500,
                }}
              >
                <span style={{ display: "inline-flex", alignItems: "center", gap: 8, minWidth: 0 }}>
                  <ArrowRightLeft
                    size={13}
                    style={{
                      color: isIllustratorTab ? "var(--accent-text)" : "var(--muted)",
                    }}
                  />
                  <span className="truncate" style={{ fontSize: 12.5 }}>
                    Illustrator Cheatsheet
                  </span>
                </span>
                <span
                  style={{
                    fontFamily: "var(--mono)",
                    fontSize: 10,
                    color: "var(--muted)",
                  }}
                >
                  {allIllustratorMatches.length}
                </span>
              </button>

              <button
                type="button"
                role="tab"
                aria-selected={isShortcutsTab}
                onClick={() => setActiveTab("all-shortcuts")}
                style={{
                  width: "100%",
                  justifyContent: "space-between",
                  gap: 8,
                  padding: "7px 9px",
                  borderRadius: 6,
                  background: isShortcutsTab ? "var(--accent-soft)" : "transparent",
                  border: isShortcutsTab
                    ? "1px solid var(--accent-border)"
                    : "1px solid transparent",
                  color: isShortcutsTab ? "var(--text)" : "var(--sub)",
                  fontWeight: isShortcutsTab ? 600 : 500,
                }}
              >
                <span style={{ display: "inline-flex", alignItems: "center", gap: 8, minWidth: 0 }}>
                  <Keyboard
                    size={13}
                    style={{ color: isShortcutsTab ? "var(--accent-text)" : "var(--muted)" }}
                  />
                  <span className="truncate" style={{ fontSize: 12.5 }}>
                    All Shortcuts
                  </span>
                </span>
                <span
                  style={{
                    fontFamily: "var(--mono)",
                    fontSize: 10,
                    color: "var(--muted)",
                  }}
                >
                  {matchedShortcutCount}
                </span>
              </button>
            </nav>
          </aside>

          {/* Right Reading Pane */}
          <section
            ref={bodyRef}
            className="scroll"
            role="tabpanel"
            tabIndex={0}
            style={{
              padding: "20px 24px 24px",
              display: "flex",
              flexDirection: "column",
              gap: 18,
              background: "var(--panel)",
              outline: "none",
            }}
          >
            {activeChapter && (
              <>
                {/* Chapter Hero Header */}
                <div
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    justifyContent: "space-between",
                    gap: 14,
                    flexWrap: "wrap",
                  }}
                >
                  <div style={{ flex: "1 1 360px", minWidth: 0 }}>
                    <div
                      style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 8,
                        marginBottom: 6,
                      }}
                    >
                      <span
                        style={{
                          fontFamily: "var(--mono)",
                          fontSize: 10.5,
                          fontWeight: 600,
                          color: "var(--accent-text)",
                          letterSpacing: "0.7px",
                        }}
                      >
                        CHAPTER {activeChapter.number}
                      </span>
                      <span style={{ color: "var(--muted)", fontSize: 11 }}>·</span>
                      <span style={{ color: "var(--muted)", fontSize: 11 }}>
                        {activeChapter.readTimeMin} min read
                      </span>
                    </div>
                    <h2
                      style={{
                        fontSize: 18,
                        lineHeight: 1.3,
                        fontWeight: 600,
                        color: "var(--text)",
                        marginBottom: 6,
                      }}
                    >
                      {activeChapter.title}
                    </h2>
                    <p style={{ fontSize: 13, lineHeight: 1.55, color: "var(--sub)" }}>
                      {activeChapter.subtitle}
                    </p>
                  </div>

                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
                    <button
                      type="button"
                      onClick={() => triggerAction(activeChapter.action.actionId)}
                      style={{
                        background: "var(--accent)",
                        color: "#FFFFFF",
                        border: "1px solid transparent",
                        borderRadius: 6,
                        padding: "7px 12px",
                        fontSize: 12.5,
                        fontWeight: 600,
                      }}
                    >
                      <span>Try it now</span>
                      <ArrowRight size={13} />
                    </button>
                    {activeChapter.secondaryAction && (
                      <button
                        type="button"
                        onClick={() => triggerAction(activeChapter.secondaryAction!.actionId)}
                        style={{
                          background: "var(--lift)",
                          color: "var(--text)",
                          border: "1px solid var(--rim)",
                          borderRadius: 6,
                          padding: "7px 10px",
                          fontSize: 12,
                          fontWeight: 500,
                        }}
                      >
                        {activeChapter.secondaryAction.label}
                      </button>
                    )}
                  </div>
                </div>

                {/* Custom Inline Editorial SVG Mini-Diagram */}
                <ChapterIllustration kind={activeChapter.illustrationKind} />

                {/* Key Shortcuts Bar */}
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {activeChapter.shortcuts.map((s) => (
                    <div
                      key={`${s.keys}-${s.label}`}
                      style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: 6,
                        padding: "4px 9px",
                        borderRadius: 6,
                        background: "var(--lift)",
                        border: "1px solid var(--line)",
                        fontSize: 11.5,
                        color: "var(--sub)",
                      }}
                    >
                      <kbd>{s.keys}</kbd>
                      <span>{s.label}</span>
                    </div>
                  ))}
                </div>

                {/* Numbered Step Cards */}
                <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  {activeChapter.steps.map((step, idx) => (
                    <div
                      key={step.title}
                      style={{
                        padding: "13px 14px",
                        borderRadius: 8,
                        background: "var(--well)",
                        border: "1px solid var(--line)",
                        display: "flex",
                        flexDirection: "column",
                        gap: 8,
                      }}
                    >
                      <div
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          gap: 10,
                          flexWrap: "wrap",
                        }}
                      >
                        <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
                          <span
                            style={{
                              width: 22,
                              height: 22,
                              borderRadius: 6,
                              background: "var(--accent-soft)",
                              border: "1px solid var(--accent-border)",
                              color: "var(--accent-text)",
                              fontFamily: "var(--mono)",
                              fontSize: 11,
                              fontWeight: 600,
                              display: "inline-grid",
                              placeItems: "center",
                              flexShrink: 0,
                            }}
                          >
                            {idx + 1}
                          </span>
                          <strong style={{ fontSize: 13.5, color: "var(--text)" }}>
                            {step.title}
                          </strong>
                        </div>
                        {step.shortcuts && step.shortcuts.length > 0 && (
                          <div style={{ display: "flex", gap: 5 }}>
                            {step.shortcuts.map((key) => (
                              <kbd key={key}>{key}</kbd>
                            ))}
                          </div>
                        )}
                      </div>
                      <p style={{ fontSize: 12.5, lineHeight: 1.6, color: "var(--sub)", paddingLeft: 31 }}>
                        {step.body}
                      </p>
                      {step.snippet && (
                        <div style={{ paddingLeft: 31 }}>
                          <div
                            style={{
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "space-between",
                              gap: 8,
                              padding: "7px 10px",
                              borderRadius: 6,
                              background: "var(--lift)",
                              border: "1px solid var(--rim)",
                            }}
                          >
                            <div style={{ minWidth: 0 }}>
                              <div
                                style={{
                                  fontSize: 10,
                                  color: "var(--muted)",
                                  marginBottom: 2,
                                }}
                              >
                                {step.snippet.label}
                              </div>
                              <code
                                style={{
                                  fontFamily: "var(--mono)",
                                  fontSize: 11.5,
                                  color: "var(--text)",
                                  wordBreak: "break-all",
                                }}
                              >
                                {step.snippet.code}
                              </code>
                            </div>
                            <button
                              type="button"
                              onClick={() => void handleCopy(step.snippet!.code)}
                              style={{
                                padding: "5px 8px",
                                borderRadius: 5,
                                border: "1px solid var(--rim)",
                                background: "var(--panel)",
                                color:
                                  copiedCode === step.snippet.code
                                    ? "var(--green)"
                                    : "var(--sub)",
                                fontSize: 11,
                                flexShrink: 0,
                              }}
                            >
                              {copiedCode === step.snippet.code ? (
                                <>
                                  <Check size={12} />
                                  Copied
                                </>
                              ) : (
                                <>
                                  <Copy size={12} />
                                  Copy
                                </>
                              )}
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>

                {/* Pro Tips Callout */}
                <div
                  style={{
                    padding: "12px 14px",
                    borderRadius: 8,
                    background: "var(--lift)",
                    border: "1px solid var(--line)",
                    borderLeft: "3px solid var(--accent)",
                    display: "flex",
                    flexDirection: "column",
                    gap: 6,
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 6,
                      fontSize: 11,
                      fontWeight: 600,
                      letterSpacing: "0.7px",
                      textTransform: "uppercase",
                      color: "var(--accent-text)",
                    }}
                  >
                    <Sparkles size={12} />
                    Field Tips
                  </div>
                  <ul
                    style={{
                      margin: 0,
                      paddingLeft: 18,
                      display: "flex",
                      flexDirection: "column",
                      gap: 5,
                      color: "var(--sub)",
                      fontSize: 12.5,
                      lineHeight: 1.5,
                    }}
                  >
                    {activeChapter.proTips.map((tip) => (
                      <li key={tip}>{tip}</li>
                    ))}
                  </ul>
                </div>

                {/* Chapter Footer Navigation */}
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 10,
                    paddingTop: 12,
                    borderTop: "1px solid var(--line)",
                    flexWrap: "wrap",
                  }}
                >
                  <div style={{ display: "flex", gap: 8 }}>
                    <button
                      type="button"
                      disabled={!prevChapter}
                      onClick={() => prevChapter && setActiveTab(prevChapter.id)}
                      style={{
                        border: "1px solid var(--line)",
                        background: "var(--well)",
                        fontSize: 12,
                      }}
                    >
                      <ArrowLeft size={13} />
                      {prevChapter ? `${prevChapter.number} ${prevChapter.shortTitle}` : "Start"}
                    </button>
                    <button
                      type="button"
                      disabled={!nextChapter}
                      onClick={() => nextChapter && setActiveTab(nextChapter.id)}
                      style={{
                        border: "1px solid var(--line)",
                        background: "var(--well)",
                        fontSize: 12,
                      }}
                    >
                      {nextChapter ? `${nextChapter.number} ${nextChapter.shortTitle}` : "End"}
                      <ArrowRight size={13} />
                    </button>
                  </div>

                  <button
                    type="button"
                    onClick={() => triggerAction(activeChapter.action.actionId)}
                    style={{
                      background: "var(--accent-soft)",
                      color: "var(--accent-text)",
                      border: "1px solid var(--accent-border)",
                      fontSize: 12,
                      fontWeight: 600,
                    }}
                  >
                    {activeChapter.action.label}
                    <ArrowRight size={13} />
                  </button>
                </div>
              </>
            )}

            {/* Dedicated Adobe Illustrator Cheatsheet View */}
            {isIllustratorTab && (
              <>
                <div
                  style={{
                    display: "flex",
                    alignItems: "flex-start",
                    justifyContent: "space-between",
                    gap: 12,
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <div
                      style={{
                        fontFamily: "var(--mono)",
                        fontSize: 10.5,
                        fontWeight: 600,
                        color: "var(--accent-text)",
                        letterSpacing: "0.7px",
                        marginBottom: 4,
                      }}
                    >
                      TRANSITION CHEATSHEET
                    </div>
                    <h2 style={{ fontSize: 18, fontWeight: 600, color: "var(--text)", marginBottom: 4 }}>
                      Coming from Adobe Illustrator?
                    </h2>
                    <p style={{ fontSize: 12.5, color: "var(--sub)" }}>
                      Side-by-side shortcut and Pathfinder equivalents—plus lossless 72 pt/in millimeter round-trip via ⌘⇧C.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => triggerAction("import-file")}
                    style={{
                      background: "var(--accent)",
                      color: "#FFFFFF",
                      fontSize: 12,
                      fontWeight: 600,
                      padding: "7px 11px",
                    }}
                  >
                    Import .ai / .svg
                    <ArrowRight size={13} />
                  </button>
                </div>

                {/* Category Filter Pills */}
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {AI_CATEGORIES.map((cat) => {
                    const active = aiCategory === cat.id;
                    return (
                      <button
                        key={cat.id}
                        type="button"
                        onClick={() => setAiCategory(cat.id)}
                        style={{
                          padding: "4px 10px",
                          fontSize: 11.5,
                          borderRadius: 99,
                          background: active ? "var(--accent-soft)" : "var(--well)",
                          border: active
                            ? "1px solid var(--accent-border)"
                            : "1px solid var(--line)",
                          color: active ? "var(--accent-text)" : "var(--sub)",
                        }}
                      >
                        {cat.label}
                      </button>
                    );
                  })}
                </div>

                {/* Translation Table */}
                <div
                  style={{
                    borderRadius: 8,
                    border: "1px solid var(--line)",
                    overflow: "hidden",
                    background: "var(--well)",
                  }}
                >
                  <table
                    style={{
                      width: "100%",
                      borderCollapse: "collapse",
                      fontSize: 12,
                      textAlign: "left",
                    }}
                  >
                    <thead>
                      <tr
                        style={{
                          background: "var(--lift)",
                          borderBottom: "1px solid var(--line)",
                          color: "var(--muted)",
                          fontSize: 10.5,
                          textTransform: "uppercase",
                          letterSpacing: "0.7px",
                        }}
                      >
                        <th style={{ padding: "8px 11px", fontWeight: 600 }}>Illustrator</th>
                        <th style={{ padding: "8px 11px", fontWeight: 600 }}>FigSmith Equivalent</th>
                        <th style={{ padding: "8px 11px", fontWeight: 600 }}>Workflow Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {matchedIllustrator.map((row) => (
                        <tr
                          key={row.id}
                          style={{ borderBottom: "1px solid var(--line)", verticalAlign: "top" }}
                        >
                          <td style={{ padding: "9px 11px", whiteSpace: "nowrap" }}>
                            <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
                              <span>
                                <kbd>{row.illustratorShortcut}</kbd>
                              </span>
                              <span style={{ color: "var(--muted)", fontSize: 11 }}>
                                {row.illustratorFeature}
                              </span>
                            </div>
                          </td>
                          <td style={{ padding: "9px 11px" }}>
                            <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
                              <span>
                                <kbd
                                  style={{
                                    color: "var(--accent-text)",
                                    boxShadow: "0 0 0 1px var(--accent-border)",
                                    background: "var(--accent-soft)",
                                  }}
                                >
                                  {row.figsmithShortcut}
                                </kbd>
                              </span>
                              <span style={{ color: "var(--text)", fontWeight: 500, fontSize: 12 }}>
                                {row.figsmithFeature}
                              </span>
                            </div>
                          </td>
                          <td style={{ padding: "9px 11px", color: "var(--sub)", lineHeight: 1.45 }}>
                            {row.notes}
                          </td>
                        </tr>
                      ))}
                      {matchedIllustrator.length === 0 && (
                        <tr>
                          <td
                            colSpan={3}
                            style={{
                              padding: "18px 12px",
                              textAlign: "center",
                              color: "var(--muted)",
                            }}
                          >
                            No Illustrator mappings match &ldquo;{query}&rdquo; in this category ({ILLUSTRATOR_CHEATSHEET.length} total).
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </>
            )}

            {/* Dedicated All Shortcuts View */}
            {isShortcutsTab && (
              <>
                <div>
                  <div
                    style={{
                      fontFamily: "var(--mono)",
                      fontSize: 10.5,
                      fontWeight: 600,
                      color: "var(--accent-text)",
                      letterSpacing: "0.7px",
                      marginBottom: 4,
                    }}
                  >
                    KEYBOARD REFERENCE
                  </div>
                  <h2 style={{ fontSize: 18, fontWeight: 600, color: "var(--text)", marginBottom: 4 }}>
                    All FigSmith Shortcuts
                  </h2>
                  <p style={{ fontSize: 12.5, color: "var(--sub)" }}>
                    ⌘ maps to Cmd on macOS and Ctrl on Windows/Linux. Press ⌘K anytime to search commands by name.
                  </p>
                </div>

                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
                    gap: 12,
                  }}
                >
                  {matchedShortcutGroups.map((group) => (
                    <div
                      key={group.id}
                      style={{
                        borderRadius: 8,
                        border: "1px solid var(--line)",
                        background: "var(--well)",
                        padding: "12px 13px",
                        display: "flex",
                        flexDirection: "column",
                        gap: 8,
                      }}
                    >
                      <h4
                        style={{
                          fontSize: 10.5,
                          letterSpacing: "0.8px",
                          color: "var(--accent-text)",
                          marginBottom: 2,
                        }}
                      >
                        {group.title}
                      </h4>
                      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                        {group.items.map((item) => (
                          <div
                            key={`${group.id}-${item.keys}-${item.label}`}
                            style={{
                              display: "flex",
                              alignItems: "center",
                              justifyContent: "space-between",
                              gap: 10,
                              fontSize: 12,
                            }}
                          >
                            <span style={{ color: "var(--sub)" }}>
                              {item.label}
                              {item.context && (
                                <span style={{ color: "var(--muted)", fontSize: 11 }}>
                                  {" "}
                                  ({item.context})
                                </span>
                              )}
                            </span>
                            <kbd>{item.keys}</kbd>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                {matchedShortcutGroups.length === 0 && (
                  <div
                    style={{
                      padding: "20px 14px",
                      borderRadius: 8,
                      border: "1px solid var(--line)",
                      textAlign: "center",
                      color: "var(--muted)",
                    }}
                  >
                    No shortcuts match &ldquo;{query}&rdquo;.
                  </div>
                )}
              </>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
