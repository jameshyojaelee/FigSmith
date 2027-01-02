import { describe, expect, it } from "vitest";
import {
  FigSmithPanelLinkRegistry,
  OKABE_ITO_PALETTE,
  OSI_LIVE_V2_APPS,
  OSI_LIVE_V2_PANEL_EVENT,
  OSI_LIVE_V2_PORTS,
  OSI_LIVE_V2_PROTOCOL,
  OsiLiveError,
  OsiReplayGuard,
  applyLinkedPanelUpdateToDoc,
  assertLoopbackOsiUrl,
  assertOsiAirGappedTransportAllowed,
  bytesToBase64,
  canonicalJson,
  constantTimeEqualBytes,
  createFigSmithLinkedPanelV2,
  hmacSha256BytesSync,
  isLoopbackOsiUrl,
  isOkabeItoCompliantLut,
  isOsiLiveAppId,
  listenOsiLiveV2PanelUpdates,
  sendOsiLiveV2Envelope,
  sha256Hex,
  signOsiEnvelope,
  verifyFigSmithReceiptIntegrity,
  verifyOsiEnvelope,
  type FigSmithLinkedPanelV2,
  type FigSmithPanelImagePayloadV2,
  type FigSmithPanelRefreshEventV2,
  type FigSmithPanelUpdateNotification,
} from "../bridge/osiHost";
import type { FigSmithDocV1, LinkedPanelNode, ScaleBarNode } from "../scene/types";
import { generateJournalPlate } from "../templates/plateGenerator";

const TEST_SECRET = "osi-live-v2-loopback-hmac-secret-key-0123456789abcdef";
const IMG_SHA256 = "a1b2c3d4e5f60718293a4b5c6d7e8f90123456789abcdef0123456789abcdef0";
const QUANT_DAG_SHA256 = "99887766554433221100ffeeddccbbaa99887766554433221100ffeeddccbbaa";
const QUANT_DAG_SHA256_V2 = "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd";
const RECIPE_SHA_V1 = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
const RECIPE_SHA_V2 = "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb";
const RECIPE_SHA_V3 = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";
const RECIPE_SHA_V4 = "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee";

function toHex(bytes: Uint8Array): string {
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

function makePngPayload(seedByte: number, widthPx = 512, heightPx = 512): FigSmithPanelImagePayloadV2 {
  const raw = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, seedByte, 1, 2, 3]);
  return {
    mimeType: "image/png",
    widthPx,
    heightPx,
    sha256: sha256Hex(raw),
    dataBase64: bytesToBase64(raw),
  };
}

function makeTestDocWithLinkedPanel(): {
  doc: FigSmithDocV1;
  panelNodeId: string;
  scaleBarId: string;
} {
  const base = generateJournalPlate({
    preset: "nature-2col",
    layout: "grid-2x2",
    populated: false,
    palette: "okabe-ito",
  });
  const panelNodeId = "panel_2b";
  const scaleBarId = "scale_bar_2b";
  const sourceId = "src_panel_2b";

  const linkedNode: LinkedPanelNode = {
    id: panelNodeId,
    name: "Liver Fibrosis IF (Panel b)",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    originMm: [14.5, 22.0],
    rotationDeg: 0,
    scale: 1,
    type: "linked_panel",
    sourceId,
    widthMm: 62.5,
    heightMm: 44.0,
  };

  const scaleBarNode: ScaleBarNode = {
    id: scaleBarId,
    name: "Scale bar b",
    visible: true,
    locked: false,
    opacity: 1,
    creditIds: [],
    type: "scale_bar",
    panelId: panelNodeId,
    lengthUm: 50,
    unit: "µm",
    corner: "br",
    insetMm: [2, 2],
    ink: "#FFFFFF",
    strokePt: 1.5,
    fontPt: 7,
  };

  const doc: FigSmithDocV1 = {
    ...base,
    documentId: "fig_2",
    layers: base.layers.map((layer, idx) =>
      idx === 0 ? { ...layer, roots: [...layer.roots, panelNodeId, scaleBarId] } : layer,
    ),
    nodes: {
      ...base.nodes,
      [panelNodeId]: linkedNode,
      [scaleBarId]: scaleBarNode,
    },
  };

  return { doc, panelNodeId, scaleBarId };
}

describe("osi-live-v2: Security Invariants (Loopback-Only, Port Map, HMAC-SHA256 & Replay Guard)", () => {
  it("matches canonical OSI port mapping (FigSmith :47861, Pixelogy :47851) and 6-app peer allowlist", () => {
    expect(OSI_LIVE_V2_PROTOCOL).toBe("osi-live-v2");
    expect(OSI_LIVE_V2_PORTS.figsmith).toBe(47861);
    expect(OSI_LIVE_V2_PORTS.pixelogy).toBe(47851);
    expect(OSI_LIVE_V2_PORTS.pstash).toBe(47821);
    expect(OSI_LIVE_V2_PORTS.flowcyto).toBe(47831);
    expect(OSI_LIVE_V2_PORTS.sigcurve).toBe(47841);
    expect(OSI_LIVE_V2_PORTS["openscienceinfra-ios"]).toBe(47881);

    expect(OSI_LIVE_V2_APPS).toEqual([
      "pixelogy",
      "flowcyto",
      "pstash",
      "figsmith",
      "sigcurve",
      "openscienceinfra-ios",
    ]);
    expect(isOsiLiveAppId("pixelogy")).toBe(true);
    expect(isOsiLiveAppId("figsmith")).toBe(true);
    expect(isOsiLiveAppId("external-cloud")).toBe(false);
    expect(isOsiLiveAppId("omnispatial")).toBe(false);
  });

  it("enforces strict loopback-only URL validation and air-gapped transport policy", () => {
    expect(isLoopbackOsiUrl("http://127.0.0.1:47861/api/biosuite/osi-live-v2")).toBe(true);
    expect(isLoopbackOsiUrl("ws://127.0.0.1:47851/ws")).toBe(true);
    expect(isLoopbackOsiUrl("ws://[::1]:47861/ws")).toBe(true);
    expect(isLoopbackOsiUrl("https://localhost:47861/api/biosuite/status")).toBe(true);

    const parsedV6 = assertLoopbackOsiUrl("ws://[::1]:47861/ws", { requirePort: true });
    expect(parsedV6.host).toBe("::1");
    expect(parsedV6.port).toBe(47861);

    const rejectedUrls = [
      "https://api.example.com/osi-live-v2",
      "ws://192.168.1.25:47861",
      "http://10.0.0.5:47851",
      "http://0.0.0.0:47861",
      "http://127.0.0.2:47861",
      "http://127.1:47861",
      "http://0177.0.0.1:47861",
      "http://2130706433:47861",
      "http://[::ffff:127.0.0.1]:47861",
      "http://localhost.attacker.com:47861",
      "http://localhost.:47861",
      "http://127.0.0.1@attacker.com:47861",
      "http://user:pass@127.0.0.1:47861",
      "ws://127.0.0.1:0/ws",
      "ws://127.0.0.1:70000/ws",
      "file:///etc/passwd",
      "ftp://127.0.0.1:21",
      "javascript:alert(1)",
      " http://127.0.0.1:47861",
    ];
    for (const bad of rejectedUrls) {
      expect(isLoopbackOsiUrl(bad), `expected rejection for ${bad}`).toBe(false);
      expect(() => assertLoopbackOsiUrl(bad)).toThrowError(OsiLiveError);
    }

    const decision = assertOsiAirGappedTransportAllowed(
      `http://127.0.0.1:${OSI_LIVE_V2_PORTS.figsmith}/api/biosuite/osi-live-v2`,
      "airgapped_local_only",
    );
    expect(decision.allowed).toBe(true);
    expect(decision.airGappedCompatible).toBe(true);
    expect(decision.externalHostsPermitted).toBe(false);

    expect(() =>
      assertOsiAirGappedTransportAllowed("https://cloud.openscience.org/sync", "open_local_default"),
    ).toThrowError(OsiLiveError);
    expect(() =>
      assertOsiAirGappedTransportAllowed("wss://192.168.0.10:47861", "airgapped_local_only"),
    ).toThrowError(OsiLiveError);
  });

  it("signs & verifies HMAC-SHA256 envelopes matching Node crypto & pure-TS RFC 2104, blocking tampering, replays, and stale clocks", async () => {
    const nowMs = Date.parse("2027-01-01T18:00:00.000Z");
    const receiptV1 = JSON.stringify({
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V1,
    });
    const linkedPanel = createFigSmithLinkedPanelV2({
      figureId: "fig_2",
      panelId: "panel_2b",
      panelLabel: "b",
      studyPath: "studies/liver_fibrosis.pixelogy-study",
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V1,
      displayLutSpec: {
        paletteId: "okabe-ito",
        channels: [
          { channelIndex: 0, name: "DAPI", colorHex: "#56B4E9", minVal: 120, maxVal: 4200 },
          { channelIndex: 1, name: "COL1A1", colorHex: "#E69F00", minVal: 200, maxVal: 8500 },
        ],
      },
      scaleBarSpec: {
        physicalLength: 50,
        unit: "um",
        umPerPx: 0.325,
        calibrationStatus: "measured",
      },
      verifiedReceiptJson: receiptV1,
      boundAtIso: new Date(nowMs).toISOString(),
    });

    const signed = await signOsiEnvelope<FigSmithLinkedPanelV2>(
      {
        sourceApp: "pixelogy",
        targetApp: "figsmith",
        payload: linkedPanel,
        sentAtIso: new Date(nowMs).toISOString(),
        seq: 1,
      },
      TEST_SECRET,
    );

    expect(signed.protocol).toBe("osi-live-v2");
    expect(signed.hmacAlg).toBe("HMAC-SHA256");
    expect(signed.hmacSha256).toMatch(/^[0-9a-f]{64}$/);

    // Bit-for-bit parity against Web Crypto HMAC-SHA256, RFC 4231 vector, AND pure-TS `hmacSha256BytesSync`
    const enc = new TextEncoder();
    expect(toHex(hmacSha256BytesSync(enc.encode("Jefe"), enc.encode("what do ya want for nothing?")))).toBe(
      "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843",
    );
    const unsigned = {
      protocol: signed.protocol,
      envelopeId: signed.envelopeId,
      sourceApp: signed.sourceApp,
      targetApp: signed.targetApp,
      messageType: signed.messageType,
      sentAtIso: signed.sentAtIso,
      nonce: signed.nonce,
      seq: signed.seq,
      payload: signed.payload,
    };
    const signingMessage = `${OSI_LIVE_V2_PROTOCOL}\n${canonicalJson(unsigned)}`;
    const webCryptoKey = await globalThis.crypto.subtle.importKey(
      "raw",
      enc.encode(TEST_SECRET),
      { name: "HMAC", hash: "SHA-256" },
      false,
      ["sign"],
    );
    const expectedWebCryptoHmac = toHex(
      new Uint8Array(await globalThis.crypto.subtle.sign("HMAC", webCryptoKey, enc.encode(signingMessage))),
    );
    expect(signed.hmacSha256).toBe(expectedWebCryptoHmac);

    const syncMacHex = toHex(hmacSha256BytesSync(enc.encode(TEST_SECRET), enc.encode(signingMessage)));
    expect(syncMacHex).toBe(expectedWebCryptoHmac);

    expect(constantTimeEqualBytes(new Uint8Array([1, 2, 3]), new Uint8Array([1, 2, 3]))).toBe(true);
    expect(constantTimeEqualBytes(new Uint8Array([1, 2, 3]), new Uint8Array([1, 2, 4]))).toBe(false);
    expect(constantTimeEqualBytes(new Uint8Array([1, 2]), new Uint8Array([1, 2, 3]))).toBe(false);

    const replayGuard = new OsiReplayGuard({ maxAgeMs: 60_000 });

    // 1. Tampered payload fails BEFORE recording nonce in replayGuard
    const tampered = {
      ...signed,
      payload: { ...signed.payload, panelLabel: "z" },
    };
    await expect(
      verifyOsiEnvelope(tampered, TEST_SECRET, { replayGuard, nowMs: nowMs + 1000 }),
    ).rejects.toMatchObject({ code: "OSI_INVALID_SIGNATURE" });
    expect(replayGuard.size).toBe(0);

    // 2. Wrong secret rejected
    await expect(
      verifyOsiEnvelope(signed, "wrong-secret-key-0123456789abcdef", {
        replayGuard,
        nowMs: nowMs + 1000,
      }),
    ).rejects.toMatchObject({ code: "OSI_INVALID_SIGNATURE" });

    // 3. Non-loopback origin rejected even for valid HMAC
    await expect(
      verifyOsiEnvelope(signed, TEST_SECRET, {
        replayGuard,
        nowMs: nowMs + 1000,
        originUrl: "https://evil.example.com/osi",
      }),
    ).rejects.toMatchObject({ code: "OSI_NON_LOOPBACK_HOST" });

    // 4. Genuine envelope verifies cleanly on loopback origin
    const verified = await verifyOsiEnvelope<FigSmithLinkedPanelV2>(signed, TEST_SECRET, {
      replayGuard,
      nowMs: nowMs + 1000,
      expectedSourceApp: "pixelogy",
      expectedTargetApp: "figsmith",
      originUrl: `http://127.0.0.1:${OSI_LIVE_V2_PORTS.pixelogy}`,
      privacyTier: "airgapped_local_only",
    });
    expect(verified.valid).toBe(true);
    expect(verified.envelope.payload.panelId).toBe("panel_2b");
    expect(replayGuard.size).toBe(1);

    // 5. Replaying exact envelope is hard-rejected
    await expect(
      verifyOsiEnvelope(signed, TEST_SECRET, { replayGuard, nowMs: nowMs + 2000 }),
    ).rejects.toMatchObject({ code: "OSI_REPLAY_DETECTED" });

    // 6. Expired & future timestamps rejected
    await expect(
      verifyOsiEnvelope(signed, TEST_SECRET, { nowMs: nowMs + 10 * 60 * 1000, maxAgeMs: 60_000 }),
    ).rejects.toMatchObject({ code: "OSI_EXPIRED_ENVELOPE" });
    await expect(
      verifyOsiEnvelope(signed, TEST_SECRET, { nowMs: nowMs - 60_000, maxFutureSkewMs: 10_000 }),
    ).rejects.toMatchObject({ code: "OSI_FUTURE_TIMESTAMP" });

    // 7. Weak secret & self-reflection rejected
    await expect(
      signOsiEnvelope({ sourceApp: "pixelogy", targetApp: "figsmith", payload: linkedPanel }, "short"),
    ).rejects.toMatchObject({ code: "OSI_WEAK_SECRET" });
    await expect(
      signOsiEnvelope({ sourceApp: "figsmith", targetApp: "figsmith", payload: linkedPanel }, TEST_SECRET),
    ).rejects.toMatchObject({ code: "OSI_APP_MISMATCH" });
  });
});

describe("osi-live-v2: FigSmithLinkedPanelV2 Binding, Live Refresh Loop, Okabe-Ito & Receipt Integrity", () => {
  it("enforces Okabe-Ito compliance, scale bar calibration invariants, safe studyPath, and receipt integrity", () => {
    expect(OKABE_ITO_PALETTE).toHaveLength(8);
    expect(
      isOkabeItoCompliantLut([
        { channelIndex: 0, name: "DAPI", colorHex: "#0072B2", minVal: 0, maxVal: 4095 },
        { channelIndex: 1, name: "COL1A1", colorHex: "#E69F00", minVal: 0, maxVal: 4095 },
        { channelIndex: 2, name: "BF", colorHex: "#FFFFFF", minVal: 0, maxVal: 4095 },
      ]),
    ).toBe(true);
    expect(
      isOkabeItoCompliantLut([
        { channelIndex: 0, name: "GFP", colorHex: "#00FF00", minVal: 0, maxVal: 4095 },
        { channelIndex: 1, name: "RFP", colorHex: "#FF0000", minVal: 0, maxVal: 4095 },
      ]),
    ).toBe(false);

    const receiptV1 = JSON.stringify({
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V1,
    });
    const receiptCheck = verifyFigSmithReceiptIntegrity({
      verifiedReceiptJson: receiptV1,
      expectedSourceSha256: IMG_SHA256,
      expectedQuantDagSha256: QUANT_DAG_SHA256,
      expectedRecipeSha256: RECIPE_SHA_V1,
    });
    expect(receiptCheck.receiptSha256).toMatch(/^[0-9a-f]{64}$/);

    // Forged Okabe-Ito compliance claim must throw OSI_RECEIPT_MISMATCH
    expect(() =>
      createFigSmithLinkedPanelV2({
        figureId: "fig_2",
        panelId: "panel_2b",
        panelLabel: "b",
        studyPath: "studies/liver_fibrosis.pixelogy-study",
        sourceSha256: IMG_SHA256,
        quantDagSha256: QUANT_DAG_SHA256,
        recipeSha256: RECIPE_SHA_V1,
        displayLutSpec: {
          paletteId: "red-green-legacy",
          okabeItoCompliant: true,
          channels: [{ channelIndex: 0, name: "RFP", colorHex: "#FF0000", minVal: 0, maxVal: 1000 }],
        },
        scaleBarSpec: {
          physicalLength: 50,
          unit: "um",
          umPerPx: 0.325,
          calibrationStatus: "measured",
        },
        verifiedReceiptJson: receiptV1,
      }),
    ).toThrowError(OsiLiveError);

    // Path traversal on studyPath rejected
    expect(() =>
      createFigSmithLinkedPanelV2({
        figureId: "fig_2",
        panelId: "panel_2b",
        panelLabel: "b",
        studyPath: "../../etc/secret.pixelogy-study",
        sourceSha256: IMG_SHA256,
        quantDagSha256: QUANT_DAG_SHA256,
        recipeSha256: RECIPE_SHA_V1,
        displayLutSpec: {
          paletteId: "okabe-ito",
          channels: [{ channelIndex: 0, name: "DAPI", colorHex: "#56B4E9", minVal: 0, maxVal: 1000 }],
        },
        scaleBarSpec: {
          physicalLength: 50,
          unit: "um",
          umPerPx: 0.325,
          calibrationStatus: "measured",
        },
        verifiedReceiptJson: receiptV1,
      }),
    ).toThrowError(OsiLiveError);

    // Refused calibration with non-null umPerPx rejected
    expect(() =>
      createFigSmithLinkedPanelV2({
        figureId: "fig_2",
        panelId: "panel_2b",
        panelLabel: "b",
        studyPath: "studies/liver_fibrosis.pixelogy-study",
        sourceSha256: IMG_SHA256,
        quantDagSha256: QUANT_DAG_SHA256,
        recipeSha256: RECIPE_SHA_V1,
        displayLutSpec: {
          paletteId: "okabe-ito",
          channels: [{ channelIndex: 0, name: "DAPI", colorHex: "#56B4E9", minVal: 0, maxVal: 1000 }],
        },
        scaleBarSpec: {
          physicalLength: 50,
          unit: "um",
          umPerPx: 0.325,
          calibrationStatus: "refused",
        },
        verifiedReceiptJson: receiptV1,
      }),
    ).toThrowError(OsiLiveError);

    // Tampered receipt quantDagSha256 rejected
    expect(() =>
      verifyFigSmithReceiptIntegrity({
        verifiedReceiptJson: JSON.stringify({
          sourceSha256: IMG_SHA256,
          quantDagSha256: QUANT_DAG_SHA256_V2,
          recipeSha256: RECIPE_SHA_V1,
        }),
        expectedSourceSha256: IMG_SHA256,
        expectedQuantDagSha256: QUANT_DAG_SHA256,
      }),
    ).toThrowError(OsiLiveError);
  });

  it("propagates live LUT, Okabe-Ito, scale bar, and replicate refresh events to bound FigSmith doc without re-cropping", async () => {
    const nowMs = Date.parse("2027-01-01T19:00:00.000Z");
    const receiptV1 = JSON.stringify({
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V1,
    });
    const receiptV2 = JSON.stringify({
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V2,
    });
    const receiptV3 = JSON.stringify({
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V3,
    });
    const receiptV4 = JSON.stringify({
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256_V2,
      recipeSha256: RECIPE_SHA_V4,
    });

    const pngV1 = makePngPayload(10, 1024, 768);
    const pngV2 = makePngPayload(20, 1024, 768);
    const pngV3 = makePngPayload(30, 1024, 768);
    const pngV4 = makePngPayload(40, 1024, 768);

    const linkedPanel = createFigSmithLinkedPanelV2({
      figureId: "fig_2",
      panelId: "panel_2b",
      panelLabel: "b",
      studyPath: "studies/liver_fibrosis.pixelogy-study",
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V1,
      displayLutSpec: {
        paletteId: "legacy-rg",
        okabeItoCompliant: false,
        channels: [
          { channelIndex: 0, name: "DAPI", colorHex: "#0000FF", minVal: 120, maxVal: 4200 },
          { channelIndex: 1, name: "COL1A1", colorHex: "#00FF00", minVal: 200, maxVal: 8500 },
        ],
      },
      scaleBarSpec: {
        physicalLength: 50,
        unit: "um",
        umPerPx: 0.325,
        calibrationStatus: "measured",
        position: "bottom_right",
        colorHex: "#FFFFFF",
        showLabel: true,
      },
      verifiedReceiptJson: receiptV1,
      replicateCount: 3,
      imagePayload: pngV1,
      boundAtIso: new Date(nowMs).toISOString(),
    });

    const registry = new FigSmithPanelLinkRegistry();
    const replayGuard = new OsiReplayGuard();
    const notifications: FigSmithPanelUpdateNotification[] = [];
    const unsubscribe = registry.subscribe((n) => notifications.push(n));

    // Step 1: Receive signed bind envelope from Pixelogy
    const bindEnv = await signOsiEnvelope(
      {
        sourceApp: "pixelogy",
        targetApp: "figsmith",
        payload: linkedPanel,
        sentAtIso: new Date(nowMs).toISOString(),
        seq: 1,
      },
      TEST_SECRET,
    );
    const bindRes = await registry.handleSignedEnvelope(bindEnv, TEST_SECRET, {
      replayGuard,
      nowMs: nowMs + 500,
      originUrl: `http://127.0.0.1:${OSI_LIVE_V2_PORTS.pixelogy}`,
    });
    expect(bindRes.action).toBe("bound");
    expect(bindRes.panel.revision).toBe(1);

    const { doc: initialDoc, panelNodeId, scaleBarId } = makeTestDocWithLinkedPanel();
    const boundDocUpdate = applyLinkedPanelUpdateToDoc(initialDoc, bindRes.panel);
    expect(boundDocUpdate.preservedGeometry).toEqual({
      originMm: [14.5, 22.0],
      widthMm: 62.5,
      heightMm: 44.0,
      rotationDeg: 0,
      scale: 1,
    });
    expect(boundDocUpdate.imageSha256).toBe(pngV1.sha256);

    // Step 2: Live LUT range adjustment (`lut_updated`, quantDagSha256 UNCHANGED)
    const lutRefresh: FigSmithPanelRefreshEventV2 = {
      kind: "figsmith.panel_refresh.v2",
      figureId: "fig_2",
      panelId: "panel_2b",
      revision: 2,
      trigger: "lut_updated",
      previousRecipeSha256: RECIPE_SHA_V1,
      updatedRecipeSha256: RECIPE_SHA_V2,
      quantDagSha256: QUANT_DAG_SHA256,
      quantDagUnchanged: true,
      displayLutSpec: {
        paletteId: "legacy-rg",
        okabeItoCompliant: false,
        channels: [
          { channelIndex: 0, name: "DAPI", colorHex: "#0000FF", minVal: 80, maxVal: 3600, gamma: 1, visible: true },
          { channelIndex: 1, name: "COL1A1", colorHex: "#00FF00", minVal: 150, maxVal: 7200, gamma: 1, visible: true },
        ],
      },
      imagePayload: pngV2,
      verifiedReceiptJson: receiptV2,
      updatedAtIso: new Date(nowMs + 1000).toISOString(),
    };
    const lutEnv = await signOsiEnvelope(
      {
        sourceApp: "pixelogy",
        targetApp: "figsmith",
        payload: lutRefresh,
        sentAtIso: new Date(nowMs + 1000).toISOString(),
        seq: 2,
      },
      TEST_SECRET,
    );
    const lutRes = await registry.handleSignedEnvelope(lutEnv, TEST_SECRET, {
      replayGuard,
      nowMs: nowMs + 1200,
    });
    expect(lutRes.action).toBe("refreshed");
    expect(lutRes.imageUpdated).toBe(true);
    expect(lutRes.lutUpdated).toBe(true);
    expect(lutRes.panel.revision).toBe(2);

    // Step 3: Live switch to Okabe-Ito + updated scale bar (`okabe_ito_palette_updated`)
    const okabeRefresh: FigSmithPanelRefreshEventV2 = {
      kind: "figsmith.panel_refresh.v2",
      figureId: "fig_2",
      panelId: "panel_2b",
      revision: 3,
      trigger: "okabe_ito_palette_updated",
      previousRecipeSha256: RECIPE_SHA_V2,
      updatedRecipeSha256: RECIPE_SHA_V3,
      quantDagSha256: QUANT_DAG_SHA256,
      quantDagUnchanged: true,
      displayLutSpec: {
        paletteId: "okabe-ito",
        okabeItoCompliant: true,
        channels: [
          { channelIndex: 0, name: "DAPI", colorHex: "#0072B2", minVal: 80, maxVal: 3600, gamma: 1, visible: true },
          { channelIndex: 1, name: "COL1A1", colorHex: "#D55E00", minVal: 150, maxVal: 7200, gamma: 1, visible: true },
        ],
      },
      scaleBarSpec: {
        physicalLength: 25,
        unit: "um",
        umPerPx: 0.325,
        calibrationStatus: "measured",
        position: "bottom_left",
        colorHex: "#F0E442",
        showLabel: true,
      },
      imagePayload: pngV3,
      verifiedReceiptJson: receiptV3,
      updatedAtIso: new Date(nowMs + 2000).toISOString(),
    };
    const okabeEnv = await signOsiEnvelope(
      {
        sourceApp: "pixelogy",
        targetApp: "figsmith",
        payload: okabeRefresh,
        sentAtIso: new Date(nowMs + 2000).toISOString(),
        seq: 3,
      },
      TEST_SECRET,
    );
    const okabeRes = await registry.handleSignedEnvelope(okabeEnv, TEST_SECRET, {
      replayGuard,
      nowMs: nowMs + 2200,
    });
    expect(okabeRes.panel.displayLutSpec.okabeItoCompliant).toBe(true);
    expect(okabeRes.scaleBarUpdated).toBe(true);
    expect(okabeRes.panel.quantDagSha256).toBe(QUANT_DAG_SHA256);

    const afterOkabeDoc = applyLinkedPanelUpdateToDoc(boundDocUpdate.doc, okabeRes.panel);
    const updatedPanelNode = afterOkabeDoc.doc.nodes[panelNodeId] as LinkedPanelNode;
    const updatedScaleBar = afterOkabeDoc.doc.nodes[scaleBarId] as ScaleBarNode;
    // Exact geometry preserved (no manual re-cropping!)
    expect(updatedPanelNode.originMm).toEqual([14.5, 22.0]);
    expect(updatedPanelNode.widthMm).toBe(62.5);
    expect(updatedPanelNode.heightMm).toBe(44.0);
    // Scale bar & provenance & image updated automatically!
    expect(updatedScaleBar.lengthUm).toBe(25);
    expect(updatedScaleBar.unit).toBe("µm");
    expect(updatedScaleBar.corner).toBe("bl");
    expect(updatedScaleBar.ink).toBe("#F0E442");
    expect(updatedScaleBar.visible).toBe(true);
    const latestEvidence = afterOkabeDoc.doc.provenance[updatedPanelNode.sourceId].history.at(-1)!;
    expect(latestEvidence.media.sha256).toBe(pngV3.sha256);
    expect(latestEvidence.reproScriptSha256).toBe(RECIPE_SHA_V3);
    expect(latestEvidence.rawInputSha256s[0]).toBe(QUANT_DAG_SHA256);

    // Step 4: Display != Quantification enforcement blocks mutating quantDagSha256 on lut_updated
    const badDisplayMutatingQuant: FigSmithPanelRefreshEventV2 = {
      kind: "figsmith.panel_refresh.v2",
      figureId: "fig_2",
      panelId: "panel_2b",
      revision: 4,
      trigger: "lut_updated",
      previousRecipeSha256: RECIPE_SHA_V3,
      updatedRecipeSha256: RECIPE_SHA_V4,
      quantDagSha256: QUANT_DAG_SHA256_V2,
      quantDagUnchanged: false,
      verifiedReceiptJson: receiptV4,
      updatedAtIso: new Date(nowMs + 3000).toISOString(),
    };
    expect(() => registry.applyRefreshEvent(badDisplayMutatingQuant)).toThrowError(OsiLiveError);

    // Step 5: Adding a biological replicate (`replicates_updated`) legitimately updates quantDagSha256 & replicateCount
    const repRefresh: FigSmithPanelRefreshEventV2 = {
      kind: "figsmith.panel_refresh.v2",
      figureId: "fig_2",
      panelId: "panel_2b",
      revision: 4,
      trigger: "replicates_updated",
      previousRecipeSha256: RECIPE_SHA_V3,
      updatedRecipeSha256: RECIPE_SHA_V4,
      quantDagSha256: QUANT_DAG_SHA256_V2,
      quantDagUnchanged: false,
      replicateCount: 6,
      imagePayload: pngV4,
      verifiedReceiptJson: receiptV4,
      updatedAtIso: new Date(nowMs + 4000).toISOString(),
    };
    const repEnv = await signOsiEnvelope(
      {
        sourceApp: "pixelogy",
        targetApp: "figsmith",
        payload: repRefresh,
        sentAtIso: new Date(nowMs + 4000).toISOString(),
        seq: 4,
      },
      TEST_SECRET,
    );
    const repRes = await registry.handleSignedEnvelope(repEnv, TEST_SECRET, {
      replayGuard,
      nowMs: nowMs + 4200,
    });
    expect(repRes.panel.revision).toBe(4);
    expect(repRes.panel.replicateCount).toBe(6);
    expect(repRes.panel.quantDagSha256).toBe(QUANT_DAG_SHA256_V2);
    expect(repRes.panel.imagePayload?.sha256).toBe(pngV4.sha256);

    const afterRepDoc = applyLinkedPanelUpdateToDoc(afterOkabeDoc.doc, repRes.panel);
    const repEvidence = afterRepDoc.doc.provenance[updatedPanelNode.sourceId].history.at(-1)!;
    expect(repEvidence.media.sha256).toBe(pngV4.sha256);
    expect(repEvidence.rawInputSha256s[0]).toBe(QUANT_DAG_SHA256_V2);
    expect(notifications).toHaveLength(4);
    unsubscribe();

    // Tampered imagePayload digest is hard-rejected with OSI_IMAGE_MISMATCH
    expect(() =>
      registry.emitRefreshEvent({
        figureId: "fig_2",
        panelId: "panel_2b",
        trigger: "recipe_updated",
        updatedRecipeSha256: RECIPE_SHA_V1,
        quantDagSha256: QUANT_DAG_SHA256_V2,
        imagePayload: {
          ...pngV4,
          sha256: "0000000000000000000000000000000000000000000000000000000000000000",
        },
        verifiedReceiptJson: JSON.stringify({
          sourceSha256: IMG_SHA256,
          quantDagSha256: QUANT_DAG_SHA256_V2,
          recipeSha256: RECIPE_SHA_V1,
        }),
      }),
    ).toThrowError(OsiLiveError);
  });

  it("wires osiHost live listener and loopback-only sendOsiLiveV2Envelope transport", async () => {
    const receiptV1 = JSON.stringify({
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V1,
    });
    const panel = createFigSmithLinkedPanelV2({
      figureId: "fig_host",
      panelId: "panel_a",
      panelLabel: "a",
      studyPath: "studies/host_loop.pixelogy-study",
      sourceSha256: IMG_SHA256,
      quantDagSha256: QUANT_DAG_SHA256,
      recipeSha256: RECIPE_SHA_V1,
      displayLutSpec: {
        paletteId: "okabe-ito",
        channels: [{ channelIndex: 0, name: "DAPI", colorHex: "#0072B2", minVal: 0, maxVal: 2000 }],
      },
      scaleBarSpec: {
        physicalLength: 20,
        unit: "um",
        umPerPx: 0.25,
        calibrationStatus: "measured",
      },
      verifiedReceiptJson: receiptV1,
    });

    // Reject non-loopback target before calling fetch
    let fetchCalled = false;
    await expect(
      sendOsiLiveV2Envelope("https://remote.attacker.example:47851/api/biosuite/osi-live-v2", panel, {
        secret: TEST_SECRET,
        fetchImpl: (async () => {
          fetchCalled = true;
          return new Response("{}");
        }) as unknown as typeof fetch,
      }),
    ).rejects.toMatchObject({ code: "OSI_NON_LOOPBACK_HOST" });
    expect(fetchCalled).toBe(false);

    // Loopback target signs and posts with X-OSI-Protocol: osi-live-v2
    let capturedHeaders: Record<string, string> = {};
    let capturedBody = "";
    const sendRes = await sendOsiLiveV2Envelope(
      `http://127.0.0.1:${OSI_LIVE_V2_PORTS.pixelogy}/api/biosuite/osi-live-v2`,
      panel,
      {
        secret: TEST_SECRET,
        bearerToken: "loopback-token-123",
        fetchImpl: (async (_url: RequestInfo | URL, init?: RequestInit) => {
          capturedHeaders = (init?.headers ?? {}) as Record<string, string>;
          capturedBody = String(init?.body ?? "");
          return new Response(JSON.stringify({ ok: true, status: "bound" }), { status: 200 });
        }) as unknown as typeof fetch,
      },
    );
    expect(sendRes.status).toBe(200);
    expect(capturedHeaders["X-OSI-Protocol"]).toBe("osi-live-v2");
    expect(capturedHeaders["Authorization"]).toBe("Bearer loopback-token-123");
    const parsedSent = JSON.parse(capturedBody);
    const verifiedSent = await verifyOsiEnvelope(parsedSent, TEST_SECRET, {
      expectedSourceApp: "figsmith",
      expectedTargetApp: "pixelogy",
    });
    expect(verifiedSent.valid).toBe(true);

    // Verify `listenOsiLiveV2PanelUpdates` dispatches through DOM CustomEvent bus cleanly
    const listeners = new Map<string, Set<(ev: Event) => void>>();
    const mockWindow = {
      addEventListener(name: string, fn: (ev: Event) => void) {
        let set = listeners.get(name);
        if (!set) {
          set = new Set();
          listeners.set(name, set);
        }
        set.add(fn);
      },
      removeEventListener(name: string, fn: (ev: Event) => void) {
        listeners.get(name)?.delete(fn);
      },
    };
    const prevWindow = (globalThis as { window?: unknown }).window;
    (globalThis as { window?: unknown }).window = mockWindow;
    try {
      const received: string[] = [];
      const errors: unknown[] = [];
      const unlisten = listenOsiLiveV2PanelUpdates({
        secret: TEST_SECRET,
        onUpdate: (u) => received.push(`${u.action}:${u.panel.panelId}:${u.panel.revision}`),
        onError: (e) => errors.push(e),
      });

      const inbound = await signOsiEnvelope(
        { sourceApp: "pixelogy", targetApp: "figsmith", payload: panel },
        TEST_SECRET,
      );
      for (const fn of listeners.get(OSI_LIVE_V2_PANEL_EVENT) ?? []) {
        fn({ detail: inbound } as unknown as Event);
      }
      await new Promise((r) => setTimeout(r, 25));
      expect(received).toEqual(["bound:panel_a:1"]);
      expect(errors).toEqual([]);

      // Replaying exact same DOM event is caught by replay guard
      for (const fn of listeners.get(OSI_LIVE_V2_PANEL_EVENT) ?? []) {
        fn({ detail: inbound } as unknown as Event);
      }
      await new Promise((r) => setTimeout(r, 25));
      expect(errors).toHaveLength(1);
      expect((errors[0] as OsiLiveError).code).toBe("OSI_REPLAY_DETECTED");
      unlisten();
    } finally {
      if (prevWindow === undefined) {
        delete (globalThis as { window?: unknown }).window;
      } else {
        (globalThis as { window?: unknown }).window = prevWindow;
      }
    }
  });
});
