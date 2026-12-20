// Studio Harmonized recolor: maps normalized icon `data-bio-token` fills onto
// theme slots with Oklab tonal ramps. Original Artist Style skips this entirely.
import type { Hex, Theme } from "../scene/types";
import type { RecolorSpec } from "../render/displayList";
import { oklabShift } from "./color";

export function recolorSpec(theme: Theme, overrides: Partial<Record<string, Hex>>): RecolorSpec {
  const slot = (i: number) => (overrides[`slot${i}`] as Hex | undefined) ?? theme.slots[i - 1];
  const primary = slot(1);
  const stroke = (overrides.stroke as Hex | undefined) ?? theme.stroke;
  return {
    primary,
    secondary: oklabShift(primary, 0.12),
    accent: slot(3),
    highlight: oklabShift(primary, 0.24),
    slot: slot(2),
    neutral: oklabShift(stroke, stroke === "#E2E8F0" ? -0.35 : 0.62),
    stroke,
  };
}

const TOKEN_TO_KEY: Record<string, keyof RecolorSpec> = {
  "--bio-fill-primary": "primary",
  "--bio-fill-secondary": "secondary",
  "--bio-fill-accent": "accent",
  "--bio-highlight": "highlight",
  "--bio-fill-slot": "slot",
  "--bio-neutral": "neutral",
  "--bio-stroke": "stroke",
};

/** Rewrite fill/stroke on token-tagged elements. Untagged (protected) colors are kept. */
export function recolorSvg(svg: string, spec: RecolorSpec): string {
  return svg.replace(/<([a-zA-Z][\w:-]*)(\s[^>]*?)data-bio-token="([^"]+)"([^>]*)>/g, (whole, tag: string, pre: string, token: string, post: string) => {
    const key = TOKEN_TO_KEY[token];
    if (!key) return whole;
    const color = spec[key];
    const fix = (attrs: string) =>
      attrs
        .replace(/\sfill="(?!none)[^"]*"/g, ` fill="${color}"`)
        .replace(/\sstroke="(?!none)[^"]*"/g, ` stroke="${spec.stroke}"`);
    return `<${tag}${fix(pre)}data-bio-token="${token}"${fix(post)}>`;
  });
}
