// Crisp 14 px biology specimen glyphs for the 11 visual icon categories (§4).
import {
  Atom,
  Bug,
  CircleDot,
  Dna,
  FlaskConical,
  Grid2x2,
  HeartPulse,
  PawPrint,
  Radio,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import type { IconCategoryId } from "../catalog/catalog";

export function CategoryGlyph({ id, size = 13 }: { id: IconCategoryId; size?: number }) {
  const props = { size, strokeWidth: 1.75, "aria-hidden": true as const };
  switch (id) {
    case "featured":
      return <Sparkles {...props} />;
    case "all":
      return <Grid2x2 {...props} />;
    case "cells-immune":
      return <CircleDot {...props} />;
    case "receptors-membranes":
      return <Radio {...props} />;
    case "dna-rna-crispr":
      return <Dna {...props} />;
    case "organelles":
      return <HeartPulse {...props} />;
    case "viruses-microbes":
      return <Bug {...props} />;
    case "animals-anatomy":
      return <PawPrint {...props} />;
    case "labware-assays":
      return <FlaskConical {...props} />;
    case "proteins-molecules":
      return <Atom {...props} />;
    case "clinical-medical":
      return <Stethoscope {...props} />;
  }
}
