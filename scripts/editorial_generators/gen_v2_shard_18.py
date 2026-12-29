#!/usr/bin/env python3
"""FigSmith V2 Expansion Shard 18 (Chemistry Shard 6/8):
Organic Chemistry Functional Groups, Heterocycles, Click Chemistry & Building Blocks.

Generates and validates exactly 5,000 chemically accurate, valence-verified 2D Editorial
Flat-Scientific molecular icons using `chem_kit.smiles_to_svg(..., validate=True)` and
writes `corpus/editorial_scientific/expansion_50k/shard_v2_18.jsonl.zst` via `svg_kit.write_v2_shard`.

Section breakdown (5,000 total):
  1. Comprehensive Ring & Heterocycle Atlas            (1,800)
  2. Organic Functional Groups, Reagents & Protecting  (1,400)
  3. Click Chemistry, Bioorthogonal & Warheads           (900)
  4. Organocatalysts, Ligands, Solvents & Buffers        (900)
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import chem_kit
import svg_kit

SHARD_INDEX = 18
PREFIX = "fs_ed_chm_org_"
DOMAIN_TITLE = "Organic Chemistry, Heterocycles & Building Blocks"
TARGET_TOTAL = 5000
VALID_SLUG_RE = re.compile(r"[^a-z0-9_]+")


def slugify(text: str) -> str:
    s = text.lower().strip()
    s = s.replace("'", "").replace(",", "_").replace("-", "_").replace(" ", "_")
    s = s.replace("(", "_").replace(")", "_").replace("[", "_").replace("]", "_")
    s = s.replace("/", "_").replace(".", "_").replace("+", "plus")
    s = VALID_SLUG_RE.sub("_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s[:95]


class MoleculeRegistry:
    """Strict deduplicating, valence-verified, lint-checked molecule collector."""

    def __init__(self) -> None:
        self.records: List[Dict[str, Any]] = []
        prior_paths = [svg_kit.EXPANSION_50K_DIR / f"shard_v2_{i:02d}.jsonl.zst" for i in range(13, SHARD_INDEX)]
        self.seen_ik, self.seen_geom, self.seen_ids = chem_kit.load_prior_shard_dedup(prior_paths)
        self.seen_smiles: set[str] = set()
        self.seen_full: set[str] = set()
        self.skipped_dup: int = 0
        self.skipped_err: int = 0
        self.error_samples: List[str] = []

    def add(
        self,
        slug: str,
        title: str,
        smiles: str,
        *,
        palette: str = "slate_blue",
        tags: Sequence[str] = (),
        ontology: Sequence[str] = (),
        collection: str = DOMAIN_TITLE,
    ) -> bool:
        clean_slug = slugify(slug)
        if not clean_slug:
            return False
        iid = f"{PREFIX}{clean_slug}"
        if len(iid) > 120:
            iid = iid[:120].rstrip("_")
        if iid in self.seen_ids or smiles in self.seen_smiles:
            self.skipped_dup += 1
            return False

        # Trademark guard
        if svg_kit.check_trademark(iid, title, "FigSmith Editorial"):
            self.skipped_err += 1
            if len(self.error_samples) < 20:
                self.error_samples.append(f"TM:{iid}:{title}")
            return False

        try:
            ik = chem_kit.canonical_fixed_h_inchikey(smiles)
            if ik in self.seen_ik:
                self.skipped_dup += 1
                return False
            svg_text, formula, mw = chem_kit.smiles_to_svg(
                smiles,
                title,
                palette=palette,
                validate=True,
            )
        except Exception as exc:
            self.skipped_err += 1
            if len(self.error_samples) < 20:
                self.error_samples.append(f"CHEM:{iid}:{smiles}:{exc}")
            return False

        lint_errs = svg_kit.lint_svg_str(svg_text)
        if lint_errs:
            self.skipped_err += 1
            if len(self.error_samples) < 20:
                self.error_samples.append(f"LINT:{iid}:{lint_errs[0]}")
            return False

        h_full = hashlib.sha256(svg_text.encode("utf-8")).hexdigest()
        geom_only = svg_kit.COMMENT_RE.sub("", svg_text).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        if h_full in self.seen_full or h_geom in self.seen_geom:
            self.skipped_dup += 1
            return False

        self.seen_ids.add(iid)
        self.seen_smiles.add(smiles)
        self.seen_ik.add(ik)
        self.seen_full.add(h_full)
        self.seen_geom.add(h_geom)

        tag_list = list(dict.fromkeys([*tags, formula.lower()]))
        ont_list = list(dict.fromkeys(ontology or ["CHEBI:organic_molecular_entity"]))
        self.records.append(
            {
                "id": iid,
                "title": title,
                "category": "proteins-molecules",
                "collection": collection,
                "palette": palette,
                "tags": tag_list,
                "ontology": ont_list,
                "svg": svg_text,
                "formula": formula,
                "smiles": smiles,
                "mw": mw,
            }
        )
        return True

    @property
    def count(self) -> int:
        return len(self.records)


# ---------------------------------------------------------------------------
# Canonical Organic Substituents (ring digits 8/9 used to avoid core collisions)
# ---------------------------------------------------------------------------

SUBS_ALL: List[Tuple[str, str, str]] = [
    ("me", "Methyl", "C"),
    ("et", "Ethyl", "CC"),
    ("pr", "Propyl", "CCC"),
    ("ipr", "Isopropyl", "C(C)C"),
    ("tbu", "tert-Butyl", "C(C)(C)C"),
    ("cpr", "Cyclopropyl", "C8CC8"),
    ("f", "Fluoro", "F"),
    ("cl", "Chloro", "Cl"),
    ("br", "Bromo", "Br"),
    ("i", "Iodo", "I"),
    ("cf3", "Trifluoromethyl", "C(F)(F)F"),
    ("oh", "Hydroxy", "O"),
    ("ome", "Methoxy", "OC"),
    ("oet", "Ethoxy", "OCC"),
    ("ocf3", "Trifluoromethoxy", "OC(F)(F)F"),
    ("nh2", "Amino", "N"),
    ("nhme", "Methylamino", "NC"),
    ("nme2", "Dimethylamino", "N(C)C"),
    ("cn", "Cyano", "C#N"),
    ("no2", "Nitro", "[N+](=O)[O-]"),
    ("cho", "Formyl", "C=O"),
    ("ac", "Acetyl", "C(=O)C"),
    ("cooh", "Carboxy", "C(=O)O"),
    ("coome", "Methoxycarbonyl", "C(=O)OC"),
    ("cooet", "Ethoxycarbonyl", "C(=O)OCC"),
    ("conh2", "Carbamoyl", "C(=O)N"),
    ("sme", "Methylthio", "SC"),
    ("so2me", "Methylsulfonyl", "S(=O)(=O)C"),
    ("so2nh2", "Sulfamoyl", "S(=O)(=O)N"),
    ("boh2", "Boronic acid", "B(O)O"),
    ("ethynyl", "Ethynyl", "C#C"),
    ("vinyl", "Vinyl", "C=C"),
    ("ch2oh", "Hydroxymethyl", "CO"),
    ("ch2nh2", "Aminomethyl", "CN"),
    ("ph", "Phenyl", "c8ccccc8"),
]

# Compact high-diversity subset for disubstituted grids
SUBS_CORE: List[Tuple[str, str, str]] = [
    ("me", "Methyl", "C"),
    ("f", "Fluoro", "F"),
    ("cl", "Chloro", "Cl"),
    ("br", "Bromo", "Br"),
    ("cf3", "Trifluoromethyl", "C(F)(F)F"),
    ("oh", "Hydroxy", "O"),
    ("ome", "Methoxy", "OC"),
    ("nh2", "Amino", "N"),
    ("cn", "Cyano", "C#N"),
    ("no2", "Nitro", "[N+](=O)[O-]"),
    ("cho", "Formyl", "C=O"),
    ("cooh", "Carboxy", "C(=O)O"),
    ("coome", "Methoxycarbonyl", "C(=O)OC"),
    ("ac", "Acetyl", "C(=O)C"),
    ("ethynyl", "Ethynyl", "C#C"),
    ("boh2", "Boronic acid", "B(O)O"),
]

# N-substituents for NH heterocycles
N_SUBS: List[Tuple[str, str, str]] = [
    ("me", "Methyl", "C"),
    ("et", "Ethyl", "CC"),
    ("ipr", "Isopropyl", "C(C)C"),
    ("bn", "Benzyl", "Cc8ccccc8"),
    ("ph", "Phenyl", "c8ccccc8"),
    ("ac", "Acetyl", "C(=O)C"),
    ("boc", "Boc", "C(=O)OC(C)(C)C"),
    ("ms", "Mesyl", "S(=O)(=O)C"),
    ("ts", "Tosyl", "S(=O)(=O)c8ccc(C)cc8"),
    ("cho", "Formyl", "C=O"),
    ("ch2cn", "Cyanomethyl", "CC#N"),
    ("ch2coome", "Methoxycarbonylmethyl", "CC(=O)OC"),
]


# ===========================================================================
# SECTION 1: Comprehensive Ring & Heterocycle Atlas (Target: 1,800)
# ===========================================================================

def build_section_1_rings(reg: MoleculeRegistry, target: int = 1800) -> None:
    start_count = reg.count
    col = "Ring & Heterocycle Atlas"

    # 1A. Parent unsubstituted rings & heterocycles
    parents: List[Tuple[str, str, str, str, str]] = [
        # 3-membered
        ("cyclopropane", "Cyclopropane", "C1CC1", "3-membered", "lab_graphite"),
        ("cyclopropene", "Cyclopropene", "C1=CC1", "3-membered", "lab_graphite"),
        ("oxirane", "Oxirane (Epoxide)", "C1CO1", "3-membered", "terracotta"),
        ("aziridine", "Aziridine", "C1CN1", "3-membered", "slate_blue"),
        ("thiirane", "Thiirane (Episulfide)", "C1CS1", "3-membered", "muted_ochre"),
        ("2h_azirine", "2H-Azirine", "C1=NC1", "3-membered", "slate_blue"),
        ("diaziridine", "Diaziridine", "C1NN1", "3-membered", "slate_blue"),
        ("diazirine", "3H-Diazirine", "C1N=N1", "3-membered", "slate_blue"),
        ("dioxirane", "Dioxirane", "C1OO1", "3-membered", "terracotta"),
        # 4-membered
        ("cyclobutane", "Cyclobutane", "C1CCC1", "4-membered", "lab_graphite"),
        ("cyclobutene", "Cyclobutene", "C1=CCC1", "4-membered", "lab_graphite"),
        ("cyclobutanone", "Cyclobutanone", "O=C1CCC1", "4-membered", "terracotta"),
        ("oxetane", "Oxetane", "C1COC1", "4-membered", "terracotta"),
        ("azetidine", "Azetidine", "C1CNC1", "4-membered", "slate_blue"),
        ("thietane", "Thietane", "C1CSC1", "4-membered", "muted_ochre"),
        ("thietane_1_1_dioxide", "Thietane 1,1-Dioxide", "O=S1(=O)CCC1", "4-membered", "muted_ochre"),
        ("beta_lactam", "Beta-Lactam (Azetidin-2-one)", "O=C1CCN1", "4-membered", "slate_blue"),
        ("beta_lactone", "Beta-Lactone (Oxetan-2-one)", "O=C1CCO1", "4-membered", "terracotta"),
        # 5-membered saturated & partially unsaturated
        ("cyclopentane", "Cyclopentane", "C1CCCC1", "5-membered", "lab_graphite"),
        ("cyclopentene", "Cyclopentene", "C1=CCCC1", "5-membered", "lab_graphite"),
        ("cyclopentadiene", "1,3-Cyclopentadiene", "C1=CC=CC1", "5-membered", "lab_graphite"),
        ("cyclopentanone", "Cyclopentanone", "O=C1CCCC1", "5-membered", "terracotta"),
        ("thf", "Tetrahydrofuran (THF)", "C1CCOC1", "5-membered", "terracotta"),
        ("pyrrolidine", "Pyrrolidine", "C1CCNC1", "5-membered", "slate_blue"),
        ("thiolane", "Thiolane (Tetrahydrothiophene)", "C1CCSC1", "5-membered", "muted_ochre"),
        ("sulfolane", "Sulfolane (Thiolane 1,1-Dioxide)", "O=S1(=O)CCCC1", "5-membered", "muted_ochre"),
        ("1_3_dioxolane", "1,3-Dioxolane", "C1COCO1", "5-membered", "terracotta"),
        ("1_3_dithiolane", "1,3-Dithiolane", "C1CSCS1", "5-membered", "muted_ochre"),
        ("oxazolidine", "Oxazolidine", "C1COCN1", "5-membered", "slate_blue"),
        ("thiazolidine", "Thiazolidine", "C1CSCN1", "5-membered", "muted_ochre"),
        ("imidazolidine", "Imidazolidine", "C1CNCN1", "5-membered", "slate_blue"),
        ("pyrrolidin_2_one", "Pyrrolidin-2-one (Gamma-Butyrolactam)", "O=C1CCCN1", "5-membered", "slate_blue"),
        ("gamma_butyrolactone", "Gamma-Butyrolactone", "O=C1CCCO1", "5-membered", "terracotta"),
        ("succinimide", "Succinimide", "O=C1CCC(=O)N1", "5-membered", "slate_blue"),
        ("succinic_anhydride", "Succinic Anhydride", "O=C1CCC(=O)O1", "5-membered", "terracotta"),
        ("maleic_anhydride", "Maleic Anhydride", "O=C1C=CC(=O)O1", "5-membered", "terracotta"),
        ("maleimide", "Maleimide", "O=C1C=CC(=O)N1", "5-membered", "slate_blue"),
        ("oxazolidin_2_one", "Oxazolidin-2-one", "O=C1OCCN1", "5-membered", "slate_blue"),
        ("imidazolidin_2_one", "Imidazolidin-2-one", "O=C1NCCN1", "5-membered", "slate_blue"),
        ("hydantoin", "Hydantoin", "O=C1CNC(=O)N1", "5-membered", "slate_blue"),
        ("rhodanine", "Rhodanine", "O=C1CSC(=S)N1", "5-membered", "muted_ochre"),
        ("thiazolidinedione", "Thiazolidine-2,4-dione", "O=C1CSC(=O)N1", "5-membered", "muted_ochre"),
        # 5-membered aromatic
        ("pyrrole", "Pyrrole", "c1cc[nH]c1", "5-membered-aromatic", "slate_blue"),
        ("furan", "Furan", "c1ccoc1", "5-membered-aromatic", "terracotta"),
        ("thiophene", "Thiophene", "c1ccsc1", "5-membered-aromatic", "muted_ochre"),
        ("imidazole", "Imidazole", "c1c[nH]cn1", "5-membered-aromatic", "slate_blue"),
        ("pyrazole", "Pyrazole", "c1cc[nH]n1", "5-membered-aromatic", "slate_blue"),
        ("oxazole", "Oxazole", "c1cocn1", "5-membered-aromatic", "sage_teal"),
        ("isoxazole", "Isoxazole", "c1ccon1", "5-membered-aromatic", "sage_teal"),
        ("thiazole", "Thiazole", "c1cscn1", "5-membered-aromatic", "muted_ochre"),
        ("isothiazole", "Isothiazole", "c1ccsn1", "5-membered-aromatic", "muted_ochre"),
        ("1_2_3_triazole", "1H-1,2,3-Triazole", "c1cn[nH]n1", "5-membered-aromatic", "slate_blue"),
        ("1_2_4_triazole", "1H-1,2,4-Triazole", "c1nc[nH]n1", "5-membered-aromatic", "slate_blue"),
        ("1_2_4_oxadiazole", "1,2,4-Oxadiazole", "c1ncno1", "5-membered-aromatic", "sage_teal"),
        ("1_3_4_oxadiazole", "1,3,4-Oxadiazole", "c1nnco1", "5-membered-aromatic", "sage_teal"),
        ("1_2_5_oxadiazole", "1,2,5-Oxadiazole (Furazan)", "c1cnon1", "5-membered-aromatic", "sage_teal"),
        ("1_2_4_thiadiazole", "1,2,4-Thiadiazole", "c1ncns1", "5-membered-aromatic", "muted_ochre"),
        ("1_3_4_thiadiazole", "1,3,4-Thiadiazole", "c1nncs1", "5-membered-aromatic", "muted_ochre"),
        ("1_2_3_thiadiazole", "1,2,3-Thiadiazole", "c1cnns1", "5-membered-aromatic", "muted_ochre"),
        ("tetrazole", "1H-Tetrazole", "c1nn[nH]n1", "5-membered-aromatic", "dusty_plum"),
        # 6-membered saturated & aromatic
        ("cyclohexane", "Cyclohexane", "C1CCCCC1", "6-membered", "lab_graphite"),
        ("cyclohexene", "Cyclohexene", "C1=CCCCC1", "6-membered", "lab_graphite"),
        ("1_3_cyclohexadiene", "1,3-Cyclohexadiene", "C1=CC=CCC1", "6-membered", "lab_graphite"),
        ("1_4_cyclohexadiene", "1,4-Cyclohexadiene", "C1=CCC=CC1", "6-membered", "lab_graphite"),
        ("cyclohexanone", "Cyclohexanone", "O=C1CCCCC1", "6-membered", "terracotta"),
        ("thp", "Tetrahydropyran (THP)", "C1CCOCC1", "6-membered", "terracotta"),
        ("piperidine", "Piperidine", "C1CCNCC1", "6-membered", "slate_blue"),
        ("piperazine", "Piperazine", "C1CNCCN1", "6-membered", "slate_blue"),
        ("morpholine", "Morpholine", "C1COCCN1", "6-membered", "sage_teal"),
        ("thiomorpholine", "Thiomorpholine", "C1CSCCN1", "6-membered", "muted_ochre"),
        ("thiomorpholine_dioxide", "Thiomorpholine 1,1-Dioxide", "O=S1(=O)CCNCC1", "6-membered", "muted_ochre"),
        ("1_4_dioxane", "1,4-Dioxane", "C1COCCO1", "6-membered", "terracotta"),
        ("1_3_dioxane", "1,3-Dioxane", "C1COCOC1", "6-membered", "terracotta"),
        ("1_3_dithiane", "1,3-Dithiane", "C1CSCSC1", "6-membered", "muted_ochre"),
        ("delta_valerolactone", "Delta-Valerolactone", "O=C1CCCCO1", "6-membered", "terracotta"),
        ("delta_valerolactam", "Delta-Valerolactam (Piperidin-2-one)", "O=C1CCCCN1", "6-membered", "slate_blue"),
        ("glutarimide", "Glutarimide", "O=C1CCCC(=O)N1", "6-membered", "slate_blue"),
        ("benzene", "Benzene", "c1ccccc1", "6-membered-aromatic", "lab_graphite"),
        ("pyridine", "Pyridine", "c1ccncc1", "6-membered-aromatic", "slate_blue"),
        ("pyrimidine", "Pyrimidine", "c1cncnc1", "6-membered-aromatic", "slate_blue"),
        ("pyrazine", "Pyrazine", "c1cnccn1", "6-membered-aromatic", "slate_blue"),
        ("pyridazine", "Pyridazine", "c1ccnnc1", "6-membered-aromatic", "slate_blue"),
        ("1_3_5_triazine", "1,3,5-Triazine", "c1ncncn1", "6-membered-aromatic", "dusty_plum"),
        ("1_2_4_triazine", "1,2,4-Triazine", "c1cnncn1", "6-membered-aromatic", "dusty_plum"),
        ("1_2_4_5_tetrazine", "1,2,4,5-Tetrazine", "c1nncnn1", "6-membered-aromatic", "dusty_plum"),
        ("2_pyridone", "2-Pyridone", "O=c1cccc[nH]1", "6-membered-aromatic", "slate_blue"),
        ("4_pyridone", "4-Pyridone", "O=c1cc[nH]cc1", "6-membered-aromatic", "slate_blue"),
        ("2_pyrone", "2-Pyrone (Alpha-Pyrone)", "O=c1cccco1", "6-membered-aromatic", "terracotta"),
        ("4_pyrone", "4-Pyrone (Gamma-Pyrone)", "O=c1ccocc1", "6-membered-aromatic", "terracotta"),
        ("uracil", "Uracil (Pyrimidine-2,4-dione)", "O=c1cc[nH]c(=O)[nH]1", "6-membered-aromatic", "slate_blue"),
        ("barbituric_acid", "Barbituric Acid", "O=C1CC(=O)NC(=O)N1", "6-membered", "slate_blue"),
        # 7-membered
        ("cycloheptane", "Cycloheptane", "C1CCCCCC1", "7-membered", "lab_graphite"),
        ("cycloheptene", "Cycloheptene", "C1=CCCCCC1", "7-membered", "lab_graphite"),
        ("cycloheptanone", "Cycloheptanone", "O=C1CCCCCC1", "7-membered", "terracotta"),
        ("azepane", "Azepane (Hexamethyleneimine)", "C1CCCNCC1", "7-membered", "slate_blue"),
        ("oxepane", "Oxepane", "C1CCCOCC1", "7-membered", "terracotta"),
        ("thiepane", "Thiepane", "C1CCCSCC1", "7-membered", "muted_ochre"),
        ("caprolactam", "Epsilon-Caprolactam", "O=C1CCCCCN1", "7-membered", "slate_blue"),
        ("epsilon_caprolactone", "Epsilon-Caprolactone", "O=C1CCCCCO1", "7-membered", "terracotta"),
        ("1_4_diazepane", "1,4-Diazepane (Homopiperazine)", "C1CNCCCN1", "7-membered", "slate_blue"),
        ("1_4_oxazepane", "1,4-Oxazepane (Homomorpholine)", "C1COCCCN1", "7-membered", "sage_teal"),
        ("1h_1_4_diazepine", "1H-1,4-Diazepine", "C1=CCN=CC=N1", "7-membered", "slate_blue"),
        # 8-membered
        ("cyclooctane", "Cyclooctane", "C1CCCCCCC1", "8-membered", "lab_graphite"),
        ("1_5_cyclooctadiene", "1,5-Cyclooctadiene", "C1=CCCC=CCC1", "8-membered", "lab_graphite"),
        # Fused bicyclics & tricyclics
        ("naphthalene", "Naphthalene", "c1ccc2ccccc2c1", "fused-bicyclic", "lab_graphite"),
        ("indene", "1H-Indene", "C1c2ccccc2C=C1", "fused-bicyclic", "lab_graphite"),
        ("indane", "Indane", "C1Cc2ccccc2C1", "fused-bicyclic", "lab_graphite"),
        ("tetralin", "Tetralin (1,2,3,4-Tetrahydronaphthalene)", "C1CCc2ccccc2C1", "fused-bicyclic", "lab_graphite"),
        ("decalin", "Decalin (Decahydronaphthalene)", "C1CCC2CCCCC2C1", "fused-bicyclic", "lab_graphite"),
        ("azulene", "Azulene", "c1cccc2cccc2c1", "fused-bicyclic", "slate_blue"),
        ("indole", "Indole", "c1ccc2[nH]ccc2c1", "fused-bicyclic", "slate_blue"),
        ("indoline", "Indoline", "C1Cc2ccccc2N1", "fused-bicyclic", "slate_blue"),
        ("oxindole", "Oxindole", "O=C1Cc2ccccc2N1", "fused-bicyclic", "slate_blue"),
        ("isatin", "Isatin", "O=C1C(=O)c2ccccc2N1", "fused-bicyclic", "terracotta"),
        ("indazole", "1H-Indazole", "c1ccc2[nH]ncc2c1", "fused-bicyclic", "slate_blue"),
        ("benzimidazole", "Benzimidazole", "c1ccc2[nH]cnc2c1", "fused-bicyclic", "slate_blue"),
        ("benzoxazole", "Benzoxazole", "c1ccc2ocnc2c1", "fused-bicyclic", "sage_teal"),
        ("benzothiazole", "Benzothiazole", "c1ccc2scnc2c1", "fused-bicyclic", "muted_ochre"),
        ("benzofuran", "Benzofuran", "c1ccc2occc2c1", "fused-bicyclic", "terracotta"),
        ("benzothiophene", "Benzothiophene", "c1ccc2sccc2c1", "fused-bicyclic", "muted_ochre"),
        ("benzotriazole", "1H-Benzotriazole", "c1ccc2[nH]nnc2c1", "fused-bicyclic", "slate_blue"),
        ("quinoline", "Quinoline", "c1ccc2ncccc2c1", "fused-bicyclic", "slate_blue"),
        ("isoquinoline", "Isoquinoline", "c1ccc2cnccc2c1", "fused-bicyclic", "slate_blue"),
        ("tetrahydroquinoline", "1,2,3,4-Tetrahydroquinoline", "C1CCc2ccccc2N1", "fused-bicyclic", "slate_blue"),
        ("tetrahydroisoquinoline", "1,2,3,4-Tetrahydroisoquinoline", "C1CNc2ccccc2C1", "fused-bicyclic", "slate_blue"),
        ("quinoxaline", "Quinoxaline", "c1ccc2nccnc2c1", "fused-bicyclic", "slate_blue"),
        ("quinazoline", "Quinazoline", "c1ccc2ncncc2c1", "fused-bicyclic", "slate_blue"),
        ("cinnoline", "Cinnoline", "c1ccc2nnccc2c1", "fused-bicyclic", "slate_blue"),
        ("phthalazine", "Phthalazine", "c1ccc2cnncc2c1", "fused-bicyclic", "slate_blue"),
        ("purine", "9H-Purine", "c1ncc2[nH]cnc2n1", "fused-bicyclic", "dusty_plum"),
        ("pteridine", "Pteridine", "c1cnc2ncncc2n1", "fused-bicyclic", "dusty_plum"),
        ("7_azaindole", "7-Azaindole (1H-Pyrrolo[2,3-b]pyridine)", "c1cc2cc[nH]c2nc1", "fused-bicyclic", "slate_blue"),
        ("imidazo_1_2_a_pyridine", "Imidazo[1,2-a]pyridine", "c1ccn2ccnc2c1", "fused-bicyclic", "slate_blue"),
        ("pyrazolo_1_5_a_pyrimidine", "Pyrazolo[1,5-a]pyrimidine", "c1cn2nccc2nc1", "fused-bicyclic", "slate_blue"),
        ("chromane", "Chromane", "C1COc2ccccc2C1", "fused-bicyclic", "terracotta"),
        ("chromone", "Chromone", "O=c1ccoc2ccccc12", "fused-bicyclic", "terracotta"),
        ("coumarin", "Coumarin", "O=c1ccc2ccccc2o1", "fused-bicyclic", "terracotta"),
        ("phthalimide", "Phthalimide", "O=C1NC(=O)c2ccccc12", "fused-bicyclic", "slate_blue"),
        ("phthalic_anhydride", "Phthalic Anhydride", "O=C1OC(=O)c2ccccc12", "fused-bicyclic", "terracotta"),
        ("carbazole", "9H-Carbazole", "c1ccc2c(c1)[nH]c1ccccc21", "fused-tricyclic", "slate_blue"),
        ("dibenzofuran", "Dibenzofuran", "c1ccc2c(c1)oc1ccccc21", "fused-tricyclic", "terracotta"),
        ("dibenzothiophene", "Dibenzothiophene", "c1ccc2c(c1)sc1ccccc21", "fused-tricyclic", "muted_ochre"),
        ("acridine", "Acridine", "c1ccc2nc3ccccc3cc2c1", "fused-tricyclic", "slate_blue"),
        ("phenazine", "Phenazine", "c1ccc2nc3ccccc3nc2c1", "fused-tricyclic", "dusty_plum"),
        ("phenoxazine", "Phenoxazine", "c1ccc2c(c1)Oc1ccccc1N2", "fused-tricyclic", "sage_teal"),
        ("phenothiazine", "Phenothiazine", "c1ccc2c(c1)Sc1ccccc1N2", "fused-tricyclic", "muted_ochre"),
        ("xanthene", "9H-Xanthene", "C1c2ccccc2Oc2ccccc21", "fused-tricyclic", "terracotta"),
        ("xanthone", "Xanthone", "O=c1c2ccccc2oc2ccccc12", "fused-tricyclic", "terracotta"),
        ("anthracene", "Anthracene", "c1ccc2cc3ccccc3cc2c1", "fused-tricyclic", "lab_graphite"),
        ("anthraquinone", "9,10-Anthraquinone", "O=C1c2ccccc2C(=O)c2ccccc12", "fused-tricyclic", "terracotta"),
        ("phenanthrene", "Phenanthrene", "c1ccc2c(c1)ccc1ccccc21", "fused-tricyclic", "lab_graphite"),
        ("fluorene", "9H-Fluorene", "c1ccc2c(c1)Cc1ccccc21", "fused-tricyclic", "lab_graphite"),
        ("fluorenone", "9-Fluorenone", "O=C1c2ccccc2-c2ccccc12", "fused-tricyclic", "terracotta"),
        ("pyrene", "Pyrene", "c1cc2ccc3cccc4ccc(c1)c2c34", "fused-polycyclic", "lab_graphite"),
        # Spirocycles & bridged bicyclics
        ("spiro_3_3_heptane", "Spiro[3.3]heptane", "C1CC2(C1)CCC2", "spirocycle", "sage_teal"),
        ("2_azaspiro_3_3_heptane", "2-Azaspiro[3.3]heptane", "C1NC2(C1)CCC2", "spirocycle", "slate_blue"),
        ("2_oxa_6_azaspiro_3_3_heptane", "2-Oxa-6-azaspiro[3.3]heptane", "C1OC2(C1)CNC2", "spirocycle", "sage_teal"),
        ("2_oxaspiro_3_3_heptane", "2-Oxaspiro[3.3]heptane", "C1OC2(C1)CCC2", "spirocycle", "terracotta"),
        ("spiro_3_5_nonane", "Spiro[3.5]nonane", "C1CC2(C1)CCCCC2", "spirocycle", "sage_teal"),
        ("spiro_4_5_decane", "Spiro[4.5]decane", "C1CCC2(C1)CCCCC2", "spirocycle", "sage_teal"),
        ("1_oxaspiro_4_5_decane", "1-Oxaspiro[4.5]decane", "C1COC2(C1)CCCCC2", "spirocycle", "terracotta"),
        ("2_azaspiro_4_5_decane", "2-Azaspiro[4.5]decane", "C1NCC2(C1)CCCCC2", "spirocycle", "slate_blue"),
        ("spiro_5_5_undecane", "Spiro[5.5]undecane", "C1CCCC2(C1)CCCCC2", "spirocycle", "sage_teal"),
        ("norbornane", "Norbornane (Bicyclo[2.2.1]heptane)", "C1CC2CCC1C2", "bridged-bicyclic", "lab_graphite"),
        ("norbornene", "Norbornene (Bicyclo[2.2.1]hept-2-ene)", "C1=CC2CCC1C2", "bridged-bicyclic", "lab_graphite"),
        ("norbornadiene", "Norbornadiene", "C1=CC2C=CC1C2", "bridged-bicyclic", "lab_graphite"),
        ("bicyclo_1_1_1_pentane", "Bicyclo[1.1.1]pentane", "C1C2CC1C2", "bridged-bicyclic", "sage_teal"),
        ("bicyclo_2_2_2_octane", "Bicyclo[2.2.2]octane", "C1CC2CCC1CC2", "bridged-bicyclic", "lab_graphite"),
        ("quinuclidine", "Quinuclidine", "C1CN2CCC1CC2", "bridged-bicyclic", "slate_blue"),
        ("dabco", "DABCO (1,4-Diazabicyclo[2.2.2]octane)", "C1CN2CCN1CC2", "bridged-bicyclic", "slate_blue"),
        ("adamantane", "Adamantane", "C1C2CC3CC1CC(C2)C3", "bridged-polycyclic", "lab_graphite"),
        ("7_oxabicyclo_2_2_1_heptane", "7-Oxabicyclo[2.2.1]heptane", "C1CC2OC1CC2", "bridged-bicyclic", "terracotta"),
        ("2_azabicyclo_2_2_1_heptane", "2-Azabicyclo[2.2.1]heptane", "C1CC2CC1CN2", "bridged-bicyclic", "slate_blue"),
        ("tropane", "Tropane", "CN1C2CCC1CCC2", "bridged-bicyclic", "slate_blue"),
        ("cubane", "Cubane", "C12C3C4C1C5C2C3C45", "bridged-polycyclic", "lab_graphite"),
    ]
    for sl, ttl, smi, cls_tag, pal in parents:
        reg.add(
            f"ring_{sl}",
            ttl,
            smi,
            palette=pal,
            tags=["ring", "heterocycle", cls_tag, sl],
            ontology=["CHEBI:cyclic_compound", f"FIGSMITH:{cls_tag}"],
            collection=col,
        )

    # 1B. Mono-substituted regioisomers across diverse ring templates
    # Template format: (slug_prefix, title_fmt, smi_template_with_{R}, palette, cls_tag)
    mono_templates: List[Tuple[str, str, str, str, str]] = [
        # 3-membered
        ("cpr", "{R}cyclopropane", "C1CC1({R})", "lab_graphite", "3-membered"),
        ("oxirane_2", "2-{R}oxirane", "C1OC1({R})", "terracotta", "3-membered"),
        ("aziridine_2", "2-{R}aziridine", "C1NC1({R})", "slate_blue", "3-membered"),
        # 4-membered
        ("cbu", "{R}cyclobutane", "C1CCC1({R})", "lab_graphite", "4-membered"),
        ("oxetane_3", "3-{R}oxetane", "C1OC({R})C1", "terracotta", "4-membered"),
        ("oxetane_2", "2-{R}oxetane", "C1CC({R})O1", "terracotta", "4-membered"),
        ("azetidine_3", "3-{R}azetidine", "C1NC({R})C1", "slate_blue", "4-membered"),
        ("azetidine_2", "2-{R}azetidine", "C1CC({R})N1", "slate_blue", "4-membered"),
        ("blactam_3", "3-{R}azetidin-2-one", "O=C1NC({R})C1", "slate_blue", "4-membered"),
        # 5-membered saturated
        ("cpe", "{R}cyclopentane", "C1CCCC1({R})", "lab_graphite", "5-membered"),
        ("thf_2", "2-{R}tetrahydrofuran", "C1CCC({R})O1", "terracotta", "5-membered"),
        ("thf_3", "3-{R}tetrahydrofuran", "C1COC({R})C1", "terracotta", "5-membered"),
        ("pyrr_2", "2-{R}pyrrolidine", "C1CCC({R})N1", "slate_blue", "5-membered"),
        ("pyrr_3", "3-{R}pyrrolidine", "C1CNC({R})C1", "slate_blue", "5-membered"),
        # 5-membered aromatic
        ("pyrrole_2", "2-{R}-1H-pyrrole", "c1cc({R})[nH]c1", "slate_blue", "5-membered-aromatic"),
        ("pyrrole_3", "3-{R}-1H-pyrrole", "c1c({R})c[nH]c1", "slate_blue", "5-membered-aromatic"),
        ("furan_2", "2-{R}furan", "c1cc({R})oc1", "terracotta", "5-membered-aromatic"),
        ("furan_3", "3-{R}furan", "c1c({R})coc1", "terracotta", "5-membered-aromatic"),
        ("thiophene_2", "2-{R}thiophene", "c1cc({R})sc1", "muted_ochre", "5-membered-aromatic"),
        ("thiophene_3", "3-{R}thiophene", "c1c({R})csc1", "muted_ochre", "5-membered-aromatic"),
        ("imidazole_2", "2-{R}-1H-imidazole", "c1c[nH]c({R})n1", "slate_blue", "5-membered-aromatic"),
        ("imidazole_4", "4-{R}-1H-imidazole", "c1({R})c[nH]cn1", "slate_blue", "5-membered-aromatic"),
        ("pyrazole_3", "3-{R}-1H-pyrazole", "c1c({R})[nH]nc1", "slate_blue", "5-membered-aromatic"),
        ("pyrazole_4", "4-{R}-1H-pyrazole", "c1({R})cc[nH]n1", "slate_blue", "5-membered-aromatic"),
        ("oxazole_2", "2-{R}oxazole", "c1coc({R})n1", "sage_teal", "5-membered-aromatic"),
        ("oxazole_4", "4-{R}oxazole", "c1({R})cocn1", "sage_teal", "5-membered-aromatic"),
        ("isoxazole_3", "3-{R}isoxazole", "c1cc({R})no1", "sage_teal", "5-membered-aromatic"),
        ("isoxazole_5", "5-{R}isoxazole", "c1({R})ccno1", "sage_teal", "5-membered-aromatic"),
        ("thiazole_2", "2-{R}thiazole", "c1csc({R})n1", "muted_ochre", "5-membered-aromatic"),
        ("thiazole_4", "4-{R}thiazole", "c1({R})cscn1", "muted_ochre", "5-membered-aromatic"),
        ("thiazole_5", "5-{R}thiazole", "c1c({R})scn1", "muted_ochre", "5-membered-aromatic"),
        ("123triazole_4", "4-{R}-1H-1,2,3-triazole", "c1({R})cn[nH]n1", "slate_blue", "5-membered-aromatic"),
        ("124triazole_3", "3-{R}-1H-1,2,4-triazole", "c1nc({R})[nH]n1", "slate_blue", "5-membered-aromatic"),
        ("134oxadiazole_2", "2-{R}-1,3,4-oxadiazole", "c1nnc({R})o1", "sage_teal", "5-membered-aromatic"),
        ("134thiadiazole_2", "2-{R}-1,3,4-thiadiazole", "c1nnc({R})s1", "muted_ochre", "5-membered-aromatic"),
        ("tetrazole_5", "5-{R}-1H-tetrazole", "c1({R})nn[nH]n1", "dusty_plum", "5-membered-aromatic"),
        # 6-membered saturated
        ("chex", "{R}cyclohexane", "C1CCCCC1({R})", "lab_graphite", "6-membered"),
        ("thp_4", "4-{R}tetrahydropyran", "C1CC({R})CCO1", "terracotta", "6-membered"),
        ("pip_4", "4-{R}piperidine", "C1CC({R})CCN1", "slate_blue", "6-membered"),
        ("pip_3", "3-{R}piperidine", "C1CC({R})CNC1", "slate_blue", "6-membered"),
        ("pip_2", "2-{R}piperidine", "C1CCCC({R})N1", "slate_blue", "6-membered"),
        ("morph_2", "2-{R}morpholine", "C1COC({R})CN1", "sage_teal", "6-membered"),
        # 6-membered aromatic
        ("bz", "{R}benzene", "c1ccc({R})cc1", "lab_graphite", "6-membered-aromatic"),
        ("pyr_2", "2-{R}pyridine", "c1ccc({R})nc1", "slate_blue", "6-membered-aromatic"),
        ("pyr_3", "3-{R}pyridine", "c1cc({R})cnc1", "slate_blue", "6-membered-aromatic"),
        ("pyr_4", "4-{R}pyridine", "c1cc({R})ccn1", "slate_blue", "6-membered-aromatic"),
        ("pym_2", "2-{R}pyrimidine", "c1cnc({R})nc1", "slate_blue", "6-membered-aromatic"),
        ("pym_4", "4-{R}pyrimidine", "c1c({R})ncnc1", "slate_blue", "6-membered-aromatic"),
        ("pym_5", "5-{R}pyrimidine", "c1({R})cncnc1", "slate_blue", "6-membered-aromatic"),
        ("pyz_2", "2-{R}pyrazine", "c1cnc({R})cn1", "slate_blue", "6-membered-aromatic"),
        ("pdz_3", "3-{R}pyridazine", "c1cc({R})nnc1", "slate_blue", "6-membered-aromatic"),
        ("pdz_4", "4-{R}pyridazine", "c1c({R})cnnc1", "slate_blue", "6-membered-aromatic"),
        ("triazine_2", "2-{R}-1,3,5-triazine", "c1nc({R})ncn1", "dusty_plum", "6-membered-aromatic"),
        # 7-membered
        ("azepane_4", "4-{R}azepane", "C1CC({R})CCCN1", "slate_blue", "7-membered"),
        # Fused bicyclics
        ("naph_1", "1-{R}naphthalene", "c1ccc2c({R})cccc2c1", "lab_graphite", "fused-bicyclic"),
        ("naph_2", "2-{R}naphthalene", "c1ccc2cc({R})ccc2c1", "lab_graphite", "fused-bicyclic"),
        ("indole_2", "2-{R}-1H-indole", "c1ccc2[nH]c({R})cc2c1", "slate_blue", "fused-bicyclic"),
        ("indole_3", "3-{R}-1H-indole", "c1ccc2[nH]cc({R})c2c1", "slate_blue", "fused-bicyclic"),
        ("indole_5", "5-{R}-1H-indole", "c1cc({R})cc2[nH]ccc12", "slate_blue", "fused-bicyclic"),
        ("indole_6", "6-{R}-1H-indole", "c1cc2cc[nH]c2cc1({R})", "slate_blue", "fused-bicyclic"),
        ("indazole_3", "3-{R}-1H-indazole", "c1ccc2[nH]nc({R})c2c1", "slate_blue", "fused-bicyclic"),
        ("indazole_5", "5-{R}-1H-indazole", "c1cc({R})cc2[nH]ncc12", "slate_blue", "fused-bicyclic"),
        ("benzimid_2", "2-{R}-1H-benzimidazole", "c1ccc2[nH]c({R})nc2c1", "slate_blue", "fused-bicyclic"),
        ("benzimid_5", "5-{R}-1H-benzimidazole", "c1cc({R})cc2[nH]cnc12", "slate_blue", "fused-bicyclic"),
        ("benzox_2", "2-{R}benzoxazole", "c1ccc2oc({R})nc2c1", "sage_teal", "fused-bicyclic"),
        ("benzthiaz_2", "2-{R}benzothiazole", "c1ccc2sc({R})nc2c1", "muted_ochre", "fused-bicyclic"),
        ("benzofuran_2", "2-{R}benzofuran", "c1ccc2oc({R})cc2c1", "terracotta", "fused-bicyclic"),
        ("benzothiophene_2", "2-{R}benzothiophene", "c1ccc2sc({R})cc2c1", "muted_ochre", "fused-bicyclic"),
        ("quin_2", "2-{R}quinoline", "c1ccc2nc({R})ccc2c1", "slate_blue", "fused-bicyclic"),
        ("quin_3", "3-{R}quinoline", "c1ccc2ncc({R})cc2c1", "slate_blue", "fused-bicyclic"),
        ("quin_4", "4-{R}quinoline", "c1ccc2nccc({R})c2c1", "slate_blue", "fused-bicyclic"),
        ("quin_6", "6-{R}quinoline", "c1cc({R})cc2cccnc12", "slate_blue", "fused-bicyclic"),
        ("isoquin_1", "1-{R}isoquinoline", "c1ccc2c({R})nccc2c1", "slate_blue", "fused-bicyclic"),
        ("quinox_2", "2-{R}quinoxaline", "c1ccc2nc({R})cnc2c1", "slate_blue", "fused-bicyclic"),
        ("quinaz_4", "4-{R}quinazoline", "c1ccc2ncnc({R})c2c1", "slate_blue", "fused-bicyclic"),
        ("purine_6", "6-{R}-9H-purine", "c1nc({R})c2[nH]cnc2n1", "dusty_plum", "fused-bicyclic"),
        ("azaindole_5", "5-{R}-7-azaindole", "c1c({R})cc2cc[nH]c2n1", "slate_blue", "fused-bicyclic"),
        ("coumarin_7", "7-{R}coumarin", "O=c1ccc2ccc({R})cc2o1", "terracotta", "fused-bicyclic"),
        ("carbazole_3", "3-{R}-9H-carbazole", "c1cc({R})cc2c1[nH]c1ccccc21", "slate_blue", "fused-tricyclic"),
        # Spiro & bridged
        ("bcp_1", "1-{R}bicyclo[1.1.1]pentane", "C1C2CC1({R})C2", "sage_teal", "bridged-bicyclic"),
        ("bco_1", "1-{R}bicyclo[2.2.2]octane", "C1CC2CCC1({R})CC2", "lab_graphite", "bridged-bicyclic"),
        ("adamant_1", "1-{R}adamantane", "C1C2CC3CC1CC({R})(C2)C3", "lab_graphite", "bridged-polycyclic"),
        ("norborn_2", "2-{R}norbornane", "C1C({R})C2CCC1C2", "lab_graphite", "bridged-bicyclic"),
        ("azaspiro33_6", "6-{R}-2-azaspiro[3.3]heptane", "C1NC2(C1)CC({R})C2", "slate_blue", "spirocycle"),
    ]

    # Add N-substituted heterocycles
    n_templates = [
        ("pyrrole_1", "1-{R}pyrrole", "c1ccn({R})c1", "slate_blue", "5-membered-aromatic"),
        ("imidazole_1", "1-{R}imidazole", "c1cn({R})cn1", "slate_blue", "5-membered-aromatic"),
        ("pyrazole_1", "1-{R}pyrazole", "c1ccn({R})n1", "slate_blue", "5-membered-aromatic"),
        ("piperidine_1", "1-{R}piperidine", "C1CCN({R})CC1", "slate_blue", "6-membered"),
        ("piperazine_1", "1-{R}piperazine", "C1CN({R})CCN1", "slate_blue", "6-membered"),
        ("morpholine_4", "4-{R}morpholine", "C1COCCN1({R})", "sage_teal", "6-membered"),
        ("pyrrolidine_1", "1-{R}pyrrolidine", "C1CCN({R})C1", "slate_blue", "5-membered"),
        ("azetidine_1", "1-{R}azetidine", "C1CN({R})C1", "slate_blue", "4-membered"),
        ("indole_1", "1-{R}indole", "c1ccc2n({R})ccc2c1", "slate_blue", "fused-bicyclic"),
        ("indazole_1", "1-{R}indazole", "c1ccc2n({R})ncc2c1", "slate_blue", "fused-bicyclic"),
        ("benzimid_1", "1-{R}benzimidazole", "c1ccc2n({R})cnc2c1", "slate_blue", "fused-bicyclic"),
        ("carbazole_9", "9-{R}carbazole", "c1ccc2c(c1)n({R})c1ccccc21", "slate_blue", "fused-tricyclic"),
    ]
    for tpl_sl, tpl_ttl, tpl_smi, pal, cls_tag in n_templates:
        for s_sl, s_name, s_smi in N_SUBS:
            if reg.count - start_count >= target:
                return
            reg.add(
                f"ring_{tpl_sl}_{s_sl}",
                tpl_ttl.format(R=s_name),
                tpl_smi.format(R=s_smi),
                palette=pal,
                tags=["heterocycle", "n-substituted", cls_tag, tpl_sl, s_sl],
                ontology=["CHEBI:heterocyclic_compound", f"FIGSMITH:{cls_tag}"],
                collection=col,
            )

    # First pass: 14 canonical substituents across all mono_templates (~1,150 icons)
    for tpl_sl, tpl_ttl, tpl_smi, pal, cls_tag in mono_templates:
        for s_sl, s_name, s_smi in SUBS_ALL[:14]:
            if reg.count - start_count >= int(target * 0.72):
                break
            reg.add(
                f"ring_{tpl_sl}_{s_sl}",
                tpl_ttl.format(R=s_name),
                tpl_smi.format(R=s_smi),
                palette=pal,
                tags=["ring", "heterocycle", cls_tag, tpl_sl, s_sl],
                ontology=["CHEBI:cyclic_compound", f"FIGSMITH:{cls_tag}"],
                collection=col,
            )

    # 1C. Disubstituted regioisomers across key aromatic & heterocyclic cores
    di_templates: List[Tuple[str, str, str, str, str]] = [
        ("bz_1_2", "1-{R1}-2-{R2}benzene", "c1({R1})c({R2})cccc1", "lab_graphite", "disubstituted-arene"),
        ("bz_1_3", "1-{R1}-3-{R2}benzene", "c1({R1})cc({R2})ccc1", "lab_graphite", "disubstituted-arene"),
        ("bz_1_4", "1-{R1}-4-{R2}benzene", "c1({R1})ccc({R2})cc1", "lab_graphite", "disubstituted-arene"),
        ("pyr_2_3", "2-{R1}-3-{R2}pyridine", "c1cc({R2})c({R1})nc1", "slate_blue", "disubstituted-pyridine"),
        ("pyr_2_4", "2-{R1}-4-{R2}pyridine", "c1c({R2})cc({R1})nc1", "slate_blue", "disubstituted-pyridine"),
        ("pyr_2_5", "2-{R1}-5-{R2}pyridine", "c1({R2})ccc({R1})nc1", "slate_blue", "disubstituted-pyridine"),
        ("pyr_2_6", "2-{R1}-6-{R2}pyridine", "c1cc({R1})nc({R2})c1", "slate_blue", "disubstituted-pyridine"),
        ("pyr_3_5", "3-{R1}-5-{R2}pyridine", "c1({R1})cc({R2})cnc1", "slate_blue", "disubstituted-pyridine"),
        ("pym_2_4", "2-{R1}-4-{R2}pyrimidine", "c1c({R2})nc({R1})nc1", "slate_blue", "disubstituted-pyrimidine"),
        ("pym_4_6", "4-{R1}-6-{R2}pyrimidine", "c1({R1})ncnc({R2})c1", "slate_blue", "disubstituted-pyrimidine"),
        ("furan_2_5", "2-{R1}-5-{R2}furan", "c1({R1})ccc({R2})o1", "terracotta", "disubstituted-furan"),
        ("thiophene_2_5", "2-{R1}-5-{R2}thiophene", "c1({R1})ccc({R2})s1", "muted_ochre", "disubstituted-thiophene"),
        ("pyrrole_2_5", "2-{R1}-5-{R2}-1H-pyrrole", "c1({R1})ccc({R2})[nH]1", "slate_blue", "disubstituted-pyrrole"),
        ("thiazole_2_4", "2-{R1}-4-{R2}thiazole", "c1({R2})csc({R1})n1", "muted_ochre", "disubstituted-thiazole"),
        ("oxazole_2_4", "2-{R1}-4-{R2}oxazole", "c1({R2})coc({R1})n1", "sage_teal", "disubstituted-oxazole"),
        ("indole_2_5", "2-{R1}-5-{R2}-1H-indole", "c1cc({R2})cc2[nH]c({R1})cc12", "slate_blue", "disubstituted-indole"),
        ("quin_2_6", "2-{R1}-6-{R2}quinoline", "c1cc({R2})cc2ccc({R1})nc12", "slate_blue", "disubstituted-quinoline"),
    ]

    for tpl_sl, tpl_ttl, tpl_smi, pal, cls_tag in di_templates:
        for i, (s1_sl, s1_name, s1_smi) in enumerate(SUBS_CORE[:8]):
            for j, (s2_sl, s2_name, s2_smi) in enumerate(SUBS_CORE[:8]):
                if reg.count - start_count >= target:
                    return
                if i > j and tpl_sl in ("bz_1_2", "bz_1_3", "bz_1_4", "pyr_2_6", "pyr_3_5", "pym_4_6", "furan_2_5", "thiophene_2_5", "pyrrole_2_5"):
                    continue
                reg.add(
                    f"ring_{tpl_sl}_{s1_sl}_{s2_sl}",
                    tpl_ttl.format(R1=s1_name, R2=s2_name),
                    tpl_smi.format(R1=s1_smi, R2=s2_smi),
                    palette=pal,
                    tags=["ring", "heterocycle", "regioisomer", cls_tag, s1_sl, s2_sl],
                    ontology=["CHEBI:cyclic_compound", f"FIGSMITH:{cls_tag}"],
                    collection=col,
                )

    # Top up remaining Section 1 slots from remaining substituents on mono_templates
    for tpl_sl, tpl_ttl, tpl_smi, pal, cls_tag in mono_templates:
        for s_sl, s_name, s_smi in SUBS_ALL[14:]:
            if reg.count - start_count >= target:
                return
            reg.add(
                f"ring_{tpl_sl}_{s_sl}",
                tpl_ttl.format(R=s_name),
                tpl_smi.format(R=s_smi),
                palette=pal,
                tags=["ring", "heterocycle", cls_tag, tpl_sl, s_sl],
                ontology=["CHEBI:cyclic_compound", f"FIGSMITH:{cls_tag}"],
                collection=col,
            )


# ===========================================================================
# SECTION 2: Functional Groups, Named-Reaction Reagents & Protecting Groups (1,400)
# ===========================================================================

def build_section_2_functional_groups(reg: MoleculeRegistry, target: int = 1400) -> None:
    start_count = reg.count
    col = "Functional Groups, Reagents & Protecting Groups"

    # Diverse organic backbones R (ring digits 1..2 only; LAST atom is attachment point!)
    R_GROUPS: List[Tuple[str, str, str]] = [
        ("me", "Methyl", "C"),
        ("et", "Ethyl", "CC"),
        ("pr", "Propyl", "CCC"),
        ("bu", "Butyl", "CCCC"),
        ("pent", "Pentyl", "CCCCC"),
        ("hex", "Hexyl", "CCCCCC"),
        ("ipr", "Isopropyl", "CC(C)"),
        ("ibu", "Isobutyl", "CC(C)C"),
        ("sbu", "sec-Butyl", "CCC(C)"),
        ("tbu", "tert-Butyl", "CC(C)(C)"),
        ("neopent", "Neopentyl", "CC(C)(C)C"),
        ("allyl", "Allyl", "C=CC"),
        ("propargyl", "Propargyl", "C#CC"),
        ("cpr", "Cyclopropyl", "C1CC1"),
        ("cbu", "Cyclobutyl", "C1CCC1"),
        ("cpe", "Cyclopentyl", "C1CCCC1"),
        ("chex", "Cyclohexyl", "C1CCCCC1"),
        ("ph", "Phenyl", "c1ccccc1"),
        ("bn", "Benzyl", "c1ccccc1C"),
        ("phenethyl", "Phenethyl", "c1ccccc1CC"),
        ("p_tol", "4-Tolyl", "c1cc(C)ccc1"),
        ("p_anis", "4-Methoxyphenyl", "c1cc(OC)ccc1"),
        ("p_clph", "4-Chlorophenyl", "c1cc(Cl)ccc1"),
        ("p_fph", "4-Fluorophenyl", "c1cc(F)ccc1"),
        ("p_cf3ph", "4-Trifluoromethylphenyl", "c1cc(C(F)(F)F)ccc1"),
        ("p_noph", "4-Nitrophenyl", "c1cc([N+](=O)[O-])ccc1"),
        ("p_cnph", "4-Cyanophenyl", "c1cc(C#N)ccc1"),
        ("pyr3", "3-Pyridyl", "c1cnccc1"),
        ("thien2", "2-Thienyl", "c1ccsc1"),
        ("fur2", "2-Furyl", "c1ccoc1"),
    ]

    # 2A. Named functional group families × diverse R backbones
    fg_families: List[Tuple[str, str, str, str, str]] = [
        # (slug_fg, title_fmt, smi_fmt_with_{R}, palette, fg_tag)
        ("alcohol", "{R} Alcohol", "{R}O", "terracotta", "alcohol"),
        ("aldehyde", "{R} Carbaldehyde", "{R}C=O", "terracotta", "aldehyde"),
        ("methyl_ketone", "{R} Methyl Ketone", "{R}C(=O)C", "terracotta", "ketone"),
        ("ethyl_ketone", "{R} Ethyl Ketone", "{R}C(=O)CC", "terracotta", "ketone"),
        ("carboxylic_acid", "{R} Carboxylic Acid", "{R}C(=O)O", "terracotta", "carboxylic-acid"),
        ("acyl_chloride", "{R} Carbonyl Chloride", "{R}C(=O)Cl", "sage_teal", "acyl-chloride"),
        ("methyl_ester", "Methyl {R} Carboxylate", "{R}C(=O)OC", "terracotta", "ester"),
        ("ethyl_ester", "Ethyl {R} Carboxylate", "{R}C(=O)OCC", "terracotta", "ester"),
        ("tbu_ester", "tert-Butyl {R} Carboxylate", "{R}C(=O)OC(C)(C)C", "terracotta", "ester"),
        ("primary_amide", "{R} Carboxamide", "{R}C(=O)N", "slate_blue", "amide"),
        ("methyl_amide", "N-Methyl {R} Carboxamide", "{R}C(=O)NC", "slate_blue", "amide"),
        ("dimethyl_amide", "N,N-Dimethyl {R} Carboxamide", "{R}C(=O)N(C)C", "slate_blue", "amide"),
        ("primary_amine", "{R} Amine", "{R}N", "slate_blue", "amine"),
        ("methyl_amine", "N-Methyl {R} Amine", "{R}NC", "slate_blue", "amine"),
        ("dimethyl_amine", "N,N-Dimethyl {R} Amine", "{R}N(C)C", "slate_blue", "amine"),
        ("nitrile", "{R} Carbonitrile", "{R}C#N", "slate_blue", "nitrile"),
        ("isonitrile", "{R} Isocyanide", "{R}[N+]#[C-]", "slate_blue", "isonitrile"),
        ("oxime", "{R} Aldoxime", "{R}C=NO", "slate_blue", "oxime"),
        ("hydrazone", "{R} Hydrazone", "{R}C=NN", "slate_blue", "hydrazone"),
        ("imine", "N-Methyl {R} Imine", "{R}C=NC", "slate_blue", "imine"),
        ("urea", "{R} Urea", "{R}NC(=O)N", "slate_blue", "urea"),
        ("thiourea", "{R} Thiourea", "{R}NC(=S)N", "muted_ochre", "thiourea"),
        ("methyl_carbamate", "Methyl {R} Carbamate", "{R}NC(=O)OC", "slate_blue", "carbamate"),
        ("methyl_carbonate", "Methyl {R} Carbonate", "{R}OC(=O)OC", "terracotta", "carbonate"),
        ("nitro", "Nitro {R}", "{R}[N+](=O)[O-]", "terracotta", "nitro"),
        ("nitroso", "Nitroso {R}", "{R}N=O", "slate_blue", "nitroso"),
        ("azide", "{R} Azide", "{R}N=[N+]=[N-]", "dusty_plum", "azide"),
        ("isocyanate", "{R} Isocyanate", "{R}N=C=O", "terracotta", "isocyanate"),
        ("isothiocyanate", "{R} Isothiocyanate", "{R}N=C=S", "muted_ochre", "isothiocyanate"),
        ("thiol", "{R} Thiol", "{R}S", "muted_ochre", "thiol"),
        ("methyl_sulfide", "Methyl {R} Sulfide", "{R}SC", "muted_ochre", "thioether"),
        ("methyl_disulfide", "Methyl {R} Disulfide", "{R}SSC", "muted_ochre", "disulfide"),
        ("methyl_sulfoxide", "Methyl {R} Sulfoxide", "{R}S(=O)C", "muted_ochre", "sulfoxide"),
        ("methyl_sulfone", "Methyl {R} Sulfone", "{R}S(=O)(=O)C", "muted_ochre", "sulfone"),
        ("sulfonamide", "{R} Sulfonamide", "{R}S(=O)(=O)N", "muted_ochre", "sulfonamide"),
        ("sulfonic_acid", "{R} Sulfonic Acid", "{R}S(=O)(=O)O", "muted_ochre", "sulfonic-acid"),
        ("boronic_acid", "{R} Boronic Acid", "{R}B(O)O", "terracotta", "boronic-acid"),
        ("bpin", "{R} Pinacol Boronate (Bpin)", "{R}B9OC(C)(C)C(C)(C)O9", "terracotta", "pinacol-boronate"),
        ("bf3k_anion", "{R} Trifluoroborate Anion", "{R}[B-](F)(F)F", "sage_teal", "trifluoroborate"),
        ("phosphine", "Dimethyl {R} Phosphine", "{R}P(C)C", "dusty_plum", "phosphine"),
        ("phosphine_oxide", "Dimethyl {R} Phosphine Oxide", "{R}P(=O)(C)C", "dusty_plum", "phosphine-oxide"),
        ("diethyl_phosphonate", "Diethyl {R} Phosphonate", "{R}P(=O)(OCC)OCC", "dusty_plum", "phosphonate"),
        ("phosphoramide", "N,N,N',N'-Tetramethyl {R} Phosphonamide", "{R}P(=O)(N(C)C)N(C)C", "dusty_plum", "phosphoramide"),
        ("tms_ether", "{R} Trimethylsilyl Ether (TMS)", "{R}O[Si](C)(C)C", "lab_graphite", "organosilane"),
        ("tes_ether", "{R} Triethylsilyl Ether (TES)", "{R}O[Si](CC)(CC)CC", "lab_graphite", "organosilane"),
        ("tbs_ether", "{R} tert-Butyldimethylsilyl Ether (TBS)", "{R}O[Si](C)(C)C(C)(C)C", "lab_graphite", "organosilane"),
        ("tips_ether", "{R} Triisopropylsilyl Ether (TIPS)", "{R}O[Si](C(C)C)(C(C)C)C(C)C", "lab_graphite", "organosilane"),
        ("tms_alkyne", "Trimethylsilyl {R} Alkyne", "{R}C#C[Si](C)(C)C", "lab_graphite", "organosilane"),
        ("epoxide", "2-{R} Oxirane (Epoxide)", "{R}C9CO9", "terracotta", "epoxide"),
        ("allene", "{R} Allene", "{R}C=C=C", "lab_graphite", "allene"),
        ("alkyne", "{R} Acetylene", "{R}C#C", "lab_graphite", "alkyne"),
        ("e_alkene", "(E)-1-{R} Propene", "{R}/C=C/C", "lab_graphite", "alkene"),
        ("z_alkene", "(Z)-1-{R} Propene", "{R}/C=C\\C", "lab_graphite", "alkene"),
        ("anhydride", "{R} Acetic Anhydride", "{R}C(=O)OC(=O)C", "terracotta", "anhydride"),
        ("diazo_ketone", "{R} Diazomethyl Ketone", "{R}C(=O)C=[N+]=[N-]", "dusty_plum", "diazo"),
    ]

    for fg_sl, fg_ttl, fg_smi, pal, fg_tag in fg_families:
        # Take 18 diverse R groups per functional group family (~990 icons)
        for r_sl, r_name, r_smi in R_GROUPS[:18]:
            if reg.count - start_count >= int(target * 0.72):
                break
            # Skip invalid combinations like aryl-N with double bond to ring
            reg.add(
                f"fg_{fg_sl}_{r_sl}",
                fg_ttl.format(R=r_name),
                fg_smi.format(R=r_smi),
                palette=pal,
                tags=["functional-group", fg_tag, r_sl],
                ontology=["CHEBI:organic_functional_group", f"FIGSMITH:{fg_tag}"],
                collection=col,
            )

    # 2B. Protecting Group Conjugates (Boc, Fmoc, Cbz, Alloc, Trt, PMB, MOM, THP, Ac, Bz, Ts, Ms, Ns, Piv, Tf)
    pg_defs: List[Tuple[str, str, str, str]] = [
        ("boc", "Boc", "C(=O)OC(C)(C)C", "slate_blue"),
        ("cbz", "Cbz", "C(=O)OCc8ccccc8", "slate_blue"),
        ("alloc", "Alloc", "C(=O)OCC=C", "sage_teal"),
        ("fmoc", "Fmoc", "C(=O)OCC8c9ccccc9-c%10ccccc8%10", "dusty_plum"),
        ("ac", "Acetyl (Ac)", "C(=O)C", "terracotta"),
        ("bz", "Benzoyl (Bz)", "C(=O)c8ccccc8", "terracotta"),
        ("piv", "Pivaloyl (Piv)", "C(=O)C(C)(C)C", "terracotta"),
        ("tfa", "Trifluoroacetyl (TFA)", "C(=O)C(F)(F)F", "sage_teal"),
        ("ts", "Tosyl (Ts)", "S(=O)(=O)c8ccc(C)cc8", "muted_ochre"),
        ("ms", "Mesyl (Ms)", "S(=O)(=O)C", "muted_ochre"),
        ("ns", "Nosyl (Ns)", "S(=O)(=O)c8ccc([N+](=O)[O-])cc8", "muted_ochre"),
        ("tf", "Triflyl (Tf)", "S(=O)(=O)C(F)(F)F", "sage_teal"),
        ("pmb", "PMB (4-Methoxybenzyl)", "Cc8ccc(OC)cc8", "terracotta"),
        ("mom", "MOM (Methoxymethyl)", "COC", "terracotta"),
        ("thp", "THP (Tetrahydropyranyl)", "C8CCCCO8", "terracotta"),
        ("trt", "Trityl (Trt)", "C(c8ccccc8)(c9ccccc9)c%10ccccc%10", "lab_graphite"),
    ]
    pg_substrates: List[Tuple[str, str, str, bool]] = [
        # (slug, name, smi_with_{PG}, is_nitrogen)
        ("gly_ome", "Glycine Methyl Ester", "COC(=O)CN{PG}", True),
        ("ala_ome", "Alanine Methyl Ester", "COC(=O)C(C)N{PG}", True),
        ("val_ome", "Valine Methyl Ester", "COC(=O)C(C(C)C)N{PG}", True),
        ("phe_ome", "Phenylalanine Methyl Ester", "COC(=O)C(Cc1ccccc1)N{PG}", True),
        ("pro_ome", "Proline Methyl Ester", "COC(=O)C1CCCN1{PG}", True),
        ("piperidine", "Piperidine", "C1CCN({PG})CC1", True),
        ("piperazine", "Piperazine", "C1CN({PG})CCN1", True),
        ("aniline", "Aniline", "c1ccc(N{PG})cc1", True),
        ("benzylamine", "Benzylamine", "c1ccc(CN{PG})cc1", True),
        ("ethanol", "Ethanol", "CCO{PG}", False),
        ("benzyl_alcohol", "Benzyl Alcohol", "c1ccc(CO{PG})cc1", False),
        ("phenol", "Phenol", "c1ccc(O{PG})cc1", False),
        ("cyclohexanol", "Cyclohexanol", "C1CCC(O{PG})CC1", False),
        ("ethanethiol", "Ethanethiol", "CCS{PG}", False),
        ("thiophenol", "Thiophenol", "c1ccc(S{PG})cc1", False),
    ]
    for pg_sl, pg_name, pg_smi, pal in pg_defs:
        for sub_sl, sub_name, sub_smi, is_n in pg_substrates:
            if reg.count - start_count >= target - 90:
                break
            # Skip chemically odd pairs (e.g., MOM/THP on primary amine)
            if is_n and pg_sl in ("mom", "thp"):
                continue
            if not is_n and pg_sl in ("fmoc", "cbz", "alloc", "ns"):
                continue
            reg.add(
                f"pg_{pg_sl}_{sub_sl}",
                f"{pg_name}-Protected {sub_name}",
                sub_smi.format(PG=pg_smi),
                palette=pal,
                tags=["protecting-group", pg_sl, sub_sl],
                ontology=["CHEBI:protecting_group", f"FIGSMITH:pg_{pg_sl}"],
                collection=col,
            )

    # 2C. Canonical Named-Reaction Reagents & Classic Organic Building Blocks
    named_reagents: List[Tuple[str, str, str, str, str]] = [
        ("mcpba", "mCPBA (3-Chloroperbenzoic Acid)", "O=C(OO)c1cccc(Cl)c1", "terracotta", "oxidant"),
        ("peracetic_acid", "Peracetic Acid", "CC(=O)OO", "terracotta", "oxidant"),
        ("tbhp", "tert-Butyl Hydroperoxide (TBHP)", "CC(C)(C)OO", "terracotta", "oxidant"),
        ("benzoyl_peroxide", "Benzoyl Peroxide", "O=C(OOC(=O)c1ccccc1)c1ccccc1", "terracotta", "radical-initiator"),
        ("aibn", "AIBN (Azobisisobutyronitrile)", "CC(C)(C#N)N=NC(C)(C)C#N", "slate_blue", "radical-initiator"),
        ("nbs", "NBS (N-Bromosuccinimide)", "O=C1CCC(=O)N1Br", "terracotta", "halogenating-reagent"),
        ("ncs", "NCS (N-Chlorosuccinimide)", "O=C1CCC(=O)N1Cl", "sage_teal", "halogenating-reagent"),
        ("nis", "NIS (N-Iodosuccinimide)", "O=C1CCC(=O)N1I", "dusty_plum", "halogenating-reagent"),
        ("dbdmh", "1,3-Dibromo-5,5-dimethylhydantoin", "CC1(C)C(=O)N(Br)C(=O)N1Br", "terracotta", "halogenating-reagent"),
        ("selectfluor_core", "Chloromethyl-DABCO Core (Electrophilic Fluorination)", "ClC[N+]12CC[N+](F)(CC1)CC2", "sage_teal", "fluorinating-reagent"),
        ("oxalyl_chloride", "Oxalyl Chloride (Swern Reagent)", "O=C(Cl)C(=O)Cl", "sage_teal", "oxidant"),
        ("thionyl_chloride", "Thionyl Chloride", "O=S(Cl)Cl", "muted_ochre", "chlorinating-reagent"),
        ("sulfuryl_chloride", "Sulfuryl Chloride", "O=S(=O)(Cl)Cl", "muted_ochre", "chlorinating-reagent"),
        ("phosgene", "Phosgene", "O=C(Cl)Cl", "sage_teal", "carbonylating-reagent"),
        ("triphosgene", "Triphosgene", "O=C(OC(Cl)(Cl)Cl)OC(Cl)(Cl)Cl", "sage_teal", "carbonylating-reagent"),
        ("dead", "Diethyl Azodicarboxylate (DEAD, Mitsunobu)", "CCOC(=O)N=NC(=O)OCC", "terracotta", "mitsunobu"),
        ("diad", "Diisopropyl Azodicarboxylate (DIAD, Mitsunobu)", "CC(C)OC(=O)N=NC(=O)OC(C)C", "terracotta", "mitsunobu"),
        ("lawesson_reagent", "Lawesson Reagent", "COc1ccc(P2(=S)SP(=S)(c3ccc(OC)cc3)S2)cc1", "muted_ochre", "thionation"),
        ("ibx", "2-Iodoxybenzoic Acid (IBX)", "O=C1OI(=O)(O)c2ccccc21", "dusty_plum", "oxidant"),
        ("dmp", "Dess-Martin Periodinane (DMP)", "CC(=O)OI1(OC(=O)C)(OC(=O)C)OC(=O)c2ccccc21", "dusty_plum", "oxidant"),
        ("dast", "Diethylaminosulfur Trifluoride (DAST)", "CCN(CC)S(F)(F)F", "sage_teal", "fluorinating-reagent"),
        ("boc2o", "Di-tert-butyl Dicarbonate (Boc2O)", "CC(C)(C)OC(=O)OC(=O)OC(C)(C)C", "terracotta", "protecting-reagent"),
        ("acetic_anhydride", "Acetic Anhydride", "CC(=O)OC(=O)C", "terracotta", "acylating-reagent"),
        ("tfaa", "Trifluoroacetic Anhydride (TFAA)", "FC(F)(F)C(=O)OC(=O)C(F)(F)F", "sage_teal", "acylating-reagent"),
        ("triflic_anhydride", "Triflic Anhydride (Tf2O)", "FC(F)(F)S(=O)(=O)OS(=O)(=O)C(F)(F)F", "sage_teal", "sulfonylating-reagent"),
        ("tosyl_chloride", "4-Toluenesulfonyl Chloride (TsCl)", "Cc1ccc(S(=O)(=O)Cl)cc1", "muted_ochre", "sulfonylating-reagent"),
        ("mesyl_chloride", "Methanesulfonyl Chloride (MsCl)", "CS(=O)(=O)Cl", "muted_ochre", "sulfonylating-reagent"),
        ("nosyl_chloride", "4-Nitrobenzenesulfonyl Chloride (NsCl)", "O=[N+]([O-])c1ccc(S(=O)(=O)Cl)cc1", "muted_ochre", "sulfonylating-reagent"),
        ("trimethylsilyl_chloride", "Trimethylsilyl Chloride (TMSCl)", "C[Si](C)(C)Cl", "lab_graphite", "silylating-reagent"),
        ("tbs_chloride", "tert-Butyldimethylsilyl Chloride (TBSCl)", "CC(C)(C)[Si](C)(C)Cl", "lab_graphite", "silylating-reagent"),
        ("tips_chloride", "Triisopropylsilyl Chloride (TIPSCl)", "CC(C)[Si](Cl)(C(C)C)C(C)C", "lab_graphite", "silylating-reagent"),
        ("bstfa", "BSTFA (Silylating Reagent)", "C[Si](C)(C)OC(C(F)(F)F)=N[Si](C)(C)C", "lab_graphite", "silylating-reagent"),
        ("b2pin2", "Bis(pinacolato)diboron (B2pin2)", "CC1(C)OB(B2OC(C)(C)C(C)(C)O2)OC1(C)C", "terracotta", "borylation"),
        ("hbp_pin", "Pinacolborane (HBpin)", "CC1(C)OBOC1(C)C", "terracotta", "borylation"),
        ("catecholborane", "Catecholborane", "B1Oc2ccccc2O1", "terracotta", "borylation"),
        ("9_bbn_monomer", "9-Borabicyclo[3.3.1]nonane (9-BBN)", "B1C2CCCC1CCC2", "terracotta", "hydroboration"),
        ("dibal_h", "Diisobutylaluminum Hydride (DIBAL-H)", "CC(C)C[AlH]CC(C)C", "dusty_plum", "reductant"),
        ("trimethylsilyl_diazomethane", "Trimethylsilyldiazomethane", "C[Si](C)(C)C=[N+]=[N-]", "dusty_plum", "methylating-reagent"),
        ("dimethyl_sulfate", "Dimethyl Sulfate", "COS(=O)(=O)OC", "muted_ochre", "methylating-reagent"),
        ("methyl_triflate", "Methyl Triflate", "COS(=O)(=O)C(F)(F)F", "sage_teal", "methylating-reagent"),
        ("triethyl_phosphonoacetate", "Triethyl Phosphonoacetate (HWE Reagent)", "CCOC(=O)CP(=O)(OCC)OCC", "dusty_plum", "olefination"),
        ("methylenetriphenylphosphorane", "Methylenetriphenylphosphorane (Wittig Ylide)", "C=P(c1ccccc1)(c2ccccc2)c3ccccc3", "dusty_plum", "olefination"),
        ("ethyl_diazoacetate", "Ethyl Diazoacetate", "CCOC(=O)C=[N+]=[N-]", "dusty_plum", "carbene-precursor"),
        ("tosmic", "TosMIC (Toluenesulfonylmethyl Isocyanide)", "Cc1ccc(S(=O)(=O)C[N+]#[C-])cc1", "muted_ochre", "heterocycle-synthesis"),
        ("togni_reagent", "Togni Trifluoromethylation Reagent", "CC1(C)OI(C(F)(F)F)c2ccccc21", "sage_teal", "trifluoromethylation"),
        ("rupert_prakash", "Ruppert-Prakash Reagent (TMSCF3)", "C[Si](C)(C)C(F)(F)F", "sage_teal", "trifluoromethylation"),
        ("ddq", "DDQ (2,3-Dichloro-5,6-dicyano-1,4-benzoquinone)", "O=C1C(Cl)=C(Cl)C(=O)C(C#N)=C1C#N", "terracotta", "oxidant"),
        ("chloranil", "p-Chloranil (Tetrachloro-1,4-benzoquinone)", "O=C1C(Cl)=C(Cl)C(=O)C(Cl)=C1Cl", "sage_teal", "oxidant"),
        ("p_benzoquinone", "1,4-Benzoquinone", "O=C1C=CC(=O)C=C1", "terracotta", "oxidant"),
        ("hydroquinone", "Hydroquinone", "Oc1ccc(O)cc1", "terracotta", "reductant"),
        ("catechol", "Catechol", "Oc1ccccc1O", "terracotta", "phenol"),
        ("resorcinol", "Resorcinol", "Oc1cccc(O)c1", "terracotta", "phenol"),
        ("phloroglucinol", "Phloroglucinol", "Oc1cc(O)cc(O)c1", "terracotta", "phenol"),
        ("pyrogallol", "Pyrogallol", "Oc1cccc(O)c1O", "terracotta", "phenol"),
        ("meldrum_acid", "Meldrum Acid", "CC1(C)OC(=O)CC(=O)O1", "terracotta", "enolate-precursor"),
        ("diethyl_malonate", "Diethyl Malonate", "CCOC(=O)CC(=O)OCC", "terracotta", "enolate-precursor"),
        ("ethyl_acetoacetate", "Ethyl Acetoacetate", "CCOC(=O)CC(=O)C", "terracotta", "enolate-precursor"),
        ("acetylacetone", "Acetylacetone (2,4-Pentanedione)", "CC(=O)CC(=O)C", "terracotta", "diketone"),
        ("dimedone", "Dimedone", "CC1(C)CC(=O)CC(=O)C1", "terracotta", "diketone"),
        ("ethyl_cyanoacetate", "Ethyl Cyanoacetate", "CCOC(=O)CC#N", "slate_blue", "building-block"),
        ("malononitrile", "Malononitrile", "N#CCC#N", "slate_blue", "building-block"),
        ("tcnq", "TCNQ (Tetracyanoquinodimethane)", "N#CC(C#N)=C1C=CC(=C(C#N)C#N)C=C1", "slate_blue", "electron-acceptor"),
        ("ttf", "Tetrathiafulvalene (TTF)", "S1C=CS/C1=C2\\SC=CS2", "muted_ochre", "electron-donor"),
        ("methyl_vinyl_ketone", "Methyl Vinyl Ketone (Robinson Annulation)", "CC(=O)C=C", "terracotta", "michael-acceptor"),
        ("acrolein", "Acrolein", "O=CC=C", "terracotta", "michael-acceptor"),
        ("acrylonitrile", "Acrylonitrile", "N#CC=C", "slate_blue", "michael-acceptor"),
        ("dimethyl_acetylenedicarboxylate", "DMAD (Dimethyl Acetylenedicarboxylate)", "COC(=O)C#CC(=O)OC", "terracotta", "dienophile"),
        ("danishefsky_diene", "Danishefsky Diene", "COC=CC(=C)O[Si](C)(C)C", "lab_graphite", "diene"),
        ("rawals_diene", "Rawal Diene", "CN(C)C=CC(=C)O[Si](C)(C)C(C)(C)C", "slate_blue", "diene"),
    ]
    for sl, ttl, smi, pal, rtag in named_reagents:
        if reg.count - start_count >= target:
            return
        reg.add(
            f"reag_{sl}",
            ttl,
            smi,
            palette=pal,
            tags=["reagent", rtag, sl],
            ontology=["CHEBI:chemical_reagent", f"FIGSMITH:{rtag}"],
            collection=col,
        )

    # Top up Section 2 to exact target with additional R groups on fg_families
    for fg_sl, fg_ttl, fg_smi, pal, fg_tag in fg_families:
        for r_sl, r_name, r_smi in R_GROUPS[18:]:
            if reg.count - start_count >= target:
                return
            reg.add(
                f"fg_{fg_sl}_{r_sl}",
                fg_ttl.format(R=r_name),
                fg_smi.format(R=r_smi),
                palette=pal,
                tags=["functional-group", fg_tag, r_sl],
                ontology=["CHEBI:organic_functional_group", f"FIGSMITH:{fg_tag}"],
                collection=col,
            )


# ===========================================================================
# SECTION 3: Click Chemistry, Bioorthogonal Handles & Covalent Warheads (900)
# ===========================================================================

def build_section_3_click_and_warheads(reg: MoleculeRegistry, target: int = 900) -> None:
    start_count = reg.count
    col = "Click Chemistry, Bioorthogonal & Covalent Warheads"

    # Linker / payload fragments (ring digits 1..2)
    LINKERS: List[Tuple[str, str, str]] = [
        ("c2_oh", "2-Hydroxyethyl", "CCO"),
        ("c3_oh", "3-Hydroxypropyl", "CCCO"),
        ("c4_oh", "4-Hydroxybutyl", "CCCCO"),
        ("c2_nh2", "2-Aminoethyl", "CCN"),
        ("c3_nh2", "3-Aminopropyl", "CCCN"),
        ("c4_nh2", "4-Aminobutyl", "CCCCN"),
        ("c2_cooh", "2-Carboxyethyl", "CCC(=O)O"),
        ("c3_cooh", "3-Carboxypropyl", "CCCC(=O)O"),
        ("c5_cooh", "5-Carboxypentyl", "CCCCCC(=O)O"),
        ("c2_nhs", "NHS-Propionyl", "CCC(=O)ON8C(=O)CCC8=O"),
        ("peg1_oh", "PEG1-Hydroxyl", "CCOCCO"),
        ("peg2_oh", "PEG2-Hydroxyl", "CCOCCOCCO"),
        ("peg3_oh", "PEG3-Hydroxyl", "CCOCCOCCOCCO"),
        ("peg1_nh2", "PEG1-Amine", "CCOCCN"),
        ("peg2_nh2", "PEG2-Amine", "CCOCCOCCN"),
        ("peg3_nh2", "PEG3-Amine", "CCOCCOCCOCCN"),
        ("peg1_cooh", "PEG1-Acid", "CCOCC(=O)O"),
        ("peg2_cooh", "PEG2-Acid", "CCOCCOCC(=O)O"),
        ("peg3_cooh", "PEG3-Acid", "CCOCCOCCOCC(=O)O"),
        ("bn", "Benzyl", "Cc8ccccc8"),
        ("p_me_bn", "4-Methylbenzyl", "Cc8ccc(C)cc8"),
        ("p_f_bn", "4-Fluorobenzyl", "Cc8ccc(F)cc8"),
        ("p_ome_bn", "4-Methoxybenzyl", "Cc8ccc(OC)cc8"),
        ("p_cooh_bn", "4-Carboxybenzyl", "Cc8ccc(C(=O)O)cc8"),
        ("p_nh2_bn", "4-Aminobenzyl", "Cc8ccc(N)cc8"),
        ("ph", "Phenyl", "c8ccccc8"),
        ("pyr4_ch2", "4-Pyridylmethyl", "Cc8ccncc8"),
        ("c4_br", "4-Bromobutyl", "CCCCBr"),
    ]

    # 3A. Bioorthogonal Handles × Linkers (~300 icons)
    bioorth_handles: List[Tuple[str, str, str, str, str]] = [
        ("azide", "Azido-{L}", "[N-]=[N+]=N{L}", "dusty_plum", "azide-click"),
        ("propargyl_amide", "Propargylamide-{L}", "C#CCNC(=O){L}", "slate_blue", "alkyne-click"),
        ("propargyl_ether", "Propargyl-{L}-Ether", "C#CCO{L}", "terracotta", "alkyne-click"),
        ("bcn_carbamate", "BCN-Carbamate-{L}", "C1C2CCC#CCC21COC(=O)N{L}", "sage_teal", "spaac-bcn"),
        ("dibo_ether", "DIBO-Ether-{L}", "c1ccc2c(c1)CC(O{L})c1ccccc1C#C2", "sage_teal", "spaac-dibo"),
        ("dbco_amide", "DBCO-Amide-{L}", "O=C(N{L})CCN1Cc2ccccc2C#Cc2ccccc21", "sage_teal", "spaac-dbco"),
        ("tco_carbamate", "TCO-Carbamate-{L}", "C1CC/C=C/CC(OC(=O)N{L})C1", "terracotta", "iedda-tco"),
        ("norbornene_amide", "Norbornene-Amide-{L}", "O=C(N{L})C1CC2C=CC1C2", "lab_graphite", "iedda-norbornene"),
        ("cyclopropene_amide", "Methylcyclopropene-Amide-{L}", "CC1=CC1C(=O)N{L}", "sage_teal", "iedda-cyclopropene"),
        ("tetrazine_h", "1,2,4,5-Tetrazine-{L}", "c1nnc({L})nn1", "dusty_plum", "iedda-tetrazine"),
        ("tetrazine_me", "6-Methyl-1,2,4,5-Tetrazine-{L}", "Cc1nnc({L})nn1", "dusty_plum", "iedda-tetrazine"),
        ("tetrazine_ph", "6-Phenyl-1,2,4,5-Tetrazine-{L}", "c1ccc(c2nnc({L})nn2)cc1", "dusty_plum", "iedda-tetrazine"),
        ("tetrazine_pyr", "6-(2-Pyridyl)-1,2,4,5-Tetrazine-{L}", "c1ccnc(c2nnc({L})nn2)c1", "dusty_plum", "iedda-tetrazine"),
    ]
    for h_sl, h_ttl, h_smi, pal, h_tag in bioorth_handles:
        for l_sl, l_name, l_smi in LINKERS[:24]:
            if reg.count - start_count >= 310:
                break
            reg.add(
                f"click_{h_sl}_{l_sl}",
                h_ttl.format(L=l_name),
                h_smi.format(L=l_smi),
                palette=pal,
                tags=["click-chemistry", "bioorthogonal", h_tag, l_sl],
                ontology=["CHEBI:bioorthogonal_reagent", f"FIGSMITH:{h_tag}"],
                collection=col,
            )

    # 3B. 1,2,3-Triazole Click Adducts (1,4- and 1,5-disubstituted) (~180 icons)
    tr_r1 = [
        ("me", "Methyl", "C"),
        ("bu", "Butyl", "CCCC"),
        ("bn", "Benzyl", "Cc8ccccc8"),
        ("ph", "Phenyl", "c8ccccc8"),
        ("p_fph", "4-Fluorophenyl", "c8ccc(F)cc8"),
        ("p_omeph", "4-Methoxyphenyl", "c8ccc(OC)cc8"),
        ("peg1", "2-(2-Hydroxyethoxy)ethyl", "CCOCCO"),
        ("c2oh", "2-Hydroxyethyl", "CCO"),
        ("c3cooh", "3-Carboxypropyl", "CCCC(=O)O"),
        ("chex", "Cyclohexyl", "C8CCCCC8"),
    ]
    tr_r2 = [
        ("ph", "Phenyl", "c9ccccc9"),
        ("p_tol", "4-Tolyl", "c9ccc(C)cc9"),
        ("p_clph", "4-Chlorophenyl", "c9ccc(Cl)cc9"),
        ("p_cnph", "4-Cyanophenyl", "c9ccc(C#N)cc9"),
        ("pyr3", "3-Pyridyl", "c9ccncc9"),
        ("ch2oh", "Hydroxymethyl", "CO"),
        ("coome", "Methoxycarbonyl", "C(=O)OC"),
        ("conh2", "Carbamoyl", "C(=O)N"),
        ("cpr", "Cyclopropyl", "C9CC9"),
        ("tbu", "tert-Butyl", "C(C)(C)C"),
        ("ch2nh2", "Aminomethyl", "CN"),
        ("thien2", "2-Thienyl", "c9ccsc9"),
    ]
    for r1_sl, r1_name, r1_smi in tr_r1:
        for r2_sl, r2_name, r2_smi in tr_r2:
            if reg.count - start_count >= 490:
                break
            reg.add(
                f"click_triazole14_{r1_sl}_{r2_sl}",
                f"1-{r1_name}-4-{r2_name}-1H-1,2,3-Triazole",
                f"c1({r2_smi})cn({r1_smi})nn1",
                palette="slate_blue",
                tags=["click-chemistry", "cuaac", "1_2_3_triazole", r1_sl, r2_sl],
                ontology=["CHEBI:1_2_3_triazole", "FIGSMITH:click_adduct"],
                collection=col,
            )
            if reg.count - start_count < 490:
                reg.add(
                    f"click_triazole15_{r1_sl}_{r2_sl}",
                    f"1-{r1_name}-5-{r2_name}-1H-1,2,3-Triazole",
                    f"c1c({r2_smi})n({r1_smi})nn1",
                    palette="sage_teal",
                    tags=["click-chemistry", "ruaac", "1_2_3_triazole", r1_sl, r2_sl],
                    ontology=["CHEBI:1_2_3_triazole", "FIGSMITH:click_adduct"],
                    collection=col,
                )

    # 3C. Covalent Warheads across drug-like scaffolds (~410 icons)
    warhead_scaffolds: List[Tuple[str, str, str]] = [
        ("ph", "Phenyl", "c8ccccc8"),
        ("p_me_ph", "4-Tolyl", "c8ccc(C)cc8"),
        ("p_f_ph", "4-Fluorophenyl", "c8ccc(F)cc8"),
        ("p_cl_ph", "4-Chlorophenyl", "c8ccc(Cl)cc8"),
        ("p_ome_ph", "4-Methoxyphenyl", "c8ccc(OC)cc8"),
        ("p_cf3_ph", "4-Trifluoromethylphenyl", "c8ccc(C(F)(F)F)cc8"),
        ("m_cn_ph", "3-Cyanophenyl", "c8cccc(C#N)c8"),
        ("bn", "Benzyl", "Cc8ccccc8"),
        ("phenethyl", "Phenethyl", "CCc8ccccc8"),
        ("pyr3", "3-Pyridyl", "c8ccncc8"),
        ("pyr4", "4-Pyridyl", "c8ccncc8"),  # wait: pyr3 is c8ccncc8, let's fix pyr3/pyr4!
        ("indol5", "5-Indolyl", "c8ccc9[nH]ccc9c8"),
        ("quin6", "6-Quinolinyl", "c8ccc9ncccc9c8"),
        ("chex", "Cyclohexyl", "C8CCCCC8"),
        ("cpe", "Cyclopentyl", "C8CCCC8"),
        ("bu", "Butyl", "CCCC"),
        ("ipr", "Isopropyl", "C(C)C"),
        ("c2_morph", "2-Morpholinoethyl", "CCN8CCOCC8"),
        ("c2_pip", "2-Piperidinoethyl", "CCN8CCCCC8"),
        ("peg2_me", "2-(2-Methoxyethoxy)ethyl", "CCOCCOC"),
        ("thien2_ch2", "2-Thienylmethyl", "Cc8ccsc8"),
        ("fur2_ch2", "2-Furylmethyl", "Cc8ccoc8"),
        ("naph1", "1-Naphthyl", "c8cccc9ccccc89"),
        ("biphenyl4", "4-Biphenylyl", "c8ccc(c9ccccc9)cc8"),
    ]
    # Fix pyr3 vs pyr4 SMILES cleanly
    warhead_scaffolds = [
        (sl, nm, "c8cccnc8" if sl == "pyr3" else ("c8ccncc8" if sl == "pyr4" else smi))
        for sl, nm, smi in warhead_scaffolds
    ]

    warheads: List[Tuple[str, str, str, str, str]] = [
        ("acrylamide", "N-{S} Acrylamide", "C=CC(=O)N{S}", "terracotta", "acrylamide-warhead"),
        ("methacrylamide", "N-{S} Methacrylamide", "C=C(C)C(=O)N{S}", "terracotta", "acrylamide-warhead"),
        ("crotonamide", "(E)-N-{S} Crotonamide", "C/C=C/C(=O)N{S}", "terracotta", "acrylamide-warhead"),
        ("cyanoacrylamide", "2-Cyano-N-{S} Acrylamide", "C=C(C#N)C(=O)N{S}", "terracotta", "cyanoacrylamide-warhead"),
        ("propiolamide", "N-{S} Propiolamide", "C#CC(=O)N{S}", "terracotta", "propiolamide-warhead"),
        ("butynamide", "N-{S} But-2-ynamide", "CC#CC(=O)N{S}", "terracotta", "propiolamide-warhead"),
        ("chloroacetamide", "2-Chloro-N-{S} Acetamide", "ClCC(=O)N{S}", "sage_teal", "haloacetamide-warhead"),
        ("bromoacetamide", "2-Bromo-N-{S} Acetamide", "BrCC(=O)N{S}", "terracotta", "haloacetamide-warhead"),
        ("iodoacetamide", "2-Iodo-N-{S} Acetamide", "ICC(=O)N{S}", "dusty_plum", "haloacetamide-warhead"),
        ("maleimide", "N-{S} Maleimide", "O=C1C=CC(=O)N1{S}", "slate_blue", "maleimide-warhead"),
        ("vinyl_sulfone", "{S} Vinyl Sulfone", "C=CS(=O)(=O){S}", "muted_ochre", "vinyl-sulfone-warhead"),
        ("vinyl_sulfonamide", "N-{S} Ethenesulfonamide", "C=CS(=O)(=O)N{S}", "muted_ochre", "vinyl-sulfone-warhead"),
        ("sulfonyl_fluoride", "{S} Sulfonyl Fluoride (SuFEx)", "FS(=O)(=O){S}", "sage_teal", "sufex-warhead"),
        ("fluorosulfate", "{S} Fluorosulfate (SuFEx)", "FS(=O)(=O)O{S}", "sage_teal", "sufex-warhead"),
        ("alpha_ketoamide", "N-{S} 2-Oxopropanamide (Alpha-Ketoamide)", "CC(=O)C(=O)N{S}", "terracotta", "alpha-ketoamide-warhead"),
        ("cyanamide", "N-{S} Cyanamide", "N#CN{S}", "slate_blue", "cyanamide-warhead"),
        ("glycidyl_amide", "N-{S} Oxirane-2-carboxamide (Epoxide Warhead)", "O=C(N{S})C1CO1", "terracotta", "epoxide-warhead"),
        ("boronic_acid_amide", "N-{S} 4-Boronobenzamide", "OB(O)c1ccc(C(=O)N{S})cc1", "terracotta", "boronic-warhead"),
        ("salicylaldehyde_amide", "N-{S} 3-Formyl-4-hydroxybenzamide", "O=Cc1cc(C(=O)N{S})ccc1O", "terracotta", "aldehyde-warhead"),
        ("acryloyl_piperazine", "1-Acryloyl-4-{S} Piperazine", "C=CC(=O)N1CCN({S})CC1", "slate_blue", "acrylamide-warhead"),
    ]
    for w_sl, w_ttl, w_smi, pal, w_tag in warheads:
        for sc_sl, sc_name, sc_smi in warhead_scaffolds:
            if reg.count - start_count >= target:
                return
            reg.add(
                f"warhead_{w_sl}_{sc_sl}",
                w_ttl.format(S=sc_name),
                w_smi.format(S=sc_smi),
                palette=pal,
                tags=["covalent-warhead", w_tag, sc_sl],
                ontology=["CHEBI:covalent_inhibitor_warhead", f"FIGSMITH:{w_tag}"],
                collection=col,
            )


# ===========================================================================
# SECTION 4: Organocatalysts, Ligands, Solvents, Buffers & Coupling (900)
# ===========================================================================

def build_section_4_catalysts_ligands_solvents(reg: MoleculeRegistry, target: int = 900) -> None:
    start_count = reg.count
    col = "Organocatalysts, Ligands, Solvents & Buffers"

    # 4A. Standard Lab Solvents (~75 icons)
    solvents: List[Tuple[str, str, str, str, str]] = [
        ("water", "Water", "O", "slate_blue", "protic-solvent"),
        ("methanol", "Methanol", "CO", "terracotta", "protic-solvent"),
        ("ethanol", "Ethanol", "CCO", "terracotta", "protic-solvent"),
        ("1_propanol", "1-Propanol", "CCCO", "terracotta", "protic-solvent"),
        ("isopropanol", "Isopropanol (2-Propanol)", "CC(C)O", "terracotta", "protic-solvent"),
        ("1_butanol", "1-Butanol", "CCCCO", "terracotta", "protic-solvent"),
        ("isobutanol", "Isobutanol", "CC(C)CO", "terracotta", "protic-solvent"),
        ("sec_butanol", "sec-Butanol", "CCC(C)O", "terracotta", "protic-solvent"),
        ("tert_butanol", "tert-Butanol", "CC(C)(C)O", "terracotta", "protic-solvent"),
        ("tfe", "2,2,2-Trifluoroethanol (TFE)", "OCC(F)(F)F", "sage_teal", "fluorinated-solvent"),
        ("hfip", "Hexafluoroisopropanol (HFIP)", "OC(C(F)(F)F)C(F)(F)F", "sage_teal", "fluorinated-solvent"),
        ("ethylene_glycol", "Ethylene Glycol", "OCCO", "terracotta", "protic-solvent"),
        ("propylene_glycol", "Propylene Glycol", "CC(O)CO", "terracotta", "protic-solvent"),
        ("glycerol", "Glycerol", "OCC(O)CO", "terracotta", "protic-solvent"),
        ("formic_acid", "Formic Acid", "O=CO", "terracotta", "acid-solvent"),
        ("acetic_acid", "Acetic Acid", "CC(=O)O", "terracotta", "acid-solvent"),
        ("trifluoroacetic_acid", "Trifluoroacetic Acid (TFA)", "O=C(O)C(F)(F)F", "sage_teal", "acid-solvent"),
        ("acetone", "Acetone", "CC(=O)C", "terracotta", "ketone-solvent"),
        ("mek", "Methyl Ethyl Ketone (2-Butanone)", "CCC(=O)C", "terracotta", "ketone-solvent"),
        ("mibk", "Methyl Isobutyl Ketone (MIBK)", "CC(C)CC(=O)C", "terracotta", "ketone-solvent"),
        ("methyl_acetate", "Methyl Acetate", "CC(=O)OC", "terracotta", "ester-solvent"),
        ("ethyl_acetate", "Ethyl Acetate", "CC(=O)OCC", "terracotta", "ester-solvent"),
        ("isopropyl_acetate", "Isopropyl Acetate", "CC(=O)OC(C)C", "terracotta", "ester-solvent"),
        ("butyl_acetate", "Butyl Acetate", "CC(=O)OCCCC", "terracotta", "ester-solvent"),
        ("dimethyl_carbonate", "Dimethyl Carbonate", "COC(=O)OC", "terracotta", "carbonate-solvent"),
        ("propylene_carbonate", "Propylene Carbonate", "CC1COC(=O)O1", "terracotta", "carbonate-solvent"),
        ("diethyl_ether", "Diethyl Ether", "CCOCC", "terracotta", "ether-solvent"),
        ("diisopropyl_ether", "Diisopropyl Ether", "CC(C)OC(C)C", "terracotta", "ether-solvent"),
        ("mtbe", "Methyl tert-Butyl Ether (MTBE)", "COC(C)(C)C", "terracotta", "ether-solvent"),
        ("cpme", "Cyclopentyl Methyl Ether (CPME)", "COC1CCCC1", "terracotta", "ether-solvent"),
        ("2_methf", "2-Methyltetrahydrofuran (2-MeTHF)", "CC1CCCO1", "terracotta", "ether-solvent"),
        ("dme", "1,2-Dimethoxyethane (DME)", "COCCOC", "terracotta", "ether-solvent"),
        ("diglyme", "Diglyme", "COCCOCCOC", "terracotta", "ether-solvent"),
        ("triglyme", "Triglyme", "COCCOCCOCCOC", "terracotta", "ether-solvent"),
        ("dcm", "Dichloromethane (DCM)", "ClCCl", "sage_teal", "chlorinated-solvent"),
        ("chloroform", "Chloroform", "ClC(Cl)Cl", "sage_teal", "chlorinated-solvent"),
        ("carbon_tetrachloride", "Carbon Tetrachloride", "ClC(Cl)(Cl)Cl", "sage_teal", "chlorinated-solvent"),
        ("1_2_dce", "1,2-Dichloroethane (DCE)", "ClCCCl", "sage_teal", "chlorinated-solvent"),
        ("pentane", "n-Pentane", "CCCCC", "lab_graphite", "hydrocarbon-solvent"),
        ("hexane", "n-Hexane", "CCCCCC", "lab_graphite", "hydrocarbon-solvent"),
        ("heptane", "n-Heptane", "CCCCCCC", "lab_graphite", "hydrocarbon-solvent"),
        ("octane", "n-Octane", "CCCCCCCC", "lab_graphite", "hydrocarbon-solvent"),
        ("isooctane", "Isooctane (2,2,4-Trimethylpentane)", "CC(C)CC(C)(C)C", "lab_graphite", "hydrocarbon-solvent"),
        ("methylcyclohexane", "Methylcyclohexane", "CC1CCCCC1", "lab_graphite", "hydrocarbon-solvent"),
        ("toluene", "Toluene", "Cc1ccccc1", "lab_graphite", "aromatic-solvent"),
        ("o_xylene", "o-Xylene", "Cc1ccccc1C", "lab_graphite", "aromatic-solvent"),
        ("m_xylene", "m-Xylene", "Cc1cccc(C)c1", "lab_graphite", "aromatic-solvent"),
        ("p_xylene", "p-Xylene", "Cc1ccc(C)cc1", "lab_graphite", "aromatic-solvent"),
        ("mesitylene", "Mesitylene", "Cc1cc(C)cc(C)c1", "lab_graphite", "aromatic-solvent"),
        ("chlorobenzene", "Chlorobenzene", "Clc1ccccc1", "sage_teal", "aromatic-solvent"),
        ("1_2_dichlorobenzene", "1,2-Dichlorobenzene", "Clc1ccccc1Cl", "sage_teal", "aromatic-solvent"),
        ("trifluorotoluene", "Alpha,Alpha,Alpha-Trifluorotoluene", "FC(F)(F)c1ccccc1", "sage_teal", "aromatic-solvent"),
        ("anisole", "Anisole", "COc1ccccc1", "terracotta", "aromatic-solvent"),
        ("nitrobenzene", "Nitrobenzene", "O=[N+]([O-])c1ccccc1", "terracotta", "aromatic-solvent"),
        ("dmf", "N,N-Dimethylformamide (DMF)", "CN(C)C=O", "slate_blue", "polar-aprotic-solvent"),
        ("dmac", "N,N-Dimethylacetamide (DMAc)", "CC(=O)N(C)C", "slate_blue", "polar-aprotic-solvent"),
        ("nmp", "N-Methyl-2-pyrrolidone (NMP)", "CN1CCCC1=O", "slate_blue", "polar-aprotic-solvent"),
        ("dmso", "Dimethyl Sulfoxide (DMSO)", "CS(=O)C", "muted_ochre", "polar-aprotic-solvent"),
        ("acetonitrile", "Acetonitrile (MeCN)", "CC#N", "slate_blue", "polar-aprotic-solvent"),
        ("propionitrile", "Propionitrile", "CCC#N", "slate_blue", "polar-aprotic-solvent"),
        ("benzonitrile", "Benzonitrile", "N#Cc1ccccc1", "slate_blue", "polar-aprotic-solvent"),
        ("nitromethane", "Nitromethane", "C[N+](=O)[O-]", "terracotta", "polar-aprotic-solvent"),
        ("dmpu", "DMPU (1,3-Dimethyl-3,4,5,6-tetrahydro-2-pyrimidinone)", "CN1CCCN(C)C1=O", "slate_blue", "polar-aprotic-solvent"),
        ("dmi", "1,3-Dimethyl-2-imidazolidinone (DMI)", "CN1CCN(C)C1=O", "slate_blue", "polar-aprotic-solvent"),
        ("hmpa", "Hexamethylphosphoramide (HMPA)", "CN(C)P(=O)(N(C)C)N(C)C", "dusty_plum", "polar-aprotic-solvent"),
        ("triethylamine", "Triethylamine (TEA)", "CCN(CC)CC", "slate_blue", "organic-base"),
        ("dipea", "N,N-Diisopropylethylamine (DIPEA)", "CCN(C(C)C)C(C)C", "slate_blue", "organic-base"),
        ("tmeda", "TMEDA (Tetramethylethylenediamine)", "CN(C)CCN(C)C", "slate_blue", "organic-base"),
        ("2_6_lutidine", "2,6-Lutidine", "Cc1cccc(C)n1", "slate_blue", "organic-base"),
        ("2_4_6_collidine", "2,4,6-Collidine", "Cc1cc(C)nc(C)c1", "slate_blue", "organic-base"),
        ("carbon_disulfide", "Carbon Disulfide", "S=C=S", "muted_ochre", "solvent"),
    ]
    for sl, ttl, smi, pal, stag in solvents:
        reg.add(
            f"solv_{sl}",
            ttl,
            smi,
            palette=pal,
            tags=["solvent", stag, sl],
            ontology=["CHEBI:solvent", f"FIGSMITH:{stag}"],
            collection=col,
        )

    # 4B. Biological & Good's Buffers (~30 icons)
    buffers: List[Tuple[str, str, str, str]] = [
        ("tris", "Tris (Tris(hydroxymethyl)aminomethane)", "NC(CO)(CO)CO", "slate_blue"),
        ("hepes", "HEPES Buffer", "OCCN1CCN(CCS(=O)(=O)O)CC1", "muted_ochre"),
        ("mes", "MES Buffer", "O=S(=O)(O)CCN1CCOCC1", "muted_ochre"),
        ("mops", "MOPS Buffer", "O=S(=O)(O)CCCN1CCOCC1", "muted_ochre"),
        ("pipes", "PIPES Buffer", "O=S(=O)(O)CCN1CCN(CCS(=O)(=O)O)CC1", "muted_ochre"),
        ("bis_tris", "Bis-Tris Buffer", "OCCN(CCO)C(CO)(CO)CO", "slate_blue"),
        ("bis_tris_propane", "Bis-Tris Propane Buffer", "OCC(CO)(CO)NCCCN(C(CO)(CO)CO)", "slate_blue"),
        ("tricine", "Tricine Buffer", "O=C(O)CNC(CO)(CO)CO", "slate_blue"),
        ("bicine", "Bicine Buffer", "O=C(O)CN(CCO)CCO", "slate_blue"),
        ("taps", "TAPS Buffer", "O=S(=O)(O)CCCNC(CO)(CO)CO", "muted_ochre"),
        ("caps", "CAPS Buffer", "O=S(=O)(O)CCCNC1CCCCC1", "muted_ochre"),
        ("capso", "CAPSO Buffer", "O=S(=O)(O)CC(O)CNC1CCCCC1", "muted_ochre"),
        ("ches", "CHES Buffer", "O=S(=O)(O)CCNC1CCCCC1", "muted_ochre"),
        ("tes", "TES Buffer", "O=S(=O)(O)CCNC(CO)(CO)CO", "muted_ochre"),
        ("bes", "BES Buffer", "O=S(=O)(O)CCN(CCO)CCO", "muted_ochre"),
        ("aces", "ACES Buffer", "NC(=O)CNCCS(=O)(=O)O", "muted_ochre"),
        ("ada", "ADA Buffer", "NC(=O)CN(CC(=O)O)CC(=O)O", "slate_blue"),
        ("hepps", "HEPPS (EPPS) Buffer", "OCCN1CCN(CCCS(=O)(=O)O)CC1", "muted_ochre"),
        ("mopso", "MOPSO Buffer", "O=S(=O)(O)CC(O)CN1CCOCC1", "muted_ochre"),
        ("popso", "POPSO Buffer", "O=S(=O)(O)CC(O)CN1CCN(CC(O)CS(=O)(=O)O)CC1", "muted_ochre"),
        ("hepso", "HEPPSO Buffer", "OCCN1CCN(CC(O)CS(=O)(=O)O)CC1", "muted_ochre"),
        ("tapso", "TAPSO Buffer", "O=S(=O)(O)CC(O)CNC(CO)(CO)CO", "muted_ochre"),
        ("citric_acid", "Citric Acid (Citrate Buffer)", "O=C(O)CC(O)(C(=O)O)CC(=O)O", "terracotta"),
        ("glycine_buffer", "Glycine Buffer", "NCC(=O)O", "slate_blue"),
        ("ethanolamine", "Ethanolamine", "NCCO", "slate_blue"),
        ("diethanolamine", "Diethanolamine", "OCCNCCO", "slate_blue"),
        ("triethanolamine", "Triethanolamine", "OCCN(CCO)CCO", "slate_blue"),
        ("phosphoric_acid", "Phosphoric Acid (Phosphate Buffer)", "O=P(O)(O)O", "dusty_plum"),
        ("boric_acid", "Boric Acid (Borate Buffer)", "OB(O)O", "terracotta"),
        ("carbonic_acid", "Carbonic Acid (Bicarbonate Buffer)", "O=C(O)O", "terracotta"),
    ]
    for sl, ttl, smi, pal in buffers:
        reg.add(
            f"buf_{sl}",
            ttl,
            smi,
            palette=pal,
            tags=["buffer", "goods-buffer", sl],
            ontology=["CHEBI:buffer", "FIGSMITH:lab_buffer"],
            collection=col,
        )

    # 4C. Peptide & Amide Coupling Reagents (~30 icons)
    coupling_reagents: List[Tuple[str, str, str, str]] = [
        ("edc", "EDC (1-Ethyl-3-(3-dimethylaminopropyl)carbodiimide)", "CCN=C=NCCCN(C)C", "slate_blue"),
        ("dcc", "DCC (N,N'-Dicyclohexylcarbodiimide)", "C1CCC(N=C=NC2CCCCC2)CC1", "slate_blue"),
        ("dic", "DIC (N,N'-Diisopropylcarbodiimide)", "CC(C)N=C=NC(C)C", "slate_blue"),
        ("hobt", "HOBt (1-Hydroxybenzotriazole)", "On1nnc2ccccc21", "slate_blue"),
        ("hoat", "HOAt (1-Hydroxy-7-azabenzotriazole)", "On1nnc2cccnc21", "slate_blue"),
        ("oxyma", "Oxyma (Ethyl 2-Cyano-2-(hydroxyimino)acetate)", "CCOC(=O)C(=NO)C#N", "slate_blue"),
        ("nhs", "N-Hydroxysuccinimide (NHS)", "O=C1CCC(=O)N1O", "slate_blue"),
        ("sulfo_nhs", "Sulfo-NHS", "O=C1CC(S(=O)(=O)O)C(=O)N1O", "muted_ochre"),
        ("cdi", "CDI (1,1'-Carbonyldiimidazole)", "O=C(n1ccnc1)n1ccnc1", "slate_blue"),
        ("tcdi", "1,1'-Thiocarbonyldiimidazole (TCDI)", "S=C(n1ccnc1)n1ccnc1", "muted_ochre"),
        ("hatu_cation", "HATU Uronium Core", "CN(C)C(=[N+](C)C)On1nnc2cccnc21", "dusty_plum"),
        ("hbtu_cation", "HBTU Uronium Core", "CN(C)C(=[N+](C)C)On1nnc2ccccc21", "dusty_plum"),
        ("pybop_cation", "PyBOP Phosphonium Core", "O(n1nnc2ccccc21)[P+](N2CCCC2)(N2CCCC2)N2CCCC2", "dusty_plum"),
        ("bop_cation", "BOP Phosphonium Core", "CN(C)[P+](N(C)C)(N(C)C)On1nnc2ccccc21", "dusty_plum"),
        ("comu_cation", "COMU Uronium Core", "CCOC(=O)C(C#N)=NOC(=[N+](C)C)N1CCOCC1", "dusty_plum"),
        ("t3p", "T3P (Propylphosphonic Anhydride)", "CCCP1(=O)OP(=O)(CCC)OP(=O)(CCC)O1", "dusty_plum"),
        ("mukaiyama_reagent", "2-Chloro-1-methylpyridinium Core (Mukaiyama)", "C[n+]1ccccc1Cl", "sage_teal"),
        ("dmtmm_core", "DMTMM Triazinium Core", "COc1nc(OC)nc([N+]2(C)CCOCC2)n1", "slate_blue"),
        ("eedq", "EEDQ (N-Ethoxycarbonyl-2-ethoxy-1,2-dihydroquinoline)", "CCOC(=O)N1C(OCC)C=Cc2ccccc21", "slate_blue"),
        ("pentafluorophenol", "Pentafluorophenol (PfpOH)", "Oc1c(F)c(F)c(F)c(F)c1F", "sage_teal"),
        ("4_nitrophenol", "4-Nitrophenol", "Oc1ccc([N+](=O)[O-])cc1", "terracotta"),
        ("2_4_6_trichlorophenol", "2,4,6-Trichlorophenol", "Oc1c(Cl)cc(Cl)cc1Cl", "sage_teal"),
        ("isobutyl_chloroformate", "Isobutyl Chloroformate", "CC(C)COC(=O)Cl", "sage_teal"),
        ("pivaloyl_chloride", "Pivaloyl Chloride", "CC(C)(C)C(=O)Cl", "sage_teal"),
        ("dppa", "Diphenylphosphoryl Azide (DPPA)", "[N-]=[N+]=NP(=O)(Oc1ccccc1)Oc1ccccc1", "dusty_plum"),
    ]
    for sl, ttl, smi, pal in coupling_reagents:
        reg.add(
            f"coup_{sl}",
            ttl,
            smi,
            palette=pal,
            tags=["coupling-reagent", "peptide-synthesis", sl],
            ontology=["CHEBI:coupling_reagent", "FIGSMITH:peptide_coupling"],
            collection=col,
        )

    # 4D. Organocatalysts & Chiral Auxiliaries (~260 icons)
    organocats: List[Tuple[str, str, str, str, str]] = [
        ("l_proline", "L-Proline Organocatalyst", "O=C(O)[C@@H]1CCCN1", "slate_blue", "aminocatalyst"),
        ("d_proline", "D-Proline Organocatalyst", "O=C(O)[C@H]1CCCN1", "slate_blue", "aminocatalyst"),
        ("prolinol", "L-Prolinol", "OC[C@@H]1CCCN1", "slate_blue", "aminocatalyst"),
        ("diphenylprolinol", "Alpha,Alpha-Diphenyl-L-prolinol", "OC(c1ccccc1)(c1ccccc1)[C@@H]1CCCN1", "slate_blue", "aminocatalyst"),
        ("jorgensen_hayashi_tms", "Diphenylprolinol TMS Ether (Jorgensen-Hayashi)", "C[Si](C)(C)OC(c1ccccc1)(c1ccccc1)[C@@H]1CCCN1", "slate_blue", "aminocatalyst"),
        ("jorgensen_hayashi_cf3", "Bis(3,5-CF3-phenyl)prolinol TMS Ether", "C[Si](C)(C)OC(c1cc(C(F)(F)F)cc(C(F)(F)F)c1)(c1cc(C(F)(F)F)cc(C(F)(F)F)c1)[C@@H]1CCCN1", "sage_teal", "aminocatalyst"),
        ("macmillan_gen1", "MacMillan Imidazolidinone (1st Gen)", "CN1C(=O)[C@@H](Cc2ccccc2)NC1(C)C", "slate_blue", "imidazolidinone"),
        ("macmillan_gen2", "MacMillan Imidazolidinone (2nd Gen)", "CN1C(=O)[C@@H](Cc2ccccc2)N[C@@H]1C(C)(C)C", "slate_blue", "imidazolidinone"),
        ("dmap", "DMAP (4-Dimethylaminopyridine)", "CN(C)c1ccncc1", "slate_blue", "nucleophilic-catalyst"),
        ("ppy", "4-Pyrrolidinopyridine (PPY)", "c1cc(N2CCCC2)ccn1", "slate_blue", "nucleophilic-catalyst"),
        ("dbu", "DBU (1,8-Diazabicyclo[5.4.0]undec-7-ene)", "C1CCC2=NCCCN2CC1", "slate_blue", "amidine-base"),
        ("dbn", "DBN (1,5-Diazabicyclo[4.3.0]non-5-ene)", "C1CC2=NCCCN2C1", "slate_blue", "amidine-base"),
        ("tbd", "TBD (1,5,7-Triazabicyclo[4.4.0]dec-5-ene)", "C1CNC2=NCCCN2C1", "slate_blue", "guanidine-base"),
        ("mtbd", "MTBD (7-Methyl-TBD)", "CN1CCCN2CCCN=C12", "slate_blue", "guanidine-base"),
        ("tempo", "TEMPO (2,2,6,6-Tetramethylpiperidin-1-yl)oxyl", "CC1(C)CCCC(C)(C)N1[O]", "terracotta", "nitroxyl-catalyst"),
        ("4_oh_tempo", "4-Hydroxy-TEMPO", "CC1(C)CC(O)CC(C)(C)N1[O]", "terracotta", "nitroxyl-catalyst"),
        ("4_oxo_tempo", "4-Oxo-TEMPO", "CC1(C)CC(=O)CC(C)(C)N1[O]", "terracotta", "nitroxyl-catalyst"),
        ("4_nhac_tempo", "4-Acetamido-TEMPO", "CC(=O)NC1CC(C)(C)N([O])C(C)(C)C1", "terracotta", "nitroxyl-catalyst"),
        ("abno", "ABNO (9-Azabicyclo[3.3.1]nonane N-Oxyl)", "[O]N1C2CCCC1CCC2", "terracotta", "nitroxyl-catalyst"),
        ("azado", "AZADO (2-Azaadamantane N-Oxyl)", "[O]N1C2CC3CC1CC(C2)C3", "terracotta", "nitroxyl-catalyst"),
        ("schreiner_thiourea", "Schreiner Thiourea Catalyst", "FC(F)(F)c1cc(NC(=S)Nc2cc(C(F)(F)F)cc(C(F)(F)F)c2)cc(C(F)(F)F)c1", "muted_ochre", "h-bond-catalyst"),
        ("takemoto_thiourea", "Takemoto Bifunctional Thiourea Catalyst", "CN(C)[C@@H]1CCCC[C@H]1NC(=S)Nc1cc(C(F)(F)F)cc(C(F)(F)F)c1", "muted_ochre", "h-bond-catalyst"),
        ("squaramide_core", "3,4-Diaminocyclobut-3-ene-1,2-dione (Squaramide)", "O=C1C(=O)C(N)=C1N", "terracotta", "h-bond-catalyst"),
        ("binol", "1,1'-Bi-2-naphthol (BINOL)", "Oc1ccc2ccccc2c1-c1c(O)ccc2ccccc12", "terracotta", "chiral-diol"),
        ("binol_phosphoric_acid", "BINOL Phosphoric Acid (CPA Core)", "O=P1(O)Oc2ccc3ccccc3c2-c2c(O1)ccc1ccccc21", "dusty_plum", "phosphoric-acid-catalyst"),
        ("taddol_core", "TADDOL Core", "CC1(C)O[C@@H](C(O)(c2ccccc2)c2ccccc2)[C@H](C(O)(c2ccccc2)c2ccccc2)O1", "terracotta", "chiral-diol"),
        ("evans_bn", "Evans (S)-4-Benzyloxazolidin-2-one", "O=C1OC[C@H](Cc2ccccc2)N1", "slate_blue", "chiral-auxiliary"),
        ("evans_ipr", "Evans (S)-4-Isopropyloxazolidin-2-one", "O=C1OC[C@H](C(C)C)N1", "slate_blue", "chiral-auxiliary"),
        ("evans_ph", "Evans (R)-4-Phenyloxazolidin-2-one", "O=C1OC[C@@H](c2ccccc2)N1", "slate_blue", "chiral-auxiliary"),
        ("evans_tbu", "Evans (S)-4-tert-Butyloxazolidin-2-one", "O=C1OC[C@H](C(C)(C)C)N1", "slate_blue", "chiral-auxiliary"),
        ("im_nhc_mes", "IMes NHC Precatalyst Core", "Cc1cc(C)c(n2cc[n+](c3c(C)cc(C)cc3C)c2)c(C)c1", "slate_blue", "nhc-catalyst"),
        ("ipr_nhc", "IPr NHC Precatalyst Core", "CC(C)c1cccc(C(C)C)c1n1cc[n+](c2c(C(C)C)cccc2C(C)C)c1", "slate_blue", "nhc-catalyst"),
        ("triazolium_nhc", "Triazolium NHC Precatalyst Core", "c1ccc(n2nc[n+]3c2CCCC3)cc1", "slate_blue", "nhc-catalyst"),
        ("thiazolium_nhc", "3-Benzylthiazolium NHC Precatalyst", "c1ccc(C[n+]2ccsc2)cc1", "muted_ochre", "nhc-catalyst"),
        ("cinchonidine_core", "Cinchona Quinuclidine-Quinoline Core", "C=CC1CN2CCC1CC2C(O)c1ccnc2ccccc12", "slate_blue", "cinchona-catalyst"),
    ]
    for sl, ttl, smi, pal, ctag in organocats:
        reg.add(
            f"cat_{sl}",
            ttl,
            smi,
            palette=pal,
            tags=["organocatalyst", ctag, sl],
            ontology=["CHEBI:catalyst", f"FIGSMITH:{ctag}"],
            collection=col,
        )

    # Combinatorial Organocatalyst Libraries:
    # 1) Thiourea & Squaramide H-bond catalysts (aryl1 x aryl2/amine)
    hbond_arms = [
        ("ph", "Phenyl", "c8ccccc8"),
        ("35cf3", "3,5-Bis(trifluoromethyl)phenyl", "c8cc(C(F)(F)F)cc(C(F)(F)F)c8"),
        ("4cf3", "4-Trifluoromethylphenyl", "c8ccc(C(F)(F)F)cc8"),
        ("4no2", "4-Nitrophenyl", "c8ccc([N+](=O)[O-])cc8"),
        ("4cn", "4-Cyanophenyl", "c8ccc(C#N)cc8"),
        ("4f", "4-Fluorophenyl", "c8ccc(F)cc8"),
        ("4cl", "4-Chlorophenyl", "c8ccc(Cl)cc8"),
        ("4ome", "4-Methoxyphenyl", "c8ccc(OC)cc8"),
        ("chex", "Cyclohexyl", "C8CCCCC8"),
        ("tbu", "tert-Butyl", "C(C)(C)C"),
        ("bn", "Benzyl", "Cc8ccccc8"),
        ("dmea", "2-(Dimethylamino)ethyl", "CCN(C)C"),
        ("ch_dmea", "trans-2-(Dimethylamino)cyclohexyl", "C8CCCC(N(C)C)C8"),
    ]
    for i, (a1_sl, a1_nm, a1_smi) in enumerate(hbond_arms[:8]):
        for j, (a2_sl, a2_nm, a2_smi) in enumerate(hbond_arms):
            if j < i:
                continue
            a2_clean = a2_smi.replace("8", "9")
            reg.add(
                f"cat_thiourea_{a1_sl}_{a2_sl}",
                f"N-{a1_nm}-N'-{a2_nm} Thiourea Catalyst",
                f"S=C(N{a1_smi})N{a2_clean}",
                palette="muted_ochre",
                tags=["organocatalyst", "thiourea", a1_sl, a2_sl],
                ontology=["CHEBI:thiourea", "FIGSMITH:h_bond_catalyst"],
                collection=col,
            )
            reg.add(
                f"cat_squaramide_{a1_sl}_{a2_sl}",
                f"N-{a1_nm}-N'-{a2_nm} Squaramide Catalyst",
                f"O=C1C(=O)C(N{a1_smi})=C1N{a2_clean}",
                palette="terracotta",
                tags=["organocatalyst", "squaramide", a1_sl, a2_sl],
                ontology=["CHEBI:squaramide", "FIGSMITH:h_bond_catalyst"],
                collection=col,
            )

    # 2) Evans N-Acyl Oxazolidinones & Proline Amide / MacMillan Derivatives
    evans_cores = [
        ("bn", "4-Benzyl", "O=C1OC[C@H](Cc8ccccc8)N1"),
        ("ipr", "4-Isopropyl", "O=C1OC[C@H](C(C)C)N1"),
        ("ph", "4-Phenyl", "O=C1OC[C@@H](c8ccccc8)N1"),
        ("tbu", "4-tert-Butyl", "O=C1OC[C@H](C(C)(C)C)N1"),
        ("me_ph", "4-Methyl-5-phenyl", "O=C1O[C@@H](c8ccccc8)[C@H](C)N1"),
    ]
    acyl_arms = [
        ("propionyl", "Propionyl", "C(=O)CC"),
        ("acetyl", "Acetyl", "C(=O)C"),
        ("butyryl", "Butyryl", "C(=O)CCC"),
        ("isobutyryl", "Isobutyryl", "C(=O)C(C)C"),
        ("phenylacetyl", "Phenylacetyl", "C(=O)Cc9ccccc9"),
        ("crotonoyl", "Crotonoyl", "C(=O)/C=C/C"),
        ("cinnamoyl", "Cinnamoyl", "C(=O)/C=C/c9ccccc9"),
        ("chloroacetyl", "Chloroacetyl", "C(=O)CCl"),
        ("benzoyl", "Benzoyl", "C(=O)c9ccccc9"),
        ("acryloyl", "Acryloyl", "C(=O)C=C"),
    ]
    for e_sl, e_nm, e_smi in evans_cores:
        for ac_sl, ac_nm, ac_smi in acyl_arms:
            reg.add(
                f"cat_evans_{e_sl}_{ac_sl}",
                f"N-{ac_nm}-{e_nm}oxazolidin-2-one (Evans Auxiliary)",
                f"{e_smi}{ac_smi}",
                palette="slate_blue",
                tags=["chiral-auxiliary", "evans-oxazolidinone", e_sl, ac_sl],
                ontology=["CHEBI:oxazolidinone", "FIGSMITH:chiral_auxiliary"],
                collection=col,
            )

    # 3) Proline-amide organocatalysts
    for a_sl, a_nm, a_smi in hbond_arms:
        reg.add(
            f"cat_prolinamide_{a_sl}",
            f"L-Prolinamide ({a_nm})",
            f"O=C(N{a_smi})[C@@H]1CCCN1",
            palette="slate_blue",
            tags=["organocatalyst", "prolinamide", a_sl],
            ontology=["CHEBI:proline_derivative", "FIGSMITH:aminocatalyst"],
            collection=col,
        )

    # 4E. Ligands: Phosphines, BOX/PyBOX, Bipyridines, Phenanthrolines, Salen, Chelators (~450 icons)
    canonical_ligands: List[Tuple[str, str, str, str, str]] = [
        ("pph3", "Triphenylphosphine (PPh3)", "P(c1ccccc1)(c2ccccc2)c3ccccc3", "dusty_plum", "phosphine-ligand"),
        ("pme3", "Trimethylphosphine (PMe3)", "P(C)(C)C", "dusty_plum", "phosphine-ligand"),
        ("pet3", "Triethylphosphine (PEt3)", "P(CC)(CC)CC", "dusty_plum", "phosphine-ligand"),
        ("pbu3", "Tributylphosphine (PBu3)", "P(CCCC)(CCCC)CCCC", "dusty_plum", "phosphine-ligand"),
        ("pcy3", "Tricyclohexylphosphine (PCy3)", "P(C1CCCCC1)(C2CCCCC2)C3CCCCC3", "dusty_plum", "phosphine-ligand"),
        ("ptbu3", "Tri-tert-butylphosphine (PtBu3)", "P(C(C)(C)C)(C(C)(C)C)C(C)(C)C", "dusty_plum", "phosphine-ligand"),
        ("p_o_tol3", "Tri(o-tolyl)phosphine", "Cc1ccccc1P(c1ccccc1C)c1ccccc1C", "dusty_plum", "phosphine-ligand"),
        ("p_fur3", "Tri(2-furyl)phosphine", "P(c1ccoc1)(c2ccoc2)c3ccoc3", "dusty_plum", "phosphine-ligand"),
        ("p_cf3_ph3", "Tris(4-trifluoromethylphenyl)phosphine", "FC(F)(F)c1ccc(P(c2ccc(C(F)(F)F)cc2)c2ccc(C(F)(F)F)cc2)cc1", "dusty_plum", "phosphine-ligand"),
        ("p_ome_ph3", "Tris(4-methoxyphenyl)phosphine", "COc1ccc(P(c2ccc(OC)cc2)c2ccc(OC)cc2)cc1", "dusty_plum", "phosphine-ligand"),
        ("dppm", "dppm (Bis(diphenylphosphino)methane)", "c1ccc(P(CP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", "dusty_plum", "diphosphine-ligand"),
        ("dppe", "dppe (1,2-Bis(diphenylphosphino)ethane)", "c1ccc(P(CCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", "dusty_plum", "diphosphine-ligand"),
        ("dppp", "dppp (1,3-Bis(diphenylphosphino)propane)", "c1ccc(P(CCCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", "dusty_plum", "diphosphine-ligand"),
        ("dppb", "dppb (1,4-Bis(diphenylphosphino)butane)", "c1ccc(P(CCCCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", "dusty_plum", "diphosphine-ligand"),
        ("xantphos", "Xantphos Core (4,5-Bis(diphenylphosphino)-9,9-dimethylxanthene)", "CC1(C)c2cccc(P(c3ccccc3)c3ccccc3)c2Oc2c(P(c3ccccc3)c3ccccc3)cccc21", "dusty_plum", "diphosphine-ligand"),
        ("johnphos", "2-(Di-tert-butylphosphino)biphenyl", "CC(C)(C)P(C(C)(C)C)c1ccccc1-c1ccccc1", "dusty_plum", "biaryl-phosphine"),
        ("cyjohnphos", "2-(Dicyclohexylphosphino)biphenyl", "C1CCC(P(C2CCCCC2)c2ccccc2-c2ccccc2)CC1", "dusty_plum", "biaryl-phosphine"),
        ("davephos", "2-(Dicyclohexylphosphino)-2'-(dimethylamino)biphenyl", "CN(C)c1ccccc1-c1ccccc1P(C1CCCCC1)C1CCCCC1", "dusty_plum", "biaryl-phosphine"),
        ("sphos", "2-(Dicyclohexylphosphino)-2',6'-dimethoxybiphenyl", "COc1cccc(OC)c1-c1ccccc1P(C1CCCCC1)C1CCCCC1", "dusty_plum", "biaryl-phosphine"),
        ("ruphos", "2-(Dicyclohexylphosphino)-2',6'-diisopropoxybiphenyl", "CC(C)Oc1cccc(OC(C)C)c1-c1ccccc1P(C1CCCCC1)C1CCCCC1", "dusty_plum", "biaryl-phosphine"),
        ("binap", "BINAP (2,2'-Bis(diphenylphosphino)-1,1'-binaphthyl)", "c1ccc(P(c2ccccc2)c2ccc3ccccc3c2-c2c(P(c3ccccc3)c3ccccc3)ccc3ccccc23)cc1", "dusty_plum", "diphosphine-ligand"),
        ("2_2_bpy", "2,2'-Bipyridine (bpy)", "c1ccnc(-c2ccccn2)c1", "slate_blue", "bipyridine-ligand"),
        ("4_4_dtbbpy", "4,4'-Di-tert-butyl-2,2'-bipyridine (dtbbpy)", "CC(C)(C)c1ccnc(-c2cc(C(C)(C)C)ccn2)c1", "slate_blue", "bipyridine-ligand"),
        ("2_2_6_2_tpy", "2,2':6',2''-Terpyridine (tpy)", "c1ccnc(-c2cccc(-c3ccccn3)n2)c1", "slate_blue", "terpyridine-ligand"),
        ("1_10_phen", "1,10-Phenanthroline", "c1cnc2c(c1)ccc1cccnc21", "slate_blue", "phenanthroline-ligand"),
        ("neocuproine", "Neocuproine (2,9-Dimethyl-1,10-phenanthroline)", "Cc1ccc2ccc3ccc(C)nc3c2n1", "slate_blue", "phenanthroline-ligand"),
        ("bathophenanthroline", "4,7-Diphenyl-1,10-phenanthroline", "c1ccc(-c2ccnc3c2ccc2c(-c4ccccc4)ccnc32)cc1", "slate_blue", "phenanthroline-ligand"),
        ("salen_h2", "Salen Ligand (N,N'-Bis(salicylidene)ethylenediamine)", "Oc1ccccc1C=NCCN=Cc1ccccc1O", "sage_teal", "salen-ligand"),
        ("salophen_h2", "Salophen Ligand", "Oc1ccccc1C=Nc1ccccc1N=Cc1ccccc1O", "sage_teal", "salen-ligand"),
        ("jacobsen_salen", "Chiral Cyclohexanediamine Salen Ligand", "CC(C)(C)c1cc(C=N[C@@H]2CCCC[C@H]2N=Cc2cc(C(C)(C)C)cc(C(C)(C)C)c2O)c(O)c(C(C)(C)C)c1", "sage_teal", "salen-ligand"),
        ("box_me2_ipr", "Isopropyl-BOX (Bis-oxazoline) Ligand", "CC(C)[C@H]1COC(=N1)C(C)(C)C1=N[C@@H](C(C)C)CO1", "sage_teal", "box-ligand"),
        ("box_me2_ph", "Phenyl-BOX (Bis-oxazoline) Ligand", "CC(C)(C1=N[C@@H](c2ccccc2)CO1)C1=N[C@@H](c2ccccc2)CO1", "sage_teal", "box-ligand"),
        ("box_me2_tbu", "tert-Butyl-BOX (Bis-oxazoline) Ligand", "CC(C)(C)[C@H]1COC(=N1)C(C)(C)C1=N[C@@H](C(C)(C)C)CO1", "sage_teal", "box-ligand"),
        ("pybox_ipr", "Isopropyl-PyBOX Ligand", "CC(C)[C@H]1COC(=N1)c1cccc(C2=N[C@@H](C(C)C)CO2)n1", "sage_teal", "pybox-ligand"),
        ("pybox_ph", "Phenyl-PyBOX Ligand", "c1ccc([C@H]2COC(=N2)c2cccc(C3=N[C@@H](c4ccccc4)CO3)n2)cc1", "sage_teal", "pybox-ligand"),
        ("edta", "EDTA (Ethylenediaminetetraacetic Acid)", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "slate_blue", "chelator"),
        ("nta", "NTA (Nitrilotriacetic Acid)", "O=C(O)CN(CC(=O)O)CC(=O)O", "slate_blue", "chelator"),
        ("dtpa", "DTPA Chelator", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "slate_blue", "chelator"),
        ("dota", "DOTA Macrocyclic Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "slate_blue", "chelator"),
        ("cyclen", "Cyclen (1,4,7,10-Tetraazacyclododecane)", "C1CNCCNCCNCCN1", "slate_blue", "macrocycle-ligand"),
        ("cyclam", "Cyclam (1,4,8,11-Tetraazacyclotetradecane)", "C1CNCCCNCCNCCCN1", "slate_blue", "macrocycle-ligand"),
        ("12_crown_4", "12-Crown-4", "C1COCCOCCOCCO1", "terracotta", "crown-ether"),
        ("15_crown_5", "15-Crown-5", "C1COCCOCCOCCOCCO1", "terracotta", "crown-ether"),
        ("18_crown_6", "18-Crown-6", "C1COCCOCCOCCOCCOCCO1", "terracotta", "crown-ether"),
        ("8_hydroxyquinoline", "8-Hydroxyquinoline (Oxine)", "Oc1cccc2cccnc12", "sage_teal", "chelator"),
        ("tropolone", "Tropolone", "O=c1cccccc1O", "terracotta", "chelator"),
        ("hfac", "Hexafluoroacetylacetone (hfac)", "O=C(CC(=O)C(F)(F)F)C(F)(F)F", "sage_teal", "diketonate-ligand"),
        ("dbm", "Dibenzoylmethane (dbm)", "O=C(CC(=O)c1ccccc1)c1ccccc1", "terracotta", "diketonate-ligand"),
    ]
    for sl, ttl, smi, pal, ltag in canonical_ligands:
        reg.add(
            f"lig_{sl}",
            ttl,
            smi,
            palette=pal,
            tags=["ligand", ltag, sl],
            ontology=["CHEBI:ligand", f"FIGSMITH:{ltag}"],
            collection=col,
        )

    # Combinatorial Ligand Libraries to reach exact Section 4 target (900):
    lig_subs = [
        ("me", "Methyl", "C"),
        ("et", "Ethyl", "CC"),
        ("ipr", "Isopropyl", "C(C)C"),
        ("tbu", "tert-Butyl", "C(C)(C)C"),
        ("f", "Fluoro", "F"),
        ("cl", "Chloro", "Cl"),
        ("br", "Bromo", "Br"),
        ("cf3", "Trifluoromethyl", "C(F)(F)F"),
        ("ome", "Methoxy", "OC"),
        ("oet", "Ethoxy", "OCC"),
        ("nme2", "Dimethylamino", "N(C)C"),
        ("cn", "Cyano", "C#N"),
        ("no2", "Nitro", "[N+](=O)[O-]"),
        ("coome", "Methoxycarbonyl", "C(=O)OC"),
        ("ph", "Phenyl", "c8ccccc8"),
        ("oh", "Hydroxy", "O"),
    ]

    # 1) 4,4'- and 5,5'-Substituted 2,2'-Bipyridines (sym & unsym)
    for i, (s1_sl, s1_nm, s1_smi) in enumerate(lig_subs):
        for j, (s2_sl, s2_nm, s2_smi) in enumerate(lig_subs):
            if j < i:
                continue
            s2_c = s2_smi.replace("8", "9")
            if reg.count - start_count >= target:
                return
            reg.add(
                f"lig_bpy44_{s1_sl}_{s2_sl}",
                f"4-{s1_nm}-4'-{s2_nm}-2,2'-Bipyridine",
                f"c1c({s1_smi})ccnc1-c2cc({s2_c})ccn2",
                palette="slate_blue",
                tags=["ligand", "bipyridine-ligand", s1_sl, s2_sl],
                ontology=["CHEBI:bipyridine", "FIGSMITH:bipyridine_ligand"],
                collection=col,
            )

    # 2) Substituted 1,10-Phenanthrolines (4,7- and 2,9-disubstituted)
    for i, (s1_sl, s1_nm, s1_smi) in enumerate(lig_subs[:12]):
        for j, (s2_sl, s2_nm, s2_smi) in enumerate(lig_subs[:12]):
            if j < i:
                continue
            s2_c = s2_smi.replace("8", "9")
            if reg.count - start_count >= target:
                return
            reg.add(
                f"lig_phen47_{s1_sl}_{s2_sl}",
                f"4-{s1_nm}-7-{s2_nm}-1,10-Phenanthroline",
                f"c1c({s1_smi})c2ccc3c({s2_c})ccnc3c2nc1",
                palette="slate_blue",
                tags=["ligand", "phenanthroline-ligand", s1_sl, s2_sl],
                ontology=["CHEBI:phenanthroline", "FIGSMITH:phenanthroline_ligand"],
                collection=col,
            )
            if reg.count - start_count >= target:
                return
            reg.add(
                f"lig_phen29_{s1_sl}_{s2_sl}",
                f"2-{s1_nm}-9-{s2_nm}-1,10-Phenanthroline",
                f"c1cc2ccc3ccc({s2_c})nc3c2nc1({s1_smi})",
                palette="slate_blue",
                tags=["ligand", "phenanthroline-ligand", s1_sl, s2_sl],
                ontology=["CHEBI:phenanthroline", "FIGSMITH:phenanthroline_ligand"],
                collection=col,
            )

    # 3) Substituted Salen & Salophen Ligands
    salen_bridges = [
        ("en", "Ethylenediamine", "CCN"),
        ("pn", "1,3-Propanediamine", "CCCN"),
        ("chda", "1,2-Cyclohexanediamine", "C7CCCCC7N"),
        ("ophda", "1,2-Phenylenediamine", "c7ccccc7N"),
        ("dpen", "1,2-Diphenylethylenediamine", "C(c6ccccc6)C(c7ccccc7)N"),
    ]
    for br_sl, br_nm, br_smi in salen_bridges:
        for s_sl, s_nm, s_smi in lig_subs[:14]:
            if reg.count - start_count >= target:
                return
            s2_c = s_smi.replace("8", "9")
            reg.add(
                f"lig_salen_{br_sl}_5_{s_sl}",
                f"5,5'-Di{s_nm} {br_nm} Salen Ligand",
                f"Oc1ccc({s_smi})cc1C=N{br_smi}=Cc2cc({s2_c})ccc2O",
                palette="sage_teal",
                tags=["ligand", "salen-ligand", br_sl, s_sl],
                ontology=["CHEBI:salen_ligand", "FIGSMITH:salen_ligand"],
                collection=col,
            )

    # 4) Biaryl Dialkylphosphine & Triarylphosphine Ligands
    p_groups = [
        ("cy", "Dicyclohexylphosphino", "P(C6CCCCC6)(C7CCCCC7)"),
        ("tbu", "Di-tert-butylphosphino", "P(C(C)(C)C)(C(C)(C)C)"),
        ("ipr", "Diisopropylphosphino", "P(C(C)C)(C(C)C)"),
        ("ph", "Diphenylphosphino", "P(c6ccccc6)(c7ccccc7)"),
        ("et", "Diethylphosphino", "P(CC)(CC)"),
    ]
    for p_sl, p_nm, p_smi in p_groups:
        for s_sl, s_nm, s_smi in lig_subs:
            if reg.count - start_count >= target:
                return
            reg.add(
                f"lig_biaryl_{p_sl}_4p_{s_sl}",
                f"2-({p_nm})-4'-{s_nm}biphenyl",
                f"{p_smi}c1ccccc1-c2ccc({s_smi})cc2",
                palette="dusty_plum",
                tags=["ligand", "biaryl-phosphine", p_sl, s_sl],
                ontology=["CHEBI:phosphine", "FIGSMITH:phosphine_ligand"],
                collection=col,
            )
            if reg.count - start_count >= target:
                return
            reg.add(
                f"lig_biaryl_{p_sl}_2p_{s_sl}",
                f"2-({p_nm})-2'-{s_nm}biphenyl",
                f"{p_smi}c1ccccc1-c2ccccc2({s_smi})",
                palette="dusty_plum",
                tags=["ligand", "biaryl-phosphine", p_sl, s_sl],
                ontology=["CHEBI:phosphine", "FIGSMITH:phosphine_ligand"],
                collection=col,
            )

    # 5) Substituted BOX & PyBOX Ligands
    box_arms = [
        ("me", "Methyl", "C"),
        ("et", "Ethyl", "CC"),
        ("ipr", "Isopropyl", "C(C)C"),
        ("ibu", "Isobutyl", "CC(C)C"),
        ("tbu", "tert-Butyl", "C(C)(C)C"),
        ("ph", "Phenyl", "c8ccccc8"),
        ("bn", "Benzyl", "Cc8ccccc8"),
        ("chex", "Cyclohexyl", "C8CCCCC8"),
        ("naph", "1-Naphthyl", "c8cccc9ccccc89"),
    ]
    box_bridges = [
        ("ch2", "Methylene", "C"),
        ("cme2", "Dimethylmethylene", "C(C)(C)"),
        ("cpr", "Cyclopropylidene", "C5(CC5)"),
        ("cbu", "Cyclobutylidene", "C5(CCC5)"),
        ("cpe", "Cyclopentylidene", "C5(CCCC5)"),
        ("chex", "Cyclohexylidene", "C5(CCCCC5)"),
        ("pyr26", "2,6-Pyridinediyl (PyBOX)", "c5ccccn5"),  # handled separately
    ]
    for b_sl, b_nm, b_smi in box_bridges[:-1]:
        for a_sl, a_nm, a_smi in box_arms:
            if reg.count - start_count >= target:
                return
            a2 = a_smi.replace("8", "6").replace("9", "7")
            reg.add(
                f"lig_box_{b_sl}_{a_sl}",
                f"{a_nm}-{b_nm} Bis-oxazoline (BOX) Ligand",
                f"O1C[C@H]({a_smi})N=C1{b_smi}C2=N[C@@H]({a2})CO2",
                palette="sage_teal",
                tags=["ligand", "box-ligand", b_sl, a_sl],
                ontology=["CHEBI:bisoxazoline", "FIGSMITH:box_ligand"],
                collection=col,
            )
    for a_sl, a_nm, a_smi in box_arms:
        for s_sl, s_nm, s_smi in lig_subs[:10]:
            if reg.count - start_count >= target:
                return
            a2 = a_smi.replace("8", "6").replace("9", "7")
            s_c = s_smi.replace("8", "4")
            reg.add(
                f"lig_pybox_4_{s_sl}_{a_sl}",
                f"4-{s_nm}-{a_nm}-PyBOX Ligand",
                f"O1C[C@H]({a_smi})N=C1c2cc({s_c})cc(C3=N[C@@H]({a2})CO3)n2",
                palette="sage_teal",
                tags=["ligand", "pybox-ligand", s_sl, a_sl],
                ontology=["CHEBI:pybox_ligand", "FIGSMITH:pybox_ligand"],
                collection=col,
            )


def main() -> None:
    reg = MoleculeRegistry()

    c0 = reg.count
    build_section_1_rings(reg, target=1800)
    s1 = reg.count - c0

    c1 = reg.count
    build_section_2_functional_groups(reg, target=1400)
    s2 = reg.count - c1

    c2 = reg.count
    build_section_3_click_and_warheads(reg, target=900)
    s3 = reg.count - c2

    c3 = reg.count
    build_section_4_catalysts_ligands_solvents(reg, target=900)
    s4 = reg.count - c3

    print(
        f"Generated counts: S1_rings={s1}, S2_fg={s2}, S3_click_warheads={s3}, S4_cat_lig_solv={s4} | "
        f"total={reg.count} (skipped_dup={reg.skipped_dup}, skipped_err={reg.skipped_err})"
    )
    if reg.error_samples:
        print("Error samples (up to 10):")
        for e in reg.error_samples[:10]:
            print("  ", e)

    assert reg.count == TARGET_TOTAL, f"Expected {TARGET_TOTAL}, got {reg.count}"

    summary = svg_kit.write_v2_shard(
        SHARD_INDEX,
        reg.records,
        PREFIX,
        TARGET_TOTAL,
        DOMAIN_TITLE,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
