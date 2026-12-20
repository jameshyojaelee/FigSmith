// Crisp biology specimen glyphs for the 11 V2 icon categories (§5).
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
  Shield,
  Stethoscope,
} from "lucide-react";
import type { IconCategoryId } from "../catalog/catalog";

export function CategoryGlyph({ id, size = 13 }: { id: IconCategoryId; size?: number }) {
  const props = { size, strokeWidth: 1.8, "aria-hidden": true as const };
  switch (id) {
    case "all":
      return <Grid2x2 {...props} />;
    case "cells":
      return <CircleDot {...props} />;
    case "immunity":
      return <Shield {...props} />;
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
