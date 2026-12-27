import { beforeEach, describe, expect, it } from "vitest";
import { creditFor } from "../catalog/catalog";
import { recolorSpec } from "../color/recolor";
import {
  buildAmbientContactShadowPaths,
  buildDisplayList,
  buildProteinSchematicOps,
  expandVariableWidthPath,
  parseSvgPathD,
  routeConnectorAuto,
} from "../render/displayList";
import { exportSvg } from "../render/exportFigure";
import { encodeCanonical, parseStrict } from "../scene/canonical";
import {
  emptyDoc,
  insertEdits,
  makeConnector,
  makeShape,
  makeText,
} from "../scene/factory";
import {
  DEFAULT_PROTEIN_SIZE_MM,
  bioTypesetRuns,
  clearProteinProjectionCache,
  localBox,
  nodePorts,
  setProteinProjectionCache,
  worldBounds,
} from "../scene/geometry";
import { canBreakApart, describeBreakApart } from "../scene/breakApart";
import { applyEdits } from "../scene/store";
import type {
  ConnectorNode,
  GroupNode,
  ParametricProteinNode,
  TextNode,
  VectorPathNode,
} from "../scene/types";
import { validateDoc, ValidationError } from "../scene/validate";
import { buildGlobalRecolorEdits, extractDocumentColors } from "../state/proActions";
import { docStore } from "../state/studio";
import { hitTest } from "../ui/interaction";
import {
  MLX_LOCAL_MODEL_PRESETS,
  MLX_LOCAL_PROVIDER_ID,
  PROVIDER_INSTALL_HINTS,
  SLASH_DOMAIN_RECIPES,
  buildMultiTurnPrompt,
  createEmptyThread,
  isLocalOnlyProvider,
  isProviderAllowedUnderPrivacy,
  parseSlashCommand,
  shouldRedactHistoryForTier,
} from "../ui/copilotChat";
import {
  proposalBranchStore,
  summarizeGhostDiffOverlay,
} from "../ui/GhostDiffOverlay";
import {
  PROTEIN_COLOR_OPTIONS,
  PROTEIN_STYLE_OPTIONS,
  createProteinNodeFromText,
  detectProteinFormat,
  multiplyQuat,
  normalizeQuat,
  trackballDeltaQuat,
} from "../ui/ProteinTrackballOverlay";
import {
  buildSpatialOverlayGeometry,
  spatialScopeStore,
} from "../ui/SpatialPromptOverlay";

const SAMPLE_PDB = [
  "HELIX    1   1 ALA A    1  ALA A    5  1                                   5",
  "ATOM      1  CA  ALA A   1       0.000   0.000   0.000  1.00 95.00           C",
  "ATOM      2  CA  LEU A   2       3.800   0.500   1.200  1.00 82.00           C",
  "ATOM      3  CA  VAL A   3       7.200  -1.100   2.500  1.00 65.00           C",
  "ATOM      4  CA  GLY A   4      10.900   1.400   0.400  1.00 40.00           C",
  "ATOM      5  CA  ARG A   5      14.500   0.200  -1.200  1.00 92.00           C",
  "END",
].join("\n");

const SAMPLE_MMCIF = [
  "data_1CRN",
  "loop_",
  "_atom_site.group_PDB",
  "_atom_site.id",
  "_atom_site.type_symbol",
  "_atom_site.label_atom_id",
  "_atom_site.label_alt_id",
  "_atom_site.label_comp_id",
  "_atom_site.label_asym_id",
  "_atom_site.label_entity_id",
  "_atom_site.label_seq_id",
  "_atom_site.pdbx_PDB_ins_code",
  "_atom_site.Cartn_x",
  "_atom_site.Cartn_y",
  "_atom_site.Cartn_z",
  "_atom_site.occupancy",
  "_atom_site.B_iso_or_equiv",
  "ATOM 1 C CA . ALA A 1 1 ? 0.0 0.0 0.0 1.0 95.0",
  "ATOM 2 C CA . VAL A 1 2 ? 3.8 1.0 0.5 1.0 78.0",
  "ATOM 3 C CA . GLY A 1 3 ? 7.5 0.0 1.2 1.0 52.0",
].join("\n");

describe("V4 Scene AST & Strict Closed-Record Validation", () => {
  it("validates and canonically round-trips all optional V4 fields", () => {
    let doc = emptyDoc("v4-schema-roundtrip", "nature-2col", 120);

    const protein: ParametricProteinNode = {
      ...createProteinNodeFromText(doc, SAMPLE_PDB, {
        id: "prot_1",
        fileName: "p53.pdb",
        originMm: [12, 12],
        widthMm: 42,
        renderStyle: "cartoon_ribbon",
        colorMode: "alphafold_plddt",
        pinnedResidues: ["A:ARG5"],
      }),
      visualRole: "focal",
      editorialShader: "ambient_contact",
    };
    doc = applyEdits(doc, insertEdits(doc, protein), creditFor);

    const s1 = { ...makeShape(doc, [70, 14], "rect", 20, 14), id: "s1", visualRole: "context" as const };
    const s2 = { ...makeShape(doc, [78, 18], "ellipse", 18, 12), id: "s2", visualRole: "support" as const };
    doc = applyEdits(doc, insertEdits(doc, s1), creditFor);
    doc = applyEdits(doc, insertEdits(doc, s2), creditFor);

    const boolGroup: GroupNode = {
      id: "grp_bool",
      name: "Boolean Union",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: ["s1", "s2"],
      panel: null,
      booleanOp: "exclude",
      visualRole: "support",
    };
    doc = applyEdits(
      doc,
      [
        { op: "put", node: boolGroup },
        {
          op: "layers",
          layers: [
            {
              ...doc.layers[0],
              roots: ["prot_1", "grp_bool"],
            },
          ],
        },
      ],
      creditFor,
    );

    const vpath: VectorPathNode = {
      id: "vp_width",
      name: "Tapered Axon",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [10, 70],
      rotationDeg: 0,
      scale: 1,
      type: "vector_path",
      anchors: [
        { x: 0, y: 0 },
        { x: 25, y: 6 },
        { x: 50, y: 0 },
      ],
      closed: false,
      fill: null,
      stroke: "#1E293B",
      strokePt: 1.0,
      widthProfile: [
        { t: 0, leftMm: 0.15, rightMm: 0.15 },
        { t: 0.5, leftMm: 1.2, rightMm: 0.8 },
        { t: 1, leftMm: 0.1, rightMm: 0.1 },
      ],
      nibAngleDeg: 35,
      editorialShader: "rim_bevel",
    };
    doc = applyEdits(doc, insertEdits(doc, vpath), creditFor);

    const bioText: TextNode = {
      ...makeText(doc, [12, 96], "TP53 mRNA", 7),
      id: "txt_bio",
      bioTypeset: true,
      speciesMode: "human",
      visualRole: "control",
    };
    doc = applyEdits(doc, insertEdits(doc, bioText), creditFor);

    const connOrtho: ConnectorNode = {
      ...makeConnector(doc, { nodeId: "prot_1", port: "A:ARG5" }, { nodeId: "grp_bool", port: "west" }, "activation", "auto_orthogonal"),
      id: "c_auto_ortho",
    };
    const connOrg: ConnectorNode = {
      ...makeConnector(doc, { nodeId: "prot_1", port: "south" }, { nodeId: "txt_bio", port: "north" }, "catalysis", "auto_organic"),
      id: "c_auto_org",
    };
    doc = applyEdits(doc, insertEdits(doc, connOrtho), creditFor);
    doc = applyEdits(doc, insertEdits(doc, connOrg), creditFor);

    const canon = encodeCanonical(validateDoc(doc));
    const roundTripped = validateDoc(parseStrict(canon));
    expect(encodeCanonical(roundTripped)).toBe(canon);

    // Geometry bounds & canonical cardinal + residue ports on ParametricProteinNode
    expect(localBox(roundTripped, roundTripped.nodes["prot_1"] as ParametricProteinNode)).toEqual({
      x: 0,
      y: 0,
      w: 42,
      h: 42,
    });
    const ports = nodePorts(roundTripped, "prot_1");
    expect(ports.map((p) => p.name)).toEqual(
      expect.arrayContaining(["north", "east", "south", "west", "A:ARG5"]),
    );
    expect(worldBounds(roundTripped, "prot_1")).toEqual({ x: 12, y: 12, w: 42, h: 42 });

    // P0-1: breakApart classification and proActions color extraction/recolor never crash on parametric_protein
    expect(canBreakApart(roundTripped, ["prot_1"])).toBe(false);
    expect(describeBreakApart(roundTripped, ["prot_1"]).eligibleIds).toEqual([]);
    expect(() => extractDocumentColors(roundTripped)).not.toThrow();
    expect(() => buildGlobalRecolorEdits(roundTripped, { "#1E293B": "#0F172A" })).not.toThrow();
  });

  it("enforces full canonical Rust wire parity (required dims, formats, quat precision, presets, backgrounds, motionHooks, species)", () => {
    // card-16x10 & card-4x5 presets, #0D1017 & transparent backgrounds, motionHooks, open studio slugs, Selector.artifactId
    let doc = emptyDoc("v4-rust-parity", "card-16x10", 112.5);
    doc.artboard.backgroundHex = "#0D1017";
    const prot: ParametricProteinNode = {
      ...createProteinNodeFromText(doc, SAMPLE_MMCIF, { id: "p_cif", fileName: "1crn.cif", widthMm: 36 }),
      format: "cif",
      cameraQuat: [0.7071067811865476, 0.7071067811865475, 0, 0], // >6 dp arbitrary finite f64
      zoom: 12.5, // in [0.05, 20]
    };
    doc = applyEdits(doc, insertEdits(doc, prot), creditFor);
    const bioTxt: TextNode = {
      ...makeText(doc, [10, 10], "Trp53 +10 uM", 7),
      id: "t_mgi",
      bioTypeset: true,
      speciesMode: "mouse_mgi",
    };
    doc = applyEdits(doc, insertEdits(doc, bioTxt), creditFor);
    doc.motionHooks = {
      p_cif: { key: "hero.protein", role: "focal_subject", originMm: [18, 18] },
    };
    doc.provenance["p_src"] = {
      selector: {
        app: "custom-lab-studio",
        file: "cryo.svg",
        kind: "plot",
        key: "p_src",
        artifactId: "art_42",
      },
      render: { preset: "card-16x10", widthMm: 40, heightMm: 30, dpi: 300, format: "svg" },
      history: [
        {
          sourceSha256: "a".repeat(64),
          rawInputSha256s: [],
          reproScriptSha256: null,
          appVersion: "1.0.0",
          modality: "plot",
          audit: null,
          media: {
            mime: "image/svg+xml",
            sha256: "b".repeat(64),
            bytes: 1024,
            nativePx: null,
            umPerPx: null,
            embeddedBarVerified: false,
          },
        },
      ],
    };
    doc = applyEdits(
      doc,
      insertEdits(doc, {
        id: "p_src",
        name: "Panel",
        visible: true,
        locked: false,
        opacity: 1,
        creditIds: [],
        originMm: [60, 10],
        rotationDeg: 0,
        scale: 1,
        type: "linked_panel",
        sourceId: "p_src",
        widthMm: 40,
        heightMm: 30,
      }),
      creditFor,
    );
    expect(() => validateDoc(doc)).not.toThrow();

    // Transparent background + card-4x5 preset also valid
    const card4x5 = emptyDoc("v4-card-4x5", "card-4x5", 150);
    card4x5.artboard.backgroundHex = "transparent";
    expect(() => validateDoc(card4x5)).not.toThrow();

    // Reject serialized projectedPaths / projectedPorts (transient cache only, Rust deny_unknown_fields parity)
    const withSerializedCache = structuredClone(doc);
    (withSerializedCache.nodes["p_cif"] as unknown as Record<string, unknown>).projectedPaths = [
      { d: "M0 0 L5 5 Z" },
    ];
    expect(() => validateDoc(withSerializedCache)).toThrow(ValidationError);

    // Reject missing widthMm / heightMm on ParametricProteinNode
    const missingDims = structuredClone(doc);
    delete (missingDims.nodes["p_cif"] as unknown as Record<string, unknown>).widthMm;
    expect(() => validateDoc(missingDims)).toThrow(ValidationError);

    // Reject illegal XML 1.0 control chars in pdbOrCif
    const badCtrl = structuredClone(doc);
    (badCtrl.nodes["p_cif"] as ParametricProteinNode).pdbOrCif = "ATOM\x07BAD";
    expect(() => validateDoc(badCtrl)).toThrow(ValidationError);

    // Reject zoom out of [0.05, 20]
    const badZoom = structuredClone(doc);
    (badZoom.nodes["p_cif"] as ParametricProteinNode).zoom = 25;
    expect(() => validateDoc(badZoom)).toThrow(ValidationError);
  });

  it("rejects unknown keys, NaN/zero quats, negative widthProfile stops, and invalid enums", () => {
    const base = emptyDoc("v4-reject");
    const validProt = createProteinNodeFromText(base, SAMPLE_PDB, { id: "p1" });

    // Unknown field on ParametricProteinNode
    const withUnknown = applyEdits(base, insertEdits(base, validProt), creditFor);
    (withUnknown.nodes["p1"] as unknown as Record<string, unknown>).bogusKey = 123;
    expect(() => validateDoc(withUnknown)).toThrow(ValidationError);

    // NaN quaternion
    const nanQuat = structuredClone(applyEdits(base, insertEdits(base, validProt), creditFor));
    (nanQuat.nodes["p1"] as ParametricProteinNode).cameraQuat = [Number.NaN, 0, 0, 0];
    expect(() => validateDoc(nanQuat)).toThrow(ValidationError);

    // Zero-norm quaternion
    const zeroQuat = structuredClone(applyEdits(base, insertEdits(base, validProt), creditFor));
    (zeroQuat.nodes["p1"] as ParametricProteinNode).cameraQuat = [0, 0, 0, 0];
    expect(() => validateDoc(zeroQuat)).toThrow(ValidationError);

    // Invalid renderStyle enum
    const badStyle = structuredClone(applyEdits(base, insertEdits(base, validProt), creditFor));
    (badStyle.nodes["p1"] as unknown as Record<string, unknown>).renderStyle = "wireframe_invalid";
    expect(() => validateDoc(badStyle)).toThrow(ValidationError);

    // Negative widthProfile width
    const negWidthDoc = applyEdits(
      base,
      insertEdits(base, {
        id: "vp1",
        name: "Bad Width",
        visible: true,
        locked: false,
        opacity: 1,
        creditIds: [],
        originMm: [0, 0],
        rotationDeg: 0,
        scale: 1,
        type: "vector_path",
        anchors: [{ x: 0, y: 0 }, { x: 10, y: 0 }],
        closed: false,
        fill: null,
        stroke: "#000000",
        strokePt: 1,
        widthProfile: [{ t: 0, leftMm: -0.5, rightMm: 0.5 }],
      } as VectorPathNode),
      creditFor,
    );
    expect(() => validateDoc(negWidthDoc)).toThrow(ValidationError);

    // Non-monotonic widthProfile t
    const unsortedWidthDoc = applyEdits(
      base,
      insertEdits(base, {
        id: "vp2",
        name: "Unsorted Width",
        visible: true,
        locked: false,
        opacity: 1,
        creditIds: [],
        originMm: [0, 0],
        rotationDeg: 0,
        scale: 1,
        type: "vector_path",
        anchors: [{ x: 0, y: 0 }, { x: 10, y: 0 }],
        closed: false,
        fill: null,
        stroke: "#000000",
        strokePt: 1,
        widthProfile: [
          { t: 0.8, leftMm: 0.5, rightMm: 0.5 },
          { t: 0.2, leftMm: 0.5, rightMm: 0.5 },
        ],
      } as VectorPathNode),
      creditFor,
    );
    expect(() => validateDoc(unsortedWidthDoc)).toThrow(ValidationError);

    // Invalid booleanOp & visualRole
    const badRoleDoc = applyEdits(base, insertEdits(base, makeShape(base, [5, 5], "rect", 10, 10)), creditFor);
    const sid = Object.keys(badRoleDoc.nodes)[0];
    (badRoleDoc.nodes[sid] as unknown as Record<string, unknown>).visualRole = "background_invalid";
    expect(() => validateDoc(badRoleDoc)).toThrow(ValidationError);
  });
});

describe("V4 Pure-Vector Rendering, Filter-Free Shadows, Protein & Auto Routing", () => {
  it("emits pure-vector 3-step AmbientContact shadow with ZERO <filter> or <feGaussianBlur> in SVG export", async () => {
    let doc = emptyDoc("v4-filter-free-shadow", "nature-1col", 60);
    const sh1 = { ...makeShape(doc, [10, 10], "rect", 24, 14), id: "rect_shadow", shadow: true };
    const sh2 = {
      ...makeShape(doc, [44, 10], "rect", 24, 14),
      id: "rect_ambient",
      editorialShader: "ambient_contact" as const,
    };
    const sh3 = {
      ...makeShape(doc, [10, 34], "rect", 24, 14),
      id: "rect_bevel",
      editorialShader: "rim_bevel" as const,
    };
    const sh4 = {
      ...makeShape(doc, [44, 34], "rect", 24, 14),
      id: "rect_stipple",
      editorialShader: "stipple" as const,
    };
    doc = applyEdits(doc, insertEdits(doc, sh1), creditFor);
    doc = applyEdits(doc, insertEdits(doc, sh2), creditFor);
    doc = applyEdits(doc, insertEdits(doc, sh3), creditFor);
    doc = applyEdits(doc, insertEdits(doc, sh4), creditFor);

    const rings = buildAmbientContactShadowPaths({ x: 0, y: 0, w: 24, h: 14 }, 2, 1.0);
    expect(rings).toHaveLength(3);
    expect(rings.map((r) => r.fillOpacity)).toEqual([0.035, 0.07, 0.12]);
    expect(rings.every((r) => r.fill === "#2E3540")).toBe(true);

    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const shadowDraws = list.filter((d) => d.op === "path" && d.dataShader === "ambient-contact-shadow");
    expect(shadowDraws).toHaveLength(6); // 3 rings for rect_shadow + 3 rings for rect_ambient

    const svg = await exportSvg(doc, list);
    expect(svg.toLowerCase()).not.toContain("<filter");
    expect(svg.toLowerCase()).not.toContain("fegaussianblur");
    expect(svg.toLowerCase()).not.toContain("fedropshadow");
    expect(svg.toLowerCase()).not.toContain("filter=");
    expect(svg).toContain('data-shader="ambient-contact-shadow"');
    expect(svg).toContain('data-shader="directional-rim-bevel"');
    expect(svg).toContain('data-shader="blue-noise-stipple"');
    expect(svg).toContain('fill="#2E3540"');
  });

  it("renders ParametricProteinNode across styles, AlphaFold pLDDT bands, quaternion rotation, and cached WASM paths", async () => {
    let doc = emptyDoc("v4-protein-render", "nature-2col", 80);
    const protBase = createProteinNodeFromText(doc, SAMPLE_PDB, {
      id: "prot_plddt",
      widthMm: DEFAULT_PROTEIN_SIZE_MM,
      renderStyle: "goodsell_silhouette",
      colorMode: "alphafold_plddt",
      pinnedResidues: ["A:ARG5"],
    });
    doc = applyEdits(doc, insertEdits(doc, protBase), creditFor);

    for (const style of ["cartoon_ribbon", "goodsell_silhouette", "backbone_tube", "surface_dots"] as const) {
      const ops = buildProteinSchematicOps({ ...protBase, renderStyle: style }, doc.theme);
      expect(ops.length).toBeGreaterThan(0);
    }

    // Rotation changes projected coordinates deterministically
    const opsA = buildProteinSchematicOps({ ...protBase, cameraQuat: [1, 0, 0, 0] }, doc.theme);
    const opsB = buildProteinSchematicOps({ ...protBase, cameraQuat: normalizeQuat([0.707, 0.707, 0, 0]) }, doc.theme);
    expect(JSON.stringify(opsA)).not.toBe(JSON.stringify(opsB));

    // Cached WASM projected SVG paths are stored in transient in-memory LRU cache (keyed by quat/zoom/style/color/size)
    const parsed = parseSvgPathD("M0 0 L10 0 C12 2 14 4 16 8 Z");
    expect(parsed.length).toBe(4);

    clearProteinProjectionCache();
    const protCached: ParametricProteinNode = {
      ...protBase,
      id: "prot_cached",
      originMm: [60, 10],
    };
    doc = applyEdits(doc, insertEdits(doc, protCached), creditFor);
    setProteinProjectionCache(protCached, {
      paths: [
        { d: "M2 2 L20 2 L20 12 L2 12 Z", fill: "#0053D6", stroke: "#1E293B", strokeWidthMm: 0.25 },
      ],
      ports: [{ id: "A:ARG5", xMm: 10, yMm: 6 }],
    });
    const cachedPorts = nodePorts(doc, "prot_cached");
    expect(cachedPorts.find((p) => p.name === "A:ARG5")?.point).toEqual([70, 16]);

    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const svg = await exportSvg(doc, list);
    expect(svg).toContain("#0053D6");
    expect(svg.toLowerCase()).not.toContain("<filter");

    // Rotating cameraQuat automatically misses the transient cache (no stale-freeze!)
    const rotatedProt: ParametricProteinNode = {
      ...protCached,
      cameraQuat: normalizeQuat([0.707, 0.707, 0, 0]),
    };
    const rotOps = buildProteinSchematicOps(rotatedProt, doc.theme);
    expect(rotOps.some((o) => o.kind === "path" && o.path.fill === "#0053D6" && o.path.path.length === 5)).toBe(false);
  });

  it("renders GroupNode.booleanOp, VectorPathNode.widthProfile, and obstacle-avoiding auto_orthogonal/auto_organic routing", async () => {
    let doc = emptyDoc("v4-geom-render", "nature-2col", 90);
    const src = { ...makeShape(doc, [10, 30], "rect", 14, 14), id: "src" };
    const obstacle = { ...makeShape(doc, [42, 26], "rect", 16, 22), id: "obs" };
    const dst = { ...makeShape(doc, [78, 30], "rect", 14, 14), id: "dst" };
    doc = applyEdits(doc, insertEdits(doc, src), creditFor);
    doc = applyEdits(doc, insertEdits(doc, obstacle), creditFor);
    doc = applyEdits(doc, insertEdits(doc, dst), creditFor);

    const cOrtho: ConnectorNode = {
      ...makeConnector(doc, { nodeId: "src", port: "east" }, { nodeId: "dst", port: "west" }, "activation", "auto_orthogonal"),
      id: "conn_ortho",
    };
    const cOrg: ConnectorNode = {
      ...makeConnector(doc, { nodeId: "src", port: "east" }, { nodeId: "dst", port: "west" }, "activation", "auto_organic"),
      id: "conn_org",
    };
    doc = applyEdits(doc, insertEdits(doc, cOrtho), creditFor);
    doc = applyEdits(doc, insertEdits(doc, cOrg), creditFor);

    const routedOrtho = routeConnectorAuto(doc, cOrtho, [24, 37], [78, 37]);
    // Must detour vertically around `obs` (y in [26, 48]) instead of cutting straight through y=37
    const orthoYs = routedOrtho.path.filter((cmd) => cmd[0] === "M" || cmd[0] === "L").map((cmd) => cmd[2] as number);
    expect(orthoYs.some((y) => y < 25 || y > 49)).toBe(true);

    // P2-1: worldBounds & hitTest use routed connectorPath (includes detoured segments!)
    const orthoBounds = worldBounds(doc, "conn_ortho")!;
    expect(orthoBounds.y < 26 || orthoBounds.y + orthoBounds.h > 48).toBe(true);
    const detourY = orthoYs.find((y) => y < 25 || y > 49)!;
    const hitDetour = hitTest(doc, [50, detourY], 2.0);
    expect(["conn_ortho", "conn_org"]).toContain(hitDetour);
    const orthoOnlyDoc = applyEdits(doc, [{ op: "remove", nodeId: "conn_org" }], creditFor);
    expect(hitTest(orthoOnlyDoc, [50, detourY], 2.0)).toBe("conn_ortho");

    const routedOrg = routeConnectorAuto(doc, cOrg, [24, 37], [78, 37]);
    expect(routedOrg.path.some((cmd) => cmd[0] === "C")).toBe(true);

    // Variable-width stroke expansion produces a closed outline polygon
    const expanded = expandVariableWidthPath(
      [["M", 0, 0], ["L", 30, 0]],
      [
        { t: 0, leftMm: 0.2, rightMm: 0.2 },
        { t: 0.5, leftMm: 1.5, rightMm: 1.5 },
        { t: 1, leftMm: 0.2, rightMm: 0.2 },
      ],
      45,
    );
    expect(expanded.length).toBeGreaterThan(10);
    expect(expanded[expanded.length - 1]).toEqual(["Z"]);

    // BooleanOp group uses booleanPathsMulti AND preserves non-path children (e.g. text)
    const g1 = { ...makeShape(doc, [10, 62], "rect", 16, 12), id: "b1" };
    const g2 = { ...makeShape(doc, [18, 66], "rect", 16, 12), id: "b2" };
    const gLbl = { ...makeText(doc, [12, 64], "Keep Label", 7), id: "b_lbl" };
    doc = applyEdits(doc, insertEdits(doc, g1), creditFor);
    doc = applyEdits(doc, insertEdits(doc, g2), creditFor);
    doc = applyEdits(doc, insertEdits(doc, gLbl), creditFor);
    const grp: GroupNode = {
      id: "g_excl",
      name: "XOR Mask",
      visible: true,
      locked: false,
      opacity: 1,
      creditIds: [],
      originMm: [0, 0],
      rotationDeg: 0,
      scale: 1,
      type: "group",
      children: ["b1", "b2", "b_lbl"],
      panel: null,
      booleanOp: "exclude",
    };
    doc = applyEdits(
      doc,
      [
        { op: "put", node: grp },
        {
          op: "layers",
          layers: [
            {
              ...doc.layers[0],
              roots: doc.layers[0].roots.filter((r) => r !== "b1" && r !== "b2" && r !== "b_lbl").concat("g_excl"),
            },
          ],
        },
      ],
      creditFor,
    );

    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    const svg = await exportSvg(doc, list);
    expect(svg).toContain('data-boolean-op="exclude"');
    expect(svg).toContain('fill-rule="evenodd"');
    expect(svg).toContain("Keep Label");
  });

  it("applies bioTypeset deterministic typography, ellipse rounded shadows, rim_bevel 135°, and hardened SVG XML escaping", async () => {
    const runs = bioTypesetRuns(
      [{ text: "TP53 mRNA Ca2+ H2O 10 uM -5", bold: false, italic: false, baseline: "normal", ink: "#000000" }],
      "human",
    );
    expect(runs.some((r) => r.text === "TP53" && r.italic)).toBe(true);
    expect(runs.some((r) => r.text === "2+" && r.baseline === "super")).toBe(true);
    expect(runs.some((r) => r.text === "2" && r.baseline === "sub")).toBe(true);
    expect(runs.some((r) => r.text.includes("µM"))).toBe(true);
    expect(runs.some((r) => r.text.includes("−"))).toBe(true);

    let doc = emptyDoc("v4-hardening", "nature-1col", 60);
    doc.artboard.backgroundHex = "transparent";
    const ell = {
      ...makeShape(doc, [10, 10], "ellipse", 20, 14),
      id: "ell_1",
      editorialShader: "ambient_contact" as const,
    };
    const bev = {
      ...makeShape(doc, [40, 10], "rect", 20, 14),
      id: "bev_1",
      editorialShader: "rim_bevel" as const,
    };
    const bioNode: TextNode = {
      ...makeText(doc, [10, 35], "BRCA1 mRNA p < 0.01", 7),
      id: "bio_1",
      bioTypeset: true,
      speciesMode: "human",
    };
    doc = applyEdits(doc, insertEdits(doc, ell), creditFor);
    doc = applyEdits(doc, insertEdits(doc, bev), creditFor);
    doc = applyEdits(doc, insertEdits(doc, bioNode), creditFor);

    const list = buildDisplayList(doc, { recolor: recolorSpec, mediaFor: () => null });
    // Ellipse ambient_contact shadow must use rounded corner radius (contains cubic curves "C", not sharp rectangle)
    const ellShadow = list.find((d) => d.op === "path" && d.id.startsWith("ell_1") && d.dataShader === "ambient-contact-shadow");
    expect(ellShadow && ellShadow.op === "path" && ellShadow.path.some((c) => c[0] === "C")).toBe(true);

    const svg = await exportSvg(doc, list, {
      embedFonts: "@font-face { font-family: 'X'; } </style><script>alert(1)</script>\x07",
    });
    // Transparent background omits paper backdrop rect
    expect(svg).not.toContain('fill="transparent"');
    // embedFonts cannot break out of <style> or emit control chars
    expect(svg).not.toContain("<script>");
    expect(svg).not.toContain("\x07");
    // bioTypeset italicized gene symbol in SVG output
    expect(svg).toContain('font-style="italic"');
  });
});

describe("V4 Pro Interactive Overlay Helpers & Stores", () => {
  beforeEach(() => {
    proposalBranchStore.discardBranch();
    spatialScopeStore.clearAll();
  });

  it("manages Shadow ProposalBranch Ghost Diff review, curtain %, hunk toggle, and 1-step atomic Undo commit", () => {
    let base = emptyDoc("v4-ghost-branch", "nature-1col", 70);
    const n1 = { ...makeShape(base, [10, 10], "rect", 14, 10), id: "n1" };
    const n2 = { ...makeShape(base, [40, 10], "rect", 14, 10), id: "n2" };
    base = applyEdits(base, insertEdits(base, n1), creditFor);
    base = applyEdits(base, insertEdits(base, n2), creditFor);
    docStore.replace(base);

    // Proposed doc: move n1, remove n2, add n3
    let proposed = applyEdits(
      base,
      [
        { op: "put", node: { ...n1, originMm: [18, 22] } },
        { op: "remove", nodeId: "n2" },
        { op: "layers", layers: [{ ...base.layers[0], roots: ["n1"] }] },
      ],
      creditFor,
    );
    const n3 = { ...makeShape(proposed, [52, 24], "ellipse", 12, 12), id: "n3" };
    proposed = applyEdits(proposed, insertEdits(proposed, n3), creditFor);

    const branch = proposalBranchStore.openProposal(base, proposed, { label: "Test Copilot Proposal" });
    const summary = summarizeGhostDiffOverlay(branch);
    expect(summary.addedCount).toBe(1);
    expect(summary.removedCount).toBe(1);
    expect(summary.modifiedCount).toBe(1);
    expect(summary.items.some((i) => i.kind === "added" && i.nodeId === "n3")).toBe(true);
    expect(summary.items.some((i) => i.kind === "removed" && i.nodeId === "n2")).toBe(true);
    expect(summary.items.some((i) => i.kind === "displaced" && i.nodeId === "n1")).toBe(true);

    // Reject removing n2 while accepting n1 move + n3 add
    proposalBranchStore.toggleHunk("remove-node:n2", false);
    proposalBranchStore.setCurtainPct(65);
    expect(proposalBranchStore.get().curtainPct).toBe(65);

    const committed = proposalBranchStore.commitActiveBranch();
    expect(committed).not.toBeNull();
    expect(docStore.doc.nodes["n2"]).toBeDefined(); // rejected removal preserved
    expect(docStore.doc.nodes["n3"]).toBeDefined(); // accepted addition applied
    expect((docStore.doc.nodes["n1"] as { originMm: [number, number] }).originMm).toEqual([18, 22]);
    expect(proposalBranchStore.get().branch).toBeNull();

    // 1 single Undo step restores the exact base document!
    expect(docStore.undo()).toBe(true);
    expect(docStore.doc.nodes["n3"]).toBeUndefined();
    expect((docStore.doc.nodes["n1"] as { originMm: [number, number] }).originMm).toEqual([10, 10]);

    // P0-4: Stale-revision guard refuses to commit if canvas changed after opening proposal
    proposalBranchStore.openProposal(docStore.doc, proposed, { label: "Stale Check" });
    docStore.commit([{ op: "title", title: "Newer User Edit" }], "User edit");
    expect(proposalBranchStore.commitActiveBranch()).toBeNull();
    expect(docStore.doc.title).toBe("Newer User Edit");

    // Switching documents auto-clears any open Ghost Diff proposal branch
    const otherDoc = emptyDoc("v4-other-tab", "nature-1col", 60);
    docStore.replace(otherDoc);
    expect(proposalBranchStore.get().branch).toBeNull();
  });

  it("computes SpatialPromptOverlay lasso scope, locked-node geometry, and @copilot comment pins", () => {
    let doc = emptyDoc("v4-spatial", "nature-2col", 80);
    const inside = { ...makeShape(doc, [10, 10], "rect", 15, 10), id: "inside_node" };
    const outside = { ...makeShape(doc, [85, 50], "rect", 15, 10), id: "outside_node" };
    doc = applyEdits(doc, insertEdits(doc, inside), creditFor);
    doc = applyEdits(doc, insertEdits(doc, outside), creditFor);

    const policy = spatialScopeStore.setRegion(doc, {
      kind: "rect",
      rect: { x: 5, y: 5, w: 30, h: 25 },
      label: "Panel A",
    });
    expect(policy.editableNodeIds).toEqual(["inside_node"]);
    expect(policy.lockedNodeIds).toEqual(["outside_node"]);

    const geom = buildSpatialOverlayGeometry(doc, policy);
    expect(geom.editableBoxes.map((b) => b.id)).toEqual(["inside_node"]);
    expect(geom.lockedBoxes.map((b) => b.id)).toEqual(["outside_node"]);

    const pin = spatialScopeStore.addPin({
      id: "pin_1",
      xMm: 16,
      yMm: 14,
      nodeId: "inside_node",
      text: "@copilot increase contrast on this receptor",
      author: "Dr. Lee",
    });
    expect(pin.mentionsCopilot).toBe(true);
    expect(pin.resolved).toBe(false);
    spatialScopeStore.togglePinResolved("pin_1");
    expect(spatialScopeStore.get().pins[0].resolved).toBe(true);
  });

  it("computes unit trackball quaternions, detects PDB/mmCIF formats, and exposes non-native style/color options", () => {
    const qDelta = trackballDeltaQuat(22, -11, 44);
    const norm = Math.hypot(qDelta[0], qDelta[1], qDelta[2], qDelta[3]);
    expect(norm).toBeCloseTo(1, 5);

    const qCombined = multiplyQuat(qDelta, [1, 0, 0, 0]);
    expect(Math.hypot(qCombined[0], qCombined[1], qCombined[2], qCombined[3])).toBeCloseTo(1, 5);
    expect(normalizeQuat([0, 0, 0, 0])).toEqual([1, 0, 0, 0]);

    expect(detectProteinFormat("1crn.cif", SAMPLE_MMCIF)).toBe("mmcif");
    expect(detectProteinFormat(undefined, SAMPLE_MMCIF)).toBe("mmcif");
    expect(detectProteinFormat("p53.pdb", SAMPLE_PDB)).toBe("pdb");

    expect(PROTEIN_STYLE_OPTIONS.map((o) => o.id)).toEqual([
      "cartoon_ribbon",
      "goodsell_silhouette",
      "backbone_tube",
      "surface_dots",
    ]);
    expect(PROTEIN_COLOR_OPTIONS.map((o) => o.id)).toContain("alphafold_plddt");
    expect(PROTEIN_COLOR_OPTIONS.map((o) => o.id)).toContain("secondary_structure");
    expect(PROTEIN_COLOR_OPTIONS.map((o) => o.id)).toContain("chain");
  });
});

describe("V4 Copilot MLX Local Provider, Slash Domain Recipes & Spatial Scope Prompting", () => {
  it("supports Apple Silicon mlx_local in AirgappedLocalOnly mode and /handoff mlx", () => {
    expect(isLocalOnlyProvider(MLX_LOCAL_PROVIDER_ID)).toBe(true);
    expect(isLocalOnlyProvider("ollama")).toBe(true);
    expect(isLocalOnlyProvider("claude")).toBe(false);

    expect(isProviderAllowedUnderPrivacy("mlx_local", "airgapped_local_only")).toBe(true);
    expect(isProviderAllowedUnderPrivacy("ollama", "airgapped_local_only")).toBe(true);
    expect(isProviderAllowedUnderPrivacy("claude", "airgapped_local_only")).toBe(false);
    expect(isProviderAllowedUnderPrivacy("codex", "airgapped_local_only")).toBe(false);
    expect(isProviderAllowedUnderPrivacy("gemini", "airgapped_local_only")).toBe(false);

    // P0-5: R-18 metrics_only_redaction MUST redact lower-tier history even for local providers (no mlx_local laundering)
    expect(shouldRedactHistoryForTier("open_local_default", "metrics_only_redaction", "mlx_local")).toBe(true);
    expect(shouldRedactHistoryForTier("open_local_default", "metrics_only_redaction", "ollama")).toBe(true);
    expect(shouldRedactHistoryForTier("metrics_only_redaction", "metrics_only_redaction", "mlx_local")).toBe(false);
    expect(PROVIDER_INSTALL_HINTS.mlx_local.cmd).toContain("mlx_lm.server");
    expect(MLX_LOCAL_MODEL_PRESETS.length).toBeGreaterThanOrEqual(3);

    expect(parseSlashCommand("/handoff mlx refine protein ribbon")).toEqual({
      kind: "handoff",
      targetProvider: "mlx_local",
      unknownTarget: null,
      remainder: "refine protein ribbon",
    });
  });

  it("exposes and parses all 4 Slash Domain Recipes and injects ScopedRunPolicy context into prompts", () => {
    expect(SLASH_DOMAIN_RECIPES.map((r) => r.command)).toEqual([
      "/pathway-rtk",
      "/crispr-screen",
      "/consort-trial",
      "/graphical-abstract",
    ]);

    for (const r of SLASH_DOMAIN_RECIPES) {
      const parsed = parseSlashCommand(`${r.command} add legend`);
      expect(parsed).toEqual({
        kind: "recipe",
        recipe: r,
        extraText: "add legend",
      });
      expect(r.prompt.length).toBeGreaterThan(80);
    }

    let doc = emptyDoc("v4-scoped-prompt", "nature-2col", 80);
    const nA = { ...makeShape(doc, [10, 10], "rect", 15, 10), id: "nA" };
    const nB = { ...makeShape(doc, [90, 50], "rect", 15, 10), id: "nB" };
    doc = applyEdits(doc, insertEdits(doc, nA), creditFor);
    doc = applyEdits(doc, insertEdits(doc, nB), creditFor);

    const policy = spatialScopeStore.setRegion(doc, {
      kind: "rect",
      rect: { x: 5, y: 5, w: 30, h: 25 },
      label: "Receptor Box",
    });

    const built = buildMultiTurnPrompt({
      thread: createEmptyThread(doc.documentId),
      contextHeader: "Active document: v4-scoped-prompt",
      userText: "Refine receptor label",
      nextProvider: "mlx_local",
      nextModelLabel: MLX_LOCAL_MODEL_PRESETS[0].value,
      privacyTier: "airgapped_local_only",
      scopedPolicy: policy,
      docForScope: doc,
    });
    expect(built.enrichedPrompt).toContain("[SPATIAL SCOPE LOCK — FigSmith ScopedRunPolicy]");
    expect(built.enrichedPrompt).toContain("nA");
    expect(built.enrichedPrompt).toContain("1 locked node(s) outside scope (nB)");
  });
});
