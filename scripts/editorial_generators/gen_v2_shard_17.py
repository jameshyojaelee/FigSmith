#!/usr/bin/env python3
"""FigSmith V2 Shard 17 (Chemistry Shard 5/8) Generator.

Generates and strictly validates 5,000 chemically accurate, valence-verified 2D
Editorial Flat-Scientific molecular icons for:
  1. Polyphenols, Flavonoids, Coumarins, Stilbenes & Lignans (1,600)
  2. Alkaloids (1,400)
  3. Terpenoids & Isoprenoids (1,200)
  4. Polyketides, Quinones, Microbial & Marine Metabolites (800)

Output:
  corpus/editorial_scientific/expansion_50k/shard_v2_17.jsonl.zst
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = THIS_DIR.parent
for p in (str(THIS_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import chem_kit
import svg_kit
from ingest_common import check_trademark

SHARD_INDEX = 17
PREFIX = "fs_ed_chm_nat_"
DOMAIN_TITLE = "Natural Products, Alkaloids, Terpenoids & Polyphenols"
TARGET_TOTAL = 5000

QUOTA_POLYPHENOLS = 1600
QUOTA_ALKALOIDS = 1400
QUOTA_TERPENOIDS = 1200
QUOTA_POLYKETIDES = 800

COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    s = NON_ALNUM_RE.sub("_", text.lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    return s


def make_id(subprefix: str, slug: str) -> str:
    base = f"{PREFIX}{subprefix}_{slug}"
    if len(base) > 120:
        h = hashlib.sha1(base.encode("utf-8")).hexdigest()[:8]
        base = f"{base[:111]}_{h}"
    return base


class ShardBuilder:
    """Accumulates strictly unique, valence-verified, lint-clean natural product records."""

    def __init__(self) -> None:
        self.records: List[Dict[str, Any]] = []
        prior_paths = [svg_kit.EXPANSION_50K_DIR / f"shard_v2_{i:02d}.jsonl.zst" for i in range(13, SHARD_INDEX)]
        self.seen_ik, self.seen_geom, self.seen_ids = chem_kit.load_prior_shard_dedup(prior_paths)
        self.seen_smiles: set[str] = set()
        self.skipped_valence: int = 0
        self.skipped_lint: int = 0
        self.skipped_dup: int = 0
        self.skipped_tm: int = 0

    def try_add(
        self,
        *,
        subprefix: str,
        slug: str,
        title: str,
        smiles: str,
        collection: str,
        palette: str,
        tags: Sequence[str],
        ontology: Sequence[str],
    ) -> bool:
        if smiles in self.seen_smiles:
            self.skipped_dup += 1
            return False

        iid = make_id(subprefix, slugify(slug))
        if iid in self.seen_ids:
            self.skipped_dup += 1
            return False
        if not svg_kit.VALID_ID_RE.match(iid):
            self.skipped_dup += 1
            return False

        if check_trademark(iid, title, "FigSmith Editorial"):
            self.skipped_tm += 1
            return False

        try:
            ik = chem_kit.canonical_fixed_h_inchikey(smiles)
            if ik in self.seen_ik:
                self.skipped_dup += 1
                return False
            svg, formula, mw = chem_kit.smiles_to_svg(
                smiles,
                title,
                palette=palette,
                validate=True,
            )
        except Exception:
            self.skipped_valence += 1
            return False

        errs = svg_kit.lint_svg_str(svg)
        if errs:
            self.skipped_lint += 1
            return False

        geom_only = COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        if h_geom in self.seen_geom:
            self.skipped_dup += 1
            return False

        self.seen_ids.add(iid)
        self.seen_smiles.add(smiles)
        self.seen_ik.add(ik)
        self.seen_geom.add(h_geom)

        self.records.append(
            {
                "id": iid,
                "title": title,
                "category": "proteins-molecules",
                "collection": collection,
                "palette": palette,
                "tags": list(dict.fromkeys([*tags, "natural_product", "secondary_metabolite"])),
                "ontology": list(dict.fromkeys(ontology)),
                "formula": formula,
                "smiles": smiles,
                "mw": mw,
                "svg": svg,
            }
        )
        return True


def _sub(group: str) -> str:
    """Wrap a non-empty substituent in SMILES branch syntax."""
    return f"({group})" if group else ""


def _sub_pre(group: str) -> str:
    """Prefix substituent before an aromatic/ring atom."""
    return group if group else ""


# =============================================================================
# SECTION 1: POLYPHENOLS, FLAVONOIDS, COUMARINS, STILBENES & LIGNANS (1,600)
# =============================================================================

NAMED_POLYPHENOLS: List[Tuple[str, str, str, str, List[str], List[str]]] = [
    # (slug, title, smiles, palette, tags, ontology)
    # --- Flavones ---
    ("flavone", "Flavone", "O=c1cc(-c2ccccc2)oc2ccccc12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:42491", "flavonoid"]),
    ("chrysin", "Chrysin", "O=c1cc(-c2ccccc2)oc2cc(O)cc(O)c12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:3689", "flavonoid"]),
    ("apigenin", "Apigenin", "O=c1cc(-c2ccc(O)cc2)oc2cc(O)cc(O)c12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:18388", "flavonoid"]),
    ("luteolin", "Luteolin", "O=c1cc(-c2ccc(O)c(O)c2)oc2cc(O)cc(O)c12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:15864", "flavonoid"]),
    ("baicalein", "Baicalein", "O=c1cc(-c2ccccc2)oc2cc(O)c(O)c(O)c12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:68428", "flavonoid"]),
    ("wogonin", "Wogonin", "COc1c(O)cc(O)c2c(=O)cc(-c3ccccc3)oc12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:68427", "flavonoid"]),
    ("oroxylin_a", "Oroxylin A", "COc1c(O)cc2oc(-c3ccccc3)cc(=O)c2c1O", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:75793", "flavonoid"]),
    ("acacetin", "Acacetin", "COc1ccc(-c2cc(=O)c3c(O)cc(O)cc3o2)cc1", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:15479", "flavonoid"]),
    ("diosmetin", "Diosmetin", "COc1ccc(-c2cc(=O)c3c(O)cc(O)cc3o2)cc1O", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:16714", "flavonoid"]),
    ("chrysoeriol", "Chrysoeriol", "COc1cc(-c2cc(=O)c3c(O)cc(O)cc3o2)ccc1O", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:17440", "flavonoid"]),
    ("tricetin", "Tricetin", "O=c1cc(-c2cc(O)c(O)c(O)c2)oc2cc(O)cc(O)c12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:17703", "flavonoid"]),
    ("tricin", "Tricin", "COc1cc(-c2cc(=O)c3c(O)cc(O)cc3o2)cc(OC)c1O", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:28460", "flavonoid"]),
    ("tangeretin", "Tangeretin", "COc1ccc(-c2cc(=O)c3c(OC)c(OC)c(OC)c(OC)c3o2)cc1", "dusty_plum", ["flavone", "polymethoxyflavone", "polyphenol"], ["CHEBI:9407", "flavonoid"]),
    ("nobiletin", "Nobiletin", "COc1ccc(-c2cc(=O)c3c(OC)c(OC)c(OC)c(OC)c3o2)cc1OC", "dusty_plum", ["flavone", "polymethoxyflavone", "polyphenol"], ["CHEBI:7602", "flavonoid"]),
    ("sinensetin", "Sinensetin", "COc1ccc(-c2cc(=O)c3c(OC)c(OC)c(OC)cc3o2)cc1OC", "dusty_plum", ["flavone", "polymethoxyflavone", "polyphenol"], ["CHEBI:9154", "flavonoid"]),
    ("scutellarein", "Scutellarein", "O=c1cc(-c2ccc(O)cc2)oc2cc(O)c(O)c(O)c12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:16395", "flavonoid"]),
    ("hispidulin", "Hispidulin", "COc1c(O)cc2oc(-c3ccc(O)cc3)cc(=O)c2c1O", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:5724", "flavonoid"]),
    ("genkwanin", "Genkwanin", "COc1cc(O)c2c(=O)cc(-c3ccc(O)cc3)oc2c1", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:5287", "flavonoid"]),
    ("techtochrysin", "Techtochrysin", "COc1cc(O)c2c(=O)cc(-c3ccccc3)oc2c1", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:9433", "flavonoid"]),
    ("dihydroxyflavone_7_8", "7,8-Dihydroxyflavone", "O=c1cc(-c2ccccc2)oc2c(O)c(O)ccc12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:64354", "flavonoid"]),
    ("primuletin", "Primuletin", "O=c1cc(-c2ccccc2)oc2cccc(O)c12", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:47916", "flavonoid"]),
    ("cirsimaritin", "Cirsimaritin", "COc1cc2oc(-c3ccc(O)cc3)cc(=O)c2c(O)c1OC", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:67401", "flavonoid"]),
    ("velutin", "Velutin", "COc1cc(O)c2c(=O)cc(-c3ccc(O)c(OC)c3)oc2c1", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:75803", "flavonoid"]),
    ("eupatorin", "Eupatorin", "COc1ccc(-c2cc(=O)c3c(O)c(OC)c(OC)cc3o2)cc1O", "dusty_plum", ["flavone", "flavonoid", "polyphenol"], ["CHEBI:4906", "flavonoid"]),
    # --- Flavonols ---
    ("flavonol", "Flavonol", "O=c1c(O)c(-c2ccccc2)oc2ccccc12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:28802", "flavonoid"]),
    ("galangin", "Galangin", "O=c1c(O)c(-c2ccccc2)oc2cc(O)cc(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:5252", "flavonoid"]),
    ("kaempferol", "Kaempferol", "O=c1c(O)c(-c2ccc(O)cc2)oc2cc(O)cc(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:28499", "flavonoid"]),
    ("quercetin", "Quercetin", "O=c1c(O)c(-c2ccc(O)c(O)c2)oc2cc(O)cc(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:16243", "flavonoid"]),
    ("myricetin", "Myricetin", "O=c1c(O)c(-c2cc(O)c(O)c(O)c2)oc2cc(O)cc(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:18152", "flavonoid"]),
    ("fisetin", "Fisetin", "O=c1c(O)c(-c2ccc(O)c(O)c2)oc2cc(O)ccc12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:5063", "flavonoid"]),
    ("morin", "Morin", "O=c1c(O)c(-c2ccc(O)cc2O)oc2cc(O)cc(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:75096", "flavonoid"]),
    ("isorhamnetin", "Isorhamnetin", "COc1cc(-c2oc3cc(O)cc(O)c3c(=O)c2O)ccc1O", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:17173", "flavonoid"]),
    ("rhamnetin", "Rhamnetin", "COc1cc(O)c2c(=O)c(O)c(-c3ccc(O)c(O)c3)oc2c1", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:28466", "flavonoid"]),
    ("tamarixetin", "Tamarixetin", "COc1ccc(-c2oc3cc(O)cc(O)c3c(=O)c2O)cc1O", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:15960", "flavonoid"]),
    ("kaempferide", "Kaempferide", "COc1ccc(-c2oc3cc(O)cc(O)c3c(=O)c2O)cc1", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:6115", "flavonoid"]),
    ("syringetin", "Syringetin", "COc1cc(-c2oc3cc(O)cc(O)c3c(=O)c2O)cc(OC)c1O", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:18297", "flavonoid"]),
    ("laricitrin", "Laricitrin", "COc1cc(-c2oc3cc(O)cc(O)c3c(=O)c2O)cc(O)c1O", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:69156", "flavonoid"]),
    ("gossypetin", "Gossypetin", "O=c1c(O)c(-c2ccc(O)c(O)c2)oc2c(O)c(O)cc(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:5514", "flavonoid"]),
    ("quercetagetin", "Quercetagetin", "O=c1c(O)c(-c2ccc(O)c(O)c2)oc2cc(O)c(O)c(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:8708", "flavonoid"]),
    ("patuletin", "Patuletin", "COc1c(O)cc2oc(-c3ccc(O)c(O)c3)c(O)c(=O)c2c1O", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:7949", "flavonoid"]),
    ("robinetin", "Robinetin", "O=c1c(O)c(-c2cc(O)c(O)c(O)c2)oc2cc(O)ccc12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:8874", "flavonoid"]),
    ("datiscetin", "Datiscetin", "O=c1c(O)c(-c2ccccc2O)oc2cc(O)cc(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:4325", "flavonoid"]),
    ("herbacetin", "Herbacetin", "O=c1c(O)c(-c2ccc(O)cc2)oc2c(O)c(O)cc(O)c12", "terracotta", ["flavonol", "flavonoid", "polyphenol"], ["CHEBI:5684", "flavonoid"]),
    # --- Flavanones & Flavanonols ---
    ("flavanone", "Flavanone", "O=C1CC(c2ccccc2)Oc2ccccc12", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:28863", "flavonoid"]),
    ("pinocembrin", "Pinocembrin", "O=C1CC(c2ccccc2)Oc2cc(O)cc(O)c12", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:28153", "flavonoid"]),
    ("naringenin", "Naringenin", "O=C1CC(c2ccc(O)cc2)Oc2cc(O)cc(O)c12", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:17846", "flavonoid"]),
    ("eriodictyol", "Eriodictyol", "O=C1CC(c2ccc(O)c(O)c2)Oc2cc(O)cc(O)c12", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:15690", "flavonoid"]),
    ("hesperetin", "Hesperetin", "COc1ccc(C2CC(=O)c3c(O)cc(O)cc3O2)cc1O", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:50774", "flavonoid"]),
    ("homoeriodictyol", "Homoeriodictyol", "COc1cc(C2CC(=O)c3c(O)cc(O)cc3O2)ccc1O", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:5748", "flavonoid"]),
    ("sakuranetin", "Sakuranetin", "COc1cc(O)c2c(c1)OC(c1ccc(O)cc1)CC2=O", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:17268", "flavonoid"]),
    ("isosakuranetin", "Isosakuranetin", "COc1ccc(C2CC(=O)c3c(O)cc(O)cc3O2)cc1", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:28858", "flavonoid"]),
    ("liquiritigenin", "Liquiritigenin", "O=C1CC(c2ccc(O)cc2)Oc2cc(O)ccc12", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:28541", "flavonoid"]),
    ("pinostrobin", "Pinostrobin", "COc1cc(O)c2c(c1)OC(c1ccccc1)CC2=O", "muted_ochre", ["flavanone", "flavonoid", "polyphenol"], ["CHEBI:8212", "flavonoid"]),
    ("taxifolin", "Taxifolin", "O=C1C(O)C(c2ccc(O)c(O)c2)Oc2cc(O)cc(O)c12", "muted_ochre", ["flavanonol", "flavonoid", "polyphenol"], ["CHEBI:17948", "flavonoid"]),
    ("aromadendrin", "Aromadendrin", "O=C1C(O)C(c2ccc(O)cc2)Oc2cc(O)cc(O)c12", "muted_ochre", ["flavanonol", "flavonoid", "polyphenol"], ["CHEBI:28098", "flavonoid"]),
    ("dihydromyricetin", "Dihydromyricetin", "O=C1C(O)C(c2cc(O)c(O)c(O)c2)Oc2cc(O)cc(O)c12", "muted_ochre", ["flavanonol", "flavonoid", "polyphenol"], ["CHEBI:28429", "flavonoid"]),
    ("fustin", "Fustin", "O=C1C(O)C(c2ccc(O)c(O)c2)Oc2cc(O)ccc12", "muted_ochre", ["flavanonol", "flavonoid", "polyphenol"], ["CHEBI:5222", "flavonoid"]),
    # --- Flavanols / Catechins ---
    ("catechin", "Catechin", "Oc1cc(O)c2c(c1)OC(c1ccc(O)c(O)c1)C(O)C2", "sage_teal", ["flavanol", "catechin", "polyphenol"], ["CHEBI:23053", "flavonoid"]),
    ("afzelechin", "Afzelechin", "Oc1cc(O)c2c(c1)OC(c1ccc(O)cc1)C(O)C2", "sage_teal", ["flavanol", "catechin", "polyphenol"], ["CHEBI:16197", "flavonoid"]),
    ("gallocatechin", "Gallocatechin", "Oc1cc(O)c2c(c1)OC(c1cc(O)c(O)c(O)c1)C(O)C2", "sage_teal", ["flavanol", "catechin", "polyphenol"], ["CHEBI:16455", "flavonoid"]),
    ("epicatechin_gallate", "Epicatechin Gallate", "O=C(OC1Cc2c(O)cc(O)cc2OC1c1ccc(O)c(O)c1)c1cc(O)c(O)c(O)c1", "sage_teal", ["flavanol", "catechin", "polyphenol"], ["CHEBI:27926", "flavonoid"]),
    ("epigallocatechin_gallate", "Epigallocatechin Gallate", "O=C(OC1Cc2c(O)cc(O)cc2OC1c1cc(O)c(O)c(O)c1)c1cc(O)c(O)c(O)c1", "sage_teal", ["flavanol", "catechin", "polyphenol"], ["CHEBI:4806", "flavonoid"]),
    ("leucocyanidin", "Leucocyanidin", "Oc1cc(O)c2c(c1)OC(c1ccc(O)c(O)c1)C(O)C2O", "sage_teal", ["flavan_3_4_diol", "flavonoid", "polyphenol"], ["CHEBI:28661", "flavonoid"]),
    # --- Isoflavones & Pterocarpans ---
    ("isoflavone", "Isoflavone", "O=c1c(-c2ccccc2)coc2ccccc12", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:50753", "isoflavonoid"]),
    ("daidzein", "Daidzein", "O=c1c(-c2ccc(O)cc2)coc2cc(O)ccc12", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:28197", "isoflavonoid"]),
    ("genistein", "Genistein", "O=c1c(-c2ccc(O)cc2)coc2cc(O)cc(O)c12", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:28088", "isoflavonoid"]),
    ("glycitein", "Glycitein", "COc1cc2c(=O)c(-c3ccc(O)cc3)coc2cc1O", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:28592", "isoflavonoid"]),
    ("formononetin", "Formononetin", "COc1ccc(-c2coc3cc(O)ccc3c2=O)cc1", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:18088", "isoflavonoid"]),
    ("biochanin_a", "Biochanin A", "COc1ccc(-c2coc3cc(O)cc(O)c3c2=O)cc1", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:16196", "isoflavonoid"]),
    ("prunetin", "Prunetin", "COc1cc(O)c2c(=O)c(-c3ccc(O)cc3)coc2c1", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:28425", "isoflavonoid"]),
    ("calycosin", "Calycosin", "COc1ccc(-c2coc3cc(O)ccc3c2=O)cc1O", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:3333", "isoflavonoid"]),
    ("tectorigenin", "Tectorigenin", "COc1c(O)cc2occ(-c3ccc(O)cc3)c(=O)c2c1O", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:28656", "isoflavonoid"]),
    ("orobol", "Orobol", "O=c1c(-c2ccc(O)c(O)c2)coc2cc(O)cc(O)c12", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:7775", "isoflavonoid"]),
    ("pratensein", "Pratensein", "COc1ccc(-c2coc3cc(O)cc(O)c3c2=O)cc1O", "dusty_plum", ["isoflavone", "flavonoid", "polyphenol"], ["CHEBI:8381", "isoflavonoid"]),
    ("equol", "Equol", "Oc1ccc(C2Cc3ccc(O)cc3OC2)cc1", "dusty_plum", ["isoflavan", "flavonoid", "polyphenol"], ["CHEBI:28424", "isoflavonoid"]),
    ("medicarpin", "Medicarpin", "COc1ccc2c(c1)OC1c3ccc(O)cc3OCC21", "dusty_plum", ["pterocarpan", "isoflavonoid", "polyphenol"], ["CHEBI:17107", "isoflavonoid"]),
    # --- Anthocyanidins ---
    ("flavylium", "Flavylium Cation", "c1ccc(-c2ccc3ccccc3[o+]2)cc1", "terracotta", ["anthocyanidin", "flavylium", "polyphenol"], ["CHEBI:35213", "anthocyanidin"]),
    ("pelargonidin", "Pelargonidin", "Oc1ccc(-c2[o+]c3cc(O)cc(O)c3cc2O)cc1", "terracotta", ["anthocyanidin", "flavylium", "polyphenol"], ["CHEBI:31967", "anthocyanidin"]),
    ("cyanidin", "Cyanidin", "Oc1ccc(-c2[o+]c3cc(O)cc(O)c3cc2O)cc1O", "terracotta", ["anthocyanidin", "flavylium", "polyphenol"], ["CHEBI:16306", "anthocyanidin"]),
    ("delphinidin", "Delphinidin", "Oc1cc(-c2[o+]c3cc(O)cc(O)c3cc2O)cc(O)c1O", "terracotta", ["anthocyanidin", "flavylium", "polyphenol"], ["CHEBI:28783", "anthocyanidin"]),
    ("peonidin", "Peonidin", "COc1cc(-c2[o+]c3cc(O)cc(O)c3cc2O)ccc1O", "terracotta", ["anthocyanidin", "flavylium", "polyphenol"], ["CHEBI:28557", "anthocyanidin"]),
    ("petunidin", "Petunidin", "COc1cc(-c2[o+]c3cc(O)cc(O)c3cc2O)cc(O)c1O", "terracotta", ["anthocyanidin", "flavylium", "polyphenol"], ["CHEBI:28922", "anthocyanidin"]),
    ("malvidin", "Malvidin", "COc1cc(-c2[o+]c3cc(O)cc(O)c3cc2O)cc(OC)c1O", "terracotta", ["anthocyanidin", "flavylium", "polyphenol"], ["CHEBI:28921", "anthocyanidin"]),
    ("apigeninidin", "Apigeninidin", "Oc1ccc(-c2[o+]c3cc(O)cc(O)c3cc2)cc1", "terracotta", ["anthocyanidin", "3_deoxyanthocyanidin", "polyphenol"], ["CHEBI:16019", "anthocyanidin"]),
    ("luteolinidin", "Luteolinidin", "Oc1ccc(-c2[o+]c3cc(O)cc(O)c3cc2)cc1O", "terracotta", ["anthocyanidin", "3_deoxyanthocyanidin", "polyphenol"], ["CHEBI:28467", "anthocyanidin"]),
    # --- Chalcones & Aurones ---
    ("chalcone", "Chalcone", "O=C(C=Cc1ccccc1)c1ccccc1", "muted_ochre", ["chalcone", "flavonoid", "polyphenol"], ["CHEBI:23086", "chalcone"]),
    ("isoliquiritigenin", "Isoliquiritigenin", "O=C(C=Cc1ccc(O)cc1)c1ccc(O)cc1O", "muted_ochre", ["chalcone", "flavonoid", "polyphenol"], ["CHEBI:28337", "chalcone"]),
    ("butein", "Butein", "O=C(C=Cc1ccc(O)c(O)c1)c1ccc(O)cc1O", "muted_ochre", ["chalcone", "flavonoid", "polyphenol"], ["CHEBI:3240", "chalcone"]),
    ("naringenin_chalcone", "Naringenin Chalcone", "O=C(C=Cc1ccc(O)cc1)c1c(O)cc(O)cc1O", "muted_ochre", ["chalcone", "flavonoid", "polyphenol"], ["CHEBI:16807", "chalcone"]),
    ("phloretin", "Phloretin", "O=C(CCc1ccc(O)cc1)c1c(O)cc(O)cc1O", "muted_ochre", ["dihydrochalcone", "flavonoid", "polyphenol"], ["CHEBI:17165", "chalcone"]),
    ("xanthohumol", "Xanthohumol", "COc1c(O)cc(O)c(CC=C(C)C)c1C(=O)C=Cc1ccc(O)cc1", "muted_ochre", ["prenylchalcone", "flavonoid", "polyphenol"], ["CHEBI:64310", "chalcone"]),
    ("cardamonin", "Cardamonin", "COc1cc(O)cc(O)c1C(=O)C=Cc1ccccc1", "muted_ochre", ["chalcone", "flavonoid", "polyphenol"], ["CHEBI:67252", "chalcone"]),
    ("aurone", "Aurone", "O=C1c2ccccc2OC1=Cc1ccccc1", "muted_ochre", ["aurone", "flavonoid", "polyphenol"], ["CHEBI:22676", "aurone"]),
    ("sulfuretin", "Sulfuretin", "O=C1c2ccc(O)cc2OC1=Cc1ccc(O)c(O)c1", "muted_ochre", ["aurone", "flavonoid", "polyphenol"], ["CHEBI:9339", "aurone"]),
    ("aureusidin", "Aureusidin", "O=C1c2c(O)cc(O)cc2OC1=Cc1ccc(O)c(O)c1", "muted_ochre", ["aurone", "flavonoid", "polyphenol"], ["CHEBI:2934", "aurone"]),
    ("hispidol", "Hispidol", "O=C1c2ccc(O)cc2OC1=Cc1ccc(O)cc1", "muted_ochre", ["aurone", "flavonoid", "polyphenol"], ["CHEBI:5723", "aurone"]),
    # --- Coumarins & Furanocoumarins ---
    ("coumarin", "Coumarin", "O=c1ccc2ccccc2o1", "sage_teal", ["coumarin", "benzopyrone", "polyphenol"], ["CHEBI:28794", "coumarin"]),
    ("umbelliferone", "Umbelliferone", "O=c1ccc2ccc(O)cc2o1", "sage_teal", ["coumarin", "hydroxycoumarin", "polyphenol"], ["CHEBI:16493", "coumarin"]),
    ("herniarin", "Herniarin", "COc1ccc2ccc(=O)oc2c1", "sage_teal", ["coumarin", "methoxycoumarin", "polyphenol"], ["CHEBI:16614", "coumarin"]),
    ("esculetin", "Esculetin", "O=c1ccc2cc(O)c(O)cc2o1", "sage_teal", ["coumarin", "hydroxycoumarin", "polyphenol"], ["CHEBI:27688", "coumarin"]),
    ("scopoletin", "Scopoletin", "COc1cc2ccc(=O)oc2cc1O", "sage_teal", ["coumarin", "hydroxycoumarin", "polyphenol"], ["CHEBI:17488", "coumarin"]),
    ("scoparone", "Scoparone", "COc1cc2ccc(=O)oc2cc1OC", "sage_teal", ["coumarin", "methoxycoumarin", "polyphenol"], ["CHEBI:9067", "coumarin"]),
    ("daphnetin", "Daphnetin", "O=c1ccc2ccc(O)c(O)c2o1", "sage_teal", ["coumarin", "hydroxycoumarin", "polyphenol"], ["CHEBI:17029", "coumarin"]),
    ("fraxetin", "Fraxetin", "COc1cc2ccc(=O)oc2c(O)c1O", "sage_teal", ["coumarin", "hydroxycoumarin", "polyphenol"], ["CHEBI:5160", "coumarin"]),
    ("osthole", "Osthole", "COc1ccc2ccc(=O)oc2c1CC=C(C)C", "sage_teal", ["coumarin", "prenylcoumarin", "polyphenol"], ["CHEBI:7809", "coumarin"]),
    ("psoralen", "Psoralen", "O=c1ccc2cc3ccoc3cc2o1", "sage_teal", ["furanocoumarin", "coumarin", "polyphenol"], ["CHEBI:27616", "coumarin"]),
    ("bergapten", "Bergapten", "COc1c2ccoc2cc2oc(=O)ccc12", "sage_teal", ["furanocoumarin", "coumarin", "polyphenol"], ["CHEBI:3075", "coumarin"]),
    ("xanthotoxin", "Xanthotoxin", "COc1c2oc(=O)ccc2cc2ccoc12", "sage_teal", ["furanocoumarin", "coumarin", "polyphenol"], ["CHEBI:28687", "coumarin"]),
    ("isopimpinellin", "Isopimpinellin", "COc1c2ccoc2c(OC)c2oc(=O)ccc12", "sage_teal", ["furanocoumarin", "coumarin", "polyphenol"], ["CHEBI:6056", "coumarin"]),
    ("angelicin", "Angelicin", "O=c1ccc2ccc3occc3c2o1", "sage_teal", ["furanocoumarin", "coumarin", "polyphenol"], ["CHEBI:2715", "coumarin"]),
    ("seselin", "Seselin", "CC1(C)C=Cc2c(ccc3ccc(=O)oc23)O1", "sage_teal", ["pyranocoumarin", "coumarin", "polyphenol"], ["CHEBI:9128", "coumarin"]),
    ("hydroxycoumarin_4", "4-Hydroxycoumarin", "O=c1cc(O)c2ccccc2o1", "sage_teal", ["coumarin", "hydroxycoumarin", "polyphenol"], ["CHEBI:36264", "coumarin"]),
    # --- Chromones & Xanthones ---
    ("chromone", "Chromone", "O=c1ccoc2ccccc12", "muted_ochre", ["chromone", "benzopyrone", "polyphenol"], ["CHEBI:36252", "chromone"]),
    ("noreugenin", "Noreugenin", "Cc1cc(=O)c2c(O)cc(O)cc2o1", "muted_ochre", ["chromone", "polyphenol"], ["CHEBI:38530", "chromone"]),
    ("eugenin", "Eugenin", "COc1cc(O)c2c(=O)cc(C)oc2c1", "muted_ochre", ["chromone", "polyphenol"], ["CHEBI:4902", "chromone"]),
    ("khellin", "Khellin", "COc1c2ccoc2c(OC)c2oc(C)cc(=O)c12", "muted_ochre", ["furanochromone", "chromone", "polyphenol"], ["CHEBI:6136", "chromone"]),
    ("visnagin", "Visnagin", "COc1c2ccoc2cc2oc(C)cc(=O)c12", "muted_ochre", ["furanochromone", "chromone", "polyphenol"], ["CHEBI:9989", "chromone"]),
    ("xanthone", "Xanthone", "O=c1c2ccccc2oc2ccccc12", "muted_ochre", ["xanthone", "polyphenol"], ["CHEBI:38835", "xanthone"]),
    ("euxanthone", "Euxanthone", "O=c1c2c(O)cccc2oc2ccc(O)cc12", "muted_ochre", ["xanthone", "polyphenol"], ["CHEBI:4925", "xanthone"]),
    ("norathyriol", "Norathyriol", "O=c1c2c(O)cc(O)cc2oc2cc(O)c(O)cc12", "muted_ochre", ["xanthone", "polyphenol"], ["CHEBI:7627", "xanthone"]),
    ("alpha_mangostin", "Alpha-Mangostin", "COc1c(CC=C(C)C)c(O)cc2oc3cc(O)c(CC=C(C)C)c(O)c3c(=O)c12", "muted_ochre", ["xanthone", "prenylxanthone", "polyphenol"], ["CHEBI:67250", "xanthone"]),
    # --- Stilbenes, Curcuminoids, Phenolic Acids & Lignans ---
    ("resveratrol", "Resveratrol", "Oc1ccc(C=Cc2cc(O)cc(O)c2)cc1", "dusty_plum", ["stilbene", "polyphenol", "phytoalexin"], ["CHEBI:27881", "stilbenoid"]),
    ("pterostilbene", "Pterostilbene", "COc1cc(C=Cc2ccc(O)cc2)cc(OC)c1", "dusty_plum", ["stilbene", "polyphenol"], ["CHEBI:63940", "stilbenoid"]),
    ("piceatannol", "Piceatannol", "Oc1ccc(C=Cc2cc(O)cc(O)c2)cc1O", "dusty_plum", ["stilbene", "polyphenol"], ["CHEBI:17185", "stilbenoid"]),
    ("oxyresveratrol", "Oxyresveratrol", "Oc1ccc(C=Cc2cc(O)cc(O)c2)c(O)c1", "dusty_plum", ["stilbene", "polyphenol"], ["CHEBI:7862", "stilbenoid"]),
    ("pinosylvin", "Pinosylvin", "Oc1cc(O)cc(C=Cc2ccccc2)c1", "dusty_plum", ["stilbene", "polyphenol"], ["CHEBI:16216", "stilbenoid"]),
    ("dihydroresveratrol", "Dihydroresveratrol", "Oc1ccc(CCc2cc(O)cc(O)c2)cc1", "dusty_plum", ["bibenzyl", "stilbenoid", "polyphenol"], ["CHEBI:67408", "stilbenoid"]),
    ("curcumin", "Curcumin", "COc1cc(C=CC(=O)CC(=O)C=Cc2ccc(O)c(OC)c2)ccc1O", "muted_ochre", ["curcuminoid", "diarylheptanoid", "polyphenol"], ["CHEBI:3962", "curcuminoid"]),
    ("demethoxycurcumin", "Demethoxycurcumin", "COc1cc(C=CC(=O)CC(=O)C=Cc2ccc(O)cc2)ccc1O", "muted_ochre", ["curcuminoid", "diarylheptanoid", "polyphenol"], ["CHEBI:65737", "curcuminoid"]),
    ("bisdemethoxycurcumin", "Bisdemethoxycurcumin", "O=C(CC(=O)C=Cc1ccc(O)cc1)C=Cc1ccc(O)cc1", "muted_ochre", ["curcuminoid", "diarylheptanoid", "polyphenol"], ["CHEBI:65496", "curcuminoid"]),
    ("gingerol_6", "6-Gingerol", "CCCCCC(O)CC(=O)CCc1ccc(O)c(OC)c1", "muted_ochre", ["gingerol", "phenolic", "polyphenol"], ["CHEBI:10136", "polyphenol"]),
    ("shogaol_6", "6-Shogaol", "CCCCCC=CC(=O)CCc1ccc(O)c(OC)c1", "muted_ochre", ["shogaol", "phenolic", "polyphenol"], ["CHEBI:67258", "polyphenol"]),
    ("zingerone", "Zingerone", "COc1cc(CCC(C)=O)ccc1O", "muted_ochre", ["phenolic", "vanilloid", "polyphenol"], ["CHEBI:10126", "polyphenol"]),
    ("cinnamic_acid", "Cinnamic Acid", "O=C(O)C=Cc1ccccc1", "terracotta", ["cinnamic_acid", "phenylpropanoid", "polyphenol"], ["CHEBI:35697", "phenylpropanoid"]),
    ("p_coumaric_acid", "p-Coumaric Acid", "O=C(O)C=Cc1ccc(O)cc1", "terracotta", ["hydroxycinnamic_acid", "phenylpropanoid", "polyphenol"], ["CHEBI:32374", "phenylpropanoid"]),
    ("caffeic_acid", "Caffeic Acid", "O=C(O)C=Cc1ccc(O)c(O)c1", "terracotta", ["hydroxycinnamic_acid", "phenylpropanoid", "polyphenol"], ["CHEBI:36281", "phenylpropanoid"]),
    ("ferulic_acid", "Ferulic Acid", "COc1cc(C=CC(=O)O)ccc1O", "terracotta", ["hydroxycinnamic_acid", "phenylpropanoid", "polyphenol"], ["CHEBI:17620", "phenylpropanoid"]),
    ("sinapic_acid", "Sinapic Acid", "COc1cc(C=CC(=O)O)cc(OC)c1O", "terracotta", ["hydroxycinnamic_acid", "phenylpropanoid", "polyphenol"], ["CHEBI:15713", "phenylpropanoid"]),
    ("rosmarinic_acid", "Rosmarinic Acid", "O=C(O)C(Cc1ccc(O)c(O)c1)OC(=O)C=Cc1ccc(O)c(O)c1", "terracotta", ["depside", "hydroxycinnamic_acid", "polyphenol"], ["CHEBI:50371", "phenylpropanoid"]),
    ("gallic_acid", "Gallic Acid", "O=C(O)c1cc(O)c(O)c(O)c1", "terracotta", ["phenolic_acid", "gallate", "polyphenol"], ["CHEBI:30778", "phenolic_acid"]),
    ("protocatechuic_acid", "Protocatechuic Acid", "O=C(O)c1ccc(O)c(O)c1", "terracotta", ["phenolic_acid", "polyphenol"], ["CHEBI:36062", "phenolic_acid"]),
    ("vanillic_acid", "Vanillic Acid", "COc1cc(C(=O)O)ccc1O", "terracotta", ["phenolic_acid", "polyphenol"], ["CHEBI:30816", "phenolic_acid"]),
    ("syringic_acid", "Syringic Acid", "COc1cc(C(=O)O)cc(OC)c1O", "terracotta", ["phenolic_acid", "polyphenol"], ["CHEBI:17671", "phenolic_acid"]),
    ("ellagic_acid", "Ellagic Acid", "O=c1oc2c(O)c(O)cc3c(=O)oc4c(O)c(O)cc1c4c23", "terracotta", ["ellagitannin_core", "polyphenol"], ["CHEBI:4775", "polyphenol"]),
    ("honokiol", "Honokiol", "C=CCc1ccc(O)c(-c2ccc(O)c(CC=C)c2)c1", "sage_teal", ["neolignan", "lignan", "polyphenol"], ["CHEBI:5755", "lignan"]),
    ("magnolol", "Magnolol", "C=CCc1ccc(O)c(-c2cc(CC=C)ccc2O)c1", "sage_teal", ["neolignan", "lignan", "polyphenol"], ["CHEBI:6668", "lignan"]),
    ("enterodiol", "Enterodiol", "Oc1cccc(CC(CO)C(CO)Cc2cccc(O)c2)c1", "sage_teal", ["lignan", "enterolignan", "polyphenol"], ["CHEBI:4812", "lignan"]),
    ("enterolactone", "Enterolactone", "O=C1OCC(Cc2cccc(O)c2)C1Cc1cccc(O)c1", "sage_teal", ["lignan", "enterolignan", "polyphenol"], ["CHEBI:4813", "lignan"]),
    ("matairesinol", "Matairesinol", "COc1cc(CC2COC(=O)C2Cc2ccc(O)c(OC)c2)ccc1O", "sage_teal", ["lignan", "polyphenol"], ["CHEBI:6697", "lignan"]),
    ("pinoresinol", "Pinoresinol", "COc1cc(C2OCC3C(c4ccc(O)c(OC)c4)OCC23)ccc1O", "sage_teal", ["lignan", "furofuran_lignan", "polyphenol"], ["CHEBI:28426", "lignan"]),
    ("sesamin", "Sesamin", "c1cc2c(cc1C1OCC3C(c4ccc5c(c4)OCO5)OCC13)OCO2", "sage_teal", ["lignan", "furofuran_lignan", "polyphenol"], ["CHEBI:9129", "lignan"]),
    ("podophyllotoxin_core", "Podophyllotoxin Core", "COc1cc(C2c3cc4c(cc3C(O)C3COC(=O)C23)OCO4)cc(OC)c1OC", "sage_teal", ["lignan", "aryltetralin_lignan", "polyphenol"], ["CHEBI:8275", "lignan"]),
    ("nordihydroguaiaretic_acid", "Nordihydroguaiaretic Acid", "CC(Cc1ccc(O)c(O)c1)C(C)Cc1ccc(O)c(O)c1", "sage_teal", ["lignan", "catechol", "polyphenol"], ["CHEBI:7629", "lignan"]),
]


def build_polyphenols(builder: ShardBuilder, quota: int) -> int:
    start = len(builder.records)
    coll = "Polyphenols, Flavonoids & Lignans"

    # 1A. Canonical named polyphenols
    for slug, title, smi, pal, tags, onto in NAMED_POLYPHENOLS:
        if len(builder.records) - start >= quota:
            return len(builder.records) - start
        builder.try_add(
            subprefix="poly",
            slug=slug,
            title=title,
            smiles=smi,
            collection=coll,
            palette=pal,
            tags=tags,
            ontology=onto,
        )

    # Biosynthetic substituent libraries
    ar_subs_a = [
        ("h", "", ""),
        ("oh", "Hydroxy", "O"),
        ("ome", "Methoxy", "OC"),
        ("me", "Methyl", "C"),
        ("prenyl", "Prenyl", "CC=C(C)C"),
        ("oac", "Acetoxy", "OC(=O)C"),
        ("oso3h", "Sulfooxy", "OS(=O)(=O)O"),
    ]
    ar_subs_b = [
        ("h", "", ""),
        ("oh", "Hydroxy", "O"),
        ("ome", "Methoxy", "OC"),
        ("me", "Methyl", "C"),
        ("oac", "Acetoxy", "OC(=O)C"),
        ("oet", "Ethoxy", "OCC"),
    ]

    # 1B. Flavone biosynthetic matrix: C5, C7, C8, C3', C4'
    # SMILES: O=c1cc(-c2cc({r3p})c({r4p})cc2)oc2c({r8})c({r7})cc({r5})c12
    for s5, n5, g5 in ar_subs_a[:4]:
        for s7, n7, g7 in ar_subs_a:
            for s8, n8, g8 in ar_subs_a[:5]:
                for s4p, n4p, g4p in ar_subs_b[:5]:
                    if len(builder.records) - start >= 520:
                        break
                    if not (g5 or g7 or g8 or g4p):
                        continue
                    smi = f"O=c1cc(-c2ccc{_sub(g4p)}cc2)oc2c{_sub(g8)}c{_sub(g7)}cc{_sub(g5)}c12"
                    parts = [p for p in (
                        f"5-{n5}" if n5 else "",
                        f"7-{n7}" if n7 else "",
                        f"8-{n8}" if n8 else "",
                        f"4'-{n4p}" if n4p else "",
                    ) if p]
                    title = f"{'-'.join(parts)} Flavone"
                    slug = f"flavone_5{s5}_7{s7}_8{s8}_4p{s4p}"
                    builder.try_add(
                        subprefix="flav",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="dusty_plum",
                        tags=["flavone", "flavonoid", "polyphenol"],
                        ontology=["CHEBI:47916", "flavonoid"],
                    )

    # 1C. Flavonol (3-hydroxy/3-methoxy/3-acetoxyflavone) matrix
    c3_opts = [
        ("oh", "3-Hydroxy", "O"),
        ("ome", "3-Methoxy", "OC"),
        ("oac", "3-Acetoxy", "OC(=O)C"),
    ]
    for s3, n3, g3 in c3_opts:
        for s6, n6, g6 in ar_subs_a[:5]:
            for s7, n7, g7 in ar_subs_a[:5]:
                for s3p, n3p, g3p in ar_subs_b[:4]:
                    for s4p, n4p, g4p in ar_subs_b[:4]:
                        if len(builder.records) - start >= 820:
                            break
                        smi = f"O=c1c{_sub(g3)}c(-c2ccc{_sub(g4p)}c{_sub(g3p)}c2)oc2cc{_sub(g7)}c{_sub(g6)}c(O)c12"
                        parts = [p for p in (
                            n3,
                            f"6-{n6}" if n6 else "",
                            f"7-{n7}" if n7 else "",
                            f"3'-{n3p}" if n3p else "",
                            f"4'-{n4p}" if n4p else "",
                        ) if p]
                        title = f"{'-'.join(parts)} 5-Hydroxyflavonol"
                        slug = f"flavonol_3{s3}_6{s6}_7{s7}_3p{s3p}_4p{s4p}"
                        builder.try_add(
                            subprefix="flvl",
                            slug=slug,
                            title=title,
                            smiles=smi,
                            collection=coll,
                            palette="terracotta",
                            tags=["flavonol", "flavonoid", "polyphenol"],
                            ontology=["CHEBI:28802", "flavonoid"],
                        )

    # 1D. Flavanone & Isoflavone biosynthetic matrices
    for s6, n6, g6 in ar_subs_a[:5]:
        for s7, n7, g7 in ar_subs_a[:6]:
            for s3p, n3p, g3p in ar_subs_b[:4]:
                for s4p, n4p, g4p in ar_subs_b[:4]:
                    if len(builder.records) - start >= 1020:
                        break
                    smi = f"O=C1CC(c2ccc{_sub(g4p)}c{_sub(g3p)}c2)Oc2cc{_sub(g7)}c{_sub(g6)}c(O)c12"
                    parts = [p for p in (
                        f"6-{n6}" if n6 else "",
                        f"7-{n7}" if n7 else "",
                        f"3'-{n3p}" if n3p else "",
                        f"4'-{n4p}" if n4p else "",
                    ) if p]
                    title = f"{'-'.join(parts) or '5-Hydroxy'} Flavanone"
                    slug = f"flavanone_6{s6}_7{s7}_3p{s3p}_4p{s4p}"
                    builder.try_add(
                        subprefix="flvn",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="muted_ochre",
                        tags=["flavanone", "flavonoid", "polyphenol"],
                        ontology=["CHEBI:28863", "flavonoid"],
                    )

    for s5, n5, g5 in ar_subs_a[:4]:
        for s6, n6, g6 in ar_subs_a[:5]:
            for s7, n7, g7 in ar_subs_a[:5]:
                for s4p, n4p, g4p in ar_subs_b[:5]:
                    if len(builder.records) - start >= 1180:
                        break
                    smi = f"O=c1c(-c2ccc{_sub(g4p)}cc2)coc2cc{_sub(g7)}c{_sub(g6)}c{_sub(g5)}c12"
                    parts = [p for p in (
                        f"5-{n5}" if n5 else "",
                        f"6-{n6}" if n6 else "",
                        f"7-{n7}" if n7 else "",
                        f"4'-{n4p}" if n4p else "",
                    ) if p]
                    title = f"{'-'.join(parts) or 'Unsubstituted'} Isoflavone"
                    slug = f"isoflav_5{s5}_6{s6}_7{s7}_4p{s4p}"
                    builder.try_add(
                        subprefix="isof",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="dusty_plum",
                        tags=["isoflavone", "isoflavonoid", "polyphenol"],
                        ontology=["CHEBI:50753", "isoflavonoid"],
                    )

    # 1E. Coumarin & Chromone biosynthetic matrix
    c4_coum = [
        ("h", "", ""),
        ("me", "4-Methyl", "C"),
        ("oh", "4-Hydroxy", "O"),
        ("ph", "4-Phenyl", "c3ccccc3"),
    ]
    for s4, n4, g4 in c4_coum:
        for s6, n6, g6 in ar_subs_a[:5]:
            for s7, n7, g7 in ar_subs_a[:6]:
                for s8, n8, g8 in ar_subs_a[:5]:
                    if len(builder.records) - start >= 1340:
                        break
                    smi = f"O=c1cc{_sub(g4)}c2cc{_sub(g6)}c{_sub(g7)}c{_sub(g8)}c2o1"
                    parts = [p for p in (
                        n4,
                        f"6-{n6}" if n6 else "",
                        f"7-{n7}" if n7 else "",
                        f"8-{n8}" if n8 else "",
                    ) if p]
                    title = f"{'-'.join(parts) or 'Parent'} Coumarin"
                    slug = f"coum_4{s4}_6{s6}_7{s7}_8{s8}"
                    builder.try_add(
                        subprefix="coum",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="sage_teal",
                        tags=["coumarin", "benzopyrone", "polyphenol"],
                        ontology=["CHEBI:28794", "coumarin"],
                    )

    # 1F. Chalcone, Stilbene, Xanthone & Hydroxycinnamate Ester/Amide matrices
    for s4p, n4p, g4p in ar_subs_a[:5]:
        for s6p, n6p, g6p in ar_subs_a[:4]:
            for s3, n3, g3 in ar_subs_b[:4]:
                for s4, n4, g4 in ar_subs_b[:4]:
                    if len(builder.records) - start >= 1450:
                        break
                    smi = f"O=C(C=Cc1ccc{_sub(g4)}c{_sub(g3)}c1)c1c(O)cc{_sub(g4p)}cc1{_sub(g6p)}"
                    parts = [p for p in (
                        f"4'-{n4p}" if n4p else "",
                        f"6'-{n6p}" if n6p else "",
                        f"3-{n3}" if n3 else "",
                        f"4-{n4}" if n4 else "",
                    ) if p]
                    title = f"{'-'.join(parts) or '2-Hydroxy'} Chalcone"
                    slug = f"chalc_4p{s4p}_6p{s6p}_3{s3}_4{s4}"
                    builder.try_add(
                        subprefix="chal",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="muted_ochre",
                        tags=["chalcone", "flavonoid", "polyphenol"],
                        ontology=["CHEBI:23086", "chalcone"],
                    )

    for s3, n3, g3 in ar_subs_a[:4]:
        for s5, n5, g5 in ar_subs_a[:4]:
            for s3p, n3p, g3p in ar_subs_b[:4]:
                for s4p, n4p, g4p in ar_subs_b[:4]:
                    if len(builder.records) - start >= 1530:
                        break
                    smi = f"c1c{_sub(g3)}cc{_sub(g5)}cc1C=Cc1ccc{_sub(g4p)}c{_sub(g3p)}c1"
                    parts = [p for p in (
                        f"3-{n3}" if n3 else "",
                        f"5-{n5}" if n5 else "",
                        f"3'-{n3p}" if n3p else "",
                        f"4'-{n4p}" if n4p else "",
                    ) if p]
                    title = f"{'-'.join(parts) or 'Parent'} Stilbene"
                    slug = f"stilb_3{s3}_5{s5}_3p{s3p}_4p{s4p}"
                    builder.try_add(
                        subprefix="stil",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="dusty_plum",
                        tags=["stilbene", "stilbenoid", "polyphenol"],
                        ontology=["CHEBI:26776", "stilbenoid"],
                    )

    # Phenolic acid esters & hydroxycinnamamides
    acyl_donors = [
        ("p_coumaroyl", "p-Coumarate", "O=C({tail})C=Cc1ccc(O)cc1"),
        ("caffeoyl", "Caffeate", "O=C({tail})C=Cc1ccc(O)c(O)c1"),
        ("feruloyl", "Ferulate", "COc1cc(C=CC(=O){tail})ccc1O"),
        ("sinapoyl", "Sinapate", "COc1cc(C=CC(=O){tail})cc(OC)c1O"),
        ("galloyl", "Gallate", "O=C({tail})c1cc(O)c(O)c(O)c1"),
        ("vanilloyl", "Vanillate", "COc1cc(C(=O){tail})ccc1O"),
        ("syringoyl", "Syringate", "COc1cc(C(=O){tail})cc(OC)c1O"),
        ("protocatechuoyl", "Protocatechuate", "O=C({tail})c1ccc(O)c(O)c1"),
    ]
    alcohol_amine_tails = [
        ("methyl", "Methyl", "OC"),
        ("ethyl", "Ethyl", "OCC"),
        ("propyl", "Propyl", "OCCC"),
        ("butyl", "Butyl", "OCCCC"),
        ("isobutyl", "Isobutyl", "OCC(C)C"),
        ("prenyl", "Prenyl", "OCC=C(C)C"),
        ("phenethyl", "Phenethyl", "OCCc2ccccc2"),
        ("benzyl", "Benzyl", "OCc2ccccc2"),
        ("tyramine", "Tyramide", "NCCc2ccc(O)cc2"),
        ("dopamine", "Dopamide", "NCCc2ccc(O)c(O)c2"),
        ("serotonin", "Serotonamide", "NCCc2c[nH]c3ccc(O)cc23"),
        ("putrescine", "Putrescinamide", "NCCCCN"),
        ("agmatine_core", "Aminobutylamide", "NCCCCNC(=N)N"),
        ("glycine", "Glycinamide", "NCC(=O)O"),
    ]
    for ac_slug, ac_name, ac_tmpl in acyl_donors:
        for t_slug, t_name, t_smi in alcohol_amine_tails:
            if len(builder.records) - start >= quota:
                break
            smi = ac_tmpl.format(tail=t_smi)
            title = f"{t_name} {ac_name}"
            slug = f"phen_{t_slug}_{ac_slug}"
            builder.try_add(
                subprefix="phen",
                slug=slug,
                title=title,
                smiles=smi,
                collection=coll,
                palette="terracotta",
                tags=["phenolic_acid", "phenylpropanoid", "polyphenol"],
                ontology=["CHEBI:26195", "phenylpropanoid"],
            )

    # Extra xanthone & anthocyanidin derivatives if still below quota
    for s1, n1, g1 in ar_subs_a[:5]:
        for s3, n3, g3 in ar_subs_a[:5]:
            for s6, n6, g6 in ar_subs_a[:5]:
                for s7, n7, g7 in ar_subs_b[:4]:
                    if len(builder.records) - start >= quota:
                        break
                    smi = f"O=c1c2c{_sub(g1)}cc{_sub(g3)}cc2oc2cc{_sub(g6)}c{_sub(g7)}cc12"
                    parts = [p for p in (
                        f"1-{n1}" if n1 else "",
                        f"3-{n3}" if n3 else "",
                        f"6-{n6}" if n6 else "",
                        f"7-{n7}" if n7 else "",
                    ) if p]
                    title = f"{'-'.join(parts) or 'Parent'} Xanthone"
                    slug = f"xanth_1{s1}_3{s3}_6{s6}_7{s7}"
                    builder.try_add(
                        subprefix="xant",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="muted_ochre",
                        tags=["xanthone", "polyphenol"],
                        ontology=["CHEBI:38835", "xanthone"],
                    )

    return len(builder.records) - start


# =============================================================================
# SECTION 2: ALKALOIDS (1,400)
# =============================================================================

NAMED_ALKALOIDS: List[Tuple[str, str, str, str, List[str], List[str]]] = [
    # --- Indole, Tryptamine, Beta-Carboline & Carbazole ---
    ("tryptamine", "Tryptamine", "NCCc1c[nH]c2ccccc12", "slate_blue", ["indole_alkaloid", "tryptamine", "alkaloid"], ["CHEBI:16765", "alkaloid"]),
    ("n_methyltryptamine", "N-Methyltryptamine", "CNCCc1c[nH]c2ccccc12", "slate_blue", ["indole_alkaloid", "tryptamine", "alkaloid"], ["CHEBI:27646", "alkaloid"]),
    ("dmt", "N,N-Dimethyltryptamine", "CN(C)CCc1c[nH]c2ccccc12", "slate_blue", ["indole_alkaloid", "tryptamine", "alkaloid"], ["CHEBI:4412", "alkaloid"]),
    ("meo_5_dmt", "5-Methoxy-N,N-Dimethyltryptamine", "COc1ccc2[nH]cc(CCN(C)C)c2c1", "slate_blue", ["indole_alkaloid", "tryptamine", "alkaloid"], ["CHEBI:28445", "alkaloid"]),
    ("bufotenine", "Bufotenine", "CN(C)CCc1c[nH]c2ccc(O)cc12", "slate_blue", ["indole_alkaloid", "tryptamine", "alkaloid"], ["CHEBI:3212", "alkaloid"]),
    ("psilocin", "Psilocin", "CN(C)CCc1c[nH]c2cccc(O)c12", "slate_blue", ["indole_alkaloid", "tryptamine", "alkaloid"], ["CHEBI:8613", "alkaloid"]),
    ("serotonin", "Serotonin", "NCCc1c[nH]c2ccc(O)cc12", "slate_blue", ["indole_alkaloid", "tryptamine", "alkaloid"], ["CHEBI:28790", "alkaloid"]),
    ("melatonin", "Melatonin", "COc1ccc2[nH]cc(CCNC(C)=O)c2c1", "slate_blue", ["indole_alkaloid", "tryptamine", "alkaloid"], ["CHEBI:16796", "alkaloid"]),
    ("gramine", "Gramine", "CN(C)Cc1c[nH]c2ccccc12", "slate_blue", ["indole_alkaloid", "alkaloid"], ["CHEBI:5517", "alkaloid"]),
    ("norharmane", "Norharmane", "c1ccc2c(c1)[nH]c1ccncc21", "slate_blue", ["beta_carboline", "indole_alkaloid", "alkaloid"], ["CHEBI:50026", "alkaloid"]),
    ("harmane", "Harmane", "Cc1nccc2c3ccccc3[nH]c12", "slate_blue", ["beta_carboline", "indole_alkaloid", "alkaloid"], ["CHEBI:5641", "alkaloid"]),
    ("harmine", "Harmine", "COc1ccc2c(c1)[nH]c1c(C)nccc21", "slate_blue", ["beta_carboline", "indole_alkaloid", "alkaloid"], ["CHEBI:5643", "alkaloid"]),
    ("harmol", "Harmol", "Cc1nccc2c3ccc(O)cc3[nH]c12", "slate_blue", ["beta_carboline", "indole_alkaloid", "alkaloid"], ["CHEBI:5644", "alkaloid"]),
    ("harmaline", "Harmaline", "COc1ccc2c(c1)[nH]c1c(C)=NCCc21", "slate_blue", ["beta_carboline", "indole_alkaloid", "alkaloid"], ["CHEBI:5640", "alkaloid"]),
    ("harmalol", "Harmalol", "CC1=NCCc2c1[nH]c1cc(O)ccc21", "slate_blue", ["beta_carboline", "indole_alkaloid", "alkaloid"], ["CHEBI:5642", "alkaloid"]),
    ("tetrahydroharmine", "Tetrahydroharmine", "COc1ccc2c(c1)[nH]c1c2CCNC1C", "slate_blue", ["beta_carboline", "indole_alkaloid", "alkaloid"], ["CHEBI:9480", "alkaloid"]),
    ("carbazole", "Carbazole", "c1ccc2c(c1)[nH]c1ccccc21", "slate_blue", ["carbazole", "indole_alkaloid", "alkaloid"], ["CHEBI:35584", "alkaloid"]),
    ("murrayanine", "Murrayanine", "COc1cc(C=O)cc2c1[nH]c1ccccc21", "slate_blue", ["carbazole", "indole_alkaloid", "alkaloid"], ["CHEBI:7053", "alkaloid"]),
    ("ellipticine", "Ellipticine", "Cc1c2[nH]c3ccccc3c2c(C)c2ccncc12", "slate_blue", ["indole_alkaloid", "alkaloid"], ["CHEBI:4776", "alkaloid"]),
    ("yohimbine_core", "Yohimbine Core", "COC(=O)C1C(O)CCC2CN3CCc4c([nH]c5ccccc45)C3CC12", "slate_blue", ["indole_alkaloid", "yohimbane", "alkaloid"], ["CHEBI:10093", "alkaloid"]),
    ("ibogaine_core", "Ibogaine Core", "CCC1CC2CC3C(N2CC1)c1c(CC3)[nH]c2ccc(OC)cc12", "slate_blue", ["indole_alkaloid", "iboga", "alkaloid"], ["CHEBI:5856", "alkaloid"]),
    ("ergoline_core", "Ergoline Core", "CN1CC(C(=O)N)C=C2c3cccc4[nH]cc(c34)CC21", "slate_blue", ["ergoline", "indole_alkaloid", "alkaloid"], ["CHEBI:4835", "alkaloid"]),
    ("physostigmine", "Physostigmine", "CNC(=O)Oc1ccc2c(c1)C1(C)CCN(C)C1N2C", "slate_blue", ["indole_alkaloid", "carbamate", "alkaloid"], ["CHEBI:8182", "alkaloid"]),
    ("rutaecarpine", "Rutaecarpine", "O=c1c2ccccc2nc2n1CCc1c2[nH]c2ccccc12", "slate_blue", ["indole_alkaloid", "quinazolinocarboline", "alkaloid"], ["CHEBI:8936", "alkaloid"]),
    # --- Isoquinoline, Benzylisoquinoline, Protoberberine & Aporphine ---
    ("isoquinoline", "Isoquinoline", "c1ccc2cnccc2c1", "dusty_plum", ["isoquinoline", "alkaloid"], ["CHEBI:35591", "alkaloid"]),
    ("salsolinol", "Salsolinol", "CC1NCCc2cc(O)c(O)cc21", "dusty_plum", ["tetrahydroisoquinoline", "alkaloid"], ["CHEBI:28926", "alkaloid"]),
    ("salsoline", "Salsoline", "COc1cc2c(cc1O)C(C)NCC2", "dusty_plum", ["tetrahydroisoquinoline", "alkaloid"], ["CHEBI:9004", "alkaloid"]),
    ("mescaline", "Mescaline", "COc1cc(CCN)cc(OC)c1OC", "dusty_plum", ["phenethylamine", "alkaloid"], ["CHEBI:6776", "alkaloid"]),
    ("papaverine", "Papaverine", "COc1ccc(Cc2nccc3cc(OC)c(OC)cc23)cc1OC", "dusty_plum", ["benzylisoquinoline", "alkaloid"], ["CHEBI:7916", "alkaloid"]),
    ("laudanosine", "Laudanosine", "COc1ccc(CC2c3cc(OC)c(OC)cc3CCN2C)cc1OC", "dusty_plum", ["benzylisoquinoline", "alkaloid"], ["CHEBI:6391", "alkaloid"]),
    ("reticuline", "Reticuline", "COc1ccc(CC2c3cc(OC)c(O)cc3CCN2C)cc1O", "dusty_plum", ["benzylisoquinoline", "alkaloid"], ["CHEBI:16220", "alkaloid"]),
    ("coclaurine", "Coclaurine", "COc1cc2c(cc1O)C(Cc1ccc(O)cc1)NCC2", "dusty_plum", ["benzylisoquinoline", "alkaloid"], ["CHEBI:15800", "alkaloid"]),
    ("berberine", "Berberine", "COc1ccc2cc3c4cc5c(cc4CC[n+]3cc2c1OC)OCO5", "dusty_plum", ["protoberberine", "isoquinoline", "alkaloid"], ["CHEBI:16118", "alkaloid"]),
    ("palmatine", "Palmatine", "COc1ccc2cc3c4cc(OC)c(OC)cc4CC[n+]3cc2c1OC", "dusty_plum", ["protoberberine", "isoquinoline", "alkaloid"], ["CHEBI:7893", "alkaloid"]),
    ("canadine", "Canadine", "COc1ccc2c(c1OC)CN1CCc3cc4c(cc3C1C2)OCO4", "dusty_plum", ["protoberberine", "isoquinoline", "alkaloid"], ["CHEBI:3360", "alkaloid"]),
    ("nuciferine", "Nuciferine", "COc1cc2c3c(c1OC)-c1ccccc1CC3N(C)CC2", "dusty_plum", ["aporphine", "isoquinoline", "alkaloid"], ["CHEBI:7663", "alkaloid"]),
    ("apomorphine", "Apomorphine", "CN1CCc2cccc3c2C1Cc1ccc(O)c(O)c1-3", "dusty_plum", ["aporphine", "isoquinoline", "alkaloid"], ["CHEBI:2792", "alkaloid"]),
    ("boldine", "Boldine", "COc1cc2c(c(O)c1OC)-c1cc(O)c(OC)cc1CC2N(C)C", "dusty_plum", ["aporphine", "isoquinoline", "alkaloid"], ["CHEBI:3144", "alkaloid"]),
    ("glaucine", "Glaucine", "COc1cc2c3c(c1OC)-c1cc(OC)c(OC)cc1CC3N(C)CC2", "dusty_plum", ["aporphine", "isoquinoline", "alkaloid"], ["CHEBI:5341", "alkaloid"]),
    # --- Quinoline, Quinazoline, Acridone & Furoquinoline ---
    ("quinoline", "Quinoline", "c1ccc2ncccc2c1", "lab_graphite", ["quinoline", "alkaloid"], ["CHEBI:17362", "alkaloid"]),
    ("dictamnine", "Dictamnine", "COc1c2ccoc2nc2ccccc12", "lab_graphite", ["furoquinoline", "quinoline", "alkaloid"], ["CHEBI:4544", "alkaloid"]),
    ("skimmianine", "Skimmianine", "COc1ccc2c(OC)c3ccoc3nc2c1OC", "lab_graphite", ["furoquinoline", "quinoline", "alkaloid"], ["CHEBI:9174", "alkaloid"]),
    ("camptothecin_core", "Camptothecin Core", "CCc1c(O)c(=O)occ1-c1cc2c(c(=O)n2Cc2nc3ccccc3cc21)C", "lab_graphite", ["quinoline", "alkaloid"], ["CHEBI:27656", "alkaloid"]),
    ("quinine_core", "Quinine Core", "C=CC1CN2CCC1CC2C(O)c1ccnc2ccc(OC)cc12", "lab_graphite", ["cinchona", "quinoline", "alkaloid"], ["CHEBI:15854", "alkaloid"]),
    ("cinchonine_core", "Cinchonine Core", "C=CC1CN2CCC1CC2C(O)c1ccnc2ccccc12", "lab_graphite", ["cinchona", "quinoline", "alkaloid"], ["CHEBI:3702", "alkaloid"]),
    ("vasicine", "Vasicine", "OC1CCN2Cc3ccccc3N=C21", "lab_graphite", ["quinazoline", "alkaloid"], ["CHEBI:9930", "alkaloid"]),
    ("vasicinone", "Vasicinone", "O=c1c2ccccc2nc2n1CCC2O", "lab_graphite", ["quinazoline", "alkaloid"], ["CHEBI:9931", "alkaloid"]),
    ("acridone", "Acridone", "O=c1c2ccccc2[nH]c2ccccc12", "lab_graphite", ["acridone", "alkaloid"], ["CHEBI:38547", "alkaloid"]),
    ("arborinine", "Arborinine", "COc1cc(OC)c2c(=O)c3ccccc3n(C)c2c1O", "lab_graphite", ["acridone", "alkaloid"], ["CHEBI:2814", "alkaloid"]),
    ("graveoline", "Graveoline", "Cn1c(-c2ccc3c(c2)OCO3)cc(=O)c2ccccc21", "lab_graphite", ["quinolone", "quinoline", "alkaloid"], ["CHEBI:5526", "alkaloid"]),
    # --- Purine & Xanthine ---
    ("xanthine", "Xanthine", "O=c1[nH]c(=O)c2[nH]cnc2[nH]1", "slate_blue", ["purine", "xanthine", "alkaloid"], ["CHEBI:17712", "alkaloid"]),
    ("caffeine", "Caffeine", "Cn1cnc2c1c(=O)n(C)c(=O)n2C", "slate_blue", ["purine", "xanthine", "alkaloid"], ["CHEBI:27732", "alkaloid"]),
    ("theobromine", "Theobromine", "Cn1cnc2c1c(=O)[nH]c(=O)n2C", "slate_blue", ["purine", "xanthine", "alkaloid"], ["CHEBI:28946", "alkaloid"]),
    ("theophylline", "Theophylline", "Cn1c2[nH]cnc2c(=O)n(C)c1=O", "slate_blue", ["purine", "xanthine", "alkaloid"], ["CHEBI:28177", "alkaloid"]),
    ("paraxanthine", "Paraxanthine", "Cn1cnc2[nH]c(=O)n(C)c(=O)c21", "slate_blue", ["purine", "xanthine", "alkaloid"], ["CHEBI:25858", "alkaloid"]),
    ("theacrine", "Theacrine", "Cn1c(=O)c2c(n(C)c(=O)n2C)n(C)c1=O", "slate_blue", ["purine", "xanthine", "alkaloid"], ["CHEBI:66789", "alkaloid"]),
    # --- Pyridine, Piperidine, Pyrrolidine, Tropane & Quinolizidine ---
    ("nicotine", "Nicotine", "CN1CCCC1c1cccnc1", "sage_teal", ["pyridine", "pyrrolidine", "alkaloid"], ["CHEBI:18723", "alkaloid"]),
    ("nornicotine", "Nornicotine", "c1cc(C2CCCN2)cnc1", "sage_teal", ["pyridine", "pyrrolidine", "alkaloid"], ["CHEBI:28209", "alkaloid"]),
    ("anabasine", "Anabasine", "c1cc(C2CCCCN2)cnc1", "sage_teal", ["pyridine", "piperidine", "alkaloid"], ["CHEBI:2678", "alkaloid"]),
    ("cotinine", "Cotinine", "CN1C(=O)CCC1c1cccnc1", "sage_teal", ["pyridine", "alkaloid"], ["CHEBI:68641", "alkaloid"]),
    ("myosmine", "Myosmine", "c1cc(C2=NCCC2)cnc1", "sage_teal", ["pyridine", "alkaloid"], ["CHEBI:7081", "alkaloid"]),
    ("arecoline", "Arecoline", "COC(=O)C1=CCCN(C)C1", "sage_teal", ["pyridine", "alkaloid"], ["CHEBI:2827", "alkaloid"]),
    ("trigonelline", "Trigonelline", "C[n+]1cccc(C(=O)[O-])c1", "sage_teal", ["pyridine", "betaine", "alkaloid"], ["CHEBI:18123", "alkaloid"]),
    ("ricinine", "Ricinine", "COc1cc(C#N)c(=O)n(C)c1", "sage_teal", ["pyridine", "alkaloid"], ["CHEBI:8854", "alkaloid"]),
    ("coniine", "Coniine", "CCCC1CCCCN1", "sage_teal", ["piperidine", "alkaloid"], ["CHEBI:3853", "alkaloid"]),
    ("pelletierine", "Pelletierine", "CC(=O)CC1CCCCN1", "sage_teal", ["piperidine", "alkaloid"], ["CHEBI:7961", "alkaloid"]),
    ("lobeline", "Lobeline", "CN1C(CC(=O)c2ccccc2)CCCC1CC(O)c1ccccc1", "sage_teal", ["piperidine", "alkaloid"], ["CHEBI:6513", "alkaloid"]),
    ("piperine", "Piperine", "O=C(C=CC=Cc1ccc2c(c1)OCO2)N1CCCCC1", "sage_teal", ["piperidine", "piperamide", "alkaloid"], ["CHEBI:28821", "alkaloid"]),
    ("piperlongumine", "Piperlongumine", "COc1cc(C=CC(=O)N2CCC=CC2=O)cc(OC)c1OC", "sage_teal", ["piperidine", "alkaloid"], ["CHEBI:67256", "alkaloid"]),
    ("hygrine", "Hygrine", "CC(=O)CC1CCCN1C", "sage_teal", ["pyrrolidine", "alkaloid"], ["CHEBI:5792", "alkaloid"]),
    ("tropine", "Tropine", "CN1C2CCC1CC(O)C2", "sage_teal", ["tropane", "alkaloid"], ["CHEBI:17148", "alkaloid"]),
    ("tropinone", "Tropinone", "CN1C2CCC1CC(=O)C2", "sage_teal", ["tropane", "alkaloid"], ["CHEBI:15926", "alkaloid"]),
    ("atropine_core", "Atropine Core", "CN1C2CCC1CC(OC(=O)C(CO)c1ccccc1)C2", "sage_teal", ["tropane", "alkaloid"], ["CHEBI:17578", "alkaloid"]),
    ("scopolamine_core", "Scopolamine Core", "CN1C2CC(OC(=O)C(CO)c3ccccc3)CC1C1OC21", "sage_teal", ["tropane", "alkaloid"], ["CHEBI:17946", "alkaloid"]),
    ("lupinine", "Lupinine", "OCC1CCCN2CCCCC12", "sage_teal", ["quinolizidine", "alkaloid"], ["CHEBI:6573", "alkaloid"]),
    ("cytisine", "Cytisine", "O=c1cccc2n1CC1CNCC2C1", "sage_teal", ["quinolizidine", "alkaloid"], ["CHEBI:4055", "alkaloid"]),
    ("retronecine", "Retronecine", "OCC1=CCN2CCC(O)C12", "sage_teal", ["pyrrolizidine", "alkaloid"], ["CHEBI:28427", "alkaloid"]),
    ("swainsonine", "Swainsonine", "OC1CCN2CC(O)C(O)C12", "sage_teal", ["indolizidine", "alkaloid"], ["CHEBI:9370", "alkaloid"]),
    # --- Capsaicinoids, Phenethylamines & Amides ---
    ("capsaicin", "Capsaicin", "COc1cc(CNC(=O)CCCCC=CC(C)C)ccc1O", "terracotta", ["capsaicinoid", "vanilloid", "alkaloid"], ["CHEBI:3374", "alkaloid"]),
    ("dihydrocapsaicin", "Dihydrocapsaicin", "COc1cc(CNC(=O)CCCCCCC(C)C)ccc1O", "terracotta", ["capsaicinoid", "vanilloid", "alkaloid"], ["CHEBI:4570", "alkaloid"]),
    ("nordihydrocapsaicin", "Nordihydrocapsaicin", "COc1cc(CNC(=O)CCCCCC(C)C)ccc1O", "terracotta", ["capsaicinoid", "vanilloid", "alkaloid"], ["CHEBI:7630", "alkaloid"]),
    ("nonivamide", "Nonivamide", "CCCCCCCCC(=O)NCc1ccc(O)c(OC)c1", "terracotta", ["capsaicinoid", "vanilloid", "alkaloid"], ["CHEBI:64301", "alkaloid"]),
    ("tyramine", "Tyramine", "NCCc1ccc(O)cc1", "terracotta", ["phenethylamine", "alkaloid"], ["CHEBI:15760", "alkaloid"]),
    ("hordenine", "Hordenine", "CN(C)CCc1ccc(O)cc1", "terracotta", ["phenethylamine", "alkaloid"], ["CHEBI:5756", "alkaloid"]),
    ("synephrine", "Synephrine", "CNCC(O)c1ccc(O)cc1", "terracotta", ["phenethylamine", "alkaloid"], ["CHEBI:9381", "alkaloid"]),
    ("octopamine", "Octopamine", "NCC(O)c1ccc(O)cc1", "terracotta", ["phenethylamine", "alkaloid"], ["CHEBI:16207", "alkaloid"]),
    ("ephedrine", "Ephedrine", "CNC(C)C(O)c1ccccc1", "terracotta", ["phenethylamine", "alkaloid"], ["CHEBI:15407", "alkaloid"]),
    ("cathinone", "Cathinone", "CC(N)C(=O)c1ccccc1", "terracotta", ["phenethylamine", "alkaloid"], ["CHEBI:3478", "alkaloid"]),
    ("spilanthol", "Spilanthol", "CC=CC=CCC=CC=CC(=O)NCC(C)C", "terracotta", ["alkamide", "alkaloid"], ["CHEBI:67259", "alkaloid"]),
]


def build_alkaloids(builder: ShardBuilder, quota: int) -> int:
    start = len(builder.records)
    coll = "Alkaloids"

    # 2A. Canonical named alkaloids
    for slug, title, smi, pal, tags, onto in NAMED_ALKALOIDS:
        if len(builder.records) - start >= quota:
            return len(builder.records) - start
        builder.try_add(
            subprefix="alk",
            slug=slug,
            title=title,
            smiles=smi,
            collection=coll,
            palette=pal,
            tags=tags,
            ontology=onto,
        )

    # 2B. Tryptamine & Indole alkaloid matrix (marine bromoindoles, plant tryptamines)
    ind_c5 = [
        ("h", "", ""),
        ("oh", "5-Hydroxy", "O"),
        ("ome", "5-Methoxy", "OC"),
        ("me", "5-Methyl", "C"),
        ("br", "5-Bromo", "Br"),
        ("cl", "5-Chloro", "Cl"),
        ("oac", "5-Acetoxy", "OC(=O)C"),
    ]
    ind_c6 = [
        ("h", "", ""),
        ("oh", "6-Hydroxy", "O"),
        ("ome", "6-Methoxy", "OC"),
        ("br", "6-Bromo", "Br"),
        ("me", "6-Methyl", "C"),
    ]
    tryp_n = [
        ("nh2", "Tryptamine", "N"),
        ("nme", "N-Methyltryptamine", "NC"),
        ("nme2", "N,N-Dimethyltryptamine", "N(C)C"),
        ("net", "N-Ethyltryptamine", "NCC"),
        ("net2", "N,N-Diethyltryptamine", "N(CC)CC"),
        ("nprop", "N-Propyltryptamine", "NCCC"),
        ("nac", "N-Acetyltryptamine", "NC(=O)C"),
        ("nform", "N-Formyltryptamine", "O=CN"),
        ("nprenyl", "N-Prenyltryptamine", "NCC=C(C)C"),
        ("npyr", "N-Pyrrolidinyltryptamine", "N3CCCC3"),
        ("npip", "N-Piperidinyltryptamine", "N3CCCCC3"),
    ]
    for s5, n5, g5 in ind_c5:
        for s6, n6, g6 in ind_c6:
            for sn, nn, gn in tryp_n:
                if len(builder.records) - start >= 360:
                    break
                smi = f"{gn}CCc1c[nH]c2cc{_sub(g6)}c{_sub(g5)}cc12"
                parts = [p for p in (n5, n6) if p]
                title = f"{'-'.join(parts)} {nn}".strip()
                slug = f"tryp_{s5}_{s6}_{sn}"
                builder.try_add(
                    subprefix="ind",
                    slug=slug,
                    title=title,
                    smiles=smi,
                    collection=coll,
                    palette="slate_blue",
                    tags=["indole_alkaloid", "tryptamine", "alkaloid"],
                    ontology=["CHEBI:24828", "alkaloid"],
                )

    # 2C. Beta-Carboline alkaloid matrix (aromatic & tetrahydro)
    bc_c1 = [
        ("h", "", ""),
        ("me", "1-Methyl", "C"),
        ("et", "1-Ethyl", "CC"),
        ("vinyl", "1-Vinyl", "C=C"),
        ("cooh", "1-Carboxy", "C(=O)O"),
        ("coome", "1-Methoxycarbonyl", "C(=O)OC"),
        ("ph", "1-Phenyl", "c3ccccc3"),
    ]
    bc_c6 = [
        ("h", "", ""),
        ("oh", "6-Hydroxy", "O"),
        ("ome", "6-Methoxy", "OC"),
        ("br", "6-Bromo", "Br"),
    ]
    bc_c7 = [
        ("h", "", ""),
        ("oh", "7-Hydroxy", "O"),
        ("ome", "7-Methoxy", "OC"),
        ("oet", "7-Ethoxy", "OCC"),
        ("me", "7-Methyl", "C"),
    ]
    bc_n9 = [
        ("nh", "", "[nH]"),
        ("nme", "9-Methyl", "n(C)"),
    ]
    for s1, n1, g1 in bc_c1:
        for s6, n6, g6 in bc_c6:
            for s7, n7, g7 in bc_c7:
                for s9, n9, g9 in bc_n9:
                    if len(builder.records) - start >= 560:
                        break
                    smi = f"c1c{_sub(g6)}c{_sub(g7)}cc2{g9}c3c{_sub(g1)}nccc3c21"
                    parts = [p for p in (n1, n6, n7, n9) if p]
                    title = f"{'-'.join(parts) or 'Parent'} Beta-Carboline"
                    slug = f"bcarb_1{s1}_6{s6}_7{s7}_9{s9}"
                    builder.try_add(
                        subprefix="bcr",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="slate_blue",
                        tags=["beta_carboline", "indole_alkaloid", "alkaloid"],
                        ontology=["CHEBI:35581", "alkaloid"],
                    )

    # 2D. Tetrahydroisoquinoline & Benzylisoquinoline matrix
    tiq_c1 = [
        ("h", "", ""),
        ("me", "1-Methyl", "C"),
        ("et", "1-Ethyl", "CC"),
        ("isobutyl", "1-Isobutyl", "CC(C)C"),
        ("bn", "1-Benzyl", "Cc3ccccc3"),
        ("p_oh_bn", "1-(4-Hydroxybenzyl)", "Cc3ccc(O)cc3"),
        ("p_ome_bn", "1-(4-Methoxybenzyl)", "Cc3ccc(OC)cc3"),
        ("veratryl", "1-(3,4-Dimethoxybenzyl)", "Cc3ccc(OC)c(OC)c3"),
        ("vanillyl", "1-(4-Hydroxy-3-methoxybenzyl)", "Cc3ccc(O)c(OC)c3"),
    ]
    tiq_n2 = [
        ("nh", "", "N"),
        ("nme", "N-Methyl", "N(C)"),
        ("nac", "N-Acetyl", "N(C(=O)C)"),
        ("nform", "N-Formyl", "N(C=O)"),
    ]
    tiq_67 = [
        ("6oh_7oh", "6,7-Dihydroxy", "O", "O"),
        ("6ome_7oh", "6-Methoxy-7-hydroxy", "OC", "O"),
        ("6oh_7ome", "6-Hydroxy-7-methoxy", "O", "OC"),
        ("6ome_7ome", "6,7-Dimethoxy", "OC", "OC"),
        ("6oh_7h", "6-Hydroxy", "O", ""),
        ("6ome_7h", "6-Methoxy", "OC", ""),
        ("6h_7oh", "7-Hydroxy", "", "O"),
    ]
    for s1, n1, g1 in tiq_c1:
        for s2, n2, g2 in tiq_n2:
            for s67, n67, g6, g7 in tiq_67:
                if len(builder.records) - start >= 780:
                    break
                smi = f"c1c{_sub(g6)}c{_sub(g7)}cc2C{_sub(g1)}{g2}CCc12"
                parts = [p for p in (n1, n2, n67) if p]
                title = f"{'-'.join(parts)} Tetrahydroisoquinoline"
                slug = f"tiq_{s1}_{s2}_{s67}"
                builder.try_add(
                    subprefix="isoq",
                    slug=slug,
                    title=title,
                    smiles=smi,
                    collection=coll,
                    palette="dusty_plum",
                    tags=["isoquinoline", "tetrahydroisoquinoline", "alkaloid"],
                    ontology=["CHEBI:24921", "alkaloid"],
                )

    # 2E. Quinoline, Quinolone & Acridone alkaloid matrix
    quin_c2 = [
        ("h", "", ""),
        ("me", "2-Methyl", "C"),
        ("propyl", "2-Propyl", "CCC"),
        ("pentyl", "2-Pentyl", "CCCCC"),
        ("ph", "2-Phenyl", "c3ccccc3"),
        ("p_ome_ph", "2-(4-Methoxyphenyl)", "c3ccc(OC)cc3"),
    ]
    quin_c4 = [
        ("h", "", ""),
        ("ome", "4-Methoxy", "OC"),
        ("oh", "4-Hydroxy", "O"),
        ("me", "4-Methyl", "C"),
    ]
    quin_c6 = [
        ("h", "", ""),
        ("ome", "6-Methoxy", "OC"),
        ("oh", "6-Hydroxy", "O"),
        ("me", "6-Methyl", "C"),
    ]
    quin_c8 = [
        ("h", "", ""),
        ("oh", "8-Hydroxy", "O"),
        ("ome", "8-Methoxy", "OC"),
        ("me", "8-Methyl", "C"),
    ]
    for s2, n2, g2 in quin_c2:
        for s4, n4, g4 in quin_c4:
            for s6, n6, g6 in quin_c6:
                for s8, n8, g8 in quin_c8:
                    if len(builder.records) - start >= 980:
                        break
                    if not (g2 or g4 or g6 or g8):
                        continue
                    smi = f"c1c{_sub(g6)}cc2c{_sub(g4)}cc{_sub(g2)}nc2c1{_sub(g8)}"
                    parts = [p for p in (n2, n4, n6, n8) if p]
                    title = f"{'-'.join(parts)} Quinoline"
                    slug = f"quin_2{s2}_4{s4}_6{s6}_8{s8}"
                    builder.try_add(
                        subprefix="quin",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="lab_graphite",
                        tags=["quinoline", "alkaloid"],
                        ontology=["CHEBI:26513", "alkaloid"],
                    )

    # 2F. Purine & Xanthine alkaloid matrix (N1, N3, N7, C8)
    x_n1 = [
        ("h", "", "[nH]"),
        ("me", "1-Methyl", "n(C)"),
        ("et", "1-Ethyl", "n(CC)"),
        ("pr", "1-Propyl", "n(CCC)"),
        ("allyl", "1-Allyl", "n(CC=C)"),
        ("oxohex", "1-(5-Oxohexyl)", "n(CCCCC(=O)C)"),
    ]
    x_n3 = [
        ("h", "", "[nH]"),
        ("me", "3-Methyl", "n(C)"),
        ("et", "3-Ethyl", "n(CC)"),
        ("pr", "3-Propyl", "n(CCC)"),
        ("isobutyl", "3-Isobutyl", "n(CC(C)C)"),
    ]
    x_n7 = [
        ("h", "", "[nH]"),
        ("me", "7-Methyl", "n(C)"),
        ("et", "7-Ethyl", "n(CC)"),
        ("pr", "7-Propyl", "n(CCC)"),
        ("prenyl", "7-Prenyl", "n(CC=C(C)C)"),
    ]
    x_c8 = [
        ("h", "", ""),
        ("me", "8-Methyl", "C"),
        ("ome", "8-Methoxy", "OC"),
        ("oh", "8-Hydroxy", "O"),
    ]
    for s1, n1, g1 in x_n1:
        for s3, n3, g3 in x_n3:
            for s7, n7, g7 in x_n7:
                for s8, n8, g8 in x_c8:
                    if len(builder.records) - start >= 1150:
                        break
                    smi = f"O=c1{g1}c(=O)c2{g7}c{_sub(g8)}nc2{g3}1"
                    parts = [p for p in (n1, n3, n7, n8) if p]
                    title = f"{'-'.join(parts) or 'Parent'} Xanthine"
                    slug = f"xanthine_1{s1}_3{s3}_7{s7}_8{s8}"
                    builder.try_add(
                        subprefix="pur",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="slate_blue",
                        tags=["purine", "xanthine", "alkaloid"],
                        ontology=["CHEBI:26385", "alkaloid"],
                    )

    # 2G. Capsaicinoid, Piperamide & Natural Phenethylamine Amide matrix
    amine_heads = [
        ("vanillyl", "Vanillylamide", "COc1cc(CNC(=O){acyl})ccc1O"),
        ("homovanillyl", "Homovanillylamide", "COc1cc(CCNC(=O){acyl})ccc1O"),
        ("tyraminyl", "Tyramide", "Oc1ccc(CCNC(=O){acyl})cc1"),
        ("dopaminyl", "Dopamide", "Oc1ccc(CCNC(=O){acyl})cc1O"),
        ("piperidyl", "Piperidide", "O=C({acyl})N1CCCCC1"),
        ("pyrrolidyl", "Pyrrolidide", "O=C({acyl})N1CCCC1"),
        ("isobutyl", "Isobutylamide", "CC(C)CNC(=O){acyl}"),
        ("phenethyl", "Phenethylamide", "O=C({acyl})NCCc1ccccc1"),
        ("piperonyl", "Piperonylamide", "O=C({acyl})NCc1ccc2c(c1)OCO2"),
        ("tryptaminyl", "Tryptamide", "O=C({acyl})NCCc1c[nH]c2ccccc12"),
    ]
    fatty_acyls = [
        ("c4", "Butanoyl", "CCC"),
        ("c5", "Pentanoyl", "CCCC"),
        ("c6", "Hexanoyl", "CCCCC"),
        ("c7", "Heptanoyl", "CCCCCC"),
        ("c8", "Octanoyl", "CCCCCCC"),
        ("c9", "Nonanoyl", "CCCCCCCC"),
        ("c10", "Decanoyl", "CCCCCCCCC"),
        ("c11", "Undecanoyl", "CCCCCCCCCC"),
        ("c12", "Dodecanoyl", "CCCCCCCCCCC"),
        ("c6_iso", "5-Methylhexanoyl", "CCCC(C)C"),
        ("c7_iso", "6-Methylheptanoyl", "CCCCC(C)C"),
        ("c8_iso", "7-Methyloctanoyl", "CCCCCC(C)C"),
        ("c9_iso", "8-Methylnonanoyl", "CCCCCCC(C)C"),
        ("c10_iso", "9-Methyldecanoyl", "CCCCCCCC(C)C"),
        ("c8_en", "6-Methylhept-4-enoyl", "CCC=CC(C)C"),
        ("c9_en", "7-Methyloct-5-enoyl", "CCCC=CC(C)C"),
        ("c10_en", "8-Methylnon-6-enoyl", "CCCCC=CC(C)C"),
        ("c11_en", "9-Methyldec-7-enoyl", "CCCCCC=CC(C)C"),
        ("c10_dien", "Deca-2,4-dienoyl", "C=CC=CCCCCC"),
        ("c12_dien", "Dodeca-2,4-dienoyl", "C=CC=CCCCCCCC"),
        ("cinnamoyl", "Cinnamoyl", "C=Cc2ccccc2"),
        ("piperoyl", "Piperoyl", "C=CC=Cc2ccc3c(c2)OCO3"),
        ("feruloyl", "Feruloyl", "C=Cc2ccc(O)c(OC)c2"),
        ("coumaroyl", "p-Coumaroyl", "C=Cc2ccc(O)cc2"),
        ("sinapoyl", "Sinapoyl", "C=Cc2cc(OC)c(O)c(OC)c2"),
        ("tiglyl", "Tigloyl", "C(C)=CC"),
        ("senecioyl", "Senecioyl", "C=C(C)C"),
        ("benzoyl", "Benzoyl", "c2ccccc2"),
    ]
    for am_slug, am_name, am_tmpl in amine_heads:
        for ac_slug, ac_name, ac_smi in fatty_acyls:
            if len(builder.records) - start >= quota:
                break
            smi = am_tmpl.format(acyl=ac_smi)
            title = f"{ac_name} {am_name}"
            slug = f"amid_{ac_slug}_{am_slug}"
            builder.try_add(
                subprefix="amd",
                slug=slug,
                title=title,
                smiles=smi,
                collection=coll,
                palette="terracotta",
                tags=["alkamide", "capsaicinoid", "alkaloid"],
                ontology=["CHEBI:22315", "alkaloid"],
            )

    return len(builder.records) - start


# =============================================================================
# SECTION 3: TERPENOIDS & ISOPRENOIDS (1,200)
# =============================================================================

NAMED_TERPENOIDS: List[Tuple[str, str, str, str, List[str], List[str]]] = [
    # --- Hemiterpenes ---
    ("isoprene", "Isoprene", "C=CC(=C)C", "sage_teal", ["hemiterpene", "terpenoid", "isoprenoid"], ["CHEBI:35194", "terpenoid"]),
    ("prenol", "Prenol", "CC(C)=CCO", "sage_teal", ["hemiterpene", "terpenoid"], ["CHEBI:16584", "terpenoid"]),
    ("isoprenol", "Isoprenol", "C=C(C)CCO", "sage_teal", ["hemiterpene", "terpenoid"], ["CHEBI:16896", "terpenoid"]),
    ("tiglic_acid", "Tiglic Acid", "CC=C(C)C(=O)O", "sage_teal", ["hemiterpene", "terpenoid"], ["CHEBI:28666", "terpenoid"]),
    ("senecioic_acid", "Senecioic Acid", "CC(C)=CC(=O)O", "sage_teal", ["hemiterpene", "terpenoid"], ["CHEBI:30831", "terpenoid"]),
    ("isovaleric_acid", "Isovaleric Acid", "CC(C)CC(=O)O", "sage_teal", ["hemiterpene", "terpenoid"], ["CHEBI:28484", "terpenoid"]),
    ("ipp", "Isopentenyl Pyrophosphate", "C=C(C)CCOP(=O)(O)OP(=O)(O)O", "sage_teal", ["hemiterpene", "isoprenoid", "terpenoid"], ["CHEBI:16584", "terpenoid"]),
    ("dmapp", "Dimethylallyl Pyrophosphate", "CC(C)=CCOP(=O)(O)OP(=O)(O)O", "sage_teal", ["hemiterpene", "isoprenoid", "terpenoid"], ["CHEBI:16057", "terpenoid"]),
    # --- Acyclic Monoterpenes ---
    ("myrcene", "Beta-Myrcene", "C=CC(=C)CCC=C(C)C", "sage_teal", ["monoterpene", "terpenoid"], ["CHEBI:17221", "terpenoid"]),
    ("ocimene", "Beta-Ocimene", "C=CC(C)=CCC=C(C)C", "sage_teal", ["monoterpene", "terpenoid"], ["CHEBI:28761", "terpenoid"]),
    ("geraniol", "Geraniol", "CC(C)=CCCC(C)=CCO", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:17447", "terpenoid"]),
    ("linalool", "Linalool", "C=CC(C)(O)CCC=C(C)C", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:17580", "terpenoid"]),
    ("citronellol", "Citronellol", "CC(C)=CCCC(C)CCO", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:50463", "terpenoid"]),
    ("citronellal", "Citronellal", "CC(C)=CCCC(C)CC=O", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:17448", "terpenoid"]),
    ("citral", "Citral", "CC(C)=CCCC(C)=CC=O", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:23316", "terpenoid"]),
    ("geranic_acid", "Geranic Acid", "CC(C)=CCCC(C)=CC(=O)O", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:24228", "terpenoid"]),
    ("citronellic_acid", "Citronellic Acid", "CC(C)=CCCC(C)CC(=O)O", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:50464", "terpenoid"]),
    ("lavandulol", "Lavandulol", "C=C(C)C(CO)CC=C(C)C", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:6395", "terpenoid"]),
    ("ipsenol", "Ipsenol", "C=CC(=C)CC(O)CC(C)C", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:5938", "terpenoid"]),
    ("ipsdienol", "Ipsdienol", "C=CC(=C)CC(O)C=C(C)C", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:5937", "terpenoid"]),
    ("gpp", "Geranyl Pyrophosphate", "CC(C)=CCCC(C)=CCOP(=O)(O)OP(=O)(O)O", "sage_teal", ["monoterpenoid", "isoprenoid", "terpenoid"], ["CHEBI:17211", "terpenoid"]),
    # --- Monocyclic Monoterpenes ---
    ("limonene", "Limonene", "C=C(C)C1CCC(C)=CC1", "sage_teal", ["monoterpene", "p_menthane", "terpenoid"], ["CHEBI:15384", "terpenoid"]),
    ("alpha_terpinene", "Alpha-Terpinene", "CC(C)C1=CC=C(C)CC1", "sage_teal", ["monoterpene", "p_menthane", "terpenoid"], ["CHEBI:16194", "terpenoid"]),
    ("gamma_terpinene", "Gamma-Terpinene", "CC(C)C1=CCC(C)=CC1", "sage_teal", ["monoterpene", "p_menthane", "terpenoid"], ["CHEBI:15403", "terpenoid"]),
    ("terpinolene", "Terpinolene", "CC(C)=C1CCC(C)=CC1", "sage_teal", ["monoterpene", "p_menthane", "terpenoid"], ["CHEBI:15397", "terpenoid"]),
    ("p_cymene", "p-Cymene", "Cc1ccc(C(C)C)cc1", "sage_teal", ["monoterpene", "aromatic_terpene", "terpenoid"], ["CHEBI:28654", "terpenoid"]),
    ("menthol", "Menthol", "CC1CCC(C(C)C)C(O)C1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:15409", "terpenoid"]),
    ("menthone", "Menthone", "CC1CCC(C(C)C)C(=O)C1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:15408", "terpenoid"]),
    ("pulegone", "Pulegone", "CC1CCC(=C(C)C)C(=O)C1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:27908", "terpenoid"]),
    ("piperitone", "Piperitone", "CC1=CC(=O)C(C(C)C)CC1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:8218", "terpenoid"]),
    ("carvone", "Carvone", "C=C(C)C1CC=C(C)C(=O)C1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:15389", "terpenoid"]),
    ("carveol", "Carveol", "C=C(C)C1CC=C(C)C(O)C1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:15388", "terpenoid"]),
    ("thymol", "Thymol", "Cc1ccc(C(C)C)c(O)c1", "sage_teal", ["monoterpenoid", "phenolic_terpene", "terpenoid"], ["CHEBI:17445", "terpenoid"]),
    ("carvacrol", "Carvacrol", "Cc1ccc(C(C)C)cc1O", "sage_teal", ["monoterpenoid", "phenolic_terpene", "terpenoid"], ["CHEBI:28485", "terpenoid"]),
    ("alpha_terpineol", "Alpha-Terpineol", "CC1=CCC(C(C)(C)O)CC1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:27477", "terpenoid"]),
    ("terpinen_4_ol", "Terpinen-4-ol", "CC1=CCC(O)(C(C)C)CC1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:28695", "terpenoid"]),
    ("perillyl_alcohol", "Perillyl Alcohol", "C=C(C)C1CCC(CO)=CC1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:15386", "terpenoid"]),
    ("perillaldehyde", "Perillaldehyde", "C=C(C)C1CCC(C=O)=CC1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:15387", "terpenoid"]),
    ("perillic_acid", "Perillic Acid", "C=C(C)C1CCC(C(=O)O)=CC1", "sage_teal", ["monoterpenoid", "p_menthane", "terpenoid"], ["CHEBI:15385", "terpenoid"]),
    ("eucalyptol", "1,8-Cineole (Eucalyptol)", "CC1(C)OC2(C)CCC1CC2", "sage_teal", ["monoterpenoid", "terpenoid"], ["CHEBI:27961", "terpenoid"]),
    ("safranal", "Safranal", "CC1=C(C=O)C(C)(C)CC=C1", "sage_teal", ["monoterpenoid", "apocarotenoid", "terpenoid"], ["CHEBI:8985", "terpenoid"]),
    # --- Bicyclic Monoterpenes & Iridoids ---
    ("alpha_pinene", "Alpha-Pinene", "CC1=CCC2CC1C2(C)C", "muted_ochre", ["bicyclic_monoterpene", "pinane", "terpenoid"], ["CHEBI:36740", "terpenoid"]),
    ("beta_pinene", "Beta-Pinene", "C=C1CCC2CC1C2(C)C", "muted_ochre", ["bicyclic_monoterpene", "pinane", "terpenoid"], ["CHEBI:36741", "terpenoid"]),
    ("verbenol", "Verbenol", "CC1=CC(O)C2CC1C2(C)C", "muted_ochre", ["bicyclic_monoterpene", "pinane", "terpenoid"], ["CHEBI:9949", "terpenoid"]),
    ("verbenone", "Verbenone", "CC1=CC(=O)C2CC1C2(C)C", "muted_ochre", ["bicyclic_monoterpene", "pinane", "terpenoid"], ["CHEBI:9950", "terpenoid"]),
    ("myrtenol", "Myrtenol", "OCc1ccc2cc1C2(C)C", "muted_ochre", ["bicyclic_monoterpene", "pinane", "terpenoid"], ["CHEBI:7093", "terpenoid"]),
    ("camphor", "Camphor", "CC1(C)C2CCC1(C)C(=O)C2", "muted_ochre", ["bicyclic_monoterpene", "bornane", "terpenoid"], ["CHEBI:36773", "terpenoid"]),
    ("borneol", "Borneol", "CC1(C)C2CCC1(C)C(O)C2", "muted_ochre", ["bicyclic_monoterpene", "bornane", "terpenoid"], ["CHEBI:15414", "terpenoid"]),
    ("camphene", "Camphene", "C=C1C2CCC(C2)C1(C)C", "muted_ochre", ["bicyclic_monoterpene", "terpenoid"], ["CHEBI:15398", "terpenoid"]),
    ("fenchone", "Fenchone", "CC1(C)C(=O)C2(C)CCC1C2", "muted_ochre", ["bicyclic_monoterpene", "terpenoid"], ["CHEBI:5008", "terpenoid"]),
    ("thujone", "Thujone", "CC1C(=O)CC2(C(C)C)CC12", "muted_ochre", ["bicyclic_monoterpene", "terpenoid"], ["CHEBI:9574", "terpenoid"]),
    ("sabinene", "Sabinene", "C=C1CCC2(C(C)C)CC12", "muted_ochre", ["bicyclic_monoterpene", "terpenoid"], ["CHEBI:15392", "terpenoid"]),
    ("carene_3", "3-Carene", "CC1=CCC2C(C1)C2(C)C", "muted_ochre", ["bicyclic_monoterpene", "terpenoid"], ["CHEBI:15400", "terpenoid"]),
    ("nepetalactone", "Nepetalactone", "CC1CCC2C1C(=O)OC=C2C", "muted_ochre", ["iridoid", "monoterpenoid", "terpenoid"], ["CHEBI:28428", "terpenoid"]),
    ("genipin", "Genipin", "COC(=O)C1=COC(O)C2C1CC=C2CO", "muted_ochre", ["iridoid", "monoterpenoid", "terpenoid"], ["CHEBI:5302", "terpenoid"]),
    # --- Sesquiterpenes ---
    ("farnesol", "Farnesol", "CC(C)=CCCC(C)=CCCC(C)=CCO", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:16619", "terpenoid"]),
    ("nerolidol", "Nerolidol", "C=CC(C)(O)CCC=C(C)CCC=C(C)C", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:25509", "terpenoid"]),
    ("farnesal", "Farnesal", "CC(C)=CCCC(C)=CCCC(C)=CC=O", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:17474", "terpenoid"]),
    ("alpha_farnesene", "Alpha-Farnesene", "C=CC(C)=CCC=C(C)CCC=C(C)C", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:28658", "terpenoid"]),
    ("alpha_bisabolol", "Alpha-Bisabolol", "CC1=CCC(C(C)(O)CCC=C(C)C)CC1", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:28530", "terpenoid"]),
    ("zingiberene", "Zingiberene", "CC1=CCC(C(C)CCC=C(C)C)C=C1", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:10128", "terpenoid"]),
    ("ar_curcumene", "ar-Curcumene", "Cc1ccc(C(C)CCC=C(C)C)cc1", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:67251", "terpenoid"]),
    ("ar_turmerone", "ar-Turmerone", "Cc1ccc(C(C)CC(=O)C=C(C)C)cc1", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:67260", "terpenoid"]),
    ("beta_caryophyllene", "Beta-Caryophyllene", "C=C1CCC2C(C)(C)CC2CC=C(C)CC1", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:10357", "terpenoid"]),
    ("alpha_humulene", "Alpha-Humulene", "CC1=CCC(C)(C)C=CCC(C)=CCC1", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:15416", "terpenoid"]),
    ("valencene", "Valencene", "C=C(C)C1CCC2(C)C(C)CCC=C2C1", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:9919", "terpenoid"]),
    ("nootkatone", "Nootkatone", "C=C(C)C1CC(=O)C=C2CCC(C)C(C)(C2)C1", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:7624", "terpenoid"]),
    ("artemisinin", "Artemisinin", "CC1CCC2C(C)C(=O)OC3OC4(C)CCC1C23OO4", "sage_teal", ["sesquiterpene_lactone", "endoperoxide", "terpenoid"], ["CHEBI:223316", "terpenoid"]),
    ("artemisinic_acid", "Artemisinic Acid", "C=C(C(=O)O)C1CCC(C)C2CCC(C)=CC12", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:67253", "terpenoid"]),
    ("santonin", "Santonin", "CC1=C2CC3OC(=O)C(C)C3CCC2(C)C=CC1=O", "sage_teal", ["sesquiterpene_lactone", "terpenoid"], ["CHEBI:9015", "terpenoid"]),
    ("parthenolide", "Parthenolide", "C=C1C(=O)OC2CC(C)=CCC3OC3(C)CCC12", "sage_teal", ["sesquiterpene_lactone", "terpenoid"], ["CHEBI:7935", "terpenoid"]),
    ("abscisic_acid", "Abscisic Acid", "CC1=CC(=O)CC(C)(C)C1(O)C=CC(C)=CC(=O)O", "sage_teal", ["sesquiterpene", "phytohormone", "terpenoid"], ["CHEBI:2365", "terpenoid"]),
    ("drimenol", "Drimenol", "CC1=CCC2C(C)(C)CCCC2(C)C1CO", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:4697", "terpenoid"]),
    ("polygodial", "Polygodial", "CC1(C)CCCC2(C)C(C=O)C(C=O)=CCC12", "sage_teal", ["sesquiterpene", "terpenoid"], ["CHEBI:8317", "terpenoid"]),
    ("guaiazulene", "Guaiazulene", "Cc1ccc(C(C)C)cc2c(C)ccc12", "sage_teal", ["sesquiterpene", "azulene", "terpenoid"], ["CHEBI:5538", "terpenoid"]),
    # --- Diterpenes ---
    ("geranylgeraniol", "Geranylgeraniol", "CC(C)=CCCC(C)=CCCC(C)=CCCC(C)=CCO", "muted_ochre", ["diterpene", "terpenoid"], ["CHEBI:16760", "terpenoid"]),
    ("phytol", "Phytol", "CC(C)CCCC(C)CCCC(C)CCCC(C)=CCO", "muted_ochre", ["diterpene", "terpenoid"], ["CHEBI:17327", "terpenoid"]),
    ("retinol", "Retinol (Vitamin A)", "CC1=C(C=CC(C)=CC=CC(C)=CCO)C(C)(C)CCC1", "muted_ochre", ["diterpene", "retinoid", "terpenoid"], ["CHEBI:50211", "terpenoid"]),
    ("retinal", "Retinal", "CC1=C(C=CC(C)=CC=CC(C)=CC=O)C(C)(C)CCC1", "muted_ochre", ["diterpene", "retinoid", "terpenoid"], ["CHEBI:17898", "terpenoid"]),
    ("retinoic_acid", "Retinoic Acid", "CC1=C(C=CC(C)=CC=CC(C)=CC(=O)O)C(C)(C)CCC1", "muted_ochre", ["diterpene", "retinoid", "terpenoid"], ["CHEBI:15367", "terpenoid"]),
    ("abietic_acid", "Abietic Acid", "CC(C)C1=CC2=CCC3C(C)(C(=O)O)CCCC3(C)C2CC1", "muted_ochre", ["diterpene", "abietane", "terpenoid"], ["CHEBI:28987", "terpenoid"]),
    ("dehydroabietic_acid", "Dehydroabietic Acid", "CC(C)c1ccc2c(c1)CCC1C2(C)CCCC1(C)C(=O)O", "muted_ochre", ["diterpene", "abietane", "terpenoid"], ["CHEBI:4362", "terpenoid"]),
    ("carnosic_acid", "Carnosic Acid", "CC(C)c1cc2c(c(O)c1O)C1(C(=O)O)CCCC(C)(C)C1CC2", "muted_ochre", ["diterpene", "abietane", "terpenoid"], ["CHEBI:64308", "terpenoid"]),
    ("ferruginol", "Ferruginol", "CC(C)c1cc2c(cc1O)C1(C)CCCC(C)(C)C1CC2", "muted_ochre", ["diterpene", "abietane", "terpenoid"], ["CHEBI:5028", "terpenoid"]),
    ("sugiol", "Sugiol", "CC(C)c1cc2c(cc1O)C1(C)CCCC(C)(C)C1CC2=O", "muted_ochre", ["diterpene", "abietane", "terpenoid"], ["CHEBI:9319", "terpenoid"]),
    ("totarol", "Totarol", "CC(C)c1c(O)ccc2c1CCC1C(C)(C)CCCC21C", "muted_ochre", ["diterpene", "terpenoid"], ["CHEBI:9635", "terpenoid"]),
    ("tanshinone_iia", "Tanshinone IIA", "Cc1coc2c1C(=O)C(=O)c1c2ccc2c1CCCC2(C)C", "muted_ochre", ["diterpene", "abietane", "terpenoid"], ["CHEBI:64309", "terpenoid"]),
    ("sclareolide", "Sclareolide", "CC1(C)CCCC2(C)C1CCC1(C)OC(=O)CC21", "muted_ochre", ["diterpene", "labdane", "terpenoid"], ["CHEBI:9063", "terpenoid"]),
    ("steviol", "Steviol", "C=C1CC23CCC4C(C)(C(=O)O)CCCC4(C)C2CCC1(O)C3", "muted_ochre", ["diterpene", "kaurane", "terpenoid"], ["CHEBI:17449", "terpenoid"]),
    ("forskolin_core", "Forskolin Core", "C=CC1(C)OC2(C)CC(O)C3C(C)(C)CCCC3(C)C2C(O)C1=O", "muted_ochre", ["diterpene", "labdane", "terpenoid"], ["CHEBI:42471", "terpenoid"]),
    # --- Triterpenes & Apocarotenoids ---
    ("squalene", "Squalene", "CC(C)=CCCC(C)=CCCC(C)=CCCC=C(C)CCC=C(C)CCC=C(C)C", "muted_ochre", ["triterpene", "isoprenoid", "terpenoid"], ["CHEBI:15440", "terpenoid"]),
    ("oxidosqualene", "2,3-Oxidosqualene", "CC(C)=CCCC(C)=CCCC(C)=CCCC=C(C)CCC=C(C)CCC1OC1(C)C", "muted_ochre", ["triterpene", "isoprenoid", "terpenoid"], ["CHEBI:15441", "terpenoid"]),
    ("oleanolic_acid_core", "Oleanolic Acid", "CC1(C)CCC2(C(=O)O)CCC3(C)C(=CCC4C5(C)CCC(O)C(C)(C)C5CCC43C)C2C1", "muted_ochre", ["triterpene", "oleanane", "terpenoid"], ["CHEBI:37659", "terpenoid"]),
    ("ursolic_acid_core", "Ursolic Acid", "CC1CCC2(C(=O)O)CCC3(C)C(=CCC4C5(C)CCC(O)C(C)(C)C5CCC43C)C2C1C", "muted_ochre", ["triterpene", "ursane", "terpenoid"], ["CHEBI:9908", "terpenoid"]),
    ("betulinic_acid_core", "Betulinic Acid", "C=C(C)[C@@H]1CC[C@]2(C(=O)O)CC[C@]3(C)[C@H](CC[C@@H]4[C@@]5(C)CC[C@H](O)C(C)(C)[C@@H]5CC[C@@]43C)[C@@H]12", "muted_ochre", ["triterpene", "lupane", "terpenoid"], ["CHEBI:3098", "terpenoid"]),
    ("maslinic_acid_core", "Maslinic Acid", "CC1(C)CCC2(C(=O)O)CCC3(C)C(=CCC4C5(C)CC(O)C(O)C(C)(C)C5CCC43C)C2C1", "muted_ochre", ["triterpene", "oleanane", "terpenoid"], ["CHEBI:67254", "terpenoid"]),
    ("glycyrrhetinic_acid_core", "Glycyrrhetinic Acid", "CC1(C)CCC2(C)CCC3(C)C(=CC(=O)C4C5(C)CCC(O)C(C)(C)C5CCC43C)C2C1C(=O)O", "muted_ochre", ["triterpene", "oleanane", "terpenoid"], ["CHEBI:30852", "terpenoid"]),
    ("beta_ionone", "Beta-Ionone", "CC1=C(C=CC(C)=O)C(C)(C)CCC1", "sage_teal", ["apocarotenoid", "norisoprenoid", "terpenoid"], ["CHEBI:32325", "terpenoid"]),
    ("alpha_ionone", "Alpha-Ionone", "CC1=CCCC(C)(C)C1C=CC(C)=O", "sage_teal", ["apocarotenoid", "norisoprenoid", "terpenoid"], ["CHEBI:32324", "terpenoid"]),
    ("beta_damascenone", "Beta-Damascenone", "CC=CC(=O)C1=C(C)C=CCC1(C)C", "sage_teal", ["apocarotenoid", "norisoprenoid", "terpenoid"], ["CHEBI:35512", "terpenoid"]),
    ("crocetin", "Crocetin", "CC(=CC=CC=C(C)C=CC=C(C)C(=O)O)C=CC=C(C)C(=O)O", "muted_ochre", ["apocarotenoid", "carotenoid", "terpenoid"], ["CHEBI:3918", "terpenoid"]),
]


def build_terpenoids(builder: ShardBuilder, quota: int) -> int:
    start = len(builder.records)
    coll = "Terpenoids & Isoprenoids"

    # 3A. Canonical named terpenoids
    for slug, title, smi, pal, tags, onto in NAMED_TERPENOIDS:
        if len(builder.records) - start >= quota:
            return len(builder.records) - start
        builder.try_add(
            subprefix="terp",
            slug=slug,
            title=title,
            smiles=smi,
            collection=coll,
            palette=pal,
            tags=tags,
            ontology=onto,
        )

    # 3B. Terpene Esterification Matrix (24 natural terpene alcohols x 18 natural acyl donors)
    terpene_alcohols = [
        ("prenyl", "Prenyl", "CC(C)=CCO{acyl}"),
        ("isoprenyl", "Isoprenyl", "C=C(C)CCO{acyl}"),
        ("geranyl", "Geranyl", "CC(C)=CCCC(C)=CCO{acyl}"),
        ("citronellyl", "Citronellyl", "CC(C)=CCCC(C)CCO{acyl}"),
        ("linalyl", "Linalyl", "C=CC(C)(O{acyl})CCC=C(C)C"),
        ("lavandulyl", "Lavandulyl", "C=C(C)C(CO{acyl})CC=C(C)C"),
        ("menthyl", "Menthyl", "CC1CCC(C(C)C)C(O{acyl})C1"),
        ("carvyl", "Carvyl", "C=C(C)C1CC=C(C)C(O{acyl})C1"),
        ("perillyl", "Perillyl", "C=C(C)C1CCC(CO{acyl})=CC1"),
        ("alpha_terpinyl", "Alpha-Terpinyl", "CC1=CCC(C(C)(C)O{acyl})CC1"),
        ("terpinen_4_yl", "Terpinen-4-yl", "CC1=CCC(O{acyl})(C(C)C)CC1"),
        ("thymyl", "Thymyl", "Cc1ccc(C(C)C)c(O{acyl})c1"),
        ("carvacryl", "Carvacryl", "Cc1ccc(C(C)C)cc1O{acyl}"),
        ("bornyl", "Bornyl", "CC1(C)C2CCC1(C)C(O{acyl})C2"),
        ("verbenyl", "Verbenyl", "CC1=CC(O{acyl})C2CC1C2(C)C"),
        ("myrtenyl", "Myrtenyl", "CC1(C)C2CCC(CO{acyl})=C1C2"),
        ("fenchyl", "Fenchyl", "CC1(C)C(O{acyl})C2(C)CCC1C2"),
        ("farnesyl", "Farnesyl", "CC(C)=CCCC(C)=CCCC(C)=CCO{acyl}"),
        ("nerolidyl", "Nerolidyl", "C=CC(C)(O{acyl})CCC=C(C)CCC=C(C)C"),
        ("bisabolyl", "Bisabolyl", "CC1=CCC(C(C)(O{acyl})CCC=C(C)C)CC1"),
        ("drimenyl", "Drimenyl", "CC1=CCC2C(C)(C)CCCC2(C)C1CO{acyl}"),
        ("phytyl", "Phytyl", "CC(C)CCCC(C)CCCC(C)CCCC(C)=CCO{acyl}"),
        ("retinyl", "Retinyl", "CC1=C(C=CC(C)=CC=CC(C)=CCO{acyl})C(C)(C)CCC1"),
        ("ferruginyl", "Ferruginyl", "CC(C)c1cc2c(cc1O{acyl})C1(C)CCCC(C)(C)C1CC2"),
    ]
    acyl_groups = [
        ("formate", "Formate", "C=O"),
        ("acetate", "Acetate", "C(=O)C"),
        ("propionate", "Propionate", "C(=O)CC"),
        ("butyrate", "Butyrate", "C(=O)CCC"),
        ("isobutyrate", "Isobutyrate", "C(=O)C(C)C"),
        ("valerate", "Valerate", "C(=O)CCCC"),
        ("isovalerate", "Isovalerate", "C(=O)CC(C)C"),
        ("methylbutyrate", "2-Methylbutyrate", "C(=O)C(C)CC"),
        ("hexanoate", "Hexanoate", "C(=O)CCCCC"),
        ("octanoate", "Octanoate", "C(=O)CCCCCCC"),
        ("tiglate", "Tiglate", "C(=O)C(C)=CC"),
        ("senecioate", "Senecioate", "C(=O)C=C(C)C"),
        ("benzoate", "Benzoate", "C(=O)c3ccccc3"),
        ("salicylate", "Salicylate", "C(=O)c3ccccc3O"),
        ("cinnamate", "Cinnamate", "C(=O)C=Cc3ccccc3"),
        ("coumarate", "p-Coumarate", "C(=O)C=Cc3ccc(O)cc3"),
        ("ferulate", "Ferulate", "C(=O)C=Cc3ccc(O)c(OC)c3"),
        ("gallate", "Gallate", "C(=O)c3cc(O)c(O)c(O)c3"),
        ("nicotinate", "Nicotinate", "C(=O)c3cccnc3"),
        ("methyl_ether", "Methyl Ether", "C"),
    ]
    for alc_slug, alc_name, alc_tmpl in terpene_alcohols:
        for ac_slug, ac_name, ac_smi in acyl_groups:
            if len(builder.records) - start >= 560:
                break
            smi = alc_tmpl.format(acyl=ac_smi)
            title = f"{alc_name} {ac_name}"
            slug = f"est_{alc_slug}_{ac_slug}"
            builder.try_add(
                subprefix="terp",
                slug=slug,
                title=title,
                smiles=smi,
                collection=coll,
                palette="sage_teal",
                tags=["terpene_ester", "terpenoid"],
                ontology=["CHEBI:26873", "terpenoid"],
            )

    # 3C. Aromatic p-Cymene / Thymol / Carvacrol oxygenation & alkylation matrix
    cym_r2 = [("h", "", ""), ("oh", "2-Hydroxy", "O"), ("ome", "2-Methoxy", "OC"), ("oac", "2-Acetoxy", "OC(=O)C"), ("oet", "2-Ethoxy", "OCC")]
    cym_r3 = [("h", "", ""), ("oh", "3-Hydroxy", "O"), ("ome", "3-Methoxy", "OC"), ("me", "3-Methyl", "C"), ("prenyl", "3-Prenyl", "CC=C(C)C")]
    cym_r5 = [("h", "", ""), ("oh", "5-Hydroxy", "O"), ("ome", "5-Methoxy", "OC"), ("me", "5-Methyl", "C"), ("cho", "5-Formyl", "C=O"), ("cooh", "5-Carboxy", "C(=O)O")]
    cym_r6 = [("h", "", ""), ("oh", "6-Hydroxy", "O"), ("ome", "6-Methoxy", "OC"), ("me", "6-Methyl", "C")]
    for s2, n2, g2 in cym_r2:
        for s3, n3, g3 in cym_r3:
            for s5, n5, g5 in cym_r5:
                for s6, n6, g6 in cym_r6:
                    if len(builder.records) - start >= 780:
                        break
                    if not (g2 or g3 or g5 or g6):
                        continue
                    smi = f"Cc1c{_sub(g2)}c{_sub(g3)}c(C(C)C)c{_sub(g5)}c1{_sub(g6)}"
                    parts = [p for p in (n2, n3, n5, n6) if p]
                    title = f"{'-'.join(parts)} p-Cymene"
                    slug = f"cym_2{s2}_3{s3}_5{s5}_6{s6}"
                    builder.try_add(
                        subprefix="cym",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="sage_teal",
                        tags=["monoterpenoid", "p_cymene", "terpenoid"],
                        ontology=["CHEBI:25409", "terpenoid"],
                    )

    # 3D. Acyclic Isoprenoid Oxidation / Epoxidation / Chain-Length Matrix
    iso_chains = [
        ("c5_en", "Prenyl", "CC(C)=CC"),
        ("c5_sat", "Isopentyl", "CC(C)CC"),
        ("c5_epox", "Epoxyprenyl", "CC1(C)OC1C"),
        ("c10_diene", "Geranyl", "CC(C)=CCCC(C)=CC"),
        ("c10_mono", "Citronellyl", "CC(C)=CCCC(C)CC"),
        ("c10_sat", "Tetrahydrogeranyl", "CC(C)CCCC(C)CC"),
        ("c10_epox67", "6,7-Epoxygeranyl", "CC1(C)OC1CCC(C)=CC"),
        ("c10_diol67", "6,7-Dihydroxygeranyl", "CC(C)(O)C(O)CCC(C)=CC"),
        ("c10_oh8", "8-Hydroxygeranyl", "OCC(C)=CCCC(C)=CC"),
        ("c10_oxo8", "8-Oxogeranyl", "O=CC(C)=CCCC(C)=CC"),
        ("c10_acid8", "8-Carboxygeranyl", "O=C(O)C(C)=CCCC(C)=CC"),
        ("c15_triene", "Farnesyl", "CC(C)=CCCC(C)=CCCC(C)=CC"),
        ("c15_epox", "10,11-Epoxyfarnesyl", "CC1(C)OC1CCC(C)=CCCC(C)=CC"),
        ("c15_diol", "10,11-Dihydroxyfarnesyl", "CC(C)(O)C(O)CCC(C)=CCCC(C)=CC"),
        ("c15_oh12", "12-Hydroxyfarnesyl", "OCC(C)=CCCC(C)=CCCC(C)=CC"),
        ("c15_sat", "Hexahydrofarnesyl", "CC(C)CCCC(C)CCCC(C)CC"),
        ("c20_tetra", "Geranylgeranyl", "CC(C)=CCCC(C)=CCCC(C)=CCCC(C)=CC"),
        ("c20_epox", "14,15-Epoxygeranylgeranyl", "CC1(C)OC1CCC(C)=CCCC(C)=CCCC(C)=CC"),
        ("c20_phytyl", "Phytyl", "CC(C)CCCC(C)CCCC(C)CCCC(C)=CC"),
        ("c20_sat", "Phytanyl", "CC(C)CCCC(C)CCCC(C)CCCC(C)CC"),
    ]
    iso_heads = [
        ("ol", "Alcohol", "O"),
        ("al", "Aldehyde", "=O"),
        ("acid", "Carboxylic Acid", "(=O)O"),
        ("me_est", "Methyl Ester", "(=O)OC"),
        ("et_est", "Ethyl Ester", "(=O)OCC"),
        ("pr_est", "Propyl Ester", "(=O)OCCC"),
        ("amide", "Amide", "(=O)N"),
        ("nme_amide", "N-Methylamide", "(=O)NC"),
        ("nitrile", "Nitrile", "#N"),
        ("amine", "Amine", "N"),
        ("thiol", "Thiol", "S"),
        ("phosphate", "Monophosphate", "OP(=O)(O)O"),
    ]
    for ch_slug, ch_name, ch_base in iso_chains:
        for h_slug, h_name, h_smi in iso_heads:
            if len(builder.records) - start >= 980:
                break
            # For nitrile, aldehyde, acid, ester, amide: attach to terminal C; avoid valence overflow on =CC
            if ch_base.endswith("=CC") and h_smi.startswith("#"):
                continue
            if h_smi.startswith("=") or h_smi.startswith("("):
                smi = f"{ch_base}{h_smi}"
            elif h_smi.startswith("#"):
                smi = f"{ch_base[:-1]}C{h_smi}"
            else:
                smi = f"{ch_base}{h_smi}"
            title = f"{ch_name} {h_name}"
            slug = f"iso_{ch_slug}_{h_slug}"
            builder.try_add(
                subprefix="iso",
                slug=slug,
                title=title,
                smiles=smi,
                collection=coll,
                palette="sage_teal",
                tags=["isoprenoid", "terpenoid"],
                ontology=["CHEBI:24913", "terpenoid"],
            )

    # 3E. Abietane, Ionone, Carvone & Pinane Functionalization Matrix
    abiet_c6 = [("h", "", ""), ("oh", "6-Hydroxy", "O"), ("oxo", "6-Oxo", "=O")]
    abiet_c7 = [("h", "", ""), ("oh", "7-Hydroxy", "O"), ("ome", "7-Methoxy", "OC"), ("oac", "7-Acetoxy", "OC(=O)C"), ("oxo", "7-Oxo", "=O")]
    abiet_c11 = [("h", "", ""), ("oh", "11-Hydroxy", "O"), ("ome", "11-Methoxy", "OC")]
    abiet_c12 = [("h", "", ""), ("oh", "12-Hydroxy", "O"), ("ome", "12-Methoxy", "OC"), ("oac", "12-Acetoxy", "OC(=O)C")]
    abiet_c18 = [("me", "18-Methyl", "C"), ("ch2oh", "18-Hydroxymethyl", "CO"), ("cho", "18-Formyl", "C=O"), ("cooh", "18-Carboxy", "C(=O)O"), ("coome", "18-Methoxycarbonyl", "C(=O)OC")]
    for s7, n7, g7 in abiet_c7:
        for s11, n11, g11 in abiet_c11:
            for s12, n12, g12 in abiet_c12:
                for s18, n18, g18 in abiet_c18:
                    if len(builder.records) - start >= quota:
                        break
                    c7_tok = "C(=O)" if g7 == "=O" else f"C{_sub(g7)}"
                    smi = f"CC(C)c1cc2c(c{_sub(g11)}c1{_sub(g12)})C1(C)CCCC(C)({g18})C1C{c7_tok}2"
                    parts = [p for p in (n7, n11, n12, n18) if p]
                    title = f"{'-'.join(parts)} Abietatriene"
                    slug = f"abiet_7{s7}_11{s11}_12{s12}_18{s18}"
                    builder.try_add(
                        subprefix="dit",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="muted_ochre",
                        tags=["diterpene", "abietane", "terpenoid"],
                        ontology=["CHEBI:23849", "terpenoid"],
                    )

    return len(builder.records) - start


# =============================================================================
# SECTION 4: POLYKETIDES, QUINONES, MICROBIAL & MARINE METABOLITES (800)
# =============================================================================

NAMED_POLYKETIDES: List[Tuple[str, str, str, str, List[str], List[str]]] = [
    # --- Benzoquinones ---
    ("benzoquinone_1_4", "1,4-Benzoquinone", "O=C1C=CC(=O)C=C1", "terracotta", ["benzoquinone", "quinone", "polyketide"], ["CHEBI:16530", "quinone"]),
    ("toluquinone", "Toluquinone", "CC1=CC(=O)C=CC1=O", "terracotta", ["benzoquinone", "quinone", "polyketide"], ["CHEBI:35595", "quinone"]),
    ("thymoquinone", "Thymoquinone", "CC1=CC(=O)C(C(C)C)=CC1=O", "terracotta", ["benzoquinone", "quinone", "polyketide"], ["CHEBI:64311", "quinone"]),
    ("embelin", "Embelin", "CCCCCCCCCCCC1=C(O)C(=O)C=C(O)C1=O", "terracotta", ["benzoquinone", "quinone", "polyketide"], ["CHEBI:4780", "quinone"]),
    ("coq0", "Coenzyme Q0", "COC1=C(OC)C(=O)C(C)=CC1=O", "terracotta", ["ubiquinone", "benzoquinone", "quinone"], ["CHEBI:46245", "quinone"]),
    ("coq1", "Ubiquinone-1", "COC1=C(OC)C(=O)C(C)=C(CC=C(C)C)C1=O", "terracotta", ["ubiquinone", "benzoquinone", "quinone"], ["CHEBI:16389", "quinone"]),
    ("coq2", "Ubiquinone-2", "COC1=C(OC)C(=O)C(C)=C(CC=C(C)CCC=C(C)C)C1=O", "terracotta", ["ubiquinone", "benzoquinone", "quinone"], ["CHEBI:16389", "quinone"]),
    ("idebenone", "Idebenone", "COC1=C(OC)C(=O)C(C)=C(CCCCCCCCCCO)C1=O", "terracotta", ["ubiquinone", "benzoquinone", "quinone"], ["CHEBI:5862", "quinone"]),
    ("hydroquinone", "Hydroquinone", "Oc1ccc(O)cc1", "terracotta", ["hydroquinone", "phenolic", "polyketide"], ["CHEBI:17594", "quinone"]),
    # --- Naphthoquinones ---
    ("naphthoquinone_1_4", "1,4-Naphthoquinone", "O=C1C=CC(=O)c2ccccc12", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:27418", "quinone"]),
    ("naphthoquinone_1_2", "1,2-Naphthoquinone", "O=C1C=Cc2ccccc2C1=O", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:27417", "quinone"]),
    ("juglone", "Juglone", "O=C1C=CC(=O)c2c(O)cccc12", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:27647", "quinone"]),
    ("lawsone", "Lawsone", "O=C1C=C(O)C(=O)c2ccccc12", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:28468", "quinone"]),
    ("plumbagin", "Plumbagin", "CC1=CC(=O)c2cccc(O)c2C1=O", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:49059", "quinone"]),
    ("menadione", "Menadione (Vitamin K3)", "CC1=CC(=O)c2ccccc2C1=O", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:28869", "quinone"]),
    ("shikonin", "Shikonin", "CC(C)=CCC(O)C1=CC(=O)c2c(O)ccc(O)c2C1=O", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:9135", "quinone"]),
    ("lapachol", "Lapachol", "CC(C)=CCC1=C(O)C(=O)c2ccccc2C1=O", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:6374", "quinone"]),
    ("beta_lapachone", "Beta-Lapachone", "CC1(C)CCc2c(O1)c1ccccc1c(=O)c2=O", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:35513", "quinone"]),
    ("naphthazarin", "Naphthazarin", "O=C1C=CC(=O)c2c(O)ccc(O)c12", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:7467", "quinone"]),
    ("methyljuglone_7", "7-Methyljuglone", "Cc1cc(O)c2c(c1)C(=O)C=CC2=O", "terracotta", ["naphthoquinone", "quinone", "polyketide"], ["CHEBI:28981", "quinone"]),
    ("vitamin_k2_mk2", "Menaquinone-2", "CC1=C(CC=C(C)CCC=C(C)C)C(=O)c2ccccc2C1=O", "terracotta", ["naphthoquinone", "menaquinone", "quinone"], ["CHEBI:28869", "quinone"]),
    # --- Anthraquinones ---
    ("anthraquinone", "Anthraquinone", "O=C1c2ccccc2C(=O)c2ccccc12", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:40470", "quinone"]),
    ("emodin", "Emodin", "Cc1cc(O)c2c(c1)C(=O)c1cc(O)cc(O)c1C2=O", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:4788", "quinone"]),
    ("aloe_emodin", "Aloe-Emodin", "O=C1c2cccc(O)c2C(=O)c2c(O)cc(CO)cc12", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:2589", "quinone"]),
    ("rhein", "Rhein", "O=C(O)c1cc(O)c2c(c1)C(=O)c1cccc(O)c1C2=O", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:8827", "quinone"]),
    ("chrysophanol", "Chrysophanol", "Cc1cc(O)c2c(c1)C(=O)c1cccc(O)c1C2=O", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:3691", "quinone"]),
    ("physcion", "Physcion", "COc1cc(O)c2c(c1)C(=O)c1cc(C)cc(O)c1C2=O", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:8179", "quinone"]),
    ("alizarin", "Alizarin", "O=C1c2ccccc2C(=O)c2c(O)c(O)ccc12", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:16866", "quinone"]),
    ("purpurin", "Purpurin", "O=C1c2ccccc2C(=O)c2c(O)cc(O)c(O)c12", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:8651", "quinone"]),
    ("quinizarin", "Quinizarin", "O=C1c2ccccc2C(=O)c2c(O)ccc(O)c12", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:34394", "quinone"]),
    ("chrysazin", "Chrysazin", "O=C1c2cccc(O)c2C(=O)c2c(O)cccc12", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:4197", "quinone"]),
    ("damnacanthal", "Damnacanthal", "COc1c(C=O)c(O)cc2c1C(=O)c1ccccc1C2=O", "dusty_plum", ["anthraquinone", "quinone", "polyketide"], ["CHEBI:4302", "quinone"]),
    # --- Polyketide Pyranones, Isocoumarins, Fungal & Lichen ---
    ("maltol", "Maltol", "Cc1occc(=O)c1O", "muted_ochre", ["pyrone", "polyketide"], ["CHEBI:46796", "polyketide"]),
    ("kojic_acid", "Kojic Acid", "O=c1cc(CO)occ1O", "muted_ochre", ["pyrone", "fungal_metabolite", "polyketide"], ["CHEBI:43572", "polyketide"]),
    ("triacetic_acid_lactone", "Triacetic Acid Lactone", "Cc1cc(O)cc(=O)o1", "muted_ochre", ["pyrone", "polyketide"], ["CHEBI:30840", "polyketide"]),
    ("yangonin", "Yangonin", "COc1ccc(C=Cc2cc(OC)cc(=O)o2)cc1", "muted_ochre", ["kavalactone", "pyrone", "polyketide"], ["CHEBI:10085", "polyketide"]),
    ("kawain", "Kawain", "COC1=CC(=O)OC(C=Cc2ccccc2)C1", "muted_ochre", ["kavalactone", "pyrone", "polyketide"], ["CHEBI:6124", "polyketide"]),
    ("isocoumarin", "Isocoumarin", "O=c1occc2ccccc12", "muted_ochre", ["isocoumarin", "polyketide"], ["CHEBI:38540", "polyketide"]),
    ("mellein", "Mellein", "CC1Cc2cccc(O)c2C(=O)O1", "muted_ochre", ["isocoumarin", "fungal_metabolite", "polyketide"], ["CHEBI:6748", "polyketide"]),
    ("citrinin", "Citrinin", "CC1C(C)Oc2c(C)c(O)c(C(=O)O)c(=O)c2=C1", "muted_ochre", ["polyketide", "mycotoxin", "fungal_metabolite"], ["CHEBI:3718", "polyketide"]),
    ("patulin", "Patulin", "O=C1OCC2=CC(=O)OC21O", "muted_ochre", ["polyketide", "fungal_metabolite"], ["CHEBI:7948", "polyketide"]),
    ("griseofulvin", "Griseofulvin", "COc1cc(OC)c2c(c1Cl)OC1(C(=O)C=C(OC)CC1C)C2=O", "muted_ochre", ["polyketide", "fungal_metabolite"], ["CHEBI:27779", "polyketide"]),
    ("mycophenolic_acid", "Mycophenolic Acid", "COc1c(C)c2c(c(O)c1CC=C(C)CCC(=O)O)C(=O)OC2", "muted_ochre", ["polyketide", "fungal_metabolite"], ["CHEBI:31882", "polyketide"]),
    ("zearalenone", "Zearalenone", "CC1CCCC(=O)CCCC=Cc2cc(O)cc(O)c2C(=O)O1", "muted_ochre", ["macrolactone", "polyketide", "fungal_metabolite"], ["CHEBI:16997", "polyketide"]),
    ("orsellinic_acid", "Orsellinic Acid", "Cc1cc(O)cc(O)c1C(=O)O", "muted_ochre", ["polyketide", "resorcylic_acid"], ["CHEBI:16565", "polyketide"]),
    ("olivetolic_acid", "Olivetolic Acid", "CCCCCc1cc(O)cc(O)c1C(=O)O", "muted_ochre", ["polyketide", "resorcylic_acid"], ["CHEBI:67255", "polyketide"]),
    ("phloroglucinol", "Phloroglucinol", "Oc1cc(O)cc(O)c1", "muted_ochre", ["polyketide", "phloroglucinol"], ["CHEBI:16583", "polyketide"]),
    ("tenuazonic_acid", "Tenuazonic Acid", "CCC(C)C1NC(=O)C(C(C)=O)C1=O", "muted_ochre", ["tetramic_acid", "polyketide"], ["CHEBI:9442", "polyketide"]),
    ("vulpinic_acid", "Vulpinic Acid", "COC(=O)C(=C1OC(=O)C(c2ccccc2)=C1O)c1ccccc1", "muted_ochre", ["lichen_metabolite", "tetronic_acid", "polyketide"], ["CHEBI:10019", "polyketide"]),
    # --- Microbial Siderophores, Phenazines & Marine Metabolites ---
    ("dhba_2_3", "2,3-Dihydroxybenzoic Acid", "O=C(O)c1cccc(O)c1O", "slate_blue", ["siderophore_core", "catecholate", "microbial"], ["CHEBI:30769", "siderophore"]),
    ("phenazine", "Phenazine", "c1ccc2nc3ccccc3nc2c1", "slate_blue", ["phenazine", "microbial_metabolite"], ["CHEBI:28416", "phenazine"]),
    ("pyocyanin", "Pyocyanin", "Cn1c2ccccc2nc2c(=O)cccc21", "slate_blue", ["phenazine", "microbial_metabolite"], ["CHEBI:28836", "phenazine"]),
    ("phenazine_1_carboxylic_acid", "Phenazine-1-Carboxylic Acid", "O=C(O)c1cccc2nc3ccccc3nc12", "slate_blue", ["phenazine", "microbial_metabolite"], ["CHEBI:28417", "phenazine"]),
    ("hydroxyphenazine_1", "1-Hydroxyphenazine", "Oc1cccc2nc3ccccc3nc12", "slate_blue", ["phenazine", "microbial_metabolite"], ["CHEBI:28418", "phenazine"]),
    ("dibromopyrrole_acid", "4,5-Dibromopyrrole-2-Carboxylic Acid", "O=C(O)c1cc(Br)c(Br)[nH]1", "slate_blue", ["marine_metabolite", "bromopyrrole"], ["CHEBI:67261", "marine_metabolite"]),
    ("aeroplysinin_1", "Aeroplysinin-1", "COC1=C(Br)[C@H](O)[C@](O)(CC#N)C=C1Br", "slate_blue", ["marine_metabolite", "bromotyrosine"], ["CHEBI:67262", "marine_metabolite"]),
    # --- Plant Hormones & Signaling Metabolites ---
    ("iaa", "Indole-3-Acetic Acid (IAA)", "O=C(O)Cc1c[nH]c2ccccc12", "sage_teal", ["auxin", "phytohormone", "plant_hormone"], ["CHEBI:16411", "phytohormone"]),
    ("iba", "Indole-3-Butyric Acid (IBA)", "O=C(O)CCCc1c[nH]c2ccccc12", "sage_teal", ["auxin", "phytohormone", "plant_hormone"], ["CHEBI:30854", "phytohormone"]),
    ("ipa", "Indole-3-Propionic Acid", "O=C(O)CCc1c[nH]c2ccccc12", "sage_teal", ["auxin", "phytohormone", "microbial"], ["CHEBI:43580", "phytohormone"]),
    ("cl_4_iaa", "4-Chloroindole-3-Acetic Acid", "O=C(O)Cc1c[nH]c2cccc(Cl)c12", "sage_teal", ["auxin", "phytohormone", "plant_hormone"], ["CHEBI:35580", "phytohormone"]),
    ("naa", "1-Naphthaleneacetic Acid", "O=C(O)Cc1cccc2ccccc12", "sage_teal", ["auxin", "phytohormone"], ["CHEBI:32918", "phytohormone"]),
    ("salicylic_acid", "Salicylic Acid", "O=C(O)c1ccccc1O", "sage_teal", ["salicylate", "phytohormone", "plant_hormone"], ["CHEBI:16914", "phytohormone"]),
    ("methyl_salicylate", "Methyl Salicylate", "COC(=O)c1ccccc1O", "sage_teal", ["salicylate", "phytohormone", "plant_hormone"], ["CHEBI:31832", "phytohormone"]),
    ("jasmonic_acid", "Jasmonic Acid", "CCC=CCC1C(CC(=O)O)CCC1=O", "sage_teal", ["jasmonate", "phytohormone", "plant_hormone"], ["CHEBI:18292", "phytohormone"]),
    ("methyl_jasmonate", "Methyl Jasmonate", "CCC=CCC1C(CC(=O)OC)CCC1=O", "sage_teal", ["jasmonate", "phytohormone", "plant_hormone"], ["CHEBI:15920", "phytohormone"]),
    ("cis_jasmone", "cis-Jasmone", "CCC=CCC1=C(C)CCC1=O", "sage_teal", ["jasmonate", "phytohormone"], ["CHEBI:28422", "phytohormone"]),
    ("trans_zeatin", "trans-Zeatin", "CC(CO)=CCNc1ncnc2[nH]cnc12", "sage_teal", ["cytokinin", "phytohormone", "plant_hormone"], ["CHEBI:16522", "phytohormone"]),
    ("dihydrozeatin", "Dihydrozeatin", "CC(CO)CCNc1ncnc2[nH]cnc12", "sage_teal", ["cytokinin", "phytohormone", "plant_hormone"], ["CHEBI:15419", "phytohormone"]),
    ("isopentenyladenine", "N6-Isopentenyladenine", "CC(C)=CCNc1ncnc2[nH]cnc12", "sage_teal", ["cytokinin", "phytohormone", "plant_hormone"], ["CHEBI:15858", "phytohormone"]),
    ("kinetin", "Kinetin", "c1cc(CNc2ncnc3[nH]cnc23)oc1", "sage_teal", ["cytokinin", "phytohormone", "plant_hormone"], ["CHEBI:27820", "phytohormone"]),
    ("bap_6", "6-Benzylaminopurine (BAP)", "c1ccc(CNc2ncnc3[nH]cnc23)cc1", "sage_teal", ["cytokinin", "phytohormone", "plant_hormone"], ["CHEBI:28430", "phytohormone"]),
    ("meta_topolin", "meta-Topolin", "Oc1cccc(CNc2ncnc3[nH]cnc23)c1", "sage_teal", ["cytokinin", "phytohormone", "plant_hormone"], ["CHEBI:67263", "phytohormone"]),
    ("karrikin_1", "Karrikin-1 (KAR1)", "Cc1cc(=O)oc2ccoc12", "sage_teal", ["karrikin", "butenolide", "phytohormone"], ["CHEBI:67264", "phytohormone"]),
    ("gr24_core", "Strigolactone GR24 Core", "CC1=CC(OC=C2C(=O)OC3c4ccccc4CC23)OC1=O", "sage_teal", ["strigolactone", "phytohormone", "plant_hormone"], ["CHEBI:67265", "phytohormone"]),
    ("pipecolic_acid", "Pipecolic Acid", "O=C(O)C1CCCCN1", "sage_teal", ["plant_defense", "phytohormone"], ["CHEBI:17964", "phytohormone"]),
    ("n_hydroxypipecolic_acid", "N-Hydroxypipecolic Acid", "O=C(O)C1CCCCN1O", "sage_teal", ["plant_defense", "phytohormone"], ["CHEBI:142663", "phytohormone"]),
    ("dimboa", "DIMBOA", "COc1ccc2c(c1)N(O)C(=O)C(O)O2", "sage_teal", ["benzoxazinoid", "plant_defense"], ["CHEBI:16195", "phytohormone"]),
    ("sulforaphane", "Sulforaphane", "CS(=O)CCCCN=C=S", "sage_teal", ["isothiocyanate", "glucosinolate_product"], ["CHEBI:47807", "isothiocyanate"]),
    ("allyl_isothiocyanate", "Allyl Isothiocyanate", "C=CCN=C=S", "sage_teal", ["isothiocyanate", "glucosinolate_product"], ["CHEBI:16117", "isothiocyanate"]),
    ("phenethyl_isothiocyanate", "Phenethyl Isothiocyanate", "S=C=NCCc1ccccc1", "sage_teal", ["isothiocyanate", "glucosinolate_product"], ["CHEBI:8074", "isothiocyanate"]),
    ("allicin", "Allicin", "C=CCSS(=O)CC=C", "sage_teal", ["organosulfur", "allium_metabolite"], ["CHEBI:28413", "organosulfur"]),
    ("diallyl_disulfide", "Diallyl Disulfide", "C=CCSSCC=C", "sage_teal", ["organosulfur", "allium_metabolite"], ["CHEBI:4496", "organosulfur"]),
]


def build_polyketides(builder: ShardBuilder, quota: int) -> int:
    start = len(builder.records)
    coll = "Polyketides, Quinones & Microbial Metabolites"

    # 4A. Canonical named polyketides, quinones & phytohormones
    for slug, title, smi, pal, tags, onto in NAMED_POLYKETIDES:
        if len(builder.records) - start >= quota:
            return len(builder.records) - start
        builder.try_add(
            subprefix="pk",
            slug=slug,
            title=title,
            smiles=smi,
            collection=coll,
            palette=pal,
            tags=tags,
            ontology=onto,
        )

    # 4B. 1,4-Benzoquinone & Hydroquinone biosynthetic matrix
    bq_r2 = [("h", "", ""), ("me", "2-Methyl", "C"), ("ome", "2-Methoxy", "OC"), ("oh", "2-Hydroxy", "O"), ("et", "2-Ethyl", "CC"), ("prenyl", "2-Prenyl", "CC=C(C)C")]
    bq_r3 = [("h", "", ""), ("me", "3-Methyl", "C"), ("ome", "3-Methoxy", "OC"), ("oh", "3-Hydroxy", "O"), ("ipr", "3-Isopropyl", "C(C)C")]
    bq_r5 = [("h", "", ""), ("me", "5-Methyl", "C"), ("ome", "5-Methoxy", "OC"), ("oh", "5-Hydroxy", "O"), ("butyl", "5-Butyl", "CCCC"), ("hexyl", "5-Hexyl", "CCCCCC")]
    for s2, n2, g2 in bq_r2:
        for s3, n3, g3 in bq_r3:
            for s5, n5, g5 in bq_r5:
                if len(builder.records) - start >= 200:
                    break
                if not (g2 or g3 or g5):
                    continue
                smi = f"O=C1C{_sub(g2)}=C{_sub(g3)}C(=O)C{_sub(g5)}=C1"
                parts = [p for p in (n2, n3, n5) if p]
                title = f"{'-'.join(parts)} 1,4-Benzoquinone"
                slug = f"bq_2{s2}_3{s3}_5{s5}"
                builder.try_add(
                    subprefix="bq",
                    slug=slug,
                    title=title,
                    smiles=smi,
                    collection=coll,
                    palette="terracotta",
                    tags=["benzoquinone", "quinone", "polyketide"],
                    ontology=["CHEBI:22729", "quinone"],
                )

    # 4C. 1,4-Naphthoquinone biosynthetic matrix
    nq_c2 = [("h", "", ""), ("me", "2-Methyl", "C"), ("oh", "2-Hydroxy", "O"), ("ome", "2-Methoxy", "OC"), ("prenyl", "2-Prenyl", "CC=C(C)C"), ("et", "2-Ethyl", "CC")]
    nq_c3 = [("h", "", ""), ("me", "3-Methyl", "C"), ("oh", "3-Hydroxy", "O"), ("ome", "3-Methoxy", "OC")]
    nq_c5 = [("h", "", ""), ("oh", "5-Hydroxy", "O"), ("ome", "5-Methoxy", "OC")]
    nq_c7 = [("h", "", ""), ("me", "7-Methyl", "C"), ("oh", "7-Hydroxy", "O"), ("ome", "7-Methoxy", "OC")]
    for s2, n2, g2 in nq_c2:
        for s3, n3, g3 in nq_c3:
            for s5, n5, g5 in nq_c5:
                for s7, n7, g7 in nq_c7:
                    if len(builder.records) - start >= 360:
                        break
                    if not (g2 or g3 or g5 or g7):
                        continue
                    smi = f"O=C1C{_sub(g2)}=C{_sub(g3)}C(=O)c2c{_sub(g5)}cc{_sub(g7)}cc12"
                    parts = [p for p in (n2, n3, n5, n7) if p]
                    title = f"{'-'.join(parts)} 1,4-Naphthoquinone"
                    slug = f"nq_2{s2}_3{s3}_5{s5}_7{s7}"
                    builder.try_add(
                        subprefix="nq",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="terracotta",
                        tags=["naphthoquinone", "quinone", "polyketide"],
                        ontology=["CHEBI:25481", "quinone"],
                    )

    # 4D. Anthraquinone biosynthetic matrix
    aq_c1 = [("h", "", ""), ("oh", "1-Hydroxy", "O"), ("ome", "1-Methoxy", "OC")]
    aq_c2 = [("h", "", ""), ("me", "2-Methyl", "C"), ("oh", "2-Hydroxy", "O"), ("ome", "2-Methoxy", "OC"), ("cooh", "2-Carboxy", "C(=O)O"), ("ch2oh", "2-Hydroxymethyl", "CO")]
    aq_c3 = [("h", "", ""), ("oh", "3-Hydroxy", "O"), ("ome", "3-Methoxy", "OC"), ("me", "3-Methyl", "C")]
    aq_c8 = [("h", "", ""), ("oh", "8-Hydroxy", "O"), ("ome", "8-Methoxy", "OC")]
    for s1, n1, g1 in aq_c1:
        for s2, n2, g2 in aq_c2:
            for s3, n3, g3 in aq_c3:
                for s8, n8, g8 in aq_c8:
                    if len(builder.records) - start >= 500:
                        break
                    if not (g1 or g2 or g3 or g8):
                        continue
                    smi = f"O=C1c2c{_sub(g1)}c{_sub(g2)}c{_sub(g3)}cc2C(=O)c2cccc{_sub(g8)}c12"
                    parts = [p for p in (n1, n2, n3, n8) if p]
                    title = f"{'-'.join(parts)} Anthraquinone"
                    slug = f"aq_1{s1}_2{s2}_3{s3}_8{s8}"
                    builder.try_add(
                        subprefix="aq",
                        slug=slug,
                        title=title,
                        smiles=smi,
                        collection=coll,
                        palette="dusty_plum",
                        tags=["anthraquinone", "quinone", "polyketide"],
                        ontology=["CHEBI:22582", "quinone"],
                    )

    # 4E. Acylphloroglucinol, Resorcylic Acid, 2-Pyrone & Isocoumarin Polyketide matrix
    pk_acyls = [
        ("acetyl", "Acetyl", "C(=O)C"),
        ("propionyl", "Propionyl", "C(=O)CC"),
        ("butyryl", "Butyryl", "C(=O)CCC"),
        ("isobutyryl", "Isobutyryl", "C(=O)C(C)C"),
        ("valeryl", "Valeryl", "C(=O)CCCC"),
        ("isovaleryl", "Isovaleryl", "C(=O)CC(C)C"),
        ("hexanoyl", "Hexanoyl", "C(=O)CCCCC"),
        ("octanoyl", "Octanoyl", "C(=O)CCCCCCC"),
        ("benzoyl", "Benzoyl", "C(=O)c2ccccc2"),
        ("cinnamoyl", "Cinnamoyl", "C(=O)C=Cc2ccccc2"),
    ]
    phloro_subs = [
        ("h", "", ""),
        ("me", "C-Methyl", "C"),
        ("prenyl", "C-Prenyl", "CC=C(C)C"),
        ("geranyl", "C-Geranyl", "CC=C(C)CCC=C(C)C"),
        ("ome", "O-Methyl", "OC"),
        ("propyl", "C-Propyl", "CCC"),
        ("pentyl", "C-Pentyl", "CCCCC"),
    ]
    for ac_s, ac_n, ac_g in pk_acyls:
        for ps_s, ps_n, ps_g in phloro_subs:
            if len(builder.records) - start >= 620:
                break
            smi = f"Oc1cc(O)c({ac_g})c(O)c1{_sub(ps_g)}"
            title = f"{ps_n} {ac_n}phloroglucinol".strip()
            slug = f"phloro_{ps_s}_{ac_s}"
            builder.try_add(
                subprefix="phr",
                slug=slug,
                title=title,
                smiles=smi,
                collection=coll,
                palette="muted_ochre",
                tags=["acylphloroglucinol", "polyketide"],
                ontology=["CHEBI:33853", "polyketide"],
            )

    # 2-Pyrone polyketide matrix
    pyr_c4 = [("oh", "4-Hydroxy", "O"), ("ome", "4-Methoxy", "OC"), ("me", "4-Methyl", "C")]
    pyr_c6 = [
        ("me", "6-Methyl", "C"),
        ("et", "6-Ethyl", "CC"),
        ("pr", "6-Propyl", "CCC"),
        ("bu", "6-Butyl", "CCCC"),
        ("pent", "6-Pentyl", "CCCCC"),
        ("hept", "6-Heptyl", "CCCCCCC"),
        ("styryl", "6-Styryl", "C=Cc2ccccc2"),
        ("p_oh_styryl", "6-(4-Hydroxystyryl)", "C=Cc2ccc(O)cc2"),
        ("p_ome_styryl", "6-(4-Methoxystyryl)", "C=Cc2ccc(OC)cc2"),
        ("ph", "6-Phenyl", "c2ccccc2"),
    ]
    pyr_c3 = [("h", "", ""), ("me", "3-Methyl", "C"), ("et", "3-Ethyl", "CC")]
    for s3, n3, g3 in pyr_c3:
        for s4, n4, g4 in pyr_c4:
            for s6, n6, g6 in pyr_c6:
                if len(builder.records) - start >= 700:
                    break
                smi = f"O=c1c{_sub(g3)}c{_sub(g4)}cc{_sub(g6)}o1"
                parts = [p for p in (n3, n4, n6) if p]
                title = f"{'-'.join(parts)} 2-Pyrone"
                slug = f"pyr2_3{s3}_4{s4}_6{s6}"
                builder.try_add(
                    subprefix="pyr",
                    slug=slug,
                    title=title,
                    smiles=smi,
                    collection=coll,
                    palette="muted_ochre",
                    tags=["pyrone", "polyketide"],
                    ontology=["CHEBI:35586", "polyketide"],
                )

    # 4F. Phenazine, Siderophore Catecholate/Hydroxamate, Marine Bromo & Phytohormone matrix
    # Cytokinin N6-substituted purines
    ck_r = [
        ("allyl", "N6-Allyl", "CC=C"),
        ("propyl", "N6-Propyl", "CCC"),
        ("butyl", "N6-Butyl", "CCCC"),
        ("isobutyl", "N6-Isobutyl", "CC(C)C"),
        ("isopentyl", "N6-Isopentyl", "CCC(C)C"),
        ("o_oh_bn", "N6-(2-Hydroxybenzyl)", "Cc3ccccc3O"),
        ("p_oh_bn", "N6-(4-Hydroxybenzyl)", "Cc3ccc(O)cc3"),
        ("p_ome_bn", "N6-(4-Methoxybenzyl)", "Cc3ccc(OC)cc3"),
        ("m_ome_bn", "N6-(3-Methoxybenzyl)", "Cc3cccc(OC)c3"),
        ("p_me_bn", "N6-(4-Methylbenzyl)", "Cc3ccc(C)cc3"),
        ("p_f_bn", "N6-(4-Fluorobenzyl)", "Cc3ccc(F)cc3"),
        ("thienyl", "N6-(2-Thienylmethyl)", "c3ccsc3C"),
        ("pyridyl", "N6-(3-Pyridylmethyl)", "Cc3cccnc3"),
        ("phenethyl", "N6-Phenethyl", "CCc3ccccc3"),
        ("cinnamyl", "N6-Cinnamyl", "CC=Cc3ccccc3"),
    ]
    ck_c2 = [("h", "", ""), ("me", "2-Methyl", "C"), ("sme", "2-Methylthio", "SC"), ("cl", "2-Chloro", "Cl")]
    for sr, nr, gr in ck_r:
        for s2, n2, g2 in ck_c2:
            if len(builder.records) - start >= 755:
                break
            smi = f"{gr}Nc1nc{_sub(g2)}nc2[nH]cnc12"
            parts = [p for p in (n2, nr) if p]
            title = f"{'-'.join(parts)} Adenine (Cytokinin)"
            slug = f"cyto_2{s2}_{sr}"
            builder.try_add(
                subprefix="cyt",
                slug=slug,
                title=title,
                smiles=smi,
                collection=coll,
                palette="sage_teal",
                tags=["cytokinin", "phytohormone", "plant_hormone"],
                ontology=["CHEBI:23530", "phytohormone"],
            )

    # Siderophore catecholamides & hydroxamates + phenazine & auxin analogs
    phen_c1 = [("h", "", ""), ("oh", "1-Hydroxy", "O"), ("ome", "1-Methoxy", "OC"), ("cooh", "1-Carboxy", "C(=O)O"), ("coome", "1-Methoxycarbonyl", "C(=O)OC"), ("conh2", "1-Carbamoyl", "C(=O)N")]
    phen_c6 = [("h", "", ""), ("oh", "6-Hydroxy", "O"), ("ome", "6-Methoxy", "OC"), ("me", "6-Methyl", "C"), ("cooh", "6-Carboxy", "C(=O)O"), ("cl", "6-Chloro", "Cl")]
    phen_c9 = [("h", "", ""), ("oh", "9-Hydroxy", "O"), ("me", "9-Methyl", "C")]
    for s1, n1, g1 in phen_c1:
        for s6, n6, g6 in phen_c6:
            for s9, n9, g9 in phen_c9:
                if len(builder.records) - start >= quota:
                    break
                if not (g1 or g6 or g9):
                    continue
                smi = f"c1cc{_sub(g1)}c2nc3c{_sub(g6)}ccc{_sub(g9)}c3nc2c1"
                parts = [p for p in (n1, n6, n9) if p]
                title = f"{'-'.join(parts)} Phenazine"
                slug = f"phz_1{s1}_6{s6}_9{s9}"
                builder.try_add(
                    subprefix="phz",
                    slug=slug,
                    title=title,
                    smiles=smi,
                    collection=coll,
                    palette="slate_blue",
                    tags=["phenazine", "microbial_metabolite"],
                    ontology=["CHEBI:25967", "phenazine"],
                )

    return len(builder.records) - start


def main() -> None:
    builder = ShardBuilder()

    n_poly = build_polyphenols(builder, QUOTA_POLYPHENOLS)
    n_alk = build_alkaloids(builder, QUOTA_ALKALOIDS)
    n_terp = build_terpenoids(builder, QUOTA_TERPENOIDS)
    n_pk = build_polyketides(builder, QUOTA_POLYKETIDES)

    print(
        f"[shard_v2_17] Built counts: polyphenols={n_poly}/{QUOTA_POLYPHENOLS}, "
        f"alkaloids={n_alk}/{QUOTA_ALKALOIDS}, terpenoids={n_terp}/{QUOTA_TERPENOIDS}, "
        f"polyketides={n_pk}/{QUOTA_POLYKETIDES}, total={len(builder.records)}/{TARGET_TOTAL} "
        f"(skipped: valence={builder.skipped_valence}, lint={builder.skipped_lint}, "
        f"dup={builder.skipped_dup}, tm={builder.skipped_tm})"
    )

    assert len(builder.records) == TARGET_TOTAL, (
        f"Expected {TARGET_TOTAL} records, got {len(builder.records)}"
    )

    summary = svg_kit.write_v2_shard(
        SHARD_INDEX,
        builder.records,
        PREFIX,
        TARGET_TOTAL,
        DOMAIN_TITLE,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
