#!/usr/bin/env python3
"""FigSmith V2 Shard 13 Generator (Chemistry Shard 1/8):
Biochemical Metabolism, Amino Acids, Peptides & Nucleotides (5,000 icons).

Generates 5,000 chemically accurate, valence-verified 2D Editorial Flat-Scientific
molecular icons via chem_kit.smiles_to_svg(..., validate=True) and writes
corpus/editorial_scientific/expansion_50k/shard_v2_13.jsonl.zst.
"""
from __future__ import annotations

import hashlib
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Sequence, Set, Tuple

GEN_DIR = Path(__file__).resolve().parent
if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

import chem_kit
import svg_kit

PREFIX = "fs_ed_chm_met_"
TARGET_COUNT = 5000
DOMAIN_TITLE = "Biochemical Metabolism, Amino Acids, Peptides & Nucleotides"

# Record tuple: (slug, title, smiles, category, collection, palette, tags, ontology)
MolSpec = Tuple[str, str, str, str, str, str, List[str], List[str]]


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    return s


# =============================================================================
# SECTION 1: CORE CANONICAL METABOLITES & COFACTORS (~260 icons)
# =============================================================================

def build_core_metabolites() -> List[MolSpec]:
    items: List[MolSpec] = []

    def add(
        slug: str,
        title: str,
        smiles: str,
        collection: str,
        palette: str,
        tags: List[str],
        ontology: List[str],
        category: str = "proteins-molecules",
    ) -> None:
        items.append((slug, title, smiles, category, collection, palette, tags, ontology))

    # --- Glycolysis, Gluconeogenesis & Hexose Metabolism ---
    glyc = [
        ("d_glucose_pyranose", "alpha-D-Glucopyranose", "OC[C@H]1O[C@H](O)[C@H](O)[C@@H](O)[C@@H]1O", ["glucose", "glycolysis", "hexose", "sugar"]),
        ("beta_d_glucose", "beta-D-Glucopyranose", "OC[C@H]1O[C@@H](O)[C@H](O)[C@@H](O)[C@@H]1O", ["glucose", "glycolysis", "hexose", "sugar"]),
        ("d_glucose_open", "D-Glucose (Open-Chain)", "O=C[C@H](O)[C@@H](O)[C@H](O)[C@H](O)CO", ["glucose", "aldose", "glycolysis"]),
        ("d_glucose_6_phosphate", "D-Glucose-6-phosphate", "O=P(O)(O)OC[C@H]1O[C@H](O)[C@H](O)[C@@H](O)[C@@H]1O", ["g6p", "glycolysis", "hexokinase"]),
        ("d_glucose_1_phosphate", "D-Glucose-1-phosphate", "OC[C@H]1O[C@H](OP(=O)(O)O)[C@H](O)[C@@H](O)[C@@H]1O", ["g1p", "glycogenolysis", "cori_ester"]),
        ("d_glucose_1_6_bisphosphate", "D-Glucose-1,6-bisphosphate", "O=P(O)(O)OC[C@H]1O[C@H](OP(=O)(O)O)[C@H](O)[C@@H](O)[C@@H]1O", ["glycolysis", "phosphoglucomutase"]),
        ("d_fructose_furanose", "beta-D-Fructofuranose", "OC[C@H]1O[C@](O)(CO)[C@@H](O)[C@@H]1O", ["fructose", "ketohexose", "sugar"]),
        ("d_fructose_6_phosphate", "D-Fructose-6-phosphate", "O=P(O)(O)OC[C@H]1O[C@](O)(CO)[C@@H](O)[C@@H]1O", ["f6p", "glycolysis", "pfk1"]),
        ("d_fructose_1_phosphate", "D-Fructose-1-phosphate", "OC[C@H]1O[C@](O)(COP(=O)(O)O)[C@@H](O)[C@@H]1O", ["f1p", "fructolysis"]),
        ("d_fructose_1_6_bisphosphate", "D-Fructose-1,6-bisphosphate", "O=P(O)(O)OC[C@H]1O[C@](O)(COP(=O)(O)O)[C@@H](O)[C@@H]1O", ["fbp", "glycolysis", "aldolase"]),
        ("d_fructose_2_6_bisphosphate", "D-Fructose-2,6-bisphosphate", "O=P(O)(O)OC[C@H]1O[C@](OP(=O)(O)O)(CO)[C@@H](O)[C@@H]1O", ["f26bp", "glycolysis", "allosteric_activator"]),
        ("dhap", "Dihydroxyacetone Phosphate (DHAP)", "O=C(CO)COP(=O)(O)O", ["dhap", "glycolysis", "triose_phosphate"]),
        ("d_glyceraldehyde_3_phosphate", "D-Glyceraldehyde-3-phosphate (G3P)", "O=C[C@H](O)COP(=O)(O)O", ["g3p", "glycolysis", "triose_phosphate"]),
        ("bpg_1_3", "1,3-Bisphosphoglycerate", "O=C(OP(=O)(O)O)[C@H](O)COP(=O)(O)O", ["13bpg", "glycolysis", "gapdh"]),
        ("bpg_2_3", "2,3-Bisphosphoglycerate", "O=C(O)[C@H](OP(=O)(O)O)COP(=O)(O)O", ["23bpg", "hemoglobin_effector", "glycolysis"]),
        ("phosphoglycerate_3", "3-Phospho-D-glycerate", "O=C(O)[C@H](O)COP(=O)(O)O", ["3pg", "glycolysis", "calvin_cycle"]),
        ("phosphoglycerate_2", "2-Phospho-D-glycerate", "O=C(O)[C@H](CO)OP(=O)(O)O", ["2pg", "glycolysis", "enolase"]),
        ("phosphoenolpyruvate", "Phosphoenolpyruvate (PEP)", "C=C(OP(=O)(O)O)C(=O)O", ["pep", "glycolysis", "pyruvate_kinase"]),
        ("pyruvate", "Pyruvic Acid", "CC(=O)C(=O)O", ["pyruvate", "glycolysis", "keto_acid"]),
        ("l_lactate", "L-Lactic Acid", "C[C@H](O)C(=O)O", ["lactate", "glycolysis", "cori_cycle"]),
        ("d_lactate", "D-Lactic Acid", "C[C@@H](O)C(=O)O", ["d_lactate", "methylglyoxal_pathway"]),
        ("methylglyoxal", "Methylglyoxal", "CC(=O)C=O", ["methylglyoxal", "glyoxalase", "dicarbonyl"]),
        ("acetyl_phosphate", "Acetyl Phosphate", "CC(=O)OP(=O)(O)O", ["acetyl_phosphate", "acyl_phosphate"]),
        ("glycerol", "Glycerol", "OCC(O)CO", ["glycerol", "polyol", "gluconeogenesis"]),
        ("glycerol_3_phosphate", "sn-Glycerol-3-phosphate", "OC[C@H](O)COP(=O)(O)O", ["g3p_shuttle", "lipid_precursor"]),
        ("dihydroxyacetone", "Dihydroxyacetone", "O=C(CO)CO", ["dha", "triose", "ketotriose"]),
        ("d_glyceraldehyde", "D-Glyceraldehyde", "O=C[C@H](O)CO", ["glyceraldehyde", "aldotriose"]),
        ("d_galactose", "alpha-D-Galactopyranose", "OC[C@H]1O[C@H](O)[C@H](O)[C@@H](O)[C@H]1O", ["galactose", "hexose", "leloir_pathway"]),
        ("d_galactose_1_phosphate", "D-Galactose-1-phosphate", "OC[C@H]1O[C@H](OP(=O)(O)O)[C@H](O)[C@@H](O)[C@H]1O", ["gal1p", "leloir_pathway"]),
        ("d_mannose", "alpha-D-Mannopyranose", "OC[C@H]1O[C@H](O)[C@@H](O)[C@@H](O)[C@@H]1O", ["mannose", "hexose", "glycosylation"]),
        ("d_mannose_6_phosphate", "D-Mannose-6-phosphate", "O=P(O)(O)OC[C@H]1O[C@H](O)[C@@H](O)[C@@H](O)[C@@H]1O", ["m6p", "lysosomal_sorting"]),
        ("d_mannose_1_phosphate", "D-Mannose-1-phosphate", "OC[C@H]1O[C@H](OP(=O)(O)O)[C@@H](O)[C@@H](O)[C@@H]1O", ["m1p", "gdp_mannose_precursor"]),
        ("d_glucosamine", "D-Glucosamine", "N[C@@H]1[C@H](O)O[C@H](CO)[C@@H](O)[C@@H]1O", ["glucosamine", "hexosamine"]),
        ("d_glucosamine_6_phosphate", "D-Glucosamine-6-phosphate", "N[C@@H]1[C@H](O)O[C@H](COP(=O)(O)O)[C@@H](O)[C@@H]1O", ["hexosamine_pathway"]),
        ("n_acetyl_d_glucosamine", "N-Acetyl-D-glucosamine (GlcNAc)", "CC(=O)N[C@@H]1[C@H](O)O[C@H](CO)[C@@H](O)[C@@H]1O", ["glcnac", "o_glcnac", "glycan"]),
        ("glcnac_6_phosphate", "N-Acetyl-D-glucosamine-6-phosphate", "CC(=O)N[C@@H]1[C@H](O)O[C@H](COP(=O)(O)O)[C@@H](O)[C@@H]1O", ["glcnac6p", "hexosamine_pathway"]),
        ("glcnac_1_phosphate", "N-Acetyl-D-glucosamine-1-phosphate", "CC(=O)N[C@@H]1[C@H](OP(=O)(O)O)O[C@H](CO)[C@@H](O)[C@@H]1O", ["glcnac1p", "udp_glcnac_precursor"]),
        ("n_acetylneuraminic_acid", "N-Acetylneuraminic Acid (Neu5Ac)", "CC(=O)N[C@@H]1[C@@H](O)C[C@](O)(C(=O)O)O[C@H]1[C@H](O)[C@H](O)CO", ["sialic_acid", "neu5ac", "glycan"]),
        ("d_glucuronic_acid", "D-Glucuronic Acid", "O=C(O)[C@H]1O[C@H](O)[C@H](O)[C@@H](O)[C@@H]1O", ["glucuronate", "uronic_acid", "phase_ii"]),
        ("d_gluconic_acid", "D-Gluconic Acid", "O=C(O)[C@H](O)[C@@H](O)[C@H](O)[C@H](O)CO", ["gluconate", "aldonic_acid"]),
        ("gluconolactone_6p", "6-Phospho-D-glucono-1,5-lactone", "O=C1O[C@H](COP(=O)(O)O)[C@@H](O)[C@H](O)[C@H]1O", ["6pgl", "pentose_phosphate_pathway"]),
        ("phosphogluconate_6", "6-Phospho-D-gluconate", "O=C(O)[C@H](O)[C@@H](O)[C@H](O)[C@H](O)COP(=O)(O)O", ["6pg", "pentose_phosphate_pathway"]),
        ("d_sorbitol", "D-Sorbitol (Glucitol)", "OC[C@H](O)[C@@H](O)[C@H](O)[C@H](O)CO", ["sorbitol", "polyol_pathway"]),
        ("myo_inositol", "myo-Inositol", "O[C@H]1[C@H](O)[C@@H](O)[C@H](O)[C@@H](O)[C@H]1O", ["inositol", "cyclitol", "signaling"]),
        ("inositol_1_phosphate", "myo-Inositol-1-phosphate", "O=P(O)(O)O[C@H]1[C@H](O)[C@@H](O)[C@H](O)[C@@H](O)[C@H]1O", ["ip1", "inositol_phosphate"]),
        ("inositol_1_4_5_trisphosphate", "Inositol-1,4,5-trisphosphate (IP3)", "O=P(O)(O)O[C@H]1[C@H](O)[C@@H](O)[C@H](OP(=O)(O)O)[C@@H](OP(=O)(O)O)[C@H]1O", ["ip3", "calcium_signaling", "second_messenger"]),
    ]
    for sl, ti, sm, tg in glyc:
        add(sl, ti, sm, "Glycolysis & Carbohydrate Metabolism", "sage_teal", tg, ["CHEBI:carbohydrate", "GO:0006096"])

    # --- Pentose Phosphate Pathway ---
    ppp = [
        ("d_ribulose_5_phosphate", "D-Ribulose-5-phosphate", "O=C(CO)[C@H](O)[C@H](O)COP(=O)(O)O", ["ru5p", "pentose_phosphate_pathway"]),
        ("d_xylulose_5_phosphate", "D-Xylulose-5-phosphate", "O=C(CO)[C@@H](O)[C@H](O)COP(=O)(O)O", ["xu5p", "pentose_phosphate_pathway"]),
        ("d_ribose_5_phosphate", "D-Ribose-5-phosphate", "O=P(O)(O)OC[C@H]1O[C@H](O)[C@H](O)[C@@H]1O", ["r5p", "pentose_phosphate_pathway"]),
        ("d_ribose_1_phosphate", "D-Ribose-1-phosphate", "OC[C@H]1O[C@H](OP(=O)(O)O)[C@H](O)[C@@H]1O", ["r1p", "purine_salvage"]),
        ("prpp", "5-Phospho-alpha-D-ribosyl 1-Pyrophosphate (PRPP)", "O=P(O)(O)OC[C@H]1O[C@H](OP(=O)(O)OP(=O)(O)O)[C@H](O)[C@@H]1O", ["prpp", "nucleotide_biosynthesis"]),
        ("d_erythrose_4_phosphate", "D-Erythrose-4-phosphate", "O=C[C@H](O)[C@H](O)COP(=O)(O)O", ["e4p", "pentose_phosphate_pathway", "shikimate"]),
        ("d_sedoheptulose_7_phosphate", "D-Sedoheptulose-7-phosphate", "O=C(CO)[C@@H](O)[C@H](O)[C@H](O)[C@H](O)COP(=O)(O)O", ["s7p", "pentose_phosphate_pathway"]),
        ("d_sedoheptulose_1_7_bisphosphate", "D-Sedoheptulose-1,7-bisphosphate", "O=C(COP(=O)(O)O)[C@@H](O)[C@H](O)[C@H](O)[C@H](O)COP(=O)(O)O", ["s17bp", "calvin_cycle", "ppp"]),
        ("d_ribose", "beta-D-Ribofuranose", "OC[C@H]1O[C@@H](O)[C@H](O)[C@@H]1O", ["ribose", "pentose", "rna_sugar"]),
        ("d_deoxyribose", "2-Deoxy-D-ribofuranose", "OC[C@H]1O[C@@H](O)C[C@@H]1O", ["deoxyribose", "dna_sugar"]),
        ("d_xylose", "alpha-D-Xylopyranose", "O[C@H]1OC[C@@H](O)[C@H](O)[C@H]1O", ["xylose", "pentose"]),
        ("l_arabinose", "alpha-L-Arabinopyranose", "O[C@@H]1OC[C@H](O)[C@@H](O)[C@H]1O", ["arabinose", "pentose"]),
        ("d_xylitol", "Xylitol", "OC[C@H](O)[C@@H](O)[C@H](O)CO", ["xylitol", "sugar_alcohol"]),
        ("d_ribitol", "Ribitol (Adonitol)", "OC[C@H](O)[C@H](O)[C@H](O)CO", ["ribitol", "flavin_precursor"]),
        ("meso_erythritol", "meso-Erythritol", "OC[C@H](O)[C@@H](O)CO", ["erythritol", "tetritol"]),
    ]
    for sl, ti, sm, tg in ppp:
        add(sl, ti, sm, "Pentose Phosphate Pathway", "sage_teal", tg, ["CHEBI:pentose", "GO:0006098"])

    # --- TCA Cycle, Glyoxylate, Ketone Bodies & CoA Core ---
    tca = [
        ("citric_acid", "Citric Acid", "O=C(O)CC(O)(CC(=O)O)C(=O)O", ["citrate", "tca_cycle", "tricarboxylic_acid"]),
        ("cis_aconitic_acid", "cis-Aconitic Acid", "O=C(O)C/C(=C\\C(=O)O)C(=O)O", ["aconitate", "tca_cycle", "aconitase"]),
        ("isocitric_acid", "Isocitric Acid", "O=C(O)C[C@@H](C(=O)O)[C@H](O)C(=O)O", ["isocitrate", "tca_cycle", "idh"]),
        ("oxalosuccinic_acid", "Oxalosuccinic Acid", "O=C(O)CC(C(=O)O)C(=O)C(=O)O", ["oxalosuccinate", "tca_cycle"]),
        ("alpha_ketoglutarate", "alpha-Ketoglutaric Acid (2-Oxoglutarate)", "O=C(O)CCC(=O)C(=O)O", ["akg", "tca_cycle", "dioxygenase_cofactor"]),
        ("l_2_hydroxyglutarate", "L-2-Hydroxyglutaric Acid", "O=C(O)CC[C@H](O)C(=O)O", ["l2hg", "oncometabolite"]),
        ("d_2_hydroxyglutarate", "D-2-Hydroxyglutaric Acid", "O=C(O)CC[C@@H](O)C(=O)O", ["d2hg", "oncometabolite", "idh_mutant"]),
        ("succinic_acid", "Succinic Acid", "O=C(O)CCC(=O)O", ["succinate", "tca_cycle", "complex_ii"]),
        ("fumaric_acid", "Fumaric Acid", "O=C(O)/C=C/C(=O)O", ["fumarate", "tca_cycle", "dicarboxylic_acid"]),
        ("maleic_acid", "Maleic Acid", "O=C(O)/C=C\\C(=O)O", ["maleate", "cis_dicarboxylic_acid"]),
        ("l_malic_acid", "L-Malic Acid", "O=C(O)C[C@H](O)C(=O)O", ["malate", "tca_cycle", "malate_aspartate_shuttle"]),
        ("d_malic_acid", "D-Malic Acid", "O=C(O)C[C@@H](O)C(=O)O", ["d_malate", "hydroxy_dicarboxylic_acid"]),
        ("oxaloacetic_acid", "Oxaloacetic Acid", "O=C(O)CC(=O)C(=O)O", ["oxaloacetate", "tca_cycle", "anaplerosis"]),
        ("glyoxylic_acid", "Glyoxylic Acid", "O=CC(=O)O", ["glyoxylate", "glyoxylate_cycle"]),
        ("itaconic_acid", "Itaconic Acid", "C=C(CC(=O)O)C(=O)O", ["itaconate", "immunometabolite", "irg1"]),
        ("mesaconic_acid", "Mesaconic Acid", "C/C(=C\\C(=O)O)C(=O)O", ["mesaconate", "itaconate_isomer"]),
        ("citraconic_acid", "Citraconic Acid", "C/C(=C/C(=O)O)C(=O)O", ["citraconate", "methylmaleate"]),
        ("methylmalonic_acid", "Methylmalonic Acid", "CC(C(=O)O)C(=O)O", ["mma", "b12_deficiency", "propionate_pathway"]),
        ("malonic_acid", "Malonic Acid", "O=C(O)CC(=O)O", ["malonate", "sdh_inhibitor"]),
        ("oxalic_acid", "Oxalic Acid", "O=C(O)C(=O)O", ["oxalate", "dicarboxylic_acid"]),
        ("acetoacetic_acid", "Acetoacetic Acid", "CC(=O)CC(=O)O", ["acetoacetate", "ketone_body"]),
        ("r_3_hydroxybutyric_acid", "(R)-3-Hydroxybutyric Acid (BHB)", "C[C@@H](O)CC(=O)O", ["bhb", "ketone_body", "hdac_inhibitor"]),
        ("s_3_hydroxybutyric_acid", "(S)-3-Hydroxybutyric Acid", "C[C@H](O)CC(=O)O", ["s_bhb", "hydroxy_acid"]),
        ("acetone", "Acetone", "CC(=O)C", ["acetone", "ketone_body"]),
        ("pantetheine", "D-Pantetheine", "CC(C)(CO)[C@@H](O)C(=O)NCCC(=O)NCCS", ["pantetheine", "coa_precursor"]),
        ("phosphopantetheine_4", "4'-Phosphopantetheine", "CC(C)(COP(=O)(O)O)[C@@H](O)C(=O)NCCC(=O)NCCS", ["4pp", "acp_prosthetic_group"]),
        ("s_acetyl_pantetheine", "S-Acetylpantetheine", "CC(=O)SCCNC(=O)CCNC(=O)[C@H](O)C(C)(C)CO", ["acetyl_thioester", "coa_analog"]),
        ("s_malonyl_pantetheine", "S-Malonylpantetheine", "O=C(O)CC(=O)SCCNC(=O)CCNC(=O)[C@H](O)C(C)(C)CO", ["malonyl_thioester", "fas_precursor"]),
        ("s_succinyl_pantetheine", "S-Succinylpantetheine", "O=C(O)CCC(=O)SCCNC(=O)CCNC(=O)[C@H](O)C(C)(C)CO", ["succinyl_thioester", "tca_analog"]),
        ("cysteamine", "Cysteamine", "NCCS", ["cysteamine", "coa_degradation"]),
        ("cystamine", "Cystamine", "NCCSSCCN", ["cystamine", "disulfide"]),
    ]
    for sl, ti, sm, tg in tca:
        add(sl, ti, sm, "TCA Cycle & Central Bioenergetics", "sage_teal", tg, ["CHEBI:carboxylic_acid", "GO:0006099"])

    # --- Urea Cycle, Polyamines & Guanidino Metabolites ---
    urea = [
        ("urea", "Urea", "NC(=O)N", ["urea", "urea_cycle", "nitrogen_excretion"]),
        ("carbamoyl_phosphate", "Carbamoyl Phosphate", "NC(=O)OP(=O)(O)O", ["carbamoyl_phosphate", "urea_cycle", "cps1"]),
        ("l_ornithine", "L-Ornithine", "NCCC[C@H](N)C(=O)O", ["ornithine", "urea_cycle", "non_canonical_aa"]),
        ("l_citrulline", "L-Citrulline", "NC(=O)NCCC[C@H](N)C(=O)O", ["citrulline", "urea_cycle", "nos_product"]),
        ("argininosuccinate", "L-Argininosuccinic Acid", "N=C(NCCC[C@H](N)C(=O)O)N[C@@H](CC(=O)O)C(=O)O", ["argininosuccinate", "urea_cycle"]),
        ("agmatine", "Agmatine", "NC(=N)NCCCCN", ["agmatine", "polyamine_precursor", "arginine_decarboxylase"]),
        ("putrescine", "Putrescine", "NCCCCN", ["putrescine", "polyamine", "odc1"]),
        ("cadaverine", "Cadaverine", "NCCCCCN", ["cadaverine", "diamine", "lysine_decarboxylase"]),
        ("spermidine", "Spermidine", "NCCCCNCCCN", ["spermidine", "polyamine", "autophagy"]),
        ("spermine", "Spermine", "NCCCNCCCCNCCCN", ["spermine", "polyamine", "chromatin"]),
        ("n1_acetylspermidine", "N1-Acetylspermidine", "CC(=O)NCCCNCCCCN", ["acetylspermidine", "polyamine_catabolism"]),
        ("n8_acetylspermidine", "N8-Acetylspermidine", "CC(=O)NCCCCNCCCN", ["acetylspermidine", "polyamine"]),
        ("n1_acetylspermine", "N1-Acetylspermine", "CC(=O)NCCCNCCCCNCCCN", ["acetylspermine", "polyamine"]),
        ("creatine", "Creatine", "CN(CC(=O)O)C(=N)N", ["creatine", "phosphagen", "bioenergetics"]),
        ("phosphocreatine", "Phosphocreatine", "CN(CC(=O)O)C(=N)NP(=O)(O)O", ["phosphocreatine", "atp_buffer"]),
        ("creatinine", "Creatinine", "CN1CC(=O)N=C1N", ["creatinine", "renal_biomarker"]),
        ("guanidinoacetate", "Guanidinoacetic Acid", "NC(=N)NCC(=O)O", ["guanidinoacetate", "creatine_precursor"]),
        ("adma", "Asymmetric Dimethylarginine (ADMA)", "CN(C)C(=N)NCCC[C@H](N)C(=O)O", ["adma", "nos_inhibitor", "methylarginine"]),
        ("sdma", "Symmetric Dimethylarginine (SDMA)", "CNC(=NC)NCCC[C@H](N)C(=O)O", ["sdma", "methylarginine", "prmt5"]),
        ("l_nmma", "NG-Monomethyl-L-arginine (L-NMMA)", "CNC(=N)NCCC[C@H](N)C(=O)O", ["nmma", "nos_inhibitor"]),
        ("l_homoarginine", "L-Homoarginine", "NC(=N)NCCCC[C@H](N)C(=O)O", ["homoarginine", "guanidino_aa"]),
        ("l_canavanine", "L-Canavanine", "NC(=N)NOCC[C@H](N)C(=O)O", ["canavanine", "arginine_analog"]),
    ]
    for sl, ti, sm, tg in urea:
        add(sl, ti, sm, "Urea Cycle & Polyamine Metabolism", "terracotta", tg, ["CHEBI:polyamine", "GO:0000050"])

    # --- Folate, One-Carbon, Methionine & Transsulfuration ---
    one_c = [
        ("folic_acid", "Folic Acid (Vitamin B9)", "Nc1nc2ncc(CNc3ccc(C(=O)N[C@@H](CCC(=O)O)C(=O)O)cc3)nc2c(=O)[nH]1", ["folate", "vitamin_b9", "one_carbon"]),
        ("dihydrofolate", "7,8-Dihydrofolic Acid (DHF)", "Nc1nc2NCC(CNc3ccc(C(=O)N[C@@H](CCC(=O)O)C(=O)O)cc3)=Nc2c(=O)[nH]1", ["dhf", "folate_cycle", "dhfr"]),
        ("tetrahydrofolate", "5,6,7,8-Tetrahydrofolic Acid (THF)", "Nc1nc2NCC(CNc3ccc(C(=O)N[C@@H](CCC(=O)O)C(=O)O)cc3)Nc2c(=O)[nH]1", ["thf", "folate_cycle", "one_carbon"]),
        ("methyl_thf_5", "5-Methyltetrahydrofolic Acid (5-MTHF)", "CN1c2c(nc(N)[nH]c2=O)NCC1CNc1ccc(C(=O)N[C@@H](CCC(=O)O)C(=O)O)cc1", ["5mthf", "mthfr", "one_carbon"]),
        ("formyl_thf_10", "10-Formyltetrahydrofolic Acid", "O=CN(CC1CNc2nc(N)[nH]c(=O)c2N1)c1ccc(C(=O)N[C@@H](CCC(=O)O)C(=O)O)cc1", ["10formyl_thf", "purine_synthesis"]),
        ("paba", "4-Aminobenzoic Acid (PABA)", "Nc1ccc(C(=O)O)cc1", ["paba", "folate_precursor"]),
        ("pterin", "Pterin", "Nc1nc2nccnc2c(=O)[nH]1", ["pterin", "pteridine"]),
        ("biopterin", "L-Biopterin", "C[C@@H](O)[C@@H](O)c1cnc2nc(N)[nH]c(=O)c2n1", ["biopterin", "pteridine"]),
        ("tetrahydrobiopterin", "Tetrahydrobiopterin (BH4)", "C[C@@H](O)[C@@H](O)[C@H]1CNc2nc(N)[nH]c(=O)c2N1", ["bh4", "nos_cofactor", "hydroxylase_cofactor"]),
        ("neopterin", "D-Neopterin", "Nc1nc2ncc([C@H](O)[C@@H](O)CO)nc2c(=O)[nH]1", ["neopterin", "macrophage_activation"]),
        ("sam", "S-Adenosyl-L-methionine (SAM)", "C[S+](CC[C@H](N)C(=O)[O-])C[C@H]1O[C@@H](n2cnc3c(N)ncnc32)[C@H](O)[C@@H]1O", ["sam", "methyl_donor", "epigenetics"]),
        ("sah", "S-Adenosyl-L-homocysteine (SAH)", "Nc1ncnc2c1ncn2[C@@H]1O[C@H](CSCC[C@H](N)C(=O)O)[C@@H](O)[C@H]1O", ["sah", "methyltransferase_product"]),
        ("mta_5", "5'-Methylthioadenosine (MTA)", "CSCC1OC(n2cnc3c(N)ncnc32)C(O)C1O", ["mta", "methionine_salvage", "mtap"]),
        ("l_homocysteine", "L-Homocysteine", "N[C@@H](CCS)C(=O)O", ["homocysteine", "methionine_cycle"]),
        ("l_cystathionine", "L-Cystathionine", "N[C@@H](CCSCC[C@H](N)C(=O)O)C(=O)O", ["cystathionine", "transsulfuration"]),
        ("l_cysteinesulfinic_acid", "L-Cysteine Sulfinic Acid", "N[C@@H](CS(=O)O)C(=O)O", ["cysteine_sulfinate", "taurine_pathway"]),
        ("hypotaurine", "Hypotaurine", "NCCS(=O)O", ["hypotaurine", "sulfinic_acid"]),
        ("taurine", "Taurine", "NCCS(=O)(=O)O", ["taurine", "osmolyte", "bile_conjugation"]),
        ("homotaurine", "Homotaurine (Tramiprosate)", "NCCCS(=O)(=O)O", ["homotaurine", "sulfonic_acid"]),
        ("betaine", "Betaine (Trimethylglycine)", "C[N+](C)(C)CC(=O)[O-]", ["betaine", "osmolyte", "methyl_donor"]),
        ("dimethylglycine", "N,N-Dimethylglycine", "CN(C)CC(=O)O", ["dmg", "betaine_catabolism"]),
        ("sarcosine", "Sarcosine (N-Methylglycine)", "CNCC(=O)O", ["sarcosine", "one_carbon"]),
        ("choline", "Choline", "C[N+](C)(C)CCO", ["choline", "phospholipid_precursor"]),
        ("phosphocholine", "Phosphocholine", "C[N+](C)(C)CCOP(=O)(O)[O-]", ["phosphocholine", "kennedy_pathway"]),
        ("acetylcholine", "Acetylcholine", "CC(=O)OCC[N+](C)(C)C", ["acetylcholine", "neurotransmitter"]),
        ("ethanolamine", "Ethanolamine", "NCCO", ["ethanolamine", "phospholipid_headgroup"]),
        ("phosphoethanolamine", "Phosphoethanolamine", "NCCOP(=O)(O)O", ["phosphoethanolamine", "kennedy_pathway"]),
        ("glycerophosphocholine", "sn-Glycero-3-phosphocholine", "C[N+](C)(C)CCOP(=O)([O-])OC[C@@H](O)CO", ["gpc", "osmolyte", "membrane_turnover"]),
    ]
    for sl, ti, sm, tg in one_c:
        add(sl, ti, sm, "One-Carbon, Folate & Transsulfuration", "muted_ochre", tg, ["CHEBI:cofactor", "GO:0006730"])

    # --- Purine & Pyrimidine De Novo / Salvage Intermediates ---
    pur_pyr = [
        ("carbamoyl_l_aspartate", "N-Carbamoyl-L-aspartic Acid", "NC(=O)N[C@@H](CC(=O)O)C(=O)O", ["carbamoyl_aspartate", "pyrimidine_synthesis"]),
        ("l_dihydroorotate", "L-Dihydroorotic Acid", "O=C(O)[C@@H]1CC(=O)NC(=O)N1", ["dihydroorotate", "dhodh", "pyrimidine_synthesis"]),
        ("orotic_acid", "Orotic Acid", "O=C(O)c1cc(=O)[nH]c(=O)[nH]1", ["orotate", "pyrimidine_synthesis"]),
        ("aica", "5-Aminoimidazole-4-carboxamide (AICA)", "NC(=O)c1nc[nH]c1N", ["aica", "purine_precursor"]),
        ("aicar", "AICAR (5-Aminoimidazole-4-carboxamide Ribonucleotide)", "NC(=O)c1ncn([C@@H]2O[C@H](COP(=O)(O)O)[C@@H](O)[C@H]2O)c1N", ["aicar", "zmp", "ampk_activator"]),
        ("phosphoribosylamine", "5-Phospho-beta-D-ribosylamine (PRA)", "N[C@@H]1O[C@H](COP(=O)(O)O)[C@@H](O)[C@H]1O", ["pra", "purine_de_novo"]),
        ("gar_met", "Glycinamide Ribonucleotide (GAR)", "NCC(=O)N[C@@H]1O[C@H](COP(=O)(O)O)[C@@H](O)[C@H]1O", ["gar", "purine_de_novo"]),
        ("fgar_met", "Formylglycinamide Ribonucleotide (FGAR)", "O=CNCC(=O)N[C@@H]1O[C@H](COP(=O)(O)O)[C@@H](O)[C@H]1O", ["fgar", "purine_de_novo"]),
        ("uric_acid", "Uric Acid", "O=c1[nH]c2[nH]c(=O)[nH]c2c(=O)[nH]1", ["urate", "purine_catabolism", "antioxidant"]),
        ("allantoin", "Allantoin", "NC(=O)NC1NC(=O)NC1=O", ["allantoin", "urate_oxidation"]),
        ("ureidopropionate", "3-Ureidopropionic Acid", "NC(=O)NCCC(=O)O", ["ureidopropionate", "pyrimidine_catabolism"]),
        ("beta_ureidoisobutyrate", "3-Ureidoisobutyric Acid", "CC(CNC(=O)N)C(=O)O", ["ureidoisobutyrate", "thymine_catabolism"]),
        ("dihydrothymine", "5,6-Dihydrothymine", "CC1CNC(=O)NC1=O", ["dihydrothymine", "dpd_pathway"]),
        ("baiba", "3-Aminoisobutyric Acid (BAIBA)", "CC(CN)C(=O)O", ["baiba", "myokine", "thymine_catabolism"]),
    ]
    for sl, ti, sm, tg in pur_pyr:
        add(sl, ti, sm, "Purine & Pyrimidine Intermediates", "dusty_plum", tg, ["CHEBI:nucleobase", "GO:0009117"], category="dna-rna-crispr")

    # --- B-Vitamins, Cofactors, Redox & Antioxidants ---
    cof = [
        ("thiamine", "Thiamine (Vitamin B1)", "Cc1ncc(C[n+]2csc(CCO)c2C)c(N)n1", ["thiamine", "vitamin_b1", "cofactor"]),
        ("thiamine_monophosphate", "Thiamine Monophosphate (TMP)", "Cc1ncc(C[n+]2csc(CCOP(=O)(O)[O-])c2C)c(N)n1", ["tmp", "vitamin_b1"]),
        ("thiamine_pyrophosphate", "Thiamine Pyrophosphate (TPP)", "Cc1ncc(C[n+]2csc(CCOP(=O)(O)OP(=O)(O)[O-])c2C)c(N)n1", ["tpp", "pdh_cofactor", "transketolase"]),
        ("riboflavin", "Riboflavin (Vitamin B2)", "Cc1cc2nc3c(=O)[nH]c(=O)nc3n(C[C@H](O)[C@H](O)[C@H](O)CO)c2cc1C", ["riboflavin", "vitamin_b2", "flavin"]),
        ("fmn", "Flavin Mononucleotide (FMN)", "Cc1cc2nc3c(=O)[nH]c(=O)nc3n(C[C@H](O)[C@H](O)[C@H](O)COP(=O)(O)O)c2cc1C", ["fmn", "flavin", "complex_i"]),
        ("lumichrome", "Lumichrome", "Cc1cc2nc3c(=O)[nH]c(=O)nc3[nH]c2cc1C", ["lumichrome", "flavin_photoproduct"]),
        ("lumiflavin", "Lumiflavin", "Cc1cc2nc3c(=O)[nH]c(=O)nc3n(C)c2cc1C", ["lumiflavin", "isoalloxazine"]),
        ("nicotinic_acid", "Nicotinic Acid (Niacin, Vitamin B3)", "O=C(O)c1cccnc1", ["niacin", "vitamin_b3", "nad_precursor"]),
        ("nicotinamide", "Nicotinamide", "NC(=O)c1cccnc1", ["nam", "vitamin_b3", "sirtuin_inhibitor"]),
        ("nicotinamide_riboside", "Nicotinamide Riboside (NR)", "NC(=O)c1ccc[n+]([C@@H]2O[C@H](CO)[C@@H](O)[C@H]2O)c1", ["nr", "nad_precursor"]),
        ("nmn", "Nicotinamide Mononucleotide (NMN)", "NC(=O)c1ccc[n+]([C@@H]2O[C@H](COP(=O)(O)[O-])[C@@H](O)[C@H]2O)c1", ["nmn", "nad_salvage"]),
        ("namn", "Nicotinic Acid Mononucleotide (NaMN)", "O=C([O-])c1ccc[n+]([C@@H]2O[C@H](COP(=O)(O)O)[C@@H](O)[C@H]2O)c1", ["namn", "nad_precursor"]),
        ("nad_plus", "Nicotinamide Adenine Dinucleotide (NAD+)", "NC(=O)c1ccc[n+]([C@@H]2O[C@H](COP(=O)([O-])OP(=O)(O)OC[C@H]3O[C@@H](n4cnc5c(N)ncnc45)[C@H](O)[C@@H]3O)[C@@H](O)[C@H]2O)c1", ["nad", "redox_cofactor", "dehydrogenase"]),
        ("nadh", "Reduced NAD (NADH)", "NC(=O)C1=CN([C@@H]2O[C@H](COP(=O)(O)OP(=O)(O)OC[C@H]3O[C@@H](n4cnc5c(N)ncnc45)[C@H](O)[C@@H]3O)[C@@H](O)[C@H]2O)C=CC1", ["nadh", "redox_cofactor", "complex_i"]),
        ("n1_methylnicotinamide", "N1-Methylnicotinamide", "C[n+]1cccc(C(=O)N)c1", ["mnam", "nnmt_product"]),
        ("trigonelline", "Trigonelline", "C[n+]1cccc(C(=O)[O-])c1", ["trigonelline", "nicotinate_betaine"]),
        ("pantothenic_acid", "D-Pantothenic Acid (Vitamin B5)", "CC(C)(CO)[C@@H](O)C(=O)NCCC(=O)O", ["pantothenate", "vitamin_b5", "coa_precursor"]),
        ("panthenol", "D-Panthenol", "CC(C)(CO)[C@@H](O)C(=O)NCCCO", ["panthenol", "provitamin_b5"]),
        ("pyridoxine", "Pyridoxine (Vitamin B6)", "Cc1ncc(CO)c(CO)c1O", ["pyridoxine", "vitamin_b6"]),
        ("pyridoxal", "Pyridoxal", "Cc1ncc(CO)c(C=O)c1O", ["pyridoxal", "vitamin_b6"]),
        ("pyridoxamine", "Pyridoxamine", "Cc1ncc(CO)c(CN)c1O", ["pyridoxamine", "vitamin_b6"]),
        ("plp", "Pyridoxal 5'-Phosphate (PLP)", "Cc1ncc(COP(=O)(O)O)c(C=O)c1O", ["plp", "transaminase_cofactor", "vitamin_b6"]),
        ("pmp", "Pyridoxamine 5'-Phosphate (PMP)", "Cc1ncc(COP(=O)(O)O)c(CN)c1O", ["pmp", "transaminase_cofactor"]),
        ("pnp", "Pyridoxine 5'-Phosphate (PNP)", "Cc1ncc(COP(=O)(O)O)c(CO)c1O", ["pnp", "vitamin_b6"]),
        ("pyridoxic_acid_4", "4-Pyridoxic Acid", "Cc1ncc(CO)c(C(=O)O)c1O", ["4pa", "vitamin_b6_catabolite"]),
        ("biotin", "D-Biotin (Vitamin B7)", "O=C(O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", ["biotin", "vitamin_b7", "carboxylase_cofactor"]),
        ("dethiobiotin", "Dethiobiotin", "C[C@@H]1NC(=O)N[C@@H]1CCCCCC(=O)O", ["dethiobiotin", "biotin_precursor"]),
        ("biocytin", "Biocytin (Epsilon-N-biotinyl-L-lysine)", "N[C@@H](CCCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12)C(=O)O", ["biocytin", "biotinidase"]),
        ("alpha_lipoic_acid", "(R)-alpha-Lipoic Acid", "O=C(O)CCCC[C@@H]1CCSS1", ["lipoate", "pdh_cofactor", "antioxidant"]),
        ("dihydrolipoic_acid", "(R)-Dihydrolipoic Acid (DHLA)", "O=C(O)CCCC[C@@H](S)CCS", ["dhla", "dithiol", "antioxidant"]),
        ("lipoamide", "(R)-Lipoamide", "NC(=O)CCCC[C@@H]1CCSS1", ["lipoamide", "pdh_e2"]),
        ("l_ascorbic_acid", "L-Ascorbic Acid (Vitamin C)", "O=C1O[C@H]([C@@H](O)CO)C(O)=C1O", ["ascorbate", "vitamin_c", "antioxidant"]),
        ("dehydroascorbic_acid", "Dehydro-L-ascorbic Acid", "O=C1O[C@H]([C@@H](O)CO)C(=O)C1=O", ["dha_vitc", "oxidized_ascorbate"]),
        ("glutathione_gsh", "Glutathione (Reduced, GSH)", "N[C@@H](CCC(=O)N[C@@H](CS)C(=O)NCC(=O)O)C(=O)O", ["gsh", "glutathione", "redox_buffer"]),
        ("glutathione_gssg", "Glutathione Disulfide (GSSG)", "N[C@@H](CCC(=O)N[C@@H](CSSC[C@H](NC(=O)CC[C@H](N)C(=O)O)C(=O)NCC(=O)O)C(=O)NCC(=O)O)C(=O)O", ["gssg", "oxidative_stress", "disulfide"]),
        ("ophthalmic_acid", "Ophthalmic Acid", "CC[C@H](NC(=O)CC[C@H](N)C(=O)O)C(=O)NCC(=O)O", ["ophthalmic_acid", "gsh_analog", "oxidative_stress"]),
        ("s_nitrosoglutathione", "S-Nitrosoglutathione (GSNO)", "N[C@@H](CCC(=O)N[C@@H](CSN=O)C(=O)NCC(=O)O)C(=O)O", ["gsno", "nitric_oxide_donor"]),
        ("s_methylglutathione", "S-Methylglutathione", "CSCC(NC(=O)CC[C@H](N)C(=O)O)C(=O)NCC(=O)O", ["s_methyl_gsh", "glutathione_conjugate"]),
        ("s_lactoylglutathione", "S-D-Lactoylglutathione", "C[C@@H](O)C(=O)SC[C@H](NC(=O)CC[C@H](N)C(=O)O)C(=O)NCC(=O)O", ["glyoxalase_intermediate"]),
        ("ergothioneine", "L-Ergothioneine", "C[N+](C)(C)[C@@H](Cc1c[nH]c(=S)[nH]1)C(=O)[O-]", ["ergothioneine", "thione_antioxidant"]),
        ("coenzyme_q0", "Coenzyme Q0 (Ubiquinone Core)", "COC1=C(OC)C(=O)C(C)=CC1=O", ["ubiquinone", "coq0", "quinone"]),
        ("coenzyme_q1", "Coenzyme Q1", "CC(C)=CCC1=C(C)C(=O)C(OC)=C(OC)C1=O", ["coq1", "ubiquinone", "etc"]),
        ("menadione", "Menadione (Vitamin K3)", "CC1=CC(=O)c2ccccc2C1=O", ["menadione", "naphthoquinone", "vitamin_k"]),
        ("pqq", "Pyrroloquinoline Quinone (PQQ)", "O=C(O)c1cc2c(c(=O)c(=O)c3[nH]c(C(=O)O)cc23)nc1C(=O)O", ["pqq", "redox_cofactor"]),
    ]
    for sl, ti, sm, tg in cof:
        add(sl, ti, sm, "B-Vitamins, Cofactors & Redox", "muted_ochre", tg, ["CHEBI:coenzyme", "GO:0051186"])

    # --- Neurotransmitters, Biogenic Amines, Kynurenine & Carnitine ---
    neuro = [
        ("l_carnitine", "L-Carnitine", "C[N+](C)(C)C[C@H](O)CC(=O)[O-]", ["carnitine", "beta_oxidation", "mitochondria"]),
        ("d_carnitine", "D-Carnitine", "C[N+](C)(C)C[C@@H](O)CC(=O)[O-]", ["d_carnitine", "carnitine_enantiomer"]),
        ("gaba", "gamma-Aminobutyric Acid (GABA)", "NCCCC(=O)O", ["gaba", "inhibitory_neurotransmitter"]),
        ("succinic_semialdehyde", "Succinic Semialdehyde", "O=CCCC(=O)O", ["gaba_shunt", "aldehyde"]),
        ("ghb", "gamma-Hydroxybutyric Acid (GHB)", "OCCCC(=O)O", ["ghb", "gaba_metabolite"]),
        ("histamine", "Histamine", "NCCc1c[nH]cn1", ["histamine", "biogenic_amine", "mast_cell"]),
        ("n_methylhistamine_1", "1-Methylhistamine", "Cn1cncc1CCN", ["methylhistamine", "hnmt_product"]),
        ("imidazole_4_acetic_acid", "Imidazole-4-acetic Acid", "O=C(O)Cc1c[nH]cn1", ["histamine_catabolite"]),
        ("urocanic_acid", "trans-Urocanic Acid", "O=C(O)/C=C/c1c[nH]cn1", ["urocanate", "histidine_catabolism"]),
        ("l_dopa", "L-DOPA (Levodopa)", "N[C@@H](Cc1ccc(O)c(O)c1)C(=O)O", ["l_dopa", "catecholamine_precursor"]),
        ("dopamine", "Dopamine", "NCCc1ccc(O)c(O)c1", ["dopamine", "catecholamine", "neurotransmitter"]),
        ("norepinephrine", "L-Norepinephrine", "NC[C@H](O)c1ccc(O)c(O)c1", ["norepinephrine", "catecholamine"]),
        ("epinephrine", "L-Epinephrine", "CNC[C@H](O)c1ccc(O)c(O)c1", ["epinephrine", "adrenaline", "catecholamine"]),
        ("methoxytyramine_3", "3-Methoxytyramine", "COc1cc(CCN)ccc1O", ["3mt", "dopamine_metabolite"]),
        ("normetanephrine", "Normetanephrine", "COc1cc([C@H](O)CN)ccc1O", ["normetanephrine", "comt_product"]),
        ("metanephrine", "Metanephrine", "COc1cc([C@H](O)CNC)ccc1O", ["metanephrine", "comt_product"]),
        ("dopac", "3,4-Dihydroxyphenylacetic Acid (DOPAC)", "O=C(O)Cc1ccc(O)c(O)c1", ["dopac", "dopamine_catabolite"]),
        ("hva", "Homovanillic Acid (HVA)", "COc1cc(CC(=O)O)ccc1O", ["hva", "dopamine_catabolite"]),
        ("vma", "Vanillylmandelic Acid (VMA)", "COc1cc(C(O)C(=O)O)ccc1O", ["vma", "catecholamine_catabolite"]),
        ("tyramine", "Tyramine", "NCCc1ccc(O)cc1", ["tyramine", "trace_amine"]),
        ("octopamine", "Octopamine", "NCC(O)c1ccc(O)cc1", ["octopamine", "trace_amine"]),
        ("phenethylamine", "2-Phenethylamine", "NCCc1ccccc1", ["pea", "trace_amine"]),
        ("tryptamine", "Tryptamine", "NCCc1c[nH]c2ccccc12", ["tryptamine", "indoleamine"]),
        ("serotonin", "Serotonin (5-HT)", "NCCc1c[nH]c2ccc(O)cc12", ["serotonin", "5ht", "neurotransmitter"]),
        ("hydroxytryptophan_5", "5-Hydroxy-L-tryptophan (5-HTP)", "N[C@@H](Cc1c[nH]c2ccc(O)cc12)C(=O)O", ["5htp", "serotonin_precursor"]),
        ("hiaa_5", "5-Hydroxyindole-3-acetic Acid (5-HIAA)", "O=C(O)Cc1c[nH]c2ccc(O)cc12", ["5hiaa", "serotonin_catabolite"]),
        ("n_acetylserotonin", "N-Acetylserotonin", "CC(=O)NCCc1c[nH]c2ccc(O)cc12", ["melatonin_precursor"]),
        ("melatonin", "Melatonin", "COc1ccc2[nH]cc(CCNC(C)=O)c2c1", ["melatonin", "circadian_hormone"]),
        ("hydroxymelatonin_6", "6-Hydroxymelatonin", "COc1cc(O)c2[nH]cc(CCNC(C)=O)c2c1", ["melatonin_metabolite"]),
        ("l_kynurenine", "L-Kynurenine", "N[C@@H](CC(=O)c1ccccc1N)C(=O)O", ["kynurenine", "ido1", "tryptophan_pathway"]),
        ("n_formylkynurenine", "N-Formyl-L-kynurenine", "N[C@@H](CC(=O)c1ccccc1NC=O)C(=O)O", ["formylkynurenine", "ido1_product"]),
        ("hydroxykynurenine_3", "3-Hydroxy-L-kynurenine", "N[C@@H](CC(=O)c1cccc(O)c1N)C(=O)O", ["3hk", "kynurenine_pathway"]),
        ("kynurenic_acid", "Kynurenic Acid", "O=C(O)c1cc(=O)c2ccccc2[nH]1", ["kyna", "nmda_antagonist"]),
        ("xanthurenic_acid", "Xanthurenic Acid", "O=C(O)c1cc(=O)c2cccc(O)c2[nH]1", ["xanthurenate", "kynurenine_pathway"]),
        ("anthranilic_acid", "Anthranilic Acid", "Nc1ccccc1C(=O)O", ["anthranilate", "tryptophan_biosynthesis"]),
        ("hydroxyanthranilic_acid_3", "3-Hydroxyanthranilic Acid", "Nc1c(O)cccc1C(=O)O", ["3haa", "kynurenine_pathway"]),
        ("quinolinic_acid", "Quinolinic Acid", "O=C(O)c1cccnc1C(=O)O", ["quinolinate", "nad_de_novo"]),
        ("picolinic_acid", "Picolinic Acid", "O=C(O)c1ccccn1", ["picolinate", "kynurenine_pathway"]),
        ("indole", "Indole", "c1ccc2[nH]ccc2c1", ["indole", "microbiome_metabolite"]),
        ("indole_3_acetic_acid", "Indole-3-acetic Acid (IAA)", "O=C(O)Cc1c[nH]c2ccccc12", ["iaa", "auxin", "ahr_ligand"]),
        ("indole_3_propionic_acid", "Indole-3-propionic Acid (IPA)", "O=C(O)CCc1c[nH]c2ccccc12", ["ipa", "microbiome_antioxidant"]),
        ("indole_3_lactic_acid", "Indole-3-lactic Acid", "O=C(O)[C@H](O)Cc1c[nH]c2ccccc12", ["ila", "microbiome_metabolite"]),
        ("indole_3_pyruvic_acid", "Indole-3-pyruvic Acid", "O=C(O)C(=O)Cc1c[nH]c2ccccc12", ["ipy", "tryptophan_transamination"]),
        ("indole_3_carbaldehyde", "Indole-3-carboxaldehyde", "O=Cc1c[nH]c2ccccc12", ["iaid", "ahr_ligand"]),
        ("indoxyl_sulfate", "Indoxyl Sulfate", "O=S(=O)(O)Oc1c[nH]c2ccccc12", ["indoxyl_sulfate", "uremic_toxin"]),
        ("skatole", "Skatole (3-Methylindole)", "Cc1c[nH]c2ccccc12", ["skatole", "microbiome_metabolite"]),
        ("phenylacetic_acid", "Phenylacetic Acid", "O=C(O)Cc1ccccc1", ["phenylacetate", "phenylalanine_catabolite"]),
        ("hippuric_acid", "Hippuric Acid", "O=C(O)CNC(=O)c1ccccc1", ["hippurate", "glycine_conjugate"]),
        ("benzoic_acid", "Benzoic Acid", "O=C(O)c1ccccc1", ["benzoate", "aromatic_acid"]),
        ("hydroxyphenylacetic_acid_4", "4-Hydroxyphenylacetic Acid", "O=C(O)Cc1ccc(O)cc1", ["4hpaa", "tyrosine_catabolite"]),
        ("homogentisic_acid", "Homogentisic Acid", "O=C(O)Cc1cc(O)ccc1O", ["homogentisate", "tyrosine_catabolism"]),
        ("p_cresol", "p-Cresol", "Cc1ccc(O)cc1", ["p_cresol", "microbiome_metabolite"]),
        ("p_cresyl_sulfate", "p-Cresyl Sulfate", "Cc1ccc(OS(=O)(=O)O)cc1", ["p_cresyl_sulfate", "uremic_toxin"]),
        ("trimethylamine", "Trimethylamine (TMA)", "CN(C)C", ["tma", "microbiome_metabolite"]),
        ("tmao", "Trimethylamine N-Oxide (TMAO)", "C[N+](C)(C)[O-]", ["tmao", "osmolyte", "cardiometabolic"]),
    ]
    for sl, ti, sm, tg in neuro:
        add(sl, ti, sm, "Neurotransmitters, Kynurenine & Biogenic Amines", "terracotta", tg, ["CHEBI:neurotransmitter", "GO:0042133"])

    return items


# =============================================================================
# SECTION 2: CANONICAL, NON-CANONICAL & PTM AMINO ACIDS (~230 icons)
# =============================================================================

# Canonical 20 amino acids: (code1, code3, name, sidechain_smiles_template)
# Templates use {r1}, {r2} for ring indices so they compose cleanly into peptides.
CANONICAL_AA: List[Tuple[str, str, str, str]] = [
    ("G", "gly", "Glycine", ""),
    ("A", "ala", "Alanine", "C"),
    ("V", "val", "Valine", "C(C)C"),
    ("L", "leu", "Leucine", "CC(C)C"),
    ("I", "ile", "Isoleucine", "[C@@H](C)CC"),
    ("P", "pro", "Proline", "PRO"),
    ("F", "phe", "Phenylalanine", "Cc{r1}ccccc{r1}"),
    ("Y", "tyr", "Tyrosine", "Cc{r1}ccc(O)cc{r1}"),
    ("W", "trp", "Tryptophan", "Cc{r1}c[nH]c{r2}ccccc{r1}{r2}"),
    ("S", "ser", "Serine", "CO"),
    ("T", "thr", "Threonine", "[C@H](O)C"),
    ("C", "cys", "Cysteine", "CS"),
    ("M", "met", "Methionine", "CCSC"),
    ("N", "asn", "Asparagine", "CC(=O)N"),
    ("Q", "gln", "Glutamine", "CCC(=O)N"),
    ("D", "asp", "Aspartate", "CC(=O)O"),
    ("E", "glu", "Glutamate", "CCC(=O)O"),
    ("K", "lys", "Lysine", "CCCCN"),
    ("R", "arg", "Arginine", "CCCNC(=N)N"),
    ("H", "his", "Histidine", "Cc{r1}c[nH]cn{r1}"),
]


def aa_residue_smiles(
    sc_tmpl: str,
    *,
    n_prefix: str = "",
    c_suffix: str = "O",
    r1: int = 1,
    r2: int = 2,
    is_d: bool = False,
) -> str:
    """Build exact SMILES for a single residue or peptide unit."""
    chiral = "@" if is_d else "@@"
    pro_chiral = "@@" if is_d else "@"
    if sc_tmpl == "":
        return f"{n_prefix}NCC(=O){c_suffix}"
    if sc_tmpl == "PRO":
        return f"{n_prefix}N{r1}CCC[C{pro_chiral}H]{r1}C(=O){c_suffix}"
    sc = sc_tmpl.format(r1=r1, r2=r2)
    return f"{n_prefix}N[C{chiral}H]({sc})C(=O){c_suffix}"


def build_amino_acids() -> List[MolSpec]:
    items: List[MolSpec] = []

    def add(slug: str, title: str, smiles: str, collection: str, tags: List[str], palette: str = "slate_blue") -> None:
        items.append((slug, title, smiles, "proteins-molecules", collection, palette, tags, ["CHEBI:amino_acid", "GO:0006520"]))

    # 1. All 20 Canonical L-Amino Acids
    for c1, c3, name, sc in CANONICAL_AA:
        smi = aa_residue_smiles(sc)
        prefix_l = "" if c1 == "G" else "L-"
        add(f"l_aa_{c3}", f"{prefix_l}{name}", smi, "Canonical L-Amino Acids", ["amino_acid", c3, name.lower(), "proteinogenic"])

    # 2. All 19 Chiral D-Amino Acids
    for c1, c3, name, sc in CANONICAL_AA:
        if c1 == "G":
            continue
        smi = aa_residue_smiles(sc, is_d=True)
        add(f"d_aa_{c3}", f"D-{name}", smi, "D-Amino Acids", ["d_amino_acid", c3, name.lower(), "peptidoglycan"])

    # 3. Non-Canonical & Metabolic Amino Acids
    non_canon = [
        ("l_selenocysteine", "L-Selenocysteine (Sec)", "N[C@@H](C[SeH])C(=O)O", ["selenocysteine", "21st_aa"]),
        ("l_selenomethionine", "L-Selenomethionine", "C[Se]CC[C@H](N)C(=O)O", ["selenomethionine", "selenium"]),
        ("l_pyrrolysine", "L-Pyrrolysine (Pyl)", "C[C@@H]1CC=N[C@H]1C(=O)NCCCC[C@H](N)C(=O)O", ["pyrrolysine", "22nd_aa"]),
        ("beta_alanine", "beta-Alanine", "NCCC(=O)O", ["beta_alanine", "carnosine_precursor"]),
        ("l_norvaline", "L-Norvaline", "CCC[C@H](N)C(=O)O", ["norvaline", "non_canonical_aa"]),
        ("l_norleucine", "L-Norleucine", "CCCC[C@H](N)C(=O)O", ["norleucine", "non_canonical_aa"]),
        ("l_2_aminobutyric_acid", "L-2-Aminobutyric Acid (Abu)", "CC[C@H](N)C(=O)O", ["abu", "ophthalmic_precursor"]),
        ("l_2_aminoadipic_acid", "L-2-Aminoadipic Acid", "N[C@@H](CCCC(=O)O)C(=O)O", ["aminoadipate", "lysine_catabolism"]),
        ("l_2_aminopimelic_acid", "L-2-Aminopimelic Acid", "N[C@@H](CCCCC(=O)O)C(=O)O", ["aminopimelate", "dicarboxylic_aa"]),
        ("l_dab", "L-2,4-Diaminobutyric Acid (Dab)", "NCC[C@H](N)C(=O)O", ["dab", "basic_aa"]),
        ("l_dap", "L-2,3-Diaminopropionic Acid (Dap)", "NC[C@H](N)C(=O)O", ["dap", "basic_aa"]),
        ("l_pipecolic_acid", "L-Pipecolic Acid", "O=C(O)[C@@H]1CCCCN1", ["pipecolate", "lysine_catabolism"]),
        ("l_azetidine_2_carboxylic_acid", "L-Azetidine-2-carboxylic Acid", "O=C(O)[C@@H]1CCN1", ["aze", "proline_analog"]),
        ("l_homoserine", "L-Homoserine", "N[C@@H](CCO)C(=O)O", ["homoserine", "threonine_precursor"]),
        ("l_homoserine_lactone", "L-Homoserine Lactone", "N[C@H]1CCOC1=O", ["hsl", "quorum_sensing"]),
        ("l_thiaproline", "L-Thiaproline (Thiazolidine-4-carboxylate)", "O=C(O)[C@@H]1CSCN1", ["thiaproline", "proline_analog"]),
        ("l_penicillamine", "D-Penicillamine", "CC(C)(S)[C@@H](N)C(=O)O", ["penicillamine", "chelator"]),
        ("l_ethionine", "L-Ethionine", "CCSCC[C@H](N)C(=O)O", ["ethionine", "methionine_analog"]),
        ("l_cyclohexylalanine", "L-Cyclohexylalanine", "N[C@@H](CC1CCCCC1)C(=O)O", ["cha", "hydrophobic_aa"]),
        ("l_phenylglycine", "L-Phenylglycine", "N[C@@H](c1ccccc1)C(=O)O", ["phenylglycine", "aromatic_aa"]),
        ("l_homophenylalanine", "L-Homophenylalanine", "N[C@@H](CCc1ccccc1)C(=O)O", ["homophenylalanine", "aromatic_aa"]),
        ("l_4_fluorophenylalanine", "4-Fluoro-L-phenylalanine", "N[C@@H](Cc1ccc(F)cc1)C(=O)O", ["fluorophenylalanine", "fluorinated_aa"]),
        ("l_4_chlorophenylalanine", "4-Chloro-L-phenylalanine", "N[C@@H](Cc1ccc(Cl)cc1)C(=O)O", ["chlorophenylalanine", "tph_inhibitor"]),
        ("l_4_aminophenylalanine", "4-Amino-L-phenylalanine", "Nc1ccc(C[C@H](N)C(=O)O)cc1", ["aminophenylalanine", "ncaa"]),
        ("l_4_nitrophenylalanine", "4-Nitro-L-phenylalanine", "N[C@@H](Cc1ccc([N+](=O)[O-])cc1)C(=O)O", ["nitrophenylalanine", "ncaa"]),
        ("l_3_iodotyrosine", "3-Iodo-L-tyrosine (MIT)", "N[C@@H](Cc1ccc(O)c(I)c1)C(=O)O", ["mit", "thyroid_precursor"]),
        ("l_3_5_diiodotyrosine", "3,5-Diiodo-L-tyrosine (DIT)", "N[C@@H](Cc1cc(I)c(O)c(I)c1)C(=O)O", ["dit", "thyroid_precursor"]),
        ("l_thyronine", "L-Thyronine (T0)", "N[C@@H](Cc1ccc(Oc2ccc(O)cc2)cc1)C(=O)O", ["thyronine", "thyroid_scaffold"]),
        ("l_triiodothyronine", "L-Triiodothyronine (T3)", "N[C@@H](Cc1cc(I)c(Oc2ccc(O)c(I)c2)c(I)c1)C(=O)O", ["t3", "thyroid_hormone"]),
        ("l_thyroxine", "L-Thyroxine (T4)", "N[C@@H](Cc1cc(I)c(Oc2cc(I)c(O)c(I)c2)c(I)c1)C(=O)O", ["t4", "thyroid_hormone"]),
        ("l_cystine", "L-Cystine", "N[C@@H](CSSC[C@H](N)C(=O)O)C(=O)O", ["cystine", "disulfide_dimer"]),
        ("l_lanthionine", "L-Lanthionine", "N[C@@H](CSC[C@H](N)C(=O)O)C(=O)O", ["lanthionine", "thioether_aa"]),
        ("l_theanine", "L-Theanine", "CCNC(=O)CC[C@H](N)C(=O)O", ["theanine", "glutamine_analog"]),
        ("l_allysine", "L-Allysine", "N[C@@H](CCCC=O)C(=O)O", ["allysine", "collagen_crosslink"]),
        ("aminolevulinic_acid_5", "5-Aminolevulinic Acid (5-ALA)", "NCC(=O)CCC(=O)O", ["5ala", "heme_precursor"]),
        ("aminohexanoic_acid_6", "6-Aminohexanoic Acid", "NCCCCCC(=O)O", ["aminocaproic_acid", "antifibrinolytic"]),
        ("aib", "2-Aminoisobutyric Acid (Aib)", "CC(C)(N)C(=O)O", ["aib", "helix_inducer"]),
        ("l_tert_leucine", "L-tert-Leucine", "CC(C)(C)[C@H](N)C(=O)O", ["tert_leucine", "bulky_aa"]),
        ("cycloleucine", "Cycloleucine", "NC1(C(=O)O)CCCC1", ["cycloleucine", "mat_inhibitor"]),
        ("acc_aa", "1-Aminocyclopropane-1-carboxylic Acid (ACC)", "NC1(C(=O)O)CC1", ["acc", "ethylene_precursor"]),
        ("l_homocystine", "L-Homocystine", "N[C@@H](CCSSCC[C@H](N)C(=O)O)C(=O)O", ["homocystine", "disulfide"]),
    ]
    for sl, ti, sm, tg in non_canon:
        add(sl, ti, sm, "Non-Canonical & Metabolic Amino Acids", tg)

    # 4. Post-Translationally Modified (PTM) Amino Acids
    ptm_aa = [
        ("o_phospho_l_serine", "O-Phospho-L-serine (pSer)", "N[C@@H](COP(=O)(O)O)C(=O)O", ["phosphoserine", "ptm", "phosphorylation"]),
        ("o_phospho_l_threonine", "O-Phospho-L-threonine (pThr)", "C[C@@H](OP(=O)(O)O)[C@H](N)C(=O)O", ["phosphothreonine", "ptm", "phosphorylation"]),
        ("o_phospho_l_tyrosine", "O-Phospho-L-tyrosine (pTyr)", "N[C@@H](Cc1ccc(OP(=O)(O)O)cc1)C(=O)O", ["phosphotyrosine", "ptm", "rtk_signaling"]),
        ("n_phospho_l_histidine_3", "3-Phospho-L-histidine (3-pHis)", "N[C@@H](Cc1cncn1P(=O)(O)O)C(=O)O", ["phosphohistidine", "ptm"]),
        ("n_phospho_l_arginine", "N-Phospho-L-arginine (pArg)", "N=C(NCCC[C@H](N)C(=O)O)NP(=O)(O)O", ["phosphoarginine", "ptm"]),
        ("n_phospho_l_lysine", "N6-Phospho-L-lysine (pLys)", "N[C@@H](CCCCNP(=O)(O)O)C(=O)O", ["phospholysine", "ptm"]),
        ("n6_acetyl_l_lysine", "N6-Acetyl-L-lysine (Kac)", "CC(=O)NCCCC[C@H](N)C(=O)O", ["acetyllysine", "histone_ptm", "acetylation"]),
        ("n6_formyl_l_lysine", "N6-Formyl-L-lysine", "O=CNCCCC[C@H](N)C(=O)O", ["formyllysine", "histone_ptm"]),
        ("n6_propionyl_l_lysine", "N6-Propionyl-L-lysine (Kpr)", "CCC(=O)NCCCC[C@H](N)C(=O)O", ["propionyllysine", "acylation"]),
        ("n6_butyryl_l_lysine", "N6-Butyryl-L-lysine (Kbu)", "CCCC(=O)NCCCC[C@H](N)C(=O)O", ["butyryllysine", "acylation"]),
        ("n6_crotonyl_l_lysine", "N6-Crotonyl-L-lysine (Kcr)", "C/C=C/C(=O)NCCCC[C@H](N)C(=O)O", ["crotonyllysine", "histone_ptm"]),
        ("n6_malonyl_l_lysine", "N6-Malonyl-L-lysine (Kmal)", "O=C(O)CC(=O)NCCCC[C@H](N)C(=O)O", ["malonyllysine", "sirt5_substrate"]),
        ("n6_succinyl_l_lysine", "N6-Succinyl-L-lysine (Ksucc)", "O=C(O)CCC(=O)NCCCC[C@H](N)C(=O)O", ["succinyllysine", "sirt5_substrate"]),
        ("n6_glutaryl_l_lysine", "N6-Glutaryl-L-lysine (Kglu)", "O=C(O)CCCC(=O)NCCCC[C@H](N)C(=O)O", ["glutaryllysine", "sirt5_substrate"]),
        ("n6_lactoyl_l_lysine", "N6-L-Lactoyl-L-lysine (Kla)", "C[C@H](O)C(=O)NCCCC[C@H](N)C(=O)O", ["lactoyllysine", "histone_lactylation"]),
        ("n6_bhb_l_lysine", "N6-beta-Hydroxybutyryl-L-lysine (Kbhb)", "C[C@@H](O)CC(=O)NCCCC[C@H](N)C(=O)O", ["kbhb", "ketogenesis_ptm"]),
        ("n6_methyl_l_lysine", "N6-Methyl-L-lysine (Kme1)", "CNCCCC[C@H](N)C(=O)O", ["kme1", "histone_methylation"]),
        ("n6_dimethyl_l_lysine", "N6,N6-Dimethyl-L-lysine (Kme2)", "CN(C)CCCC[C@H](N)C(=O)O", ["kme2", "histone_methylation"]),
        ("n6_trimethyl_l_lysine", "N6,N6,N6-Trimethyl-L-lysine (Kme3)", "C[N+](C)(C)CCCC[C@H](N)C(=O)[O-]", ["kme3", "histone_methylation", "carnitine_precursor"]),
        ("methyl_l_histidine_3", "3-Methyl-L-histidine", "Cn1cncc1C[C@H](N)C(=O)O", ["3mhis", "muscle_turnover"]),
        ("methyl_l_histidine_1", "1-Methyl-L-histidine", "Cn1cc(C[C@H](N)C(=O)O)nc1", ["1mhis", "anserine_catabolite"]),
        ("trans_4_hydroxy_l_proline", "trans-4-Hydroxy-L-proline (Hyp)", "O=C(O)[C@@H]1C[C@H](O)CN1", ["hydroxyproline", "collagen_ptm"]),
        ("cis_4_hydroxy_l_proline", "cis-4-Hydroxy-L-proline", "O=C(O)[C@@H]1C[C@@H](O)CN1", ["cis_hydroxyproline", "proline_ptm"]),
        ("trans_3_hydroxy_l_proline", "trans-3-Hydroxy-L-proline", "O=C(O)[C@@H]1[C@@H](O)CCN1", ["3_hydroxyproline", "collagen_ptm"]),
        ("hydroxy_l_lysine_5", "5-Hydroxy-L-lysine (Hyl)", "NC[C@H](O)CC[C@H](N)C(=O)O", ["hydroxylysine", "collagen_ptm"]),
        ("nitro_l_tyrosine_3", "3-Nitro-L-tyrosine", "N[C@@H](Cc1ccc(O)c([N+](=O)[O-])c1)C(=O)O", ["nitrotyrosine", "nitrosative_stress"]),
        ("chloro_l_tyrosine_3", "3-Chloro-L-tyrosine", "N[C@@H](Cc1ccc(O)c(Cl)c1)C(=O)O", ["chlorotyrosine", "mpo_biomarker"]),
        ("bromo_l_tyrosine_3", "3-Bromo-L-tyrosine", "N[C@@H](Cc1ccc(O)c(Br)c1)C(=O)O", ["bromotyrosine", "eosinophil_biomarker"]),
        ("o_sulfo_l_tyrosine", "O-Sulfo-L-tyrosine (sTyr)", "N[C@@H](Cc1ccc(OS(=O)(=O)O)cc1)C(=O)O", ["sulfotyrosine", "tyrosine_sulfation"]),
        ("n_formyl_l_methionine", "N-Formyl-L-methionine (fMet)", "CSCC[C@H](NC=O)C(=O)O", ["fmet", "translation_initiation"]),
        ("l_methionine_sulfoxide", "L-Methionine Sulfoxide", "CS(=O)CC[C@H](N)C(=O)O", ["meto", "oxidative_ptm"]),
        ("l_methionine_sulfone", "L-Methionine Sulfone", "CS(=O)(=O)CC[C@H](N)C(=O)O", ["methionine_sulfone", "oxidized_met"]),
        ("l_cysteine_sulfenic_acid", "L-Cysteine Sulfenic Acid", "N[C@@H](CSO)C(=O)O", ["sulfenic_acid", "redox_signaling"]),
        ("l_cysteic_acid", "L-Cysteic Acid (Cysteine Sulfonic Acid)", "N[C@@H](CS(=O)(=O)O)C(=O)O", ["cysteic_acid", "oxidized_cys"]),
        ("s_nitroso_l_cysteine", "S-Nitroso-L-cysteine (CysNO)", "N[C@@H](CSN=O)C(=O)O", ["s_nitrosylation", "ptm"]),
        ("s_methyl_l_cysteine", "S-Methyl-L-cysteine", "CSC[C@H](N)C(=O)O", ["s_methylcysteine", "ptm"]),
        ("s_carboxymethyl_l_cysteine", "S-Carboxymethyl-L-cysteine", "N[C@@H](CSCC(=O)O)C(=O)O", ["carbamidomethyl_analog"]),
        ("s_carbamidomethyl_l_cysteine", "S-Carbamidomethyl-L-cysteine", "NC(=O)CSC[C@H](N)C(=O)O", ["cam_cys", "proteomics_ptm"]),
        ("l_pyroglutamic_acid", "L-Pyroglutamic Acid (5-Oxoproline)", "O=C(O)[C@@H]1CCC(=O)N1", ["pyroglutamate", "n_terminal_ptm"]),
        ("gamma_carboxy_l_glutamate", "gamma-Carboxy-L-glutamic Acid (Gla)", "N[C@@H](CC(C(=O)O)C(=O)O)C(=O)O", ["gla", "vitamin_k_ptm", "coagulation"]),
        ("beta_hydroxy_l_aspartate", "beta-Hydroxy-L-aspartic Acid", "N[C@@H]([C@H](O)C(=O)O)C(=O)O", ["hydroxyaspartate", "egf_domain_ptm"]),
        ("n_methyl_l_alanine", "N-Methyl-L-alanine", "CN[C@@H](C)C(=O)O", ["n_methyl_aa"]),
        ("n_methyl_l_leucine", "N-Methyl-L-leucine", "CN[C@@H](CC(C)C)C(=O)O", ["n_methyl_aa"]),
        ("n_methyl_l_valine", "N-Methyl-L-valine", "CN[C@@H](C(C)C)C(=O)O", ["n_methyl_aa"]),
        ("n_methyl_l_phenylalanine", "N-Methyl-L-phenylalanine", "CN[C@@H](Cc1ccccc1)C(=O)O", ["n_methyl_aa"]),
    ]
    for sl, ti, sm, tg in ptm_aa:
        add(sl, ti, sm, "Post-Translationally Modified Amino Acids", tg, palette="terracotta")

    # 5. Standard Amino Acid Derivatives (20 x 5 = 100)
    for c1, c3, name, sc in CANONICAL_AA:
        # N-Acetyl-L-AA-OH
        add(f"ac_aa_{c3}", f"N-Acetyl-L-{name}" if c1 != "G" else "N-Acetylglycine",
            aa_residue_smiles(sc, n_prefix="CC(=O)", c_suffix="O"),
            "N-Acetyl Amino Acids", ["n_acetyl_aa", c3, "acetylation"])
        # H-L-AA-NH2
        add(f"aa_amide_{c3}", f"L-{name} Amide" if c1 != "G" else "Glycinamide",
            aa_residue_smiles(sc, n_prefix="", c_suffix="N"),
            "Amino Acid Amides", ["aa_amide", c3, "c_terminal_amidation"])
        # H-L-AA-OMe
        add(f"aa_ome_{c3}", f"L-{name} Methyl Ester" if c1 != "G" else "Glycine Methyl Ester",
            aa_residue_smiles(sc, n_prefix="", c_suffix="OC"),
            "Amino Acid Esters", ["methyl_ester", c3, "aa_derivative"])
        # H-L-AA-OEt
        add(f"aa_oet_{c3}", f"L-{name} Ethyl Ester" if c1 != "G" else "Glycine Ethyl Ester",
            aa_residue_smiles(sc, n_prefix="", c_suffix="OCC"),
            "Amino Acid Esters", ["ethyl_ester", c3, "aa_derivative"])
        # Ac-L-AA-NH2
        add(f"ac_aa_amide_{c3}", f"N-Acetyl-L-{name} Amide" if c1 != "G" else "N-Acetylglycinamide",
            aa_residue_smiles(sc, n_prefix="CC(=O)", c_suffix="N"),
            "Capped Amino Acid Residues", ["capped_residue", c3, "peptide_model"])

    return items


# =============================================================================
# SECTION 3: SYSTEMATIC CHEMICALLY VALID PEPTIDE & PTM-PEPTIDE LIBRARY (~2,400)
# =============================================================================

def dipeptide_smiles(
    sc1: str,
    sc2: str,
    *,
    n_prefix: str = "",
    c_suffix: str = "O",
    is_d1: bool = False,
    is_d2: bool = False,
) -> str:
    u1 = aa_residue_smiles(sc1, n_prefix=n_prefix, c_suffix="", r1=1, r2=2, is_d=is_d1)
    u2 = aa_residue_smiles(sc2, n_prefix="", c_suffix=c_suffix, r1=3, r2=4, is_d=is_d2)
    return u1 + u2


def dkp_smiles(sc1: str, sc2: str) -> str:
    """Exact cyclic 2,5-diketopiperazine cyclo(X-Y) SMILES using ring digit 9."""
    if sc1 == "":
        u1 = "N9CC(=O)"
    elif sc1 == "PRO":
        u1 = "N91CCC[C@H]1C(=O)"
    else:
        u1 = f"N9[C@@H]({sc1.format(r1=1, r2=2)})C(=O)"

    if sc2 == "":
        u2 = "NCC9(=O)"
    elif sc2 == "PRO":
        u2 = "N3CCC[C@H]3C9(=O)"
    else:
        u2 = f"N[C@@H]({sc2.format(r1=3, r2=4)})C9(=O)"
    return u1 + u2


def tripeptide_smiles(
    sc1: str,
    sc2: str,
    sc3: str,
    *,
    n_prefix: str = "",
    c_suffix: str = "O",
) -> str:
    u1 = aa_residue_smiles(sc1, n_prefix=n_prefix, c_suffix="", r1=1, r2=2)
    u2 = aa_residue_smiles(sc2, n_prefix="", c_suffix="", r1=3, r2=4)
    u3 = aa_residue_smiles(sc3, n_prefix="", c_suffix=c_suffix, r1=5, r2=6)
    return u1 + u2 + u3


def build_peptides() -> List[MolSpec]:
    items: List[MolSpec] = []
    aa_by_code = {c1: (c1, c3, name, sc) for c1, c3, name, sc in CANONICAL_AA}

    def add(slug: str, title: str, smiles: str, collection: str, tags: List[str], palette: str = "slate_blue") -> None:
        items.append((slug, title, smiles, "proteins-molecules", collection, palette, tags, ["CHEBI:peptide", "GO:0043043"]))

    # 1. All 20x20 = 400 Canonical L-Dipeptides (X-Y)
    for c1a, c3a, na, sca in CANONICAL_AA:
        for c1b, c3b, nb, scb in CANONICAL_AA:
            smi = dipeptide_smiles(sca, scb)
            add(f"dip_{c3a}_{c3b}", f"L-{c3a.capitalize()}-L-{c3b.capitalize()} Dipeptide ({c1a}{c1b})",
                smi, "Canonical L-Dipeptides", ["dipeptide", c3a, c3b, f"{c1a.lower()}{c1b.lower()}"])

    # 2. All 20x20 = 400 N-Acetylated L-Dipeptides (Ac-X-Y)
    for c1a, c3a, na, sca in CANONICAL_AA:
        for c1b, c3b, nb, scb in CANONICAL_AA:
            smi = dipeptide_smiles(sca, scb, n_prefix="CC(=O)")
            add(f"ac_dip_{c3a}_{c3b}", f"Ac-{c3a.capitalize()}-{c3b.capitalize()}-OH",
                smi, "N-Acetylated Dipeptides", ["acetyl_dipeptide", c3a, c3b, "n_terminal_acetylation"])

    # 3. All 20x20 = 400 C-Amidated L-Dipeptides (X-Y-NH2)
    for c1a, c3a, na, sca in CANONICAL_AA:
        for c1b, c3b, nb, scb in CANONICAL_AA:
            smi = dipeptide_smiles(sca, scb, c_suffix="N")
            add(f"dip_nh2_{c3a}_{c3b}", f"H-{c3a.capitalize()}-{c3b.capitalize()}-NH2",
                smi, "C-Amidated Dipeptides", ["amidated_dipeptide", c3a, c3b, "c_terminal_amidation"])

    # 4. All 20x20 = 400 Capped N-Acetyl C-Amidated Dipeptides (Ac-X-Y-NH2)
    for c1a, c3a, na, sca in CANONICAL_AA:
        for c1b, c3b, nb, scb in CANONICAL_AA:
            smi = dipeptide_smiles(sca, scb, n_prefix="CC(=O)", c_suffix="N")
            add(f"ac_dip_nh2_{c3a}_{c3b}", f"Ac-{c3a.capitalize()}-{c3b.capitalize()}-NH2",
                smi, "Capped Model Dipeptides", ["capped_dipeptide", c3a, c3b, "backbone_model"])

    # 5. Cyclic 2,5-Diketopiperazines cyclo(X-Y) for i <= j (210 unique cyclic dipeptides)
    for i, (c1a, c3a, na, sca) in enumerate(CANONICAL_AA):
        for j in range(i, len(CANONICAL_AA)):
            c1b, c3b, nb, scb = CANONICAL_AA[j]
            smi = dkp_smiles(sca, scb)
            add(f"dkp_{c3a}_{c3b}", f"cyclo({c3a.capitalize()}-{c3b.capitalize()}) Diketopiperazine",
                smi, "Cyclic Diketopiperazines", ["diketopiperazine", "cyclic_peptide", c3a, c3b], palette="sage_teal")

    # 6. PTM Dipeptides (10 PTM residues x 20 partners = 200)
    ptm_residues = [
        ("pser", "pSer", "COP(=O)(O)O", "phosphoserine"),
        ("pthr", "pThr", "[C@H](OP(=O)(O)O)C", "phosphothreonine"),
        ("ptyr", "pTyr", "Cc{r1}ccc(OP(=O)(O)O)cc{r1}", "phosphotyrosine"),
        ("kac", "Lys(Ac)", "CCCCNC(=O)C", "acetyllysine"),
        ("kme1", "Lys(Me)", "CCCCNC", "methyllysine"),
        ("kme2", "Lys(Me2)", "CCCCN(C)C", "dimethyllysine"),
        ("ksucc", "Lys(Succ)", "CCCCNC(=O)CCC(=O)O", "succinyllysine"),
        ("ntyr", "Tyr(NO2)", "Cc{r1}ccc(O)c([N+](=O)[O-])c{r1}", "nitrotyrosine"),
        ("stry", "Tyr(SO3H)", "Cc{r1}ccc(OS(=O)(=O)O)cc{r1}", "sulfotyrosine"),
        ("cme", "Cys(Me)", "CSC", "methylcysteine"),
    ]
    for p_sl, p_lbl, p_sc, p_tag in ptm_residues:
        for c1b, c3b, nb, scb in CANONICAL_AA:
            smi = dipeptide_smiles(p_sc, scb)
            add(f"ptm_dip_{p_sl}_{c3b}", f"{p_lbl}-{c3b.capitalize()} PTM Dipeptide",
                smi, "PTM-Modified Dipeptides", ["ptm_dipeptide", p_tag, c3b], palette="terracotta")

    # 7. Non-Canonical N-Terminal Dipeptides (6 x 20 = 120)
    for c1b, c3b, nb, scb in CANONICAL_AA:
        u2 = aa_residue_smiles(scb, n_prefix="", c_suffix="O", r1=3, r2=4)
        # beta-Alanyl-X (includes Carnosine = beta-Ala-His!)
        title_ba = "Carnosine (beta-Ala-L-His)" if c1b == "H" else f"beta-Ala-L-{c3b.capitalize()}"
        add(f"bala_dip_{c3b}", title_ba, f"NCCC(=O){u2}", "Beta-Alanyl Dipeptides", ["beta_alanyl", "carnosine_family", c3b])
        # gamma-Glutamyl-X (GSH cycle dipeptides)
        add(f"gglu_dip_{c3b}", f"gamma-L-Glu-L-{c3b.capitalize()}", f"N[C@@H](CCC(=O){u2})C(=O)O",
            "Gamma-Glutamyl Dipeptides", ["gamma_glutamyl", "ggt_pathway", c3b])
        # N-Formyl-Met-X (bacterial initiation)
        add(f"fmet_dip_{c3b}", f"fMet-L-{c3b.capitalize()}", dipeptide_smiles("CCSC", scb, n_prefix="O=C"),
            "Formyl-Methionyl Dipeptides", ["fmet_peptide", "formyl_peptide", c3b])
        # D-Ala-X (bacterial cell wall motifs)
        add(f"dala_dip_{c3b}", f"D-Ala-L-{c3b.capitalize()}", dipeptide_smiles("C", scb, is_d1=True),
            "D-Alanyl Dipeptides", ["d_alanyl", "peptidoglycan", c3b])
        # PyroGlu-X
        add(f"pglu_dip_{c3b}", f"pGlu-L-{c3b.capitalize()}", f"O=C1CC[C@H](C(=O){u2})N1",
            "Pyroglutamyl Dipeptides", ["pyroglutamyl", c3b])
        # Sarcosyl-X
        add(f"sar_dip_{c3b}", f"Sar-L-{c3b.capitalize()}", f"CNCC(=O){u2}",
            "Sarcosyl Dipeptides", ["sarcosyl", c3b])

    # 8. Bioactive & Canonical Motif Tripeptides (~280)
    bioactive_tri: List[Tuple[str, str, str, str, str, str]] = [
        ("rgd", "RGD (Arg-Gly-Asp, Integrin Motif)", "R", "G", "D", ""),
        ("kgd", "KGD (Lys-Gly-Asp, Integrin Motif)", "K", "G", "D", ""),
        ("ngr", "NGR (Asn-Gly-Arg, CD13 Homing Motif)", "N", "G", "R", ""),
        ("ghk", "GHK (Gly-His-Lys, Copper-Binding Tripeptide)", "G", "H", "K", ""),
        ("rge", "RGE (Arg-Gly-Glu, Control Motif)", "R", "G", "E", ""),
        ("ldv", "LDV (Leu-Asp-Val, VLA-4 Motif)", "L", "D", "V", ""),
        ("yig", "YIG (Tyr-Ile-Gly, Laminin Core)", "Y", "I", "G", ""),
        ("ikv", "IKV (Ile-Lys-Val, Laminin Core)", "I", "K", "V", ""),
        ("pgp", "PGP (Pro-Gly-Pro, Matrikine)", "P", "G", "P", ""),
        ("gph", "GPH (Gly-Pro-His, Collagen Triplet)", "G", "P", "H", ""),
        ("kpv", "KPV (Lys-Pro-Val, alpha-MSH Anti-Inflammatory)", "K", "P", "V", ""),
        ("vpp", "VPP (Val-Pro-Pro, ACE-Inhibitory Tripeptide)", "V", "P", "P", ""),
        ("ipp", "IPP (Ile-Pro-Pro, ACE-Inhibitory Tripeptide)", "I", "P", "P", ""),
        ("lkp", "LKP (Leu-Lys-Pro, Bioactive Tripeptide)", "L", "K", "P", ""),
        ("fmlp_core", "fMet-Leu-Phe (fMLF, Chemotactic Peptide)", "M", "L", "F", "O=C"),
        ("plg_nh2", "MIF-1 (Pro-Leu-Gly-NH2)", "P", "L", "G", "NH2"),
        ("kdd", "KDD (Lys-Asp-Asp)", "K", "D", "D", ""),
        ("kde", "KDE (Lys-Asp-Glu, ER Retention Core)", "K", "D", "E", ""),
        ("del", "DEL (Asp-Glu-Leu, KDEL Core)", "D", "E", "L", ""),
        ("rgf", "RGF (Arg-Gly-Phe)", "R", "G", "F", ""),
        ("ygg", "YGG (Tyr-Gly-Gly, Enkephalin N-Terminus)", "Y", "G", "G", ""),
        ("ggf", "GGF (Gly-Gly-Phe, Enkephalin Core)", "G", "G", "F", ""),
        ("gfm", "GFM (Gly-Phe-Met, Met-Enkephalin C-Terminus)", "G", "F", "M", ""),
        ("gfl", "GFL (Gly-Phe-Leu, Leu-Enkephalin C-Terminus)", "G", "F", "L", ""),
        ("rvv", "RVV (Arg-Val-Val)", "R", "V", "V", ""),
        ("dgf", "DGF (Asp-Gly-Phe)", "D", "G", "F", ""),
        ("sgg", "SGG (Ser-Gly-Gly, Flexible Linker)", "S", "G", "G", ""),
        ("ggg", "GGG (Triglycine)", "G", "G", "G", ""),
        ("aaa", "AAA (Trialanine)", "A", "A", "A", ""),
        ("ppp", "PPP (Triproline, Polyproline-II Helix)", "P", "P", "P", ""),
        ("kkk", "KKK (Trilysine)", "K", "K", "K", ""),
        ("eee", "EEE (Triglutamate)", "E", "E", "E", ""),
        ("ddd", "DDD (Triaspartate)", "D", "D", "D", ""),
        ("rrr", "RRR (Triarginine)", "R", "R", "R", ""),
        ("fff", "FFF (Triphenylalanine, Self-Assembling)", "F", "F", "F", ""),
        ("www", "WWW (Tritryptophan)", "W", "W", "W", ""),
        ("hhh", "HHH (Trihistidine)", "H", "H", "H", ""),
        ("sss", "SSS (Triserine)", "S", "S", "S", ""),
        ("vvv", "VVV (Trivaline)", "V", "V", "V", ""),
        ("lll", "LLL (Trileucine)", "L", "L", "L", ""),
    ]
    for sl, ti, a1, a2, a3, mode in bioactive_tri:
        n_pre = "O=C" if mode == "O=C" else ""
        c_suf = "N" if mode == "NH2" else "O"
        smi = tripeptide_smiles(aa_by_code[a1][3], aa_by_code[a2][3], aa_by_code[a3][3], n_prefix=n_pre, c_suffix=c_suf)
        add(f"tri_{sl}", ti, smi, "Bioactive & Motif Tripeptides", ["tripeptide", "bioactive_motif", sl], palette="muted_ochre")

    # Systematic motif families (12 families x 20 = 240)
    tri_families = [
        ("gg", "G", "G", "Gly-Gly-X Tripeptides"),
        ("aa", "A", "A", "Ala-Ala-X Tripeptides"),
        ("gp", "G", "P", "Collagen Gly-Pro-X Tripeptides"),
        ("pg", "P", "G", "Pro-Gly-X Turn Tripeptides"),
        ("rg", "R", "G", "Arg-Gly-X Signaling Tripeptides"),
        ("sg", "S", "G", "Ser-Gly-X Glycosaminoglycan Motif Tripeptides"),
        ("cg", "C", "G", "Cys-Gly-X Redox Tripeptides"),
        ("vp", "V", "P", "Val-Pro-X Bioactive Tripeptides"),
        ("kd", "K", "D", "Lys-Asp-X Tripeptides"),
        ("de", "D", "E", "Asp-Glu-X Acidic Tripeptides"),
        ("yg", "Y", "G", "Tyr-Gly-X Opioid Motif Tripeptides"),
        ("fg", "F", "G", "Phe-Gly-X Nucleoporin Motif Tripeptides"),
    ]
    for f_sl, a1, a2, coll in tri_families:
        c3_1, c3_2 = aa_by_code[a1][1], aa_by_code[a2][1]
        for c1, c3, name, sc in CANONICAL_AA:
            smi = tripeptide_smiles(aa_by_code[a1][3], aa_by_code[a2][3], sc)
            add(f"tri_{f_sl}_{c3}", f"{c3_1.capitalize()}-{c3_2.capitalize()}-{c3.capitalize()} Tripeptide",
                smi, coll, ["tripeptide", c3_1, c3_2, c3])

    return items


# =============================================================================
# SECTION 4: NUCLEOTIDES, NUCLEOSIDES, MODIFIED BASES & ANALOGS (~1,220 icons)
# =============================================================================

# Nucleobases: (slug, title, free_base_smiles, attached_base_smiles_with_r1_r2)
# In attached_base_smiles, the FIRST atom bonds directly to C1' of the sugar!
# Base rings use digits 1, 2; sugar/phosphate rings use digits 7, 8 -> ZERO collisions!
NUCLEOBASES: List[Tuple[str, str, str, str]] = [
    # --- Purines (N9 attached) ---
    ("ade", "Adenine", "Nc1ncnc2[nH]cnc12", "n1cnc2c(N)ncnc12"),
    ("m1a", "N1-Methyladenine", "Cn1cnc2[nH]cnc2c1=N", "n1cnc2c(=N)n(C)cnc12"),
    ("m6a", "N6-Methyladenine", "CNc1ncnc2[nH]cnc12", "n1cnc2c(NC)ncnc12"),
    ("m66a", "N6,N6-Dimethyladenine", "CN(C)c1ncnc2[nH]cnc12", "n1cnc2c(N(C)C)ncnc12"),
    ("i6a", "N6-Isopentenyladenine", "CC(C)=CCNc1ncnc2[nH]cnc12", "n1cnc2c(NCC=C(C)C)ncnc12"),
    ("m2a", "2-Methyladenine", "Cc1nc(N)c2nc[nH]c2n1", "n1cnc2c(N)nc(C)nc12"),
    ("dap_pur", "2,6-Diaminopurine", "Nc1nc(N)c2nc[nH]c2n1", "n1cnc2c(N)nc(N)nc12"),
    ("oxo8a", "8-Oxoadenine", "Nc1ncnc2[nH]c(=O)[nH]c12", "n1c(=O)[nH]c2c(N)ncnc12"),
    ("gua", "Guanine", "Nc1nc2[nH]cnc2c(=O)[nH]1", "n1cnc2c(=O)[nH]c(N)nc12"),
    ("m1g", "N1-Methylguanine", "Cn1c(N)nc2[nH]cnc2c1=O", "n1cnc2c(=O)n(C)c(N)nc12"),
    ("m2g", "N2-Methylguanine", "CNc1nc2[nH]cnc2c(=O)[nH]1", "n1cnc2c(=O)[nH]c(NC)nc12"),
    ("m22g", "N2,N2-Dimethylguanine", "CN(C)c1nc2[nH]cnc2c(=O)[nH]1", "n1cnc2c(=O)[nH]c(N(C)C)nc12"),
    ("m7g", "7-Methylguanine", "C[n+]1c[nH]c2nc(N)[nH]c(=O)c21", "n1c[n+](C)c2c(=O)[nH]c(N)nc12"),
    ("oxo8g", "8-Oxoguanine", "Nc1nc2[nH]c(=O)[nH]c2c(=O)[nH]1", "n1c(=O)[nH]c2c(=O)[nH]c(N)nc12"),
    ("o6mg", "O6-Methylguanine", "COc1nc(N)nc2[nH]cnc12", "n1cnc2c(OC)nc(N)nc12"),
    ("hyp", "Hypoxanthine", "O=c1[nH]cnc2[nH]cnc12", "n1cnc2c(=O)[nH]cnc12"),
    ("m1i", "1-Methylhypoxanthine", "Cn1cnc2[nH]cnc2c1=O", "n1cnc2c(=O)n(C)cnc12"),
    ("xan", "Xanthine", "O=c1[nH]c(=O)c2[nH]cnc2[nH]1", "n1cnc2c(=O)[nH]c(=O)[nH]c12"),
    ("m7x", "7-Methylxanthine", "Cn1cnc2[nH]c(=O)[nH]c(=O)c21", "n1c[n+](C)c2c(=O)[nH]c(=O)[nH]c12"),
    ("s6g", "6-Thioguanine", "Nc1nc2[nH]cnc2c(=S)[nH]1", "n1cnc2c(=S)[nH]c(N)nc12"),
    ("mp6", "6-Mercaptopurine", "S=c1[nH]cnc2[nH]cnc12", "n1cnc2c(=S)[nH]cnc12"),
    ("ap2", "2-Aminopurine", "Nc1ncc2[nH]cnc2n1", "n1cnc2cnc(N)nc12"),
    ("pur", "Purine", "c1ncc2[nH]cnc2n1", "n1cnc2cncnc12"),
    ("f2a", "2-Fluoroadenine", "Nc1nc(F)nc2[nH]cnc12", "n1cnc2c(N)nc(F)nc12"),
    ("cl2a", "2-Chloroadenine", "Nc1nc(Cl)nc2[nH]cnc12", "n1cnc2c(N)nc(Cl)nc12"),
    # --- Pyrimidines (N1 attached, or C5 for pseudouracil) ---
    ("cyt", "Cytosine", "Nc1cc[nH]c(=O)n1", "n1ccc(N)nc1=O"),
    ("m5c", "5-Methylcytosine", "Cc1c[nH]c(=O)nc1N", "n1cc(C)c(N)nc1=O"),
    ("hm5c", "5-Hydroxymethylcytosine", "Nc1nc(=O)[nH]cc1CO", "n1cc(CO)c(N)nc1=O"),
    ("f5c", "5-Formylcytosine", "Nc1nc(=O)[nH]cc1C=O", "n1cc(C=O)c(N)nc1=O"),
    ("ca5c", "5-Carboxycytosine", "Nc1nc(=O)[nH]cc1C(=O)O", "n1cc(C(=O)O)c(N)nc1=O"),
    ("ac4c", "N4-Acetylcytosine", "CC(=O)Nc1cc[nH]c(=O)n1", "n1ccc(NC(=O)C)nc1=O"),
    ("m4c", "N4-Methylcytosine", "CNc1cc[nH]c(=O)n1", "n1ccc(NC)nc1=O"),
    ("m3c", "3-Methylcytosine", "Cn1c(=N)cc[nH]c1=O", "n1ccc(=N)n(C)c1=O"),
    ("f5cyt", "5-Fluorocytosine", "Nc1nc(=O)[nH]cc1F", "n1cc(F)c(N)nc1=O"),
    ("aza5c", "5-Azacytosine", "Nc1nc(=O)[nH]cn1", "n1cnc(N)nc1=O"),
    ("ura", "Uracil", "O=c1cc[nH]c(=O)[nH]1", "n1ccc(=O)[nH]c1=O"),
    ("thy", "Thymine", "Cc1c[nH]c(=O)[nH]c1=O", "n1cc(C)c(=O)[nH]c1=O"),
    ("hm5u", "5-Hydroxymethyluracil", "O=c1[nH]cc(CO)c(=O)[nH]1", "n1cc(CO)c(=O)[nH]c1=O"),
    ("f5u", "5-Formyluracil", "O=Cc1c[nH]c(=O)[nH]c1=O", "n1cc(C=O)c(=O)[nH]c1=O"),
    ("ca5u", "5-Carboxyuracil (Isoorotic Acid)", "O=C(O)c1c[nH]c(=O)[nH]c1=O", "n1cc(C(=O)O)c(=O)[nH]c1=O"),
    ("m3u", "3-Methyluracil", "Cn1c(=O)cc[nH]c1=O", "n1ccc(=O)n(C)c1=O"),
    ("s2u", "2-Thiouracil", "O=c1cc[nH]c(=S)[nH]1", "n1ccc(=O)[nH]c1=S"),
    ("s4u", "4-Thiouracil", "S=c1cc[nH]c(=O)[nH]1", "n1ccc(=S)[nH]c1=O"),
    ("fu5", "5-Fluorouracil", "O=c1[nH]cc(F)c(=O)[nH]1", "n1cc(F)c(=O)[nH]c1=O"),
    ("bru5", "5-Bromouracil", "O=c1[nH]cc(Br)c(=O)[nH]1", "n1cc(Br)c(=O)[nH]c1=O"),
    ("iu5", "5-Iodouracil", "O=c1[nH]cc(I)c(=O)[nH]c1=O", "n1cc(I)c(=O)[nH]c1=O"),
    ("dhu", "5,6-Dihydrouracil", "O=C1CCNC(=O)N1", "N1CCC(=O)NC1=O"),
    ("mo5u", "5-Methoxyuracil", "COc1c[nH]c(=O)[nH]c1=O", "n1cc(OC)c(=O)[nH]c1=O"),
    ("cm5u", "5-Carboxymethyluracil", "O=C(O)Cc1c[nH]c(=O)[nH]c1=O", "n1cc(CC(=O)O)c(=O)[nH]c1=O"),
    ("m5s2u", "5-Methyl-2-thiouracil", "Cc1c[nH]c(=S)[nH]c1=O", "n1cc(C)c(=O)[nH]c1=S"),
    ("psi", "Pseudouracil (C5-Glycosyl)", "O=c1cc[nH]c(=O)[nH]1", "c1c[nH]c(=O)[nH]c1=O"),
    ("m1psi", "N1-Methylpseudouracil", "Cn1ccc(=O)[nH]c1=O", "c1cn(C)c(=O)[nH]c1=O"),
]

# Sugar & phosphorylation templates using ring digits 7, 8 with {B} at C1'
NUC_SCAFFOLDS: List[Tuple[str, str, str, str]] = [
    ("ribo", "Ribonucleoside", "OC[C@H]7O[C@@H]({B})[C@H](O)[C@@H]7O", "Ribonucleosides"),
    ("deoxy", "2'-Deoxyribonucleoside", "OC[C@H]7O[C@@H]({B})C[C@@H]7O", "Deoxyribonucleosides"),
    ("ome2", "2'-O-Methyl Ribonucleoside", "CO[C@@H]7[C@H](O)[C@@H](CO)O[C@H]7{B}", "2'-Modified Nucleosides"),
    ("f2", "2'-Fluoro-2'-deoxy Ribonucleoside", "OC[C@H]7O[C@@H]({B})[C@H](F)[C@@H]7O", "2'-Modified Nucleosides"),
    ("moe2", "2'-O-Methoxyethyl Ribonucleoside", "COCCO[C@@H]7[C@H](O)[C@@H](CO)O[C@H]7{B}", "2'-Modified Nucleosides"),
    ("dd", "2',3'-Dideoxyribonucleoside", "OC[C@H]7CC[C@@H]({B})O7", "Dideoxynucleosides"),
    ("ara", "Arabinonucleoside", "OC[C@H]7O[C@@H]({B})[C@@H](O)[C@@H]7O", "Arabinonucleosides"),
    ("lna", "LNA (Locked Nucleic Acid) Nucleoside", "OC[C@]78CO[C@@H]([C@@H]({B})O7)[C@H]8O", "Locked Nucleic Acid Nucleosides"),
    ("mp5", "5'-Monophosphate (NMP)", "O=P(O)(O)OC[C@H]7O[C@@H]({B})[C@H](O)[C@@H]7O", "Ribonucleoside 5'-Monophosphates"),
    ("dp5", "5'-Diphosphate (NDP)", "O=P(O)(O)OP(=O)(O)OC[C@H]7O[C@@H]({B})[C@H](O)[C@@H]7O", "Ribonucleoside 5'-Diphosphates"),
    ("tp5", "5'-Triphosphate (NTP)", "O=P(O)(O)OP(=O)(O)OP(=O)(O)OC[C@H]7O[C@@H]({B})[C@H](O)[C@@H]7O", "Ribonucleoside 5'-Triphosphates"),
    ("dmp5", "2'-Deoxy 5'-Monophosphate (dNMP)", "O=P(O)(O)OC[C@H]7O[C@@H]({B})C[C@@H]7O", "Deoxyribonucleoside 5'-Monophosphates"),
    ("ddp5", "2'-Deoxy 5'-Diphosphate (dNDP)", "O=P(O)(O)OP(=O)(O)OC[C@H]7O[C@@H]({B})C[C@@H]7O", "Deoxyribonucleoside 5'-Diphosphates"),
    ("dtp5", "2'-Deoxy 5'-Triphosphate (dNTP)", "O=P(O)(O)OP(=O)(O)OP(=O)(O)OC[C@H]7O[C@@H]({B})C[C@@H]7O", "Deoxyribonucleoside 5'-Triphosphates"),
    ("ome2_mp", "2'-O-Methyl 5'-Monophosphate", "CO[C@@H]7[C@H](O)[C@@H](COP(=O)(O)O)O[C@H]7{B}", "2'-Modified Nucleotides"),
    ("f2_mp", "2'-Fluoro 5'-Monophosphate", "O=P(O)(O)OC[C@H]7O[C@@H]({B})[C@H](F)[C@@H]7O", "2'-Modified Nucleotides"),
    ("mp3", "3'-Monophosphate (3'-NMP)", "OC[C@H]7O[C@@H]({B})[C@H](O)[C@@H]7OP(=O)(O)O", "3'-Monophosphate Nucleotides"),
    ("mp2", "2'-Monophosphate (2'-NMP)", "OC[C@H]7O[C@@H]({B})[C@H](OP(=O)(O)O)[C@@H]7O", "2'-Monophosphate Nucleotides"),
    ("cmp35", "3',5'-Cyclic Monophosphate (cNMP)", "O=P8(O)OC[C@H]7O[C@@H]({B})[C@H](O)[C@@H]7O8", "Cyclic 3',5'-Nucleotides"),
    ("cmp23", "2',3'-Cyclic Monophosphate (2',3'-cNMP)", "OC[C@H]7O[C@@H]({B})[C@H]8OP(=O)(O)O[C@@H]78", "Cyclic 2',3'-Nucleotides"),
    ("cdmp35", "2'-Deoxy 3',5'-Cyclic Monophosphate", "O=P8(O)OC[C@H]7O[C@@H]({B})C[C@@H]7O8", "Cyclic Deoxynucleotides"),
    ("amps", "5'-O-Phosphorothioate (NMP-alpha-S)", "O=P(O)(S)OC[C@H]7O[C@@H]({B})[C@H](O)[C@@H]7O", "Phosphorothioate Nucleotides"),
    ("az3", "3'-Azido-2',3'-dideoxy Nucleoside", "OC[C@H]7O[C@@H]({B})C[C@@H]7N=[N+]=[N-]", "Azidonucleosides"),
]


def build_nucleotides() -> List[MolSpec]:
    items: List[MolSpec] = []

    def add(slug: str, title: str, smiles: str, collection: str, tags: List[str], palette: str = "dusty_plum") -> None:
        items.append((slug, title, smiles, "dna-rna-crispr", collection, palette, tags, ["CHEBI:nucleotide", "GO:0009117"]))

    # 1. Free nucleobases (skip psi duplicate of ura free base)
    for b_sl, b_ti, free_smi, _att in NUCLEOBASES:
        if b_sl == "psi":
            continue
        add(f"base_{b_sl}", f"{b_ti} (Free Nucleobase)", free_smi, "Nucleobases & Modified Bases", ["nucleobase", b_sl])

    # 2. All 52 bases x 23 sugar/phosphate scaffolds = 1,196 nucleosides & nucleotides
    for b_sl, b_ti, _free, att_smi in NUCLEOBASES:
        for s_sl, s_ti, scaf_tmpl, coll in NUC_SCAFFOLDS:
            smi = scaf_tmpl.format(B=att_smi)
            add(f"nuc_{b_sl}_{s_sl}", f"{b_ti} {s_ti}", smi, coll, ["nucleotide", b_sl, s_sl])

    # 3. Key Nucleotide-Sugars, Cap Analogs & Second-Messenger Dinucleotides
    special_nucs = [
        ("udp_glucose", "UDP-alpha-D-Glucose", "O=c1ccn([C@@H]2O[C@H](COP(=O)(O)OP(=O)(O)O[C@H]3O[C@H](CO)[C@@H](O)[C@H](O)[C@H]3O)[C@@H](O)[C@H]2O)c(=O)[nH]1", "Nucleotide-Sugars", ["udp_glucose", "glycogen_synthesis"]),
        ("udp_galactose", "UDP-alpha-D-Galactose", "O=c1ccn([C@@H]2O[C@H](COP(=O)(O)OP(=O)(O)O[C@H]3O[C@H](CO)[C@H](O)[C@H](O)[C@H]3O)[C@@H](O)[C@H]2O)c(=O)[nH]1", "Nucleotide-Sugars", ["udp_galactose", "glycosylation"]),
        ("udp_glcnac", "UDP-N-Acetyl-alpha-D-glucosamine (UDP-GlcNAc)", "CC(=O)N[C@H]3[C@H](OP(=O)(O)OP(=O)(O)OC[C@H]2O[C@@H](n1ccc(=O)[nH]c1=O)[C@H](O)[C@@H]2O)O[C@H](CO)[C@@H](O)[C@@H]3O", "Nucleotide-Sugars", ["udp_glcnac", "o_glcnacylation"]),
        ("udp_glucuronate", "UDP-alpha-D-Glucuronic Acid", "O=c1ccn([C@@H]2O[C@H](COP(=O)(O)OP(=O)(O)O[C@H]3O[C@H](C(=O)O)[C@@H](O)[C@H](O)[C@H]3O)[C@@H](O)[C@H]2O)c(=O)[nH]1", "Nucleotide-Sugars", ["udp_glca", "glucuronidation"]),
        ("gdp_mannose", "GDP-alpha-D-Mannose", "Nc1nc2c(ncn2[C@@H]3O[C@H](COP(=O)(O)OP(=O)(O)O[C@H]4O[C@H](CO)[C@@H](O)[C@H](O)[C@@H]4O)[C@@H](O)[C@H]3O)c(=O)[nH]1", "Nucleotide-Sugars", ["gdp_mannose", "n_glycosylation"]),
        ("gdp_fucose", "GDP-beta-L-Fucose", "C[C@@H]4O[C@@H](OP(=O)(O)OP(=O)(O)OC[C@H]3O[C@@H](n2cnc1c(=O)[nH]c(N)nc12)[C@H](O)[C@@H]3O)[C@@H](O)[C@H](O)[C@H]4O", "Nucleotide-Sugars", ["gdp_fucose", "fucosylation"]),
        ("adp_ribose", "Adenosine 5'-Diphosphoribose (ADPR)", "Nc1ncnc2c1ncn2[C@@H]3O[C@H](COP(=O)(O)OP(=O)(O)OC[C@H]4O[C@@H](O)[C@H](O)[C@@H]4O)[C@@H](O)[C@H]3O", "Nucleotide Cofactors & Alarmones", ["adpr", "parp", "nad_signaling"]),
        ("ppgpp", "Guanosine 3',5'-Bispyrophosphate (ppGpp)", "Nc1nc2c(ncn2[C@@H]3O[C@H](COP(=O)(O)OP(=O)(O)O)[C@@H](OP(=O)(O)OP(=O)(O)O)[C@H]3O)c(=O)[nH]1", "Nucleotide Cofactors & Alarmones", ["ppgpp", "stringent_response", "alarmone"]),
        ("cdp_choline", "CDP-Choline (Citicoline)", "C[N+](C)(C)CCOP(=O)([O-])OP(=O)(O)OC[C@H]2O[C@@H](n1ccc(N)nc1=O)[C@H](O)[C@@H]2O", "Nucleotide-Lipid Donors", ["citicoline", "pc_synthesis"]),
        ("cdp_ethanolamine", "CDP-Ethanolamine", "NCCOP(=O)(O)OP(=O)(O)OC[C@H]2O[C@@H](n1ccc(N)nc1=O)[C@H](O)[C@@H]2O", "Nucleotide-Lipid Donors", ["cdp_ethanolamine", "pe_synthesis"]),
        ("paps", "3'-Phosphoadenosine 5'-Phosphosulfate (PAPS)", "Nc1ncnc2c1ncn2[C@@H]3O[C@H](COP(=O)(O)OS(=O)(=O)O)[C@@H](OP(=O)(O)O)[C@H]3O", "Nucleotide Cofactors & Alarmones", ["paps", "sulfotransferase_donor"]),
        ("aps_nuc", "Adenosine 5'-Phosphosulfate (APS)", "Nc1ncnc2c1ncn2[C@@H]3O[C@H](COP(=O)(O)OS(=O)(=O)O)[C@@H](O)[C@H]3O", "Nucleotide Cofactors & Alarmones", ["aps", "sulfate_activation"]),
    ]
    for sl, ti, sm, coll, tg in special_nucs:
        add(sl, ti, sm, coll, tg)

    return items


# =============================================================================
# SECTION 5: METABOLIC CONJUGATES, ACYL-ESTERS, KETO-ACIDS & SUGAR-PHOSPHATES (~1,050)
# =============================================================================

ACYL_NAMES: Dict[int, str] = {
    1: "Formyl", 2: "Acetyl", 3: "Propionyl", 4: "Butyryl", 5: "Valeryl",
    6: "Hexanoyl", 7: "Heptanoyl", 8: "Octanoyl", 9: "Nonanoyl", 10: "Decanoyl",
    11: "Undecanoyl", 12: "Lauroyl", 13: "Tridecanoyl", 14: "Myristoyl",
    15: "Pentadecanoyl", 16: "Palmitoyl", 17: "Heptadecanoyl", 18: "Stearoyl",
    19: "Nonadecanoyl", 20: "Arachidoyl", 21: "Heneicosanoyl", 22: "Behenoyl",
}

ACID_NAMES: Dict[int, str] = {
    1: "Formic", 2: "Acetic", 3: "Propionic", 4: "Butyric", 5: "Valeric",
    6: "Hexanoic", 7: "Heptanoic", 8: "Octanoic", 9: "Nonanoic", 10: "Decanoic",
    11: "Undecanoic", 12: "Lauric", 13: "Tridecanoic", 14: "Myristic",
    15: "Pentadecanoic", 16: "Palmitic", 17: "Heptadecanoic", 18: "Stearic",
    19: "Nonadecanoic", 20: "Arachidic", 21: "Heneicosanoic", 22: "Behenic",
}

DIACID_NAMES: Dict[int, str] = {
    5: "Glutaric", 6: "Adipic", 7: "Pimelic", 8: "Suberic", 9: "Azelaic",
    10: "Sebacic", 11: "Undecanedioic", 12: "Dodecanedioic", 13: "Tridecanedioic",
    14: "Tetradecanedioic", 15: "Pentadecanedioic", 16: "Hexadecanedioic",
    17: "Heptadecanedioic", 18: "Octadecanedioic",
}


def build_metabolic_conjugates_and_acids() -> List[MolSpec]:
    items: List[MolSpec] = []

    def add(
        slug: str,
        title: str,
        smiles: str,
        collection: str,
        palette: str,
        tags: List[str],
        ontology: List[str],
    ) -> None:
        items.append((slug, title, smiles, "proteins-molecules", collection, palette, tags, ontology))

    # 1. Saturated Monocarboxylic Acids (C1..C22)
    for n in range(1, 23):
        smi = "O=CO" if n == 1 else f"{'C' * (n - 1)}C(=O)O"
        add(f"fatty_acid_c{n}", f"{ACID_NAMES[n]} Acid (C{n}:0)", smi,
            "Organic & Fatty Acids", "lab_graphite", ["organic_acid", "fatty_acid", f"c{n}"], ["CHEBI:fatty_acid"])

    # 2. Linear Dicarboxylic Acids (C5..C18)
    for n, name in DIACID_NAMES.items():
        smi = f"O=C(O){'C' * (n - 2)}C(=O)O"
        add(f"diacid_c{n}", f"{name} Acid (C{n} Dicarboxylic)", smi,
            "Dicarboxylic Acids", "lab_graphite", ["dicarboxylic_acid", f"c{n}"], ["CHEBI:dicarboxylic_acid"])

    # 3. 2-Hydroxy Acids (C2..C16, skip C3 lactic already in Section 1)
    for n in range(2, 17):
        if n == 3:
            continue
        smi = "OCC(=O)O" if n == 2 else f"{'C' * (n - 2)}[C@H](O)C(=O)O"
        ti = "Glycolic Acid" if n == 2 else f"(S)-2-Hydroxy{ACID_NAMES[n].lower()} Acid"
        add(f"oh2_acid_c{n}", ti, smi, "Alpha-Hydroxy Acids", "lab_graphite", ["hydroxy_acid", "alpha_hydroxy", f"c{n}"], ["CHEBI:2_hydroxy_acid"])

    # 4. 3-Hydroxy Acids (C3..C16, skip C4 BHB)
    for n in range(3, 17):
        if n == 4:
            continue
        smi = "OCCC(=O)O" if n == 3 else f"{'C' * (n - 3)}[C@@H](O)CC(=O)O"
        ti = "3-Hydroxypropionic Acid" if n == 3 else f"(R)-3-Hydroxy{ACID_NAMES[n].lower()} Acid"
        add(f"oh3_acid_c{n}", ti, smi, "Beta-Hydroxy Acids", "lab_graphite", ["hydroxy_acid", "beta_hydroxy", "beta_oxidation"], ["CHEBI:3_hydroxy_acid"])

    # 5. Omega-Hydroxy Acids (C5..C16)
    for n in range(5, 17):
        smi = f"O{'C' * (n - 1)}C(=O)O"
        add(f"oh_omega_acid_c{n}", f"{n}-Hydroxy{ACID_NAMES[n].lower()} Acid", smi,
            "Omega-Hydroxy Acids", "lab_graphite", ["omega_hydroxy_acid", "omega_oxidation"], ["CHEBI:hydroxy_acid"])

    # 6. 2-Oxo (Alpha-Keto) Acids (C4..C16 + branched & aromatic keto acids)
    for n in range(4, 17):
        smi = f"{'C' * (n - 2)}C(=O)C(=O)O"
        add(f"oxo2_acid_c{n}", f"2-Oxo{ACID_NAMES[n].lower()} Acid", smi,
            "Alpha-Keto Acids", "lab_graphite", ["keto_acid", "alpha_keto", f"c{n}"], ["CHEBI:2_oxo_acid"])

    branched_keto = [
        ("kiv", "alpha-Ketoisovaleric Acid (KIV)", "CC(C)C(=O)C(=O)O"),
        ("kic", "alpha-Ketoisocaproic Acid (KIC)", "CC(C)CC(=O)C(=O)O"),
        ("kmv", "alpha-Keto-beta-methylvaleric Acid (KMV)", "CC[C@H](C)C(=O)C(=O)O"),
        ("phenylpyruvic_acid", "Phenylpyruvic Acid", "O=C(O)C(=O)Cc1ccccc1"),
        ("hydroxyphenylpyruvic_4", "4-Hydroxyphenylpyruvic Acid", "O=C(O)C(=O)Cc1ccc(O)cc1"),
        ("oxoadipic_2", "2-Oxoadipic Acid", "O=C(O)CCCC(=O)C(=O)O"),
        ("oxopimelic_2", "2-Oxopimelic Acid", "O=C(O)CCCCC(=O)C(=O)O"),
        ("oxosuberic_2", "2-Oxosuberic Acid", "O=C(O)CCCCCC(=O)C(=O)O"),
        ("isobutyric_acid", "Isobutyric Acid", "CC(C)C(=O)O"),
        ("isovaleric_acid", "Isovaleric Acid", "CC(C)CC(=O)O"),
        ("methylbutyric_2", "(S)-2-Methylbutyric Acid", "CC[C@H](C)C(=O)O"),
        ("tiglic_acid", "Tiglic Acid", "C/C=C(\\C)C(=O)O"),
        ("methylcrotonic_3", "3-Methylcrotonic Acid", "CC(C)=CC(=O)O"),
        ("hmg_acid", "3-Hydroxy-3-methylglutaric Acid (HMG)", "CC(O)(CC(=O)O)CC(=O)O"),
        ("mevalonic_acid", "(R)-Mevalonic Acid", "C[C@](O)(CCO)CC(=O)O"),
        ("mevalonolactone", "(R)-Mevalonolactone", "C[C@]1(O)CCOC(=O)C1"),
        ("mevalonate_5_phosphate", "(R)-Mevalonate-5-phosphate", "C[C@](O)(CCOP(=O)(O)O)CC(=O)O"),
        ("mevalonate_5_pyrophosphate", "(R)-Mevalonate-5-pyrophosphate", "C[C@](O)(CCOP(=O)(O)OP(=O)(O)O)CC(=O)O"),
        ("ipp", "Isopentenyl Pyrophosphate (IPP)", "C=C(C)CCOP(=O)(O)OP(=O)(O)O"),
        ("dmapp", "Dimethylallyl Pyrophosphate (DMAPP)", "CC(C)=CCOP(=O)(O)OP(=O)(O)O"),
        ("gpp_terp", "Geranyl Pyrophosphate (GPP)", "CC(C)=CCC/C(C)=C/COP(=O)(O)OP(=O)(O)O"),
        ("fpp_terp", "Farnesyl Pyrophosphate (FPP)", "CC(C)=CCC/C(C)=C/CC/C(C)=C/COP(=O)(O)OP(=O)(O)O"),
    ]
    for sl, ti, sm in branched_keto:
        add(sl, ti, sm, "Branched-Chain, Keto & Mevalonate Intermediates", "lab_graphite", ["keto_acid", "mevalonate", sl], ["CHEBI:organic_acid"])

    # 7. 3-Oxo (Beta-Keto) Acids (C5..C16)
    for n in range(5, 17):
        smi = f"{'C' * (n - 3)}C(=O)CC(=O)O"
        add(f"oxo3_acid_c{n}", f"3-Oxo{ACID_NAMES[n].lower()} Acid", smi,
            "Beta-Keto Acids", "lab_graphite", ["beta_keto_acid", "beta_oxidation"], ["CHEBI:3_oxo_acid"])

    # 8. trans-2-Enoyl (Alpha,Beta-Unsaturated) Acids (C3..C16)
    for n in range(3, 17):
        smi = "C=CC(=O)O" if n == 3 else f"{'C' * (n - 3)}/C=C/C(=O)O"
        add(f"enoyl2_acid_c{n}", f"trans-2-{ACID_NAMES[n].replace('ic', 'enoic')} Acid", smi,
            "Enoyl Beta-Oxidation Intermediates", "lab_graphite", ["enoyl_acid", "beta_oxidation"], ["CHEBI:unsaturated_fatty_acid"])

    # 9. Acyl-L-Carnitines (C2..C22 saturated + branched/dicarboxyl/hydroxy = 36)
    for n in range(2, 23):
        smi = f"{'C' * (n - 1)}C(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"
        add(f"acylcarnitine_c{n}", f"{ACYL_NAMES[n]}-L-carnitine (C{n}:0)", smi,
            "Acylcarnitines", "muted_ochre", ["acylcarnitine", "beta_oxidation", f"c{n}"], ["CHEBI:acylcarnitine"])

    special_carn = [
        ("isobutyrylcarnitine", "Isobutyryl-L-carnitine (C4-iso)", "CC(C)C(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("isovalerylcarnitine", "Isovaleryl-L-carnitine (C5-iso)", "CC(C)CC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("methylbutyrylcarnitine_2", "2-Methylbutyryl-L-carnitine", "CCC(C)C(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("tiglylcarnitine", "Tiglyl-L-carnitine (C5:1)", "C/C=C(\\C)C(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("malonylcarnitine", "Malonyl-L-carnitine (C3-DC)", "O=C(O)CC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("methylmalonylcarnitine", "Methylmalonyl-L-carnitine (C4-DC)", "CC(C(=O)O)C(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("succinylcarnitine", "Succinyl-L-carnitine (C4-DC)", "O=C(O)CCC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("glutarylcarnitine", "Glutaryl-L-carnitine (C5-DC)", "O=C(O)CCCC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("adipylcarnitine", "Adipyl-L-carnitine (C6-DC)", "O=C(O)CCCCC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("oh_butyrylcarnitine_3", "3-Hydroxybutyryl-L-carnitine (C4-OH)", "CC(O)CC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("oh_isovalerylcarnitine_3", "3-Hydroxyisovaleryl-L-carnitine (C5-OH)", "CC(C)(O)CC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("oh_octanoylcarnitine_3", "3-Hydroxyoctanoyl-L-carnitine (C8-OH)", "CCCCCC(O)CC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("oh_palmitoylcarnitine_3", "3-Hydroxypalmitoyl-L-carnitine (C16-OH)", "CCCCCCCCCCCCCC(O)CC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("oleoylcarnitine", "Oleoyl-L-carnitine (C18:1)", "CCCCCCCC/C=C\\CCCCCCCC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
        ("linoleoylcarnitine", "Linoleoyl-L-carnitine (C18:2)", "CCCCC/C=C\\C/C=C\\CCCCCCCC(=O)O[C@H](CC(=O)[O-])C[N+](C)(C)C"),
    ]
    for sl, ti, sm in special_carn:
        add(sl, ti, sm, "Acylcarnitines", "muted_ochre", ["acylcarnitine", "inborn_error_biomarker"], ["CHEBI:acylcarnitine"])

    # 10. Acyl-Glycines (C3..C20 + branched/aromatic = 30)
    for n in range(3, 21):
        smi = f"{'C' * (n - 1)}C(=O)NCC(=O)O"
        add(f"acylglycine_c{n}", f"N-{ACYL_NAMES[n]}glycine", smi,
            "Acylglycines", "muted_ochre", ["acylglycine", "phase_ii_conjugate", f"c{n}"], ["CHEBI:acylglycine"])

    special_gly = [
        ("isobutyrylglycine", "Isobutyrylglycine", "CC(C)C(=O)NCC(=O)O"),
        ("isovalerylglycine", "Isovalerylglycine", "CC(C)CC(=O)NCC(=O)O"),
        ("methylbutyrylglycine_2", "2-Methylbutyrylglycine", "CCC(C)C(=O)NCC(=O)O"),
        ("tiglylglycine", "Tiglylglycine", "C/C=C(\\C)C(=O)NCC(=O)O"),
        ("phenylacetylglycine", "Phenylacetylglycine", "O=C(O)CNC(=O)Cc1ccccc1"),
        ("salicyluric_acid", "Salicyluric Acid (Salicyloylglycine)", "O=C(O)CNC(=O)c1ccccc1O"),
        ("nicotinuric_acid", "Nicotinuric Acid (Nicotinoylglycine)", "O=C(O)CNC(=O)c1cccnc1"),
        ("furoylglycine_2", "2-Furoylglycine", "O=C(O)CNC(=O)c1ccco1"),
        ("suberylglycine", "Suberylglycine", "O=C(O)CCCCCCC(=O)NCC(=O)O"),
        ("cinnamoylglycine", "Cinnamoylglycine", "O=C(O)CNC(=O)/C=C/c1ccccc1"),
        ("indoleacetylglycine", "Indole-3-acetylglycine", "O=C(O)CNC(=O)Cc1c[nH]c2ccccc12"),
        ("hydroxyhippuric_4", "4-Hydroxyhippuric Acid", "O=C(O)CNC(=O)c1ccc(O)cc1"),
    ]
    for sl, ti, sm in special_gly:
        add(sl, ti, sm, "Acylglycines", "muted_ochre", ["acylglycine", "phase_ii_conjugate"], ["CHEBI:acylglycine"])

    # 11. Acyl-Taurines (C2..C20)
    for n in range(2, 21):
        smi = f"{'C' * (n - 1)}C(=O)NCCS(=O)(=O)O"
        add(f"acyltaurine_c{n}", f"N-{ACYL_NAMES[n]}taurine", smi,
            "Acyltaurines", "muted_ochre", ["acyltaurine", "lipid_mediator", f"c{n}"], ["CHEBI:taurine_conjugate"])

    # 12. Acyl-L-Glutamines (C3..C18 + phenylacetylglutamine & benzoylglutamine)
    for n in range(3, 19):
        smi = f"{'C' * (n - 1)}C(=O)N[C@@H](CCC(=O)N)C(=O)O"
        add(f"acylgln_c{n}", f"N-{ACYL_NAMES[n]}-L-glutamine", smi,
            "Acylglutamines", "muted_ochre", ["acylglutamine", "conjugate", f"c{n}"], ["CHEBI:glutamine_derivative"])
    add("phenylacetylglutamine", "Phenylacetyl-L-glutamine (PAGln)", "NC(=O)CC[C@H](NC(=O)Cc1ccccc1)C(=O)O",
        "Acylglutamines", "muted_ochre", ["pagln", "microbiome_conjugate"], ["CHEBI:glutamine_derivative"])
    add("benzoylglutamine", "Benzoyl-L-glutamine", "NC(=O)CC[C@H](NC(=O)c1ccccc1)C(=O)O",
        "Acylglutamines", "muted_ochre", ["benzoylglutamine", "conjugate"], ["CHEBI:glutamine_derivative"])

    # 13. N-Acyl-Ethanolamides (NAEs, C2..C20 + OEA/AEA)
    for n in range(2, 21):
        smi = f"{'C' * (n - 1)}C(=O)NCCO"
        add(f"nae_c{n}", f"N-{ACYL_NAMES[n]}ethanolamine", smi,
            "N-Acylethanolamides", "muted_ochre", ["nae", "endocannabinoid_analog", f"c{n}"], ["CHEBI:acylethanolamine"])
    add("oleoylethanolamide", "Oleoylethanolamide (OEA)", "CCCCCCCC/C=C\\CCCCCCCC(=O)NCCO",
        "N-Acylethanolamides", "muted_ochre", ["oea", "ppara_agonist"], ["CHEBI:acylethanolamine"])
    add("anandamide", "Anandamide (AEA, Arachidonoylethanolamide)", "CCCCC/C=C\\C/C=C\\C/C=C\\C/C=C\\CCCC(=O)NCCO",
        "N-Acylethanolamides", "muted_ochre", ["aea", "endocannabinoid"], ["CHEBI:acylethanolamine"])

    # 14. Acyl-Phosphates (C3..C16), Acyl-SNAC Thioesters (C2..C18), N-Acyl-GABA (C2..C16), S-Acyl-Cysteines (C2..C16)
    for n in range(3, 17):
        add(f"acyl_phos_c{n}", f"{ACYL_NAMES[n]} Phosphate", f"{'C' * (n - 1)}C(=O)OP(=O)(O)O",
            "Acyl Phosphates", "lab_graphite", ["acyl_phosphate", "high_energy_intermediate"], ["CHEBI:acyl_phosphate"])
    for n in range(2, 19):
        add(f"acyl_snac_c{n}", f"{ACYL_NAMES[n]}-N-acetylcysteamine Thioester", f"{'C' * (n - 1)}C(=O)SCCNC(=O)C",
            "Acyl-Thioester CoA Mimics", "muted_ochre", ["acyl_thioester", "snac", "pks_substrate"], ["CHEBI:thioester"])
    for n in range(2, 17):
        add(f"acyl_gaba_c{n}", f"N-{ACYL_NAMES[n]}-GABA", f"{'C' * (n - 1)}C(=O)NCCCC(=O)O",
            "N-Acyl-GABA Conjugates", "terracotta", ["acyl_gaba", "neuro_lipid"], ["CHEBI:gaba_derivative"])
    for n in range(2, 17):
        add(f"sacyl_cys_c{n}", f"S-{ACYL_NAMES[n]}-L-cysteine", f"{'C' * (n - 1)}C(=O)SC[C@H](N)C(=O)O",
            "S-Acylcysteine Thioesters", "muted_ochre", ["s_acylation", "palmitoylation_model"], ["CHEBI:cysteine_derivative"])

    # 15. Phase II Metabolite Conjugates: O-Glucuronides & O-Sulfates (40 real aglycones x 2 = 80)
    # Aglycone SMILES with {X} replacing the phenolic/alcoholic H (attached to O): e.g. "{X}Oc1ccccc1"
    aglycones: List[Tuple[str, str, str]] = [
        ("phenol", "Phenol", "c1ccccc1"),
        ("p_cresol", "p-Cresol", "c1ccc(C)cc1"),
        ("o_cresol", "o-Cresol", "c1ccccc1C"),
        ("m_cresol", "m-Cresol", "c1cccc(C)c1"),
        ("catechol", "Catechol", "c1ccccc1O"),
        ("resorcinol", "Resorcinol", "c1cccc(O)c1"),
        ("hydroquinone", "Hydroquinone", "c1ccc(O)cc1"),
        ("guaiacol", "Guaiacol", "c1ccccc1OC"),
        ("vanillin", "Vanillin", "c1ccc(C=O)cc1OC"),
        ("vanillic_acid", "Vanillic Acid", "c1ccc(C(=O)O)cc1OC"),
        ("ferulic_acid", "Ferulic Acid", "c1ccc(/C=C/C(=O)O)cc1OC"),
        ("caffeic_acid", "Caffeic Acid", "c1ccc(/C=C/C(=O)O)cc1O"),
        ("protocatechuic_acid", "Protocatechuic Acid", "c1ccc(C(=O)O)cc1O"),
        ("gallic_acid", "Gallic Acid", "c1cc(C(=O)O)cc(O)c1O"),
        ("hydroxybenzoic_4", "4-Hydroxybenzoic Acid", "c1ccc(C(=O)O)cc1"),
        ("salicylic_acid", "Salicylic Acid", "c1ccccc1C(=O)O"),
        ("gentisic_acid", "Gentisic Acid", "c1ccc(O)cc1C(=O)O"),
        ("tyrosol", "Tyrosol", "c1ccc(CCO)cc1"),
        ("hydroxytyrosol", "Hydroxytyrosol", "c1ccc(CCO)cc1O"),
        ("serotonin", "Serotonin", "c1ccc2[nH]cc(CCN)c2c1"),
        ("dopamine_3", "Dopamine (3-O)", "c1cc(CCN)ccc1O"),
        ("dopamine_4", "Dopamine (4-O)", "c1ccc(CCN)cc1O"),
        ("hva", "Homovanillic Acid", "c1ccc(CC(=O)O)cc1OC"),
        ("vma", "Vanillylmandelic Acid", "c1ccc(C(O)C(=O)O)cc1OC"),
        ("hiaa_5", "5-HIAA", "c1ccc2[nH]cc(CC(=O)O)c2c1"),
        ("melatonin_6oh", "6-Hydroxymelatonin", "c1c(OC)cc2c(CC(=O)N)c[nH]c2c1"),
        ("indoxyl", "Indoxyl", "c1c[nH]c2ccccc12"),
        ("acetaminophen", "Acetaminophen", "c1ccc(NC(=O)C)cc1"),
        ("thymol", "Thymol", "c1cc(C)ccc1C(C)C"),
        ("carvacrol", "Carvacrol", "c1ccc(C(C)C)cc1C"),
        ("eugenol", "Eugenol", "c1ccc(CC=C)cc1OC"),
        ("p_coumaric_acid", "p-Coumaric Acid", "c1ccc(/C=C/C(=O)O)cc1"),
        ("syringic_acid", "Syringic Acid", "c1c(OC)cc(C(=O)O)cc1OC"),
        ("methyl_salicylate", "Methyl Salicylate", "c1ccccc1C(=O)OC"),
        ("ethyl_phenol_4", "4-Ethylphenol", "c1ccc(CC)cc1"),
        ("propyl_phenol_4", "4-Propylphenol", "c1ccc(CCC)cc1"),
        ("naphthol_1", "1-Naphthol", "c1ccc2ccccc2c1"),
        ("naphthol_2", "2-Naphthol", "c1cc2ccccc2cc1"),
        ("umbelliferone", "Umbelliferone", "c1cc2ccc(=O)oc2cc1"),
        ("resveratrol", "trans-Resveratrol", "c1ccc(/C=C/c2cc(O)cc(O)c2)cc1"),
    ]
    for a_sl, a_ti, a_smi in aglycones:
        # beta-D-Glucuronide (uses ring digit 7 so never collides with aromatic 1, 2)
        gluc_smi = f"O=C(O)[C@H]7O[C@@H](O{a_smi})[C@H](O)[C@@H](O)[C@@H]7O"
        add(f"glucuronide_{a_sl}", f"{a_ti} beta-D-Glucuronide", gluc_smi,
            "Phase II Glucuronide Conjugates", "terracotta", ["glucuronide", "ugt", "phase_ii"], ["CHEBI:glucuronide"])
        # O-Sulfate (skip indoxyl & p_cresol already in Section 1)
        if a_sl not in ("indoxyl", "p_cresol"):
            sulf_smi = f"O=S(=O)(O)O{a_smi}"
            add(f"sulfate_{a_sl}", f"{a_ti} O-Sulfate", sulf_smi,
                "Phase II Sulfate Conjugates", "terracotta", ["sulfate_conjugate", "sult", "phase_ii"], ["CHEBI:aryl_sulfate"])

    # 16. Mercapturic Acids (N-Acetyl-S-R-L-cysteine Phase II conjugates, 30)
    mercapturic_r = [
        ("methyl", "Methyl", "C"),
        ("ethyl", "Ethyl", "CC"),
        ("propyl", "Propyl", "CCC"),
        ("isopropyl", "Isopropyl", "C(C)C"),
        ("butyl", "Butyl", "CCCC"),
        ("isobutyl", "Isobutyl", "CC(C)C"),
        ("pentyl", "Pentyl", "CCCCC"),
        ("hexyl", "Hexyl", "CCCCCC"),
        ("octyl", "Octyl", "CCCCCCCC"),
        ("allyl", "Allyl", "CC=C"),
        ("crotyl", "Crotyl", "CC=CC"),
        ("benzyl", "Benzyl", "Cc1ccccc1"),
        ("phenethyl", "Phenethyl", "CCc1ccccc1"),
        ("phenyl", "Phenyl", "c1ccccc1"),
        ("p_tolyl", "4-Tolyl", "c1ccc(C)cc1"),
        ("hydroxyethyl_2", "2-Hydroxyethyl", "CCO"),
        ("hydroxypropyl_3", "3-Hydroxypropyl", "CCCO"),
        ("hydroxypropyl_2", "2-Hydroxypropyl", "CC(O)C"),
        ("hydroxybutyl_4", "4-Hydroxybutyl", "CCCCO"),
        ("carboxyethyl_2", "2-Carboxyethyl", "CCC(=O)O"),
        ("carboxymethyl", "Carboxymethyl", "CC(=O)O"),
        ("carbamoylethyl_2", "2-Carbamoylethyl (Acrylamide Adduct)", "CCC(=O)N"),
        ("cyanoethyl_2", "2-Cyanoethyl (Acrylonitrile Adduct)", "CCC#N"),
        ("oxobutyl_3", "3-Oxobutyl", "CCC(=O)C"),
        ("oxopropyl_2", "2-Oxopropyl", "CC(=O)C"),
        ("dihydroxypropyl_2_3", "2,3-Dihydroxypropyl", "CC(O)CO"),
        ("acetonyl", "2-Oxopentyl", "CCCC(=O)C"),
        ("furfuryl", "Furfuryl", "Cc1ccco1"),
        ("p_chlorophenyl", "4-Chlorophenyl", "c1ccc(Cl)cc1"),
        ("p_nitrophenyl", "4-Nitrophenyl", "c1ccc([N+](=O)[O-])cc1"),
    ]
    for r_sl, r_ti, r_smi in mercapturic_r:
        smi = f"CC(=O)N[C@@H](CS{r_smi})C(=O)O"
        add(f"mercapturic_{r_sl}", f"N-Acetyl-S-{r_ti}-L-cysteine (Mercapturic Acid)", smi,
            "Mercapturic Acid Conjugates", "terracotta", ["mercapturic_acid", "gst_pathway", "phase_ii"], ["CHEBI:mercapturic_acid"])

    # 17. Phosphorylated, Deoxy, Amino & Modified Carbohydrates (~120)
    # Open-chain aldoses/ketoses/alditols/aldonic/aldaric acids + pyranose/furanose derivatives
    hexose_cores = [
        ("glc", "D-Gluco", "[C@H](O)[C@@H](O)[C@H](O)[C@H](O)"),
        ("gal", "D-Galacto", "[C@H](O)[C@@H](O)[C@@H](O)[C@H](O)"),
        ("man", "D-Manno", "[C@@H](O)[C@@H](O)[C@H](O)[C@H](O)"),
        ("alt", "D-Altro", "[C@@H](O)[C@H](O)[C@H](O)[C@H](O)"),
        ("all", "D-Allo", "[C@H](O)[C@H](O)[C@H](O)[C@H](O)"),
        ("gul", "D-Gulo", "[C@H](O)[C@H](O)[C@@H](O)[C@H](O)"),
        ("ido", "D-Ido", "[C@@H](O)[C@H](O)[C@@H](O)[C@H](O)"),
        ("tal", "D-Talo", "[C@@H](O)[C@@H](O)[C@@H](O)[C@H](O)"),
    ]
    for h_sl, h_ti, h_mid in hexose_cores:
        # Open-chain aldose (skip glc already in Section 1)
        if h_sl != "glc":
            add(f"aldose_{h_sl}", f"{h_ti}se (Open-Chain)", f"O=C{h_mid}CO",
                "Aldoses & Sugar-Phosphates", "sage_teal", ["aldose", "hexose", h_sl], ["CHEBI:aldohexose"])
        # Open-chain 6-phosphate
        add(f"aldose_{h_sl}_6p", f"{h_ti}se-6-phosphate (Open-Chain)", f"O=C{h_mid}COP(=O)(O)O",
            "Aldoses & Sugar-Phosphates", "sage_teal", ["sugar_phosphate", "hexose_6p", h_sl], ["CHEBI:hexose_phosphate"])
        # Aldonic acid (skip glc already in Section 1)
        if h_sl != "glc":
            add(f"aldonic_{h_sl}", f"{h_ti}nic Acid", f"O=C(O){h_mid}CO",
                "Aldonic & Aldaric Acids", "sage_teal", ["aldonic_acid", h_sl], ["CHEBI:aldonic_acid"])
        # 6-Phosphoaldonic acid (skip glc already in Section 1)
        if h_sl != "glc":
            add(f"aldonic_{h_sl}_6p", f"6-Phospho-{h_ti}nic Acid", f"O=C(O){h_mid}COP(=O)(O)O",
                "Aldonic & Aldaric Acids", "sage_teal", ["phosphoaldonic_acid", h_sl], ["CHEBI:aldonic_acid"])
        # Aldaric acid
        add(f"aldaric_{h_sl}", f"{h_ti}ric Acid (Aldaric)", f"O=C(O){h_mid}C(=O)O",
            "Aldonic & Aldaric Acids", "sage_teal", ["aldaric_acid", h_sl], ["CHEBI:aldaric_acid"])
        # Alditol (skip glc/sorbitol)
        if h_sl != "glc":
            add(f"alditol_{h_sl}", f"{h_ti}tol (Hexose Alcohol)", f"OC{h_mid}CO",
                "Alditols & Sugar Alcohols", "sage_teal", ["alditol", "polyol", h_sl], ["CHEBI:alditol"])
        # Alditol-1-phosphate
        add(f"alditol_{h_sl}_1p", f"{h_ti}tol-1-phosphate", f"O=P(O)(O)OC{h_mid}CO",
            "Alditols & Sugar Alcohols", "sage_teal", ["alditol_phosphate", h_sl], ["CHEBI:alditol_phosphate"])
        # 6-Deoxyhexose (open-chain)
        add(f"deoxy6_{h_sl}", f"6-Deoxy-{h_ti}se", f"O=C{h_mid}C",
            "Deoxy & Modified Sugars", "sage_teal", ["deoxy_sugar", h_sl], ["CHEBI:deoxy_sugar"])
        # 6-O-Sulfo-hexose
        add(f"sulfo6_{h_sl}", f"{h_ti}se-6-O-sulfate", f"O=C{h_mid}COS(=O)(=O)O",
            "Sulfated & Modified Sugars", "sage_teal", ["sulfated_sugar", h_sl], ["CHEBI:carbohydrate_sulfate"])
        # 6-O-Methyl-hexose
        add(f"ome6_{h_sl}", f"6-O-Methyl-{h_ti}se", f"O=C{h_mid}COC",
            "Deoxy & Modified Sugars", "sage_teal", ["methyl_sugar", h_sl], ["CHEBI:carbohydrate"])
        # 6-Amino-6-deoxy-hexose
        add(f"amino6_{h_sl}", f"6-Amino-6-deoxy-{h_ti}se", f"O=C{h_mid}CN",
            "Amino Sugars", "sage_teal", ["amino_sugar", h_sl], ["CHEBI:amino_sugar"])
        # 6-Acetamido-6-deoxy-hexose
        add(f"acetamido6_{h_sl}", f"6-Acetamido-6-deoxy-{h_ti}se", f"O=C{h_mid}CNC(=O)C",
            "Amino Sugars", "sage_teal", ["acetamido_sugar", h_sl], ["CHEBI:amino_sugar"])

    # 18. Acylglycerols & Lysophospholipids (~175)
    # 1-Monoacylglycerols (C2..C20)
    for n in range(2, 21):
        add(f"mag1_c{n}", f"1-{ACYL_NAMES[n]}-sn-glycerol (1-MAG C{n}:0)", f"{'C' * (n - 1)}C(=O)OC[C@H](O)CO",
            "Monoacylglycerols", "muted_ochre", ["monoacylglycerol", "mag", f"c{n}"], ["CHEBI:monoacylglycerol"])
    # 2-Monoacylglycerols (C2..C20 + 2-AG)
    for n in range(2, 21):
        add(f"mag2_c{n}", f"2-{ACYL_NAMES[n]}glycerol (2-MAG C{n}:0)", f"{'C' * (n - 1)}C(=O)OC(CO)CO",
            "Monoacylglycerols", "muted_ochre", ["monoacylglycerol", "2_mag", f"c{n}"], ["CHEBI:monoacylglycerol"])
    add("mag2_arachidonoyl", "2-Arachidonoylglycerol (2-AG)", "CCCCC/C=C\\C/C=C\\C/C=C\\C/C=C\\CCCC(=O)OC(CO)CO",
        "Monoacylglycerols", "muted_ochre", ["2ag", "endocannabinoid"], ["CHEBI:monoacylglycerol"])

    # 1-Acyl-sn-glycerol-3-phosphates (LPA C4..C20)
    for n in range(4, 21):
        add(f"lpa1_c{n}", f"1-{ACYL_NAMES[n]}-sn-glycerol-3-phosphate (LPA {n}:0)",
            f"{'C' * (n - 1)}C(=O)OC[C@H](O)COP(=O)(O)O",
            "Lysophosphatidic Acids", "muted_ochre", ["lpa", "lysophospholipid", f"c{n}"], ["CHEBI:lysophosphatidic_acid"])

    # 2-Acyl-sn-glycerol-3-phosphates (2-LPA C4..C20)
    for n in range(4, 21):
        add(f"lpa2_c{n}", f"2-{ACYL_NAMES[n]}-sn-glycerol-3-phosphate (2-LPA {n}:0)",
            f"{'C' * (n - 1)}C(=O)O[C@H](CO)COP(=O)(O)O",
            "Lysophosphatidic Acids", "muted_ochre", ["lpa", "2_lpa", "lysophospholipid", f"c{n}"], ["CHEBI:lysophosphatidic_acid"])

    # 1-Acyl-sn-glycero-3-phosphocholines (LPC C6..C20)
    for n in range(6, 21):
        add(f"lpc_c{n}", f"1-{ACYL_NAMES[n]}-sn-glycero-3-phosphocholine (LPC {n}:0)",
            f"{'C' * (n - 1)}C(=O)OC[C@H](O)COP(=O)([O-])OCC[N+](C)(C)C",
            "Lysophosphatidylcholines", "muted_ochre", ["lpc", "lysophospholipid", f"c{n}"], ["CHEBI:lysophosphatidylcholine"])

    # 1-Acyl-sn-glycero-3-phosphoethanolamines (LPE C6..C20)
    for n in range(6, 21):
        add(f"lpe_c{n}", f"1-{ACYL_NAMES[n]}-sn-glycero-3-phosphoethanolamine (LPE {n}:0)",
            f"{'C' * (n - 1)}C(=O)OC[C@H](O)COP(=O)(O)OCCN",
            "Lysophosphatidylethanolamines", "muted_ochre", ["lpe", "lysophospholipid", f"c{n}"], ["CHEBI:lysophosphatidylethanolamine"])

    # 1-Acyl-sn-glycero-3-phosphoserines (LPS C6..C20)
    for n in range(6, 21):
        add(f"lps_c{n}", f"1-{ACYL_NAMES[n]}-sn-glycero-3-phospho-L-serine (LPS {n}:0)",
            f"{'C' * (n - 1)}C(=O)OC[C@H](O)COP(=O)(O)OC[C@H](N)C(=O)O",
            "Lysophosphatidylserines", "muted_ochre", ["lps", "lysophospholipid", f"c{n}"], ["CHEBI:lysophosphatidylserine"])

    # 1-Acyl-sn-glycero-3-phosphoglycerols (LPG C6..C20)
    for n in range(6, 21):
        add(f"lpg_c{n}", f"1-{ACYL_NAMES[n]}-sn-glycero-3-phosphoglycerol (LPG {n}:0)",
            f"{'C' * (n - 1)}C(=O)OC[C@H](O)COP(=O)(O)OC[C@H](O)CO",
            "Lysophosphatidylglycerols", "muted_ochre", ["lpg", "lysophospholipid", f"c{n}"], ["CHEBI:lysophosphatidylglycerol"])

    # 19. Short/Medium-Chain N-Acyl Amino Acid Lipid Mediators (12 canonical AAs x C3..C18)
    acyl_aa_specs = [
        ("ala", "L-alanine", "N[C@@H](C)C(=O)O", "Acylalanines"),
        ("ser", "L-serine", "N[C@@H](CO)C(=O)O", "Acylserines"),
        ("leu", "L-leucine", "N[C@@H](CC(C)C)C(=O)O", "Acylleucines"),
        ("phe", "L-phenylalanine", "N[C@@H](Cc1ccccc1)C(=O)O", "Acylphenylalanines"),
        ("val", "L-valine", "N[C@@H](C(C)C)C(=O)O", "Acylvalines"),
        ("ile", "L-isoleucine", "N[C@@H]([C@@H](C)CC)C(=O)O", "Acylisoleucines"),
        ("asp", "L-aspartate", "N[C@@H](CC(=O)O)C(=O)O", "Acylaspartates"),
        ("glu", "L-glutamate", "N[C@@H](CCC(=O)O)C(=O)O", "Acylglutamates"),
        ("tyr", "L-tyrosine", "N[C@@H](Cc1ccc(O)cc1)C(=O)O", "Acyltyrosines"),
        ("trp", "L-tryptophan", "N[C@@H](Cc1c[nH]c2ccccc12)C(=O)O", "Acyltryptophans"),
        ("met", "L-methionine", "N[C@@H](CCSC)C(=O)O", "Acylmethionines"),
        ("pro", "L-proline", "N1CCC[C@H]1C(=O)O", "Acylprolines"),
    ]
    for aa_sl, aa_lbl, aa_tail, coll in acyl_aa_specs:
        for n in range(3, 19):
            add(f"acyl_{aa_sl}_c{n}", f"N-{ACYL_NAMES[n]}-{aa_lbl}",
                f"{'C' * (n - 1)}C(=O){aa_tail}",
                coll, "slate_blue", [f"acyl_{aa_sl}", "n_acyl_amino_acid", f"c{n}"], ["CHEBI:n_acyl_amino_acid"])

    # 20. Pentose & Tetrose Aldoses, Ketoses, Aldonic/Aldaric Acids & Sugar-Phosphates (~55)
    pentose_cores = [
        ("rib", "D-Ribo", "[C@H](O)[C@H](O)[C@H](O)"),
        ("ara", "D-Arabino", "[C@@H](O)[C@H](O)[C@H](O)"),
        ("xyl", "D-Xylo", "[C@H](O)[C@@H](O)[C@H](O)"),
        ("lyx", "D-Lyxo", "[C@@H](O)[C@@H](O)[C@H](O)"),
    ]
    for p_sl, p_ti, p_mid in pentose_cores:
        add(f"aldopentose_{p_sl}", f"{p_ti}se (Open-Chain)", f"O=C{p_mid}CO",
            "Pentoses & Sugar-Phosphates", "sage_teal", ["aldopentose", p_sl], ["CHEBI:aldopentose"])
        add(f"aldopentose_{p_sl}_5p", f"{p_ti}se-5-phosphate (Open-Chain)", f"O=C{p_mid}COP(=O)(O)O",
            "Pentoses & Sugar-Phosphates", "sage_teal", ["pentose_5p", "sugar_phosphate", p_sl], ["CHEBI:pentose_phosphate"])
        add(f"pentonic_{p_sl}", f"{p_ti}nic Acid", f"O=C(O){p_mid}CO",
            "Aldonic & Aldaric Acids", "sage_teal", ["pentonic_acid", p_sl], ["CHEBI:aldonic_acid"])
        add(f"pentonic_{p_sl}_5p", f"5-Phospho-{p_ti}nic Acid", f"O=C(O){p_mid}COP(=O)(O)O",
            "Aldonic & Aldaric Acids", "sage_teal", ["phosphopentonic_acid", p_sl], ["CHEBI:aldonic_acid"])
        add(f"pentaric_{p_sl}", f"{p_ti}ric Acid", f"O=C(O){p_mid}C(=O)O",
            "Aldonic & Aldaric Acids", "sage_teal", ["pentaric_acid", p_sl], ["CHEBI:aldaric_acid"])
        add(f"pentitol_{p_sl}_5p", f"{p_ti}tol-5-phosphate", f"OC{p_mid}COP(=O)(O)O",
            "Alditols & Sugar Alcohols", "sage_teal", ["pentitol_phosphate", p_sl], ["CHEBI:alditol_phosphate"])
        add(f"deoxy5_{p_sl}", f"5-Deoxy-{p_ti}se", f"O=C{p_mid}C",
            "Deoxy & Modified Sugars", "sage_teal", ["deoxy_pentose", p_sl], ["CHEBI:deoxy_sugar"])
        add(f"sulfo5_{p_sl}", f"{p_ti}se-5-O-sulfate", f"O=C{p_mid}COS(=O)(=O)O",
            "Sulfated & Modified Sugars", "sage_teal", ["sulfated_pentose", p_sl], ["CHEBI:carbohydrate_sulfate"])

    ketoses_extra = [
        ("d_fructose_open", "D-Fructose (Open-Chain)", "O=C(CO)[C@@H](O)[C@H](O)[C@H](O)CO"),
        ("d_psicose_open", "D-Psicose (Allulose)", "O=C(CO)[C@H](O)[C@H](O)[C@H](O)CO"),
        ("d_sorbose_open", "D-Sorbose", "O=C(CO)[C@@H](O)[C@H](O)[C@@H](O)CO"),
        ("d_tagatose_open", "D-Tagatose", "O=C(CO)[C@@H](O)[C@@H](O)[C@H](O)CO"),
        ("d_ribulose_open", "D-Ribulose", "O=C(CO)[C@H](O)[C@H](O)CO"),
        ("d_xylulose_open", "D-Xylulose", "O=C(CO)[C@@H](O)[C@H](O)CO"),
        ("d_erythrulose", "D-Erythrulose", "O=C(CO)[C@H](O)CO"),
        ("d_sedoheptulose", "D-Sedoheptulose", "O=C(CO)[C@@H](O)[C@H](O)[C@H](O)[C@H](O)CO"),
        ("d_erythrose", "D-Erythrose", "O=C[C@H](O)[C@H](O)CO"),
        ("d_threose", "D-Threose", "O=C[C@@H](O)[C@H](O)CO"),
        ("d_threose_4p", "D-Threose-4-phosphate", "O=C[C@@H](O)[C@H](O)COP(=O)(O)O"),
        ("d_erythronic_acid", "D-Erythronic Acid", "O=C(O)[C@H](O)[C@H](O)CO"),
        ("d_threonic_acid", "D-Threonic Acid", "O=C(O)[C@@H](O)[C@H](O)CO"),
    ]
    for sl, ti, sm in ketoses_extra:
        add(sl, ti, sm, "Ketoses, Tetroses & Aldoses", "sage_teal", ["carbohydrate", "ketose", sl], ["CHEBI:monosaccharide"])

    # 21. Methyl-Branched Dicarboxylic Acids, O-Methylated Phenolics & N-Acetyl Amines (~45)
    for n in range(5, 13):
        add(f"me2_diacid_c{n}", f"2-Methyl{DIACID_NAMES[n].lower()} Acid", f"O=C(O)C(C){'C' * (n - 3)}C(=O)O",
            "Branched Dicarboxylic Acids", "lab_graphite", ["methyl_dicarboxylic_acid", f"c{n}"], ["CHEBI:dicarboxylic_acid"])
        add(f"me3_diacid_c{n}", f"3-Methyl{DIACID_NAMES[n].lower()} Acid", f"O=C(O)CC(C){'C' * (n - 4)}C(=O)O",
            "Branched Dicarboxylic Acids", "lab_graphite", ["methyl_dicarboxylic_acid", f"c{n}"], ["CHEBI:dicarboxylic_acid"])

    extra_phase2 = [
        ("n_acetylputrescine", "N-Acetylputrescine", "CC(=O)NCCCCN"),
        ("n_acetylcadaverine", "N-Acetylcadaverine", "CC(=O)NCCCCCN"),
        ("n_acetylhistamine", "N-Acetylhistamine", "CC(=O)NCCc1c[nH]cn1"),
        ("n_acetyldopamine", "N-Acetyldopamine", "CC(=O)NCCc1ccc(O)c(O)c1"),
        ("n_acetyltyramine", "N-Acetyltyramine", "CC(=O)NCCc1ccc(O)cc1"),
        ("n_acetyltryptamine", "N-Acetyltryptamine", "CC(=O)NCCc1c[nH]c2ccccc12"),
        ("n_acetylphenethylamine", "N-Acetylphenethylamine", "CC(=O)NCCc1ccccc1"),
        ("veratric_acid", "Veratric Acid (3,4-Dimethoxybenzoic Acid)", "COc1ccc(C(=O)O)cc1OC"),
        ("homoveratric_acid", "Homoveratric Acid", "COc1ccc(CC(=O)O)cc1OC"),
        ("sinapic_acid", "Sinapic Acid", "COc1cc(/C=C/C(=O)O)cc(OC)c1O"),
        ("isoferulic_acid", "Isoferulic Acid", "COc1ccc(/C=C/C(=O)O)cc1O"),
        ("anisic_acid_4", "4-Methoxybenzoic Acid (p-Anisic Acid)", "COc1ccc(C(=O)O)cc1"),
        ("galnac", "N-Acetyl-D-galactosamine (GalNAc)", "CC(=O)N[C@@H]1[C@H](O)O[C@H](CO)[C@H](O)[C@@H]1O"),
        ("mannac", "N-Acetyl-D-mannosamine (ManNAc)", "CC(=O)N[C@H]1[C@H](O)O[C@H](CO)[C@@H](O)[C@@H]1O"),
        ("muramic_acid_nac", "N-Acetylmuramic Acid (MurNAc)", "CC(=O)N[C@@H]1[C@H](O)O[C@H](CO)[C@@H](O)[C@@H]1O[C@@H](C)C(=O)O"),
    ]
    for sl, ti, sm in extra_phase2:
        add(sl, ti, sm, "Phase II & Microbiome Metabolites", "terracotta", ["phase_ii", "microbiome_metabolite", sl], ["CHEBI:metabolite"])

    return items


# =============================================================================
# MAIN PIPELINE: RENDER, VALIDATE, DEDUPLICATE, WRITE SHARD V2_13
# =============================================================================

def main() -> None:
    t0 = time.time()

    sections: List[Tuple[str, List[MolSpec]]] = [
        ("Core Metabolites & Cofactors", build_core_metabolites()),
        ("Canonical, Non-Canonical & PTM Amino Acids", build_amino_acids()),
        ("Peptide & PTM-Peptide Library", build_peptides()),
        ("Nucleotides, Nucleosides & Modified Bases", build_nucleotides()),
        ("Metabolic Conjugates, Acyl-Esters & Sugar-Phosphates", build_metabolic_conjugates_and_acids()),
    ]

    all_specs: List[MolSpec] = []
    for sec_name, specs in sections:
        print(f"  [plan] {sec_name}: {len(specs)} candidates")
        all_specs.extend(specs)
    print(f"  [plan] Total candidates: {len(all_specs)}")

    records: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()
    seen_smiles: Set[str] = set()
    seen_ik: Set[str] = set()
    seen_geom: Set[str] = set()
    dup_smiles = 0
    dup_geom = 0
    dup_id = 0
    val_errors: List[str] = []

    for slug, title, smiles, category, collection, palette, tags, ontology in all_specs:
        if len(records) >= TARGET_COUNT:
            break
        iid = f"{PREFIX}{_slug(slug)}"
        if iid in seen_ids:
            dup_id += 1
            continue
        if smiles in seen_smiles:
            dup_smiles += 1
            continue
        try:
            ik = chem_kit.canonical_fixed_h_inchikey(smiles)
            if ik in seen_ik:
                dup_smiles += 1
                continue
            svg, formula, mw = chem_kit.smiles_to_svg(
                smiles,
                title,
                palette=palette,
                validate=True,
            )
        except Exception as exc:
            val_errors.append(f"{iid} ({title}): {exc}")
            continue

        geom_only = svg_kit.COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        if h_geom in seen_geom:
            dup_geom += 1
            continue

        seen_ids.add(iid)
        seen_smiles.add(smiles)
        seen_ik.add(ik)
        seen_geom.add(h_geom)

        records.append(
            {
                "id": iid,
                "title": title,
                "category": category,
                "collection": collection,
                "palette": palette,
                "tags": tags,
                "ontology": ontology,
                "formula": formula,
                "smiles": smiles,
                "mw": mw,
                "svg": svg,
            }
        )

    if val_errors:
        print(f"WARNING: {len(val_errors)} SMILES validation errors:")
        for e in val_errors[:15]:
            print(f"  - {e}")
        raise SystemExit(1)

    print(
        f"  [dedup] accepted={len(records)} (dup_id={dup_id}, dup_smiles={dup_smiles}, dup_geom={dup_geom})"
    )
    if len(records) < TARGET_COUNT:
        raise AssertionError(f"Only generated {len(records)} unique molecules < {TARGET_COUNT}")

    summary = svg_kit.write_v2_shard(
        13,
        records,
        PREFIX,
        TARGET_COUNT,
        DOMAIN_TITLE,
    )
    dt = time.time() - t0
    summary["elapsed_s"] = round(dt, 2)
    print(f"SUCCESS shard_v2_13: {summary}")


if __name__ == "__main__":
    main()
