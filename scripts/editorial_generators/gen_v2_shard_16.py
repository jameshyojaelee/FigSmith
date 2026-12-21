#!/usr/bin/env python3
"""Swarm Agent V2-16 (Chemistry Shard 4/8): Small-Molecule Pharmacology, Drug Pharmacophores
& Medicinal Chemistry SAR Series (5,000 valence-verified 2D Editorial Flat-Scientific icons).

Outputs:
  corpus/editorial_scientific/expansion_50k/shard_v2_16.jsonl.zst
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

GEN_DIR = Path(__file__).resolve().parent
if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

import chem_kit
import svg_kit as kit

PREFIX = "fs_ed_chm_pha_"
SHARD_INDEX = 16
TARGET_COUNT = 5000
DOMAIN_TITLE = "Pharmacology & Medicinal Chemistry Scaffolds"

# ---------------------------------------------------------------------------
# Canonical Molecular Graph Invariant (pure-Python 4-round Weisfeiler-Lehman)
# ---------------------------------------------------------------------------

def canonical_mol_key(smiles: str, formula: str) -> str:
    """Compute a graph-isomorphism-invariant canonical key for a parsed SMILES."""
    mol = chem_kit.parse_smiles(smiles)
    adj = mol.adj()
    n = len(mol.atoms)
    labels: List[str] = []
    for a in mol.atoms:
        ih = chem_kit._implicit_hydrogens(mol, adj, a.idx)
        deg = len(adj[a.idx])
        labels.append(f"{a.symbol}|{'a' if a.aromatic else 'A'}|{a.charge}|{ih}|{deg}")
    for _ in range(4):
        new_labels: List[str] = []
        for u in range(n):
            nbr_sigs = sorted(f"{bd.order}:{labels[v]}" for v, bd in adj[u])
            raw = labels[u] + "(" + ",".join(nbr_sigs) + ")"
            new_labels.append(hashlib.blake2b(raw.encode("utf-8"), digest_size=8).hexdigest())
        labels = new_labels
    canon = formula + "|" + str(n) + "|" + str(len(mol.bonds)) + "|" + ",".join(sorted(labels))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Section 1: Canonical Generic Small-Molecule Reference Drugs (~255 entries)
# Format: (slug, title, smiles, therapeutic_class, category, palette, extra_tags, ontology)
# Strictly generic INN / IUPAC names — ZERO commercial brand names!
# ---------------------------------------------------------------------------

CANONICAL_DRUGS: List[Tuple[str, str, str, str, str, str, List[str], List[str]]] = [
    # --- Analgesics, NSAIDs & Anti-inflammatory ---
    ("acetylsalicylic_acid", "Acetylsalicylic Acid", "CC(=O)Oc1ccccc1C(=O)O", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "cox_inhibitor", "antiplatelet", "salicylate"], ["CHEBI:15365", "ATC:N02BA01"]),
    ("salicylic_acid", "Salicylic Acid", "O=C(O)c1ccccc1O", "Analgesic & NSAID", "clinical-medical", "terracotta", ["salicylate", "keratolytic", "anti_inflammatory"], ["CHEBI:16914", "ATC:D01AE12"]),
    ("diflunisal", "Diflunisal", "O=C(O)c1cc(-c2ccc(F)cc2F)ccc1O", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "salicylate", "cox_inhibitor"], ["CHEBI:4543", "ATC:N02BA11"]),
    ("salsalate", "Salsalate", "O=C(O)c1ccccc1OC(=O)c1ccccc1O", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "salicylate", "dimer"], ["CHEBI:9014", "ATC:N02BA06"]),
    ("acetaminophen", "Acetaminophen (Paracetamol)", "CC(=O)Nc1ccc(O)cc1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["analgesic", "antipyretic", "anilide"], ["CHEBI:46195", "ATC:N02BE01"]),
    ("ibuprofen", "Ibuprofen", "CC(C)Cc1ccc(C(C)C(=O)O)cc1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "arylpropionic_acid", "cox_inhibitor"], ["CHEBI:5855", "ATC:M01AE01"]),
    ("naproxen", "Naproxen", "COc1ccc2cc(C(C)C(=O)O)ccc2c1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "arylpropionic_acid", "cox_inhibitor"], ["CHEBI:7476", "ATC:M01AE02"]),
    ("ketoprofen", "Ketoprofen", "CC(C(=O)O)c1cccc(C(=O)c2ccccc2)c1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "arylpropionic_acid", "benzophenone"], ["CHEBI:6128", "ATC:M01AE03"]),
    ("flurbiprofen", "Flurbiprofen", "CC(C(=O)O)c1ccc(-c2ccccc2)c(F)c1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "arylpropionic_acid", "biphenyl"], ["CHEBI:5130", "ATC:M01AE09"]),
    ("fenoprofen", "Fenoprofen", "CC(C(=O)O)c1cccc(Oc2ccccc2)c1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "arylpropionic_acid"], ["CHEBI:5008", "ATC:M01AE04"]),
    ("oxaprozin", "Oxaprozin", "O=C(O)CCc1nc(-c2ccccc2)c(-c2ccccc2)o1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "oxazole", "cox_inhibitor"], ["CHEBI:7813", "ATC:M01AE12"]),
    ("indomethacin", "Indomethacin", "COc1ccc2c(c1)c(CC(=O)O)c(C)n2C(=O)c1ccc(Cl)cc1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "indole_acetic_acid", "cox_inhibitor"], ["CHEBI:49662", "ATC:M01AB01"]),
    ("sulindac", "Sulindac", "CC1=C(CC(=O)O)c2cc(F)ccc2/C1=C\\c1ccc(S(C)=O)cc1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "indene", "prodrug"], ["CHEBI:9343", "ATC:M01AB02"]),
    ("etodolac", "Etodolac", "CCc1cccc2c1[nH]c1c2CCOC1(CC)CC(=O)O", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "pyranocarboxylic_acid"], ["CHEBI:4910", "ATC:M01AB08"]),
    ("diclofenac", "Diclofenac", "O=C(O)Cc1ccccc1Nc1c(Cl)cccc1Cl", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "phenylacetic_acid", "cox_inhibitor"], ["CHEBI:47381", "ATC:M01AB05"]),
    ("ketorolac", "Ketorolac", "O=C(O)C1CCn2c1ccc2C(=O)c1ccccc1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "pyrrolizine", "analgesic"], ["CHEBI:6129", "ATC:M01AB15"]),
    ("celecoxib", "Celecoxib", "Cc1ccc(-c2cc(C(F)(F)F)nn2-c2ccc(S(N)(=O)=O)cc2)cc1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "cox2_selective", "diarylpyrazole", "sulfonamide"], ["CHEBI:41423", "ATC:M01AH01"]),
    ("etoricoxib", "Etoricoxib", "Cc1ccc(-c2ncc(Cl)cc2-c2ccc(S(C)(=O)=O)cc2)cn1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "cox2_selective", "bipyridine"], ["CHEBI:4914", "ATC:M01AH05"]),
    ("meloxicam", "Meloxicam", "Cc1cnc(NC(=O)C2=C(O)c3ccccc3S(=O)(=O)N2C)s1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "oxicam", "cox2_preferential"], ["CHEBI:6732", "ATC:M01AC06"]),
    ("piroxicam", "Piroxicam", "CN1C(C(=O)Nc2ccccn2)=C(O)c2ccccc2S1(=O)=O", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "oxicam", "benzothiazine"], ["CHEBI:8249", "ATC:M01AC01"]),
    ("mefenamic_acid", "Mefenamic Acid", "Cc1cccc(Nc2ccccc2C(=O)O)c1C", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "fenamate", "anthranilic_acid"], ["CHEBI:6725", "ATC:M01AG01"]),
    ("nabumetone", "Nabumetone", "COc1ccc2cc(CCC(C)=O)ccc2c1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["nsaid", "naphthylalkanone", "prodrug"], ["CHEBI:7448", "ATC:M01AX01"]),
    ("tramadol", "Tramadol", "COc1cccc(C2(O)CCCCC2CN(C)C)c1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["opioid_analgesic", "snri_activity"], ["CHEBI:9648", "ATC:N02AX02"]),
    ("morphine", "Morphine", "CN1CC[C@]23c4c5ccc(O)c4O[C@H]2[C@@H](O)C=C[C@H]3[C@H]1C5", "Analgesic & NSAID", "clinical-medical", "terracotta", ["opioid", "morphinan", "mu_agonist"], ["CHEBI:17303", "ATC:N02AA01"]),
    ("codeine", "Codeine", "COc1ccc2c3c1O[C@H]1[C@@H](O)C=C[C@H]4[C@@H](C2)N(C)CC[C@]314", "Analgesic & NSAID", "clinical-medical", "terracotta", ["opioid", "morphinan", "antitussive"], ["CHEBI:16714", "ATC:R05DA04"]),
    ("fentanyl", "Fentanyl", "CCC(=O)N(c1ccccc1)C1CCN(CCc2ccccc2)CC1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["opioid", "anilidopiperidine", "mu_agonist"], ["CHEBI:119915", "ATC:N01AH01"]),
    ("methadone", "Methadone", "CCC(=O)C(CC(C)N(C)C)(c1ccccc1)c1ccccc1", "Analgesic & NSAID", "clinical-medical", "terracotta", ["opioid", "diphenylheptylamine"], ["CHEBI:6807", "ATC:N07BC02"]),
    ("colchicine", "Colchicine", "COc1cc2c(c(OC)c1OC)-c1ccc(OC)c(=O)cc1[C@@H](NC(C)=O)CC2", "Analgesic & NSAID", "clinical-medical", "terracotta", ["antigout", "tubulin_inhibitor", "tropolone"], ["CHEBI:27882", "ATC:M04AC01"]),

    # --- Cardiovascular Pharmacology ---
    ("atenolol", "Atenolol", "CC(C)NCC(O)COc1ccc(CC(N)=O)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "beta1_selective", "antihypertensive"], ["CHEBI:2900", "ATC:C07AB03"]),
    ("propranolol", "Propranolol", "CC(C)NCC(O)COc1cccc2ccccc12", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "nonselective", "antiarrhythmic"], ["CHEBI:8499", "ATC:C07AA05"]),
    ("metoprolol", "Metoprolol", "COCCc1ccc(OCC(O)CNC(C)C)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "beta1_selective"], ["CHEBI:6904", "ATC:C07AB02"]),
    ("bisoprolol", "Bisoprolol", "CC(C)NCC(O)COc1ccc(COCCOC(C)C)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "beta1_selective"], ["CHEBI:3129", "ATC:C07AB07"]),
    ("carvedilol", "Carvedilol", "COc1ccccc1OCCNCC(O)COc1cccc2[nH]c3ccccc3c12", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "alpha1_blocker", "carbazole"], ["CHEBI:3441", "ATC:C07AG02"]),
    ("labetalol", "Labetalol", "CC(CCc1ccccc1)NCC(O)c1ccc(O)c(C(N)=O)c1", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "alpha1_blocker"], ["CHEBI:6346", "ATC:C07AG01"]),
    ("timolol", "Timolol", "CC(C)(C)NCC(O)COc1nsnc1N1CCOCC1", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "thiadiazole", "glaucoma"], ["CHEBI:9598", "ATC:C07AA06"]),
    ("sotalol", "Sotalol", "CC(C)NCC(O)c1ccc(NS(C)(=O)=O)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "class_iii_antiarrhythmic"], ["CHEBI:9209", "ATC:C07AA07"]),
    ("esmolol", "Esmolol", "COC(=O)CCc1ccc(OCC(O)CNC(C)C)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["beta_blocker", "ultrashort_acting"], ["CHEBI:4871", "ATC:C07AB09"]),
    ("amlodipine", "Amlodipine", "CCOC(=O)C1=C(COCCN)NC(C)=C(C(=O)OC)C1c1ccccc1Cl", "Cardiovascular", "clinical-medical", "slate_blue", ["ccb", "dihydropyridine", "antihypertensive"], ["CHEBI:2668", "ATC:C08CA01"]),
    ("nifedipine", "Nifedipine", "COC(=O)C1=C(C)NC(C)=C(C(=O)OC)C1c1ccccc1[N+](=O)[O-]", "Cardiovascular", "clinical-medical", "slate_blue", ["ccb", "dihydropyridine", "vasodilator"], ["CHEBI:7565", "ATC:C08CA05"]),
    ("felodipine", "Felodipine", "CCOC(=O)C1=C(C)NC(C)=C(C(=O)OC)C1c1cccc(Cl)c1Cl", "Cardiovascular", "clinical-medical", "slate_blue", ["ccb", "dihydropyridine"], ["CHEBI:4996", "ATC:C08CA02"]),
    ("nimodipine", "Nimodipine", "COCCOC(=O)C1=C(C)NC(C)=C(C(=O)OC(C)C)C1c1cccc([N+](=O)[O-])c1", "Cardiovascular", "clinical-medical", "slate_blue", ["ccb", "dihydropyridine", "cerebrovascular"], ["CHEBI:7579", "ATC:C08CA06"]),
    ("verapamil", "Verapamil", "COc1ccc(CCN(C)CCCC(C#N)(c2ccc(OC)c(OC)c2)C(C)C)cc1OC", "Cardiovascular", "clinical-medical", "slate_blue", ["ccb", "phenylalkylamine", "antiarrhythmic"], ["CHEBI:9948", "ATC:C08DA01"]),
    ("diltiazem", "Diltiazem", "COc1ccc(C2Sc3ccccc3N(CCN(C)C)C(=O)C2OC(C)=O)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["ccb", "benzothiazepine"], ["CHEBI:101278", "ATC:C08DB01"]),
    ("losartan", "Losartan", "CCCCc1nc(Cl)c(CO)n1Cc1ccc(-c2ccccc2-c2nn[nH]n2)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["arb", "at1_antagonist", "tetrazole"], ["CHEBI:6541", "ATC:C09CA01"]),
    ("valsartan", "Valsartan", "CCCCC(=O)N(Cc1ccc(-c2ccccc2-c2nn[nH]n2)cc1)C(C(=O)O)C(C)C", "Cardiovascular", "clinical-medical", "slate_blue", ["arb", "at1_antagonist", "tetrazole"], ["CHEBI:9927", "ATC:C09CA03"]),
    ("irbesartan", "Irbesartan", "CCCCC1=NC2(CCCC2)C(=O)N1Cc1ccc(-c2ccccc2-c2nn[nH]n2)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["arb", "at1_antagonist", "spiro_imidazolinone"], ["CHEBI:5963", "ATC:C09CA04"]),
    ("captopril", "Captopril", "CC(CS)C(=O)N1CCCC1C(=O)O", "Cardiovascular", "clinical-medical", "slate_blue", ["ace_inhibitor", "thiol", "proline"], ["CHEBI:3385", "ATC:C09AA01"]),
    ("lisinopril", "Lisinopril", "NCCCC[C@H](N[C@@H](CCc1ccccc1)C(=O)O)C(=O)N1CCC[C@H]1C(=O)O", "Cardiovascular", "clinical-medical", "slate_blue", ["ace_inhibitor", "peptidomimetic"], ["CHEBI:6498", "ATC:C09AA03"]),
    ("enalapril", "Enalapril", "CCOC(=O)[C@H](CCc1ccccc1)N[C@@H](C)C(=O)N1CCC[C@H]1C(=O)O", "Cardiovascular", "clinical-medical", "slate_blue", ["ace_inhibitor", "prodrug"], ["CHEBI:4784", "ATC:C09AA02"]),
    ("ramipril", "Ramipril", "CCOC(=O)[C@H](CCc1ccccc1)N[C@@H](C)C(=O)N1[C@H](C(=O)O)C[C@@H]2CCC[C@@H]21", "Cardiovascular", "clinical-medical", "slate_blue", ["ace_inhibitor", "bicyclic_proline"], ["CHEBI:8772", "ATC:C09AA05"]),
    ("furosemide", "Furosemide", "NS(=O)(=O)c1cc(C(=O)O)c(NCc2ccco2)cc1Cl", "Cardiovascular", "clinical-medical", "slate_blue", ["loop_diuretic", "sulfonamide", "nkcc2_inhibitor"], ["CHEBI:47426", "ATC:C03CA01"]),
    ("bumetanide", "Bumetanide", "CCCCNc1cc(C(=O)O)cc(S(N)(=O)=O)c1Oc1ccccc1", "Cardiovascular", "clinical-medical", "slate_blue", ["loop_diuretic", "sulfonamide"], ["CHEBI:3225", "ATC:C03CA02"]),
    ("torsemide", "Torsemide", "Cc1cccc(Nc2ccncc2S(=O)(=O)NC(=O)NC(C)C)c1", "Cardiovascular", "clinical-medical", "slate_blue", ["loop_diuretic", "sulfonylurea"], ["CHEBI:9635", "ATC:C03CA04"]),
    ("hydrochlorothiazide", "Hydrochlorothiazide", "NS(=O)(=O)c1cc2c(cc1Cl)NCNS2(=O)=O", "Cardiovascular", "clinical-medical", "slate_blue", ["thiazide_diuretic", "ncc_inhibitor", "sulfonamide"], ["CHEBI:5778", "ATC:C03AA03"]),
    ("chlorthalidone", "Chlorthalidone", "NS(=O)(=O)c1cc(C2(O)NC(=O)c3ccccc32)ccc1Cl", "Cardiovascular", "clinical-medical", "slate_blue", ["thiazide_like_diuretic", "isoindolinone"], ["CHEBI:3648", "ATC:C03BA04"]),
    ("indapamide", "Indapamide", "CC1Cc2ccccc2N1NC(=O)c1ccc(Cl)c(S(N)(=O)=O)c1", "Cardiovascular", "clinical-medical", "slate_blue", ["thiazide_like_diuretic", "indoline"], ["CHEBI:5897", "ATC:C03BA11"]),
    ("spironolactone", "Spironolactone", "CC(=O)S[C@@H]1CC2=CC(=O)CC[C@]2(C)[C@H]2CC[C@@]3(C)[C@@H](CC[C@]34CCC(=O)O4)[C@@H]12", "Cardiovascular", "clinical-medical", "slate_blue", ["mra", "potassium_sparing_diuretic", "steroid_lactone"], ["CHEBI:9241", "ATC:C03DA01"]),
    ("amiloride", "Amiloride", "NC(=N)NC(=O)c1nc(Cl)c(N)nc1N", "Cardiovascular", "clinical-medical", "slate_blue", ["potassium_sparing_diuretic", "enac_blocker", "pyrazine"], ["CHEBI:2647", "ATC:C03DB01"]),
    ("triamterene", "Triamterene", "Nc1nc(N)c2nc(-c3ccccc3)c(N)nc2n1", "Cardiovascular", "clinical-medical", "slate_blue", ["potassium_sparing_diuretic", "pteridine"], ["CHEBI:9677", "ATC:C03DB02"]),
    ("warfarin", "Warfarin", "CC(=O)CC(c1ccccc1)c1c(O)c2ccccc2oc1=O", "Cardiovascular", "clinical-medical", "slate_blue", ["anticoagulant", "vkor_inhibitor", "coumarin"], ["CHEBI:10033", "ATC:B01AA03"]),
    ("apixaban", "Apixaban", "COc1ccc(-n2nc(C(N)=O)c3c2C(=O)N(c2ccc(N4CCCCC4=O)cc2)CC3)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["doac", "factor_xa_inhibitor", "pyrazole"], ["CHEBI:77746", "ATC:B01AF02"]),
    ("rivaroxaban", "Rivaroxaban", "O=C(NC[C@H]1CN(c2ccc(N3CCOCC3=O)cc2)C(=O)O1)c1ccc(Cl)s1", "Cardiovascular", "clinical-medical", "slate_blue", ["doac", "factor_xa_inhibitor", "oxazolidinone"], ["CHEBI:68579", "ATC:B01AF01"]),
    ("clopidogrel", "Clopidogrel", "COC(=O)[C@H](c1ccccc1Cl)N1CCc2sccc2C1", "Cardiovascular", "clinical-medical", "slate_blue", ["antiplatelet", "p2y12_inhibitor", "thienopyridine"], ["CHEBI:37941", "ATC:B01AC04"]),
    ("prasugrel", "Prasugrel", "CC(=O)Oc1cc2c(s1)CCN(C(C(=O)C1CC1)c1ccccc1F)C2", "Cardiovascular", "clinical-medical", "slate_blue", ["antiplatelet", "p2y12_inhibitor", "thienopyridine"], ["CHEBI:63618", "ATC:B01AC22"]),
    ("atorvastatin", "Atorvastatin", "CC(C)c1c(C(=O)Nc2ccccc2)c(-c2ccccc2)c(-c2ccc(F)cc2)n1CC[C@@H](O)C[C@@H](O)CC(=O)O", "Cardiovascular", "clinical-medical", "slate_blue", ["statin", "hmg_coa_reductase_inhibitor", "pyrrole"], ["CHEBI:39548", "ATC:C10AA05"]),
    ("simvastatin", "Simvastatin", "CCC(C)(C)C(=O)O[C@H]1C[C@@H](C)C=C2C=C[C@H](C)[C@H](CC[C@@H]3C[C@@H](O)CC(=O)O3)[C@H]21", "Cardiovascular", "clinical-medical", "slate_blue", ["statin", "hmg_coa_reductase_inhibitor", "lactone"], ["CHEBI:9150", "ATC:C10AA01"]),
    ("pravastatin", "Pravastatin", "CC[C@H](C)C(=O)O[C@H]1C[C@H](O)C=C2C=C[C@H](C)[C@H](CC[C@@H](O)C[C@@H](O)CC(=O)O)[C@H]21", "Cardiovascular", "clinical-medical", "slate_blue", ["statin", "hmg_coa_reductase_inhibitor"], ["CHEBI:63619", "ATC:C10AA03"]),
    ("rosuvastatin", "Rosuvastatin", "CC(C)c1nc(N(C)S(C)(=O)=O)nc(-c2ccc(F)cc2)c1/C=C/[C@@H](O)C[C@@H](O)CC(=O)O", "Cardiovascular", "clinical-medical", "slate_blue", ["statin", "hmg_coa_reductase_inhibitor", "pyrimidine"], ["CHEBI:38545", "ATC:C10AA07"]),
    ("fenofibrate", "Fenofibrate", "CC(C)OC(=O)C(C)(C)Oc1ccc(C(=O)c2ccc(Cl)cc2)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["fibrate", "ppar_alpha_agonist", "lipid_lowering"], ["CHEBI:5001", "ATC:C10AB05"]),
    ("gemfibrozil", "Gemfibrozil", "Cc1ccc(OCCCC(C)(C)C(=O)O)c(C)c1", "Cardiovascular", "clinical-medical", "slate_blue", ["fibrate", "ppar_alpha_agonist"], ["CHEBI:5307", "ATC:C10AB04"]),
    ("ezetimibe", "Ezetimibe", "O=C1[C@@H](CC[C@H](O)c2ccc(F)cc2)[C@H](c2ccc(O)cc2)N1c1ccc(F)cc1", "Cardiovascular", "clinical-medical", "slate_blue", ["cholesterol_absorption_inhibitor", "azetidinone", "npc1l1"], ["CHEBI:4947", "ATC:C10AX09"]),
    ("hydralazine", "Hydralazine", "NNc1nncc2ccccc12", "Cardiovascular", "clinical-medical", "slate_blue", ["vasodilator", "phthalazine", "antihypertensive"], ["CHEBI:5773", "ATC:C02DB02"]),
    ("minoxidil", "Minoxidil", "Nc1cc(N2CCCCC2)nc(N)[n+]1[O-]", "Cardiovascular", "clinical-medical", "slate_blue", ["vasodilator", "katp_opener", "pyrimidine_n_oxide"], ["CHEBI:6938", "ATC:C02DC01"]),
    ("clonidine", "Clonidine", "Clc1cccc(Cl)c1NC1=NCCN1", "Cardiovascular", "clinical-medical", "slate_blue", ["alpha2_agonist", "imidazoline", "antihypertensive"], ["CHEBI:3757", "ATC:C02AC01"]),
    ("prazosin", "Prazosin", "COc1cc2nc(N3CCN(C(=O)c4ccco4)CC3)nc(N)c2cc1OC", "Cardiovascular", "clinical-medical", "slate_blue", ["alpha1_blocker", "quinazoline"], ["CHEBI:8364", "ATC:C02CA01"]),
    ("amiodarone", "Amiodarone", "CCCCc1oc2ccccc2c1C(=O)c1cc(I)c(OCCN(CC)CC)c(I)c1", "Cardiovascular", "clinical-medical", "slate_blue", ["class_iii_antiarrhythmic", "benzofuran"], ["CHEBI:2663", "ATC:C01BD01"]),
    ("flecainide", "Flecainide", "O=C(NCC1CCCCN1)c1cc(OCC(F)(F)F)ccc1OCC(F)(F)F", "Cardiovascular", "clinical-medical", "slate_blue", ["class_ic_antiarrhythmic", "benzamide"], ["CHEBI:5088", "ATC:C01BC04"]),
    ("nitroglycerin", "Nitroglycerin", "O=[N+]([O-])OCC(CO[N+](=O)[O-])O[N+](=O)[O-]", "Cardiovascular", "clinical-medical", "slate_blue", ["nitrate", "vasodilator", "no_donor"], ["CHEBI:28787", "ATC:C01DA02"]),
    ("sildenafil", "Sildenafil", "CCCc1nn(C)c2c(=O)[nH]c(-c3cc(S(=O)(=O)N4CCN(C)CC4)ccc3OCC)nc12", "Cardiovascular", "clinical-medical", "slate_blue", ["pde5_inhibitor", "pyrazolopyrimidinone"], ["CHEBI:9139", "ATC:G04BE03"]),
    ("tadalafil", "Tadalafil", "CN1CC(=O)N2[C@H](Cc3c([nH]c4ccccc34)[C@H]2c2ccc3c(c2)OCO3)C1=O", "Cardiovascular", "clinical-medical", "slate_blue", ["pde5_inhibitor", "beta_carboline"], ["CHEBI:63628", "ATC:G04BE08"]),

    # --- CNS, Neuropharmacology & Anesthetics ---
    ("diazepam", "Diazepam", "CN1C(=O)CN=C(c2ccccc2)c2cc(Cl)ccc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["benzodiazepine", "gaba_a_pam", "anxiolytic"], ["CHEBI:49575", "ATC:N05BA01"]),
    ("alprazolam", "Alprazolam", "Cc1nnc2n1-c1ccc(Cl)cc1C(c1ccccc1)=NC2", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["triazolobenzodiazepine", "gaba_a_pam"], ["CHEBI:2611", "ATC:N05BA12"]),
    ("lorazepam", "Lorazepam", "O=C1Nc2ccc(Cl)cc2C(c2ccccc2Cl)=NC1O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["benzodiazepine", "gaba_a_pam"], ["CHEBI:6536", "ATC:N05BA06"]),
    ("clonazepam", "Clonazepam", "O=C1CN=C(c2ccccc2Cl)c2cc([N+](=O)[O-])ccc2N1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["benzodiazepine", "anticonvulsant"], ["CHEBI:3756", "ATC:N03AE01"]),
    ("midazolam", "Midazolam", "Cc1ncc2n1-c1ccc(Cl)cc1C(c1ccccc1F)=NC2", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["imidazobenzodiazepine", "sedative"], ["CHEBI:6931", "ATC:N05CD08"]),
    ("zolpidem", "Zolpidem", "Cc1ccc(-c2nc3ccc(C)cn3c2CC(=O)N(C)C)cc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["imidazopyridine", "hypnotic", "gaba_a_pam"], ["CHEBI:10125", "ATC:N05CF02"]),
    ("fluoxetine", "Fluoxetine", "CNCCC(Oc1ccc(C(F)(F)F)cc1)c1ccccc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["ssri", "antidepressant", "sert_inhibitor"], ["CHEBI:5118", "ATC:N06AB03"]),
    ("sertraline", "Sertraline", "CN[C@H]1CC[C@@H](c2ccc(Cl)c(Cl)c2)c2ccccc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["ssri", "antidepressant", "tetralin"], ["CHEBI:9123", "ATC:N06AB06"]),
    ("citalopram", "Citalopram", "CN(C)CCCC1(c2ccc(F)cc2)OCc2cc(C#N)ccc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["ssri", "antidepressant", "phthalan"], ["CHEBI:3723", "ATC:N06AB04"]),
    ("paroxetine", "Paroxetine", "Fc1ccc([C@@H]2CCN[C@H]2COc2ccc3c(c2)OCO3)cc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["ssri", "antidepressant", "piperidine"], ["CHEBI:7936", "ATC:N06AB05"]),
    ("venlafaxine", "Venlafaxine", "COc1ccc(C(CN(C)C)C2(O)CCCCC2)cc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["snri", "antidepressant"], ["CHEBI:9943", "ATC:N06AX16"]),
    ("duloxetine", "Duloxetine", "CNCC[C@H](Oc1cccc2ccccc12)c1cccs1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["snri", "antidepressant", "thiophene"], ["CHEBI:36796", "ATC:N06AX21"]),
    ("bupropion", "Bupropion", "CC(NC(C)(C)C)C(=O)c1cccc(Cl)c1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["ndri", "aminoketone", "antidepressant"], ["CHEBI:3219", "ATC:N06AX12"]),
    ("mirtazapine", "Mirtazapine", "CN1CCN2c3ncccc3Cc3ccccc3C2C1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["tetracyclic_antidepressant", "alpha2_antagonist"], ["CHEBI:6949", "ATC:N06AX11"]),
    ("trazodone", "Trazodone", "O=c1n(CCCN2CCN(c3cccc(Cl)c3)CC2)nc2ccccn12", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["sari", "phenylpiperazine", "triazolopyridinone"], ["CHEBI:9667", "ATC:N06AX05"]),
    ("amitriptyline", "Amitriptyline", "CN(C)CCC=C1c2ccccc2CCc2ccccc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["tca", "tricyclic_antidepressant", "dibenzocycloheptene"], ["CHEBI:2666", "ATC:N06AA09"]),
    ("imipramine", "Imipramine", "CN(C)CCCN1c2ccccc2CCc2ccccc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["tca", "dibenzazepine", "antidepressant"], ["CHEBI:47499", "ATC:N06AA02"]),
    ("haloperidol", "Haloperidol", "O=C(CCCN1CCC(O)(c2ccc(Cl)cc2)CC1)c1ccc(F)cc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["antipsychotic", "butyrophenone", "d2_antagonist"], ["CHEBI:5613", "ATC:N05AD01"]),
    ("chlorpromazine", "Chlorpromazine", "CN(C)CCCN1c2ccccc2Sc2ccc(Cl)cc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["antipsychotic", "phenothiazine", "d2_antagonist"], ["CHEBI:3647", "ATC:N05AA01"]),
    ("clozapine", "Clozapine", "CN1CCN(C2=Nc3cc(Cl)ccc3Nc3ccccc32)CC1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["atypical_antipsychotic", "dibenzodiazepine"], ["CHEBI:3766", "ATC:N05AH02"]),
    ("olanzapine", "Olanzapine", "Cc1cc2c(s1)Nc1ccccc1N=C2N1CCN(C)CC1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["atypical_antipsychotic", "thienobenzodiazepine"], ["CHEBI:7735", "ATC:N05AH03"]),
    ("quetiapine", "Quetiapine", "OCCOCCN1CCN(C2=Nc3ccccc3Sc3ccccc32)CC1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["atypical_antipsychotic", "dibenzothiazepine"], ["CHEBI:8707", "ATC:N05AH04"]),
    ("risperidone", "Risperidone", "Cc1nc2n(c(=O)c1CCN1CCC(c3noc4cc(F)ccc34)CC1)CCCC2", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["atypical_antipsychotic", "benzisoxazole"], ["CHEBI:8863", "ATC:N05AX08"]),
    ("aripiprazole", "Aripiprazole", "O=C1CCc2ccc(OCCCCN3CCN(c4cccc(Cl)c4Cl)CC3)cc2N1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["atypical_antipsychotic", "d2_partial_agonist", "quinolinone"], ["CHEBI:31236", "ATC:N05AX12"]),
    ("levodopa", "Levodopa", "N[C@@H](Cc1ccc(O)c(O)c1)C(=O)O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["antiparkinsonian", "dopamine_precursor", "catechol"], ["CHEBI:15765", "ATC:N04BA01"]),
    ("carbidopa", "Carbidopa", "CC(Cc1ccc(O)c(O)c1)(NN)C(=O)O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["ddc_inhibitor", "antiparkinsonian", "hydrazine"], ["CHEBI:3398", "ATC:N04BA02"]),
    ("pramipexole", "Pramipexole", "CCCN[C@H]1CCc2nc(N)sc2C1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["dopamine_agonist", "aminobenzothiazole"], ["CHEBI:8358", "ATC:N04BC05"]),
    ("ropinirole", "Ropinirole", "CCCN(CCC)CCc1cccc2c1CC(=O)N2", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["dopamine_agonist", "indolinone"], ["CHEBI:8889", "ATC:N04BC04"]),
    ("selegiline", "Selegiline", "C#CCN(C)[C@@H](C)Cc1ccccc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["mao_b_inhibitor", "propargylamine"], ["CHEBI:9088", "ATC:N04BD01"]),
    ("rasagiline", "Rasagiline", "C#CCN[C@@H]1CCc2ccccc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["mao_b_inhibitor", "aminoindan"], ["CHEBI:51018", "ATC:N04BD02"]),
    ("entacapone", "Entacapone", "CCN(CC)C(=O)/C(C#N)=C/c1cc(O)c(O)c([N+](=O)[O-])c1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["comt_inhibitor", "nitrocatechol"], ["CHEBI:4799", "ATC:N04BX02"]),
    ("phenytoin", "Phenytoin", "O=C1NC(=O)C(c2ccccc2)(c2ccccc2)N1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["anticonvulsant", "hydantoin", "nav_blocker"], ["CHEBI:8142", "ATC:N03AB02"]),
    ("carbamazepine", "Carbamazepine", "NC(=O)N1c2ccccc2C=Cc2ccccc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["anticonvulsant", "dibenzazepine", "nav_blocker"], ["CHEBI:3387", "ATC:N03AF01"]),
    ("oxcarbazepine", "Oxcarbazepine", "NC(=O)N1c2ccccc2CC(=O)c2ccccc21", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["anticonvulsant", "dibenzazepine"], ["CHEBI:7823", "ATC:N03AF02"]),
    ("valproic_acid", "Valproic Acid", "CCCC(CCC)C(=O)O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["anticonvulsant", "mood_stabilizer", "hdac_inhibitor"], ["CHEBI:39867", "ATC:N03AG01"]),
    ("lamotrigine", "Lamotrigine", "Nc1nnc(-c2cccc(Cl)c2Cl)c(N)n1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["anticonvulsant", "triazine", "nav_blocker"], ["CHEBI:6367", "ATC:N03AX09"]),
    ("levetiracetam", "Levetiracetam", "CC[C@@H](C(N)=O)N1CCCC1=O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["anticonvulsant", "sv2a_ligand", "pyrrolidone"], ["CHEBI:6437", "ATC:N03AX14"]),
    ("zonisamide", "Zonisamide", "NS(=O)(=O)Cc1noc2ccccc12", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["anticonvulsant", "benzisoxazole", "sulfonamide"], ["CHEBI:10127", "ATC:N03AX15"]),
    ("ethosuximide", "Ethosuximide", "CCC1(C)CC(=O)NC1=O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["anticonvulsant", "succinimide", "t_type_ca_blocker"], ["CHEBI:4888", "ATC:N03AD01"]),
    ("gabapentin", "Gabapentin", "NCC1(CC(=O)O)CCCCC1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["gabapentinoid", "alpha2delta_ligand"], ["CHEBI:42797", "ATC:N03AX12"]),
    ("pregabalin", "Pregabalin", "CC(C)C[C@H](CN)CC(=O)O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["gabapentinoid", "alpha2delta_ligand"], ["CHEBI:64357", "ATC:N03AX16"]),
    ("phenobarbital", "Phenobarbital", "CCC1(c2ccccc2)C(=O)NC(=O)NC1=O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["barbiturate", "anticonvulsant", "gaba_a_pam"], ["CHEBI:8069", "ATC:N03AA02"]),
    ("caffeine", "Caffeine", "Cn1c(=O)c2c(ncn2C)n(C)c1=O", "CNS & Neuropharmacology", "proteins-molecules", "dusty_plum", ["xanthine", "adenosine_antagonist", "stimulant"], ["CHEBI:27732", "ATC:N06BC01"]),
    ("theophylline", "Theophylline", "Cn1c(=O)c2[nH]cnc2n(C)c1=O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["xanthine", "bronchodilator", "pde_inhibitor"], ["CHEBI:28177", "ATC:R03DA04"]),
    ("modafinil", "Modafinil", "NC(=O)CS(=O)C(c1ccccc1)c1ccccc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["eugeroic", "sulfinylacetamide", "dat_inhibitor"], ["CHEBI:6965", "ATC:N06BA07"]),
    ("methylphenidate", "Methylphenidate", "COC(=O)C(c1ccccc1)C1CCCCN1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["stimulant", "dat_net_inhibitor", "piperidine"], ["CHEBI:6887", "ATC:N06BA04"]),
    ("donepezil", "Donepezil", "COc1cc2c(cc1OC)C(=O)C(CC1CCN(Cc3ccccc3)CC1)C2", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["ache_inhibitor", "indanone", "alzheimer"], ["CHEBI:53289", "ATC:N06DA02"]),
    ("memantine", "Memantine", "CC12CC3CC(C)(C1)CC(N)(C3)C2", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["nmda_antagonist", "adamantane", "alzheimer"], ["CHEBI:64312", "ATC:N06DX01"]),
    ("ketamine", "Ketamine", "CNC1(c2ccccc2Cl)CCCCC1=O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["nmda_antagonist", "anesthetic", "arylcyclohexylamine"], ["CHEBI:6121", "ATC:N01AX03"]),
    ("lidocaine", "Lidocaine", "CCN(CC)CC(=O)Nc1c(C)cccc1C", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["local_anesthetic", "class_ib_antiarrhythmic", "aminoamide"], ["CHEBI:6456", "ATC:N01BB02"]),
    ("bupivacaine", "Bupivacaine", "CCCCN1CCCCC1C(=O)Nc1c(C)cccc1C", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["local_anesthetic", "aminoamide", "pipecoloxylidide"], ["CHEBI:3215", "ATC:N01BB01"]),
    ("procaine", "Procaine", "CCN(CC)CCOC(=O)c1ccc(N)cc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["local_anesthetic", "aminoester"], ["CHEBI:8430", "ATC:N01BA02"]),
    ("benzocaine", "Benzocaine", "CCOC(=O)c1ccc(N)cc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["local_anesthetic", "aminoester"], ["CHEBI:3015", "ATC:N01BA05"]),
    ("propofol", "Propofol", "CC(C)c1cccc(C(C)C)c1O", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["general_anesthetic", "gaba_a_agonist", "alkylphenol"], ["CHEBI:44915", "ATC:N01AX10"]),
    ("sumatriptan", "Sumatriptan", "CNS(=O)(=O)Cc1ccc2[nH]cc(CCN(C)C)c2c1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["triptan", "5ht1b1d_agonist", "antimigraine"], ["CHEBI:9348", "ATC:N02CC01"]),
    ("melatonin", "Melatonin", "COc1ccc2[nH]cc(CCNC(C)=O)c2c1", "CNS & Neuropharmacology", "proteins-molecules", "dusty_plum", ["tryptamine", "mt1_mt2_agonist", "circadian"], ["CHEBI:16796", "ATC:N05CH01"]),
    ("diphenhydramine", "Diphenhydramine", "CN(C)CCOC(c1ccccc1)c1ccccc1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["antihistamine", "h1_antagonist", "ethanolamine"], ["CHEBI:4636", "ATC:R06AA02"]),
    ("cetirizine", "Cetirizine", "O=C(O)COCCN1CCN(C(c2ccccc2)c2ccc(Cl)cc2)CC1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["antihistamine", "h1_antagonist", "piperazine"], ["CHEBI:3561", "ATC:R06AE07"]),
    ("loratadine", "Loratadine", "CCOC(=O)N1CCC(=C2c3ccc(Cl)cc3CCc3cccnc32)CC1", "CNS & Neuropharmacology", "clinical-medical", "dusty_plum", ["antihistamine", "h1_antagonist", "tricyclic"], ["CHEBI:6535", "ATC:R06AX13"]),

    # --- Metabolic, Endocrine, GI & Respiratory ---
    ("metformin", "Metformin", "CN(C)C(=N)NC(=N)N", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "biguanide", "ampk_activator"], ["CHEBI:6801", "ATC:A10BA02"]),
    ("pioglitazone", "Pioglitazone", "CCc1ccc(CCOc2ccc(CC3SC(=O)NC3=O)cc2)nc1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "thiazolidinedione", "ppar_gamma_agonist"], ["CHEBI:8228", "ATC:A10BG03"]),
    ("rosiglitazone", "Rosiglitazone", "CN(CCOc1ccc(CC2SC(=O)NC2=O)cc1)c1ccccn1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "thiazolidinedione", "ppar_gamma_agonist"], ["CHEBI:50122", "ATC:A10BG02"]),
    ("glipizide", "Glipizide", "Cc1cnc(C(=O)NCCc2ccc(S(=O)(=O)NC(=O)NC3CCCCC3)cc2)cn1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "sulfonylurea", "katp_blocker"], ["CHEBI:5384", "ATC:A10BB07"]),
    ("tolbutamide", "Tolbutamide", "CCCCNC(=O)NS(=O)(=O)c1ccc(C)cc1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "sulfonylurea"], ["CHEBI:9622", "ATC:A10BB03"]),
    ("sitagliptin", "Sitagliptin", "N[C@@H](CC(=O)N1CCn2c(nnc2C(F)(F)F)C1)Cc1cc(F)c(F)cc1F", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "dpp4_inhibitor", "triazolopyrazine"], ["CHEBI:43242", "ATC:A10BH01"]),
    ("vildagliptin", "Vildagliptin", "N#C[C@@H]1CCCN1C(=O)CNC12CC3CC(C1)CC(O)(C3)C2", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "dpp4_inhibitor", "cyanopyrrolidine"], ["CHEBI:58950", "ATC:A10BH02"]),
    ("empagliflozin", "Empagliflozin", "OC[C@H]1O[C@@H](c2ccc(Cl)c(Cc3ccc(O[C@H]4CCOC4)cc3)c2)[C@H](O)[C@@H](O)[C@@H]1O", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "sglt2_inhibitor", "c_glucoside"], ["CHEBI:82720", "ATC:A10BK03"]),
    ("dapagliflozin", "Dapagliflozin", "CCOc1ccc(Cc2cc([C@@H]3O[C@H](CO)[C@@H](O)[C@H](O)[C@H]3O)ccc2Cl)cc1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antidiabetic", "sglt2_inhibitor", "c_glucoside"], ["CHEBI:72716", "ATC:A10BK01"]),
    ("allopurinol", "Allopurinol", "O=c1[nH]cnc2[nH]ncc12", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antigout", "xanthine_oxidase_inhibitor", "pyrazolopyrimidine"], ["CHEBI:40279", "ATC:M04AA01"]),
    ("febuxostat", "Febuxostat", "Cc1nc(-c2ccc(OCC(C)C)c(C#N)c2)sc1C(=O)O", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antigout", "xanthine_oxidase_inhibitor", "thiazole"], ["CHEBI:60774", "ATC:M04AA03"]),
    ("probenecid", "Probenecid", "CCCN(CCC)S(=O)(=O)c1ccc(C(=O)O)cc1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["uricosuric", "oat_inhibitor", "sulfonamide"], ["CHEBI:8425", "ATC:M04AB01"]),
    ("levothyroxine", "Levothyroxine", "N[C@@H](Cc1cc(I)c(Oc2cc(I)c(O)c(I)c2)c(I)c1)C(=O)O", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["thyroid_hormone", "iodothyronine"], ["CHEBI:18332", "ATC:H03AA01"]),
    ("methimazole", "Methimazole", "Cn1cc[nH]c1=S", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antithyroid", "tpo_inhibitor", "thioimidazole"], ["CHEBI:50673", "ATC:H03BB02"]),
    ("propylthiouracil", "Propylthiouracil", "CCCc1cc(=O)[nH]c(=S)[nH]1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antithyroid", "thiouracil"], ["CHEBI:8517", "ATC:H03BA02"]),
    ("omeprazole", "Omeprazole", "COc1ccc2[nH]c(S(=O)Cc3ncc(C)c(OC)c3C)nc2c1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["ppi", "benzimidazole", "h_k_atpase_inhibitor"], ["CHEBI:7772", "ATC:A02BC01"]),
    ("lansoprazole", "Lansoprazole", "Cc1c(OCC(F)(F)F)ccnc1CS(=O)c1nc2ccccc2[nH]1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["ppi", "benzimidazole"], ["CHEBI:6370", "ATC:A02BC03"]),
    ("pantoprazole", "Pantoprazole", "COc1ccnc(CS(=O)c2nc3cc(OC(F)F)ccc3[nH]2)c1OC", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["ppi", "benzimidazole"], ["CHEBI:44785", "ATC:A02BC02"]),
    ("famotidine", "Famotidine", "NC(=N)Nc1nc(CSCCC(=N)NS(N)(=O)=O)cs1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["h2_blocker", "thiazole", "gastroprotective"], ["CHEBI:4975", "ATC:A02BA03"]),
    ("cimetidine", "Cimetidine", "CN/C(=N\\C#N)NCCSCc1nc[nH]c1C", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["h2_blocker", "cyanoguanidine", "imidazole"], ["CHEBI:3699", "ATC:A02BA01"]),
    ("ondansetron", "Ondansetron", "Cc1nccn1CC1CCc2c(c3ccccc3n2C)C1=O", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["antiemetic", "5ht3_antagonist", "carbazolone"], ["CHEBI:7773", "ATC:A04AA01"]),
    ("metoclopramide", "Metoclopramide", "CCN(CC)CCNC(=O)c1cc(Cl)c(N)cc1OC", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["prokinetic", "antiemetic", "benzamide"], ["CHEBI:6898", "ATC:A03FA01"]),
    ("albuterol", "Albuterol (Salbutamol)", "CC(C)(C)NCC(O)c1ccc(O)c(CO)c1", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["bronchodilator", "beta2_agonist", "saligenin"], ["CHEBI:2549", "ATC:R03AC02"]),
    ("hydrocortisone", "Hydrocortisone", "C[C@]12CCC(=O)C=C1CC[C@@H]1[C@@H]2[C@@H](O)C[C@]2(C)[C@H]1CC[C@]2(O)C(=O)CO", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["corticosteroid", "glucocorticoid", "steroid"], ["CHEBI:17650", "ATC:H02AB09"]),
    ("prednisolone", "Prednisolone", "C[C@]12C=CC(=O)C=C1CC[C@@H]1[C@@H]2[C@@H](O)C[C@]2(C)[C@H]1CC[C@]2(O)C(=O)CO", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["corticosteroid", "glucocorticoid"], ["CHEBI:8378", "ATC:H02AB06"]),
    ("dexamethasone", "Dexamethasone", "C[C@@H]1C[C@H]2[C@@H]3CCC4=CC(=O)C=C[C@]4(C)[C@@]3(F)[C@@H](O)C[C@]2(C)[C@@]1(O)C(=O)CO", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["corticosteroid", "glucocorticoid", "fluorosteroid"], ["CHEBI:41879", "ATC:H02AB02"]),
    ("finasteride", "Finasteride", "CC(C)(C)NC(=O)[C@H]1CC[C@H]2[C@@H]3CC[C@H]4NC(=O)C=C[C@]4(C)[C@H]3CC[C@]12C", "Metabolic & Endocrine", "clinical-medical", "muted_ochre", ["5_alpha_reductase_inhibitor", "azasteroid"], ["CHEBI:5062", "ATC:G04CB01"]),

    # --- Antimicrobials, Antivirals & Antiparasitics ---
    ("benzylpenicillin", "Benzylpenicillin (Penicillin G)", "CC1(C)S[C@@H]2[C@H](NC(=O)Cc3ccccc3)C(=O)N2[C@H]1C(=O)O", "Antimicrobial", "clinical-medical", "sage_teal", ["beta_lactam", "penicillin", "pbp_inhibitor"], ["CHEBI:18208", "ATC:J01CE01"]),
    ("phenoxymethylpenicillin", "Phenoxymethylpenicillin (Penicillin V)", "CC1(C)S[C@@H]2[C@H](NC(=O)COc3ccccc3)C(=O)N2[C@H]1C(=O)O", "Antimicrobial", "clinical-medical", "sage_teal", ["beta_lactam", "penicillin"], ["CHEBI:18209", "ATC:J01CE02"]),
    ("amoxicillin", "Amoxicillin", "CC1(C)S[C@@H]2[C@H](NC(=O)[C@H](N)c3ccc(O)cc3)C(=O)N2[C@H]1C(=O)O", "Antimicrobial", "clinical-medical", "sage_teal", ["beta_lactam", "aminopenicillin"], ["CHEBI:2676", "ATC:J01CA04"]),
    ("ampicillin", "Ampicillin", "CC1(C)S[C@@H]2[C@H](NC(=O)[C@H](N)c3ccccc3)C(=O)N2[C@H]1C(=O)O", "Antimicrobial", "clinical-medical", "sage_teal", ["beta_lactam", "aminopenicillin"], ["CHEBI:28971", "ATC:J01CA01"]),
    ("cephalexin", "Cephalexin", "CC1=C(C(=O)O)N2C(=O)[C@@H](NC(=O)[C@H](N)c3ccccc3)[C@H]2SC1", "Antimicrobial", "clinical-medical", "sage_teal", ["beta_lactam", "cephalosporin", "cephem"], ["CHEBI:3542", "ATC:J01DB01"]),
    ("meropenem", "Meropenem", "C[C@@H](O)[C@H]1C(=O)N2C(C(=O)O)=C(S[C@@H]3CN[C@H](C(=O)N(C)C)C3)[C@H](C)[C@H]12", "Antimicrobial", "clinical-medical", "sage_teal", ["beta_lactam", "carbapenem"], ["CHEBI:43968", "ATC:J01DH02"]),
    ("ciprofloxacin", "Ciprofloxacin", "O=C(O)c1cn(C2CC2)c2cc(N3CCNCC3)c(F)cc2c1=O", "Antimicrobial", "clinical-medical", "sage_teal", ["fluoroquinolone", "gyrase_inhibitor"], ["CHEBI:100241", "ATC:J01MA02"]),
    ("levofloxacin", "Levofloxacin", "C[C@H]1COc2c(N3CCN(C)CC3)c(F)cc3c(=O)c(C(=O)O)cn1c23", "Antimicrobial", "clinical-medical", "sage_teal", ["fluoroquinolone", "gyrase_inhibitor"], ["CHEBI:63598", "ATC:J01MA12"]),
    ("norfloxacin", "Norfloxacin", "CCn1cc(C(=O)O)c(=O)c2cc(F)c(N3CCNCC3)cc21", "Antimicrobial", "clinical-medical", "sage_teal", ["fluoroquinolone", "gyrase_inhibitor"], ["CHEBI:7627", "ATC:J01MA06"]),
    ("moxifloxacin", "Moxifloxacin", "COc1c(N2C[C@@H]3CCCN[C@@H]3C2)c(F)cc2c(=O)c(C(=O)O)cn(C3CC3)c12", "Antimicrobial", "clinical-medical", "sage_teal", ["fluoroquinolone", "gyrase_inhibitor"], ["CHEBI:7006", "ATC:J01MA14"]),
    ("sulfamethoxazole", "Sulfamethoxazole", "Cc1cc(NS(=O)(=O)c2ccc(N)cc2)no1", "Antimicrobial", "clinical-medical", "sage_teal", ["sulfonamide", "dhps_inhibitor", "isoxazole"], ["CHEBI:9332", "ATC:J01EC01"]),
    ("sulfadiazine", "Sulfadiazine", "Nc1ccc(S(=O)(=O)Nc2ncccn2)cc1", "Antimicrobial", "clinical-medical", "sage_teal", ["sulfonamide", "dhps_inhibitor", "pyrimidine"], ["CHEBI:9322", "ATC:J01EC02"]),
    ("dapsone", "Dapsone", "Nc1ccc(S(=O)(=O)c2ccc(N)cc2)cc1", "Antimicrobial", "clinical-medical", "sage_teal", ["sulfone", "dhps_inhibitor"], ["CHEBI:4325", "ATC:J04BA02"]),
    ("trimethoprim", "Trimethoprim", "COc1cc(Cc2cnc(N)nc2N)cc(OC)c1OC", "Antimicrobial", "clinical-medical", "sage_teal", ["dhfr_inhibitor", "diaminopyrimidine"], ["CHEBI:45924", "ATC:J01EA01"]),
    ("isoniazid", "Isoniazid", "NNC(=O)c1ccncc1", "Antimicrobial", "clinical-medical", "sage_teal", ["antitubercular", "inha_inhibitor", "hydrazide"], ["CHEBI:6015", "ATC:J04AC01"]),
    ("pyrazinamide", "Pyrazinamide", "NC(=O)c1cnccn1", "Antimicrobial", "clinical-medical", "sage_teal", ["antitubercular", "pyrazine"], ["CHEBI:28635", "ATC:J04AK01"]),
    ("ethambutol", "Ethambutol", "CC[C@@H](CO)NCCN[C@@H](CC)CO", "Antimicrobial", "clinical-medical", "sage_teal", ["antitubercular", "arabinosyltransferase_inhibitor"], ["CHEBI:4877", "ATC:J04AK02"]),
    ("ethionamide", "Ethionamide", "CCc1cc(C(N)=S)ccn1", "Antimicrobial", "clinical-medical", "sage_teal", ["antitubercular", "thioamide"], ["CHEBI:4883", "ATC:J04AD03"]),
    ("metronidazole", "Metronidazole", "Cc1ncc([N+](=O)[O-])n1CCO", "Antimicrobial", "clinical-medical", "sage_teal", ["nitroimidazole", "antiprotozoal", "antibacterial"], ["CHEBI:6909", "ATC:J01XD01"]),
    ("tinidazole", "Tinidazole", "CCS(=O)(=O)CCn1c(C)ncc1[N+](=O)[O-]", "Antimicrobial", "clinical-medical", "sage_teal", ["nitroimidazole", "antiprotozoal"], ["CHEBI:9602", "ATC:J01XD02"]),
    ("nitrofurantoin", "Nitrofurantoin", "O=C1CN(/N=C/c2ccc([N+](=O)[O-])o2)C(=O)N1", "Antimicrobial", "clinical-medical", "sage_teal", ["nitrofuran", "urinary_antiseptic"], ["CHEBI:71415", "ATC:J01XE01"]),
    ("linezolid", "Linezolid", "CC(=O)NC[C@H]1CN(c2ccc(N3CCOCC3)c(F)c2)C(=O)O1", "Antimicrobial", "clinical-medical", "sage_teal", ["oxazolidinone", "50s_ribosome_inhibitor"], ["CHEBI:6474", "ATC:J01XX08"]),
    ("chloramphenicol", "Chloramphenicol", "O=C(N[C@H](CO)[C@H](O)c1ccc([N+](=O)[O-])cc1)C(Cl)Cl", "Antimicrobial", "clinical-medical", "sage_teal", ["amphenicol", "50s_ribosome_inhibitor"], ["CHEBI:17698", "ATC:J01BA01"]),
    ("doxycycline", "Doxycycline", "C[C@H]1c2cccc(O)c2C(=O)C2=C(O)[C@]3(O)C(=O)C(C(N)=O)=C(O)[C@@H](N(C)C)[C@@H]3[C@@H](O)[C@H]21", "Antimicrobial", "clinical-medical", "sage_teal", ["tetracycline", "30s_ribosome_inhibitor"], ["CHEBI:50845", "ATC:J01AA02"]),
    ("fluconazole", "Fluconazole", "OC(Cn1cncn1)(Cn1cncn1)c1ccc(F)cc1F", "Antimicrobial", "clinical-medical", "sage_teal", ["antifungal", "triazole", "cyp51_inhibitor"], ["CHEBI:5104", "ATC:J02AC01"]),
    ("voriconazole", "Voriconazole", "C[C@@H](c1ncncc1F)[C@](O)(Cn1cncn1)c1ccc(F)cc1F", "Antimicrobial", "clinical-medical", "sage_teal", ["antifungal", "triazole", "cyp51_inhibitor"], ["CHEBI:10023", "ATC:J02AC03"]),
    ("terbinafine", "Terbinafine", "CN(C/C=C/C#CC(C)(C)C)Cc1cccc2ccccc12", "Antimicrobial", "clinical-medical", "sage_teal", ["antifungal", "allylamine", "squalene_epoxidase_inhibitor"], ["CHEBI:9442", "ATC:D01BA02"]),
    ("flucytosine", "Flucytosine", "Nc1nc(=O)[nH]cc1F", "Antimicrobial", "clinical-medical", "sage_teal", ["antifungal", "fluoropyrimidine"], ["CHEBI:5110", "ATC:J02AX01"]),
    ("acyclovir", "Acyclovir", "Nc1nc2c(ncn2COCCO)c(=O)[nH]1", "Antimicrobial", "clinical-medical", "sage_teal", ["antiviral", "nucleoside_analog", "guanine"], ["CHEBI:2453", "ATC:J05AB01"]),
    ("ganciclovir", "Ganciclovir", "Nc1nc2c(ncn2COC(CO)CO)c(=O)[nH]1", "Antimicrobial", "clinical-medical", "sage_teal", ["antiviral", "nucleoside_analog"], ["CHEBI:5280", "ATC:J05AB06"]),
    ("oseltamivir", "Oseltamivir", "CCC(CC)O[C@@H]1C=C(C(=O)OCC)C[C@H](N)[C@H]1NC(C)=O", "Antimicrobial", "clinical-medical", "sage_teal", ["antiviral", "neuraminidase_inhibitor", "influenza"], ["CHEBI:7798", "ATC:J05AH02"]),
    ("zidovudine", "Zidovudine", "Cc1cn([C@H]2C[C@H](N=[N+]=[N-])[C@@H](CO)O2)c(=O)[nH]c1=O", "Antimicrobial", "clinical-medical", "sage_teal", ["antiviral", "nrti", "azidothymidine"], ["CHEBI:10110", "ATC:J05AF01"]),
    ("lamivudine", "Lamivudine", "Nc1ccn([C@@H]2CS[C@H](CO)O2)c(=O)n1", "Antimicrobial", "clinical-medical", "sage_teal", ["antiviral", "nrti", "oxathiolane"], ["CHEBI:6364", "ATC:J05AF05"]),
    ("emtricitabine", "Emtricitabine", "Nc1nc(=O)n([C@@H]2CS[C@H](CO)O2)cc1F", "Antimicrobial", "clinical-medical", "sage_teal", ["antiviral", "nrti", "fluorocytidine"], ["CHEBI:4780", "ATC:J05AF09"]),
    ("efavirenz", "Efavirenz", "O=C1Nc2ccc(Cl)cc2[C@@](C#CC2CC2)(C(F)(F)F)O1", "Antimicrobial", "clinical-medical", "sage_teal", ["antiviral", "nnrti", "benzoxazinone"], ["CHEBI:4767", "ATC:J05AG03"]),
    ("nevirapine", "Nevirapine", "Cc1ccnc2c1NC(=O)c1cccnc1N2C1CC1", "Antimicrobial", "clinical-medical", "sage_teal", ["antiviral", "nnrti", "dipyridodiazepinone"], ["CHEBI:7546", "ATC:J05AG01"]),
    ("chloroquine", "Chloroquine", "CCN(CC)CCCC(C)Nc1ccnc2cc(Cl)ccc12", "Antimicrobial", "clinical-medical", "sage_teal", ["antimalarial", "4_aminoquinoline"], ["CHEBI:3638", "ATC:P01BA01"]),
    ("hydroxychloroquine", "Hydroxychloroquine", "CCN(CCO)CCCC(C)Nc1ccnc2cc(Cl)ccc12", "Antimicrobial", "clinical-medical", "sage_teal", ["antimalarial", "4_aminoquinoline", "dmard"], ["CHEBI:5801", "ATC:P01BA02"]),
    ("primaquine", "Primaquine", "COc1cc(NC(C)CCCN)c2ncccc2c1", "Antimicrobial", "clinical-medical", "sage_teal", ["antimalarial", "8_aminoquinoline"], ["CHEBI:8408", "ATC:P01BA03"]),
    ("pyrimethamine", "Pyrimethamine", "CCc1nc(N)nc(N)c1-c1ccc(Cl)cc1", "Antimicrobial", "clinical-medical", "sage_teal", ["antimalarial", "dhfr_inhibitor", "diaminopyrimidine"], ["CHEBI:8647", "ATC:P01BD01"]),
    ("artemisinin", "Artemisinin", "C[C@@H]1CC[C@H]2[C@@H](C)C(=O)O[C@@H]3O[C@@]4(C)CC[C@@H]1[C@]23OO4", "Antimicrobial", "clinical-medical", "sage_teal", ["antimalarial", "sesquiterpene_lactone", "endoperoxide"], ["CHEBI:223316", "ATC:P01BE01"]),
    ("albendazole", "Albendazole", "CCCSc1ccc2[nH]c(NC(=O)OC)nc2c1", "Antimicrobial", "clinical-medical", "sage_teal", ["anthelmintic", "benzimidazole_carbamate"], ["CHEBI:2544", "ATC:P02CA03"]),
    ("praziquantel", "Praziquantel", "O=C(C1CCCCC1)N1CC(=O)N2CCc3ccccc3C2C1", "Antimicrobial", "clinical-medical", "sage_teal", ["anthelmintic", "pyrazinoisoquinoline"], ["CHEBI:8363", "ATC:P02BA01"]),
    ("niclosamide", "Niclosamide", "O=C(Nc1ccc([N+](=O)[O-])cc1Cl)c1cc(Cl)ccc1O", "Antimicrobial", "clinical-medical", "sage_teal", ["anthelmintic", "salicylanilide"], ["CHEBI:7559", "ATC:P02DA01"]),

    # --- Oncology, Immunology, Kinase & Epigenetic Inhibitors ---
    ("fluorouracil", "Fluorouracil (5-FU)", "O=c1[nH]cc(F)c(=O)[nH]1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["antimetabolite", "thymidylate_synthase_inhibitor", "fluoropyrimidine"], ["CHEBI:46345", "ATC:L01BC02"]),
    ("mercaptopurine", "Mercaptopurine", "S=c1[nH]cnc2[nH]cnc12", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["antimetabolite", "thiopurine"], ["CHEBI:21134", "ATC:L01BB02"]),
    ("thioguanine", "Thioguanine", "Nc1nc2[nH]cnc2c(=S)[nH]1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["antimetabolite", "thiopurine"], ["CHEBI:9546", "ATC:L01BB03"]),
    ("gemcitabine", "Gemcitabine", "Nc1ccn([C@@H]2OC(CO)[C@@H](O)C2(F)F)c(=O)n1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["antimetabolite", "nucleoside_analog"], ["CHEBI:175901", "ATC:L01BC05"]),
    ("cytarabine", "Cytarabine", "Nc1ccn([C@@H]2O[C@H](CO)[C@@H](O)[C@@H]2O)c(=O)n1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["antimetabolite", "arabinonucleoside"], ["CHEBI:28680", "ATC:L01BC01"]),
    ("methotrexate", "Methotrexate", "CN(Cc1cnc2nc(N)nc(N)c2n1)c1ccc(C(=O)N[C@@H](CCC(=O)O)C(=O)O)cc1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["antifolate", "dhfr_inhibitor", "dmard", "pteridine"], ["CHEBI:44185", "ATC:L01BA01"]),
    ("temozolomide", "Temozolomide", "Cn1nnc2c(C(N)=O)ncn2c1=O", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alkylating_agent", "imidazotetrazine", "glioblastoma"], ["CHEBI:32194", "ATC:L01AX03"]),
    ("dacarbazine", "Dacarbazine", "CN(C)/N=N/c1[nH]cnc1C(N)=O", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alkylating_agent", "triazene"], ["CHEBI:4305", "ATC:L01AX04"]),
    ("cyclophosphamide", "Cyclophosphamide", "O=P1(N(CCCl)CCCl)NCCCO1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alkylating_agent", "nitrogen_mustard", "oxazaphosphorine"], ["CHEBI:4027", "ATC:L01AA01"]),
    ("ifosfamide", "Ifosfamide", "O=P1(NCCCl)OCCCN1CCCl", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alkylating_agent", "oxazaphosphorine"], ["CHEBI:5864", "ATC:L01AA06"]),
    ("chlorambucil", "Chlorambucil", "O=C(O)CCCc1ccc(N(CCCl)CCCl)cc1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alkylating_agent", "nitrogen_mustard"], ["CHEBI:28816", "ATC:L01AA02"]),
    ("melphalan", "Melphalan", "N[C@@H](Cc1ccc(N(CCCl)CCCl)cc1)C(=O)O", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alkylating_agent", "nitrogen_mustard"], ["CHEBI:28836", "ATC:L01AA03"]),
    ("busulfan", "Busulfan", "CS(=O)(=O)OCCCCOS(C)(=O)=O", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alkylating_agent", "alkyl_sulfonate"], ["CHEBI:3234", "ATC:L01AB01"]),
    ("lomustine", "Lomustine", "O=C(NC1CCCCC1)N(CCCl)N=O", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alkylating_agent", "nitrosourea"], ["CHEBI:6517", "ATC:L01AD02"]),
    ("tamoxifen", "Tamoxifen", "CC/C(=C(\\c1ccccc1)c1ccc(OCCN(C)C)cc1)c1ccccc1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["serm", "triphenylethylene", "breast_cancer"], ["CHEBI:41774", "ATC:L02BA01"]),
    ("anastrozole", "Anastrozole", "CC(C)(C#N)c1cc(Cn2cncn2)cc(C(C)(C)C#N)c1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["aromatase_inhibitor", "triazole"], ["CHEBI:2704", "ATC:L02BG03"]),
    ("letrozole", "Letrozole", "N#Cc1ccc(C(c2ccc(C#N)cc2)n2cncn2)cc1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["aromatase_inhibitor", "triazole"], ["CHEBI:6413", "ATC:L02BG04"]),
    ("flutamide", "Flutamide", "CC(C)C(=O)Nc1ccc([N+](=O)[O-])c(C(F)(F)F)c1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["antiandrogen", "ar_antagonist"], ["CHEBI:5132", "ATC:L02BB01"]),
    ("bicalutamide", "Bicalutamide", "CC(O)(CS(=O)(=O)c1ccc(F)cc1)C(=O)Nc1ccc(C#N)c(C(F)(F)F)c1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["antiandrogen", "ar_antagonist"], ["CHEBI:3090", "ATC:L02BB03"]),
    ("gefitinib", "Gefitinib", "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["egfr_inhibitor", "quinazoline", "tki"], ["CHEBI:49668", "ATC:L01EB01"]),
    ("erlotinib", "Erlotinib", "C#Cc1cccc(Nc2ncnc3cc(OCCOC)c(OCCOC)cc23)c1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["egfr_inhibitor", "quinazoline", "tki"], ["CHEBI:114785", "ATC:L01EB02"]),
    ("osimertinib", "Osimertinib", "C=CC(=O)Nc1cc(Nc2nccc(-c3cn(C)c4ccccc34)n2)c(OC)cc1N(C)CCN(C)C", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["egfr_inhibitor", "covalent_tki", "aminopyrimidine"], ["CHEBI:90943", "ATC:L01EB04"]),
    ("sorafenib", "Sorafenib", "CNC(=O)c1cc(Oc2ccc(NC(=O)Nc3ccc(Cl)c(C(F)(F)F)c3)cc2)ccn1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["raf_vegfr_inhibitor", "diarylurea", "tki"], ["CHEBI:50924", "ATC:L01EX02"]),
    ("regorafenib", "Regorafenib", "CNC(=O)c1cc(Oc2ccc(NC(=O)Nc3ccc(Cl)c(C(F)(F)F)c3)c(F)c2)ccn1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["multikinase_inhibitor", "diarylurea", "tki"], ["CHEBI:68641", "ATC:L01EX05"]),
    ("sunitinib", "Sunitinib", "CCN(CC)CCNC(=O)c1c(C)[nH]c(/C=C2\\C(=O)Nc3ccc(F)cc32)c1C", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["vegfr_pdgfr_inhibitor", "indolinone", "tki"], ["CHEBI:38940", "ATC:L01EX01"]),
    ("axitinib", "Axitinib", "CNC(=O)c1ccccc1Sc1ccc2c(/C=C/c3ccccn3)n[nH]c2c1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["vegfr_inhibitor", "indazole", "tki"], ["CHEBI:66917", "ATC:L01EK01"]),
    ("imatinib", "Imatinib", "Cc1ccc(NC(=O)c2ccc(CN3CCN(C)CC3)cc2)cc1Nc1nccc(-c2cccnc2)n1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["bcr_abl_inhibitor", "phenylaminopyrimidine", "tki"], ["CHEBI:45783", "ATC:L01EA01"]),
    ("dasatinib", "Dasatinib", "Cc1nc(Nc2ncc(C(=O)Nc3c(C)cccc3Cl)s2)cc(N2CCN(CCO)CC2)n1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["bcr_abl_src_inhibitor", "aminothiazole", "tki"], ["CHEBI:49375", "ATC:L01EA02"]),
    ("ibrutinib", "Ibrutinib", "C=CC(=O)N1CCC[C@H](n2nc(-c3ccc(Oc4ccccc4)cc3)c3c(N)ncnc32)C1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["btk_inhibitor", "pyrazolopyrimidine", "covalent_tki"], ["CHEBI:78273", "ATC:L01EL01"]),
    ("vemurafenib", "Vemurafenib", "CCCS(=O)(=O)Nc1ccc(F)c(C(=O)c2c[nH]c3ncc(-c4ccc(Cl)cc4)cc23)c1F", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["braf_inhibitor", "azaindole", "tki"], ["CHEBI:63637", "ATC:L01EC01"]),
    ("crizotinib", "Crizotinib", "C[C@@H](Oc1cc(-c2cnn(C3CCNCC3)c2)cnc1N)c1c(Cl)ccc(F)c1Cl", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["alk_met_inhibitor", "aminopyridine", "tki"], ["CHEBI:64310", "ATC:L01ED01"]),
    ("ruxolitinib", "Ruxolitinib", "N#CC[C@H](C1CCCC1)n1cc(-c2ncnc3[nH]ccc23)cn1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["jak1_jak2_inhibitor", "pyrrolopyrimidine"], ["CHEBI:66918", "ATC:L01EJ01"]),
    ("baricitinib", "Baricitinib", "CCS(=O)(=O)N1CC(CC#N)(n2cc(-c3ncnc4[nH]ccc34)cn2)C1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["jak1_jak2_inhibitor", "pyrrolopyrimidine", "azetidine"], ["CHEBI:138087", "ATC:L04AA37"]),
    ("tofacitinib", "Tofacitinib", "C[C@@H]1CCN(C(=O)CC#N)C[C@@H]1N(C)c1ncnc2[nH]ccc12", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["jak_inhibitor", "pyrrolopyrimidine"], ["CHEBI:71225", "ATC:L04AA29"]),
    ("vorinostat", "Vorinostat", "O=C(CCCCCCC(=O)Nc1ccccc1)NO", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["hdac_inhibitor", "hydroxamic_acid", "epigenetic"], ["CHEBI:45716", "ATC:L01XH01"]),
    ("belinostat", "Belinostat", "O=C(/C=C/c1cccc(S(=O)(=O)Nc2ccccc2)c1)NO", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["hdac_inhibitor", "hydroxamic_acid", "sulfonamide"], ["CHEBI:82722", "ATC:L01XH04"]),
    ("entinostat", "Entinostat", "Nc1ccccc1NC(=O)c1ccc(CNC(=O)OCc2cccnc2)cc1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["hdac_inhibitor", "benzamide", "epigenetic"], ["CHEBI:74925", "pharmacology"]),
    ("olaparib", "Olaparib", "O=C(c1cc(Cc2n[nH]c(=O)c3ccccc23)ccc1F)N1CCN(C(=O)C2CC2)CC1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["parp_inhibitor", "phthalazinone"], ["CHEBI:83766", "ATC:L01XK01"]),
    ("rucaparib", "Rucaparib", "CNCCc1ccc(-c2[nH]c3cc(F)cc4c(=O)nccc2c34)cc1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["parp_inhibitor", "tricyclic_indole"], ["CHEBI:90992", "ATC:L01XK03"]),
    ("niraparib", "Niraparib", "NC(=O)c1cccc2cn(-c3ccc([C@@H]4CCCNC4)cc3)nc12", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["parp_inhibitor", "indazole_carboxamide"], ["CHEBI:90991", "ATC:L01XK02"]),
    ("thalidomide", "Thalidomide", "O=C1CCC(N2C(=O)c3ccccc3C2=O)C(=O)N1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["imid", "cereblon_modulator", "glutarimide"], ["CHEBI:9482", "ATC:L04AX02"]),
    ("lenalidomide", "Lenalidomide", "Nc1cccc2c1CN(C1CCC(=O)NC1=O)C2=O", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["imid", "cereblon_modulator", "isoindolinone"], ["CHEBI:63599", "ATC:L04AX04"]),
    ("pomalidomide", "Pomalidomide", "Nc1cccc2c1C(=O)N(C1CCC(=O)NC1=O)C2=O", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["imid", "cereblon_modulator", "phthalimide"], ["CHEBI:73316", "ATC:L04AX06"]),
    ("mycophenolic_acid", "Mycophenolic Acid", "COc1c(C)c2c(c(O)c1C/C=C(\\C)CCC(=O)O)C(=O)OC2", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["immunosuppressant", "impdh_inhibitor", "phthalide"], ["CHEBI:31881", "ATC:L04AA06"]),
    ("azathioprine", "Azathioprine", "Cn1cnc([N+](=O)[O-])c1Sc1ncnc2[nH]cnc12", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["immunosuppressant", "thiopurine", "prodrug"], ["CHEBI:2948", "ATC:L04AX01"]),
    ("leflunomide", "Leflunomide", "Cc1oncc1C(=O)Nc1ccc(C(F)(F)F)cc1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["dmard", "dhodh_inhibitor", "isoxazole"], ["CHEBI:6395", "ATC:L04AA13"]),
    ("teriflunomide", "Teriflunomide", "C/C(O)=C(\\C#N)C(=O)Nc1ccc(C(F)(F)F)cc1", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["dmard", "dhodh_inhibitor", "malononitrile"], ["CHEBI:35512", "ATC:L04AA31"]),
    ("apremilast", "Apremilast", "CCOc1cc(C(CS(C)(=O)=O)N2C(=O)c3cccc(NC(C)=O)c3C2=O)ccc1OC", "Oncology & Immunology", "clinical-medical", "lab_graphite", ["pde4_inhibitor", "phthalimide"], ["CHEBI:83228", "ATC:L04AA32"]),
]


# ---------------------------------------------------------------------------
# Section 2: Substituent Libraries for Medicinal Chemistry SAR Matrices
# Ring digits in scaffolds are restricted to 1..5; R1 uses ring 8, R2 uses ring 9.
# Each tuple: (slug, display_name, smi_for_r1, smi_for_r2)
# ---------------------------------------------------------------------------

R_ARYL_SMALL: List[Tuple[str, str, str, str]] = [
    ("h", "H", "", ""),
    ("f", "Fluoro", "F", "F"),
    ("cl", "Chloro", "Cl", "Cl"),
    ("br", "Bromo", "Br", "Br"),
    ("i", "Iodo", "I", "I"),
    ("me", "Methyl", "C", "C"),
    ("et", "Ethyl", "CC", "CC"),
    ("ipr", "Isopropyl", "C(C)C", "C(C)C"),
    ("cpr", "Cyclopropyl", "C8CC8", "C9CC9"),
    ("cf3", "Trifluoromethyl", "C(F)(F)F", "C(F)(F)F"),
    ("ocf3", "Trifluoromethoxy", "OC(F)(F)F", "OC(F)(F)F"),
    ("ome", "Methoxy", "OC", "OC"),
    ("oet", "Ethoxy", "OCC", "OCC"),
    ("oh", "Hydroxy", "O", "O"),
    ("nh2", "Amino", "N", "N"),
    ("nme2", "Dimethylamino", "N(C)C", "N(C)C"),
    ("cn", "Cyano", "C#N", "C#N"),
    ("no2", "Nitro", "[N+](=O)[O-]", "[N+](=O)[O-]"),
    ("cooh", "Carboxy", "C(=O)O", "C(=O)O"),
    ("coome", "Methoxycarbonyl", "C(=O)OC", "C(=O)OC"),
    ("conh2", "Carbamoyl", "C(=O)N", "C(=O)N"),
    ("so2me", "Methylsulfonyl", "S(=O)(=O)C", "S(=O)(=O)C"),
    ("so2nh2", "Sulfamoyl", "S(=O)(=O)N", "S(=O)(=O)N"),
    ("nhac", "Acetamido", "NC(=O)C", "NC(=O)C"),
    ("morpholino", "Morpholino", "N8CCOCC8", "N9CCOCC9"),
    ("piperidino", "Piperidino", "N8CCCCC8", "N9CCCCC9"),
    ("pyrrolidino", "Pyrrolidino", "N8CCCC8", "N9CCCC9"),
    ("pyridyl", "4-Pyridyl", "c8ccncc8", "c9ccncc9"),
]

R_ALKYL_N: List[Tuple[str, str, str, str]] = [
    ("h", "H", "", ""),
    ("me", "Methyl", "C", "C"),
    ("et", "Ethyl", "CC", "CC"),
    ("npr", "Propyl", "CCC", "CCC"),
    ("ipr", "Isopropyl", "C(C)C", "C(C)C"),
    ("cpr", "Cyclopropyl", "C8CC8", "C9CC9"),
    ("cbu", "Cyclobutyl", "C8CCC8", "C9CCC9"),
    ("cpe", "Cyclopentyl", "C8CCCC8", "C9CCCC9"),
    ("chex", "Cyclohexyl", "C8CCCCC8", "C9CCCCC9"),
    ("bn", "Benzyl", "Cc8ccccc8", "Cc9ccccc9"),
    ("ch2cf3", "Trifluoroethyl", "CC(F)(F)F", "CC(F)(F)F"),
    ("ch2ch2oh", "Hydroxyethyl", "CCO", "CCO"),
    ("ch2ch2ome", "Methoxyethyl", "CCOC", "CCOC"),
    ("ch2cn", "Cyanomethyl", "CC#N", "CC#N"),
    ("ac", "Acetyl", "C(=O)C", "C(=O)C"),
    ("ms", "Mesyl", "S(=O)(=O)C", "S(=O)(=O)C"),
]

R_AMINE_CYCLE: List[Tuple[str, str, str, str]] = [
    ("nh2", "Amino", "N", "N"),
    ("nhme", "Methylamino", "NC", "NC"),
    ("nme2", "Dimethylamino", "N(C)C", "N(C)C"),
    ("net2", "Diethylamino", "N(CC)CC", "N(CC)CC"),
    ("nhcpr", "Cyclopropylamino", "NC8CC8", "NC9CC9"),
    ("morpholino", "Morpholino", "N8CCOCC8", "N9CCOCC9"),
    ("piperidino", "Piperidino", "N8CCCCC8", "N9CCCCC9"),
    ("pyrrolidino", "Pyrrolidino", "N8CCCC8", "N9CCCC9"),
    ("piperazinyl", "Piperazinyl", "N8CCNCC8", "N9CCNCC9"),
    ("mepiperazinyl", "4-Methylpiperazinyl", "N8CCN(C)CC8", "N9CCN(C)CC9"),
    ("azetidinyl", "Azetidinyl", "N8CCC8", "N9CCC9"),
    ("thiomorpholino", "Thiomorpholino", "N8CCSCC8", "N9CCSCC9"),
]


# ---------------------------------------------------------------------------
# Section 3: 55 Clinical Medicinal Chemistry Pharmacophore Scaffolds
# Template placeholders:
#   {R1}   -> branch substituent "(smi)" if non-empty else ""
#   {R2}   -> branch substituent "(smi)" if non-empty else ""
#   {R1T}  -> terminal substituent "smi" if non-empty else ""
#   {R2T}  -> terminal substituent "smi" if non-empty else ""
# Format: (series_slug, series_title, template, r1_pool_name, r2_pool_name,
#          r1_pos_label, r2_pos_label, category, palette, tags, ontology)
# ---------------------------------------------------------------------------

POOLS: Dict[str, List[Tuple[str, str, str, str]]] = {
    "aryl": R_ARYL_SMALL,
    "alkyl": R_ALKYL_N,
    "amine": R_AMINE_CYCLE,
}

PHARMACOPHORE_SERIES: List[Tuple[str, str, str, str, str, str, str, str, str, List[str], List[str]]] = [
    # 1. Kinase Inhibitor Scaffolds (12 series)
    ("anilinoquinazoline", "4-Anilinoquinazoline EGFR-Like", "c1cc{R1}c2ncnc(Nc3ccc{R2}cc3)c2c1", "aryl", "aryl", "6", "4p", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "egfr_like", "quinazoline", "sar_series"], ["CHEBI:38164", "pharmacology"]),
    ("anilinopyrimidine", "2-Anilinopyrimidine Kinase Core", "c1cc{R1}cc(Nc2nccc{R2}n2)c1", "aryl", "aryl", "3p", "4", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "aminopyrimidine", "sar_series"], ["CHEBI:39447", "pharmacology"]),
    ("azaindole_kinase", "7-Azaindole Hinge-Binder", "c1cc{R1}c2c(c1)[nH]c{R2}c2", "aryl", "aryl", "5", "3", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "azaindole", "hinge_binder", "sar_series"], ["CHEBI:35581", "pharmacology"]),
    ("pyrazolopyrimidine_ki", "Pyrazolo[3,4-d]pyrimidine Kinase Core", "Nc1ncnc2c1c{R1}nn2{R2T}", "aryl", "alkyl", "3", "N1", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "pyrazolopyrimidine", "btk_src_like", "sar_series"], ["CHEBI:38164", "pharmacology"]),
    ("pyrrolopyrimidine_jak", "Pyrrolo[2,3-d]pyrimidine JAK-Like", "c1cc{R1}c2c(ncnc2[nH]1){R2T}", "aryl", "amine", "5", "4", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "jak_like", "pyrrolopyrimidine", "sar_series"], ["CHEBI:38164", "pharmacology"]),
    ("indolinone_rtk", "Indolin-2-one RTK Pharmacophore", "O=C1Nc2ccc{R1}cc2C1=Cc1ccc{R2}cc1", "aryl", "aryl", "5", "4p", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "vegfr_like", "indolinone", "sar_series"], ["CHEBI:38164", "pharmacology"]),
    ("diarylurea_raf", "Diarylurea RAF/VEGFR Pharmacophore", "O=C(Nc1ccc{R1}cc1)Nc1ccc{R2}cc1", "aryl", "aryl", "4", "4p", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "diarylurea", "type_ii_kinase", "sar_series"], ["CHEBI:27226", "pharmacology"]),
    ("indazole_ki", "3-Aryl-1H-Indazole Kinase Core", "c1cc{R1}c2[nH]nc(-c3ccc{R2}cc3)c2c1", "aryl", "aryl", "5", "4p", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "indazole", "sar_series"], ["CHEBI:35595", "pharmacology"]),
    ("imidazopyridazine_ki", "Imidazo[1,2-b]pyridazine Kinase Core", "c1cc{R1}n2cc(-c3ccc{R2}cc3)nc2n1", "aryl", "aryl", "6", "4p", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "imidazopyridazine", "sar_series"], ["CHEBI:38164", "pharmacology"]),
    ("aminothiazole_ki", "2-Aminothiazole Kinase Amide", "O=C(Nc1ccc{R1}cc1)c1cnc(N{R2T})s1", "aryl", "alkyl", "4p", "N2", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "aminothiazole", "src_abl_like", "sar_series"], ["CHEBI:48901", "pharmacology"]),
    ("quinoxaline_ki", "2,3-Disubstituted Quinoxaline Core", "c1cc{R1}c2nc(c{R2}nc2c1)N", "aryl", "aryl", "6", "3", "proteins-molecules", "lab_graphite", ["kinase_inhibitor", "quinoxaline", "sar_series"], ["CHEBI:35584", "pharmacology"]),
    ("phthalazinone_parp", "Phthalazin-1(2H)-one PARP-Like", "O=c1[nH]nc(Cc2ccc{R1}cc2)c2cc{R2}ccc12", "aryl", "aryl", "4p", "6", "proteins-molecules", "lab_graphite", ["parp_like", "phthalazinone", "oncology", "sar_series"], ["CHEBI:51042", "pharmacology"]),

    # 2. Epigenetic, Proteostasis & Oncology Scaffolds (6 series)
    ("hydroxamate_hdac", "Benzyl Hydroxamate HDACi Core", "O=C(NO)c1ccc(CNC(=O)c2ccc{R1}c{R2}c2)cc1", "aryl", "aryl", "4p", "3p", "proteins-molecules", "lab_graphite", ["hdac_inhibitor", "hydroxamic_acid", "zinc_binder", "sar_series"], ["CHEBI:24650", "pharmacology"]),
    ("cinnamyl_hdac", "Cinnamoyl Hydroxamate HDACi", "O=C(NO)C=Cc1ccc{R1}c{R2}c1", "aryl", "aryl", "4", "3", "proteins-molecules", "lab_graphite", ["hdac_inhibitor", "hydroxamic_acid", "epigenetic", "sar_series"], ["CHEBI:24650", "pharmacology"]),
    ("benzamide_hdac", "o-Aminoanilide Class-I HDACi", "Nc1ccccc1NC(=O)c1ccc{R1}c{R2}c1", "aryl", "aryl", "4", "3", "proteins-molecules", "lab_graphite", ["hdac_inhibitor", "benzamide", "epigenetic", "sar_series"], ["CHEBI:22702", "pharmacology"]),
    ("phthalimide_imid", "Phthalimide IMiD / Cereblon Core", "O=C1c2cc{R1}c{R2}cc2C(=O)N1C1CCC(=O)NC1=O", "aryl", "aryl", "4", "5", "proteins-molecules", "lab_graphite", ["imid_like", "cereblon_binder", "phthalimide", "sar_series"], ["CHEBI:38830", "pharmacology"]),
    ("isoindolinone_imid", "Isoindolinone Cereblon Modulator", "O=C1c2cc{R1}c{R2}cc2CN1C1CCC(=O)NC1=O", "aryl", "aryl", "5", "6", "proteins-molecules", "lab_graphite", ["imid_like", "cereblon_binder", "isoindolinone", "sar_series"], ["CHEBI:38830", "pharmacology"]),
    ("triazole_aromatase", "Diaryl-1,2,4-Triazole Aromatase Core", "c1cc{R1}ccc1C(c1ccc{R2}cc1)n1cncn1", "aryl", "aryl", "4", "4p", "proteins-molecules", "lab_graphite", ["aromatase_like", "triazole", "cyp19_inhibitor", "sar_series"], ["CHEBI:35727", "pharmacology"]),

    # 3. Cardiovascular & Ion-Channel Scaffolds (10 series)
    ("dihydropyridine_ccb", "1,4-Dihydropyridine CCB Core", "COC(=O)C1=C(C)NC(C)=C(C(=O)OC)C1c1cc{R1}c{R2}cc1", "aryl", "aryl", "3p", "4p", "clinical-medical", "slate_blue", ["ccb", "dihydropyridine", "l_type_ca_blocker", "sar_series"], ["CHEBI:35610", "pharmacology"]),
    ("beta_aminoalcohol", "Aryloxypropanolamine Beta-Blocker", "CC(C)NCC(O)COc1cc{R1}c{R2}cc1", "aryl", "aryl", "3", "4", "clinical-medical", "slate_blue", ["beta_blocker", "aryloxypropanolamine", "adrenergic", "sar_series"], ["CHEBI:35570", "pharmacology"]),
    ("arylethanolamine_beta", "Arylethanolamine Adrenergic Core", "CC(C)NCC(O)c1cc{R1}c{R2}cc1", "aryl", "aryl", "3", "4", "clinical-medical", "slate_blue", ["adrenergic", "phenylethanolamine", "beta_ligand", "sar_series"], ["CHEBI:35570", "pharmacology"]),
    ("biphenyl_tetrazole_arb", "Biphenyltetrazole ARB Core", "c1cc{R1}c(Cc2ccc(-c3ccccc3-c3nn[nH]n3)cc2)n{R2T}1", "aryl", "alkyl", "4", "N1", "clinical-medical", "slate_blue", ["arb_like", "at1_antagonist", "tetrazole", "sar_series"], ["CHEBI:35664", "pharmacology"]),
    ("benzothiazine_diuretic", "Benzothiadiazine Thiazide Core", "NS(=O)(=O)c1cc2c(cc1{R1T})NC({R2T})NS2(=O)=O", "aryl", "alkyl", "6", "3", "clinical-medical", "slate_blue", ["thiazide_like", "diuretic", "sulfonamide", "sar_series"], ["CHEBI:35705", "pharmacology"]),
    ("coumarin_anticoag", "4-Hydroxycoumarin Anticoagulant Core", "O=c1oc2cc{R1}c{R2}cc2c(O)c1C", "aryl", "aryl", "6", "7", "clinical-medical", "slate_blue", ["coumarin", "anticoagulant_like", "vkor_scaffold", "sar_series"], ["CHEBI:28794", "pharmacology"]),
    ("fibrate_ppar", "Phenoxyisobutyric Acid Fibrate Core", "CC(C)(C(=O)O)Oc1ccc(C(=O)c2ccc{R1}c{R2}c2)cc1", "aryl", "aryl", "4p", "3p", "clinical-medical", "slate_blue", ["fibrate_like", "ppar_alpha", "lipid_lowering", "sar_series"], ["CHEBI:5001", "pharmacology"]),
    ("statin_pyrrole", "Tetrasubstituted Pyrrole Statin Core", "CC(C)c1c(C(=O)Nc2ccc{R1}cc2)c(-c2ccc{R2}cc2)cc1CC(O)CC(=O)O", "aryl", "aryl", "4p", "4pp", "clinical-medical", "slate_blue", ["statin_like", "hmg_coa_reductase", "pyrrole", "sar_series"], ["CHEBI:87631", "pharmacology"]),
    ("quinazoline_alpha1", "2-Amino-4-Aminoquinazoline Alpha-1 Core", "COc1cc2nc({R1T})nc(N{R2T})c2cc1OC", "amine", "alkyl", "2", "N4", "clinical-medical", "slate_blue", ["alpha1_blocker_like", "quinazoline", "antihypertensive", "sar_series"], ["CHEBI:38164", "pharmacology"]),
    ("thienopyridine_p2y12", "Tetrahydrothienopyridine P2Y12 Core", "COC(=O)C(c1ccc{R1}c{R2}c1)N1CCc2sccc2C1", "aryl", "aryl", "4p", "2p", "clinical-medical", "slate_blue", ["antiplatelet_like", "thienopyridine", "p2y12", "sar_series"], ["CHEBI:37941", "pharmacology"]),

    # 4. CNS, Neuropharmacology & GPCR Scaffolds (12 series)
    ("benzodiazepine_gaba", "1,4-Benzodiazepin-2-one GABA-A Core", "O=C1CN=C(c2ccc{R2}cc2)c2cc{R1}ccc2N1", "aryl", "aryl", "7", "4p", "clinical-medical", "dusty_plum", ["benzodiazepine", "gaba_a_pam", "cns", "sar_series"], ["CHEBI:22720", "pharmacology"]),
    ("imidazopyridine_cns", "Imidazo[1,2-a]pyridine Zolpidem-Like", "c1cc{R1}c2nc(-c3ccc{R2}cc3)c(CC(=O)N(C)C)n2c1", "aryl", "aryl", "6", "4p", "clinical-medical", "dusty_plum", ["imidazopyridine", "gaba_a_pam", "hypnotic", "sar_series"], ["CHEBI:35591", "pharmacology"]),
    ("phenothiazine_cns", "Phenothiazine Neuroleptic Core", "CN(C)CCCN1c2cc{R1}ccc2Sc2cc{R2}ccc21", "aryl", "aryl", "2", "7", "clinical-medical", "dusty_plum", ["phenothiazine", "d2_antagonist", "antipsychotic", "sar_series"], ["CHEBI:37930", "pharmacology"]),
    ("dibenzazepine_tca", "Dibenzazepine Tricyclic CNS Core", "CN(C)CCCN1c2cc{R1}ccc2CCc2cc{R2}ccc21", "aryl", "aryl", "3", "7", "clinical-medical", "dusty_plum", ["dibenzazepine", "tca_like", "monoamine_reuptake", "sar_series"], ["CHEBI:38162", "pharmacology"]),
    ("phenylpiperazine_5ht", "Arylpiperazine Serotonergic Core", "c1cc{R1}c{R2}cc1N1CCN(CCC)CC1", "aryl", "aryl", "3", "4", "clinical-medical", "dusty_plum", ["arylpiperazine", "serotonin_ligand", "gpcr", "sar_series"], ["CHEBI:46845", "pharmacology"]),
    ("tryptamine_5ht", "Indolylethylamine Tryptamine Core", "CN(C)CCc1c[nH]c2ccc{R1}c{R2}c12", "aryl", "aryl", "5", "6", "proteins-molecules", "dusty_plum", ["tryptamine", "serotonin_ligand", "indole", "sar_series"], ["CHEBI:27155", "pharmacology"]),
    ("phenethylamine_cns", "Substituted Phenethylamine Core", "CC(N)Cc1cc{R1}c{R2}cc1", "aryl", "aryl", "3", "4", "proteins-molecules", "dusty_plum", ["phenethylamine", "monoamine_ligand", "cns", "sar_series"], ["CHEBI:64390", "pharmacology"]),
    ("butyrophenone_d2", "Butyrophenone D2-Antagonist Core", "O=C(CCCN1CCC(O)(c2ccc{R2}cc2)CC1)c1ccc{R1}cc1", "aryl", "aryl", "4", "4p", "clinical-medical", "dusty_plum", ["butyrophenone", "d2_antagonist", "antipsychotic", "sar_series"], ["CHEBI:35574", "pharmacology"]),
    ("hydantoin_nav", "5,5-Diphenylhydantoin Anticonvulsant", "O=C1NC(=O)C(c2ccc{R1}cc2)(c2ccc{R2}cc2)N1", "aryl", "aryl", "4", "4p", "clinical-medical", "dusty_plum", ["hydantoin", "anticonvulsant", "nav_blocker", "sar_series"], ["CHEBI:24631", "pharmacology"]),
    ("barbiturate_gaba", "5,5-Disubstituted Barbiturate Core", "O=C1NC(=O)C({R1T})({R2T})C(=O)N1", "alkyl", "aryl", "5a", "5b", "clinical-medical", "dusty_plum", ["barbiturate", "gaba_a_pam", "sedative", "sar_series"], ["CHEBI:22693", "pharmacology"]),
    ("benzamide_d2d3", "2-Methoxybenzamide Neuroactive Core", "COc1cc{R1}c{R2}cc1C(=O)NCCN(CC)CC", "aryl", "aryl", "4", "5", "clinical-medical", "dusty_plum", ["benzamide", "d2_d3_ligand", "cns", "sar_series"], ["CHEBI:22702", "pharmacology"]),
    ("aminoamide_anesthetic", "2,6-Dimethylanilide Local Anesthetic", "Cc1cccc(C)c1NC(=O)C({R1T})N(CC)C{R2T}", "alkyl", "alkyl", "alpha", "N", "clinical-medical", "dusty_plum", ["local_anesthetic", "aminoamide", "nav_blocker", "sar_series"], ["CHEBI:35681", "pharmacology"]),

    # 5. Analgesic & Anti-inflammatory Scaffolds (5 series)
    ("arylpropionic_nsaid", "2-Arylpropionic Acid NSAID Core", "CC(C(=O)O)c1cc{R1}c{R2}cc1", "aryl", "aryl", "3", "4", "clinical-medical", "terracotta", ["nsaid", "arylpropionic_acid", "cox_inhibitor", "sar_series"], ["CHEBI:35475", "pharmacology"]),
    ("diarylpyrazole_cox2", "1,5-Diarylpyrazole COX-2 Core", "NS(=O)(=O)c1ccc(-n2nc(C(F)(F)F)cc2-c2cc{R1}c{R2}cc2)cc1", "aryl", "aryl", "3p", "4p", "clinical-medical", "terracotta", ["nsaid", "cox2_selective", "diarylpyrazole", "sar_series"], ["CHEBI:35475", "pharmacology"]),
    ("anthranilate_fenamate", "N-Phenylanthranilic Acid Fenamate", "O=C(O)c1ccccc1Nc1cc{R1}c{R2}cc1", "aryl", "aryl", "3p", "4p", "clinical-medical", "terracotta", ["nsaid", "fenamate", "cox_inhibitor", "sar_series"], ["CHEBI:35475", "pharmacology"]),
    ("salicylanilide_antiinf", "Salicylanilide Pharmacophore Core", "O=C(Nc1cc{R1}c{R2}cc1)c1ccccc1O", "aryl", "aryl", "3p", "4p", "clinical-medical", "terracotta", ["salicylanilide", "anti_inflammatory", "sar_series"], ["CHEBI:26607", "pharmacology"]),
    ("anilidopiperidine_opioid", "4-Anilidopiperidine Opioid Core", "CCC(=O)N(c1ccc{R1}cc1)C1CCN(CCc2ccc{R2}cc2)CC1", "aryl", "aryl", "4", "4p", "clinical-medical", "terracotta", ["opioid_like", "anilidopiperidine", "mu_receptor", "sar_series"], ["CHEBI:35475", "pharmacology"]),

    # 6. Antimicrobial & Antiparasitic Scaffolds (7 series)
    ("fluoroquinolone_sar", "4-Quinolone-3-Carboxylic Acid Core", "O=C(O)c1cn({R2T})c2cc({R1T})c(F)cc2c1=O", "amine", "alkyl", "7", "N1", "clinical-medical", "sage_teal", ["fluoroquinolone", "gyrase_inhibitor", "antibacterial", "sar_series"], ["CHEBI:35542", "pharmacology"]),
    ("sulfonamide_antibac", "Sulfanilamide Antibacterial Core", "Nc1ccc(S(=O)(=O)Nc2cc{R1}c{R2}cc2)cc1", "aryl", "aryl", "3p", "4p", "clinical-medical", "sage_teal", ["sulfonamide", "dhps_inhibitor", "antibacterial", "sar_series"], ["CHEBI:35358", "pharmacology"]),
    ("oxazolidinone_sar", "Phenyloxazolidinone Antibacterial", "CC(=O)NCC1CN(c2ccc({R1T})c{R2}c2)C(=O)O1", "amine", "aryl", "4p", "3p", "clinical-medical", "sage_teal", ["oxazolidinone", "50s_ribosome_inhibitor", "antibacterial", "sar_series"], ["CHEBI:35622", "pharmacology"]),
    ("triazole_antifungal", "Triazole-Aryl-Alcohol Antifungal", "OC(Cn1cncn1)(C{R2T})c1ccc{R1}cc1F", "aryl", "alkyl", "4", "alpha", "clinical-medical", "sage_teal", ["antifungal", "triazole", "cyp51_inhibitor", "sar_series"], ["CHEBI:35727", "pharmacology"]),
    ("aminoquinoline_antimal", "4-Aminoquinoline Antimalarial Core", "c1cc{R1}c2c(c1)ncnc2N(C)C{R2T}", "aryl", "alkyl", "7", "N4", "clinical-medical", "sage_teal", ["antimalarial", "4_aminoquinoline", "sar_series"], ["CHEBI:38164", "pharmacology"]),
    ("diaminopyrimidine_dhfr", "2,4-Diaminopyrimidine DHFR Core", "Nc1nc(N)c(Cc2cc{R1}c{R2}cc2)cn1", "aryl", "aryl", "3p", "4p", "clinical-medical", "sage_teal", ["dhfr_inhibitor", "diaminopyrimidine", "antimicrobial", "sar_series"], ["CHEBI:39447", "pharmacology"]),
    ("benzimidazole_anthelm", "2-Substituted Benzimidazole Core", "c1cc{R1}c2[nH]c(-c3ccc{R2}cc3)nc2c1", "aryl", "aryl", "5", "4p", "clinical-medical", "sage_teal", ["benzimidazole", "anthelmintic_like", "ppi_core", "sar_series"], ["CHEBI:22715", "pharmacology"]),

    # 7. Metabolic, GI & Endocrine Scaffolds (3 series)
    ("thiazolidinedione_ppar", "Benzyl-Thiazolidinedione PPARg Core", "O=C1NC(=O)SC1Cc1ccc(OCCc2ccc{R1}c{R2}c2)cc1", "aryl", "aryl", "4p", "3p", "clinical-medical", "muted_ochre", ["thiazolidinedione", "ppar_gamma", "antidiabetic", "sar_series"], ["CHEBI:35664", "pharmacology"]),
    ("sulfonylurea_katp", "Arylsulfonylurea KATP-Channel Core", "O=C(N{R2T})NS(=O)(=O)c1ccc{R1}cc1", "aryl", "alkyl", "4", "N", "clinical-medical", "muted_ochre", ["sulfonylurea", "katp_blocker", "antidiabetic", "sar_series"], ["CHEBI:26825", "pharmacology"]),
    ("sulfonamide_ca", "Benzene-Sulfonamide CA-Inhibitor", "NS(=O)(=O)c1ccc(C(=O)Nc2cc{R1}c{R2}cc2)cc1", "aryl", "aryl", "3p", "4p", "clinical-medical", "muted_ochre", ["carbonic_anhydrase_inhibitor", "sulfonamide", "sar_series"], ["CHEBI:35358", "pharmacology"]),
]


def _branch(s: str) -> str:
    return f"({s})" if s else ""


def instantiate_template(template: str, r1_smi: str, r2_smi: str) -> str:
    smi = template
    smi = smi.replace("{R1}", _branch(r1_smi))
    smi = smi.replace("{R2}", _branch(r2_smi))
    smi = smi.replace("{R1T}", r1_smi)
    smi = smi.replace("{R2T}", r2_smi)
    return smi


def build_records() -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    seen_ids: Set[str] = set()
    seen_smiles: Set[str] = set()
    seen_canon: Set[str] = set()
    seen_geom: Set[str] = set()

    def try_add(
        slug: str,
        title: str,
        smiles: str,
        collection: str,
        category: str,
        palette: str,
        tags: List[str],
        ontology: List[str],
    ) -> bool:
        iid = f"{PREFIX}{slug}"
        if len(iid) > 120:
            iid = iid[:120].rstrip("_")
        if iid in seen_ids or smiles in seen_smiles:
            return False
        if kit.check_trademark(iid, title, "FigSmith Editorial"):
            return False
        try:
            svg_text, formula, mw = chem_kit.smiles_to_svg(
                smiles,
                title,
                palette=palette,
                validate=True,
            )
        except Exception:
            return False

        errs = kit.lint_svg_str(svg_text)
        if errs:
            return False

        ckey = canonical_mol_key(smiles, formula)
        if ckey in seen_canon:
            return False

        geom_only = kit.COMMENT_RE.sub("", svg_text).strip()
        gkey = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        if gkey in seen_geom:
            return False

        seen_ids.add(iid)
        seen_smiles.add(smiles)
        seen_canon.add(ckey)
        seen_geom.add(gkey)
        records.append({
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
            "svg": svg_text,
        })
        return True

    # 1. Canonical Generic Reference Drugs
    canon_added = 0
    canon_failed: List[str] = []
    for slug, title, smiles, tclass, cat, pal, etags, onto in CANONICAL_DRUGS:
        tags = ["pharmacology", "small_molecule_drug", "generic_inn"] + list(etags)
        ok = try_add(
            slug,
            title,
            smiles,
            f"Pharmacology: {tclass}",
            cat,
            pal,
            tags,
            list(onto),
        )
        if ok:
            canon_added += 1
        else:
            canon_failed.append(slug)

    if canon_failed:
        print(f"[warn] {len(canon_failed)} canonical drugs skipped/deduped: {canon_failed[:10]}", file=sys.stderr)

    # 2. Systematic Medicinal Chemistry SAR Series (round-robin across all 55 series for even coverage)
    series_iters = []
    for entry in PHARMACOPHORE_SERIES:
        (
            s_slug,
            s_title,
            tmpl,
            p1_name,
            p2_name,
            pos1,
            pos2,
            cat,
            pal,
            stags,
            sonto,
        ) = entry
        p1 = POOLS[p1_name]
        p2 = POOLS[p2_name]
        # Build ordered pair list prioritizing diverse combinations
        pairs: List[Tuple[Tuple[str, str, str, str], Tuple[str, str, str, str]]] = []
        # Diagonal-first / stride interleaving so early picks span both R1 and R2 chemistry
        n1, n2 = len(p1), len(p2)
        for step in range(max(n1, n2)):
            for i in range(n1):
                j = (i + step) % n2
                if len(pairs) < n1 * n2:
                    pairs.append((p1[i], p2[j]))
        # Deduplicate pair order while preserving sequence
        seen_p: Set[Tuple[str, str]] = set()
        uniq_pairs = []
        for a, b in pairs:
            k = (a[0], b[0])
            if k not in seen_p:
                seen_p.add(k)
                uniq_pairs.append((a, b))
        series_iters.append((entry, iter(uniq_pairs)))

    active = list(range(len(series_iters)))
    while len(records) < TARGET_COUNT and active:
        next_active: List[int] = []
        for idx in active:
            if len(records) >= TARGET_COUNT:
                break
            entry, it = series_iters[idx]
            (
                s_slug,
                s_title,
                tmpl,
                _p1_name,
                _p2_name,
                pos1,
                pos2,
                cat,
                pal,
                stags,
                sonto,
            ) = entry
            added_one = False
            exhausted = False
            while not added_one:
                try:
                    r1, r2 = next(it)
                except StopIteration:
                    exhausted = True
                    break
                r1_slug, r1_name, r1_smi, _ = r1
                r2_slug, r2_name, _, r2_smi = r2
                smi = instantiate_template(tmpl, r1_smi, r2_smi)
                slug = f"sar_{s_slug}_{pos1.lower()}_{r1_slug}_{pos2.lower()}_{r2_slug}"
                if r1_slug == "h" and r2_slug == "h":
                    title = f"{s_title} (Unsubstituted Parent)"
                elif r1_slug == "h":
                    title = f"{s_title} ({pos2}-{r2_name})"
                elif r2_slug == "h":
                    title = f"{s_title} ({pos1}-{r1_name})"
                else:
                    title = f"{s_title} ({pos1}-{r1_name}, {pos2}-{r2_name})"
                tags = ["pharmacology", "medicinal_chemistry", "pharmacophore"] + list(stags)
                if r1_slug != "h":
                    tags.append(r1_slug)
                if r2_slug != "h" and r2_slug != r1_slug:
                    tags.append(r2_slug)
                if try_add(
                    slug,
                    title,
                    smi,
                    f"SAR Series: {s_title}",
                    cat,
                    pal,
                    tags,
                    list(sonto),
                ):
                    added_one = True
            if not exhausted:
                next_active.append(idx)
        active = next_active

    print(
        f"[info] Generated {len(records)} total records "
        f"(canonical_drugs={canon_added}, sar_analogs={len(records) - canon_added}, "
        f"series={len(PHARMACOPHORE_SERIES)})",
        file=sys.stderr,
    )
    return records


def main() -> None:
    records = build_records()
    stats = kit.write_v2_shard(
        SHARD_INDEX,
        records,
        PREFIX,
        TARGET_COUNT,
        DOMAIN_TITLE,
    )
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
