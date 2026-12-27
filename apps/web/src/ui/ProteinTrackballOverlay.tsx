// Interactive 3D Quaternion Trackball Overlay & PDB/mmCIF Loader for ParametricProteinNode (Track A1).
// Zero native `<select>` elements — crisp FigSmith segmented pill buttons, drag-and-drop `.pdb`/`.cif`
// loader, live quaternion drag trackball, style selector (Cartoon/Goodsell/Backbone/Dots), and
// AlphaFold pLDDT / Secondary Structure / Chain color mode buttons.
import { Atom, RotateCcw, Upload, ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { mm3, roundAway } from "../scene/canonical";
import { DEFAULT_PROTEIN_SIZE_MM } from "../scene/geometry";
import type {
  FigSmithDocV1,
  ParametricProteinNode,
  Point,
  ProteinColorMode,
  ProteinFormat,
  ProteinRenderStyle,
} from "../scene/types";
import { updateNode } from "../state/actions";
import { docStore, toast } from "../state/studio";

export type Quat = [number, number, number, number]; // [w, x, y, z]

/** Normalize a Hamilton quaternion `[w, x, y, z]` safely to unit length (falling back to identity). */
export function normalizeQuat(q: Quat): Quat {
  const len = Math.hypot(q[0], q[1], q[2], q[3]);
  if (!Number.isFinite(len) || len <= 1e-12) return [1, 0, 0, 0];
  return [
    roundAway(q[0] / len, 6),
    roundAway(q[1] / len, 6),
    roundAway(q[2] / len, 6),
    roundAway(q[3] / len, 6),
  ];
}

/** Hamilton product `a * b` of two quaternions `[w, x, y, z]`. */
export function multiplyQuat(a: Quat, b: Quat): Quat {
  return normalizeQuat([
    a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3],
    a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
    a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1],
    a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0],
  ]);
}

/** Convert a 2D trackball pointer drag `(dxPx, dyPx)` into an incremental unit rotation quaternion. */
export function trackballDeltaQuat(dxPx: number, dyPx: number, radiusPx = 44): Quat {
  if (!Number.isFinite(dxPx) || !Number.isFinite(dyPx) || (Math.abs(dxPx) < 1e-6 && Math.abs(dyPx) < 1e-6)) {
    return [1, 0, 0, 0];
  }
  const r = Math.max(10, radiusPx);
  const angle = Math.hypot(dxPx, dyPx) / r;
  // Dragging right rotates around +Y; dragging down rotates around +X
  const ax = dyPx / Math.hypot(dxPx, dyPx);
  const ay = dxPx / Math.hypot(dxPx, dyPx);
  const half = angle * 0.5;
  const s = Math.sin(half);
  const c = Math.cos(half);
  return normalizeQuat([c, ax * s, ay * s, 0]);
}

/** Detect PDB vs mmCIF format from file extension or content header. */
export function detectProteinFormat(fileName: string | undefined, content: string): ProteinFormat {
  if (fileName && /\.(?:cif|mmcif)$/i.test(fileName)) return "mmcif";
  if (/^\s*data_/m.test(content) || content.includes("_atom_site.")) return "mmcif";
  return "pdb";
}

/** Build a schema-valid `ParametricProteinNode` from raw `.pdb` or `.cif` text. */
export function createProteinNodeFromText(
  doc: FigSmithDocV1,
  pdbOrCif: string,
  opts: {
    id?: string;
    name?: string;
    fileName?: string;
    originMm?: Point;
    widthMm?: number;
    renderStyle?: ProteinRenderStyle;
    colorMode?: ProteinColorMode;
    pinnedResidues?: string[];
  } = {},
): ParametricProteinNode {
  let idx = 1;
  let id = opts.id ?? `protein_${idx}`;
  while (!opts.id && Object.hasOwn(doc.nodes, id)) {
    idx++;
    id = `protein_${idx}`;
  }
  const format = detectProteinFormat(opts.fileName, pdbOrCif);
  const size = mm3(Math.max(10, opts.widthMm ?? DEFAULT_PROTEIN_SIZE_MM));
  const origin: Point = opts.originMm
    ? [mm3(opts.originMm[0]), mm3(opts.originMm[1])]
    : [mm3(Math.max(4, (doc.artboard.widthMm - size) * 0.5)), mm3(Math.max(4, (doc.artboard.heightMm - size) * 0.5))];
  const cleanName =
    opts.name ??
    (opts.fileName ? opts.fileName.replace(/\.(?:pdb|ent|cif|mmcif)$/i, "") : "3D Protein Structure");

  const node: ParametricProteinNode = {
    id,
    name: cleanName,
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: origin,
    rotationDeg: 0,
    scale: 1,
    type: "parametric_protein",
    pdbOrCif,
    widthMm: size,
    heightMm: size,
    format,
    renderStyle: opts.renderStyle ?? "cartoon_ribbon",
    colorMode: opts.colorMode ?? "secondary_structure",
    cameraQuat: [1, 0, 0, 0],
    zoom: 1,
  };
  if (opts.pinnedResidues && opts.pinnedResidues.length > 0) {
    node.pinnedResidues = opts.pinnedResidues;
  }
  return node;
}

export const PROTEIN_STYLE_OPTIONS: readonly { id: ProteinRenderStyle; label: string }[] = [
  { id: "cartoon_ribbon", label: "Cartoon" },
  { id: "goodsell_silhouette", label: "Goodsell" },
  { id: "backbone_tube", label: "Backbone" },
  { id: "surface_dots", label: "Dots" },
];

export const PROTEIN_COLOR_OPTIONS: readonly { id: ProteinColorMode; label: string }[] = [
  { id: "alphafold_plddt", label: "pLDDT" },
  { id: "secondary_structure", label: "2° Struct" },
  { id: "chain", label: "Chain" },
  { id: "hydrophobicity", label: "Hydro" },
  { id: "monochrome", label: "Mono" },
];

export interface ProteinTrackballOverlayProps {
  node: ParametricProteinNode;
  onUpdateNode?: (patch: Partial<ParametricProteinNode>, label?: string) => void;
}

export function ProteinTrackballOverlay({ node, onUpdateNode }: ProteinTrackballOverlayProps) {
  const [dragging, setDragging] = useState(false);
  const [dropActive, setDropActive] = useState(false);
  const [residueDraft, setResidueDraft] = useState("");
  const dragStartRef = useRef<{ x: number; y: number; startQuat: Quat } | null>(null);
  const liveQuatRef = useRef<Quat>(node.cameraQuat ?? [1, 0, 0, 0]);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const activeStyle: ProteinRenderStyle = node.renderStyle ?? "cartoon_ribbon";
  const activeColor: ProteinColorMode = node.colorMode ?? "secondary_structure";
  const activeQuat: Quat = node.cameraQuat ?? [1, 0, 0, 0];
  const activeZoom = node.zoom ?? 1;

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || !dragStartRef.current) return;
      e.preventDefault();
      e.stopPropagation();
      dragStartRef.current = null;
      setDragging(false);
      docStore.preview(null);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      dragStartRef.current = null;
      docStore.preview(null);
    };
  }, []);

  const commitPatch = (patch: Partial<ParametricProteinNode>, label: string) => {
    if (onUpdateNode) {
      onUpdateNode(patch, label);
    } else {
      const merged: Record<string, unknown> = { ...node };
      for (const [k, v] of Object.entries(patch)) {
        if (v === undefined) delete merged[k];
        else merged[k] = v;
      }
      updateNode(merged as unknown as ParametricProteinNode, label);
    }
  };

  const loadProteinFile = async (file: File) => {
    if (!/\.(?:pdb|ent|cif|mmcif)$/i.test(file.name)) {
      toast("Drop a .pdb or .cif / .mmcif structure file.", "warn");
      return;
    }
    if (file.size > 16_000_000) {
      toast("Structure file exceeds the 16 MB limit.", "error");
      return;
    }
    const text = await file.text();
    if (!text.trim()) {
      toast("Structure file is empty.", "warn");
      return;
    }
    if (text.length > 16_000_000) {
      toast("Structure file exceeds the 16 MB limit.", "error");
      return;
    }
    const format = detectProteinFormat(file.name, text);
    commitPatch(
      {
        pdbOrCif: text,
        format,
        name: file.name.replace(/\.(?:pdb|ent|cif|mmcif)$/i, ""),
        cameraQuat: [1, 0, 0, 0],
      },
      `Load ${file.name}`,
    );
    toast(`Loaded ${file.name} (${format.toUpperCase()}).`);
  };

  const onBallPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    e.stopPropagation();
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    const startQuat = normalizeQuat(activeQuat);
    dragStartRef.current = { x: e.clientX, y: e.clientY, startQuat };
    liveQuatRef.current = startQuat;
    setDragging(true);
  };

  const onBallPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const st = dragStartRef.current;
    if (!st) return;
    e.stopPropagation();
    const dx = e.clientX - st.x;
    const dy = e.clientY - st.y;
    const delta = trackballDeltaQuat(dx, dy, 38);
    const nextQ = multiplyQuat(delta, st.startQuat);
    liveQuatRef.current = nextQ;
    if (onUpdateNode) {
      onUpdateNode({ cameraQuat: nextQ }, "Rotate protein");
    } else {
      docStore.preview([{ op: "put", node: { ...node, cameraQuat: nextQ } }]);
    }
  };

  const onBallPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragStartRef.current) return;
    e.stopPropagation();
    try {
      e.currentTarget.releasePointerCapture(e.pointerId);
    } catch {
      /* ignore */
    }
    dragStartRef.current = null;
    setDragging(false);
    commitPatch({ cameraQuat: liveQuatRef.current }, "Rotate 3D protein");
  };

  const adjustZoom = (factor: number) => {
    const nextZoom = roundAway(Math.max(0.25, Math.min(4.0, activeZoom * factor)), 3);
    commitPatch({ zoom: nextZoom }, "Zoom 3D protein");
  };

  const addPinnedResidue = () => {
    const clean = residueDraft.trim().toUpperCase();
    if (!clean) return;
    const existing = node.pinnedResidues ?? [];
    if (!existing.includes(clean)) {
      commitPatch({ pinnedResidues: [...existing, clean] }, `Pin residue ${clean}`);
    }
    setResidueDraft("");
  };

  return (
    <aside
      role="region"
      aria-label="3D Protein Trackball Controls"
      data-testid="protein-trackball-overlay"
      onPointerDown={(e) => e.stopPropagation()}
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes("Files")) {
          e.preventDefault();
          e.stopPropagation();
          setDropActive(true);
        }
      }}
      onDragLeave={() => setDropActive(false)}
      onDrop={(e) => {
        e.preventDefault();
        e.stopPropagation();
        setDropActive(false);
        const file = e.dataTransfer.files?.[0];
        if (file) void loadProteinFile(file);
      }}
      style={{
        position: "absolute",
        right: 14,
        bottom: 14,
        zIndex: 23,
        width: 274,
        background: "var(--panel)",
        color: "var(--text)",
        border: dropActive ? "1.5px solid var(--accent)" : "1px solid var(--rim)",
        borderRadius: 12,
        boxShadow: "var(--shadow)",
        padding: "10px 12px",
        display: "flex",
        flexDirection: "column",
        gap: 9,
        fontFamily: "var(--ui)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
        <Atom size={14} style={{ color: "var(--accent)" }} aria-hidden="true" />
        <strong className="truncate" style={{ fontSize: 12, flex: 1 }}>
          {node.name}
        </strong>
        <span className="tag mono" style={{ fontSize: 10 }}>
          {(node.format ?? "pdb").toUpperCase()}
        </span>
      </div>

      {/* Interactive 3D Quaternion Trackball + Zoom + File Drop */}
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <div
          role="application"
          aria-label="3D quaternion trackball — drag to rotate structure"
          data-testid="protein-trackball-pad"
          onPointerDown={onBallPointerDown}
          onPointerMove={onBallPointerMove}
          onPointerUp={onBallPointerUp}
          onPointerCancel={onBallPointerUp}
          style={{
            width: 72,
            height: 72,
            borderRadius: "50%",
            border: dragging ? "2px solid var(--accent)" : "1.5px solid var(--rim)",
            background:
              "radial-gradient(circle at 32% 28%, rgba(255,255,255,0.18), rgba(15,23,42,0.55))",
            cursor: dragging ? "grabbing" : "grab",
            position: "relative",
            flexShrink: 0,
            userSelect: "none",
            touchAction: "none",
          }}
        >
          <svg width={72} height={72} viewBox="0 0 72 72" aria-hidden="true">
            <ellipse cx={36} cy={36} rx={26} ry={10} fill="none" stroke="rgba(148,163,184,0.45)" strokeWidth={1} />
            <ellipse cx={36} cy={36} rx={10} ry={26} fill="none" stroke="rgba(148,163,184,0.45)" strokeWidth={1} />
            <circle
              cx={36 + activeQuat[2] * 20}
              cy={36 + activeQuat[1] * 20}
              r={4}
              fill="var(--accent)"
              stroke="#FFFFFF"
              strokeWidth={1.2}
            />
          </svg>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 5, flex: 1, minWidth: 0 }}>
          <span className="mono muted" style={{ fontSize: 10 }}>
            q=[{activeQuat.map((v) => v.toFixed(2)).join(",")}]
          </span>
          <div style={{ display: "flex", gap: 4 }}>
            <button
              type="button"
              className="secondary xs"
              aria-label="Zoom out protein"
              data-testid="protein-zoom-out"
              onClick={() => adjustZoom(0.85)}
            >
              <ZoomOut size={11} />
            </button>
            <span className="mono" style={{ fontSize: 10.5, alignSelf: "center", minWidth: 34, textAlign: "center" }}>
              {Math.round(activeZoom * 100)}%
            </span>
            <button
              type="button"
              className="secondary xs"
              aria-label="Zoom in protein"
              data-testid="protein-zoom-in"
              onClick={() => adjustZoom(1.18)}
            >
              <ZoomIn size={11} />
            </button>
            <button
              type="button"
              className="secondary xs"
              aria-label="Reset 3D view"
              data-testid="protein-reset-view"
              onClick={() => commitPatch({ cameraQuat: [1, 0, 0, 0], zoom: 1 }, "Reset 3D view")}
            >
              <RotateCcw size={11} />
            </button>
          </div>
          <button
            type="button"
            className="secondary xs"
            data-testid="protein-upload-btn"
            onClick={() => fileInputRef.current?.click()}
            style={{ justifyContent: "center" }}
          >
            <Upload size={11} />
            Drop or Load .pdb / .cif
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdb,.ent,.cif,.mmcif"
            style={{ display: "none" }}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void loadProteinFile(f);
              e.target.value = "";
            }}
          />
        </div>
      </div>

      {/* Render Style Selector (zero native <select>) */}
      <div>
        <div style={{ fontSize: 10.5, color: "var(--muted)", marginBottom: 4 }}>Render style</div>
        <div className="segment" role="radiogroup" aria-label="Protein render style" data-testid="protein-style-segment">
          {PROTEIN_STYLE_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              role="radio"
              aria-checked={activeStyle === opt.id}
              data-testid={`protein-style-${opt.id}`}
              className={activeStyle === opt.id ? "active" : ""}
              onClick={() => commitPatch({ renderStyle: opt.id }, `Protein style: ${opt.label}`)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Color Mode Selector (zero native <select>) */}
      <div>
        <div style={{ fontSize: 10.5, color: "var(--muted)", marginBottom: 4 }}>Color mode</div>
        <div
          className="segment"
          role="radiogroup"
          aria-label="Protein color mode"
          data-testid="protein-color-segment"
          style={{ flexWrap: "wrap" }}
        >
          {PROTEIN_COLOR_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              role="radio"
              aria-checked={activeColor === opt.id}
              data-testid={`protein-color-${opt.id}`}
              className={activeColor === opt.id ? "active" : ""}
              onClick={() => commitPatch({ colorMode: opt.id }, `Protein color: ${opt.label}`)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Quick Pinned Residue Anchor Port Input */}
      <div style={{ display: "flex", gap: 4 }}>
        <input
          type="text"
          value={residueDraft}
          placeholder="Pin residue (e.g. A:ARG175)"
          aria-label="Pin residue anchor"
          data-testid="protein-pin-residue-input"
          onKeyDown={(e) => {
            e.stopPropagation();
            if (e.key === "Enter") addPinnedResidue();
          }}
          onChange={(e) => setResidueDraft(e.target.value)}
          style={{
            flex: 1,
            height: 26,
            padding: "0 7px",
            borderRadius: 5,
            border: "1px solid var(--line)",
            background: "var(--lift)",
            color: "var(--text)",
            fontSize: 11,
            fontFamily: "var(--mono)",
          }}
        />
        <button
          type="button"
          className="secondary xs"
          data-testid="protein-pin-residue-btn"
          onClick={addPinnedResidue}
        >
          Pin
        </button>
      </div>
    </aside>
  );
}
