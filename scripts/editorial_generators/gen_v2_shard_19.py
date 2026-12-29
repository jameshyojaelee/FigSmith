#!/usr/bin/env python3
"""FigSmith V2 Shard 19 (Chemistry Shard 7/8):
Chemical Biology Probes, Fluorophores, Crosslinkers, PROTAC/ADC Linkers & Chelators.

Generates and validates exactly 5,000 chemically accurate, valence-verified 2D Editorial
Flat-Scientific molecular icons (prefix `fs_ed_chm_prb_`) into:
  corpus/editorial_scientific/expansion_50k/shard_v2_19.jsonl.zst

All structures are rendered via `chem_kit.smiles_to_svg(..., validate=True)` with exact
Hill molecular formula, SMILES, and molecular weight, zero trademarked dye/tag brands,
5,000/5,000 unique full & comment-stripped geometry hashes, and 0 lint failures.
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

GEN_DIR = Path(__file__).resolve().parent
if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

import chem_kit as ck
import svg_kit as kit

PREFIX = "fs_ed_chm_prb_"
DOMAIN_TITLE = "Chemical Biology Probes, Fluorophores & PROTAC Linkers"
TARGET_TOTAL = 5000

# Extra chemical-biology brand/trademark banlist (in addition to ingest_common.check_trademark)
BANNED_BRAND_TOKENS: Tuple[str, ...] = (
    "alexa",
    "cydye",
    "halotag",
    "snaptag",
    "snap_tag",
    "snap-tag",
    "dylight",
    "janelia",
    "atto",
    "cy3",
    "cy5",
    "cy7",
    "bodipy_fl",
    "oregon_green",
    "texas_red",
    "pacific_blue",
    "cascade_blue",
)

SLUG_RE = re.compile(r"[^a-z0-9]+")


def clean_slug(text: str, max_len: int = 102) -> str:
    s = SLUG_RE.sub("_", text.lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    if len(s) > max_len:
        h = hashlib.sha1(s.encode("utf-8")).hexdigest()[:6]
        s = s[: max_len - 7].rstrip("_") + "_" + h
    return s


class ProbeRegistry:
    """Strictly validates and deduplicates molecular probe icons."""

    def __init__(self) -> None:
        self.records: List[Dict[str, Any]] = []
        prior_paths = [kit.EXPANSION_50K_DIR / f"shard_v2_{i:02d}.jsonl.zst" for i in range(13, 19)]
        self.seen_ik, self.seen_geom, self.seen_ids = ck.load_prior_shard_dedup(prior_paths)
        self.seen_smiles: set[str] = set()
        self.seen_full: set[str] = set()
        self.skipped_invalid: int = 0
        self.skipped_dup: int = 0

    def add(
        self,
        slug: str,
        title: str,
        smiles: str,
        *,
        category: str,
        palette: str,
        tags: Sequence[str],
        ontology: Sequence[str],
        limit: Optional[int] = None,
    ) -> bool:
        if limit is not None and len(self.records) >= limit:
            return False

        iid = PREFIX + clean_slug(slug)
        low_check = f"{iid} {title.lower()}"
        for bad in BANNED_BRAND_TOKENS:
            if bad in low_check:
                raise ValueError(f"Forbidden brand token '{bad}' in {iid} / {title}")

        if iid in self.seen_ids or smiles in self.seen_smiles:
            self.skipped_dup += 1
            return False

        if kit.check_trademark(iid, title, "FigSmith Editorial"):
            self.skipped_invalid += 1
            return False

        try:
            ik = ck.canonical_fixed_h_inchikey(smiles)
            if ik in self.seen_ik:
                self.skipped_dup += 1
                return False
            svg, formula, mw = ck.smiles_to_svg(
                smiles, title, palette=palette, validate=True
            )
        except Exception:
            self.skipped_invalid += 1
            return False

        if kit.lint_svg_str(svg):
            self.skipped_invalid += 1
            return False

        h_full = hashlib.sha256(svg.encode("utf-8")).hexdigest()
        geom = kit.COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(geom.encode("utf-8")).hexdigest()
        if h_full in self.seen_full or h_geom in self.seen_geom:
            self.skipped_dup += 1
            return False

        self.seen_ids.add(iid)
        self.seen_smiles.add(smiles)
        self.seen_ik.add(ik)
        self.seen_full.add(h_full)
        self.seen_geom.add(h_geom)
        self.records.append(
            {
                "id": iid,
                "title": title,
                "category": category,
                "collection": DOMAIN_TITLE,
                "palette": palette,
                "tags": list(dict.fromkeys(tags)),
                "ontology": list(dict.fromkeys(ontology)),
                "svg": svg,
                "formula": formula,
                "smiles": smiles,
                "mw": mw,
            }
        )
        return True


# ---------------------------------------------------------------------------
# Shared Chemical Building Blocks (all bridges start & end with carbon)
# ---------------------------------------------------------------------------

# Right-attaching reactive handles (attach to a terminal carbon or linker end)
RIGHT_HANDLES_ACYL: List[Tuple[str, str, str]] = [
    ("acid", "Carboxylic Acid", "C(=O)O"),
    ("nhs_ester", "NHS Ester", "C(=O)ON1C(=O)CCC1=O"),
    ("sulfo_nhs_ester", "Sulfo-NHS Ester", "C(=O)ON6C(=O)CC(S(=O)(=O)[O-])C6=O"),
    ("tfp_ester", "TFP Ester", "C(=O)Oc6c(F)c(F)cc(F)c6F"),
    ("pfp_ester", "PFP Ester", "C(=O)Oc6c(F)c(F)c(F)c(F)c6F"),
    ("amide", "Primary Amide", "C(=O)N"),
    ("hydrazide", "Hydrazide", "C(=O)NN"),
    ("propargylamide", "Propargylamide", "C(=O)NCC#C"),
    ("azidoethylamide", "Azidoethylamide", "C(=O)NCCN=[N+]=[N-]"),
    ("maleimidoethylamide", "Maleimidoethylamide", "C(=O)NCCN6C(=O)C=CC6=O"),
    ("aminoethylamide", "Aminoethylamide", "C(=O)NCCN"),
    ("methyl_ester", "Methyl Ester", "C(=O)OC"),
    ("tbu_ester", "tert-Butyl Ester", "C(=O)OC(C)(C)C"),
    ("peg2_azide_amide", "PEG2-Azide Amide", "C(=O)NCCOCCOCCN=[N+]=[N-]"),
    ("peg2_alkyne_amide", "PEG2-Alkyne Amide", "C(=O)NCCOCCOCC#C"),
    ("tetrazine_amide", "Methyltetrazine Amide", "C(=O)NCc6ccc(cc6)c7nnc(C)nn7"),
    ("tco_amide", "trans-Cyclooctene Amide", "C(=O)NCCNC(=O)OC6CC/C=C/CCC6"),
    ("chloroalkane_amide", "Chloroalkane Ligand Amide", "C(=O)NCCOCCOCCCCCCCl"),
]

# Right-attaching handles onto an alkyl/PEG carbon (C-attached)
RIGHT_HANDLES_ALKYL: List[Tuple[str, str, str]] = [
    ("amine", "Amine", "N"),
    ("boc_amine", "Boc-Amine", "NC(=O)OC(C)(C)C"),
    ("acid", "Carboxylic Acid", "C(=O)O"),
    ("nhs_ester", "NHS Ester", "C(=O)ON6C(=O)CCC6=O"),
    ("sulfo_nhs_ester", "Sulfo-NHS Ester", "C(=O)ON6C(=O)CC(S(=O)(=O)[O-])C6=O"),
    ("tfp_ester", "TFP Ester", "C(=O)Oc6c(F)c(F)cc(F)c6F"),
    ("pfp_ester", "PFP Ester", "C(=O)Oc6c(F)c(F)c(F)c(F)c6F"),
    ("maleimide", "Maleimide", "N6C(=O)C=CC6=O"),
    ("iodoacetamide", "Iodoacetamide", "NC(=O)CI"),
    ("bromoacetamide", "Bromoacetamide", "NC(=O)CBr"),
    ("chloroacetamide", "Chloroacetamide", "NC(=O)CCl"),
    ("acrylamide", "Acrylamide", "NC(=O)C=C"),
    ("pyridyldithiol", "Pyridyldithiol", "SSc6ccccn6"),
    ("hydrazide", "Hydrazide", "C(=O)NN"),
    ("alkoxyamine", "Alkoxyamine", "ON"),
    ("azide", "Azide", "N=[N+]=[N-]"),
    ("alkyne", "Terminal Alkyne", "C#C"),
    ("propargylamide", "Propargylamide", "C(=O)NCC#C"),
    ("tetrazine", "Methyltetrazine", "NC(=O)c6ccc(cc6)c7nnc(C)nn7"),
    ("tco_carbamate", "trans-Cyclooctene Carbamate", "NC(=O)OC6CC/C=C/CCC6"),
    ("thiol", "Thiol", "S"),
    ("aldehyde", "Aldehyde", "C=O"),
    ("isothiocyanate", "Isothiocyanate", "N=C=S"),
    ("epoxide", "Epoxide", "C1CO1"),
    ("hydroxyl", "Hydroxyl", "O"),
    ("chloride", "Chloride", "Cl"),
    ("bromide", "Bromide", "Br"),
    ("iodide", "Iodide", "I"),
    ("mesylate", "Mesylate", "OS(=O)(=O)C"),
    ("tosylate", "Tosylate", "OS(=O)(=O)c1ccc(C)cc1"),
    ("tbu_ester", "tert-Butyl Ester", "C(=O)OC(C)(C)C"),
    ("pnp_carbonate", "p-Nitrophenyl Carbonate", "OC(=O)Oc1ccc([N+](=O)[O-])cc1"),
    ("vinyl_sulfone", "Vinyl Sulfone", "S(=O)(=O)C=C"),
    ("sulfonyl_fluoride", "Sulfonyl Fluoride", "NC(=O)c1ccc(S(=O)(=O)F)cc1"),
]

# Left-attaching handles onto an alkyl/PEG carbon (C-attached)
LEFT_HANDLES_ALKYL: List[Tuple[str, str, str]] = [
    ("nhs_ester", "NHS Ester", "O=C1CCC(=O)N1OC(=O)"),
    ("sulfo_nhs_ester", "Sulfo-NHS Ester", "O=C1CC(S(=O)(=O)[O-])C(=O)N1OC(=O)"),
    ("tfp_ester", "TFP Ester", "Fc1cc(F)c(F)c(F)c1OC(=O)"),
    ("pfp_ester", "PFP Ester", "Fc1c(F)c(F)c(F)c(F)c1OC(=O)"),
    ("maleimide", "Maleimide", "O=C1C=CC(=O)N1"),
    ("iodoacetamide", "Iodoacetamide", "ICC(=O)N"),
    ("bromoacetamide", "Bromoacetamide", "BrCC(=O)N"),
    ("pyridyldithiol", "Pyridyldithiol", "c1ccncc1SS"),
    ("hydrazide", "Hydrazide", "NNC(=O)"),
    ("alkoxyamine", "Alkoxyamine", "NO"),
    ("azide", "Azide", "[N-]=[N+]=N"),
    ("alkyne", "Terminal Alkyne", "C#C"),
    ("tetrazine", "Methyltetrazine", "Cc1nnc(nn1)c1ccc(cc1)C(=O)N"),
    ("tco_carbamate", "trans-Cyclooctene Carbamate", "C1/C=C/CCC(CC1)OC(=O)N"),
    ("amine", "Amine", "N"),
    ("thiol", "Thiol", "S"),
    ("acid", "Carboxylic Acid", "O=C(O)"),
    ("aldehyde", "Aldehyde", "O=C"),
    ("isothiocyanate", "Isothiocyanate", "S=C=N"),
    ("epoxide", "Epoxide", "C1OC1"),
    ("vinyl_sulfone", "Vinyl Sulfone", "C=CS(=O)(=O)"),
    ("acrylamide", "Acrylamide", "C=CC(=O)N"),
]

# Bridges starting and ending with carbon
BRIDGES_ALKYL: List[Tuple[str, str, str]] = [
    (f"c{n}", f"C{n} Alkyl", "C" * n) for n in range(2, 13)
]

BRIDGES_PEG: List[Tuple[str, str, str]] = [
    (f"peg{n}", f"PEG{n}", "CC" + "OCC" * n) for n in range(1, 9)
]

BRIDGES_RIGID: List[Tuple[str, str, str]] = [
    ("chx14", "1,4-Cyclohexylene", "CC1CCC(CC1)C"),
    ("ph14", "1,4-Phenylene", "Cc1ccc(cc1)C"),
    ("ph13", "1,3-Phenylene", "Cc1cccc(c1)C"),
    ("pipz", "Piperazine", "CCN1CCN(CC1)CC"),
    ("biph", "4,4'-Biphenylene", "Cc1ccc(cc1)c1ccc(cc1)C"),
    ("triazole", "1,2,3-Triazole", "CCc1cnnn1CC"),
]


# ===========================================================================
# SECTION 1: Fluorophore & Bioluminescence Scaffolds (Target = 1,500 icons)
# ===========================================================================

def build_section_1_fluorophores(reg: ProbeRegistry, target: int = 1500) -> None:
    start_n = len(reg.records)
    goal = start_n + target

    # --- 1A. Coumarins (~240) ---
    coumarin_cores: List[Tuple[str, str, str, str]] = [
        ("aminocoumarin", "7-Aminocoumarin", "Nc1ccc2c(c1)oc(=O)cc2{R4}", "slate_blue"),
        ("hydroxycoumarin", "7-Hydroxycoumarin", "Oc1ccc2c(c1)oc(=O)cc2{R4}", "sage_teal"),
        ("diethylaminocoumarin", "7-Diethylaminocoumarin", "CCN(CC)c1ccc2c(c1)oc(=O)cc2{R4}", "sage_teal"),
        ("dimethylaminocoumarin", "7-Dimethylaminocoumarin", "CN(C)c1ccc2c(c1)oc(=O)cc2{R4}", "slate_blue"),
        ("methoxycoumarin", "7-Methoxycoumarin", "COc1ccc2c(c1)oc(=O)cc2{R4}", "muted_ochre"),
        ("difluoro_hydroxycoumarin", "6,8-Difluoro-7-hydroxycoumarin", "Oc1c(F)cc2c(c1F)oc(=O)cc2{R4}", "sage_teal"),
        ("fluoro_aminocoumarin", "6-Fluoro-7-aminocoumarin", "Nc1cc2oc(=O)cc({R4})c2cc1F", "slate_blue"),
        ("azetidinyl_coumarin", "7-Azetidinylcoumarin", "O=c1cc({R4})c2ccc(N3CCC3)cc2o1", "dusty_plum"),
        ("julolidine_coumarin", "Julolidine-Fused Coumarin", "O=c1cc({R4})c2cc3CCCN4CCCc(c34)c2o1", "dusty_plum"),
        ("chloro_hydroxycoumarin", "6-Chloro-7-hydroxycoumarin", "Oc1cc2oc(=O)cc({R4})c2cc1Cl", "sage_teal"),
    ]
    coumarin_r4: List[Tuple[str, str, str]] = [
        ("methyl", "4-Methyl", "C"),
        ("trifluoromethyl", "4-Trifluoromethyl", "C(F)(F)F"),
        ("acetic_acid", "4-Acetic Acid", "CC(=O)O"),
        ("acetic_nhs", "4-Acetyl NHS Ester", "CC(=O)ON6C(=O)CCC6=O"),
        ("acetic_tfp", "4-Acetyl TFP Ester", "CC(=O)Oc6c(F)c(F)cc(F)c6F"),
        ("acetic_pfp", "4-Acetyl PFP Ester", "CC(=O)Oc6c(F)c(F)c(F)c(F)c6F"),
        ("acetic_sulfo_nhs", "4-Acetyl Sulfo-NHS Ester", "CC(=O)ON6C(=O)CC(S(=O)(=O)[O-])C6=O"),
        ("acetic_hydrazide", "4-Acetyl Hydrazide", "CC(=O)NN"),
        ("acetic_propargylamide", "4-Acetyl Propargylamide", "CC(=O)NCC#C"),
        ("acetic_azidoamide", "4-Acetyl Azidoethylamide", "CC(=O)NCCN=[N+]=[N-]"),
        ("acetic_maleimide", "4-Acetyl Maleimidoethylamide", "CC(=O)NCCN6C(=O)C=CC6=O"),
        ("acetic_peg2_azide", "4-Acetyl PEG2-Azide", "CC(=O)NCCOCCOCCN=[N+]=[N-]"),
        ("acetic_peg2_alkyne", "4-Acetyl PEG2-Alkyne", "CC(=O)NCCOCCOCC#C"),
        ("acetic_tetrazine", "4-Acetyl Methyltetrazine", "CC(=O)NCc6ccc(cc6)c7nnc(C)nn7"),
        ("hydroxymethyl", "4-Hydroxymethyl", "CO"),
        ("bromomethyl", "4-Bromomethyl", "CBr"),
        ("azidomethyl", "4-Azidomethyl", "CN=[N+]=[N-]"),
        ("aminomethyl", "4-Aminomethyl", "CN"),
        ("sulfomethyl", "4-Sulfomethyl", "CS(=O)(=O)[O-]"),
        ("carboxy", "4-Carboxylic Acid", "C(=O)O"),
        ("chloroalkane_amide", "4-Acetyl Chloroalkane Ligand", "CC(=O)NCCOCCOCCCCCCCl"),
        ("benzylguanine_amide", "4-Acetyl Benzylguanine", "CC(=O)NCc6ccc(COc7nc(N)nc8[nH]cnc78)cc6"),
        ("propanoic_acid", "4-Propanoic Acid", "CCC(=O)O"),
        ("butanoic_nhs", "4-Butanoyl NHS Ester", "CCCC(=O)ON6C(=O)CCC6=O"),
    ]
    for c_slug, c_title, c_tmpl, pal in coumarin_cores:
        for r_slug, r_title, r_smi in coumarin_r4:
            if len(reg.records) >= start_n + 240:
                break
            smi = c_tmpl.format(R4=r_smi)
            reg.add(
                f"coumarin_{c_slug}_{r_slug}",
                f"{c_title} {r_title}",
                smi,
                category="labware-assays",
                palette=pal,
                tags=["fluorophore", "coumarin", c_slug, r_slug, "blue_emitter"],
                ontology=["chemistry", "chemical_biology", "fluorophore", "coumarin"],
                limit=goal,
            )

    # Also 3-substituted coumarins (e.g. Coumarin-3-carboxylic acid derivatives)
    c3_cores = [
        ("deac_3", "7-Diethylaminocoumarin-3", "CCN(CC)c1ccc2cc({R3})c(=O)oc2c1", "sage_teal"),
        ("amc_3", "7-Aminocoumarin-3", "Nc1ccc2cc({R3})c(=O)oc2c1", "slate_blue"),
        ("hc_3", "7-Hydroxycoumarin-3", "Oc1ccc2cc({R3})c(=O)oc2c1", "sage_teal"),
        ("jul_3", "Julolidine-Coumarin-3", "O=c1c({R3})cc2cc3CCCN4CCCc(c34)c2o1", "dusty_plum"),
    ]
    for c_slug, c_title, c_tmpl, pal in c3_cores:
        for h_slug, h_title, h_smi in RIGHT_HANDLES_ACYL[:12]:
            if len(reg.records) >= start_n + 260:
                break
            smi = c_tmpl.format(R3=h_smi)
            reg.add(
                f"coumarin3_{c_slug}_{h_slug}",
                f"{c_title} {h_title}",
                smi,
                category="labware-assays",
                palette=pal,
                tags=["fluorophore", "coumarin", "3_substituted", h_slug],
                ontology=["chemistry", "chemical_biology", "fluorophore", "coumarin"],
                limit=goal,
            )

    # --- 1B. BODIPY Cores (~240) ---
    # 4,4-difluoro-4-bora-3a,4a-diaza-s-indacene with meso-substituent {M}
    bodipy_cores: List[Tuple[str, str, str, str]] = [
        ("core", "BODIPY Core", "F[B-]8(F)n9cccc9C({M})=C9C=CC=[N+]98", "sage_teal"),
        ("tetramethyl", "1,3,5,7-Tetramethyl BODIPY", "Cc9cc(C)n8c9C({M})=C9C(C)=CC(C)=[N+]9[B-]8(F)F", "sage_teal"),
        ("tm_diethyl", "2,6-Diethyl-1,3,5,7-tetramethyl BODIPY", "CCc9c(C)n8c(c9C)C({M})=C9C(C)=C(CC)C(C)=[N+]9[B-]8(F)F", "muted_ochre"),
        ("tm_dibromo", "2,6-Dibromo-1,3,5,7-tetramethyl BODIPY", "Cc9c(Br)c(C)n8c9C({M})=C9C(C)=C(Br)C(C)=[N+]9[B-]8(F)F", "terracotta"),
        ("tm_diiodo", "2,6-Diiodo-1,3,5,7-tetramethyl BODIPY", "Cc9c(I)c(C)n8c9C({M})=C9C(C)=C(I)C(C)=[N+]9[B-]8(F)F", "dusty_plum"),
        ("tm_dichloro", "2,6-Dichloro-1,3,5,7-tetramethyl BODIPY", "Cc9c(Cl)c(C)n8c9C({M})=C9C(C)=C(Cl)C(C)=[N+]9[B-]8(F)F", "sage_teal"),
        ("tm_dicyano", "2,6-Dicyano-1,3,5,7-tetramethyl BODIPY", "Cc9c(C#N)c(C)n8c9C({M})=C9C(C)=C(C#N)C(C)=[N+]9[B-]8(F)F", "slate_blue"),
        ("tm_diethynyl", "2,6-Diethynyl-1,3,5,7-tetramethyl BODIPY", "C#Cc9c(C)n8c(c9C)C({M})=C9C(C)=C(C#C)C(C)=[N+]9[B-]8(F)F", "muted_ochre"),
        ("tm_disulfo", "2,6-Disulfo-1,3,5,7-tetramethyl BODIPY", "Cc9c(S(=O)(=O)[O-])c(C)n8c9C({M})=C9C(C)=C(S(=O)(=O)[O-])C(C)=[N+]9[B-]8(F)F", "slate_blue"),
        ("dimethyl_35", "3,5-Dimethyl BODIPY", "Cc9ccc8n9[B-](F)(F)[N+]9=C(C)C=CC9=C8({M})", "sage_teal"),
        ("diphenyl_35", "3,5-Diphenyl BODIPY", "F[B-]8(F)n9c(-c7ccccc7)ccc9C({M})=C9C=CC(-c7ccccc7)=[N+]98", "terracotta"),
        ("dithienyl_35", "3,5-Dithienyl BODIPY", "F[B-]8(F)n9c(-c7cccs7)ccc9C({M})=C9C=CC(-c7cccs7)=[N+]98", "dusty_plum"),
    ]
    bodipy_meso: List[Tuple[str, str, str]] = [
        ("me", "meso-Methyl", "C"),
        ("et", "meso-Ethyl", "CC"),
        ("ph", "meso-Phenyl", "c1ccccc1"),
        ("4f_ph", "meso-4-Fluorophenyl", "c1ccc(F)cc1"),
        ("4cl_ph", "meso-4-Chlorophenyl", "c1ccc(Cl)cc1"),
        ("4ome_ph", "meso-4-Methoxyphenyl", "c1ccc(OC)cc1"),
        ("4nme2_ph", "meso-4-Dimethylaminophenyl", "c1ccc(N(C)C)cc1"),
        ("4cooh_ph", "meso-4-Carboxyphenyl", "c1ccc(C(=O)O)cc1"),
        ("4nhs_ph", "meso-4-Carboxyphenyl NHS Ester", "c1ccc(C(=O)ON2C(=O)CCC2=O)cc1"),
        ("4azido_ph", "meso-4-Azidophenyl", "c1ccc(N=[N+]=[N-])cc1"),
        ("4ethynyl_ph", "meso-4-Ethynylphenyl", "c1ccc(C#C)cc1"),
        ("4mal_ph", "meso-4-Maleimidophenyl", "c1ccc(N2C(=O)C=CC2=O)cc1"),
        ("4cho_ph", "meso-4-Formylphenyl", "c1ccc(C=O)cc1"),
        ("4cn_ph", "meso-4-Cyanophenyl", "c1ccc(C#N)cc1"),
        ("4no2_ph", "meso-4-Nitrophenyl", "c1ccc([N+](=O)[O-])cc1"),
        ("propanoic", "meso-Propanoic Acid", "CCC(=O)O"),
        ("prop_nhs", "meso-Propionyl NHS Ester", "CCC(=O)ON2C(=O)CCC2=O"),
        ("prop_alkyne", "meso-Propionyl Propargylamide", "CCC(=O)NCC#C"),
        ("prop_azide", "meso-Propionyl Azidoethylamide", "CCC(=O)NCCN=[N+]=[N-]"),
        ("prop_maleimide", "meso-Propionyl Maleimidoethylamide", "CCC(=O)NCCN2C(=O)C=CC2=O"),
        ("pyridyl", "meso-4-Pyridyl", "c1ccncc1"),
        ("thienyl", "meso-2-Thienyl", "c1ccsc1"),
    ]
    for b_slug, b_title, b_tmpl, pal in bodipy_cores:
        for m_slug, m_title, m_smi in bodipy_meso:
            if len(reg.records) >= start_n + 500:
                break
            smi = b_tmpl.format(M=m_smi)
            reg.add(
                f"bodipy_{b_slug}_{m_slug}",
                f"{b_title} {m_title}",
                smi,
                category="labware-assays",
                palette=pal,
                tags=["fluorophore", "bodipy", "dipyrromethene", b_slug, m_slug],
                ontology=["chemistry", "chemical_biology", "fluorophore", "bodipy"],
                limit=goal,
            )

    # --- 1C. Xanthenes: Fluorescein, Rhodamines, Si-Rhodamine, Carbo-Rhodamine, Resorufin (~320) ---
    xanthene_cores: List[Tuple[str, str, str, str]] = [
        ("fluorescein_5", "Fluorescein 5-Substituted", "O=C1OC2(c3ccc({R})cc13)c1ccc(O)cc1Oc1cc(O)ccc12", "sage_teal"),
        ("fluorescein_6", "Fluorescein 6-Substituted", "O=C1OC2(c3cc({R})ccc13)c1ccc(O)cc1Oc1cc(O)ccc12", "sage_teal"),
        ("dcf_5", "2',7'-Dichlorofluorescein 5-Substituted", "O=C1OC2(c3ccc({R})cc13)c1cc(Cl)c(O)cc1Oc1cc(O)c(Cl)cc12", "sage_teal"),
        ("dff_5", "2',7'-Difluorofluorescein 5-Substituted", "O=C1OC2(c3ccc({R})cc13)c1cc(F)c(O)cc1Oc1cc(O)c(F)cc12", "sage_teal"),
        ("dbf_5", "2',7'-Dibromofluorescein 5-Substituted", "O=C1OC2(c3ccc({R})cc13)c1cc(Br)c(O)cc1Oc1cc(O)c(Br)cc12", "terracotta"),
        ("diacetyl_fluorescein_5", "Fluorescein Diacetate 5-Substituted", "CC(=O)Oc1ccc2c(c1)Oc1cc(OC(=O)C)ccc1C21OC(=O)c2cc({R})ccc12", "muted_ochre"),
        ("rhodamine110_5", "Rhodamine 110 5-Substituted", "Nc1ccc2c(c1)Oc1cc(N)ccc1C21OC(=O)c2cc({R})ccc12", "sage_teal"),
        ("tmr_5", "Tetramethylrhodamine 5-Substituted", "CN(C)c1ccc2c(c1)Oc1cc(N(C)C)ccc1C21OC(=O)c2cc({R})ccc12", "terracotta"),
        ("tmr_6", "Tetramethylrhodamine 6-Substituted", "CN(C)c1ccc2c(c1)Oc1cc(N(C)C)ccc1C21OC(=O)c2ccc({R})cc12", "terracotta"),
        ("ter_5", "Tetraethylrhodamine 5-Substituted", "CCN(CC)c1ccc2c(c1)Oc1cc(N(CC)CC)ccc1C21OC(=O)c2cc({R})ccc12", "terracotta"),
        ("azetidinyl_rhodamine_5", "Bis-Azetidinyl Xanthene Rhodamine 5-Substituted", "O=C1OC2(c3ccc({R})cc13)c1ccc(N3CCC3)cc1Oc1cc(N3CCC3)ccc12", "terracotta"),
        ("carborhodamine_5", "Carbo-Rhodamine 5-Substituted", "CN(C)c1ccc2c(c1)C(C)(C)c1cc(N(C)C)ccc1C21OC(=O)c2cc({R})ccc12", "dusty_plum"),
        ("silicon_rhodamine_5", "Silicon-Rhodamine 5-Substituted", "CN(C)c1ccc2c(c1)[Si](C)(C)c1cc(N(C)C)ccc1C21OC(=O)c2cc({R})ccc12", "dusty_plum"),
        ("silicon_rhodamine_6", "Silicon-Rhodamine 6-Substituted", "CN(C)c1ccc2c(c1)[Si](C)(C)c1cc(N(C)C)ccc1C21OC(=O)c2ccc({R})cc12", "dusty_plum"),
        ("azetidinyl_sir_5", "Bis-Azetidinyl Silicon-Rhodamine 5-Substituted", "C[Si]1(C)c2cc(N3CCC3)ccc2C2(OC(=O)c3cc({R})ccc23)c2ccc(N3CCC3)cc21", "dusty_plum"),
        ("sulforhodamine_5", "Sulforhodamine 5-Substituted", "CCN(CC)c1ccc2c(c1)Oc1cc(N(CC)CC)ccc1C2(c1cc({R})ccc1S(=O)(=O)[O-])O", "terracotta"),
        ("tokyogreen", "2-Methyl-4-methoxyphenyl Xanthene Probe", "Cc1cc(OC)ccc1-c1c2ccc(O)cc2oc2cc(=O)ccc12", "sage_teal"),
    ]
    xanthene_handles = list(RIGHT_HANDLES_ACYL) + [
        ("isothiocyanate", "Isothiocyanate", "N=C=S"),
        ("maleimide", "Maleimide", "N1C(=O)C=CC1=O"),
    ]
    for x_slug, x_title, x_tmpl, pal in xanthene_cores:
        if "{R}" not in x_tmpl:
            reg.add(
                f"xanthene_{x_slug}",
                x_title,
                x_tmpl,
                category="labware-assays",
                palette=pal,
                tags=["fluorophore", "xanthene", x_slug],
                ontology=["chemistry", "chemical_biology", "fluorophore", "xanthene"],
                limit=goal,
            )
            continue
        for h_slug, h_title, h_smi in xanthene_handles:
            if len(reg.records) >= start_n + 800:
                break
            smi = x_tmpl.format(R=h_smi)
            reg.add(
                f"xanthene_{x_slug}_{h_slug}",
                f"{x_title} {h_title}",
                smi,
                category="labware-assays",
                palette=pal,
                tags=["fluorophore", "xanthene", x_slug, h_slug],
                ontology=["chemistry", "chemical_biology", "fluorophore", "xanthene"],
                limit=goal,
            )

    # Resorufin & Phenoxazine / Nile Red derivatives (~40)
    resorufin_subs = [
        ("parent", "Resorufin", "O=c1ccc2nc3ccc(O)cc3oc2c1"),
        ("methyl_ether", "7-Methoxyresorufin", "COc1ccc2nc3ccc(=O)cc3oc2c1"),
        ("ethyl_ether", "7-Ethoxyresorufin", "CCOc1ccc2nc3ccc(=O)cc3oc2c1"),
        ("pentyl_ether", "7-Pentoxyresorufin", "CCCCCOc1ccc2nc3ccc(=O)cc3oc2c1"),
        ("benzyl_ether", "7-Benzyloxyresorufin", "O=c1ccc2nc3ccc(OCc4ccccc4)cc3oc2c1"),
        ("acetate", "Resorufin Acetate", "CC(=O)Oc1ccc2nc3ccc(=O)cc3oc2c1"),
        ("butyrate", "Resorufin Butyrate", "CCCC(=O)Oc1ccc2nc3ccc(=O)cc3oc2c1"),
        ("phosphate", "Resorufin Phosphate", "O=c1ccc2nc3ccc(OP(=O)(O)O)cc3oc2c1"),
        ("sulfate", "Resorufin Sulfate", "O=c1ccc2nc3ccc(OS(=O)(=O)[O-])cc3oc2c1"),
        ("propargyl_ether", "7-Propargyloxyresorufin", "C#CCOc1ccc2nc3ccc(=O)cc3oc2c1"),
        ("azidoethyl_ether", "7-Azidoethoxyresorufin", "[N-]=[N+]=NCCOc1ccc2nc3ccc(=O)cc3oc2c1"),
        ("boronate_ether", "Resorufin Arylboronate ROS Probe", "OB(O)c1ccc(COc2ccc3nc4ccc(=O)cc4oc3c2)cc1"),
        ("nile_red", "Nile Red (9-Diethylaminobenzo[a]phenoxazinone)", "CCN(CC)c1ccc2nc3c4ccccc4c(=O)cc3oc2c1"),
        ("nile_blue_core", "Nile Blue Core (Benzo[a]phenoxazinium)", "CCN(CC)c1ccc2nc3c4ccccc4c(N)cc3[o+]c2c1"),
        ("nile_red_oh", "2-Hydroxy Nile Red", "CCN(CC)c1ccc2nc3c4cc(O)ccc4c(=O)cc3oc2c1"),
        ("nile_red_acid", "Nile Red Carboxypropyl Ether", "CCN(CC)c1ccc2nc3c4cc(OCCCC(=O)O)ccc4c(=O)cc3oc2c1"),
        ("nile_red_nhs", "Nile Red Propionyl NHS Ester", "CCN(CC)c1ccc2nc3c4cc(OCCC(=O)ON5C(=O)CCC5=O)ccc4c(=O)cc3oc2c1"),
        ("nile_red_azide", "Nile Red Azidopropyl Ether", "CCN(CC)c1ccc2nc3c4cc(OCCCN=[N+]=[N-])ccc4c(=O)cc3oc2c1"),
        ("nile_red_alkyne", "Nile Red Propargyl Ether", "CCN(CC)c1ccc2nc3c4cc(OCC#C)ccc4c(=O)cc3oc2c1"),
        ("nile_red_maleimide", "Nile Red Maleimidoethyl Ether", "CCN(CC)c1ccc2nc3c4cc(OCCN5C(=O)C=CC5=O)ccc4c(=O)cc3oc2c1"),
    ]
    for r_slug, r_title, r_smi in resorufin_subs:
        reg.add(
            f"phenoxazine_{r_slug}",
            r_title,
            r_smi,
            category="labware-assays",
            palette="terracotta",
            tags=["fluorophore", "phenoxazine", "resorufin", r_slug],
            ontology=["chemistry", "chemical_biology", "fluorophore", "phenoxazine"],
            limit=goal,
        )

    # --- 1D. Cyanines: Monomethine, Trimethine, Pentamethine, Heptamethine (~240) ---
    # Indolenine, benzoxazole, benzothiazole, sulfo-indolenine cyanines
    cyanine_scaffolds: List[Tuple[str, str, str, str]] = [
        ("monomethine_indolenine", "Monomethine Indolenine Cyanine", "{L}N1/C(=C/C2=[N+]({R})c3ccccc3C2(C)C)C(C)(C)c2ccccc21", "muted_ochre"),
        ("trimethine_indolenine", "Trimethine Indolenine Cyanine", "{L}N1/C(=C/C=C/C2=[N+]({R})c3ccccc3C2(C)C)C(C)(C)c2ccccc21", "terracotta"),
        ("pentamethine_indolenine", "Pentamethine Indolenine Cyanine", "{L}N1/C(=C/C=C/C=C/C2=[N+]({R})c3ccccc3C2(C)C)C(C)(C)c2ccccc21", "dusty_plum"),
        ("heptamethine_indolenine", "Heptamethine Indolenine Cyanine", "{L}N1/C(=C/C=C/C=C/C=C/C2=[N+]({R})c3ccccc3C2(C)C)C(C)(C)c2ccccc21", "dusty_plum"),
        ("heptamethine_cl_chx", "meso-Chloro Cyclohexenyl Heptamethine Cyanine", "{L}N1/C(=C/C=C2/CCCC(=C/C=C3/N({R})c4ccccc4C3(C)C)C2=Cl)C(C)(C)c2ccccc21", "dusty_plum"),
        ("trimethine_disulfo_indolenine", "Disulfonated Trimethine Indolenine Cyanine", "{L}N1/C(=C/C=C/C2=[N+]({R})c3ccc(S(=O)(=O)[O-])cc3C2(C)C)C(C)(C)c2cc(S(=O)(=O)[O-])ccc21", "terracotta"),
        ("pentamethine_disulfo_indolenine", "Disulfonated Pentamethine Indolenine Cyanine", "{L}N1/C(=C/C=C/C=C/C2=[N+]({R})c3ccc(S(=O)(=O)[O-])cc3C2(C)C)C(C)(C)c2cc(S(=O)(=O)[O-])ccc21", "dusty_plum"),
        ("heptamethine_disulfo_indolenine", "Disulfonated Heptamethine Indolenine Cyanine", "{L}N1/C(=C/C=C/C=C/C=C/C2=[N+]({R})c3ccc(S(=O)(=O)[O-])cc3C2(C)C)C(C)(C)c2cc(S(=O)(=O)[O-])ccc21", "dusty_plum"),
        ("trimethine_benzoxazole", "Trimethine Benzoxazole Cyanine", "{L}N1/C(=C/C=C/C2=[N+]({R})c3ccccc3O2)Oc2ccccc21", "sage_teal"),
        ("pentamethine_benzoxazole", "Pentamethine Benzoxazole Cyanine", "{L}N1/C(=C/C=C/C=C/C2=[N+]({R})c3ccccc3O2)Oc2ccccc21", "terracotta"),
        ("trimethine_benzothiazole", "Trimethine Benzothiazole Cyanine", "{L}N1/C(=C/C=C/C2=[N+]({R})c3ccccc3S2)Sc2ccccc21", "muted_ochre"),
        ("pentamethine_benzothiazole", "Pentamethine Benzothiazole Cyanine", "{L}N1/C(=C/C=C/C=C/C2=[N+]({R})c3ccccc3S2)Sc2ccccc21", "dusty_plum"),
        ("monomethine_benzothiazole", "Monomethine Benzothiazole Cyanine", "{L}N1/C(=C/C2=[N+]({R})c3ccccc3S2)Sc2ccccc21", "sage_teal"),
        ("trimethine_benzoindolenine", "Trimethine Benzo[e]indolenine Cyanine", "{L}N1/C(=C/C=C/C2=[N+]({R})c3ccc4ccccc4c3C2(C)C)C(C)(C)c2c1ccc1ccccc21", "terracotta"),
    ]
    # Note: fix Cl single bond on heptamethine_cl_chx! `C2(Cl)=...` not `C2=Cl`
    cyanine_scaffolds[4] = (
        "heptamethine_cl_chx",
        "meso-Chloro Cyclohexenyl Heptamethine Cyanine",
        "{L}N1/C(=C/C=C2/CCCC(/C=C/C3=[N+]({R})c4ccccc4C3(C)C)=C2Cl)C(C)(C)c2ccccc21",
        "dusty_plum",
    )
    cy_left: List[Tuple[str, str, str]] = [
        ("me", "N-Methyl", "C"),
        ("et", "N-Ethyl", "CC"),
        ("sulfobutyl", "N-Sulfobutyl", "[O-]S(=O)(=O)CCCC"),
    ]
    cy_right: List[Tuple[str, str, str]] = [
        ("hexanoic_acid", "Hexanoic Acid", "CCCCCC(=O)O"),
        ("hexanoyl_nhs", "Hexanoyl NHS Ester", "CCCCCC(=O)ON5C(=O)CCC5=O"),
        ("hexanoyl_sulfo_nhs", "Hexanoyl Sulfo-NHS Ester", "CCCCCC(=O)ON5C(=O)CC(S(=O)(=O)[O-])C5=O"),
        ("hexanoyl_tfp", "Hexanoyl TFP Ester", "CCCCCC(=O)Oc5c(F)c(F)cc(F)c5F"),
        ("hexanoyl_azide", "Azidohexyl", "CCCCCCN=[N+]=[N-]"),
        ("hexanoyl_alkyne", "Hexynyl", "CCCCC#C"),
        ("hexanoyl_maleimide", "Maleimidohexyl", "CCCCCCN5C(=O)C=CC5=O"),
        ("hexanoyl_amine", "Aminohexyl", "CCCCCCN"),
        ("hexanoyl_hydrazide", "Hexanoyl Hydrazide", "CCCCCC(=O)NN"),
        ("hexanoyl_tetrazine", "Hexanoyl Methyltetrazine", "CCCCCC(=O)NCc5ccc(cc5)c5nnc(C)nn5"),
        ("propanoic_acid", "Propanoic Acid", "CCC(=O)O"),
        ("sulfobutyl", "Sulfobutyl", "CCCCS(=O)(=O)[O-]"),
    ]
    for cy_slug, cy_title, cy_tmpl, pal in cyanine_scaffolds:
        for l_slug, l_title, l_smi in cy_left:
            for r_slug, r_title, r_smi in cy_right:
                if len(reg.records) >= start_n + 1060:
                    break
                smi = cy_tmpl.format(L=l_smi, R=r_smi)
                reg.add(
                    f"cyanine_{cy_slug}_{l_slug}_{r_slug}",
                    f"{cy_title} {l_title} {r_title}",
                    smi,
                    category="labware-assays",
                    palette=pal,
                    tags=["fluorophore", "cyanine", "polymethine", cy_slug, r_slug],
                    ontology=["chemistry", "chemical_biology", "fluorophore", "cyanine"],
                    limit=goal,
                )

    # --- 1E. 1,8-Naphthalimides, NBD, Dansyl, Pyrene, Perylene, Acridine, Squaraine, Porphyrin (~240) ---
    # 1,8-Naphthalimides (4-substituted × N-imide handles)
    naphth_4 = [
        ("4amino", "4-Amino", "N"),
        ("4dimethylamino", "4-Dimethylamino", "N(C)C"),
        ("4piperidino", "4-Piperidino", "N4CCCCC4"),
        ("4morpholino", "4-Morpholino", "N4CCOCC4"),
        ("4methoxy", "4-Methoxy", "OC"),
        ("4hydroxy", "4-Hydroxy", "O"),
        ("4azido", "4-Azido", "N=[N+]=[N-]"),
        ("4nitro", "4-Nitro", "[N+](=O)[O-]"),
    ]
    naphth_n = [
        ("butyl", "N-Butyl", "CCCC"),
        ("carboxypropyl", "N-Carboxypropyl", "CCCC(=O)O"),
        ("nhs_propyl", "N-Propyl NHS Ester", "CCCC(=O)ON3C(=O)CCC3=O"),
        ("azidopropyl", "N-Azidopropyl", "CCCN=[N+]=[N-]"),
        ("propargyl", "N-Propargyl", "CC#C"),
        ("maleimidoethyl", "N-Maleimidoethyl", "CCN3C(=O)C=CC3=O"),
        ("aminoethyl", "N-Aminoethyl", "CCN"),
        ("morpholinoethyl", "N-Morpholinoethyl Lysosome-Targeted", "CCN3CCOCC3"),
        ("peg2_azide", "N-PEG2-Azide", "CCOCCOCCN=[N+]=[N-]"),
    ]
    for s4_slug, s4_title, s4_smi in naphth_4:
        for sn_slug, sn_title, sn_smi in naphth_n:
            smi = f"O=C1c2cccc3ccc({s4_smi})c(c23)C(=O)N1{sn_smi}"
            reg.add(
                f"naphthalimide_{s4_slug}_{sn_slug}",
                f"{s4_title}-1,8-Naphthalimide {sn_title}",
                smi,
                category="labware-assays",
                palette="muted_ochre",
                tags=["fluorophore", "naphthalimide", s4_slug, sn_slug],
                ontology=["chemistry", "chemical_biology", "fluorophore", "naphthalimide"],
                limit=goal,
            )

    # NBD (7-Nitrobenz-2-oxa-1,3-diazole) conjugates
    nbd_arms = [
        ("chloride", "NBD Chloride", "Cl"),
        ("fluoride", "NBD Fluoride", "F"),
        ("amine", "NBD Amine", "N"),
        ("methylamino", "N-Methyl-NBD", "NC"),
        ("butylamino", "N-Butyl-NBD", "NCCCC"),
        ("hexylamino", "N-Hexyl-NBD", "NCCCCCC"),
        ("hexanoic_acid", "NBD-Hexanoic Acid", "NCCCCCC(=O)O"),
        ("hexanoyl_nhs", "NBD-Hexanoyl NHS Ester", "NCCCCCC(=O)ON3C(=O)CCC3=O"),
        ("azidoethyl", "NBD-Azidoethylamine", "NCCN=[N+]=[N-]"),
        ("propargyl", "NBD-Propargylamine", "NCC#C"),
        ("maleimidoethyl", "NBD-Maleimidoethylamine", "NCCN3C(=O)C=CC3=O"),
        ("peg2_amine", "NBD-PEG2-Amine", "NCCOCCOCCN"),
        ("peg2_acid", "NBD-PEG2-Carboxylic Acid", "NCCOCCOCCC(=O)O"),
        ("peg2_azide", "NBD-PEG2-Azide", "NCCOCCOCCN=[N+]=[N-]"),
        ("cholesterol_tail", "NBD-Octylamine Membrane Probe", "NCCCCCCCC"),
        ("cysteamine", "NBD-Thioethylamine", "NCCS"),
        ("hydrazide", "NBD-Hydrazide", "NN"),
        ("piperidine", "NBD-Piperidine", "N3CCCCC3"),
        ("piperazine_alkyne", "NBD-Piperazine-Propargyl", "N3CCN(CC#C)CC3"),
        ("chloroalkane", "NBD-Chloroalkane Ligand", "NCCOCCOCCCCCCCl"),
    ]
    for a_slug, a_title, a_smi in nbd_arms:
        smi = f"O=[N+]([O-])c1ccc({a_smi})c2nonc12"
        reg.add(
            f"nbd_{a_slug}",
            a_title,
            smi,
            category="labware-assays",
            palette="muted_ochre",
            tags=["fluorophore", "nbd", "nitrobenzoxadiazole", a_slug],
            ontology=["chemistry", "chemical_biology", "fluorophore", "nbd"],
            limit=goal,
        )

    # Dansyl (5-Dimethylaminonaphthalene-1-sulfonyl) conjugates
    dansyl_arms = [
        ("chloride", "Dansyl Chloride", "Cl"),
        ("fluoride", "Dansyl Fluoride", "F"),
        ("amide", "Dansyl Amide", "N"),
        ("cadaverine", "Dansyl Cadaverine", "NCCCCCN"),
        ("ethylenediamine", "Dansyl Ethylenediamine", "NCCN"),
        ("hydrazide", "Dansyl Hydrazide", "NN"),
        ("propargylamide", "Dansyl Propargylamide", "NCC#C"),
        ("azidoethylamide", "Dansyl Azidoethylamide", "NCCN=[N+]=[N-]"),
        ("maleimidoethylamide", "Dansyl Maleimidoethylamide", "NCCN3C(=O)C=CC3=O"),
        ("glycine", "Dansyl Glycine", "NCC(=O)O"),
        ("alanine", "Dansyl Alanine", "N[C@@H](C)C(=O)O"),
        ("lysine", "Dansyl Lysine", "NCCCCC([C@H](N)C(=O)O)"),
        ("peg2_azide", "Dansyl PEG2-Azide", "NCCOCCOCCN=[N+]=[N-]"),
        ("peg2_alkyne", "Dansyl PEG2-Alkyne", "NCCOCCOCC#C"),
        ("peg2_acid", "Dansyl PEG2-Carboxylic Acid", "NCCOCCOCCC(=O)O"),
        ("nhs_butyl", "Dansyl Butanoyl NHS Ester", "NCCCC(=O)ON3C(=O)CCC3=O"),
        ("iodoacetamide", "Dansyl Iodoacetamide", "NCCNC(=O)CI"),
        ("tetrazine", "Dansyl Methyltetrazine", "NCc3ccc(cc3)c3nnc(C)nn3"),
        ("chloroalkane", "Dansyl Chloroalkane Ligand", "NCCOCCOCCCCCCCl"),
        ("cysteine_probe", "Dansyl Pyridyldithiol", "NCCSSc3ccccn3"),
    ]
    # fix dansyl lysine SMILES cleanly
    dansyl_arms[11] = ("lysine", "Dansyl Lysine", "NCCCCC(N)C(=O)O")
    for a_slug, a_title, a_smi in dansyl_arms:
        smi = f"CN(C)c1cccc2c1cccc2S(=O)(=O){a_smi}"
        reg.add(
            f"dansyl_{a_slug}",
            a_title,
            smi,
            category="labware-assays",
            palette="sage_teal",
            tags=["fluorophore", "dansyl", "solvatochromic", a_slug],
            ontology=["chemistry", "chemical_biology", "fluorophore", "dansyl"],
            limit=goal,
        )

    # Pyrene, Perylene, Acridine/Acridone, Squaraine, Porphyrin-core (~120)
    polycyclic_cores: List[Tuple[str, str, str, str]] = [
        ("pyrene_1", "1-Substituted Pyrene", "c1cc2ccc3cccc4ccc(c1)c2c34", "slate_blue"),
        ("pyrene_butyryl", "Pyrenebutyryl", "c1cc2ccc3ccc({R})c4ccc(c1)c2c34", "slate_blue"),
        ("acridone_n", "N-Substituted Acridone", "O=c1c2ccccc2n({R})c2ccccc12", "muted_ochre"),
        ("acridine_9", "9-Substituted Acridine", "c1ccc2c({R})c3ccccc3nc2c1", "muted_ochre"),
        ("perylene_monoimide", "Perylene Monoimide", "O=C1c2ccc3c4cccc5cccc(c6ccc(c2c36)C(=O)N1{R})c45", "terracotta"),
        ("squaraine_anilinyl", "Diphenylamino Squaraine", "CN(C)c1ccc(C2=C([O-])C(=C2=O)c2ccc(N(C){R})cc2)cc1", "dusty_plum"),
        ("porphyrin_meso", "meso-Substituted Porphyrin Core", "c1cc2cc3ccc([nH]3)cc3ccc(n3)cc3ccc([nH]3)c({R})c1n2", "terracotta"),
    ]
    poly_r_acyl = [
        ("butyric_acid", "Butyric Acid", "CCCC(=O)O"),
        ("butyryl_nhs", "Butyryl NHS Ester", "CCCC(=O)ON8C(=O)CCC8=O"),
        ("butyryl_maleimide", "Butyryl Maleimide", "CCCC(=O)NCCN8C(=O)C=CC8=O"),
        ("butyryl_azide", "Butyryl Azide", "CCCC(=O)NCCN=[N+]=[N-]"),
        ("butyryl_alkyne", "Butyryl Propargylamide", "CCCC(=O)NCC#C"),
        ("butyryl_hydrazide", "Butyryl Hydrazide", "CCCC(=O)NN"),
        ("methyl_maleimide", "Methylmaleimide", "CN8C(=O)C=CC8=O"),
        ("methyl_iodoacetamide", "Methyliodoacetamide", "CNC(=O)CI"),
        ("methyl_azide", "Azidomethyl", "CN=[N+]=[N-]"),
        ("methyl_amine", "Aminomethyl", "CN"),
        ("carboxyl", "Carboxylic Acid", "C(=O)O"),
        ("nhs_ester", "NHS Ester", "C(=O)ON8C(=O)CCC8=O"),
        ("sulfonate", "Sulfonate", "S(=O)(=O)[O-]"),
        ("ethynyl", "Ethynyl", "C#C"),
        ("peg2_azide", "PEG2-Azide", "CCOCCOCCN=[N+]=[N-]"),
        ("peg2_acid", "PEG2-Carboxylic Acid", "CCOCCOCCC(=O)O"),
    ]
    for p_slug, p_title, p_tmpl, pal in polycyclic_cores:
        if "{R}" not in p_tmpl:
            reg.add(
                f"polycyclic_{p_slug}",
                p_title,
                p_tmpl,
                category="labware-assays",
                palette=pal,
                tags=["fluorophore", "polycyclic", p_slug],
                ontology=["chemistry", "chemical_biology", "fluorophore", "polycyclic"],
                limit=goal,
            )
            continue
        for r_slug, r_title, r_smi in poly_r_acyl:
            if p_slug in ("acridone_n", "perylene_monoimide", "squaraine_anilinyl") and r_slug in ("sulfonate", "ethynyl"):
                continue
            smi = p_tmpl.format(R=r_smi)
            reg.add(
                f"polycyclic_{p_slug}_{r_slug}",
                f"{p_title} {r_title}",
                smi,
                category="labware-assays",
                palette=pal,
                tags=["fluorophore", "polycyclic", p_slug, r_slug],
                ontology=["chemistry", "chemical_biology", "fluorophore", "polycyclic"],
                limit=goal,
            )

    # --- 1F. Bioluminescence, FP Chromophores & Chemical Biology Sensors (~220+) ---
    # Fill up to exact target = 1,500 with curated bioluminescence, FP chromophores, and analyte sensors
    biolum_cores: List[Tuple[str, str, str, str]] = [
        ("d_luciferin", "D-Luciferin", "O=C(O)[C@@H]1CSC(=N1)c1nc2ccc(O)cc2s1", "muted_ochre"),
        ("aminoluciferin", "D-Aminoluciferin", "O=C(O)[C@@H]1CSC(=N1)c1nc2ccc(N)cc2s1", "muted_ochre"),
        ("cyclic_aminoluciferin", "Cyclic Aminoluciferin", "O=C(O)[C@@H]1CSC(=N1)c1nc2cc3CCCNc3cc2s1", "muted_ochre"),
        ("oxyluciferin", "Oxyluciferin", "Oc1ccc2nc(C3=NC(=O)CS3)sc2c1", "muted_ochre"),
        ("coelenterazine_core", "Coelenterazine Core", "Oc1ccc(Cc2cn3c(n2)c(=O)n(Cc2ccccc2)c(c2ccc(O)cc2)n3)cc1", "slate_blue"),
        ("furimazine_core", "Imidazopyrazinone Furyl Bioluminescent Core", "O=c1[nH]c(-c2ccccc2)cn2c(Cc3ccco3)nc(Cc3ccccc3)c12", "slate_blue"),
        ("gfp_phbi", "GFP Chromophore (p-HBI)", "CN1C(=O)/C(=C/c2ccc(O)cc2)N=C1C", "sage_teal"),
        ("bfp_chromophore", "BFP Histidine Chromophore", "CN1C(=O)/C(=C/c2c[nH]cn2)N=C1C", "slate_blue"),
        ("cfp_chromophore", "CFP Indole Chromophore", "CN1C(=O)/C(=C/c2c[nH]c3ccccc23)N=C1C", "sage_teal"),
        ("rfp_dsred_core", "RFP Acylimine Chromophore Core", "CN1C(=O)/C(=C/c2ccc(O)cc2)N=C1/C=N/C(=O)C", "terracotta"),
        ("kaede_chromophore", "Photoconvertible Styryl-Imidazolinone Chromophore", "CN1C(=O)/C(=C/c2ccc(O)cc2)N=C1/C=C/c1c[nH]cn1", "terracotta"),
        ("bapta_core", "BAPTA Calcium Sensor Core", "O=C(O)CN(CC(=O)O)c1ccccc1OCCOc1ccccc1N(CC(=O)O)CC(=O)O", "slate_blue"),
        ("fura_core", "Benzofuran-BAPTA Ratiometric Ca2+ Sensor Core", "O=C(O)CN(CC(=O)O)c1cc2oc(C(=O)O)cc2cc1OCCOc1ccccc1N(CC(=O)O)CC(=O)O", "sage_teal"),
        ("fluo_bapta_xanthene", "BAPTA-Xanthene Calcium Sensor Core", "O=C(O)CN(CC(=O)O)c1ccc(c2c3ccc(O)cc3oc3cc(=O)ccc23)cc1OCCOc1ccccc1N(CC(=O)O)CC(=O)O", "sage_teal"),
        ("snarf_core", "Seminaphthorhodafluor pH Sensor Core", "CN(C)c1ccc2c(c1)Oc1cc3ccc(O)cc3cc1C21OC(=O)c2ccccc12", "terracotta"),
    ]
    for b_slug, b_title, b_smi, pal in biolum_cores:
        reg.add(
            f"biosensor_{b_slug}",
            b_title,
            b_smi,
            category="proteins-molecules",
            palette=pal,
            tags=["bioluminescence", "chromophore", "sensor", b_slug],
            ontology=["chemistry", "chemical_biology", "bioluminescence_sensor", b_slug],
            limit=goal,
        )

    # Systematic analyte sensors: ROS (boronate), NO (o-phenylenediamine), H2S (aryl azide),
    # GSH (2,4-dinitrobenzenesulfonyl), Viscosity (molecular rotor), Organelle-targeted (TPP/morpholine)
    luciferin_cages = [
        ("methyl", "O-Methyl", "OC"),
        ("ethyl", "O-Ethyl", "OCC"),
        ("acetate", "O-Acetyl", "OC(=O)C"),
        ("phosphate", "O-Phosphoryl", "OP(=O)(O)O"),
        ("sulfate", "O-Sulfo", "OS(=O)(=O)[O-]"),
        ("boronate_h2o2", "Arylboronate H2O2 Sensor", "OCc6ccc(B(O)O)cc6"),
        ("azidobenzyl_h2s", "4-Azidobenzyl H2S Sensor", "OCc6ccc(N=[N+]=[N-])cc6"),
        ("dnbs_gsh", "2,4-Dinitrobenzenesulfonyl GSH Sensor", "OS(=O)(=O)c2ccc([N+](=O)[O-])cc2[N+](=O)[O-]"),
        ("allyl_pd", "O-Allyl Palladium Sensor", "OCC=C"),
        ("propargyl", "O-Propargyl", "OCC#C"),
        ("glycinamide", "N-Glycyl Aminoluciferin", "NC(=O)CN"),
        ("alaninamide", "N-Alanyl Aminoluciferin", "NC(=O)[C@@H](N)C"),
        ("valinamide", "N-Valyl Aminoluciferin", "NC(=O)[C@@H](N)C(C)C"),
        ("leucinamide", "N-Leucyl Aminoluciferin", "NC(=O)[C@@H](N)CC(C)C"),
        ("acetyl_amino", "N-Acetyl Aminoluciferin", "NC(=O)C"),
        ("nitrobenzyl_hypoxia", "4-Nitrobenzyl Hypoxia Sensor", "OCc6ccc([N+](=O)[O-])cc6"),
    ]
    for c_slug, c_title, c_smi in luciferin_cages:
        smi = f"O=C(O)[C@@H]1CSC(=N1)c1nc2ccc({c_smi})cc2s1"
        reg.add(
            f"luciferin_probe_{c_slug}",
            f"Luciferin {c_title} Bioluminescent Probe",
            smi,
            category="proteins-molecules",
            palette="muted_ochre",
            tags=["bioluminescence", "luciferin", "caged_probe", c_slug],
            ontology=["chemistry", "chemical_biology", "bioluminescence", "luciferin"],
            limit=goal,
        )

    # GFP / p-HBI Chromophore analogs (substituents on phenyl ring + N-substituent)
    hbi_aryl = [
        ("4oh", "4-Hydroxyphenyl", "c2ccc(O)cc2"),
        ("4ome", "4-Methoxyphenyl", "c2ccc(OC)cc2"),
        ("4nme2", "4-Dimethylaminophenyl", "c2ccc(N(C)C)cc2"),
        ("35df_4oh", "3,5-Difluoro-4-hydroxyphenyl", "c2cc(F)c(O)c(F)c2"),
        ("35dcl_4oh", "3,5-Dichloro-4-hydroxyphenyl", "c2cc(Cl)c(O)c(Cl)c2"),
        ("35dme_4oh", "3,5-Dimethyl-4-hydroxyphenyl", "c2cc(C)c(O)c(C)c2"),
        ("3ome_4oh", "3-Methoxy-4-hydroxyphenyl", "c2ccc(O)c(OC)c2"),
        ("4boronate", "4-Boronophenyl ROS Sensor", "c2ccc(B(O)O)cc2"),
        ("4azido", "4-Azidophenyl H2S Sensor", "c2ccc(N=[N+]=[N-])cc2"),
        ("34diamino", "3,4-Diaminophenyl NO Sensor", "c2ccc(N)c(N)c2"),
    ]
    hbi_n = [
        ("me", "N-Methyl", "C"),
        ("et", "N-Ethyl", "CC"),
        ("hydroxyethyl", "N-Hydroxyethyl", "CCO"),
        ("carboxyethyl", "N-Carboxyethyl", "CCC(=O)O"),
        ("azidoethyl", "N-Azidoethyl", "[N-]=[N+]=NCC"),
        ("propargyl", "N-Propargyl", "CC#C"),
        ("morpholinoethyl", "N-Morpholinoethyl", "CCN3CCOCC3"),
    ]
    for a_slug, a_title, a_smi in hbi_aryl:
        for n_slug, n_title, n_smi in hbi_n:
            smi = f"{n_smi}N1C(=O)/C(=C/{a_smi})N=C1C"
            reg.add(
                f"fp_chromophore_{a_slug}_{n_slug}",
                f"Imidazolinone Chromophore {a_title} {n_title}",
                smi,
                category="proteins-molecules",
                palette="sage_teal",
                tags=["fluorophore", "fp_chromophore", "imidazolinone", a_slug, n_slug],
                ontology=["chemistry", "chemical_biology", "fluorophore", "fp_chromophore"],
                limit=goal,
            )

    # Molecular rotors (viscosity sensors) & analyte-responsive coumarin/naphthalimide/xanthene sensors
    rotor_donors = [
        ("dman", "4-Dimethylaminophenyl", "CN(C)c1ccc({A})cc1"),
        ("dean", "4-Diethylaminophenyl", "CCN(CC)c1ccc({A})cc1"),
        ("julolidine", "Julolidine", "C1CCc2cc({A})cc3c2N(CCC3)C1"),
        ("morpholino_ph", "4-Morpholinophenyl", "O1CCN(c2ccc({A})cc2)CC1"),
        ("piperidino_ph", "4-Piperidinophenyl", "C1CCN(c2ccc({A})cc2)CC1"),
        ("carbazole", "N-Ethylcarbazole", "CCn1c2ccccc2c2cc({A})ccc21"),
        ("phenothiazine", "N-Ethylphenothiazine", "CCn1c2ccccc2sc2cc({A})ccc21"),
        ("dman_naphth", "6-Dimethylaminonaphthyl", "CN(C)c1ccc2cc({A})ccc2c1"),
    ]
    rotor_acceptors = [
        ("dcv", "Dicyanovinyl", "C=C(C#N)C#N"),
        ("cyanoacetate_me", "Methyl Cyanoacrylate", "C=C(C#N)C(=O)OC"),
        ("cyanoacetate_et", "Ethyl Cyanoacrylate", "C=C(C#N)C(=O)OCC"),
        ("cyanoacetate_acid", "Cyanoacrylic Acid", "C=C(C#N)C(=O)O"),
        ("cyanoacetate_nhs", "Cyanoacryloyl NHS Ester", "C=C(C#N)C(=O)ON4C(=O)CCC4=O"),
        ("cyanoacetate_azide", "Cyanoacryloyl Azide", "C=C(C#N)C(=O)NCCN=[N+]=[N-]"),
        ("cyanoacetate_alkyne", "Cyanoacryloyl Alkyne", "C=C(C#N)C(=O)NCC#C"),
        ("indandione", "1,3-Indandione", "C=C4C(=O)c5ccccc5C4=O"),
        ("rhodanine", "Rhodanine", "C=C4SC(=S)NC4=O"),
        ("barbiturate", "Dimethylbarbiturate", "C=C4C(=O)N(C)C(=O)N(C)C4=O"),
        ("pyridinium_me", "N-Methylpyridinium Vinyl", "C=Cc4cc[n+](C)cc4"),
        ("quinolinium_me", "N-Methylquinolinium Vinyl", "C=Cc4cc[n+](C)c5ccccc45"),
    ]
    for d_slug, d_title, d_tmpl in rotor_donors:
        for a_slug, a_title, a_smi in rotor_acceptors:
            smi = d_tmpl.format(A=a_smi)
            reg.add(
                f"rotor_{d_slug}_{a_slug}",
                f"{d_title} {a_title} Viscosity Rotor",
                smi,
                category="labware-assays",
                palette="dusty_plum",
                tags=["fluorophore", "molecular_rotor", "viscosity_sensor", d_slug, a_slug],
                ontology=["chemistry", "chemical_biology", "sensor", "viscosity"],
                limit=goal,
            )

    # Analyte-specific fluorescent sensors (ROS, NO, H2S, GSH, Hypoxia, Zn2+, pH) to top off Section 1
    sensor_scaffolds = [
        ("umbelliferone", "7-Hydroxycoumarin", "Cc1cc(=O)oc2cc({G})ccc12", "sage_teal"),
        ("amc", "7-Aminocoumarin", "Cc1cc(=O)oc2cc(N{G})ccc12", "slate_blue"),
        ("naphthalimide", "1,8-Naphthalimide", "CCCCN1C(=O)c2cccc3ccc({G})c(c23)C1=O", "muted_ochre"),
        ("resorufin", "Resorufin", "O=c1ccc2nc3ccc({G})cc3oc2c1", "terracotta"),
        ("fluorescein", "Fluorescein", "O=C1OC2(c3ccccc13)c1ccc(O)cc1Oc1cc({G})ccc12", "sage_teal"),
    ]
    sensor_triggers = [
        ("h2o2_boronate", "Arylboronate H2O2 Sensor", "OCc5ccc(B(O)O)cc5"),
        ("h2o2_pinacol", "Pinacol Boronate H2O2 Sensor", "OCc5ccc(B5OC(C)(C)C(C)(C)O5)cc5"),
        ("h2s_azidobenzyl", "4-Azidobenzyl H2S Sensor", "OCc5ccc(N=[N+]=[N-])cc5"),
        ("gsh_dnbs", "2,4-Dinitrobenzenesulfonyl GSH Sensor", "OS(=O)(=O)c5ccc([N+](=O)[O-])cc5[N+](=O)[O-]"),
        ("hypoxia_nitrobenzyl", "4-Nitrobenzyl Nitroreductase Sensor", "OCc5ccc([N+](=O)[O-])cc5"),
        ("hypoxia_nitrofuran", "5-Nitrofurfuryl Hypoxia Sensor", "OCc5ccc([N+](=O)[O-])o5"),
        ("no_diaminophenyl", "3,4-Diaminophenyl NO Sensor", "OCc5ccc(N)c(N)c5"),
        ("zn_dpa", "Dipicolylamine Zn2+ Sensor", "OCCN(Cc5ccccn5)Cc5ccccn5"),
        ("ph_morpholine", "Morpholinoethyl pH/Lysosome Sensor", "OCCN5CCOCC5"),
        ("mito_tpp_propyl", "Triphenylphosphonium Mitochondria Probe", "OCCC[P+](c5ccccc5)(c5ccccc5)c5ccccc5"),
        ("hocl_thiocarbamate", "Dimethylthiocarbamate HOCl Sensor", "OC(=S)N(C)C"),
        ("onoo_ketone", "Trifluoromethylketone Peroxynitrite Sensor", "OCC(=O)C(F)(F)F"),
        ("esterase_am", "Acetoxymethyl Esterase Probe", "OCOC(=O)C"),
        ("beta_gal_trigger", "Pyranosyl Glycosidase Sensor", "OC5OC(CO)C(O)C(O)C5O"),
    ]
    for s_slug, s_title, s_tmpl, pal in sensor_scaffolds:
        for t_slug, t_title, t_smi in sensor_triggers:
            if s_slug == "amc" and t_smi.startswith("O"):
                # Attach via carbamate/amide on AMC amino group
                smi = s_tmpl.format(G="C(=O)" + t_smi)
            else:
                smi = s_tmpl.format(G=t_smi)
            reg.add(
                f"sensor_{s_slug}_{t_slug}",
                f"{s_title} {t_title}",
                smi,
                category="labware-assays",
                palette=pal,
                tags=["fluorophore", "biosensor", s_slug, t_slug],
                ontology=["chemistry", "chemical_biology", "sensor", t_slug],
                limit=goal,
            )

    # Additional BAPTA & aza-BODIPY / squaraine sensors if still under 1,500
    bapta_subs = [
        ("f2", "5,5'-Difluoro-BAPTA", "F", "F"),
        ("br2", "5,5'-Dibromo-BAPTA", "Br", "Br"),
        ("me2", "5,5'-Dimethyl-BAPTA", "C", "C"),
        ("cl2", "5,5'-Dichloro-BAPTA", "Cl", "Cl"),
        ("ome2", "5,5'-Dimethoxy-BAPTA", "OC", "OC"),
        ("no2", "5-Nitro-BAPTA", "[N+](=O)[O-]", "H"),
        ("f_me", "5-Fluoro-5'-Methyl-BAPTA", "F", "C"),
        ("am_ester", "BAPTA-AM Core", "H", "H"),
    ]
    for b_slug, b_title, s1, s2 in bapta_subs:
        if b_slug == "am_ester":
            smi = "CC(=O)OCOC(=O)CN(CC(=O)OCOC(=O)C)c1ccccc1OCCOc1ccccc1N(CC(=O)OCOC(=O)C)CC(=O)OCOC(=O)C"
        else:
            p1 = "" if s1 == "H" else f"({s1})"
            p2 = "" if s2 == "H" else f"({s2})"
            smi = f"O=C(O)CN(CC(=O)O)c1cc{p1}ccc1OCCOc1ccc{p2}cc1N(CC(=O)O)CC(=O)O"
        reg.add(
            f"bapta_{b_slug}",
            f"{b_title} Calcium Chelator Sensor",
            smi,
            category="labware-assays",
            palette="slate_blue",
            tags=["biosensor", "calcium", "bapta", b_slug],
            ontology=["chemistry", "chemical_biology", "sensor", "calcium"],
            limit=goal,
        )

    assert len(reg.records) == goal, f"Section 1 expected {goal}, got {len(reg.records)}"


# ===========================================================================
# SECTION 2: Bioconjugation Crosslinkers, PEG Spacers & ADC Linkers (Target = 1,400)
# ===========================================================================

def build_section_2_crosslinkers(reg: ProbeRegistry, target: int = 1400) -> None:
    start_n = len(reg.records)
    goal = start_n + target

    # --- 2A. Homobifunctional Crosslinkers (~360) ---
    homo_handles: List[Tuple[str, str, str, str]] = [
        ("nhs", "Bis-NHS Ester", "O=C1CCC(=O)N1OC(=O)", "C(=O)ON2C(=O)CCC2=O"),
        ("sulfo_nhs", "Bis-Sulfo-NHS Ester", "O=C1CC(S(=O)(=O)[O-])C(=O)N1OC(=O)", "C(=O)ON2C(=O)CC(S(=O)(=O)[O-])C2=O"),
        ("tfp", "Bis-TFP Ester", "Fc1cc(F)c(F)c(F)c1OC(=O)", "C(=O)Oc2c(F)c(F)cc(F)c2F"),
        ("pfp", "Bis-PFP Ester", "Fc1c(F)c(F)c(F)c(F)c1OC(=O)", "C(=O)Oc2c(F)c(F)c(F)c(F)c2F"),
        ("maleimide", "Bis-Maleimide", "O=C1C=CC(=O)N1", "N2C(=O)C=CC2=O"),
        ("iodoacetamide", "Bis-Iodoacetamide", "ICC(=O)N", "NC(=O)CI"),
        ("bromoacetamide", "Bis-Bromoacetamide", "BrCC(=O)N", "NC(=O)CBr"),
        ("pyridyldithiol", "Bis-Pyridyldithiol", "c1ccncc1SS", "SSc2ccccn2"),
        ("hydrazide", "Bis-Hydrazide", "NNC(=O)", "C(=O)NN"),
        ("alkoxyamine", "Bis-Alkoxyamine", "NO", "ON"),
        ("azide", "Bis-Azide", "[N-]=[N+]=N", "N=[N+]=[N-]"),
        ("alkyne", "Bis-Alkyne", "C#C", "C#C"),
        ("tetrazine", "Bis-Methyltetrazine", "Cc1nnc(nn1)c1ccc(cc1)C(=O)N", "NC(=O)c2ccc(cc2)c2nnc(C)nn2"),
        ("amine", "Diamine", "N", "N"),
        ("thiol", "Dithiol", "S", "S"),
        ("acid", "Dicarboxylic Acid", "O=C(O)", "C(=O)O"),
        ("aldehyde", "Dialdehyde", "O=C", "C=O"),
        ("epoxide", "Bis-Epoxide", "C1OC1", "C2CO2"),
        ("isothiocyanate", "Bis-Isothiocyanate", "S=C=N", "N=C=S"),
        ("vinyl_sulfone", "Bis-Vinyl Sulfone", "C=CS(=O)(=O)", "S(=O)(=O)C=C"),
    ]
    all_bridges = BRIDGES_ALKYL + BRIDGES_PEG + BRIDGES_RIGID
    for h_slug, h_title, l_smi, r_smi in homo_handles:
        for b_slug, b_title, b_smi in all_bridges:
            if len(reg.records) >= start_n + 360:
                break
            smi = f"{l_smi}{b_smi}{r_smi}"
            reg.add(
                f"xlink_homo_{h_slug}_{b_slug}",
                f"{h_title} {b_title} Crosslinker",
                smi,
                category="labware-assays",
                palette="slate_blue",
                tags=["crosslinker", "homobifunctional", h_slug, b_slug],
                ontology=["chemistry", "chemical_biology", "crosslinker", "homobifunctional"],
                limit=goal,
            )

    # --- 2B. Heterobifunctional Crosslinkers (~600) ---
    hetero_left = LEFT_HANDLES_ALKYL[:16]
    hetero_right = [
        ("maleimide", "Maleimide", "N4C(=O)C=CC4=O"),
        ("nhs_ester", "NHS Ester", "C(=O)ON4C(=O)CCC4=O"),
        ("azide", "Azide", "N=[N+]=[N-]"),
        ("alkyne", "Alkyne", "C#C"),
        ("tetrazine", "Methyltetrazine", "NC(=O)c4ccc(cc4)c4nnc(C)nn4"),
        ("tco_carbamate", "TCO Carbamate", "NC(=O)OC4CC/C=C/CCC4"),
        ("pyridyldithiol", "Pyridyldithiol", "SSc4ccccn4"),
        ("iodoacetamide", "Iodoacetamide", "NC(=O)CI"),
        ("hydrazide", "Hydrazide", "C(=O)NN"),
        ("alkoxyamine", "Alkoxyamine", "ON"),
        ("amine", "Amine", "N"),
        ("thiol", "Thiol", "S"),
        ("acid", "Carboxylic Acid", "C(=O)O"),
        ("tfp_ester", "TFP Ester", "C(=O)Oc4c(F)c(F)cc(F)c4F"),
        ("pfp_ester", "PFP Ester", "C(=O)Oc4c(F)c(F)c(F)c(F)c4F"),
        ("sulfo_nhs_ester", "Sulfo-NHS Ester", "C(=O)ON4C(=O)CC(S(=O)(=O)[O-])C4=O"),
    ]
    hetero_bridges = [
        ("c2", "C2", "CC"),
        ("c3", "C3", "CCC"),
        ("c4", "C4", "CCCC"),
        ("c6", "C6", "CCCCCC"),
        ("peg1", "PEG1", "CCOCC"),
        ("peg2", "PEG2", "CCOCCOCC"),
        ("peg3", "PEG3", "CCOCCOCCOCC"),
        ("peg4", "PEG4", "CCOCCOCCOCCOCC"),
        ("peg6", "PEG6", "CCOCCOCCOCCOCCOCCOCC"),
        ("chx14", "1,4-Cyclohexylene", "CC3CCC(CC3)C"),
        ("ph14", "1,4-Phenylene", "Cc3ccc(cc3)C"),
        ("pipz", "Piperazine", "CCN3CCN(CC3)CC"),
    ]
    seen_pairs: set[Tuple[str, str, str]] = set()
    for l_slug, l_title, l_smi in hetero_left:
        for r_slug, r_title, r_smi in hetero_right:
            if l_slug == r_slug:
                continue
            pair_key = (min(l_slug, r_slug), max(l_slug, r_slug))
            for b_slug, b_title, b_smi in hetero_bridges:
                if len(reg.records) >= start_n + 960:
                    break
                if (pair_key[0], pair_key[1], b_slug) in seen_pairs:
                    continue
                seen_pairs.add((pair_key[0], pair_key[1], b_slug))
                smi = f"{l_smi}{b_smi}{r_smi}"
                pal = "sage_teal" if b_slug.startswith("peg") else "slate_blue"
                reg.add(
                    f"xlink_het_{l_slug}_{b_slug}_{r_slug}",
                    f"{l_title}-{b_title}-{r_title} Crosslinker",
                    smi,
                    category="labware-assays",
                    palette=pal,
                    tags=["crosslinker", "heterobifunctional", l_slug, r_slug, b_slug],
                    ontology=["chemistry", "chemical_biology", "crosslinker", "heterobifunctional"],
                    limit=goal,
                )

    # --- 2C. Cleavable & ADC Linkers (~440) ---
    # Disulfide (sterically hindered 0/1/2 Me), Hydrazone, Acetal, Silyl-ether,
    # Photocleavable o-nitrobenzyl & coumarin-methyl, Protease-cleavable Val-Cit / Val-Ala / Phe-Lys / GGFG-PABC
    cleavable_cores: List[Tuple[str, str, str, str]] = [
        ("ss_unhindered", "Disulfide Cleavable", "CCSSCC", "muted_ochre"),
        ("ss_monomethyl", "Mono-Methyl Hindered Disulfide", "CC(C)SSCC", "muted_ochre"),
        ("ss_dimethyl", "gem-Dimethyl Hindered Disulfide", "CC(C)(C)SSCC", "muted_ochre"),
        ("ss_tetrameth", "Tetramethyl Hindered Disulfide", "CC(C)(C)SSC(C)(C)C", "muted_ochre"),
        ("ss_peg1", "PEG1-Disulfide Cleavable", "CCOCCSSCCOCC", "muted_ochre"),
        ("ss_peg2", "PEG2-Disulfide Cleavable", "CCOCCOCCSSCCOCCOCC", "muted_ochre"),
        ("hydrazone_me", "Acid-Labile Methyl Hydrazone", "CC(=NNC(=O)CC)C", "terracotta"),
        ("hydrazone_ph", "Acid-Labile Benzoyl Hydrazone", "Cc3ccc(cc3)C(=NNC(=O)CC)C", "terracotta"),
        ("acetal_dm", "Acid-Labile Dimethyl Ketal", "CCOC(C)(C)OCC", "terracotta"),
        ("acetal_chx", "Acid-Labile Cyclohexyl Ketal", "CCOC3(CCCCC3)OCC", "terracotta"),
        ("silyl_dime", "Acid-Labile Dimethylsilyl Ether", "CCO[Si](C)(C)OCC", "terracotta"),
        ("silyl_dipr", "Acid-Labile Diisopropylsilyl Ether", "CCO[Si](C(C)C)(C(C)C)OCC", "terracotta"),
        ("photo_onb", "Photocleavable o-Nitrobenzyl Carbamate", "Cc3cc(OC)c(OC)cc3C(C)OC(=O)NCC", "dusty_plum"),
        ("photo_onb_simple", "Photocleavable 2-Nitrobenzyl Ether", "Cc3ccc(cc3[N+](=O)[O-])COC(=O)CC", "dusty_plum"),
        ("photo_coumarin", "Photocleavable 7-Diethylaminocoumarin-4-ylmethyl", "CCN(CC)c3ccc4c(c3)oc(=O)cc4COC(=O)NCC", "dusty_plum"),
        ("pyrophosphate", "Pyrophosphate Diester ADC Linker", "CCOP(=O)(O)OP(=O)(O)OCC", "slate_blue"),
        ("beta_glucuronide", "Beta-Glucuronide Cleavable Linker", "CCc3ccc(OC4OC(C(=O)O)C(O)C(O)C4O)c(c3)COC(=O)NCC", "sage_teal"),
    ]
    # Note: fix photo_onb to include [N+](=O)[O-]!
    cleavable_cores[12] = (
        "photo_onb",
        "Photocleavable Dimethoxy-o-Nitrobenzyl Carbamate",
        "Cc3cc(OC)c(OC)cc3([N+](=O)[O-])",  # wait: invalid 5-bond C! Let's write valid o-nitrobenzyl:
        "dusty_plum",
    )
    cleavable_cores[12] = (
        "photo_onb",
        "Photocleavable Dimethoxy-o-Nitrobenzyl Carbamate",
        "CCOc3cc([N+](=O)[O-])c(C(C)OC(=O)NCC)cc3OC",
        "dusty_plum",
    )
    cleavable_left = [
        ("maleimide", "Maleimide", "O=C1C=CC(=O)N1"),
        ("mc", "Maleimidocaproyl", "O=C1C=CC(=O)N1CCCCCC(=O)N"),
        ("nhs", "NHS Ester", "O=C1CCC(=O)N1OC(=O)"),
        ("azide", "Azide", "[N-]=[N+]=N"),
        ("alkyne", "Alkyne", "C#C"),
        ("amine", "Amine", "N"),
        ("acid", "Carboxylic Acid", "O=C(O)"),
        ("bromoacetamide", "Bromoacetamide", "BrCC(=O)N"),
        ("tetrazine", "Methyltetrazine", "Cc1nnc(nn1)c1ccc(cc1)C(=O)N"),
        ("pyridyldithiol", "Pyridyldithiol", "c1ccncc1SS"),
    ]
    cleavable_right = [
        ("nhs", "NHS Ester", "C(=O)ON5C(=O)CCC5=O"),
        ("pnp_carbonate", "p-Nitrophenyl Carbonate", "OC(=O)Oc5ccc([N+](=O)[O-])cc5"),
        ("amine", "Amine", "N"),
        ("acid", "Carboxylic Acid", "C(=O)O"),
        ("azide", "Azide", "N=[N+]=[N-]"),
        ("alkyne", "Alkyne", "C#C"),
        ("maleimide", "Maleimide", "N5C(=O)C=CC5=O"),
        ("hydroxyl", "Hydroxyl", "O"),
    ]
    for c_slug, c_title, c_smi, pal in cleavable_cores:
        for l_slug, l_title, l_smi in cleavable_left:
            for r_slug, r_title, r_smi in cleavable_right:
                if len(reg.records) >= start_n + 1240:
                    break
                if c_slug == "photo_coumarin":
                    # photo_coumarin already has left diethylamino end, only vary right end
                    if l_slug != "amine":
                        continue
                    smi = f"{c_smi}{r_smi}"
                    title = f"{c_title}-{r_title} Linker"
                else:
                    smi = f"{l_smi}{c_smi}{r_smi}"
                    title = f"{l_title}-{c_title}-{r_title} Linker"
                reg.add(
                    f"adc_clv_{c_slug}_{l_slug}_{r_slug}",
                    title,
                    smi,
                    category="labware-assays",
                    palette=pal,
                    tags=["adc_linker", "cleavable_linker", c_slug, l_slug, r_slug],
                    ontology=["chemistry", "chemical_biology", "adc_linker", c_slug],
                    limit=goal,
                )

    # Protease-cleavable peptide-PABC ADC Linkers (Val-Cit, Val-Ala, Phe-Lys, Ala-Ala, Gly-Gly-Phe-Gly)
    peptide_cores = [
        ("val_cit_pabc", "Val-Cit-PABC", "C(=O)[C@H](C(C)C)NC(=O)[C@H](CCCNC(N)=O)NC(=O)c4ccc(cc4)COC(=O)"),
        ("val_ala_pabc", "Val-Ala-PABC", "C(=O)[C@H](C(C)C)NC(=O)[C@H](C)NC(=O)c4ccc(cc4)COC(=O)"),
        ("phe_lys_pabc", "Phe-Lys-PABC", "C(=O)[C@H](Cc4ccccc4)NC(=O)[C@H](CCCCN)NC(=O)c4ccc(cc4)COC(=O)"),
        ("ala_ala_pabc", "Ala-Ala-PABC", "C(=O)[C@H](C)NC(=O)[C@H](C)NC(=O)c4ccc(cc4)COC(=O)"),
        ("val_lys_pabc", "Val-Lys-PABC", "C(=O)[C@H](C(C)C)NC(=O)[C@H](CCCCN)NC(=O)c4ccc(cc4)COC(=O)"),
        ("ggfg_core", "Gly-Gly-Phe-Gly", "C(=O)NCC(=O)NCC(=O)N[C@@H](Cc4ccccc4)C(=O)NCC(=O)OC"),
        ("val_cit_amide", "Val-Cit", "C(=O)[C@H](C(C)C)NC(=O)[C@H](CCCNC(N)=O)NC(=O)"),
        ("val_ala_amide", "Val-Ala", "C(=O)[C@H](C(C)C)NC(=O)[C@H](C)NC(=O)"),
    ]
    # Note: Let's make sure the N-terminus is on the left (`N[C@@H]...`) so acyl-left attaches cleanly to N!
    peptide_cores = [
        ("val_cit_pabc", "Val-Cit-PABC", "N[C@@H](C(C)C)C(=O)N[C@@H](CCCNC(N)=O)C(=O)Nc4ccc(COC(=O){R})cc4"),
        ("val_ala_pabc", "Val-Ala-PABC", "N[C@@H](C(C)C)C(=O)N[C@@H](C)C(=O)Nc4ccc(COC(=O){R})cc4"),
        ("phe_lys_pabc", "Phe-Lys-PABC", "N[C@@H](Cc4ccccc4)C(=O)N[C@@H](CCCCN)C(=O)Nc4ccc(COC(=O){R})cc4"),
        ("ala_ala_pabc", "Ala-Ala-PABC", "N[C@@H](C)C(=O)N[C@@H](C)C(=O)Nc4ccc(COC(=O){R})cc4"),
        ("val_lys_pabc", "Val-Lys-PABC", "N[C@@H](C(C)C)C(=O)N[C@@H](CCCCN)C(=O)Nc4ccc(COC(=O){R})cc4"),
        ("val_gly_pabc", "Val-Gly-PABC", "N[C@@H](C(C)C)C(=O)NCC(=O)Nc4ccc(COC(=O){R})cc4"),
        ("ggfg_pabc", "Gly-Gly-Phe-Gly-PABC", "NCC(=O)NCC(=O)N[C@@H](Cc4ccccc4)C(=O)NCC(=O)Nc4ccc(COC(=O){R})cc4"),
        ("ala_ala_asn_pabc", "Ala-Ala-Asn-PABC", "N[C@@H](C)C(=O)N[C@@H](C)C(=O)N[C@@H](CC(N)=O)C(=O)Nc4ccc(COC(=O){R})cc4"),
    ]
    adc_n_caps = [
        ("mc", "Maleimidocaproyl", "O=C1C=CC(=O)N1CCCCCC(=O)"),
        ("mal_peg2", "Maleimide-PEG2", "O=C1C=CC(=O)N1CCOCCOCCC(=O)"),
        ("mal_peg4", "Maleimide-PEG4", "O=C1C=CC(=O)N1CCOCCOCCOCCOCCC(=O)"),
        ("azido_peg2", "Azido-PEG2", "[N-]=[N+]=NCCOCCOCCC(=O)"),
        ("azido_peg4", "Azido-PEG4", "[N-]=[N+]=NCCOCCOCCOCCOCCC(=O)"),
        ("alkyne_peg2", "Alkyne-PEG2", "C#CCCOCCOCCC(=O)"),
        ("bromoacetyl", "Bromoacetyl", "BrCC(=O)"),
        ("iodoacetyl", "Iodoacetyl", "ICC(=O)"),
        ("fmoc", "Fmoc", "O=C(OCC1c2ccccc2-c2ccccc12)"),
        ("boc", "Boc", "CC(C)(C)OC(=O)"),
        ("free_nh2", "Unprotected", ""),
        ("tetrazine_c4", "Methyltetrazine-C4", "Cc1nnc(nn1)c1ccc(cc1)C(=O)NCCCCC(=O)"),
    ]
    adc_c_leaves = [
        ("pnp", "p-Nitrophenyl Carbonate", "Oc5ccc([N+](=O)[O-])cc5"),
        ("nhs", "NHS Carbonate", "ON5C(=O)CCC5=O"),
        ("pfp", "PFP Carbonate", "Oc5c(F)c(F)c(F)c(F)c5F"),
        ("dmea", "Dimethylethylenediamine Spacer", "N(C)CCN(C)"),
        ("propargylamine", "Propargyl Carbamate", "NCC#C"),
        ("azidoethylamine", "Azidoethyl Carbamate", "NCCN=[N+]=[N-]"),
        ("benzylamine", "Benzyl Carbamate", "NCc5ccccc5"),
    ]
    for p_slug, p_title, p_tmpl in peptide_cores:
        for cap_slug, cap_title, cap_smi in adc_n_caps:
            for lv_slug, lv_title, lv_smi in adc_c_leaves:
                if len(reg.records) >= goal:
                    break
                smi = cap_smi + p_tmpl.format(R=lv_smi)
                reg.add(
                    f"adc_pep_{cap_slug}_{p_slug}_{lv_slug}",
                    f"{cap_title}-{p_title}-{lv_title} ADC Linker",
                    smi,
                    category="labware-assays",
                    palette="dusty_plum",
                    tags=["adc_linker", "protease_cleavable", p_slug, cap_slug, lv_slug],
                    ontology=["chemistry", "chemical_biology", "adc_linker", "peptide_cleavable"],
                    limit=goal,
                )

    assert len(reg.records) == goal, f"Section 2 expected {goal}, got {len(reg.records)}"


# ===========================================================================
# SECTION 3: Targeted Protein Degradation (PROTAC / Molecular Glue) (Target = 1,200)
# ===========================================================================

def build_section_3_protac(reg: ProbeRegistry, target: int = 1200) -> None:
    start_n = len(reg.records)
    goal = start_n + target

    # --- 3A. CRBN E3 Ligase Recruiters (~520) ---
    crbn_cores: List[Tuple[str, str, str, str]] = [
        ("pomalidomide_4nh", "Pomalidomide 4-NH", "O=C1CCC(N2C(=O)c3cccc(N{L})c3C2=O)C(=O)N1", "dusty_plum"),
        ("pomalidomide_5nh", "Pomalidomide 5-NH", "O=C1CCC(N2C(=O)c3ccc(N{L})cc3C2=O)C(=O)N1", "dusty_plum"),
        ("thalidomide_4o", "Thalidomide 4-Oxy", "O=C1CCC(N2C(=O)c3cccc(O{L})c3C2=O)C(=O)N1", "dusty_plum"),
        ("thalidomide_5o", "Thalidomide 5-Oxy", "O=C1CCC(N2C(=O)c3ccc(O{L})cc3C2=O)C(=O)N1", "dusty_plum"),
        ("lenalidomide_4nh", "Lenalidomide 4-NH", "O=C1CCC(N2Cc3c(N{L})cccc3C2=O)C(=O)N1", "slate_blue"),
        ("lenalidomide_5nh", "Lenalidomide 5-NH", "O=C1CCC(N2Cc3cc(N{L})ccc3C2=O)C(=O)N1", "slate_blue"),
        ("lenalidomide_4o", "Lenalidomide 4-Oxy", "O=C1CCC(N2Cc3c(O{L})cccc3C2=O)C(=O)N1", "slate_blue"),
        ("lenalidomide_5o", "Lenalidomide 5-Oxy", "O=C1CCC(N2Cc3cc(O{L})ccc3C2=O)C(=O)N1", "slate_blue"),
        ("thalidomide_4alkyne", "Thalidomide 4-Alkynyl", "O=C1CCC(N2C(=O)c3cccc(C#C{L})c3C2=O)C(=O)N1", "terracotta"),
        ("thalidomide_5pipz", "Thalidomide 5-Piperazinyl", "O=C1CCC(N2C(=O)c3ccc(N4CCN({L})CC4)cc3C2=O)C(=O)N1", "dusty_plum"),
        ("lenalidomide_5pipz", "Lenalidomide 5-Piperazinyl", "O=C1CCC(N2Cc3cc(N4CCN({L})CC4)ccc3C2=O)C(=O)N1", "slate_blue"),
        ("phenyl_glutarimide", "Phenyl-Glutarimide CRBN Core", "O=C1CCC(c2ccc(O{L})cc2)C(=O)N1", "muted_ochre"),
        ("dihydrouracil_crbn", "Aryl-Dihydrouracil CRBN Core", "O=C1CCN(c2ccc(O{L})cc2)C(=O)N1", "muted_ochre"),
        ("fluoro_pomalidomide_5nh", "6-Fluoro-Pomalidomide 5-NH", "O=C1CCC(N2C(=O)c3cc(F)c(N{L})cc3C2=O)C(=O)N1", "dusty_plum"),
    ]
    protac_spacers: List[Tuple[str, str, str]] = [
        ("c2", "C2", "CC"),
        ("c3", "C3", "CCC"),
        ("c4", "C4", "CCCC"),
        ("c5", "C5", "CCCCC"),
        ("c6", "C6", "CCCCCC"),
        ("c8", "C8", "CCCCCCCC"),
        ("peg1", "PEG1", "CCOCC"),
        ("peg2", "PEG2", "CCOCCOCC"),
        ("peg3", "PEG3", "CCOCCOCCOCC"),
        ("peg4", "PEG4", "CCOCCOCCOCCOCC"),
        ("peg5", "PEG5", "CCOCCOCCOCCOCCOCC"),
        ("pip_c2", "Piperidine-C2", "CC5CCN(CC5)CC"),
    ]
    protac_handles: List[Tuple[str, str, str]] = [
        ("amine", "Amine", "N"),
        ("boc_amine", "Boc-Amine", "NC(=O)OC(C)(C)C"),
        ("acid", "Carboxylic Acid", "C(=O)O"),
        ("tbu_ester", "tert-Butyl Ester", "C(=O)OC(C)(C)C"),
        ("azide", "Azide", "N=[N+]=[N-]"),
        ("alkyne", "Terminal Alkyne", "C#C"),
        ("chloride", "Chloride", "Cl"),
        ("bromide", "Bromide", "Br"),
        ("hydroxyl", "Hydroxyl", "O"),
        ("nhs_ester", "NHS Ester", "C(=O)ON6C(=O)CCC6=O"),
        ("maleimide", "Maleimide", "N6C(=O)C=CC6=O"),
        ("aldehyde", "Aldehyde", "C=O"),
    ]
    for c_slug, c_title, c_tmpl, pal in crbn_cores:
        for sp_slug, sp_title, sp_smi in protac_spacers:
            for h_slug, h_title, h_smi in protac_handles:
                if len(reg.records) >= start_n + 520:
                    break
                smi = c_tmpl.format(L=sp_smi + h_smi)
                reg.add(
                    f"protac_crbn_{c_slug}_{sp_slug}_{h_slug}",
                    f"CRBN {c_title}-{sp_title}-{h_title} PROTAC Building Block",
                    smi,
                    category="proteins-molecules",
                    palette=pal,
                    tags=["protac", "crbn", "e3_ligase", c_slug, sp_slug, h_slug],
                    ontology=["chemistry", "chemical_biology", "protac", "crbn"],
                    limit=goal,
                )

    # --- 3B. VHL E3 Ligase Recruiters (~280) ---
    vhl_cores: List[Tuple[str, str, str, str]] = [
        ("vh032_amide", "VH032 Amide-Exit", "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(=O){L})C(C)(C)C)cc1", "sage_teal"),
        ("me_vh032_amide", "Methyl-VH032 Amide-Exit", "Cc1ncsc1-c1ccc([C@H](C)NC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(=O){L})C(C)(C)C)cc1", "sage_teal"),
        ("f_vh032_amide", "Fluoro-Hydroxyproline VHL Amide-Exit", "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(=O){L})C(C)(C)F)cc1", "sage_teal"),
        ("vh032_phenol", "VH032 Phenolic-Exit", "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(=O)C)C(C)(C)C)c(O{L})c1", "terracotta"),
        ("vh032_hyp_o", "VH032 Hydroxyproline-Ether", "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O{L})CN2C(=O)[C@@H](NC(=O)C)C(C)(C)C)cc1", "slate_blue"),
        ("vh032_val_amide", "VHL Valine-Analog Amide-Exit", "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(=O){L})C(C)C)cc1", "sage_teal"),
    ]
    for v_slug, v_title, v_tmpl, pal in vhl_cores:
        for sp_slug, sp_title, sp_smi in protac_spacers[:10]:
            for h_slug, h_title, h_smi in protac_handles[:8]:
                if len(reg.records) >= start_n + 800:
                    break
                smi = v_tmpl.format(L=sp_smi + h_smi)
                reg.add(
                    f"protac_vhl_{v_slug}_{sp_slug}_{h_slug}",
                    f"VHL {v_title}-{sp_title}-{h_title} PROTAC Building Block",
                    smi,
                    category="proteins-molecules",
                    palette=pal,
                    tags=["protac", "vhl", "e3_ligase", v_slug, sp_slug, h_slug],
                    ontology=["chemistry", "chemical_biology", "protac", "vhl"],
                    limit=goal,
                )

    # --- 3C. MDM2, cIAP/XIAP, DCAF15/DCAF16, KEAP1, RNF114, FEM1B & Molecular Glues (~400) ---
    other_e3_cores: List[Tuple[str, str, str, str]] = [
        ("mdm2_imidazoline", "MDM2 Imidazoline-Core Recruiter", "COc1cc(OC(C)C)ccc1-c1nc(c2ccc(Cl)cc2)c(c2ccc(Cl)cc2)n1C(=O)N1CCN({L})CC1", "terracotta"),
        ("mdm2_spirooxindole", "MDM2 Spiro-Oxindole Recruiter", "O=C1Nc2cc(Cl)ccc2C12[C@@H](c1ccc(Cl)cc1)[C@H](C(=O)N{L})[C@@H](CC(C)(C)C)N2", "terracotta"),
        ("iap_lcl_core", "cIAP/XIAP Proline-Thiazole Recruiter", "CN[C@@H](C)C(=O)N[C@@H](C1CCCCC1)C(=O)N1CCC[C@H]1c1nc(C(=O)N{L})cs1", "muted_ochre"),
        ("iap_bestatin_core", "cIAP Bestatin-Core Recruiter", "O=C(N{L})[C@@H](CC(C)C)NC(=O)[C@H](O)[C@@H](N)Cc1ccccc1", "muted_ochre"),
        ("dcaf15_indisulam", "DCAF15 Aryl-Sulfonamide Recruiter", "NS(=O)(=O)c1ccc(NS(=O)(=O)c2c[nH]c3ccc(Cl)cc23)c(O{L})c1", "slate_blue"),
        ("dcaf16_chloroacet", "DCAF16 Covalent Chloroacetamide Recruiter", "ClCC(=O)N1CCN(c2ccc(C(=O)N{L})cc2)CC1", "dusty_plum"),
        ("keap1_naphth_sulfon", "KEAP1 Naphthalene-Sulfonamide Recruiter", "COc1ccc(S(=O)(=O)Nc2ccc(NS(=O)(=O)c3ccc(OC)cc3)c3ccccc23)cc1O{L}", "sage_teal"),
        ("keap1_enone_cov", "KEAP1 Covalent Cyanoenone Recruiter", "N#CC1=C(C)C(=O)C(C)(C)CC1C(=O)N{L}", "terracotta"),
        ("rnf114_cov", "RNF114 Covalent Chloroacetamide Recruiter", "ClCC(=O)Nc1ccc(-c2nc(C(=O)N{L})cs2)cc1", "dusty_plum"),
        ("fem1b_cov", "FEM1B Covalent Acrylamide Recruiter", "C=CC(=O)N1CCC(c2ccc(O{L})cc2)CC1", "terracotta"),
        ("dcaf11_cov", "DCAF11 Covalent Enone Recruiter", "O=C(/C=C/c1ccc(Cl)cc1)c1ccc(O{L})cc1", "muted_ochre"),
        ("crbn_glue_aryl", "CRBN Aryl-Isoindolinone Molecular Glue Core", "O=C1CCC(N2Cc3cc(c4ccc(N{L})cc4)ccc3C2=O)C(=O)N1", "dusty_plum"),
    ]
    for e_slug, e_title, e_tmpl, pal in other_e3_cores:
        for sp_slug, sp_title, sp_smi in protac_spacers[:8]:
            for h_slug, h_title, h_smi in protac_handles[:6]:
                if len(reg.records) >= goal:
                    break
                smi = e_tmpl.format(L=sp_smi + h_smi)
                reg.add(
                    f"protac_{e_slug}_{sp_slug}_{h_slug}",
                    f"{e_title}-{sp_title}-{h_title}",
                    smi,
                    category="proteins-molecules",
                    palette=pal,
                    tags=["protac", "degrader", "e3_ligase", e_slug, sp_slug, h_slug],
                    ontology=["chemistry", "chemical_biology", "protac", e_slug],
                    limit=goal,
                )

    assert len(reg.records) == goal, f"Section 3 expected {goal}, got {len(reg.records)}"


# ===========================================================================
# SECTION 4: Affinity Tags, Photoaffinity Labels, ABPP & Metal Chelators (Target = 900)
# ===========================================================================

def build_section_4_tags_abpp_chelators(reg: ProbeRegistry, target: int = 900) -> None:
    start_n = len(reg.records)
    goal = start_n + target

    # --- 4A. Biotin, Desthiobiotin & Iminobiotin Conjugates (~180) ---
    biotin_cores: List[Tuple[str, str, str, str]] = [
        ("biotin", "D-Biotin", "O=C1N[C@@H]2[C@@H](N1)CS[C@@H]2CCCCC(=O)", "muted_ochre"),
        ("desthiobiotin", "Desthiobiotin", "C[C@@H]1NC(=O)N[C@@H]1CCCCCC(=O)", "muted_ochre"),
        ("iminobiotin", "2-Iminobiotin", "N=C1N[C@@H]2[C@@H](N1)CS[C@@H]2CCCCC(=O)", "sage_teal"),
    ]
    biotin_spacers: List[Tuple[str, str, str]] = [
        ("direct", "Direct", ""),
        ("c2", "C2-Amide", "NCC"),
        ("c4", "C4-Amide", "NCCCC"),
        ("c6", "LC (C6-Amide)", "NCCCCCC"),
        ("peg1", "PEG1", "NCCOCC"),
        ("peg2", "PEG2", "NCCOCCOCC"),
        ("peg3", "PEG3", "NCCOCCOCCOCC"),
        ("peg4", "PEG4", "NCCOCCOCCOCCOCC"),
        ("ss_cleavable", "Disulfide-Cleavable", "NCCSSCC"),
        ("photo_onb", "Photocleavable-ONB", "NCCOc3cc([N+](=O)[O-])c(C(C)OC(=O)NCC)cc3OC"),
    ]
    biotin_right_direct = [
        ("acid", "Carboxylic Acid", "O"),
        ("nhs_ester", "NHS Ester", "ON4C(=O)CCC4=O"),
        ("sulfo_nhs_ester", "Sulfo-NHS Ester", "ON4C(=O)CC(S(=O)(=O)[O-])C4=O"),
        ("tfp_ester", "TFP Ester", "Oc4c(F)c(F)cc(F)c4F"),
        ("pfp_ester", "PFP Ester", "Oc4c(F)c(F)c(F)c(F)c4F"),
        ("hydrazide", "Hydrazide", "NN"),
        ("tyramide", "Phenol Tyramide", "NCCc4ccc(O)cc4"),
        ("propargylamide", "Propargylamide", "NCC#C"),
        ("azidoethylamide", "Azidoethylamide", "NCCN=[N+]=[N-]"),
    ]
    biotin_right_spaced = [
        ("amine", "Amine", "N"),
        ("acid", "Carboxylic Acid", "C(=O)O"),
        ("nhs_ester", "NHS Ester", "C(=O)ON4C(=O)CCC4=O"),
        ("maleimide", "Maleimide", "N4C(=O)C=CC4=O"),
        ("iodoacetamide", "Iodoacetamide", "NC(=O)CI"),
        ("pyridyldithiol", "Pyridyldithiol", "SSc4ccccn4"),
        ("azide", "Azide", "N=[N+]=[N-]"),
        ("alkyne", "Alkyne", "C#C"),
        ("hydrazide", "Hydrazide", "C(=O)NN"),
        ("alkoxyamine", "Alkoxyamine", "ON"),
        ("tetrazine", "Methyltetrazine", "NC(=O)c4ccc(cc4)c4nnc(C)nn4"),
        ("tco_carbamate", "TCO Carbamate", "NC(=O)OC4CC/C=C/CCC4"),
        ("tyramide", "Tyramide", "NC(=O)CCc4ccc(O)cc4"),
    ]
    for b_slug, b_title, b_smi, pal in biotin_cores:
        for sp_slug, sp_title, sp_smi in biotin_spacers:
            if sp_slug == "direct":
                for r_slug, r_title, r_smi in biotin_right_direct:
                    if len(reg.records) >= start_n + 180:
                        break
                    reg.add(
                        f"affinity_{b_slug}_{r_slug}",
                        f"{b_title} {r_title}",
                        b_smi + r_smi,
                        category="labware-assays",
                        palette=pal,
                        tags=["affinity_tag", b_slug, r_slug],
                        ontology=["chemistry", "chemical_biology", "affinity_tag", b_slug],
                        limit=goal,
                    )
            else:
                for r_slug, r_title, r_smi in biotin_right_spaced:
                    if len(reg.records) >= start_n + 180:
                        break
                    reg.add(
                        f"affinity_{b_slug}_{sp_slug}_{r_slug}",
                        f"{b_title}-{sp_title}-{r_title}",
                        b_smi + sp_smi + r_smi,
                        category="labware-assays",
                        palette=pal,
                        tags=["affinity_tag", b_slug, sp_slug, r_slug],
                        ontology=["chemistry", "chemical_biology", "affinity_tag", b_slug],
                        limit=goal,
                    )

    # --- 4B. Self-Labeling Enzyme Ligands (~200) ---
    # Chloroalkane (C4-C8), O6-Benzylguanine, O2-Benzylcytosine, Trimethoprim (eDHFR), PYP hydroxycinnamoyl
    selflabel_cores: List[Tuple[str, str, str, str]] = [
        ("chloroalkane_c4", "Chloroalkane C4-PEG2 Ligand", "ClCCCCOCCOCCN{R}", "sage_teal"),
        ("chloroalkane_c6", "Chloroalkane C6-PEG2 Ligand", "ClCCCCCCOCCOCCN{R}", "sage_teal"),
        ("chloroalkane_c6_peg3", "Chloroalkane C6-PEG3 Ligand", "ClCCCCCCOCCOCCOCCN{R}", "sage_teal"),
        ("chloroalkane_c8", "Chloroalkane C8-PEG2 Ligand", "ClCCCCCCCCOCCOCCN{R}", "sage_teal"),
        ("benzylguanine", "O6-Benzylguanine Ligand", "Nc1nc(OCc2ccc(CN{R})cc2)c2[nH]cnc2n1", "slate_blue"),
        ("benzylguanine_meta", "meta-O6-Benzylguanine Ligand", "Nc1nc(OCc2cccc(CN{R})c2)c2[nH]cnc2n1", "slate_blue"),
        ("benzylcytosine", "O2-Benzylcytosine Ligand", "Nc1ccnc(OCc2ccc(CN{R})cc2)n1", "dusty_plum"),
        ("trimethoprim_edhfr", "Trimethoprim eDHFR Ligand", "Nc1nc(N)ncc1Cc1cc(OC)c(OCCCN{R})c(OC)c1", "muted_ochre"),
        ("pyp_coumaroyl", "4-Hydroxycinnamoyl Thioester PYP Ligand", "Oc1ccc(/C=C/C(=O)SCCN{R})cc1", "terracotta"),
        ("s_adenosyl_met_analog", "Propargyl-AdoMet Methyltransferase Probe", "Nc1ncnc2c1ncn2[C@@H]1O[C@H](C[S+](CC#C)CC[C@H](N{R})C(=O)O)[C@@H](O)[C@H]1O", "dusty_plum"),
    ]
    sl_handles = [
        ("free", "Free Amine", ""),
        ("acetyl", "Acetamide", "C(=O)C"),
        ("succinic_acid", "Succinic Acid", "C(=O)CCC(=O)O"),
        ("succinoyl_nhs", "Succinoyl NHS Ester", "C(=O)CCC(=O)ON4C(=O)CCC4=O"),
        ("succinoyl_tfp", "Succinoyl TFP Ester", "C(=O)CCC(=O)Oc4c(F)c(F)cc(F)c4F"),
        ("glutaric_acid", "Glutaric Acid", "C(=O)CCCC(=O)O"),
        ("maleimide_c2", "Maleimidopropionamide", "C(=O)CCN4C(=O)C=CC4=O"),
        ("maleimide_c5", "Maleimidocaproamide", "C(=O)CCCCCN4C(=O)C=CC4=O"),
        ("azide_c2", "Azidopropionamide", "C(=O)CCN=[N+]=[N-]"),
        ("azide_peg2", "PEG2-Azide", "C(=O)CCOCCOCCN=[N+]=[N-]"),
        ("alkyne_c3", "Pentynamide", "C(=O)CCC#C"),
        ("alkyne_peg2", "PEG2-Alkyne", "C(=O)CCOCCOCC#C"),
        ("iodoacetamide", "Iodoacetamide", "C(=O)CI"),
        ("chloroacetamide", "Chloroacetamide", "C(=O)CCl"),
        ("acrylamide", "Acrylamide", "C(=O)C=C"),
        ("tetrazine", "Methyltetrazine", "C(=O)c4ccc(cc4)c4nnc(C)nn4"),
        ("tco", "TCO Carbamate", "C(=O)OC4CC/C=C/CCC4"),
        ("coumarin", "7-Diethylaminocoumarin Conjugate", "C(=O)c4cc5ccc(N(CC)CC)cc5oc4=O"),
        ("nbd", "NBD Conjugate", "c4ccc([N+](=O)[O-])c5nonc45"),
        ("dansyl", "Dansyl Conjugate", "S(=O)(=O)c4cccc5c(N(C)C)cccc45"),
        ("biotin", "Biotin Conjugate", "C(=O)CCCC[C@@H]4SC[C@@H]5NC(=O)N[C@@H]45"),
    ]
    for sl_slug, sl_title, sl_tmpl, pal in selflabel_cores:
        for h_slug, h_title, h_smi in sl_handles:
            if len(reg.records) >= start_n + 380:
                break
            smi = sl_tmpl.format(R=h_smi)
            reg.add(
                f"selflabel_{sl_slug}_{h_slug}",
                f"{sl_title} {h_title}",
                smi,
                category="proteins-molecules",
                palette=pal,
                tags=["self_labeling", "affinity_ligand", sl_slug, h_slug],
                ontology=["chemistry", "chemical_biology", "self_labeling_ligand", sl_slug],
                limit=goal,
            )

    # --- 4C. Photoaffinity Labels (PAL) (~180) ---
    pal_cores: List[Tuple[str, str, str, str]] = [
        ("aliph_diazirine_me", "Aliphatic Methyl-Diazirine", "CC1(N=N1)CC{L}", "terracotta"),
        ("aliph_diazirine_alkyne", "Minimalist Alkyne-Diazirine", "C#CCCC1(N=N1)CC{L}", "terracotta"),
        ("aliph_diazirine_azide", "Minimalist Azide-Diazirine", "[N-]=[N+]=NCCC1(N=N1)CC{L}", "terracotta"),
        ("aryl_cf3_diazirine", "Aryl Trifluoromethyldiazirine", "FC(F)(F)C1(N=N1)c1ccc({L})cc1", "dusty_plum"),
        ("aryl_cf3_diazirine_meta", "meta-Aryl Trifluoromethyldiazirine", "FC(F)(F)C1(N=N1)c1cccc({L})c1", "dusty_plum"),
        ("benzophenone_4", "4-Substituted Benzophenone", "O=C(c1ccccc1)c1ccc({L})cc1", "slate_blue"),
        ("benzophenone_44", "4-Ethynyl-4'-Substituted Benzophenone", "C#Cc1ccc(C(=O)c2ccc({L})cc2)cc1", "slate_blue"),
        ("aryl_azide_f4", "4-Azidotetrafluorophenyl", "[N-]=[N+]=Nc1c(F)c(F)c({L})c(F)c1F", "muted_ochre"),
        ("aryl_azide_simple", "4-Azidophenyl", "[N-]=[N+]=Nc1ccc({L})cc1", "muted_ochre"),
        ("diaryltetrazole", "2,5-Diaryltetrazole Photoclick", "c1ccc(-n2nnc(-c3ccc({L})cc3)n2)cc1", "sage_teal"),
    ]
    pal_tails: List[Tuple[str, str, str]] = [
        ("acid", "Carboxylic Acid", "C(=O)O"),
        ("nhs_ester", "NHS Ester", "C(=O)ON4C(=O)CCC4=O"),
        ("sulfo_nhs", "Sulfo-NHS Ester", "C(=O)ON4C(=O)CC(S(=O)(=O)[O-])C4=O"),
        ("tfp_ester", "TFP Ester", "C(=O)Oc4c(F)c(F)cc(F)c4F"),
        ("amine", "Methylamine", "CN"),
        ("ethyl_amine", "Ethylamine", "CCN"),
        ("iodide", "Iodomethyl", "CI"),
        ("bromide", "Bromomethyl", "CBr"),
        ("hydroxyl", "Hydroxymethyl", "CO"),
        ("alkyne", "Propargylamide", "C(=O)NCC#C"),
        ("azide", "Azidoethylamide", "C(=O)NCCN=[N+]=[N-]"),
        ("maleimide", "Maleimidoethylamide", "C(=O)NCCN4C(=O)C=CC4=O"),
        ("iodoacetamide", "Iodoacetamidomethyl", "CNC(=O)CI"),
        ("peg2_alkyne", "PEG2-Alkyne", "C(=O)NCCOCCOCC#C"),
        ("peg2_azide", "PEG2-Azide", "C(=O)NCCOCCOCCN=[N+]=[N-]"),
        ("peg2_amine", "PEG2-Amine", "C(=O)NCCOCCOCCN"),
        ("amino_acid", "Photo-Amino Acid Analog", "C[C@H](N)C(=O)O"),
        ("hydrazide", "Hydrazide", "C(=O)NN"),
    ]
    for p_slug, p_title, p_tmpl, pal in pal_cores:
        for t_slug, t_title, t_smi in pal_tails:
            if len(reg.records) >= start_n + 560:
                break
            smi = p_tmpl.format(L=t_smi)
            reg.add(
                f"photoaffinity_{p_slug}_{t_slug}",
                f"{p_title} {t_title} Photoaffinity Probe",
                smi,
                category="proteins-molecules",
                palette=pal,
                tags=["photoaffinity", "photocrosslinker", p_slug, t_slug],
                ontology=["chemistry", "chemical_biology", "photoaffinity", p_slug],
                limit=goal,
            )

    # --- 4D. Activity-Based Protein Profiling (ABPP) Warhead Probes (~180) ---
    abpp_warheads: List[Tuple[str, str, str, str]] = [
        ("fluorophosphonate", "Fluorophosphonate Serine-Hydrolase", "CCOP(=O)(F){L}", "terracotta"),
        ("epoxysuccinate", "Epoxysuccinate Cysteine-Protease", "CCOC(=O)[C@H]1O[C@@H]1C(=O)N{L}", "terracotta"),
        ("vinyl_sulfone", "Phenyl Vinyl Sulfone", "O=S(=O)(c1ccccc1)/C=C/C(=O)N{L}", "dusty_plum"),
        ("vinyl_sulfonate", "Phenyl Vinyl Sulfonate", "O=S(=O)(Oc1ccccc1)/C=C/{L}", "dusty_plum"),
        ("acrylamide", "Acrylamide Cysteineome", "C=CC(=O)N{L}", "slate_blue"),
        ("chloroacetamide", "Chloroacetamide Cysteineome", "ClCC(=O)N{L}", "slate_blue"),
        ("iodoacetamide_abpp", "Iodoacetamide Cysteineome", "ICC(=O)N{L}", "slate_blue"),
        ("sulfonyl_fluoride", "Sulfonyl Fluoride SuFEx", "FS(=O)(=O)c1ccc(C(=O)N{L})cc1", "muted_ochre"),
        ("aomk", "Acyloxymethyl Ketone Protease", "Cc1cc(C)c(C(=O)OCC(=O)C(C)NC(=O){L})c(C)c1", "terracotta"),
        ("beta_lactone", "Beta-Lactone Hydrolase", "O=C1O[C@@H](CCC)[C@H]1{L}", "sage_teal"),
        ("beta_lactam", "Beta-Lactam Penicillin-Binding", "O=C1N[C@@H](C(=O)O)[C@H]1NC(=O){L}", "sage_teal"),
        ("propargylamide_abpp", "Propargylamide Electrophile", "C#CC(=O)N{L}", "muted_ochre"),
        ("fumarate_ester", "Monomethyl Fumarate Michael-Acceptor", "COC(=O)/C=C/C(=O)N{L}", "terracotta"),
        ("cyanamide", "Cyanamide Deubiquitinase", "N#CN1CCC(C(=O)N{L})CC1", "dusty_plum"),
        ("fluorosulfate", "Aryl Fluorosulfate SuFEx", "FS(=O)(=O)Oc1ccc(C(=O)N{L})cc1", "muted_ochre"),
    ]
    abpp_tails: List[Tuple[str, str, str]] = [
        ("c3_alkyne", "C3-Alkyne", "CCCC#C"),
        ("c5_alkyne", "C5-Alkyne", "CCCCCC#C"),
        ("c8_alkyne", "C8-Alkyne", "CCCCCCCCC#C"),
        ("peg2_alkyne", "PEG2-Alkyne", "CCOCCOCC#C"),
        ("peg3_alkyne", "PEG3-Alkyne", "CCOCCOCCOCC#C"),
        ("c4_azide", "C4-Azide", "CCCCN=[N+]=[N-]"),
        ("peg2_azide", "PEG2-Azide", "CCOCCOCCN=[N+]=[N-]"),
        ("peg3_azide", "PEG3-Azide", "CCOCCOCCOCCN=[N+]=[N-]"),
        ("ph_alkyne", "Phenyl-Alkyne", "Cc3ccc(C#C)cc3"),
        ("biotin_c4", "C4-Biotin", "CCCCNC(=O)CCCC[C@@H]3SC[C@@H]4NC(=O)N[C@@H]34"),
        ("coumarin_c4", "C4-Aminocoumarin", "CCCCNC(=O)Cc3cc(=O)oc4cc(N)ccc34"),
        ("nbd_c4", "C4-NBD", "CCCCNc3ccc([N+](=O)[O-])c4nonc34"),
    ]
    for w_slug, w_title, w_tmpl, pal in abpp_warheads:
        for t_slug, t_title, t_smi in abpp_tails:
            if len(reg.records) >= start_n + 740:
                break
            smi = w_tmpl.format(L=t_smi)
            reg.add(
                f"abpp_{w_slug}_{t_slug}",
                f"{w_title} {t_title} ABPP Probe",
                smi,
                category="proteins-molecules",
                palette=pal,
                tags=["abpp", "activity_based_probe", "covalent_warhead", w_slug, t_slug],
                ontology=["chemistry", "chemical_biology", "abpp", w_slug],
                limit=goal,
            )

    # --- 4E. Radiometal, Lanthanide & MRI Metal Chelators (~160) ---
    chelator_base: List[Tuple[str, str, str, str]] = [
        ("edta", "EDTA (Ethylenediaminetetraacetic Acid)", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "slate_blue"),
        ("dtpa", "DTPA (Diethylenetriaminepentaacetic Acid)", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "slate_blue"),
        ("egta", "EGTA (Ethylene Glycol Tetraacetic Acid)", "O=C(O)CN(CC(=O)O)CCOCCOCCN(CC(=O)O)CC(=O)O", "slate_blue"),
        ("nta", "NTA (Nitrilotriacetic Acid)", "O=C(O)CN(CC(=O)O)CC(=O)O", "slate_blue"),
        ("nota", "NOTA (1,4,7-Triazacyclononane-N,N',N''-triacetic Acid)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CC1", "sage_teal"),
        ("nodaga", "NODAGA Chelator", "O=C(O)CCC(C(=O)O)N1CCN(CC(=O)O)CCN(CC(=O)O)CC1", "sage_teal"),
        ("dota", "DOTA (1,4,7,10-Tetraazacyclododecane-1,4,7,10-tetraacetic Acid)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "dusty_plum"),
        ("do3a", "DO3A (1,4,7,10-Tetraazacyclododecane-1,4,7-triacetic Acid)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCNCC1", "dusty_plum"),
        ("teta", "TETA (1,4,8,11-Tetraazacyclotetradecane-tetraacetic Acid)", "O=C(O)CN1CCN(CC(=O)O)CCCN(CC(=O)O)CCN(CC(=O)O)CCC1", "dusty_plum"),
        ("cb_te2a", "CB-TE2A Cross-Bridged Cyclam Chelator", "O=C(O)CN1CCN2CCN(CC(=O)O)CCCN1CCC2", "dusty_plum"),
        ("pcta", "PCTA Pyridine-Containing Macrocyclic Chelator", "O=C(O)CN1CCN(CC(=O)O)Cc2cccc(n2)CN(CC(=O)O)CC1", "sage_teal"),
        ("cyclen", "Cyclen (1,4,7,10-Tetraazacyclododecane)", "C1CNCCNCCNCCN1", "lab_graphite"),
        ("cyclam", "Cyclam (1,4,8,11-Tetraazacyclotetradecane)", "C1CNCCNCCCNCCNC1", "lab_graphite"),
        ("tacn", "TACN (1,4,7-Triazacyclononane)", "C1CNCCNCCN1", "lab_graphite"),
        ("dfo_core", "Desferrioxamine (DFO) Hydroxamate Core", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCN", "muted_ochre"),
        ("hopo_32", "3,2-HOPO (Hydroxypyridinone) Chelator", "Cn1ccc(=O)c(O)c1C(=O)O", "muted_ochre"),
        ("hopo_12", "1,2-HOPO (1-Hydroxypyridin-2-one) Chelator", "O=c1cccc(C(=O)O)n1O", "muted_ochre"),
        ("oxine_8hq", "8-Hydroxyquinoline", "Oc1cccc2cccnc12", "sage_teal"),
        ("bipyridine_22", "2,2'-Bipyridine", "c1ccnc(-c2ccccn2)c1", "slate_blue"),
        ("phenanthroline_110", "1,10-Phenanthroline", "c1cnc2c(c1)ccc1cccnc12", "slate_blue"),
        ("terpyridine", "2,2':6',2''-Terpyridine", "c1ccnc(-c2cccc(-c3ccccn3)n2)c1", "slate_blue"),
        ("crown_12c4", "12-Crown-4", "C1COCCOCCOCCO1", "lab_graphite"),
        ("crown_15c5", "15-Crown-5", "C1COCCOCCOCCOCCO1", "lab_graphite"),
        ("crown_18c6", "18-Crown-6", "C1COCCOCCOCCOCCOCCO1", "lab_graphite"),
        ("aza_15c5", "1-Aza-15-Crown-5", "C1CNCCOCCOCCOCCO1", "lab_graphite"),
        ("aza_18c6", "1-Aza-18-Crown-6", "C1CNCCOCCOCCOCCOCCO1", "lab_graphite"),
        ("diaza_18c6", "4,13-Diaza-18-Crown-6", "C1CNCCOCCNCCOCCO1", "lab_graphite"),
        ("cryptand_222", "Cryptand [2.2.2]", "C1COCCN2CCOCCOCCN1CCOCC2", "dusty_plum"),
    ]
    for ch_slug, ch_title, ch_smi, pal in chelator_base:
        reg.add(
            f"chelator_{ch_slug}",
            ch_title,
            ch_smi,
            category="labware-assays",
            palette=pal,
            tags=["chelator", "metal_binding", "radiometal", ch_slug],
            ontology=["chemistry", "chemical_biology", "chelator", ch_slug],
            limit=goal,
        )

    # Bifunctional conjugatable macrocyclic & heterocyclic chelators (~132 to reach exact 900)
    bifunc_chelators: List[Tuple[str, str, str, str]] = [
        ("dota_monoamide", "DOTA Monoamide", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)N{R})CC1", "dusty_plum"),
        ("nota_monoamide", "NOTA Monoamide", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)N{R})CC1", "sage_teal"),
        ("do3a_alkyl", "DO3A N-Substituted", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN({R})CC1", "dusty_plum"),
        ("teta_monoamide", "TETA Monoamide", "O=C(O)CN1CCN(CC(=O)O)CCCN(CC(=O)O)CCN(CC(=O)N{R})CCC1", "dusty_plum"),
        ("dtpa_monoamide", "DTPA Monoamide", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC(=O)N{R}", "slate_blue"),
        ("nta_lysine", "NTA-Lysine", "O=C(O)CN(CC(=O)O)[C@@H](CCCCN{R})C(=O)O", "slate_blue"),
        ("dfo_conj", "DFO Terminal Conjugate", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCN{R}", "muted_ochre"),
        ("oxine_5", "5-Substituted 8-Hydroxyquinoline", "Oc1ccc({R})c2cccnc12", "sage_teal"),
        ("bpy_4", "4-Substituted 2,2'-Bipyridine", "c1ccnc(-c2cc({R})ccn2)c1", "slate_blue"),
        ("phen_5", "5-Substituted 1,10-Phenanthroline", "c1cnc2c(c1)cc({R})c1cccnc12", "slate_blue"),
        ("aza18c6_n", "N-Substituted Aza-18-Crown-6", "{R}N1CCOCCOCCOCCOCCOCC1", "lab_graphite"),
        ("aza15c5_n", "N-Substituted Aza-15-Crown-5", "{R}N1CCOCCOCCOCCOCC1", "lab_graphite"),
    ]
    chelator_arms_n = [
        ("p_scn_bn", "p-NCS-Benzyl", "Cc3ccc(N=C=S)cc3"),
        ("p_nh2_bn", "p-Amino-Benzyl", "Cc3ccc(N)cc3"),
        ("p_azido_bn", "p-Azido-Benzyl", "Cc3ccc(N=[N+]=[N-])cc3"),
        ("maleimide_c2", "Maleimidoethyl", "CCN3C(=O)C=CC3=O"),
        ("maleimide_c4", "Maleimidobutyl", "CCCCN3C(=O)C=CC3=O"),
        ("azide_c3", "Azidopropyl", "CCCN=[N+]=[N-]"),
        ("azide_peg2", "PEG2-Azide", "CCOCCOCCN=[N+]=[N-]"),
        ("alkyne_propargyl", "Propargyl", "CC#C"),
        ("alkyne_peg2", "PEG2-Alkyne", "CCOCCOCC#C"),
        ("amine_c2", "Aminoethyl", "CCN"),
        ("amine_c4", "Aminobutyl", "CCCCN"),
        ("acid_c3", "Carboxypropyl", "CCCC(=O)O"),
        ("nhs_c3", "Propyl NHS Ester", "CCCC(=O)ON3C(=O)CCC3=O"),
        ("tetrazine", "Methyltetrazine", "Cc3ccc(cc3)c3nnc(C)nn3"),
        ("tco", "TCO Carbamate", "CCNC(=O)OC3CC/C=C/CCC3"),
    ]
    chelator_arms_left = [
        ("p_scn_bn", "p-NCS-Benzyl", "S=C=Nc3ccc(cc3)C"),
        ("maleimide_c2", "Maleimidoethyl", "O=C3C=CC(=O)N3CC"),
        ("azide_c3", "Azidopropyl", "[N-]=[N+]=NCCC"),
        ("alkyne_propargyl", "Propargyl", "C#CC"),
        ("acid_c3", "Carboxypropyl", "O=C(O)CCC"),
        ("nhs_c3", "Propyl NHS Ester", "O=C3CCC(=O)N3OC(=O)CCC"),
        ("amine_c2", "Aminoethyl", "NCC"),
        ("peg2_azide", "PEG2-Azide", "[N-]=[N+]=NCCOCCOCC"),
        ("peg2_alkyne", "PEG2-Alkyne", "C#CCOCCOCC"),
        ("tetrazine", "Methyltetrazine", "Cc3nnc(nn3)c3ccc(cc3)C(=O)NCC"),
        ("iodoacetamide", "Iodoacetamidoethyl", "ICC(=O)NCC"),
    ]
    for bc_slug, bc_title, bc_tmpl, pal in bifunc_chelators:
        arms = chelator_arms_left if bc_tmpl.startswith("{R}") else chelator_arms_n
        for a_slug, a_title, a_smi in arms:
            if len(reg.records) >= goal:
                break
            if bc_slug in ("nta_lysine", "dfo_conj") and not a_smi.startswith(("C(=O)", "Cc3", "CC")):
                smi = bc_tmpl.format(R="C(=O)" + a_smi)
            else:
                smi = bc_tmpl.format(R=a_smi)
            reg.add(
                f"chelator_bf_{bc_slug}_{a_slug}",
                f"{bc_title} {a_title} Bifunctional Chelator",
                smi,
                category="labware-assays",
                palette=pal,
                tags=["chelator", "bifunctional_chelator", "radiometal", bc_slug, a_slug],
                ontology=["chemistry", "chemical_biology", "chelator", bc_slug],
                limit=goal,
            )

    assert len(reg.records) == goal, f"Section 4 expected {goal}, got {len(reg.records)}"


def main() -> None:
    reg = ProbeRegistry()
    build_section_1_fluorophores(reg, 1500)
    n1 = len(reg.records)
    build_section_2_crosslinkers(reg, 1400)
    n2 = len(reg.records) - n1
    build_section_3_protac(reg, 1200)
    n3 = len(reg.records) - n1 - n2
    build_section_4_tags_abpp_chelators(reg, 900)
    n4 = len(reg.records) - n1 - n2 - n3

    assert len(reg.records) == TARGET_TOTAL, f"Expected {TARGET_TOTAL}, got {len(reg.records)}"
    assert len(reg.seen_full) == TARGET_TOTAL
    assert len(reg.seen_geom) >= TARGET_TOTAL

    summary = kit.write_v2_shard(
        19,
        reg.records,
        PREFIX,
        TARGET_TOTAL,
        DOMAIN_TITLE,
    )
    summary["sections"] = {
        "fluorophores_bioluminescence": n1,
        "crosslinkers_peg_adc": n2,
        "protac_molecular_glue": n3,
        "affinity_photoaffinity_abpp_chelators": n4,
    }
    summary["skipped_invalid"] = reg.skipped_invalid
    summary["skipped_dup"] = reg.skipped_dup
    print(summary)


if __name__ == "__main__":
    main()
