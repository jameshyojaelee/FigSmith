import { describe, expect, it } from "vitest";
import { CanonicalError, compareUtf8, encodeCanonical, encodeNumber, parseStrict, roundAway } from "../scene/canonical";
import { emptyDoc } from "../scene/factory";
import { validateDoc, ValidationError } from "../scene/validate";
import { TEMPLATES } from "../templates/templates";

// docs/SCENE_SCHEMA_V1.md §9 canonical byte fixture (one final LF).
const FIXTURE = `{
  "artboard": {
    "backgroundHex": "#FFFFFF",
    "bleedMm": 0,
    "heightMm": 135,
    "unit": "mm",
    "widthMm": 183
  },
  "attribution": {},
  "captionPanelRefs": null,
  "documentId": "fig1",
  "journalPreset": "nature-2col",
  "layers": [
    {
      "id": "main",
      "locked": false,
      "name": "Main",
      "roots": [],
      "visible": true
    }
  ],
  "nodes": {},
  "provenance": {},
  "schemaVersion": "figsmith-v1.0.0",
  "theme": {
    "paletteId": "editorial",
    "slots": [
      "#47A3B8",
      "#5B8CD6",
      "#E06A65",
      "#E89C52",
      "#5EB386",
      "#8B7ACC"
    ],
    "stroke": "#233044"
  },
  "title": "Figure 1"
}
`;

describe("canonical .figsmith codec", () => {
  it("reproduces the §9 empty-scene fixture byte for byte", () => {
    expect(encodeCanonical(emptyDoc("fig1"))).toBe(FIXTURE);
  });
  it("round-trips the fixture through the strict parser and validator", () => {
    const doc = validateDoc(parseStrict(FIXTURE));
    expect(encodeCanonical(doc)).toBe(FIXTURE);
  });
  it("round-trips every starter template (all node variants used) identically", () => {
    for (const t of TEMPLATES) {
      const doc = t.build();
      const bytes = encodeCanonical(doc);
      const again = encodeCanonical(validateDoc(parseStrict(bytes)));
      expect(again).toBe(bytes);
      expect(bytes.endsWith("}\n")).toBe(true);
      expect(bytes.charCodeAt(0)).toBe(0x7b);
    }
  });
  it("a one-run label edit changes at most 3 lines", () => {
    const doc = TEMPLATES[0].build();
    const before = encodeCanonical(doc).split("\n");
    const t = Object.values(doc.nodes).find((n) => n.type === "text")!;
    if (t.type !== "text") throw new Error();
    const edited = { ...doc, nodes: { ...doc.nodes, [t.id]: { ...t, runs: [{ ...t.runs[0], text: t.runs[0].text + " (rev)" }, ...t.runs.slice(1)] } } };
    const after = encodeCanonical(edited).split("\n");
    expect(after.length).toBe(before.length);
    expect(after.filter((l, i) => l !== before[i]).length).toBeLessThanOrEqual(3);
  });
  it("sorts keys by UTF-8 bytes, not UTF-16 code units", () => {
    // U+FF21 (3 UTF-8 bytes EF BC A1) vs U+1F600 (4 bytes F0 9F 98 80): UTF-16 order differs.
    expect(compareUtf8("Ａ", "\u{1F600}")).toBeLessThan(0);
    expect("Ａ" < "\u{1F600}").toBe(false);
    expect(encodeCanonical({ "\u{1F600}": 1, "Ａ": 2 })).toBe('{\n  "Ａ": 2,\n  "\u{1F600}": 1\n}\n');
  });
  it("escapes per the contract and keeps other UTF-8 literal", () => {
    expect(encodeCanonical({ s: 'a"\\\b\t\n\f\r\u0001µ→' })).toBe('{\n  "s": "a\\"\\\\\\b\\t\\n\\f\\r\\u0001µ→"\n}\n');
  });
  it("formats numbers without exponent or negative zero", () => {
    expect(encodeNumber(-0)).toBe("0");
    expect(encodeNumber(1e-7)).toBe("0.0000001");
    expect(encodeNumber(1e21)).toBe("1000000000000000000000");
    expect(encodeNumber(112.437)).toBe("112.437");
    expect(roundAway(2.0005, 3)).toBe(2.001);
    expect(roundAway(-2.0005, 3)).toBe(-2.001);
  });
  it("rejects duplicate keys, BOM, lone surrogates and trailing garbage", () => {
    expect(() => parseStrict('{"a":1,"a":2}')).toThrow(CanonicalError);
    expect(() => parseStrict("﻿{}")).toThrow(CanonicalError);
    expect(() => parseStrict('{"a":1} x')).toThrow(CanonicalError);
    expect(() => encodeCanonical({ s: "\uD800" })).toThrow(CanonicalError);
  });
  it("rejects unknown fields, missing fields, excess precision and dangling refs", () => {
    const ok = parseStrict(FIXTURE) as Record<string, unknown>;
    expect(() => validateDoc({ ...ok, extra: 1 })).toThrow(ValidationError);
    const { title: _t, ...missing } = ok;
    void _t;
    expect(() => validateDoc(missing)).toThrow(ValidationError);
    expect(() => validateDoc({ ...ok, artboard: { ...(ok.artboard as object), widthMm: 183.0001 } })).toThrow(/fractional/);
    expect(() => validateDoc({ ...ok, layers: [{ id: "main", locked: false, name: "Main", roots: ["ghost"], visible: true }] })).toThrow(/dangling/);
    expect(() => validateDoc({ ...ok, schemaVersion: "figsmith-v2.0.0" })).toThrow(/schemaVersion/);
  });
});
