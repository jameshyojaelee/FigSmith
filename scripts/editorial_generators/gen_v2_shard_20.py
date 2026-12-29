#!/usr/bin/env python3
"""FigSmith V2 Expansion Shard 20 (Chemistry Shard 8/8):
Inorganic, Bioinorganic, Organometallic, Polymers & Materials Chemistry.

Generates and strictly validates 5,000 chemically authentic, structurally distinct
2D Editorial Flat-Scientific molecular icons ->
    corpus/editorial_scientific/expansion_50k/shard_v2_20.jsonl.zst

All icons use `fs_ed_chm_ino_` prefix, valid categories (`proteins-molecules`,
`labware-assays`), zero trademarked names, 100% valence validity, 0 lint failures,
and 5,000/5,000 unique full & comment-stripped geometry hashes.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = THIS_DIR.parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import chem_kit as ck
import svg_kit as kit
from ingest_common import check_trademark

PREFIX = "fs_ed_chm_ino_"
DOMAIN_TITLE = "Inorganic, Bioinorganic, Organometallic & Polymer Chemistry"
VALID_ID_RE = kit.VALID_ID_RE
COMMENT_RE = kit.COMMENT_RE

# Strictly generic, non-trademarked slug sanitizer
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def clean_slug(text: str) -> str:
    s = _NON_ALNUM_RE.sub("_", text.lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    return s


class ShardRegistry:
    """Tracks unique IDs, full SVG hashes, comment-stripped geometry hashes, and validation."""

    def __init__(self) -> None:
        self.records: List[Dict[str, Any]] = []
        prior_paths = [kit.EXPANSION_50K_DIR / f"shard_v2_{i:02d}.jsonl.zst" for i in range(13, 20)]
        self.seen_ik, self.seen_geom, self.seen_ids = ck.load_prior_shard_dedup(prior_paths)
        self.seen_full: set[str] = set()
        self.pillar_counts: Dict[str, int] = {}
        self.skipped_dup_geom = 0
        self.skipped_invalid = 0

    def add_smiles(
        self,
        pillar: str,
        slug: str,
        title: str,
        smiles: str,
        *,
        category: str = "proteins-molecules",
        palette: str = "slate_blue",
        tags: Sequence[str] = (),
        ontology: Sequence[str] = (),
        polymer_brackets: bool = False,
        show_terminal_ch3: bool = False,
        badge_accent: Optional[str] = None,
    ) -> bool:
        iid = PREFIX + clean_slug(slug)
        if len(iid) > 120:
            iid = iid[:120].rstrip("_")
        if iid in self.seen_ids or not VALID_ID_RE.match(iid):
            self.skipped_invalid += 1
            return False
        if check_trademark(iid, title, "FigSmith Editorial"):
            self.skipped_invalid += 1
            return False
        try:
            ik = ck.canonical_fixed_h_inchikey(smiles)
            if ik in self.seen_ik:
                self.skipped_dup_geom += 1
                return False
            svg, formula, mw = ck.smiles_to_svg(
                smiles,
                title,
                palette=palette,
                show_terminal_ch3=show_terminal_ch3,
                badge_accent=badge_accent,
                polymer_brackets=polymer_brackets,
                validate=True,
            )
        except Exception:
            self.skipped_invalid += 1
            return False
        ok = self._commit(
            pillar=pillar,
            iid=iid,
            title=title,
            category=category,
            palette=palette,
            tags=list(tags),
            ontology=list(ontology),
            svg=svg,
            formula=formula,
            smiles=smiles,
            mw=mw,
        )
        if ok:
            self.seen_ik.add(ik)
        return ok

    def add_coordination(
        self,
        pillar: str,
        slug: str,
        title: str,
        metal: str,
        geometry: str,
        ligands: Sequence[str],
        *,
        charge: int = 0,
        category: str = "proteins-molecules",
        palette: str = "slate_blue",
        tags: Sequence[str] = (),
        ontology: Sequence[str] = (),
        badge_accent: Optional[str] = None,
    ) -> bool:
        iid = PREFIX + clean_slug(slug)
        if len(iid) > 120:
            iid = iid[:120].rstrip("_")
        if iid in self.seen_ids or not VALID_ID_RE.match(iid):
            self.skipped_invalid += 1
            return False
        if check_trademark(iid, title, "FigSmith Editorial"):
            self.skipped_invalid += 1
            return False
        try:
            mol = ck.coordination_complex(metal, geometry, ligands, charge=charge)
            ok, _msg = ck.validate_valence(mol)
            if not ok:
                self.skipped_invalid += 1
                return False
            formula, mw = ck.molecular_formula(mol)
            svg = ck.render_molecule_svg(
                mol,
                f"{title} | {formula} | MW {mw}",
                palette=palette,
                badge_accent=badge_accent,
            )
        except Exception:
            self.skipped_invalid += 1
            return False
        coord_tags = list(dict.fromkeys([*tags, "chemistry_inorganic_schematic"]))
        coord_onto = list(dict.fromkeys([*ontology, "chemistry_inorganic_schematic"]))
        return self._commit(
            pillar=pillar,
            iid=iid,
            title=title,
            category=category,
            palette=palette,
            tags=coord_tags,
            ontology=coord_onto,
            svg=svg,
            formula=formula,
            smiles=None,
            mw=mw,
            collection="Inorganic & Bioinorganic Coordination Schematics",
        )

    def _commit(
        self,
        *,
        pillar: str,
        iid: str,
        title: str,
        category: str,
        palette: str,
        tags: List[str],
        ontology: List[str],
        svg: str,
        formula: str,
        smiles: Optional[str],
        mw: float,
        collection: str = DOMAIN_TITLE,
    ) -> bool:
        if kit.lint_svg_str(svg):
            self.skipped_invalid += 1
            return False
        h_full = hashlib.sha256(svg.encode("utf-8")).hexdigest()
        h_geom = hashlib.sha256(COMMENT_RE.sub("", svg).strip().encode("utf-8")).hexdigest()
        if h_full in self.seen_full or h_geom in self.seen_geom:
            self.skipped_dup_geom += 1
            return False
        self.seen_ids.add(iid)
        self.seen_full.add(h_full)
        self.seen_geom.add(h_geom)
        rec: Dict[str, Any] = {
            "id": iid,
            "title": title,
            "category": category,
            "collection": collection,
            "palette": palette,
            "tags": tags,
            "ontology": ontology,
            "svg": svg,
            "formula": formula,
            "mw": mw,
        }
        if smiles:
            rec["smiles"] = smiles
        self.records.append(rec)
        self.pillar_counts[pillar] = self.pillar_counts.get(pillar, 0) + 1
        return True


# ===========================================================================
# PILLAR 1: Bioinorganic & Coordination Complexes (~1,600 icons)
# ===========================================================================

# All ligand labels below use ONLY characters present in chem_kit.GLYPH_STROKES
# and have length <= 3 so every single character renders visibly and distinctly.
LIG_NAME: Dict[str, str] = {
    "NH3": "ammine",
    "OH2": "aqua",
    "OH": "hydroxo",
    "Cl": "chloro",
    "Br": "bromo",
    "I": "iodo",
    "F": "fluoro",
    "CN": "cyano",
    "CO": "carbonyl",
    "NO": "nitrosyl",
    "PR3": "trialkylphosphine",
    "PH3": "phosphine",
    "PPh": "phenylphosphine",
    "SH": "thiolato",
    "SR": "alkanethiolato",
    "SMe": "methanethiolato",
    "SEt": "ethanethiolato",
    "OR": "alkoxo",
    "OMe": "methoxo",
    "OEt": "ethoxo",
    "Me": "methyl",
    "Et": "ethyl",
    "Ph": "phenyl",
    "H": "hydrido",
    "NO2": "nitro",
    "NCS": "isothiocyanato",
    "SCN": "thiocyanato",
    "N3": "azido",
    "N2": "dinitrogen",
    "O2": "dioxygen",
    "NH2": "amido",
    "NR3": "trialkylamine",
    "CF3": "trifluoromethyl",
    "His": "histidinyl",
    "O": "oxo",
    "S": "sulfido",
    "N": "nitrido",
    "SO2": "sulfur_dioxide",
    "SeH": "selenolato",
    "SeR": "selenolato_alkyl",
    "AsR": "arsine",
    "SiR": "silyl",
}

METAL_NAME: Dict[str, str] = {
    "Pt": "platinum",
    "Pd": "palladium",
    "Au": "gold",
    "Ni": "nickel",
    "Rh": "rhodium",
    "Ir": "iridium",
    "Cu": "copper",
    "Fe": "iron",
    "Co": "cobalt",
    "Ru": "ruthenium",
    "Cr": "chromium",
    "Mn": "manganese",
    "Mo": "molybdenum",
    "Os": "osmium",
    "Ti": "titanium",
    "V": "vanadium",
    "W": "tungsten",
    "Re": "rhenium",
    "Zr": "zirconium",
    "Zn": "zinc",
    "Al": "aluminum",
    "Ga": "gallium",
    "Sn": "tin",
    "Ag": "silver",
    "Mg": "magnesium",
    "B": "boron",
    "Si": "silicon",
    "P": "phosphorus",
    "As": "arsenic",
}


def build_pillar_1_coordination(reg: ShardRegistry, target: int = 1600) -> None:
    pillar = "p1_coordination"
    start = len(reg.records)

    def remaining() -> int:
        return target - (len(reg.records) - start)

    # --- 1A. Landmark Bioinorganic & Anticancer Square-Planar Complexes (~380) ---
    landmark_sq: List[Tuple[str, str, str, List[str], int, str]] = [
        ("cisplatin_pt_ii", "Cisplatin (cis-Diamminedichloroplatinum(II))", "Pt", ["NH3", "NH3", "Cl", "Cl"], 0, "dusty_plum"),
        ("transplatin_pt_ii", "Transplatin (trans-Diamminedichloroplatinum(II))", "Pt", ["NH3", "Cl", "Cl", "NH3"], 0, "dusty_plum"),
        ("carboplatin_core_pt_ii", "Carboplatin Core (cis-Diamminedicarboxylatoplatinum(II))", "Pt", ["NH3", "NH3", "OR", "OR"], 0, "dusty_plum"),
        ("oxaliplatin_core_pt_ii", "Oxaliplatin Core (Diaminocyclohexane-oxalatoplatinum(II))", "Pt", ["NH2", "NH2", "OR", "OR"], 0, "dusty_plum"),
        ("nedaplatin_core_pt_ii", "Nedaplatin Core (cis-Diammineglycolatoplatinum(II))", "Pt", ["NH3", "NH3", "OH", "OR"], 0, "dusty_plum"),
        ("cis_pt_aquated_monochloro", "Monoaquated Cisplatin Active Intermediate", "Pt", ["NH3", "NH3", "OH2", "Cl"], 1, "dusty_plum"),
        ("cis_pt_diaqua_active", "Diaquated Cisplatin DNA-Crosslinking Intermediate", "Pt", ["NH3", "NH3", "OH2", "OH2"], 2, "dusty_plum"),
        ("cis_pt_dihydroxo", "cis-Diamminedihydroxoplatinum(II)", "Pt", ["NH3", "NH3", "OH", "OH"], 0, "dusty_plum"),
        ("cis_pt_dibromo", "cis-Diamminedibromoplatinum(II)", "Pt", ["NH3", "NH3", "Br", "Br"], 0, "dusty_plum"),
        ("cis_pt_diiodo", "cis-Diamminediiodoplatinum(II)", "Pt", ["NH3", "NH3", "I", "I"], 0, "dusty_plum"),
        ("vaska_complex_ir_i", "Vaska Complex (trans-Chlorocarbonylbis(phosphine)iridium(I))", "Ir", ["PR3", "Cl", "CO", "PR3"], 0, "slate_blue"),
        ("wilkinson_catalyst_rh_i", "Wilkinson Catalyst Core (Chlorotris(phosphine)rhodium(I))", "Rh", ["PR3", "PR3", "PR3", "Cl"], 0, "slate_blue"),
        ("rh_carbonyl_hydride_cat", "Hydroformylation Rhodium(I) Hydridocarbonyl Complex", "Rh", ["PR3", "CO", "H", "PR3"], 0, "slate_blue"),
        ("pd_cl2_pph3_2_trans", "trans-Dichlorobis(phosphine)palladium(II) Cross-Coupling Precatalyst", "Pd", ["PR3", "Cl", "Cl", "PR3"], 0, "sage_teal"),
        ("pd_cl2_pph3_2_cis", "cis-Dichlorobis(phosphine)palladium(II)", "Pd", ["PR3", "PR3", "Cl", "Cl"], 0, "sage_teal"),
        ("pd_me_cl_pr3_2", "Methylchlorobis(phosphine)palladium(II) Oxidative Addition Intermediate", "Pd", ["PR3", "Me", "Cl", "PR3"], 0, "sage_teal"),
        ("pd_ph_br_pr3_2", "Phenylbromobis(phosphine)palladium(II) Suzuki Intermediate", "Pd", ["PR3", "Ph", "Br", "PR3"], 0, "sage_teal"),
        ("tetracyanonickelate_ii", "Tetracyanonickelate(II) Square-Planar Anion", "Ni", ["CN", "CN", "CN", "CN"], -2, "sage_teal"),
        ("tetrachloroaurate_iii", "Tetrachloroaurate(III) Square-Planar Anion", "Au", ["Cl", "Cl", "Cl", "Cl"], -1, "muted_ochre"),
        ("tetrabromoaurate_iii", "Tetrabromoaurate(III) Square-Planar Anion", "Au", ["Br", "Br", "Br", "Br"], -1, "muted_ochre"),
        ("cu_his2_oh2_2_sq", "Copper(II) Bis(histidinyl)diaqua Bioinorganic Site", "Cu", ["His", "His", "OH2", "OH2"], 2, "terracotta"),
        ("cu_nh3_4_sq", "Tetraamminecopper(II) Square-Planar Complex", "Cu", ["NH3", "NH3", "NH3", "NH3"], 2, "terracotta"),
    ]
    for slug, title, metal, ligs, chg, pal in landmark_sq:
        reg.add_coordination(
            pillar, slug, title, metal, "square_planar", ligs, charge=chg, palette=pal,
            tags=["coordination", "square_planar", METAL_NAME[metal], "bioinorganic"],
            ontology=["CHEBI:33559", "coordination_complex"],
        )

    sq_metals = [
        ("Pt", "dusty_plum", 0), ("Pd", "sage_teal", 0), ("Ni", "sage_teal", 0),
        ("Au", "muted_ochre", 0), ("Rh", "slate_blue", 0), ("Ir", "slate_blue", 0),
        ("Cu", "terracotta", 0),
    ]
    sq_ligs_a = ["NH3", "PR3", "CO", "CN", "His", "NR3", "NH2", "PH3", "PPh", "OH2"]
    sq_ligs_b = ["Cl", "Br", "I", "F", "OH", "OR", "OMe", "SR", "SH", "SMe", "Me", "Et", "Ph", "H", "NO2", "NCS", "N3", "CF3"]
    sq_target = 380
    sq_added = len(landmark_sq)
    for metal, pal, chg in sq_metals:
        if sq_added >= sq_target:
            break
        # cis-[M(A)2(B)2] and trans-[M(A)2(B)2]
        for a in sq_ligs_a:
            for b in sq_ligs_b:
                if sq_added >= sq_target:
                    break
                # cis
                if reg.add_coordination(
                    pillar,
                    f"sq_cis_{metal.lower()}_{a.lower()}_2_{b.lower()}_2",
                    f"cis-Bis({LIG_NAME[a]})bis({LIG_NAME[b]}){METAL_NAME[metal]} Complex",
                    metal, "square_planar", [a, a, b, b], charge=chg, palette=pal,
                    tags=["coordination", "square_planar", "cis", METAL_NAME[metal], LIG_NAME[a], LIG_NAME[b]],
                    ontology=["CHEBI:33559", "square_planar_complex"],
                ):
                    sq_added += 1
                if sq_added >= sq_target:
                    break
                # trans
                if reg.add_coordination(
                    pillar,
                    f"sq_trans_{metal.lower()}_{a.lower()}_2_{b.lower()}_2",
                    f"trans-Bis({LIG_NAME[a]})bis({LIG_NAME[b]}){METAL_NAME[metal]} Complex",
                    metal, "square_planar", [a, b, b, a], charge=chg, palette=pal,
                    tags=["coordination", "square_planar", "trans", METAL_NAME[metal], LIG_NAME[a], LIG_NAME[b]],
                    ontology=["CHEBI:33559", "square_planar_complex"],
                ):
                    sq_added += 1
        # [M(A)3(B)]
        for a in sq_ligs_a[:5]:
            for b in sq_ligs_b[:8]:
                if sq_added >= sq_target:
                    break
                if reg.add_coordination(
                    pillar,
                    f"sq_tris_{metal.lower()}_{a.lower()}_3_{b.lower()}",
                    f"Tris({LIG_NAME[a]}){LIG_NAME[b]}{METAL_NAME[metal]} Square-Planar Complex",
                    metal, "square_planar", [a, a, a, b], charge=chg, palette=pal,
                    tags=["coordination", "square_planar", METAL_NAME[metal], LIG_NAME[a], LIG_NAME[b]],
                    ontology=["CHEBI:33559", "square_planar_complex"],
                ):
                    sq_added += 1

    # --- 1B. Octahedral Complexes (~580) ---
    # Slots: [0:top, 1:bot, 2:back-L, 3:back-R, 4:front-L, 5:front-R]
    oct_landmarks: List[Tuple[str, str, str, List[str], int, str]] = [
        ("nitroprusside_fe_cn5_no", "Sodium Nitroprusside Core ([Fe(CN)5(NO)]2-)", "Fe", ["NO", "CN", "CN", "CN", "CN", "CN"], -2, "terracotta"),
        ("ferrocyanide_fe_cn6", "Hexacyanoferrate(II) (Ferrocyanide)", "Fe", ["CN", "CN", "CN", "CN", "CN", "CN"], -4, "terracotta"),
        ("hexaamminecobalt_iii", "Hexaamminecobalt(III) Octahedral Complex", "Co", ["NH3", "NH3", "NH3", "NH3", "NH3", "NH3"], 3, "slate_blue"),
        ("hexaaquairon_ii", "Hexaaquairon(II) Octahedral Complex", "Fe", ["OH2", "OH2", "OH2", "OH2", "OH2", "OH2"], 2, "terracotta"),
        ("hexaaquachromium_iii", "Hexaaquachromium(III) Octahedral Complex", "Cr", ["OH2", "OH2", "OH2", "OH2", "OH2", "OH2"], 3, "sage_teal"),
        ("hexacarbonylchromium_0", "Chromium Hexacarbonyl (Cr(CO)6)", "Cr", ["CO", "CO", "CO", "CO", "CO", "CO"], 0, "sage_teal"),
        ("hexacarbonylmolybdenum_0", "Molybdenum Hexacarbonyl (Mo(CO)6)", "Mo", ["CO", "CO", "CO", "CO", "CO", "CO"], 0, "muted_ochre"),
        ("hexacarbonyltungsten_0", "Tungsten Hexacarbonyl (W(CO)6)", "W", ["CO", "CO", "CO", "CO", "CO", "CO"], 0, "lab_graphite"),
        ("ru_nh3_5_n2_creutz", "Pentaammine(dinitrogen)ruthenium(II)", "Ru", ["N2", "NH3", "NH3", "NH3", "NH3", "NH3"], 2, "dusty_plum"),
        ("pt_iv_satraplatin_core", "Platinum(IV) Dihydroxodiamminedichloro Prodrug Core", "Pt", ["OH", "OH", "NH3", "NH3", "Cl", "Cl"], 0, "dusty_plum"),
        ("pt_iv_tetrachlorodiammine", "cis-Diamminetetrachloroplatinum(IV)", "Pt", ["Cl", "Cl", "NH3", "NH3", "Cl", "Cl"], 0, "dusty_plum"),
        ("vanadyl_pentaaqua_iv", "Oxopentaaquavanadium(IV) (Vanadyl Ion)", "V", ["O", "OH2", "OH2", "OH2", "OH2", "OH2"], 2, "slate_blue"),
        ("cis_dioxomolybdenum_vi", "cis-Dioxodichlorodiaquamolybdenum(VI)", "Mo", ["O", "OH2", "O", "OH2", "Cl", "Cl"], 0, "muted_ochre"),
        ("nitrido_osmium_vi_cl4", "Nitridotetrachloroaquaosmium(VI)", "Os", ["N", "OH2", "Cl", "Cl", "Cl", "Cl"], -1, "lab_graphite"),
        ("ir_h2_cl_co_pr3_2", "Dihydridochlorocarbonylbis(phosphine)iridium(III)", "Ir", ["H", "H", "CO", "Cl", "PR3", "PR3"], 0, "slate_blue"),
        ("rh_h_cl2_pr3_3", "Hydridodichlorotris(phosphine)rhodium(III)", "Rh", ["H", "Cl", "PR3", "PR3", "PR3", "Cl"], 0, "slate_blue"),
    ]
    oct_added = 0
    for slug, title, metal, ligs, chg, pal in oct_landmarks:
        if reg.add_coordination(
            pillar, slug, title, metal, "octahedral", ligs, charge=chg, palette=pal,
            tags=["coordination", "octahedral", METAL_NAME[metal], "bioinorganic"],
            ontology=["CHEBI:33559", "octahedral_complex"],
        ):
            oct_added += 1

    oct_metals = [
        ("Fe", "terracotta"), ("Co", "slate_blue"), ("Ru", "dusty_plum"),
        ("Cr", "sage_teal"), ("Mn", "muted_ochre"), ("Mo", "muted_ochre"),
        ("Os", "lab_graphite"), ("Ir", "slate_blue"), ("Rh", "slate_blue"),
        ("Ti", "lab_graphite"), ("V", "slate_blue"), ("Ni", "sage_teal"),
        ("Cu", "terracotta"), ("Pt", "dusty_plum"), ("W", "lab_graphite"),
        ("Re", "muted_ochre"), ("Zr", "lab_graphite"),
    ]
    oct_L = ["NH3", "OH2", "CO", "CN", "Cl", "F", "PR3", "His", "OR"]
    oct_X = ["Cl", "Br", "I", "F", "OH", "NO", "NO2", "NCS", "N3", "N2", "O2", "O", "SH", "SR", "OMe", "Me", "H", "CO", "CN"]
    oct_target = 580

    # Homoleptic [M(L)6]
    for metal, pal in oct_metals:
        for l_sym in ["NH3", "OH2", "CO", "CN", "Cl", "F", "Br", "NCS", "NO2", "OH", "OMe"]:
            if oct_added >= oct_target:
                break
            if reg.add_coordination(
                pillar,
                f"oct_hex_{metal.lower()}_{l_sym.lower()}_6",
                f"Hexakis({LIG_NAME[l_sym]}){METAL_NAME[metal]} Octahedral Complex",
                metal, "octahedral", [l_sym] * 6, palette=pal,
                tags=["coordination", "octahedral", "homoleptic", METAL_NAME[metal], LIG_NAME[l_sym]],
                ontology=["CHEBI:33559", "octahedral_complex"],
            ):
                oct_added += 1

    # Monosubstituted [M(L)5(X)], trans-[M(L)4(X)2], cis-[M(L)4(X)2], fac-[M(L)3(X)3], mer-[M(L)3(X)3]
    for metal, pal in oct_metals:
        if oct_added >= oct_target:
            break
        for l_sym in oct_L[:5]:
            for x_sym in oct_X:
                if l_sym == x_sym or oct_added >= oct_target:
                    continue
                # Mono [M(L)5(X)]
                if reg.add_coordination(
                    pillar,
                    f"oct_mono_{metal.lower()}_{l_sym.lower()}_5_{x_sym.lower()}",
                    f"Penta({LIG_NAME[l_sym]}){LIG_NAME[x_sym]}{METAL_NAME[metal]} Octahedral Complex",
                    metal, "octahedral", [x_sym, l_sym, l_sym, l_sym, l_sym, l_sym], palette=pal,
                    tags=["coordination", "octahedral", METAL_NAME[metal], LIG_NAME[l_sym], LIG_NAME[x_sym]],
                    ontology=["CHEBI:33559", "octahedral_complex"],
                ):
                    oct_added += 1
                if oct_added >= oct_target:
                    break
                # trans-[M(L)4(X)2] (X at axial 0, 1)
                if reg.add_coordination(
                    pillar,
                    f"oct_trans_{metal.lower()}_{l_sym.lower()}_4_{x_sym.lower()}_2",
                    f"trans-Tetra({LIG_NAME[l_sym]})bis({LIG_NAME[x_sym]}){METAL_NAME[metal]} Complex",
                    metal, "octahedral", [x_sym, x_sym, l_sym, l_sym, l_sym, l_sym], palette=pal,
                    tags=["coordination", "octahedral", "trans", METAL_NAME[metal], LIG_NAME[l_sym], LIG_NAME[x_sym]],
                    ontology=["CHEBI:33559", "octahedral_complex"],
                ):
                    oct_added += 1
                if oct_added >= oct_target:
                    break
                # cis-[M(L)4(X)2] (X at 0, 2)
                if reg.add_coordination(
                    pillar,
                    f"oct_cis_{metal.lower()}_{l_sym.lower()}_4_{x_sym.lower()}_2",
                    f"cis-Tetra({LIG_NAME[l_sym]})bis({LIG_NAME[x_sym]}){METAL_NAME[metal]} Complex",
                    metal, "octahedral", [x_sym, l_sym, x_sym, l_sym, l_sym, l_sym], palette=pal,
                    tags=["coordination", "octahedral", "cis", METAL_NAME[metal], LIG_NAME[l_sym], LIG_NAME[x_sym]],
                    ontology=["CHEBI:33559", "octahedral_complex"],
                ):
                    oct_added += 1
                if oct_added >= oct_target:
                    break
                # fac-[M(L)3(X)3] (X at 0, 2, 4)
                if reg.add_coordination(
                    pillar,
                    f"oct_fac_{metal.lower()}_{l_sym.lower()}_3_{x_sym.lower()}_3",
                    f"fac-Tris({LIG_NAME[l_sym]})tris({LIG_NAME[x_sym]}){METAL_NAME[metal]} Complex",
                    metal, "octahedral", [x_sym, l_sym, x_sym, l_sym, x_sym, l_sym], palette=pal,
                    tags=["coordination", "octahedral", "fac", METAL_NAME[metal], LIG_NAME[l_sym], LIG_NAME[x_sym]],
                    ontology=["CHEBI:33559", "octahedral_complex"],
                ):
                    oct_added += 1
                if oct_added >= oct_target:
                    break
                # mer-[M(L)3(X)3] (X at 0, 1, 2)
                if reg.add_coordination(
                    pillar,
                    f"oct_mer_{metal.lower()}_{l_sym.lower()}_3_{x_sym.lower()}_3",
                    f"mer-Tris({LIG_NAME[l_sym]})tris({LIG_NAME[x_sym]}){METAL_NAME[metal]} Complex",
                    metal, "octahedral", [x_sym, x_sym, x_sym, l_sym, l_sym, l_sym], palette=pal,
                    tags=["coordination", "octahedral", "mer", METAL_NAME[metal], LIG_NAME[l_sym], LIG_NAME[x_sym]],
                    ontology=["CHEBI:33559", "octahedral_complex"],
                ):
                    oct_added += 1

    # --- 1C. Tetrahedral Complexes (~280) ---
    tet_landmarks: List[Tuple[str, str, str, List[str], int, str]] = [
        ("carbonic_anhydrase_zn_his3_oh2", "Carbonic Anhydrase Active Site (Zn(His)3(OH2))", "Zn", ["His", "His", "His", "OH2"], 2, "dusty_plum"),
        ("carbonic_anhydrase_zn_his3_oh", "Carbonic Anhydrase Hydroxo Active Site (Zn(His)3(OH))", "Zn", ["His", "His", "His", "OH"], 1, "dusty_plum"),
        ("zinc_finger_cys4_site", "Zinc Finger Cys4 Tetrahedral Site (Zn(SR)4)", "Zn", ["SR", "SR", "SR", "SR"], -2, "dusty_plum"),
        ("zinc_finger_cys2his2_site", "Zinc Finger Cys2His2 Tetrahedral Site (Zn(His)2(SR)2)", "Zn", ["His", "His", "SR", "SR"], 0, "dusty_plum"),
        ("zinc_finger_cys3his_site", "Zinc Finger Cys3His Tetrahedral Site (Zn(His)(SR)3)", "Zn", ["His", "SR", "SR", "SR"], -1, "dusty_plum"),
        ("alcohol_dh_zn_catalytic_site", "Alcohol Dehydrogenase Catalytic Zinc Site (Zn(His)(SR)2(OH2))", "Zn", ["His", "SR", "SR", "OH2"], 0, "dusty_plum"),
        ("blue_copper_plastocyanin_site", "Blue Copper Plastocyanin Type-1 Site (Cu(His)2(SR)(SMe))", "Cu", ["His", "His", "SR", "SMe"], 1, "terracotta"),
        ("rubredoxin_fe_cys4_site", "Rubredoxin Iron-Tetrathiolate Site (Fe(SR)4)", "Fe", ["SR", "SR", "SR", "SR"], -1, "terracotta"),
        ("nickel_tetracarbonyl_ni_co4", "Nickel Tetracarbonyl (Ni(CO)4)", "Ni", ["CO", "CO", "CO", "CO"], 0, "sage_teal"),
        ("dinitrosyldicarbonyliron", "Dicarbonyldinitrosyliron (Fe(CO)2(NO)2)", "Fe", ["CO", "CO", "NO", "NO"], 0, "terracotta"),
        ("tricarbonylnitrosylcobalt", "Tricarbonylnitrosylcobalt (Co(CO)3(NO))", "Co", ["CO", "CO", "CO", "NO"], 0, "slate_blue"),
        ("tetrachlorocobaltate_ii", "Tetrachlorocobaltate(II) Tetrahedral Anion", "Co", ["Cl", "Cl", "Cl", "Cl"], -2, "slate_blue"),
        ("tetrachloroferrate_iii", "Tetrachloroferrate(III) Tetrahedral Anion", "Fe", ["Cl", "Cl", "Cl", "Cl"], -1, "terracotta"),
        ("tetrachloroaluminate_iii", "Tetrachloroaluminate(III) Lewis Acid Anion", "Al", ["Cl", "Cl", "Cl", "Cl"], -1, "lab_graphite"),
        ("tetrahydroborate_bh4", "Tetrahydroborate (Borohydride Anion, BH4-)", "B", ["H", "H", "H", "H"], -1, "terracotta"),
        ("tetrafluoroborate_bf4", "Tetrafluoroborate Anion (BF4-)", "B", ["F", "F", "F", "F"], -1, "sage_teal"),
        ("tetrahydroaluminate_alh4", "Tetrahydroaluminate Anion (AlH4-)", "Al", ["H", "H", "H", "H"], -1, "lab_graphite"),
        ("titanium_tetrachloride_ticl4", "Titanium(IV) Tetrachloride (TiCl4)", "Ti", ["Cl", "Cl", "Cl", "Cl"], 0, "lab_graphite"),
        ("orthovanadate_vo4", "Orthovanadate Tetrahedral Oxoanion (VO4 3-)", "V", ["O", "O", "O", "O"], -3, "slate_blue"),
        ("chromate_cro4", "Chromate Tetrahedral Oxoanion (CrO4 2-)", "Cr", ["O", "O", "O", "O"], -2, "muted_ochre"),
        ("molybdate_moo4", "Molybdate Tetrahedral Oxoanion (MoO4 2-)", "Mo", ["O", "O", "O", "O"], -2, "muted_ochre"),
        ("tungstate_wo4", "Tungstate Tetrahedral Oxoanion (WO4 2-)", "W", ["O", "O", "O", "O"], -2, "lab_graphite"),
        ("tetrathiomolybdate_mos4", "Tetrathiomolybdate Tetrahedral Anion (MoS4 2-)", "Mo", ["S", "S", "S", "S"], -2, "muted_ochre"),
        ("tetrathiotungstate_ws4", "Tetrathiotungstate Tetrahedral Anion (WS4 2-)", "W", ["S", "S", "S", "S"], -2, "muted_ochre"),
    ]
    tet_added = 0
    for slug, title, metal, ligs, chg, pal in tet_landmarks:
        if reg.add_coordination(
            pillar, slug, title, metal, "tetrahedral", ligs, charge=chg, palette=pal,
            tags=["coordination", "tetrahedral", METAL_NAME[metal], "bioinorganic"],
            ontology=["CHEBI:33559", "tetrahedral_complex"],
        ):
            tet_added += 1

    tet_metals = [
        ("Zn", "dusty_plum"), ("Cu", "terracotta"), ("Co", "slate_blue"),
        ("Fe", "terracotta"), ("Ni", "sage_teal"), ("Mn", "muted_ochre"),
        ("Al", "lab_graphite"), ("Ga", "lab_graphite"), ("Ti", "lab_graphite"),
        ("Si", "lab_graphite"), ("Sn", "lab_graphite"), ("B", "terracotta"),
    ]
    tet_ligs = ["His", "SR", "SH", "SMe", "Cl", "Br", "I", "F", "OH2", "OH", "OR", "OMe", "NH3", "PR3", "CO", "CN", "Me", "Et", "Ph", "H"]
    tet_target = 280
    for metal, pal in tet_metals:
        if tet_added >= tet_target:
            break
        # Homoleptic [M(L)4]
        for l1 in tet_ligs[:10]:
            if tet_added >= tet_target:
                break
            if reg.add_coordination(
                pillar,
                f"tet_hom_{metal.lower()}_{l1.lower()}_4",
                f"Tetrakis({LIG_NAME[l1]}){METAL_NAME[metal]} Tetrahedral Complex",
                metal, "tetrahedral", [l1, l1, l1, l1], palette=pal,
                tags=["coordination", "tetrahedral", METAL_NAME[metal], LIG_NAME[l1]],
                ontology=["CHEBI:33559", "tetrahedral_complex"],
            ):
                tet_added += 1
        # [M(A)3(B)] and [M(A)2(B)2]
        for l1 in tet_ligs[:6]:
            for l2 in tet_ligs[4:12]:
                if l1 == l2 or tet_added >= tet_target:
                    continue
                if reg.add_coordination(
                    pillar,
                    f"tet_a3b_{metal.lower()}_{l1.lower()}_3_{l2.lower()}",
                    f"Tris({LIG_NAME[l1]}){LIG_NAME[l2]}{METAL_NAME[metal]} Tetrahedral Complex",
                    metal, "tetrahedral", [l1, l1, l1, l2], palette=pal,
                    tags=["coordination", "tetrahedral", METAL_NAME[metal], LIG_NAME[l1], LIG_NAME[l2]],
                    ontology=["CHEBI:33559", "tetrahedral_complex"],
                ):
                    tet_added += 1
                if tet_added >= tet_target:
                    break
                if reg.add_coordination(
                    pillar,
                    f"tet_a2b2_{metal.lower()}_{l1.lower()}_2_{l2.lower()}_2",
                    f"Bis({LIG_NAME[l1]})bis({LIG_NAME[l2]}){METAL_NAME[metal]} Tetrahedral Complex",
                    metal, "tetrahedral", [l1, l1, l2, l2], palette=pal,
                    tags=["coordination", "tetrahedral", METAL_NAME[metal], LIG_NAME[l1], LIG_NAME[l2]],
                    ontology=["CHEBI:33559", "tetrahedral_complex"],
                ):
                    tet_added += 1

    # --- 1D. Trigonal-Bipyramidal Complexes (~160) ---
    tbp_landmarks: List[Tuple[str, str, str, List[str], int, str]] = [
        ("iron_pentacarbonyl_fe_co5", "Iron Pentacarbonyl (Fe(CO)5)", "Fe", ["CO", "CO", "CO", "CO", "CO"], 0, "terracotta"),
        ("ruthenium_pentacarbonyl_ru_co5", "Ruthenium Pentacarbonyl (Ru(CO)5)", "Ru", ["CO", "CO", "CO", "CO", "CO"], 0, "dusty_plum"),
        ("osmium_pentacarbonyl_os_co5", "Osmium Pentacarbonyl (Os(CO)5)", "Os", ["CO", "CO", "CO", "CO", "CO"], 0, "lab_graphite"),
        ("cobalt_hydridotetracarbonyl", "Tetracarbonylhydridocobalt (HCo(CO)4)", "Co", ["H", "CO", "CO", "CO", "CO"], 0, "slate_blue"),
        ("pentacyanonickelate_ii", "Pentacyanonickelate(II) Trigonal-Bipyramidal Anion", "Ni", ["CN", "CN", "CN", "CN", "CN"], -3, "sage_teal"),
        ("pentachlorocuprate_ii", "Pentachlorocuprate(II) Trigonal-Bipyramidal Anion", "Cu", ["Cl", "Cl", "Cl", "Cl", "Cl"], -3, "terracotta"),
        ("phosphorus_pentachloride_pcl5", "Phosphorus Pentachloride (PCl5)", "P", ["Cl", "Cl", "Cl", "Cl", "Cl"], 0, "dusty_plum"),
        ("phosphorus_pentafluoride_pf5", "Phosphorus Pentafluoride (PF5)", "P", ["F", "F", "F", "F", "F"], 0, "sage_teal"),
        ("arsenic_pentafluoride_asf5", "Arsenic Pentafluoride (AsF5)", "As", ["F", "F", "F", "F", "F"], 0, "dusty_plum"),
        ("vanadium_oxo_tetraalkoxide_tbp", "Oxotetraalkoxovanadium(V) Trigonal-Bipyramidal Complex", "V", ["O", "OR", "OR", "OR", "OR"], 0, "slate_blue"),
    ]
    tbp_added = 0
    for slug, title, metal, ligs, chg, pal in tbp_landmarks:
        if reg.add_coordination(
            pillar, slug, title, metal, "trigonal_bipyramidal", ligs, charge=chg, palette=pal,
            tags=["coordination", "trigonal_bipyramidal", METAL_NAME[metal]],
            ontology=["CHEBI:33559", "trigonal_bipyramidal_complex"],
        ):
            tbp_added += 1

    tbp_metals = [
        ("Fe", "terracotta"), ("Cu", "terracotta"), ("Zn", "dusty_plum"),
        ("Co", "slate_blue"), ("Ni", "sage_teal"), ("Ru", "dusty_plum"),
        ("Os", "lab_graphite"), ("V", "slate_blue"), ("P", "dusty_plum"),
        ("As", "dusty_plum"), ("Sn", "lab_graphite"), ("Mn", "muted_ochre"),
    ]
    tbp_ax = ["CO", "Cl", "F", "Br", "PR3", "OH2", "OH", "O", "H", "CN", "NH3"]
    tbp_eq = ["CO", "Cl", "F", "NH3", "His", "OR", "SR", "PR3", "Me", "CN"]
    tbp_target = 160
    for metal, pal in tbp_metals:
        if tbp_added >= tbp_target:
            break
        for a in tbp_ax[:6]:
            for e in tbp_eq[:6]:
                if tbp_added >= tbp_target:
                    break
                if a == e:
                    continue
                if reg.add_coordination(
                    pillar,
                    f"tbp_ax2eq3_{metal.lower()}_{a.lower()}_2_{e.lower()}_3",
                    f"Bis({LIG_NAME[a]})tris({LIG_NAME[e]}){METAL_NAME[metal]} Trigonal-Bipyramidal Complex",
                    metal, "trigonal_bipyramidal", [a, a, e, e, e], palette=pal,
                    tags=["coordination", "trigonal_bipyramidal", METAL_NAME[metal], LIG_NAME[a], LIG_NAME[e]],
                    ontology=["CHEBI:33559", "trigonal_bipyramidal_complex"],
                ):
                    tbp_added += 1

    # --- 1E. Metalloporphyrins & Metallochlorins (~120) ---
    porph_metals = [
        ("Fe", "terracotta", "Heme / Iron"), ("Mg", "sage_teal", "Chlorophyll-Core / Magnesium"),
        ("Co", "slate_blue", "Cobalamin-Core / Cobalt"), ("Zn", "dusty_plum", "Zinc"),
        ("Mn", "muted_ochre", "Manganese"), ("Cu", "terracotta", "Copper"),
        ("Ni", "sage_teal", "Nickel"), ("Ru", "dusty_plum", "Ruthenium"),
        ("Pt", "dusty_plum", "Platinum"), ("Pd", "sage_teal", "Palladium"),
        ("Cr", "sage_teal", "Chromium"), ("V", "slate_blue", "Vanadium"),
        ("Rh", "slate_blue", "Rhodium"), ("Ir", "slate_blue", "Iridium"),
        ("Os", "lab_graphite", "Osmium"), ("Al", "lab_graphite", "Aluminum"),
        ("Ga", "lab_graphite", "Gallium"), ("Sn", "lab_graphite", "Tin"),
        ("Ti", "lab_graphite", "Titanium"), ("Mo", "muted_ochre", "Molybdenum"),
    ]
    porph_patterns: List[Tuple[str, str, List[str]]] = [
        ("unsub", "Unsubstituted Porphyrin", ["", "", "", ""]),
        ("tetra_methyl", "Tetramethyl Porphyrin", ["C", "C", "C", "C"]),
        ("heme_like_ccoo", "Heme-Type Carboxylato-Alkyl Porphyrin", ["C", "C", "O", "O"]),
        ("chlorin_like_coco", "Chlorin-Type Oxo-Alkyl Macrocycle", ["C", "O", "C", "O"]),
        ("tetra_fluoro", "Tetrafluoro Porphyrin", ["F", "F", "F", "F"]),
        ("tetra_chloro", "Tetrachloro Porphyrin", ["Cl", "Cl", "Cl", "Cl"]),
        ("tetra_bromo", "Tetrabromo Porphyrin", ["Br", "Br", "Br", "Br"]),
        ("tetra_amino", "Tetraamino Porphyrin", ["N", "N", "N", "N"]),
        ("tetra_thio", "Tetrathio Porphyrin", ["S", "S", "S", "S"]),
        ("trans_no", "trans-Diamino-Dioxo Porphyrin", ["N", "O", "N", "O"]),
        ("cis_fs", "cis-Difluoro-Dithio Porphyrin", ["F", "F", "S", "S"]),
        ("tetra_phospho", "Tetraphosphono Porphyrin", ["P", "P", "P", "P"]),
    ]
    porph_added = 0
    porph_target = 120
    for metal, pal, m_label in porph_metals:
        for pat_slug, pat_name, ligs in porph_patterns:
            if porph_added >= porph_target:
                break
            if reg.add_coordination(
                pillar,
                f"porphyrin_{metal.lower()}_{pat_slug}",
                f"{m_label} {pat_name}",
                metal, "porphyrin", ligs, palette=pal,
                tags=["porphyrin", "metalloporphyrin", "bioinorganic", METAL_NAME[metal]],
                ontology=["CHEBI:25213", "metalloporphyrin"],
            ):
                porph_added += 1

    # --- 1F. Iron-Sulfur & Heterometallic Sulfido Clusters (~80, or fill remainder of Pillar 1) ---
    fes_metals = [
        ("Fe", "terracotta"), ("Co", "slate_blue"), ("Ni", "sage_teal"),
        ("Mn", "muted_ochre"), ("Mo", "muted_ochre"), ("V", "slate_blue"),
        ("W", "lab_graphite"), ("Ru", "dusty_plum"), ("Cu", "terracotta"),
        ("Zn", "dusty_plum"),
    ]
    fes_lig_sets: List[Tuple[str, str, List[str]]] = [
        ("cys4_ferredoxin", "Ferredoxin Tetrathiolate (Cys4)", ["S", "S", "S", "S"]),
        ("rieske_cys2his2", "Rieske Bis(histidinyl)dithiolate (Cys2His2)", ["N", "N", "S", "S"]),
        ("mitoneet_cys3his", "MitoNEET-Type (Cys3His)", ["N", "S", "S", "S"]),
        ("aconitase_cys3oh2", "Aconitase-Type (Cys3-Aqua)", ["S", "S", "S", "O"]),
        ("tetrachloro", "Tetrachloro Synthetic Cluster", ["Cl", "Cl", "Cl", "Cl"]),
        ("tetrabromo", "Tetrabromo Synthetic Cluster", ["Br", "Br", "Br", "Br"]),
        ("tetraiodo", "Tetraiodo Synthetic Cluster", ["I", "I", "I", "I"]),
        ("tetraphosphine", "Tetraphosphine Synthetic Cluster", ["P", "P", "P", "P"]),
        ("tetraselenolate", "Tetraselenolate Cluster", ["Se", "Se", "Se", "Se"]),
        ("tetraalkoxo", "Tetraalkoxo Cluster", ["O", "O", "O", "O"]),
        ("dithioldichloro", "Dithiolato-Dichloro Mixed Cluster", ["S", "S", "Cl", "Cl"]),
        ("dithioldiphosphine", "Dithiolato-Diphosphine Mixed Cluster", ["S", "S", "P", "P"]),
    ]
    for geom, g_tag in (("fe_s_2", "2m_2s"), ("fe_s_4", "4m_4s")):
        for metal, pal in fes_metals:
            for l_slug, l_name, ligs in fes_lig_sets:
                if remaining() <= 0:
                    return
                reg.add_coordination(
                    pillar,
                    f"cluster_{g_tag}_{metal.lower()}_{l_slug}",
                    f"[{g_tag.upper().replace('M', metal)}] {METAL_NAME[metal].title()}-Sulfur {l_name}",
                    metal, geom, ligs, palette=pal,
                    tags=["iron_sulfur_cluster", "bioinorganic", "cluster", METAL_NAME[metal]],
                    ontology=["CHEBI:30408", "iron_sulfur_cluster"],
                )


# ===========================================================================
# PILLAR 2: Biomedical, Hydrogel & Materials Polymer Repeat Units (~1,400 icons)
# ===========================================================================

def build_pillar_2_polymers(reg: ShardRegistry, target: int = 1400) -> None:
    pillar = "p2_polymers"
    start = len(reg.records)

    def remaining() -> int:
        return target - (len(reg.records) - start)

    # --- 2A. Landmark Biodegradable, Hydrogel, Conducting & Fluoropolymers ---
    landmarks: List[Tuple[str, str, str, str, List[str]]] = [
        # Polyesters & polycarbonates
        ("pla_polylactic_acid", "Poly(lactic acid) (PLA) Repeat Unit", "CC(O)C(=O)OC", "sage_teal", ["polyester", "biodegradable", "pla"]),
        ("pga_polyglycolic_acid", "Poly(glycolic acid) (PGA) Repeat Unit", "OCC(=O)OC", "sage_teal", ["polyester", "biodegradable", "pga"]),
        ("plga_copolymer_1_1", "Poly(lactic-co-glycolic acid) (PLGA) Repeat Unit", "CC(O)C(=O)OCC(=O)OC", "sage_teal", ["polyester", "biodegradable", "plga"]),
        ("pcl_polycaprolactone", "Poly(epsilon-caprolactone) (PCL) Repeat Unit", "OCCCCCC(=O)OC", "sage_teal", ["polyester", "biodegradable", "pcl"]),
        ("phb_polyhydroxybutyrate", "Poly(3-hydroxybutyrate) (PHB) Repeat Unit", "CC(O)CC(=O)OC", "sage_teal", ["polyester", "biodegradable", "phb"]),
        ("phv_polyhydroxyvalerate", "Poly(3-hydroxyvalerate) (PHV) Repeat Unit", "CCC(O)CC(=O)OC", "sage_teal", ["polyester", "biodegradable", "phv"]),
        ("p4hb_poly4hydroxybutyrate", "Poly(4-hydroxybutyrate) (P4HB) Repeat Unit", "OCCCC(=O)OC", "sage_teal", ["polyester", "biodegradable"]),
        ("pdo_polydioxanone", "Poly(p-dioxanone) (PDO) Repeat Unit", "OCCOCC(=O)OC", "sage_teal", ["polyester", "biodegradable", "suture"]),
        ("ptmc_polytrimethylene_carbonate", "Poly(trimethylene carbonate) (PTMC) Repeat Unit", "OCCCOC(=O)OC", "sage_teal", ["polycarbonate", "biodegradable"]),
        ("ppc_polypropylene_carbonate", "Poly(propylene carbonate) (PPC) Repeat Unit", "CC(O)COC(=O)OC", "sage_teal", ["polycarbonate", "biodegradable"]),
        ("pec_polyethylene_carbonate", "Poly(ethylene carbonate) (PEC) Repeat Unit", "OCCOC(=O)OC", "sage_teal", ["polycarbonate", "biodegradable"]),
        ("pet_polyethylene_terephthalate", "Poly(ethylene terephthalate) (PET) Repeat Unit", "OCCOC(=O)c1ccc(C(=O)OC)cc1", "slate_blue", ["polyester", "aromatic"]),
        ("pbt_polybutylene_terephthalate", "Poly(butylene terephthalate) (PBT) Repeat Unit", "OCCCCOC(=O)c1ccc(C(=O)OC)cc1", "slate_blue", ["polyester", "aromatic"]),
        ("pbs_polybutylene_succinate", "Poly(butylene succinate) (PBS) Repeat Unit", "OCCCCOC(=O)CCC(=O)OC", "sage_teal", ["polyester", "biodegradable"]),
        ("bisphenol_a_polycarbonate", "Bisphenol A Polycarbonate Repeat Unit", "CC(C)(c1ccc(OC(=O)OC)cc1)c1ccc(O)cc1", "slate_blue", ["polycarbonate", "engineering_polymer"]),
        ("pgs_polyglycerol_sebacate", "Poly(glycerol sebacate) (PGS) Repeat Unit", "OCC(O)COC(=O)CCCCCCCC(=O)OC", "sage_teal", ["polyester", "elastomer", "biodegradable"]),
        # Polyethers
        ("peg_polyethylene_glycol", "Poly(ethylene glycol) (PEG / PEO) Repeat Unit", "COCCOC", "slate_blue", ["polyether", "peg", "hydrophilic"]),
        ("ppg_polypropylene_glycol", "Poly(propylene glycol) (PPG) Repeat Unit", "CC(OC)COC", "slate_blue", ["polyether", "ppg"]),
        ("ptmg_polytetramethylene_glycol", "Poly(tetramethylene glycol) (PTMG) Repeat Unit", "COCCCCOC", "slate_blue", ["polyether", "ptmg"]),
        ("poloxamer_peo_ppo_block", "Poloxamer (PEO-PPO Block Copolymer) Repeat Unit", "COCCOCC(C)OC", "slate_blue", ["polyether", "poloxamer", "surfactant"]),
        ("polyoxymethylene_pom", "Poly(oxymethylene) (POM) Repeat Unit", "COCOC", "lab_graphite", ["polyacetal", "engineering_polymer"]),
        ("peek_polyether_ether_ketone", "Poly(ether ether ketone) (PEEK) Repeat Unit", "COc1ccc(Oc2ccc(C(=O)c3ccc(OC)cc3)cc2)cc1", "lab_graphite", ["polyether", "peek", "high_temp"]),
        ("pes_polyether_sulfone", "Poly(ether sulfone) (PES) Repeat Unit", "COc1ccc(S(=O)(=O)c2ccc(OC)cc2)cc1", "lab_graphite", ["polysulfone", "membrane"]),
        # Polyacrylates, polymethacrylates, hydrogels, zwitterionic
        ("paa_polyacrylic_acid", "Poly(acrylic acid) (PAA) Repeat Unit", "CCC(C)C(=O)O", "terracotta", ["polyacrylate", "hydrogel", "polyelectrolyte"]),
        ("pma_polymethyl_acrylate", "Poly(methyl acrylate) (PMA) Repeat Unit", "CCC(C)C(=O)OC", "slate_blue", ["polyacrylate"]),
        ("pmma_polymethyl_methacrylate", "Poly(methyl methacrylate) (PMMA) Repeat Unit", "CCC(C)(C)C(=O)OC", "slate_blue", ["polymethacrylate", "pmma"]),
        ("phema_polyhydroxyethyl_methacrylate", "Poly(2-hydroxyethyl methacrylate) (PHEMA) Repeat Unit", "CCC(C)(C)C(=O)OCCO", "sage_teal", ["polymethacrylate", "hydrogel", "phema"]),
        ("phpma_polyhydroxypropyl_methacrylate", "Poly(N-(2-hydroxypropyl)methacrylamide) (PHPMA) Repeat Unit", "CCC(C)(C)C(=O)NCC(C)O", "sage_teal", ["polymethacrylamide", "drug_delivery"]),
        ("pegma_oligo_eg_methacrylate", "Poly(ethylene glycol methacrylate) (PEGMA) Repeat Unit", "CCC(C)(C)C(=O)OCCOCCOC", "sage_teal", ["polymethacrylate", "antifouling"]),
        ("pegda_diacrylate_crosslinker", "Poly(ethylene glycol) Diacrylate (PEGDA) Repeat Unit", "C=CC(=O)OCCOCCOC(=O)C=C", "sage_teal", ["hydrogel", "crosslinker", "pegda"]),
        ("pdmaema_cationic_methacrylate", "Poly(2-(dimethylamino)ethyl methacrylate) (PDMAEMA) Repeat Unit", "CCC(C)(C)C(=O)OCCN(C)C", "dusty_plum", ["polymethacrylate", "cationic", "gene_delivery"]),
        ("pnipam_thermoresponsive_hydrogel", "Poly(N-isopropylacrylamide) (PNIPAM) Repeat Unit", "CCC(C)C(=O)NC(C)C", "sage_teal", ["polyacrylamide", "thermoresponsive", "hydrogel"]),
        ("paam_polyacrylamide", "Polyacrylamide (PAAm) Repeat Unit", "CCC(C)C(=O)N", "slate_blue", ["polyacrylamide", "hydrogel", "electrophoresis"]),
        ("psbma_sulfobetaine_zwitterionic", "Poly(sulfobetaine methacrylate) (PSBMA) Repeat Unit", "CCC(C)(C)C(=O)OCC[N+](C)(C)CCCS(=O)(=O)[O-]", "dusty_plum", ["zwitterionic", "antifouling", "hydrogel"]),
        ("pcbma_carboxybetaine_zwitterionic", "Poly(carboxybetaine methacrylate) (PCBMA) Repeat Unit", "CCC(C)(C)C(=O)OCC[N+](C)(C)CC(=O)[O-]", "dusty_plum", ["zwitterionic", "antifouling", "hydrogel"]),
        ("pmpc_phosphorylcholine_polymer", "Poly(2-methacryloyloxyethyl phosphorylcholine) (PMPC) Repeat Unit", "CCC(C)(C)C(=O)OCCOP(=O)([O-])OCC[N+](C)(C)C", "dusty_plum", ["zwitterionic", "biomimetic", "hydrogel"]),
        # Polyamides, polypeptides, polypeptoids
        ("poly_l_lysine_repeat", "Poly-L-lysine (PLL) Polypeptide Repeat Unit", "CC(=O)NC(CCCCN)C(=O)NC", "dusty_plum", ["polypeptide", "cationic", "biomaterial"]),
        ("poly_l_glutamate_repeat", "Poly-L-glutamic Acid (PGA-pep) Repeat Unit", "CC(=O)NC(CCC(=O)O)C(=O)NC", "terracotta", ["polypeptide", "anionic", "biomaterial"]),
        ("poly_l_aspartate_repeat", "Poly-L-aspartic Acid Repeat Unit", "CC(=O)NC(CC(=O)O)C(=O)NC", "terracotta", ["polypeptide", "anionic", "biomaterial"]),
        ("poly_l_arginine_repeat", "Poly-L-arginine Repeat Unit", "CC(=O)NC(CCCNC(=N)N)C(=O)NC", "dusty_plum", ["polypeptide", "cell_penetrating"]),
        ("poly_sarcosine_peptoid", "Poly(sarcosine) Polypeptoid Repeat Unit", "CC(=O)N(C)CC(=O)N(C)C", "slate_blue", ["polypeptoid", "stealth_polymer"]),
        ("polyamide_6_repeat", "Polyamide 6 (Poly(epsilon-caprolactam)) Repeat Unit", "CNCCCCCC(=O)NC", "slate_blue", ["polyamide", "aliphatic"]),
        ("polyamide_6_6_repeat", "Polyamide 6,6 (Poly(hexamethylene adipamide)) Repeat Unit", "CNCCCCCCNC(=O)CCCCC(=O)NC", "slate_blue", ["polyamide", "aliphatic"]),
        ("poly_p_phenylene_terephthalamide", "Poly(p-phenylene terephthalamide) Aramid Repeat Unit", "CNc1ccc(NC(=O)c2ccc(C(=O)NC)cc2)cc1", "muted_ochre", ["aramid", "polyamide", "high_strength"]),
        ("poly_2_ethyl_2_oxazoline", "Poly(2-ethyl-2-oxazoline) (PEtOx) Repeat Unit", "CCN(C(=O)CC)CC", "slate_blue", ["polyoxazoline", "stealth_polymer"]),
        # Polysaccharides & biopolymers
        ("cellulose_beta14_glucan", "Cellulose (beta-1,4-D-Glucopyranose) Repeat Unit", "COC1OC(CO)C(O)C(O)C1O", "sage_teal", ["polysaccharide", "cellulose", "biopolymer"]),
        ("chitosan_glucosamine_repeat", "Chitosan (beta-1,4-D-Glucosamine) Repeat Unit", "COC1OC(CO)C(O)C(O)C1N", "sage_teal", ["polysaccharide", "chitosan", "hydrogel"]),
        ("chitin_glcnac_repeat", "Chitin (N-Acetyl-D-glucosamine) Repeat Unit", "COC1OC(CO)C(O)C(O)C1NC(=O)C", "sage_teal", ["polysaccharide", "chitin", "biopolymer"]),
        ("alginate_mannuronate_repeat", "Alginic Acid (beta-D-Mannuronate) Repeat Unit", "COC1OC(C(=O)O)C(O)C(O)C1O", "sage_teal", ["polysaccharide", "alginate", "hydrogel"]),
        ("dextran_alpha16_glucan", "Dextran (alpha-1,6-D-Glucopyranose) Repeat Unit", "COCC1OC(OC)C(O)C(O)C1O", "sage_teal", ["polysaccharide", "dextran", "biopolymer"]),
        ("gelma_methacrylamide_lysine", "Gelatin Methacryloyl (GelMA) Methacrylamide-Lysine Motif", "C=C(C)C(=O)NCCCCC(NC(=O)C)C(=O)NC", "terracotta", ["hydrogel", "gelma", "bioprinting"]),
        # Conducting & bioelectronic polymers
        ("pedot_repeat", "Poly(3,4-ethylenedioxythiophene) (PEDOT) Repeat Unit", "Cc1sc(C)c2OCCOc12", "dusty_plum", ["conducting_polymer", "pedot", "bioelectronics"]),
        ("prodot_repeat", "Poly(3,4-propylenedioxythiophene) (ProDOT) Repeat Unit", "Cc1sc(C)c2OCCCOc12", "dusty_plum", ["conducting_polymer", "prodot", "bioelectronics"]),
        ("ppy_polypyrrole", "Polypyrrole (PPy) Conducting Repeat Unit", "Cc1[nH]c(C)cc1", "slate_blue", ["conducting_polymer", "polypyrrole"]),
        ("pani_leucoemeraldine", "Polyaniline (PANI) Benzenoid Repeat Unit", "CNc1ccc(Nc2ccc(NC)cc2)cc1", "slate_blue", ["conducting_polymer", "polyaniline"]),
        ("p3ht_poly3hexylthiophene", "Poly(3-hexylthiophene) (P3HT) Repeat Unit", "CCCCCCc1cc(C)sc1C", "muted_ochre", ["conducting_polymer", "organic_semiconductor", "p3ht"]),
        ("ppv_polyphenylene_vinylene", "Poly(p-phenylene vinylene) (PPV) Repeat Unit", "C=Cc1ccc(C=C)cc1", "muted_ochre", ["conducting_polymer", "oled", "ppv"]),
        ("polyfluorene_99_dimethyl", "Poly(9,9-dimethylfluorene) Repeat Unit", "CC1(C)c2ccccc2-c2ccccc21", "muted_ochre", ["conducting_polymer", "polyfluorene"]),
        ("polycarbazole_n_methyl", "Poly(N-methylcarbazole) Repeat Unit", "Cn1c2ccccc2c2ccccc21", "dusty_plum", ["conducting_polymer", "polycarbazole"]),
        # Fluoropolymers, silicones & inorganic-backbone polymers
        ("polytetrafluoroethylene_ptfe", "Polytetrafluoroethylene (PTFE) Repeat Unit", "CC(F)(F)C(F)(F)C", "sage_teal", ["fluoropolymer", "ptfe"]),
        ("polyvinylidene_fluoride_pvdf", "Poly(vinylidene fluoride) (PVDF) Repeat Unit", "CCC(F)(F)CC(F)(F)C", "sage_teal", ["fluoropolymer", "piezoelectric", "pvdf"]),
        ("perfluorosulfonic_acid_polymer", "Perfluorosulfonic Acid Ion-Exchange Polymer Repeat Unit", "CC(F)(F)C(F)(OCC(F)(F)S(=O)(=O)O)C", "terracotta", ["fluoropolymer", "ionomer", "fuel_cell"]),
        ("pdms_polydimethylsiloxane", "Polydimethylsiloxane (PDMS) Silicone Repeat Unit", "CO[Si](C)(C)O[Si](C)(C)OC", "lab_graphite", ["silicone", "pdms", "microfluidics"]),
        ("pdps_polydiphenylsiloxane", "Polydiphenylsiloxane (PDPS) Silicone Repeat Unit", "CO[Si](c1ccccc1)(c1ccccc1)OC", "lab_graphite", ["silicone", "high_temp"]),
        ("polydichlorophosphazene", "Polydichlorophosphazene Inorganic Polymer Repeat Unit", "CP(Cl)(Cl)=NP(Cl)(Cl)=NC", "dusty_plum", ["polyphosphazene", "inorganic_polymer"]),
        ("poly_bis_trifluoroethoxy_phosphazene", "Poly(bis(2,2,2-trifluoroethoxy)phosphazene) Repeat Unit", "CN=P(OCC(F)(F)F)(OCC(F)(F)F)C", "dusty_plum", ["polyphosphazene", "biocompatible"]),
        ("polystyrene_repeat", "Polystyrene (PS) Repeat Unit", "CCC(C)c1ccccc1", "slate_blue", ["vinyl_polymer", "polystyrene"]),
        ("pvp_polyvinylpyrrolidone", "Poly(N-vinylpyrrolidone) (PVP) Repeat Unit", "CCC(C)N1CCCC1=O", "slate_blue", ["vinyl_polymer", "hydrophilic", "pvp"]),
        ("polynorbornene_romp", "Polynorbornene ROMP Repeat Unit", "CC=CC1CCC(C=C)C1", "muted_ochre", ["romp", "polynorbornene"]),
    ]
    for slug, title, smi, pal, tags in landmarks:
        reg.add_smiles(
            pillar, f"poly_{slug}", title, smi,
            palette=pal, tags=["polymer", "repeat_unit", *tags],
            ontology=["CHEBI:60027", "polymer_repeat_unit"],
            polymer_brackets=True,
        )

    # --- 2B. Combinatorial Biodegradable Polyesters & Polycarbonates (~220) ---
    # Alpha-substituted hydroxyacids & lactones: -O-CH(R)-(CH2)m-C(=O)-
    r_subs_ester = [
        ("me", "Methyl", "C"), ("et", "Ethyl", "CC"), ("pr", "Propyl", "CCC"),
        ("ipr", "Isopropyl", "C(C)C"), ("bu", "Butyl", "CCCC"), ("ibu", "Isobutyl", "CC(C)C"),
        ("hex", "Hexyl", "CCCCCC"), ("ph", "Phenyl", "c1ccccc1"), ("bn", "Benzyl", "Cc1ccccc1"),
        ("allyl", "Allyl", "CC=C"), ("propargyl", "Propargyl", "CC#C"),
        ("ch2oh", "Hydroxymethyl", "CO"), ("ch2cooh", "Carboxymethyl", "CC(=O)O"),
        ("ch2nh2", "Aminomethyl", "CN"), ("ch2cl", "Chloromethyl", "CCl"),
        ("cf3", "Trifluoromethyl", "C(F)(F)F"), ("ch2ome", "Methoxymethyl", "COC"),
        ("ch2sh", "Mercaptomethyl", "CS"), ("ch2cn", "Cyanomethyl", "CC#N"),
        ("ch2n3", "Azidomethyl", "CN=[N+]=[N-]"),
    ]
    for m_len, m_name in [(0, "glycolate"), (1, "3_hydroxypropionate"), (2, "4_hydroxybutyrate"), (3, "5_hydroxyvalerate"), (4, "6_hydroxycaproate")]:
        sp = "C" * m_len
        for rs, rn, r_smi in r_subs_ester:
            if remaining() <= 0:
                return
            smi = f"OC({r_smi}){sp}C(=O)OC"
            reg.add_smiles(
                pillar, f"poly_ester_{rn.lower()}_{m_name}",
                f"Poly(alpha-{rn} {m_name.replace('_', '-')} Ester) Repeat Unit",
                smi, palette="sage_teal",
                tags=["polymer", "polyester", "biodegradable", rn.lower()],
                ontology=["CHEBI:60027", "polyester"], polymer_brackets=True,
            )

    # Poly(diol-diacid) polyesters & polycarbonates
    diols = [
        ("ethylene", "CC"), ("propylene", "CCC"), ("butylene", "CCCC"),
        ("pentylene", "CCCCC"), ("hexylene", "CCCCCC"), ("octylene", "CCCCCCCC"),
        ("diethylene_glycol", "CCOCC"), ("cyclohexanedimethanol", "CC1CCC(C)CC1"),
    ]
    diacids = [
        ("oxalate", ""), ("malonate", "C"), ("succinate", "CC"), ("glutarate", "CCC"),
        ("adipate", "CCCC"), ("pimelate", "CCCCC"), ("suberate", "CCCCCC"),
        ("azelate", "CCCCCCC"), ("sebacate", "CCCCCCCC"), ("fumarate", "C=C"),
        ("terephthalate", "c1ccc(cc1)"), ("isophthalate", "c1cccc(c1)"),
        ("furandicarboxylate", "c1ccc(o1)"), ("pyridinedicarboxylate", "c1ccncc1"),
    ]
    for dn, d_smi in diols:
        for an, a_smi in diacids:
            if remaining() <= 0:
                return
            if a_smi.startswith("c"):
                # Clean aromatic diacid attachment
                if an == "terephthalate":
                    smi = f"O{d_smi}OC(=O)c1ccc(C(=O)OC)cc1"
                elif an == "isophthalate":
                    smi = f"O{d_smi}OC(=O)c1cccc(C(=O)OC)c1"
                elif an == "furandicarboxylate":
                    smi = f"O{d_smi}OC(=O)c1ccc(C(=O)OC)o1"
                else:
                    smi = f"O{d_smi}OC(=O)c1ccc(C(=O)OC)nc1"
            else:
                smi = f"O{d_smi}OC(=O){a_smi}C(=O)OC"
            reg.add_smiles(
                pillar, f"poly_{dn}_{an}",
                f"Poly({dn.replace('_', ' ')} {an}) Repeat Unit",
                smi, palette="sage_teal" if not a_smi.startswith("c") else "slate_blue",
                tags=["polymer", "polyester", dn, an],
                ontology=["CHEBI:60027", "polyester"], polymer_brackets=True,
            )

    # --- 2C. Polyacrylates, Polymethacrylates, Polyacrylamides & Hydrogels (~340) ---
    ester_groups = [
        ("ethyl", "CC"), ("propyl", "CCC"), ("isopropyl", "C(C)C"), ("butyl", "CCCC"),
        ("isobutyl", "CC(C)C"), ("tert_butyl", "C(C)(C)C"), ("pentyl", "CCCCC"),
        ("hexyl", "CCCCCC"), ("2_ethylhexyl", "CC(CC)CCCC"), ("cyclohexyl", "C1CCCCC1"),
        ("phenyl", "c1ccccc1"), ("benzyl", "Cc1ccccc1"), ("furfuryl", "Cc1ccco1"),
        ("tetrahydrofurfuryl", "CC1CCCO1"), ("glycidyl", "CC1CO1"),
        ("2_hydroxypropyl", "CC(C)O"), ("3_hydroxypropyl", "CCCO"), ("4_hydroxybutyl", "CCCCO"),
        ("2_methoxyethyl", "CCOC"), ("2_ethoxyethyl", "CCOCC"), ("deg_methyl", "CCOCCOC"),
        ("teg_methyl", "CCOCCOCCOC"), ("2_trifluoroethyl", "CC(F)(F)F"),
        ("hexafluoroisopropyl", "C(C(F)(F)F)C(F)(F)F"), ("pentafluoropropyl", "CC(F)(F)C(F)(F)F"),
        ("2_chloroethyl", "CCCl"), ("2_bromoethyl", "CCBr"), ("2_cyanoethyl", "CCC#N"),
        ("2_aminoethyl", "CCN"), ("2_diethylaminoethyl", "CCN(CC)CC"),
        ("3_dimethylaminopropyl", "CCCN(C)C"), ("2_morpholinoethyl", "CCN1CCOCC1"),
        ("2_piperidinoethyl", "CCN1CCCCC1"), ("2_pyrrolidinoethyl", "CCN1CCCC1"),
        ("2_trimethylammonioethyl", "CC[N+](C)(C)C"), ("2_sulfoethyl", "CCS(=O)(=O)O"),
        ("3_sulfopropyl", "CCCS(=O)(=O)O"), ("2_phosphonoethyl", "CCP(=O)(O)O"),
        ("allyl", "CC=C"), ("propargyl", "CC#C"), ("2_azidoethyl", "CCN=[N+]=[N-]"),
        ("dopamine_catechol", "CCc1ccc(O)c(O)c1"), ("boronic_benzyl", "Cc1ccc(B(O)O)cc1"),
        ("coumarin_ethyl", "CCc1ccc2oc(=O)ccc2c1"), ("pyrenylmethyl", "Cc1ccc2ccc3cccc4ccc1c2c34"),
    ]
    for gn, g_smi in ester_groups:
        # Polyacrylate
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, f"poly_{gn}_acrylate",
            f"Poly({gn.replace('_', '-')} acrylate) Repeat Unit",
            f"CCC(C)C(=O)O{g_smi}", palette="slate_blue",
            tags=["polymer", "polyacrylate", gn],
            ontology=["CHEBI:60027", "polyacrylate"], polymer_brackets=True,
        )
        # Polymethacrylate
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, f"poly_{gn}_methacrylate",
            f"Poly({gn.replace('_', '-')} methacrylate) Repeat Unit",
            f"CCC(C)(C)C(=O)O{g_smi}", palette="sage_teal",
            tags=["polymer", "polymethacrylate", gn],
            ontology=["CHEBI:60027", "polymethacrylate"], polymer_brackets=True,
        )
        # Polyacrylamide
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, f"poly_n_{gn}_acrylamide",
            f"Poly(N-{gn.replace('_', '-')}acrylamide) Repeat Unit",
            f"CCC(C)C(=O)N{g_smi}", palette="dusty_plum",
            tags=["polymer", "polyacrylamide", "hydrogel", gn],
            ontology=["CHEBI:60027", "polyacrylamide"], polymer_brackets=True,
        )
        # Polymethacrylamide
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, f"poly_n_{gn}_methacrylamide",
            f"Poly(N-{gn.replace('_', '-')}methacrylamide) Repeat Unit",
            f"CCC(C)(C)C(=O)N{g_smi}", palette="terracotta",
            tags=["polymer", "polymethacrylamide", "hydrogel", gn],
            ontology=["CHEBI:60027", "polymethacrylamide"], polymer_brackets=True,
        )

    # --- 2D. Polyethers, Glycidyl Ethers, Polypeptoids, Polyoxazolines & Polyamides (~260) ---
    glycidyl_r = [
        ("methyl", "C"), ("ethyl", "CC"), ("propyl", "CCC"), ("isopropyl", "C(C)C"),
        ("butyl", "CCCC"), ("hexyl", "CCCCCC"), ("octyl", "CCCCCCCC"),
        ("allyl", "CC=C"), ("propargyl", "CC#C"), ("phenyl", "c1ccccc1"),
        ("benzyl", "Cc1ccccc1"), ("2_methoxyethyl", "CCOC"), ("ethoxyethyl", "CCOCC"),
        ("trifluoroethyl", "CC(F)(F)F"), ("2_hydroxyethyl", "CCO"), ("2_aminoethyl", "CCN"),
        ("2_dimethylaminoethyl", "CCN(C)C"), ("carboxymethyl", "CC(=O)O"),
        ("sulfopropyl", "CCCS(=O)(=O)O"), ("azidoethyl", "CCN=[N+]=[N-]"),
    ]
    for rn, r_smi in glycidyl_r:
        if remaining() <= 0:
            return
        # Poly(alkyl glycidyl ether)
        reg.add_smiles(
            pillar, f"poly_{rn}_glycidyl_ether",
            f"Poly({rn.replace('_', ' ')} glycidyl ether) Repeat Unit",
            f"COCC(CO{r_smi})OC", palette="slate_blue",
            tags=["polymer", "polyether", "glycidyl_ether", rn],
            ontology=["CHEBI:60027", "polyether"], polymer_brackets=True,
        )
        # N-substituted polypeptoid
        reg.add_smiles(
            pillar, f"polypeptoid_n_{rn}_glycine",
            f"Poly(N-{rn.replace('_', '-')}glycine) Polypeptoid Repeat Unit",
            f"CC(=O)N({r_smi})CC(=O)NC", palette="dusty_plum",
            tags=["polymer", "polypeptoid", "biomimetic", rn],
            ontology=["CHEBI:60027", "polypeptoid"], polymer_brackets=True,
        )
        # Poly(2-substituted-2-oxazoline)
        reg.add_smiles(
            pillar, f"poly_2_{rn}_oxazoline",
            f"Poly(2-{rn.replace('_', '-')}-2-oxazoline) Repeat Unit",
            f"CN(C(=O){r_smi})CCN(C)C", palette="sage_teal",
            tags=["polymer", "polyoxazoline", "stealth_polymer", rn],
            ontology=["CHEBI:60027", "polyoxazoline"], polymer_brackets=True,
        )

    # Polypeptides (20 canonical & non-canonical amino acid homopolymers)
    aa_sidechains = [
        ("glycine", ""), ("alanine", "C"), ("valine", "C(C)C"), ("leucine", "CC(C)C"),
        ("isoleucine", "C(C)CC"), ("serine", "CO"), ("threonine", "C(C)O"),
        ("cysteine", "CS"), ("methionine", "CCSC"), ("asparagine", "CC(=O)N"),
        ("glutamine", "CCC(=O)N"), ("phenylalanine", "Cc1ccccc1"),
        ("tyrosine", "Cc1ccc(O)cc1"), ("tryptophan", "Cc1c[nH]c2ccccc12"),
        ("histidine", "Cc1c[nH]cn1"), ("ornithine", "CCCN"), ("diaminobutyrate", "CCN"),
        ("selenocysteine", "C[Se]"), ("norleucine", "CCCC"), ("propargylglycine", "CC#C"),
        ("azidolysine", "CCCCN=[N+]=[N-]"), ("phosphoserine", "COP(=O)(O)O"),
    ]
    for aan, sc in aa_sidechains:
        if remaining() <= 0:
            return
        smi = f"CC(=O)NC({sc})C(=O)NC" if sc else "CC(=O)NCC(=O)NC"
        reg.add_smiles(
            pillar, f"polypeptide_poly_{aan}",
            f"Poly-L-{aan.replace('_', ' ')} Polypeptide Repeat Unit",
            smi, palette="dusty_plum",
            tags=["polymer", "polypeptide", "biomaterial", aan],
            ontology=["CHEBI:60027", "polypeptide"], polymer_brackets=True,
        )

    # Aliphatic & aromatic polyamides + polyurethanes
    diamines = [
        ("ethylenediamine", "CC"), ("propylenediamine", "CCC"), ("butylenediamine", "CCCC"),
        ("hexamethylenediamine", "CCCCCC"), ("octamethylenediamine", "CCCCCCCC"),
        ("p_phenylenediamine", "c1ccc(cc1)"), ("m_phenylenediamine", "c1cccc(c1)"),
        ("xylylenediamine", "Cc1ccc(C)cc1"),
    ]
    for dmn, dm_smi in diamines:
        for an, a_smi in diacids[:8]:
            if remaining() <= 0:
                return
            if dm_smi.startswith("c"):
                mid = "c1ccc(" if dmn == "p_phenylenediamine" else "c1cccc("
                tail = ")cc1" if dmn == "p_phenylenediamine" else ")c1"
                smi = f"CN{mid}NC(=O){a_smi}C(=O)NC{tail}"
            else:
                smi = f"CN{dm_smi}NC(=O){a_smi}C(=O)NC"
            reg.add_smiles(
                pillar, f"polyamide_{dmn}_{an}",
                f"Poly({dmn.replace('_', ' ')} {an}) Polyamide Repeat Unit",
                smi, palette="slate_blue",
                tags=["polymer", "polyamide", dmn, an],
                ontology=["CHEBI:60027", "polyamide"], polymer_brackets=True,
            )

    # --- 2E. Polysaccharides & Modified Hydrogel Glycosides (~90) ---
    glyco_mods = [
        ("6_o_methyl", "CO", "O", "O", "O"), ("6_o_carboxymethyl", "COCC(=O)O", "O", "O", "O"),
        ("6_o_hydroxyethyl", "COCCO", "O", "O", "O"), ("6_o_sulfate", "COS(=O)(=O)O", "O", "O", "O"),
        ("6_o_phosphate", "COP(=O)(O)O", "O", "O", "O"), ("6_o_methacryloyl", "COC(=O)C(=C)C", "O", "O", "O"),
        ("6_o_acryloyl", "COC(=O)C=C", "O", "O", "O"), ("6_deoxy_6_azido", "CN=[N+]=[N-]", "O", "O", "O"),
        ("6_deoxy_6_amino", "CN", "O", "O", "O"), ("6_deoxy_6_thiol", "CS", "O", "O", "O"),
        ("2_n_methacryloyl_chitosan", "CO", "O", "O", "NC(=O)C(=C)C"),
        ("2_n_acryloyl_chitosan", "CO", "O", "O", "NC(=O)C=C"),
        ("2_n_succinyl_chitosan", "CO", "O", "O", "NC(=O)CCC(=O)O"),
        ("2_n_trimethyl_chitosan", "CO", "O", "O", "[N+](C)(C)C"),
        ("2_n_carboxymethyl_chitosan", "CO", "O", "O", "NCC(=O)O"),
        ("2_n_propionyl_chitin", "CO", "O", "O", "NC(=O)CC"),
        ("2_n_butyryl_chitin", "CO", "O", "O", "NC(=O)CCC"),
        ("2_n_sulfate_heparin_like", "COS(=O)(=O)O", "O", "O", "NS(=O)(=O)O"),
        ("3_o_sulfate_glycosaminoglycan", "CO", "O", "OS(=O)(=O)O", "NC(=O)C"),
        ("4_o_sulfate_chondroitin_like", "CO", "OS(=O)(=O)O", "O", "NC(=O)C"),
        ("uronic_2_o_sulfate", "C(=O)O", "O", "O", "OS(=O)(=O)O"),
        ("uronic_methacrylamide", "C(=O)NCCNC(=O)C(=C)C", "O", "O", "O"),
        ("uronic_dopamine_amide", "C(=O)NCCc1ccc(O)c(O)c1", "O", "O", "O"),
        ("uronic_thiol_cysteamine", "C(=O)NCCS", "O", "O", "O"),
        ("uronic_propargyl_amide", "C(=O)NCC#C", "O", "O", "O"),
        ("uronic_azido_amide", "C(=O)NCCN=[N+]=[N-]", "O", "O", "O"),
    ]
    for mod_slug, c6, c4, c3, c2 in glyco_mods:
        if remaining() <= 0:
            return
        smi = f"COC1OC({c6})C({c4})C({c3})C1{c2}"
        reg.add_smiles(
            pillar, f"polysaccharide_{mod_slug}",
            f"Functionalized Polysaccharide ({mod_slug.replace('_', ' ').title()}) Repeat Unit",
            smi, palette="sage_teal",
            tags=["polymer", "polysaccharide", "hydrogel", mod_slug],
            ontology=["CHEBI:60027", "polysaccharide"], polymer_brackets=True,
        )

    # --- 2F. Conducting & Bioelectronic Polymers (~200) ---
    cond_sidechains = [
        ("methyl", "C"), ("ethyl", "CC"), ("butyl", "CCCC"), ("pentyl", "CCCCC"),
        ("octyl", "CCCCCCCC"), ("decyl", "CCCCCCCCCC"), ("2_ethylhexyl", "CC(CC)CCCC"),
        ("methoxy", "OC"), ("ethoxy", "OCC"), ("butoxy", "OCCCC"),
        ("teg_glycol", "OCCOCCOC"), ("fluoro", "F"), ("chloro", "Cl"), ("bromo", "Br"),
        ("cyano", "C#N"), ("trifluoromethyl", "C(F)(F)F"), ("carboxymethyl", "CC(=O)O"),
        ("sulfobutyl", "CCCCS(=O)(=O)O"), ("aminoethyl", "CCN"), ("phenyl", "c6ccccc6"),
    ]
    for sn, s_smi in cond_sidechains:
        if remaining() <= 0:
            return
        # 3-substituted polythiophene
        reg.add_smiles(
            pillar, f"poly_3_{sn}_thiophene",
            f"Poly(3-{sn.replace('_', '-')}thiophene) Conducting Repeat Unit",
            f"Cc1sc(C)cc1{s_smi}", palette="muted_ochre",
            tags=["polymer", "conducting_polymer", "polythiophene", sn],
            ontology=["CHEBI:60027", "conducting_polymer"], polymer_brackets=True,
        )
        # 3-substituted polypyrrole
        reg.add_smiles(
            pillar, f"poly_3_{sn}_pyrrole",
            f"Poly(3-{sn.replace('_', '-')}pyrrole) Conducting Repeat Unit",
            f"Cc1[nH]c(C)cc1{s_smi}", palette="slate_blue",
            tags=["polymer", "conducting_polymer", "polypyrrole", sn],
            ontology=["CHEBI:60027", "conducting_polymer"], polymer_brackets=True,
        )
        # 3-substituted polyfuran
        reg.add_smiles(
            pillar, f"poly_3_{sn}_furan",
            f"Poly(3-{sn.replace('_', '-')}furan) Conjugated Repeat Unit",
            f"Cc1oc(C)cc1{s_smi}", palette="terracotta",
            tags=["polymer", "conducting_polymer", "polyfuran", sn],
            ontology=["CHEBI:60027", "conducting_polymer"], polymer_brackets=True,
        )
        # 3-substituted polyselenophene
        reg.add_smiles(
            pillar, f"poly_3_{sn}_selenophene",
            f"Poly(3-{sn.replace('_', '-')}selenophene) Conjugated Repeat Unit",
            f"CC1=CC({s_smi})=C(C)[Se]1", palette="muted_ochre",
            tags=["polymer", "conducting_polymer", "polyselenophene", sn],
            ontology=["CHEBI:60027", "conducting_polymer"], polymer_brackets=True,
        )
        # Substituted PEDOT
        reg.add_smiles(
            pillar, f"pedot_{sn}_functionalized",
            f"{sn.replace('_', '-').title()}-Functionalized PEDOT Repeat Unit",
            f"Cc1sc(C)c2OCC({s_smi})Oc12", palette="dusty_plum",
            tags=["polymer", "conducting_polymer", "pedot", "bioelectronics", sn],
            ontology=["CHEBI:60027", "conducting_polymer"], polymer_brackets=True,
        )
        # Substituted PPV
        reg.add_smiles(
            pillar, f"ppv_2_{sn}_substituted",
            f"Poly(2-{sn.replace('_', '-')}-p-phenylene vinylene) Repeat Unit",
            f"C=Cc1ccc(C=C)c({s_smi})c1", palette="muted_ochre",
            tags=["polymer", "conducting_polymer", "ppv", sn],
            ontology=["CHEBI:60027", "conducting_polymer"], polymer_brackets=True,
        )
        # Substituted PANI
        reg.add_smiles(
            pillar, f"pani_2_{sn}_substituted",
            f"Poly(2-{sn.replace('_', '-')}aniline) Repeat Unit",
            f"CNc1ccc(NC)c({s_smi})c1", palette="slate_blue",
            tags=["polymer", "conducting_polymer", "polyaniline", sn],
            ontology=["CHEBI:60027", "conducting_polymer"], polymer_brackets=True,
        )

    # --- 2G. Silicones, Polyphosphazenes, Fluoropolymers, Styrenes & ROMP (~300) ---
    siloxane_r = [
        ("methyl", "C"), ("ethyl", "CC"), ("propyl", "CCC"), ("butyl", "CCCC"),
        ("hexyl", "CCCCCC"), ("octyl", "CCCCCCCC"), ("vinyl", "C=C"), ("allyl", "CC=C"),
        ("phenyl", "c1ccccc1"), ("benzyl", "Cc1ccccc1"), ("trifluoropropyl", "CCC(F)(F)F"),
        ("aminopropyl", "CCCN"), ("mercaptopropyl", "CCCS"), ("chloropropyl", "CCCCl"),
        ("glycidoxypropyl", "CCCOCC1CO1"), ("methacryloxypropyl", "CCCOC(=O)C(=C)C"),
        ("cyanopropyl", "CCCC#N"), ("hydroxypropyl", "CCCO"), ("methoxyethyl", "CCOC"),
        ("hydrido", "H"),
    ]
    for r1n, r1s in siloxane_r:
        for r2n, r2s in siloxane_r[:6]:
            if remaining() <= 0:
                return
            if r1s == "H" and r2s == "H":
                smi = "CO[SiH2]OC"
            elif r1s == "H":
                smi = f"CO[SiH]({r2s})OC"
            elif r2s == "H":
                smi = f"CO[SiH]({r1s})OC"
            else:
                smi = f"CO[Si]({r1s})({r2s})OC"
            reg.add_smiles(
                pillar, f"polysiloxane_{r1n}_{r2n}",
                f"Poly({r1n.replace('_', '-')}-{r2n.replace('_', '-')}siloxane) Repeat Unit",
                smi, palette="lab_graphite",
                tags=["polymer", "silicone", "polysiloxane", r1n, r2n],
                ontology=["CHEBI:60027", "polysiloxane"], polymer_brackets=True,
            )

    # Polyphosphazenes (inorganic P=N backbone)
    phosphazene_r = [
        ("methoxy", "OC"), ("ethoxy", "OCC"), ("propoxy", "OCCC"), ("butoxy", "OCCCC"),
        ("trifluoroethoxy", "OCC(F)(F)F"), ("pentafluoropropoxy", "OCC(F)(F)C(F)(F)F"),
        ("phenoxy", "Oc1ccccc1"), ("4_methylphenoxy", "Oc1ccc(C)cc1"),
        ("4_carboxyphenoxy", "Oc1ccc(C(=O)O)cc1"), ("4_fluorophenoxy", "Oc1ccc(F)cc1"),
        ("methoxyethoxy", "OCCOC"), ("meep_oligo_eg", "OCCOCCOC"),
        ("ethylamino", "NCC"), ("butylamino", "NCCCC"), ("glycine_ethyl_ester", "NCC(=O)OCC"),
        ("alanine_ethyl_ester", "NC(C)C(=O)OCC"), ("phenylamino", "Nc1ccccc1"),
        ("dimethylamino", "N(C)C"), ("pyrrolidino", "N1CCCC1"), ("morpholino", "N1CCOCC1"),
    ]
    for r1n, r1s in phosphazene_r:
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, f"polyphosphazene_bis_{r1n}",
            f"Poly(bis({r1n.replace('_', '-')})phosphazene) Repeat Unit",
            f"CN=P({r1s})({r1s})C", palette="dusty_plum",
            tags=["polymer", "polyphosphazene", "inorganic_polymer", r1n],
            ontology=["CHEBI:60027", "polyphosphazene"], polymer_brackets=True,
        )

    # Substituted polystyrenes, polynorbornenes & polytriazoles
    styrene_subs = [
        ("4_methyl", "C"), ("4_ethyl", "CC"), ("4_tert_butyl", "C(C)(C)C"), ("4_fluoro", "F"),
        ("4_chloro", "Cl"), ("4_bromo", "Br"), ("4_iodo", "I"), ("4_methoxy", "OC"),
        ("4_hydroxy", "O"), ("4_amino", "N"), ("4_nitro", "[N+](=O)[O-]"), ("4_cyano", "C#N"),
        ("4_carboxy", "C(=O)O"), ("4_sulfo", "S(=O)(=O)O"), ("4_chloromethyl", "CCl"),
        ("4_borono", "B(O)O"), ("4_phosphono", "P(=O)(O)O"), ("4_trifluoromethyl", "C(F)(F)F"),
        ("4_acetoxy", "OC(=O)C"), ("4_dimethylamino", "N(C)C"), ("4_azidomethyl", "CN=[N+]=[N-]"),
        ("4_trimethylammoniomethyl", "C[N+](C)(C)C"),
    ]
    for sn, s_smi in styrene_subs:
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, f"polystyrene_{sn}",
            f"Poly({sn.replace('_', '-')}styrene) Repeat Unit",
            f"CCC(C)c1ccc({s_smi})cc1", palette="slate_blue",
            tags=["polymer", "polystyrene", "vinyl_polymer", sn],
            ontology=["CHEBI:60027", "polystyrene"], polymer_brackets=True,
        )
        # Substituted ROMP norbornene-imide
        reg.add_smiles(
            pillar, f"polynorbornene_imide_{sn}",
            f"Poly(N-({sn.replace('_', '-')}phenyl)norbornene-imide) ROMP Repeat Unit",
            f"CC=CC1CC(C=C)C2C(=O)N(c3ccc({s_smi})cc3)C(=O)C12", palette="muted_ochre",
            tags=["polymer", "romp", "polynorbornene", sn],
            ontology=["CHEBI:60027", "polynorbornene"], polymer_brackets=True,
        )
        # Substituted polytriazole click polymer
        reg.add_smiles(
            pillar, f"polytriazole_click_{sn}",
            f"Poly({sn.replace('_', '-')}phenyl-1,2,3-triazole) Click Polymer Repeat Unit",
            f"Cc1cn(Cc2ccc({s_smi})cc2)nn1", palette="terracotta",
            tags=["polymer", "click_polymer", "polytriazole", sn],
            ontology=["CHEBI:60027", "polytriazole"], polymer_brackets=True,
        )

    # Fluoropolymer & vinyl halide/ester copolymers to fill any remaining Pillar 2 slots
    vinyl_monomers = [
        ("vinyl_fluoride", "CCC(F)C"), ("vinyl_chloride", "CCC(Cl)C"),
        ("vinylidene_chloride", "CCC(Cl)(Cl)C"), ("chlorotrifluoroethylene", "CC(F)(F)C(F)(Cl)C"),
        ("hexafluoropropylene", "CC(F)(F)C(F)(C(F)(F)F)C"), ("vinyl_alcohol", "CCC(O)C"),
        ("vinyl_acetate", "CCC(OC(=O)C)C"), ("acrylonitrile", "CCC(C#N)C"),
        ("methacrylonitrile", "CCC(C)(C#N)C"), ("vinyl_sulfonic_acid", "CCC(S(=O)(=O)O)C"),
        ("vinyl_phosphonic_acid", "CCC(P(=O)(O)O)C"), ("n_vinylimidazole", "CCC(n1ccnc1)C"),
        ("n_vinylcarbazole", "CCC(n1c2ccccc2c2ccccc21)C"), ("2_vinylpyridine", "CCC(c1ccccn1)C"),
        ("4_vinylpyridine", "CCC(c1ccncc1)C"), ("n_vinylcaprolactam", "CCC(N1CCCCCC1=O)C"),
        ("n_vinylformamide", "CCC(NC=O)C"), ("n_vinylacetamide", "CCC(NC(=O)C)C"),
        ("vinyl_methyl_ether", "CCC(OC)C"), ("vinyl_ethyl_ether", "CCC(OCC)C"),
        ("vinyl_butyl_ether", "CCC(OCCCC)C"), ("isobutylene", "CCC(C)(C)C"),
        ("1_butene", "CCC(CC)C"), ("4_methyl_1_pentene", "CCC(CC(C)C)C"),
        ("butadiene_14", "CCC=CCC"), ("isoprene_14", "CCC(C)=CCC"), ("chloroprene_14", "CCC(Cl)=CCC"),
    ]
    for vn, vsmi in vinyl_monomers:
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, f"poly_{vn}",
            f"Poly({vn.replace('_', ' ')}) Repeat Unit",
            vsmi, palette="lab_graphite",
            tags=["polymer", "vinyl_polymer", vn],
            ontology=["CHEBI:60027", "vinyl_polymer"], polymer_brackets=True,
        )

    # Poly(beta-amino ester)s (PBAEs) for biomedical gene/mRNA delivery
    pbae_diacrylates = [("b4", "CCCC"), ("b5", "CCCCC"), ("b6", "CCCCCC"), ("b8", "CCCCCCCC"), ("eg2", "CCOCC")]
    pbae_amines = [
        ("s3_aminopropanol", "CCCO"), ("s4_aminobutanol", "CCCCO"), ("s5_aminopentanol", "CCCCCO"),
        ("s6_aminohexanol", "CCCCCCO"), ("e1_ethyl", "CC"), ("e2_butyl", "CCCC"),
        ("e3_hexyl", "CCCCCC"), ("e4_dimethylaminoethyl", "CCN(C)C"), ("e5_morpholinoethyl", "CCN1CCOCC1"),
        ("e6_benzyl", "Cc1ccccc1"), ("e7_methoxyethyl", "CCOC"), ("e8_hydroxyethyl", "CCO"),
    ]
    for dn, ds in pbae_diacrylates:
        for an, a_s in pbae_amines:
            if remaining() <= 0:
                return
            smi = f"CN({a_s})CCC(=O)O{ds}OC(=O)CCN(C)C"
            reg.add_smiles(
                pillar, f"pbae_{dn}_{an}",
                f"Poly(beta-amino ester) ({dn.upper()}-{an.replace('_', ' ')}) Repeat Unit",
                smi, palette="dusty_plum",
                tags=["polymer", "pbae", "biodegradable", "gene_delivery"],
                ontology=["CHEBI:60027", "poly_beta_amino_ester"], polymer_brackets=True,
            )

    # --- 2H. Polyurethanes, Polyureas, Polyanhydrides & Zwitterionic Hydrogels (~400) ---
    pu_isocyanates = [
        ("hdi", "Hexamethylene", "CCCCCC"),
        ("bdi", "Tetramethylene", "CCCC"),
        ("pdi", "p-Phenylene", "c1ccc(cc1)"),
        ("mdi", "4,4-Diphenylmethane", "c1ccc(Cc2ccccc2)cc1"),
        ("tdi", "2,4-Tolylene", "Cc1ccc(cc1)"),
        ("xdi", "p-Xylylene", "Cc1ccc(C)cc1"),
        ("ldi", "Lysine-Methyl-Ester", "CCCC(C(=O)OC)"),
    ]
    pu_extenders = [
        ("ethylene", "CC"), ("propylene", "CCC"), ("butylene", "CCCC"),
        ("pentylene", "CCCCC"), ("hexylene", "CCCCCC"), ("diethylene_glycol", "CCOCC"),
        ("triethylene_glycol", "CCOCCOCC"), ("neopentyl", "CC(C)(C)C"),
        ("cyclohexanedimethyl", "CC1CCC(C)CC1"), ("disulfide_ethyl", "CCSSCC"),
    ]
    for iso_slug, iso_name, iso_smi in pu_isocyanates:
        for ext_slug, ext_smi in pu_extenders:
            if remaining() <= 0:
                return
            if iso_slug == "pdi":
                smi_pu = f"CO{ext_smi}OC(=O)Nc1ccc(NC(=O)OC)cc1"
                smi_urea = f"CN{ext_smi}NC(=O)Nc1ccc(NC(=O)NC)cc1"
            elif iso_slug == "mdi":
                smi_pu = f"CO{ext_smi}OC(=O)Nc1ccc(Cc2ccc(NC(=O)OC)cc2)cc1"
                smi_urea = f"CN{ext_smi}NC(=O)Nc1ccc(Cc2ccc(NC(=O)NC)cc2)cc1"
            elif iso_slug == "tdi":
                smi_pu = f"CO{ext_smi}OC(=O)Nc1ccc(C)c(NC(=O)OC)c1"
                smi_urea = f"CN{ext_smi}NC(=O)Nc1ccc(C)c(NC(=O)NC)c1"
            elif iso_slug == "xdi":
                smi_pu = f"CO{ext_smi}OC(=O)NCc1ccc(CNC(=O)OC)cc1"
                smi_urea = f"CN{ext_smi}NC(=O)NCc1ccc(CNC(=O)NC)cc1"
            else:
                smi_pu = f"CO{ext_smi}OC(=O)N{iso_smi}NC(=O)OC"
                smi_urea = f"CN{ext_smi}NC(=O)N{iso_smi}NC(=O)NC"
            reg.add_smiles(
                pillar, f"polyurethane_{iso_slug}_{ext_slug}",
                f"Poly({iso_name} {ext_slug.replace('_', ' ')} Urethane) Repeat Unit",
                smi_pu, palette="slate_blue",
                tags=["polymer", "polyurethane", "elastomer", iso_slug, ext_slug],
                ontology=["CHEBI:60027", "polyurethane"], polymer_brackets=True,
            )
            if remaining() <= 0:
                return
            reg.add_smiles(
                pillar, f"polyurea_{iso_slug}_{ext_slug}",
                f"Poly({iso_name} {ext_slug.replace('_', ' ')} Urea) Repeat Unit",
                smi_urea, palette="dusty_plum",
                tags=["polymer", "polyurea", iso_slug, ext_slug],
                ontology=["CHEBI:60027", "polyurea"], polymer_brackets=True,
            )

    # Biodegradable Polyanhydrides (surface-eroding drug-delivery polymers)
    anhydride_spacers = [
        ("succinic", "CC"), ("glutaric", "CCC"), ("adipic", "CCCC"), ("pimelic", "CCCCC"),
        ("suberic", "CCCCCC"), ("azelaic", "CCCCCCC"), ("sebacic", "CCCCCCCC"),
        ("dodecanedioic", "CCCCCCCCCC"), ("fumaric", "C=C"), ("diglycolic", "COC"),
        ("thiodiglycolic", "CSC"), ("dithiodipropionic", "CCSSCC"),
        ("terephthalic", "c1ccc(cc1)"), ("isophthalic", "c1cccc(c1)"),
        ("cpp_bis_carboxyphenoxy_propane", "c1ccc(OCCCSc2ccccc2)cc1"),
    ]
    for an_slug, an_smi in anhydride_spacers:
        if remaining() <= 0:
            return
        if an_slug == "terephthalic":
            smi = "CC(=O)OC(=O)c1ccc(C(=O)OC(=O)C)cc1"
        elif an_slug == "isophthalic":
            smi = "CC(=O)OC(=O)c1cccc(C(=O)OC(=O)C)c1"
        elif an_slug == "cpp_bis_carboxyphenoxy_propane":
            smi = "CC(=O)OC(=O)c1ccc(OCCCOc2ccc(C(=O)OC(=O)C)cc2)cc1"
        else:
            smi = f"CC(=O)OC(=O){an_smi}C(=O)OC(=O)C"
        reg.add_smiles(
            pillar, f"polyanhydride_{an_slug}",
            f"Poly({an_slug.replace('_', ' ')} anhydride) Surface-Eroding Polymer Repeat Unit",
            smi, palette="terracotta",
            tags=["polymer", "polyanhydride", "biodegradable", "drug_delivery", an_slug],
            ontology=["CHEBI:60027", "polyanhydride"], polymer_brackets=True,
        )

    # Zwitterionic betaine polymers (sulfobetaine, carboxybetaine, phosphobetaine x tether lengths x backbones)
    zwit_backbones = [
        ("acrylate", "CCC(C)C(=O)OCC"),
        ("methacrylate", "CCC(C)(C)C(=O)OCC"),
        ("acrylamide", "CCC(C)C(=O)NCCC"),
        ("methacrylamide", "CCC(C)(C)C(=O)NCCC"),
        ("styrene", "CCC(C)c1ccc(C)cc1"),
    ]
    zwit_tethers = [("c1", "C"), ("c2", "CC"), ("c3", "CCC"), ("c4", "CCCC"), ("c5", "CCCCC")]
    zwit_heads = [
        ("sulfobetaine", "S(=O)(=O)[O-]"),
        ("carboxybetaine", "C(=O)[O-]"),
        ("phosphobetaine", "OP(=O)([O-])OC"),
    ]
    for bb_slug, bb_smi in zwit_backbones:
        for t_slug, t_smi in zwit_tethers:
            for h_slug, h_smi in zwit_heads:
                if remaining() <= 0:
                    return
                if bb_slug == "styrene":
                    smi = f"CCC(C)c1ccc(C[N+](C)(C){t_smi}{h_smi})cc1"
                else:
                    smi = f"{bb_smi}[N+](C)(C){t_smi}{h_smi}"
                reg.add_smiles(
                    pillar, f"zwitterionic_{bb_slug}_{h_slug}_{t_slug}",
                    f"Zwitterionic Poly({bb_slug} {h_slug} {t_slug.upper()}) Antifouling Repeat Unit",
                    smi, palette="dusty_plum",
                    tags=["polymer", "zwitterionic", "antifouling", "hydrogel", bb_slug, h_slug],
                    ontology=["CHEBI:60027", "zwitterionic_polymer"], polymer_brackets=True,
                )

    # High-performance polyimides, poly(arylene sulfide)s & poly(ether sulfone)s
    for sn, s_smi in styrene_subs:
        if remaining() <= 0:
            return
        # Substituted poly(phenylene sulfide) (PPS)
        reg.add_smiles(
            pillar, f"pps_{sn}_poly_phenylene_sulfide",
            f"Poly({sn.replace('_', '-')}-p-phenylene sulfide) Repeat Unit",
            f"CSc1ccc(SC)c({s_smi})c1", palette="muted_ochre",
            tags=["polymer", "polyarylene_sulfide", "engineering_polymer", sn],
            ontology=["CHEBI:60027", "engineering_polymer"], polymer_brackets=True,
        )
        if remaining() <= 0:
            return
        # Substituted poly(phenylene oxide) (PPO)
        reg.add_smiles(
            pillar, f"ppo_{sn}_poly_phenylene_oxide",
            f"Poly({sn.replace('_', '-')}-p-phenylene oxide) Repeat Unit",
            f"COc1ccc(OC)c({s_smi})c1", palette="lab_graphite",
            tags=["polymer", "polyether", "engineering_polymer", sn],
            ontology=["CHEBI:60027", "engineering_polymer"], polymer_brackets=True,
        )
        if remaining() <= 0:
            return
        # Substituted polyimide (pyromellitimide repeat)
        reg.add_smiles(
            pillar, f"polyimide_pmda_{sn}",
            f"Poly({sn.replace('_', '-')}phenylene pyromellitimide) Repeat Unit",
            f"CN1C(=O)c2cc3c(cc2C1=O)C(=O)N(c1ccc(NC)c({s_smi})c1)C3=O", palette="terracotta",
            tags=["polymer", "polyimide", "high_temp", sn],
            ontology=["CHEBI:60027", "polyimide"], polymer_brackets=True,
        )
        if remaining() <= 0:
            return
        # Disulfide-linked biodegradable poly(disulfide)
        reg.add_smiles(
            pillar, f"polydisulfide_aryl_{sn}",
            f"Redox-Responsive Poly({sn.replace('_', '-')}phenylene disulfide) Repeat Unit",
            f"CSSc1ccc(SSC)c({s_smi})c1", palette="muted_ochre",
            tags=["polymer", "polydisulfide", "redox_responsive", sn],
            ontology=["CHEBI:60027", "polydisulfide"], polymer_brackets=True,
        )

    # Biodegradable Poly(carbonate)s & Poly(ester-amide)s (amino-acid + diol + diacid)
    for rs, rn, r_smi in r_subs_ester:
        if remaining() <= 0:
            return
        # 5-substituted poly(trimethylene carbonate) (functionalized PTMC)
        reg.add_smiles(
            pillar, f"polycarbonate_ptmc_5_{rs}",
            f"Poly(5-{rn.lower()}trimethylene carbonate) Biodegradable Repeat Unit",
            f"OCC({r_smi})COC(=O)OC", palette="sage_teal",
            tags=["polymer", "polycarbonate", "biodegradable", "ptmc", rs],
            ontology=["CHEBI:60027", "polycarbonate"], polymer_brackets=True,
        )
        if remaining() <= 0:
            return
        # Functionalized poly(ester-amide) (alpha-substituted amino acid + ethylene glycol ester)
        reg.add_smiles(
            pillar, f"polyester_amide_{rs}",
            f"Biodegradable Poly({rn.lower()}-glycine Ester-Amide) Repeat Unit",
            f"CC(=O)NC({r_smi})C(=O)OCCOC(=O)C", palette="sage_teal",
            tags=["polymer", "polyester_amide", "biodegradable", rs],
            ontology=["CHEBI:60027", "polyester_amide"], polymer_brackets=True,
        )


# ===========================================================================
# PILLAR 3: MOF/COF Linkers, Organometallic Ligands & Supramolecular Hosts (~1,000)
# ===========================================================================

def build_pillar_3_mof_ligands(reg: ShardRegistry, target: int = 1000) -> None:
    pillar = "p3_mof_ligands"
    start = len(reg.records)

    def remaining() -> int:
        return target - (len(reg.records) - start)

    aryl_subs = [
        ("h", "Unsubstituted", ""),
        ("nh2", "Amino", "N"), ("oh", "Hydroxy", "O"), ("no2", "Nitro", "[N+](=O)[O-]"),
        ("f", "Fluoro", "F"), ("cl", "Chloro", "Cl"), ("br", "Bromo", "Br"), ("i", "Iodo", "I"),
        ("me", "Methyl", "C"), ("et", "Ethyl", "CC"), ("tbu", "tert-Butyl", "C(C)(C)C"),
        ("ome", "Methoxy", "OC"), ("oet", "Ethoxy", "OCC"), ("cf3", "Trifluoromethyl", "C(F)(F)F"),
        ("sh", "Mercapto", "S"), ("sme", "Methylthio", "SC"), ("so3h", "Sulfo", "S(=O)(=O)O"),
        ("cn", "Cyano", "C#N"), ("cho", "Formyl", "C=O"), ("cooh", "Carboxy", "C(=O)O"),
        ("n3", "Azido", "N=[N+]=[N-]"), ("ethynyl", "Ethynyl", "C#C"),
        ("vinyl", "Vinyl", "C=C"), ("ph", "Phenyl", "c6ccccc6"), ("nme2", "Dimethylamino", "N(C)C"),
    ]

    # --- 3A. MOF Carboxylate, Phosphonate & Azolate Linkers (~340) ---
    # 2-substituted BDC (terephthalic acid) & 2,5-disubstituted BDC (MOF-5 / UiO-66 / MOF-74 family)
    for sn, sname, ss in aryl_subs:
        if remaining() <= 0:
            return
        if not ss:
            smi1 = "O=C(O)c1ccc(C(=O)O)cc1"
            t1 = "Terephthalic Acid (1,4-BDC MOF-5 / UiO-66 Linker)"
            sl1 = "mof_bdc_terephthalic_acid"
        else:
            smi1 = f"O=C(O)c1ccc(C(=O)O)cc1{ss}"
            t1 = f"2-{sname}terephthalic Acid (BDC-{sn.upper()} MOF Linker)"
            sl1 = f"mof_bdc_2_{sn}"
        reg.add_smiles(
            pillar, sl1, t1, smi1, palette="slate_blue",
            tags=["mof_linker", "dicarboxylate", "bdc", sn],
            ontology=["CHEBI:35692", "mof_linker"],
        )
        if ss:
            # 2,5-disubstituted BDC (e.g., DOBDC / MOF-74)
            smi2 = f"O=C(O)c1cc({ss})c(C(=O)O)cc1{ss}"
            reg.add_smiles(
                pillar, f"mof_bdc_2_5_di_{sn}",
                f"2,5-Di({sname.lower()})terephthalic Acid (MOF-74 Class Linker)",
                smi2, palette="sage_teal",
                tags=["mof_linker", "dicarboxylate", "dobdc", sn],
                ontology=["CHEBI:35692", "mof_linker"],
            )
            # 5-substituted isophthalic acid (1,3-BDC / BTC class)
            smi3 = f"O=C(O)c1cc({ss})cc(C(=O)O)c1"
            reg.add_smiles(
                pillar, f"mof_isophthalate_5_{sn}",
                f"5-{sname}isophthalic Acid (1,3-BDC MOF Linker)",
                smi3, palette="slate_blue",
                tags=["mof_linker", "isophthalate", sn],
                ontology=["CHEBI:35692", "mof_linker"],
            )
            # 2,2'-disubstituted BPDC (UiO-67 / IRMOF-9 class)
            smi4 = f"O=C(O)c1ccc(-c2ccc(C(=O)O)cc2{ss})c({ss})c1"
            reg.add_smiles(
                pillar, f"mof_bpdc_2_2_di_{sn}",
                f"2,2'-Di({sname.lower()})biphenyl-4,4'-dicarboxylic Acid (UiO-67 Linker)",
                smi4, palette="sage_teal",
                tags=["mof_linker", "bpdc", "uio67", sn],
                ontology=["CHEBI:35692", "mof_linker"],
            )
            # 2-substituted 1,4-benzenediphosphonic acid
            smi5 = f"O=P(O)(O)c1ccc(P(=O)(O)O)cc1{ss}"
            reg.add_smiles(
                pillar, f"mof_diphosphonate_2_{sn}",
                f"2-{sname}benzene-1,4-diphosphonic Acid (Phosphonate MOF Linker)",
                smi5, palette="dusty_plum",
                tags=["mof_linker", "phosphonate", sn],
                ontology=["CHEBI:35692", "mof_linker"],
            )

    # Additional canonical MOF polycarboxylates & heterocycles
    mof_extra = [
        ("mof_btc_trimesic_acid", "Trimesic Acid (1,3,5-BTC, HKUST-1 / MIL-100 Linker)", "O=C(O)c1cc(C(=O)O)cc(C(=O)O)c1"),
        ("mof_pyromellitic_acid", "Pyromellitic Acid (1,2,4,5-Benzenetetracarboxylic Acid)", "O=C(O)c1cc(C(=O)O)c(C(=O)O)cc1C(=O)O"),
        ("mof_26_ndc", "Naphthalene-2,6-dicarboxylic Acid (2,6-NDC MOF Linker)", "O=C(O)c1ccc2cc(C(=O)O)ccc2c1"),
        ("mof_14_ndc", "Naphthalene-1,4-dicarboxylic Acid (1,4-NDC MOF Linker)", "O=C(O)c1ccc(C(=O)O)c2ccccc12"),
        ("mof_bpdc_parent", "Biphenyl-4,4'-dicarboxylic Acid (BPDC, UiO-67 Linker)", "O=C(O)c1ccc(-c2ccc(C(=O)O)cc2)cc1"),
        ("mof_tpdc_terphenyl", "p-Terphenyl-4,4''-dicarboxylic Acid (TPDC, UiO-68 Linker)", "O=C(O)c1ccc(-c2ccc(-c3ccc(C(=O)O)cc3)cc2)cc1"),
        ("mof_azobenzene_dc", "Azobenzene-4,4'-dicarboxylic Acid (Photoresponsive MOF Linker)", "O=C(O)c1ccc(/N=N/c2ccc(C(=O)O)cc2)cc1"),
        ("mof_stilbene_dc", "Stilbene-4,4'-dicarboxylic Acid (MOF Linker)", "O=C(O)c1ccc(/C=C/c2ccc(C(=O)O)cc2)cc1"),
        ("mof_fumaric_acid", "Fumaric Acid (MOF-801 / MIL-88A Linker)", "O=C(O)/C=C/C(=O)O"),
        ("mof_muconic_acid", "trans,trans-Muconic Acid (Aliphatic MOF Linker)", "O=C(O)/C=C/C=C/C(=O)O"),
        ("mof_fdca_furan", "Furan-2,5-dicarboxylic Acid (FDCA, MIL-160 Linker)", "O=C(O)c1ccc(C(=O)O)o1"),
        ("mof_tdca_thiophene", "Thiophene-2,5-dicarboxylic Acid (MOF Linker)", "O=C(O)c1ccc(C(=O)O)s1"),
        ("mof_pdc_25_pyridine", "Pyridine-2,5-dicarboxylic Acid (MOF Linker)", "O=C(O)c1ccc(C(=O)O)nc1"),
        ("mof_pdc_26_pyridine", "Pyridine-2,6-dicarboxylic Acid (Dipicolinic Acid Linker)", "O=C(O)c1cccc(C(=O)O)n1"),
        ("mof_pdc_35_pyridine", "Pyridine-3,5-dicarboxylic Acid (MOF Linker)", "O=C(O)c1cc(C(=O)O)cnc1"),
        ("mof_pyrazine_25_dc", "Pyrazine-2,5-dicarboxylic Acid (MOF Linker)", "O=C(O)c1cnc(C(=O)O)cn1"),
        ("mof_squaric_acid", "Squaric Acid (3,4-Dihydroxycyclobut-3-ene-1,2-dione Linker)", "O=C1C(=O)C(O)=C1O"),
        ("mof_oxalic_acid", "Oxalic Acid (MOF-71 / Oxalate Framework Linker)", "O=C(O)C(=O)O"),
        ("mof_btb_tricarboxylate", "1,3,5-Tris(4-carboxyphenyl)benzene (BTB, MOF-177 Linker)", "O=C(O)c1ccc(-c2cc(-c3ccc(C(=O)O)cc3)cc(-c3ccc(C(=O)O)cc3)c2)cc1"),
        ("mof_benzene_135_triphosphonic", "Benzene-1,3,5-triphosphonic Acid (MOF Linker)", "O=P(O)(O)c1cc(P(=O)(O)O)cc(P(=O)(O)O)c1"),
        ("mof_bdc_f4_tetrafluoro", "2,3,5,6-Tetrafluoroterephthalic Acid (Perfluoro-BDC Linker)", "O=C(O)c1c(F)c(F)c(C(=O)O)c(F)c1F"),
        ("mof_bdc_cl4_tetrachloro", "2,3,5,6-Tetrachloroterephthalic Acid (Perchloro-BDC Linker)", "O=C(O)c1c(Cl)c(Cl)c(C(=O)O)c(Cl)c1Cl"),
        ("mof_bdc_me4_tetramethyl", "2,3,5,6-Tetramethylterephthalic Acid (MOF Linker)", "Cc1c(C)c(C(=O)O)c(C)c(C)c1C(=O)O"),
    ]
    for sl, ti, sm in mof_extra:
        reg.add_smiles(
            pillar, sl, ti, sm, palette="slate_blue",
            tags=["mof_linker", "carboxylate"], ontology=["CHEBI:35692", "mof_linker"],
        )

    # ZIF & Azolate linkers (imidazoles, benzimidazoles, triazoles, pyrazoles, purines)
    for sn, sname, ss in aryl_subs:
        if remaining() <= 0:
            return
        if not ss:
            reg.add_smiles(pillar, "zif_imidazole_parent", "Imidazole (ZIF Framework Linker)", "c1c[nH]cn1", palette="terracotta", tags=["zif_linker", "azolate"], ontology=["CHEBI:15999", "zif_linker"])
            reg.add_smiles(pillar, "zif_benzimidazole_parent", "Benzimidazole (ZIF-7 / ZIF-11 Linker)", "c1ccc2[nH]cnc2c1", palette="terracotta", tags=["zif_linker", "benzimidazole"], ontology=["CHEBI:15999", "zif_linker"])
            reg.add_smiles(pillar, "zif_purine_zif20", "Purine (ZIF-20 Azolate Linker)", "c1ncc2[nH]cnc2n1", palette="terracotta", tags=["zif_linker", "purine"], ontology=["CHEBI:15999", "zif_linker"])
            reg.add_smiles(pillar, "zif_124_triazole", "1,2,4-Triazole (MOF Azolate Linker)", "c1nc[nH]n1", palette="terracotta", tags=["zif_linker", "triazole"], ontology=["CHEBI:15999", "zif_linker"])
            reg.add_smiles(pillar, "zif_pyrazole", "Pyrazole (Pyrazolate MOF Linker)", "c1cc[nH]n1", palette="terracotta", tags=["zif_linker", "pyrazole"], ontology=["CHEBI:15999", "zif_linker"])
            continue
        reg.add_smiles(
            pillar, f"zif_2_{sn}_imidazole",
            f"2-{sname}imidazole (ZIF-8 Class Linker)",
            f"c1c[nH]c({ss})n1", palette="terracotta",
            tags=["zif_linker", "imidazole", sn], ontology=["CHEBI:15999", "zif_linker"],
        )
        reg.add_smiles(
            pillar, f"zif_5_{sn}_benzimidazole",
            f"5-{sname}benzimidazole (ZIF-7 Class Linker)",
            f"c1cc({ss})cc2[nH]cnc12", palette="terracotta",
            tags=["zif_linker", "benzimidazole", sn], ontology=["CHEBI:15999", "zif_linker"],
        )
        reg.add_smiles(
            pillar, f"zif_4_{sn}_pyrazole",
            f"4-{sname}pyrazole (Pyrazolate MOF Linker)",
            f"c1c({ss})c[nH]n1", palette="terracotta",
            tags=["zif_linker", "pyrazole", sn], ontology=["CHEBI:15999", "zif_linker"],
        )
        reg.add_smiles(
            pillar, f"zif_3_{sn}_124_triazole",
            f"3-{sname}-1,2,4-triazole (Triazolate MOF Linker)",
            f"c1nc({ss})[nH]n1", palette="terracotta",
            tags=["zif_linker", "triazole", sn], ontology=["CHEBI:15999", "zif_linker"],
        )

    # --- 3B. COF Building Blocks (Aldehydes, Amines, Boronic Acids, Triazines, Hydrazides) (~180) ---
    cof_landmarks = [
        ("cof_tp_triformylphloroglucinol", "1,3,5-Triformylphloroglucinol (Tp COF Node)", "O=Cc1c(O)c(C=O)c(O)c(C=O)c1O"),
        ("cof_tfb_triformylbenzene", "1,3,5-Triformylbenzene (TFB COF Node)", "O=Cc1cc(C=O)cc(C=O)c1"),
        ("cof_melamine_triazine", "Melamine (2,4,6-Triamino-1,3,5-triazine COF Node)", "Nc1nc(N)nc(N)n1"),
        ("cof_cyanuric_chloride", "Cyanuric Chloride (2,4,6-Trichloro-1,3,5-triazine)", "Clc1nc(Cl)nc(Cl)n1"),
        ("cof_tricyanobenzene", "1,3,5-Tricyanobenzene (CTF Building Block)", "N#Cc1cc(C#N)cc(C#N)c1"),
        ("cof_14_dicyanobenzene", "Terephthalonitrile (CTF-1 Monomer)", "N#Cc1ccc(C#N)cc1"),
        ("cof_bdba_diboronic_acid", "Benzene-1,4-diboronic Acid (COF-1 / COF-5 Linker)", "OB(O)c1ccc(B(O)O)cc1"),
        ("cof_bpdba_biphenyl_diboronic", "Biphenyl-4,4'-diboronic Acid (COF-10 Linker)", "OB(O)c1ccc(-c2ccc(B(O)O)cc2)cc1"),
        ("cof_btba_triboronic_acid", "Benzene-1,3,5-triboronic Acid (Boronate COF Node)", "OB(O)c1cc(B(O)O)cc(B(O)O)c1"),
        ("cof_hhtp_triphenylene", "2,3,6,7,10,11-Hexahydroxytriphenylene (HHTP COF-5 Node)", "Oc1cc2c(cc1O)-c1cc(O)c(O)cc1-c1cc(O)c(O)cc1-2"),
        ("cof_tetrahydroxybenzene", "1,2,4,5-Tetrahydroxybenzene (Catecholate COF Linker)", "Oc1cc(O)c(O)cc1O"),
        ("cof_terephthalohydrazide", "Terephthalohydrazide (Hydrazone COF Linker)", "NN=C(O)c1ccc(C(=O)NN)cc1"),
        ("cof_bpda_dicarbaldehyde", "Biphenyl-4,4'-dicarbaldehyde (Imine COF Linker)", "O=Cc1ccc(-c2ccc(C=O)cc2)cc1"),
        ("cof_benzidine_diamine", "Benzidine (4,4'-Diaminobiphenyl COF Linker)", "Nc1ccc(-c2ccc(N)cc2)cc1"),
        ("cof_diaminostilbene", "4,4'-Diaminostilbene (Conjugated COF Linker)", "Nc1ccc(/C=C/c2ccc(N)cc2)cc1"),
        ("cof_diaminoazobenzene", "4,4'-Diaminoazobenzene (Photoresponsive COF Linker)", "Nc1ccc(/N=N/c2ccc(N)cc2)cc1"),
        ("cof_tapt_triazine_triamine", "2,4,6-Tris(4-aminophenyl)-1,3,5-triazine (TAPT COF Node)", "Nc1ccc(-c2nc(-c3ccc(N)cc3)nc(-c3ccc(N)cc3)n2)cc1"),
    ]
    for sl, ti, sm in cof_landmarks:
        reg.add_smiles(
            pillar, sl, ti, sm, palette="muted_ochre",
            tags=["cof_linker", "covalent_organic_framework"],
            ontology=["CHEBI:35692", "cof_linker"],
        )

    for sn, sname, ss in aryl_subs:
        if remaining() <= 0:
            return
        if not ss:
            reg.add_smiles(pillar, "cof_terephthalaldehyde", "Terephthalaldehyde (Imine COF Linker)", "O=Cc1ccc(C=O)cc1", palette="muted_ochre", tags=["cof_linker", "aldehyde"], ontology=["CHEBI:35692", "cof_linker"])
            reg.add_smiles(pillar, "cof_p_phenylenediamine", "p-Phenylenediamine (Imine COF Linker)", "Nc1ccc(N)cc1", palette="muted_ochre", tags=["cof_linker", "diamine"], ontology=["CHEBI:35692", "cof_linker"])
            continue
        reg.add_smiles(
            pillar, f"cof_terephthalaldehyde_2_{sn}",
            f"2-{sname}terephthalaldehyde (COF Aldehyde Linker)",
            f"O=Cc1ccc(C=O)cc1{ss}", palette="muted_ochre",
            tags=["cof_linker", "aldehyde", sn], ontology=["CHEBI:35692", "cof_linker"],
        )
        reg.add_smiles(
            pillar, f"cof_terephthalaldehyde_25_di_{sn}",
            f"2,5-Di({sname.lower()})terephthalaldehyde (COF Aldehyde Linker)",
            f"O=Cc1cc({ss})c(C=O)cc1{ss}", palette="muted_ochre",
            tags=["cof_linker", "aldehyde", sn], ontology=["CHEBI:35692", "cof_linker"],
        )
        reg.add_smiles(
            pillar, f"cof_ppd_2_{sn}",
            f"2-{sname}-1,4-phenylenediamine (COF Diamine Linker)",
            f"Nc1ccc(N)cc1{ss}", palette="muted_ochre",
            tags=["cof_linker", "diamine", sn], ontology=["CHEBI:35692", "cof_linker"],
        )
        reg.add_smiles(
            pillar, f"cof_bdba_2_{sn}",
            f"2-{sname}benzene-1,4-diboronic Acid (Boronate COF Linker)",
            f"OB(O)c1ccc(B(O)O)cc1{ss}", palette="sage_teal",
            tags=["cof_linker", "boronic_acid", sn], ontology=["CHEBI:35692", "cof_linker"],
        )

    # --- 3C. Organometallic & Homogeneous Catalysis Ligands (~360) ---
    # 4,4'-disubstituted 2,2'-bipyridines (bpy), 5-substituted 1,10-phenanthrolines (phen),
    # 4'-substituted terpyridines (tpy), 2-phenylpyridines (ppy), salen, acac, 8-hydroxyquinolines, phosphines, NHCs
    for sn, sname, ss in aryl_subs:
        if remaining() <= 0:
            return
        if not ss:
            reg.add_smiles(pillar, "lig_bpy_parent", "2,2'-Bipyridine (bpy) Chelating Ligand", "c1ccc(-c2ccccn2)nc1", palette="slate_blue", tags=["ligand", "bipyridine", "organometallic"], ontology=["CHEBI:29205", "organometallic_ligand"])
            reg.add_smiles(pillar, "lig_phen_parent", "1,10-Phenanthroline (phen) Chelating Ligand", "c1cnc2c(c1)ccc1cccnc12", palette="slate_blue", tags=["ligand", "phenanthroline", "organometallic"], ontology=["CHEBI:29205", "organometallic_ligand"])
            reg.add_smiles(pillar, "lig_tpy_parent", "2,2':6',2''-Terpyridine (tpy) Tridentate Ligand", "c1ccc(-c2cccc(-c3ccccn3)n2)nc1", palette="slate_blue", tags=["ligand", "terpyridine", "organometallic"], ontology=["CHEBI:29205", "organometallic_ligand"])
            reg.add_smiles(pillar, "lig_ppy_parent", "2-Phenylpyridine (ppy) Cyclometalating Ligand", "c1ccc(-c2ccccn2)cc1", palette="dusty_plum", tags=["ligand", "cyclometalating", "oled"], ontology=["CHEBI:29205", "organometallic_ligand"])
            reg.add_smiles(pillar, "lig_salen_parent", "Salen (N,N'-Bis(salicylidene)ethylenediamine) Ligand", "Oc1ccccc1C=NCCN=Cc1ccccc1O", palette="sage_teal", tags=["ligand", "salen", "catalysis"], ontology=["CHEBI:29205", "organometallic_ligand"])
            reg.add_smiles(pillar, "lig_acac_parent", "Acetylacetone (acac) Beta-Diketonate Ligand", "CC(=O)CC(=O)C", palette="terracotta", tags=["ligand", "diketonate", "acac"], ontology=["CHEBI:29205", "organometallic_ligand"])
            reg.add_smiles(pillar, "lig_oxine_8hq", "8-Hydroxyquinoline (Oxine) Chelating Ligand", "Oc1cccc2cccnc12", palette="sage_teal", tags=["ligand", "oxine", "chelator"], ontology=["CHEBI:29205", "organometallic_ligand"])
            continue
        reg.add_smiles(
            pillar, f"lig_bpy_44_di_{sn}",
            f"4,4'-Di({sname.lower()})-2,2'-bipyridine Ligand",
            f"c1c({ss})cc(-c2cc({ss})ccn2)nc1", palette="slate_blue",
            tags=["ligand", "bipyridine", "photocatalysis", sn], ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        reg.add_smiles(
            pillar, f"lig_phen_5_{sn}",
            f"5-{sname}-1,10-phenanthroline Ligand",
            f"c1cnc2c(c1)c({ss})cc1cccnc12", palette="slate_blue",
            tags=["ligand", "phenanthroline", sn], ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        reg.add_smiles(
            pillar, f"lig_tpy_4p_{sn}",
            f"4'-{sname}-2,2':6',2''-terpyridine Ligand",
            f"c1ccc(-c2cc({ss})cc(-c3ccccn3)n2)nc1", palette="slate_blue",
            tags=["ligand", "terpyridine", sn], ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        reg.add_smiles(
            pillar, f"lig_ppy_4_{sn}",
            f"2-(4-{sname}phenyl)pyridine Cyclometalating Ligand",
            f"c1cc({ss})ccc1-c1ccccn1", palette="dusty_plum",
            tags=["ligand", "cyclometalating", "oled", sn], ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        reg.add_smiles(
            pillar, f"lig_salen_55_di_{sn}",
            f"5,5'-Di({sname.lower()})salen Tetradentate Ligand",
            f"Oc1ccc({ss})cc1C=NCCN=Cc1cc({ss})ccc1O", palette="sage_teal",
            tags=["ligand", "salen", "catalysis", sn], ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        reg.add_smiles(
            pillar, f"lig_oxine_5_{sn}",
            f"5-{sname}-8-hydroxyquinoline Chelating Ligand",
            f"Oc1ccc({ss})c2cccnc12", palette="sage_teal",
            tags=["ligand", "oxine", "chelator", sn], ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        reg.add_smiles(
            pillar, f"lig_acac_3_{sn}",
            f"3-{sname}pentane-2,4-dione (Substituted acac Ligand)",
            f"CC(=O)C({ss})C(=O)C", palette="terracotta",
            tags=["ligand", "diketonate", "acac", sn], ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        reg.add_smiles(
            pillar, f"lig_phosphine_tri_4_{sn}_ph",
            f"Tris(4-{sname.lower()}phenyl)phosphine Ligand",
            f"P(c1ccc({ss})cc1)(c1ccc({ss})cc1)c1ccc({ss})cc1", palette="dusty_plum",
            tags=["ligand", "phosphine", "organometallic", sn], ontology=["CHEBI:29205", "phosphine_ligand"],
        )

    # Canonical phosphines, diphosphines, NHCs, Cp, chelators
    organomet_extra = [
        ("lig_pph3", "Triphenylphosphine (PPh3)", "P(c1ccccc1)(c1ccccc1)c1ccccc1", "dusty_plum"),
        ("lig_pme3", "Trimethylphosphine (PMe3)", "CP(C)C", "dusty_plum"),
        ("lig_pet3", "Triethylphosphine (PEt3)", "CCP(CC)CC", "dusty_plum"),
        ("lig_pnbu3", "Tributylphosphine (P(nBu)3)", "CCCCP(CCCC)CCCC", "dusty_plum"),
        ("lig_ptbu3", "Tri-tert-butylphosphine (P(tBu)3)", "CC(C)(C)P(C(C)(C)C)C(C)(C)C", "dusty_plum"),
        ("lig_pcy3", "Tricyclohexylphosphine (PCy3)", "C1CCC(P(C2CCCCC2)C2CCCCC2)CC1", "dusty_plum"),
        ("lig_pc6f5_3", "Tris(pentafluorophenyl)phosphine", "Fc1c(F)c(F)c(P(c2c(F)c(F)c(F)c(F)c2F)c2c(F)c(F)c(F)c(F)c2F)c(F)c1F", "sage_teal"),
        ("lig_pome3", "Trimethyl Phosphite (P(OMe)3)", "COP(OC)OC", "dusty_plum"),
        ("lig_poet3", "Triethyl Phosphite (P(OEt)3)", "CCOP(OCC)OCC", "dusty_plum"),
        ("lig_poph3", "Triphenyl Phosphite (P(OPh)3)", "O(P(Oc1ccccc1)Oc1ccccc1)c1ccccc1", "dusty_plum"),
        ("lig_dppm", "Bis(diphenylphosphino)methane (dppm)", "c1ccc(P(CP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", "dusty_plum"),
        ("lig_dppe", "1,2-Bis(diphenylphosphino)ethane (dppe)", "c1ccc(P(CCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", "dusty_plum"),
        ("lig_dppp", "1,3-Bis(diphenylphosphino)propane (dppp)", "c1ccc(P(CCCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", "dusty_plum"),
        ("lig_dppb", "1,4-Bis(diphenylphosphino)butane (dppb)", "c1ccc(P(CCCCP(c2ccccc2)c2ccccc2)c2ccccc2)cc1", "dusty_plum"),
        ("lig_johnphos_type", "2-(Di-tert-butylphosphino)biphenyl Ligand", "CC(C)(C)P(C(C)(C)C)c1ccccc1-c1ccccc1", "dusty_plum"),
        ("lig_nhc_imes_precursor", "1,3-Dimesitylimidazolium (IMes NHC Precursor)", "Cc1cc(C)c(-n2cc[n+](-c3c(C)cc(C)cc3C)c2)c(C)c1", "terracotta"),
        ("lig_nhc_ipr_precursor", "1,3-Bis(2,6-diisopropylphenyl)imidazolium (IPr NHC Precursor)", "CC(C)c1cccc(C(C)C)c1-n1cc[n+](-c2c(C(C)C)cccc2C(C)C)c1", "terracotta"),
        ("lig_nhc_simes_precursor", "1,3-Dimesitylimidazolidinium (SIMes NHC Precursor)", "Cc1cc(C)c(N2CC[N+](=C2)c2c(C)cc(C)cc2C)c(C)c1", "terracotta"),
        ("lig_nhc_icy_precursor", "1,3-Dicyclohexylimidazolium (ICy NHC Precursor)", "C1CCC(n2cc[n+](C3CCCCC3)c2)CC1", "terracotta"),
        ("lig_nhc_itbu_precursor", "1,3-Di-tert-butylimidazolium (ItBu NHC Precursor)", "CC(C)(C)n1cc[n+](C(C)(C)C)c1", "terracotta"),
        ("lig_cp_cyclopentadiene", "Cyclopentadiene (Cp Ligand Precursor)", "C1=CCC=C1", "muted_ochre"),
        ("lig_cp_star_me5", "1,2,3,4,5-Pentamethylcyclopentadiene (Cp* Precursor)", "CC1=C(C)C(C)C(C)=C1C", "muted_ochre"),
        ("lig_indene", "Indene (Indenyl Organometallic Ligand Precursor)", "C1=Cc2ccccc2C1", "muted_ochre"),
        ("lig_fluorene", "Fluorene (Fluorenyl Metallocene Ligand Precursor)", "c1ccc2c(c1)Cc1ccccc1-2", "muted_ochre"),
        ("lig_hfac_hexafluoroacac", "Hexafluoroacetylacetone (hfac) Ligand", "O=C(CC(=O)C(F)(F)F)C(F)(F)F", "sage_teal"),
        ("lig_tfac_trifluoroacac", "Trifluoroacetylacetone (tfac) Ligand", "CC(=O)CC(=O)C(F)(F)F", "sage_teal"),
        ("lig_dbm_dibenzoylmethane", "Dibenzoylmethane (dbm) Beta-Diketonate Ligand", "O=C(CC(=O)c1ccccc1)c1ccccc1", "terracotta"),
        ("lig_dpm_dipivaloylmethane", "Dipivaloylmethane (dpm / tmhd) Ligand", "CC(C)(C)C(=O)CC(=O)C(C)(C)C", "terracotta"),
        ("lig_edta_chelator", "Ethylenediaminetetraacetic Acid (EDTA) Hexadentate Chelator", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "slate_blue"),
        ("lig_dtpa_chelator", "Diethylenetriaminepentaacetic Acid (DTPA) MRI Chelator", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "slate_blue"),
        ("lig_dota_macrocycle", "1,4,7,10-Tetraazacyclododecane-1,4,7,10-tetraacetic Acid (DOTA)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "dusty_plum"),
        ("lig_nota_macrocycle", "1,4,7-Triazacyclononane-1,4,7-triacetic Acid (NOTA)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CC1", "dusty_plum"),
        ("lig_cyclen_macrocycle", "Cyclen (1,4,7,10-Tetraazacyclododecane) Macrocyclic Ligand", "C1CNCCNCCNCCN1", "slate_blue"),
        ("lig_cyclam_macrocycle", "Cyclam (1,4,8,11-Tetraazacyclotetradecane) Macrocyclic Ligand", "C1CNCCCNCCNCCC1", "slate_blue"),
        ("lig_tacn_macrocycle", "1,4,7-Triazacyclononane (TACN) Facial Tridentate Ligand", "C1CNCCNCCN1", "slate_blue"),
        ("lig_tpa_tripodal", "Tris(2-pyridylmethyl)amine (TPA) Tripodal Ligand", "c1ccc(CN(Cc2ccccn2)Cc2ccccn2)nc1", "slate_blue"),
        ("lig_box_dimethyl", "2,2-Bis(2-oxazolin-2-yl)propane (BOX) Chiral Ligand Core", "CC(C)(C1=NCCO1)C1=NCCO1", "sage_teal"),
        ("lig_diethyldithiocarbamate", "Diethyldithiocarbamic Acid (DTC) Chelating Ligand", "CCN(CC)C(=S)S", "muted_ochre"),
        ("lig_ethyl_xanthate", "O-Ethyl Xanthic Acid (Xanthate) Chelating Ligand", "CCOC(=S)S", "muted_ochre"),
        ("lig_neocuproine", "2,9-Dimethyl-1,10-phenanthroline (Neocuproine)", "Cc1ccc2ccc3ccc(C)nc3c2n1", "slate_blue"),
    ]
    for sl, ti, sm, pal in organomet_extra:
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, sl, ti, sm, palette=pal,
            tags=["ligand", "organometallic", "catalysis"],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )

    # --- 3D. Supramolecular Hosts, Crown Ethers, Macrocycles & Redox Units (~120) ---
    supramol = [
        ("host_12_crown_4", "12-Crown-4 Lithium-Selective Macrocyclic Ether", "C1COCCOCCOCCO1", "sage_teal"),
        ("host_15_crown_5", "15-Crown-5 Sodium-Selective Macrocyclic Ether", "C1COCCOCCOCCOCCO1", "sage_teal"),
        ("host_18_crown_6", "18-Crown-6 Potassium-Selective Macrocyclic Ether", "C1COCCOCCOCCOCCOCCO1", "sage_teal"),
        ("host_21_crown_7", "21-Crown-7 Cesium-Selective Macrocyclic Ether", "C1COCCOCCOCCOCCOCCOCCO1", "sage_teal"),
        ("host_benzo_15_crown_5", "Benzo-15-crown-5 Macrocyclic Host", "c1ccc2c(c1)OCCOCCOCCOCCO2", "sage_teal"),
        ("host_benzo_18_crown_6", "Benzo-18-crown-6 Macrocyclic Host", "c1ccc2c(c1)OCCOCCOCCOCCOCCO2", "sage_teal"),
        ("host_dibenzo_18_crown_6", "Dibenzo-18-crown-6 Macrocyclic Host", "c1ccc2c(c1)OCCOc1ccccc1OCCO2", "sage_teal"),
        ("host_aza_15_crown_5", "1-Aza-15-crown-5 Macrocyclic Host", "C1COCCOCCOCCN1", "slate_blue"),
        ("host_aza_18_crown_6", "1-Aza-18-crown-6 Macrocyclic Host", "C1COCCOCCOCCOCCN1", "slate_blue"),
        ("host_diaza_18_crown_6", "1,10-Diaza-18-crown-6 (Kryptofix-22 Core)", "C1COCCNCCOCCOCCN1", "slate_blue"),
        ("host_thia_12_crown_4", "1,4,7,10-Tetrathiacyclododecane (12S4 Soft-Metal Host)", "C1CSCCSCCSCCS1", "muted_ochre"),
        ("host_thia_14_crown_4", "1,4,8,11-Tetrathiacyclotetradecane (14S4 Host)", "C1CSCCCSCCSCCCS1", "muted_ochre"),
        ("host_glycoluril_cb_monomer", "Glycoluril (Cucurbituril Macrocycle Subunit)", "O=C1NC2NC(=O)NC2N1", "dusty_plum"),
        ("host_ttf_parent", "Tetrathiafulvalene (TTF) Organic Electron Donor", "C1=CSC(=C2SC=CS2)S1", "muted_ochre"),
        ("host_tmt_ttf", "Tetramethyltetrathiafulvalene (TMTTF) Electron Donor", "CC1=C(C)SC(=C2SC(C)=C(C)S2)S1", "muted_ochre"),
        ("host_bedt_ttf", "Bis(ethylenedithio)tetrathiafulvalene (BEDT-TTF) Superconductor Donor", "C1CSC2=C(S1)SC(=C1SC3=C(S1)SCCS3)S2", "muted_ochre"),
        ("host_tcnq_parent", "7,7,8,8-Tetracyanoquinodimethane (TCNQ) Electron Acceptor", "N#CC(C#N)=C1C=CC(=C(C#N)C#N)C=C1", "terracotta"),
        ("host_f4_tcnq", "2,3,5,6-Tetrafluoro-7,7,8,8-tetracyanoquinodimethane (F4-TCNQ)", "N#CC(C#N)=C1C(F)=C(F)C(=C(C#N)C#N)C(F)=C1F", "terracotta"),
        ("host_ddq_acceptor", "2,3-Dichloro-5,6-dicyano-1,4-benzoquinone (DDQ)", "N#CC1=C(C#N)C(=O)C(Cl)=C(Cl)C1=O", "terracotta"),
        ("host_calix_dimer_subunit", "2,2'-Methylenebis(4-tert-butylphenol) Calixarene Subunit", "CC(C)(C)c1ccc(O)c(Cc2cc(C(C)(C)C)ccc2O)c1", "sage_teal"),
        ("host_pillararene_subunit", "1,4-Dimethoxy-2,5-dimethylbenzene Pillararene Subunit", "COc1cc(C)c(OC)cc1C", "sage_teal"),
    ]
    for sl, ti, sm, pal in supramol:
        if remaining() <= 0:
            return
        reg.add_smiles(
            pillar, sl, ti, sm, palette=pal,
            tags=["supramolecular", "macrocycle", "host"],
            ontology=["CHEBI:51026", "supramolecular_host"],
        )

    # Dialkyl viologens (4,4'-bipyridinium redox shuttles) & substituted alkyl/aryl phosphines to reach target=1000
    viologen_r = [
        ("methyl", "C"), ("ethyl", "CC"), ("propyl", "CCC"), ("butyl", "CCCC"),
        ("pentyl", "CCCCC"), ("hexyl", "CCCCCC"), ("heptyl", "CCCCCCC"), ("octyl", "CCCCCCCC"),
        ("benzyl", "Cc1ccccc1"), ("hydroxyethyl", "CCO"), ("carboxymethyl", "CC(=O)O"),
        ("sulfopropyl", "CCCS(=O)(=O)O"), ("methoxyethyl", "CCOC"), ("allyl", "CC=C"),
        ("propargyl", "CC#C"), ("cyanoethyl", "CCC#N"), ("trifluoroethyl", "CC(F)(F)F"),
    ]
    for rn, rs in viologen_r:
        if remaining() <= 0:
            return
        rs_pre = "N#CCC" if rs == "CCC#N" else rs
        reg.add_smiles(
            pillar, f"viologen_di_{rn}",
            f"1,1'-Di({rn.replace('_', '-')})-4,4'-bipyridinium (Viologen Redox Mediator)",
            f"{rs_pre}[n+]1ccc(-c2cc[n+]({rs})cc2)cc1", palette="dusty_plum",
            tags=["supramolecular", "viologen", "redox_mediator", rn],
            ontology=["CHEBI:51026", "viologen"],
        )
        # Dialkyl-phenylphosphine organometallic ligands
        reg.add_smiles(
            pillar, f"lig_di_{rn}_phenylphosphine",
            f"Di({rn.replace('_', '-')})phenylphosphine Organometallic Ligand",
            f"P({rs})({rs})c1ccccc1", palette="dusty_plum",
            tags=["ligand", "phosphine", "organometallic", rn],
            ontology=["CHEBI:29205", "phosphine_ligand"],
        )
        # Alkyl-diphenylphosphine organometallic ligands
        reg.add_smiles(
            pillar, f"lig_{rn}_diphenylphosphine",
            f"{rn.replace('_', '-').title()}diphenylphosphine Organometallic Ligand",
            f"P({rs})(c1ccccc1)c1ccccc1", palette="dusty_plum",
            tags=["ligand", "phosphine", "organometallic", rn],
            ontology=["CHEBI:29205", "phosphine_ligand"],
        )
        # N,N'-dialkylimidazolium NHC precursors
        reg.add_smiles(
            pillar, f"lig_nhc_13_di_{rn}_imidazolium",
            f"1,3-Di({rn.replace('_', '-')})imidazolium NHC Carbene Precursor",
            f"{rs_pre}n1cc[n+]({rs})c1", palette="terracotta",
            tags=["ligand", "nhc", "carbene_precursor", rn],
            ontology=["CHEBI:29205", "nhc_ligand"],
        )
        # Substituted cyclopentadienes
        reg.add_smiles(
            pillar, f"lig_cp_{rn}_cyclopentadiene",
            f"{rn.replace('_', '-').title()}cyclopentadiene Organometallic Ligand",
            f"{rs_pre}C1=CC=CC1", palette="muted_ochre",
            tags=["ligand", "cyclopentadienyl", "organometallic", rn],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )

    # --- 3E. Pincer, Non-Innocent, FI-Catalyst, Nacnac, Crown & Heteroaryl MOF/COF Series (~360) ---
    for sn, sname, ss in aryl_subs:
        if not ss or remaining() <= 0:
            continue
        # 5,5'-disubstituted 2,2'-bipyridine
        reg.add_smiles(
            pillar, f"lig_bpy_55_di_{sn}",
            f"5,5'-Di({sname.lower()})-2,2'-bipyridine Ligand",
            f"c1cc(-c2ccc({ss})cn2)ncc1{ss}", palette="slate_blue",
            tags=["ligand", "bipyridine", "organometallic", sn],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        if remaining() <= 0:
            return
        # 6,6'-disubstituted 2,2'-bipyridine
        reg.add_smiles(
            pillar, f"lig_bpy_66_di_{sn}",
            f"6,6'-Di({sname.lower()})-2,2'-bipyridine Ligand",
            f"c1cc({ss})nc(-c2cccc({ss})n2)c1", palette="slate_blue",
            tags=["ligand", "bipyridine", "organometallic", sn],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        if remaining() <= 0:
            return
        # Salicylaldimine (FI-catalyst phenoxy-imine ligand)
        reg.add_smiles(
            pillar, f"lig_fi_salicylaldimine_5_{sn}",
            f"N-Phenyl-5-{sname.lower()}salicylaldimine (FI-Catalyst Ligand)",
            f"Oc1ccc({ss})cc1C=Nc1ccccc1", palette="sage_teal",
            tags=["ligand", "salicylaldimine", "olefin_polymerization", sn],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        if remaining() <= 0:
            return
        # Beta-diketiminate (nacnac) ligand
        reg.add_smiles(
            pillar, f"lig_nacnac_4_{sn}_ph",
            f"N,N'-Bis(4-{sname.lower()}phenyl)pentane-2,4-diketimine (Nacnac Ligand)",
            f"CC(=Nc1ccc({ss})cc1)CC(=Nc1ccc({ss})cc1)C", palette="dusty_plum",
            tags=["ligand", "nacnac", "diketiminate", "organometallic", sn],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        if remaining() <= 0:
            return
        # 2,6-Bis(imino)pyridine (PDI pincer ligand)
        reg.add_smiles(
            pillar, f"lig_pdi_pincer_4_{sn}",
            f"2,6-Bis(1-(4-{sname.lower()}phenylimino)ethyl)pyridine (PDI Pincer Ligand)",
            f"CC(=Nc1ccc({ss})cc1)c1cccc(C(C)=Nc2ccc({ss})cc2)n1", palette="slate_blue",
            tags=["ligand", "pincer", "pdi", "organometallic", sn],
            ontology=["CHEBI:29205", "pincer_ligand"],
        )
        if remaining() <= 0:
            return
        # PCP pincer ligand (5-substituted 1,3-bis(dimethylphosphinomethyl)benzene)
        reg.add_smiles(
            pillar, f"lig_pcp_pincer_5_{sn}",
            f"5-{sname}-1,3-bis(dimethylphosphinomethyl)benzene (PCP Pincer Ligand)",
            f"CP(C)Cc1cc({ss})cc(CP(C)C)c1", palette="dusty_plum",
            tags=["ligand", "pincer", "pcp", "phosphine", sn],
            ontology=["CHEBI:29205", "pincer_ligand"],
        )
        if remaining() <= 0:
            return
        # PNP pincer ligand (4-substituted 2,6-bis(dimethylphosphinomethyl)pyridine)
        reg.add_smiles(
            pillar, f"lig_pnp_pincer_4_{sn}",
            f"4-{sname}-2,6-bis(dimethylphosphinomethyl)pyridine (PNP Pincer Ligand)",
            f"CP(C)Cc1cc({ss})cc(CP(C)C)n1", palette="dusty_plum",
            tags=["ligand", "pincer", "pnp", "phosphine", sn],
            ontology=["CHEBI:29205", "pincer_ligand"],
        )
        if remaining() <= 0:
            return
        # Non-innocent catecholate ligand (4-substituted catechol)
        reg.add_smiles(
            pillar, f"lig_catecholate_4_{sn}",
            f"4-{sname}catechol (Redox-Active Non-Innocent Ligand)",
            f"Oc1ccc({ss})cc1O", palette="terracotta",
            tags=["ligand", "catecholate", "non_innocent", "redox_active", sn],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        if remaining() <= 0:
            return
        # Non-innocent 1,2-benzenedithiolate ligand
        reg.add_smiles(
            pillar, f"lig_dithiolene_4_{sn}",
            f"4-{sname}benzene-1,2-dithiol (Dithiolene Non-Innocent Ligand)",
            f"Sc1ccc({ss})cc1S", palette="muted_ochre",
            tags=["ligand", "dithiolene", "non_innocent", "redox_active", sn],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        if remaining() <= 0:
            return
        # Non-innocent 2-aminophenol ligand
        reg.add_smiles(
            pillar, f"lig_aminophenol_4_{sn}",
            f"2-Amino-4-{sname.lower()}phenol (O,N-Non-Innocent Ligand)",
            f"Nc1cc({ss})ccc1O", palette="terracotta",
            tags=["ligand", "aminophenol", "non_innocent", sn],
            ontology=["CHEBI:29205", "organometallic_ligand"],
        )
        if remaining() <= 0:
            return
        # Substituted benzo-15-crown-5 macrocyclic host
        reg.add_smiles(
            pillar, f"host_benzo_15_crown_5_4_{sn}",
            f"4'-{sname}benzo-15-crown-5 Supramolecular Host",
            f"c1cc({ss})cc2c1OCCOCCOCCOCCO2", palette="sage_teal",
            tags=["supramolecular", "crown_ether", "macrocycle", sn],
            ontology=["CHEBI:51026", "crown_ether"],
        )
        if remaining() <= 0:
            return
        # Substituted benzo-18-crown-6 macrocyclic host
        reg.add_smiles(
            pillar, f"host_benzo_18_crown_6_4_{sn}",
            f"4'-{sname}benzo-18-crown-6 Supramolecular Host",
            f"c1cc({ss})cc2c1OCCOCCOCCOCCOCCO2", palette="sage_teal",
            tags=["supramolecular", "crown_ether", "macrocycle", sn],
            ontology=["CHEBI:51026", "crown_ether"],
        )
        if remaining() <= 0:
            return
        # 4-substituted pyridine-2,6-dicarboxylic acid (dipicolinate MOF/lanthanide linker)
        reg.add_smiles(
            pillar, f"mof_dipicolinate_4_{sn}",
            f"4-{sname}pyridine-2,6-dicarboxylic Acid (MOF / Lanthanide Linker)",
            f"O=C(O)c1cc({ss})cc(C(=O)O)n1", palette="slate_blue",
            tags=["mof_linker", "dipicolinate", "lanthanide", sn],
            ontology=["CHEBI:35692", "mof_linker"],
        )
        if remaining() <= 0:
            return
        # 2-substituted 1,4-bis(pyrazol-4-yl)benzene (BDP MOF linker)
        reg.add_smiles(
            pillar, f"mof_bdp_2_{sn}",
            f"2-{sname}-1,4-bis(1H-pyrazol-4-yl)benzene (BDP Pyrazolate MOF Linker)",
            f"c1[nH]ncc1-c1ccc(-c2cn[nH]c2)cc1{ss}", palette="terracotta",
            tags=["mof_linker", "pyrazolate", "bdp", sn],
            ontology=["CHEBI:35692", "mof_linker"],
        )
        if remaining() <= 0:
            return
        # Substituted 2,6-naphthalenedicarboxylic acid (NDC MOF linker)
        reg.add_smiles(
            pillar, f"mof_26_ndc_1_{sn}",
            f"1-{sname}naphthalene-2,6-dicarboxylic Acid (NDC MOF Linker)",
            f"O=C(O)c1ccc2cc(C(=O)O)ccc2c1{ss}", palette="slate_blue",
            tags=["mof_linker", "ndc", "dicarboxylate", sn],
            ontology=["CHEBI:35692", "mof_linker"],
        )


# ===========================================================================
# PILLAR 4: Main-Group Inorganic, Ionic Liquids, Electrolytes & LNP Lipids (~1,000)
# ===========================================================================

def build_pillar_4_maingroup_il_lnp(reg: ShardRegistry, target: int = 1000) -> None:
    pillar = "p4_maingroup_il_lnp"
    start = len(reg.records)

    def remaining() -> int:
        return target - (len(reg.records) - start)

    # --- 4A. Ionic Liquids (Cations x Anions, ~260) ---
    il_cations = [
        ("emim", "1-Ethyl-3-methylimidazolium", "CCn1cc[n+](C)c1"),
        ("bmim", "1-Butyl-3-methylimidazolium", "CCCCn1cc[n+](C)c1"),
        ("hmim", "1-Hexyl-3-methylimidazolium", "CCCCCCn1cc[n+](C)c1"),
        ("omim", "1-Octyl-3-methylimidazolium", "CCCCCCCCn1cc[n+](C)c1"),
        ("dmim", "1-Decyl-3-methylimidazolium", "CCCCCCCCCCn1cc[n+](C)c1"),
        ("amim", "1-Allyl-3-methylimidazolium", "C=CCn1cc[n+](C)c1"),
        ("bzmim", "1-Benzyl-3-methylimidazolium", "Cn1cc[n+](Cc2ccccc2)c1"),
        ("moemim", "1-(2-Methoxyethyl)-3-methylimidazolium", "COCCn1cc[n+](C)c1"),
        ("hoemim", "1-(2-Hydroxyethyl)-3-methylimidazolium", "OCCn1cc[n+](C)c1"),
        ("cnemim", "1-(2-Cyanoethyl)-3-methylimidazolium", "N#CCCn1cc[n+](C)c1"),
        ("epyr", "1-Ethylpyridinium", "CC[n+]1ccccc1"),
        ("bpyr", "1-Butylpyridinium", "CCCC[n+]1ccccc1"),
        ("hpyr", "1-Hexylpyridinium", "CCCCCC[n+]1ccccc1"),
        ("pyrr13", "1-Methyl-1-propylpyrrolidinium", "CCC[N+]1(C)CCCC1"),
        ("pyrr14", "1-Butyl-1-methylpyrrolidinium", "CCCC[N+]1(C)CCCC1"),
        ("pip13", "1-Methyl-1-propylpiperidinium", "CCC[N+]1(C)CCCCC1"),
        ("pip14", "1-Butyl-1-methylpiperidinium", "CCCC[N+]1(C)CCCCC1"),
        ("morph14", "4-Butyl-4-methylmorpholinium", "CCCC[N+]1(C)CCOCC1"),
        ("cholinium", "Cholinium (2-Hydroxyethyltrimethylammonium)", "C[N+](C)(C)CCO"),
        ("n4444", "Tetrabutylammonium", "CCCC[N+](CCCC)(CCCC)CCCC"),
        ("p4444", "Tetrabutylphosphonium", "CCCC[P+](CCCC)(CCCC)CCCC"),
        ("p66614_short", "Trihexyl(methyl)phosphonium", "CCCCCC[P+](C)(CCCCCC)CCCCCC"),
        ("s222", "Triethylsulfonium", "CC[S+](CC)CC"),
        ("tmg_guanidinium", "1,1,3,3-Tetramethylguanidinium", "CN(C)C(=[NH2+])N(C)C"),
    ]
    il_anions = [
        ("bf4", "Tetrafluoroborate", "F[B-](F)(F)F"),
        ("pf6", "Hexafluorophosphate", "F[P-](F)(F)(F)(F)F"),
        ("tfsi", "Bis(trifluoromethanesulfonyl)imide", "O=S(=O)(C(F)(F)F)[N-]S(=O)(=O)C(F)(F)F"),
        ("otf", "Trifluoromethanesulfonate", "O=S(=O)([O-])C(F)(F)F"),
        ("oac", "Acetate", "CC(=O)[O-]"),
        ("cl", "Chloride", "[Cl-]"),
        ("br", "Bromide", "[Br-]"),
        ("scn", "Thiocyanate", "[S-]C#N"),
        ("dca", "Dicyanamide", "N#C[N-]C#N"),
        ("meso3", "Methanesulfonate", "CS(=O)(=O)[O-]"),
        ("hso4", "Hydrogensulfate", "OS(=O)(=O)[O-]"),
        ("no3", "Nitrate", "O=[N+]([O-])[O-]"),
    ]
    il_added = 0
    for c_slug, c_name, c_smi in il_cations:
        for a_slug, a_name, a_smi in il_anions:
            if il_added >= 260 or remaining() <= 0:
                break
            if reg.add_smiles(
                pillar, f"il_{c_slug}_{a_slug}",
                f"{c_name} {a_name} Ionic Liquid",
                f"{c_smi}.{a_smi}", category="labware-assays", palette="slate_blue",
                tags=["ionic_liquid", "electrolyte", c_slug, a_slug],
                ontology=["CHEBI:50906", "ionic_liquid"],
            ):
                il_added += 1

    # --- 4B. Battery Electrolytes, Solvents & SEI Additives (~110) ---
    electrolytes = [
        ("elec_ec", "Ethylene Carbonate (EC) Battery Solvent", "O=C1OCCO1", "sage_teal"),
        ("elec_pc", "Propylene Carbonate (PC) Battery Solvent", "CC1COC(=O)O1", "sage_teal"),
        ("elec_fec", "Fluoroethylene Carbonate (FEC) SEI Additive", "O=C1OCC(F)O1", "sage_teal"),
        ("elec_dfec", "4,5-Difluoroethylene Carbonate (DFEC) SEI Additive", "O=C1OC(F)C(F)O1", "sage_teal"),
        ("elec_vc", "Vinylene Carbonate (VC) SEI Additive", "O=c1occo1", "sage_teal"),
        ("elec_vec", "4-Vinyl-1,3-dioxolan-2-one (VEC) SEI Additive", "C=CC1COC(=O)O1", "sage_teal"),
        ("elec_dmc", "Dimethyl Carbonate (DMC) Battery Solvent", "COC(=O)OC", "slate_blue"),
        ("elec_emc", "Ethyl Methyl Carbonate (EMC) Battery Solvent", "CCOC(=O)OC", "slate_blue"),
        ("elec_dec", "Diethyl Carbonate (DEC) Battery Solvent", "CCOC(=O)OCC", "slate_blue"),
        ("elec_mpc", "Methyl Propyl Carbonate (MPC) Battery Solvent", "CCCOC(=O)OC", "slate_blue"),
        ("elec_femc", "Methyl 2,2,2-Trifluoroethyl Carbonate (FEMC)", "COC(=O)OCC(F)(F)F", "sage_teal"),
        ("elec_dme_monoglyme", "1,2-Dimethoxyethane (DME / Monoglyme)", "COCCOC", "slate_blue"),
        ("elec_diglyme", "Bis(2-methoxyethyl) Ether (Diglyme / G2)", "COCCOCCOC", "slate_blue"),
        ("elec_triglyme", "Triethylene Glycol Dimethyl Ether (Triglyme / G3)", "COCCOCCOCCOC", "slate_blue"),
        ("elec_tetraglyme", "Tetraethylene Glycol Dimethyl Ether (Tetraglyme / G4)", "COCCOCCOCCOCCOC", "slate_blue"),
        ("elec_dol_dioxolane", "1,3-Dioxolane (DOL) Li-S Battery Solvent", "C1COCO1", "slate_blue"),
        ("elec_2_methf", "2-Methyltetrahydrofuran (2-MeTHF) Solvent", "CC1CCCO1", "slate_blue"),
        ("elec_tte_fluorinated_ether", "1,1,2,2-Tetrafluoroethyl 2,2,3,3-Tetrafluoropropyl Ether (TTE)", "FC(F)C(F)(F)OCC(F)(F)C(F)F", "sage_teal"),
        ("elec_sulfolane", "Sulfolane (Tetramethylene Sulfone) High-Voltage Solvent", "O=S1(=O)CCCC1", "muted_ochre"),
        ("elec_ems_sulfone", "Ethyl Methyl Sulfone (EMS) Electrolyte Solvent", "CCS(=O)(=O)C", "muted_ochre"),
        ("elec_dms_sulfone", "Dimethyl Sulfone (DMS) Electrolyte Solvent", "CS(=O)(=O)C", "muted_ochre"),
        ("elec_adiponitrile", "Adiponitrile (ADN) High-Voltage Electrolyte Solvent", "N#CCCCCC#N", "dusty_plum"),
        ("elec_glutaronitrile", "Glutaronitrile (GLN) Electrolyte Solvent", "N#CCCCC#N", "dusty_plum"),
        ("elec_succinonitrile", "Succinonitrile (SN) Plastic Crystal Electrolyte", "N#CCCC#N", "dusty_plum"),
        ("elec_13_propane_sultone", "1,3-Propane Sultone (PS) SEI Additive", "O=S1(=O)CCCO1", "terracotta"),
        ("elec_13_propene_sultone", "1,3-Propene Sultone (PES) SEI Additive", "O=S1(=O)C=CCO1", "terracotta"),
        ("elec_dtd_ethylene_sulfate", "1,3,2-Dioxathiolane 2,2-Dioxide (DTD) Electrolyte Additive", "O=S1(=O)OCCO1", "terracotta"),
        ("elec_lipf6", "Lithium Hexafluorophosphate (LiPF6) Battery Salt", "[Li+].F[P-](F)(F)(F)(F)F", "terracotta"),
        ("elec_libf4", "Lithium Tetrafluoroborate (LiBF4) Battery Salt", "[Li+].F[B-](F)(F)F", "terracotta"),
        ("elec_liclo4", "Lithium Perchlorate (LiClO4) Battery Salt", "[Li+].[O-][Cl](=O)(=O)=O", "terracotta"),
        ("elec_litfsi", "Lithium Bis(trifluoromethanesulfonyl)imide (LiTFSI)", "[Li+].O=S(=O)(C(F)(F)F)[N-]S(=O)(=O)C(F)(F)F", "terracotta"),
        ("elec_lifsi", "Lithium Bis(fluorosulfonyl)imide (LiFSI)", "[Li+].O=S(=O)(F)[N-]S(=O)(=O)F", "terracotta"),
        ("elec_libob", "Lithium Bis(oxalato)borate (LiBOB) Battery Salt", "[Li+].O=C1OC(=O)O[B-]21OC(=O)C(=O)O2", "terracotta"),
        ("elec_lidfob", "Lithium Difluoro(oxalato)borate (LiDFOB)", "[Li+].O=C1OC(=O)[B-](F)(F)O1", "terracotta"),
        ("elec_liotf", "Lithium Trifluoromethanesulfonate (LiOTf)", "[Li+].O=S(=O)([O-])C(F)(F)F", "terracotta"),
        ("elec_napf6", "Sodium Hexafluorophosphate (NaPF6) Na-Ion Salt", "[Na+].F[P-](F)(F)(F)(F)F", "muted_ochre"),
        ("elec_natfsi", "Sodium Bis(trifluoromethanesulfonyl)imide (NaTFSI)", "[Na+].O=S(=O)(C(F)(F)F)[N-]S(=O)(=O)C(F)(F)F", "muted_ochre"),
        ("elec_nafsi", "Sodium Bis(fluorosulfonyl)imide (NaFSI)", "[Na+].O=S(=O)(F)[N-]S(=O)(=O)F", "muted_ochre"),
        ("elec_kpf6", "Potassium Hexafluorophosphate (KPF6) K-Ion Salt", "[K+].F[P-](F)(F)(F)(F)F", "dusty_plum"),
        ("elec_ktfsi", "Potassium Bis(trifluoromethanesulfonyl)imide (KTFSI)", "[K+].O=S(=O)(C(F)(F)F)[N-]S(=O)(=O)C(F)(F)F", "dusty_plum"),
        ("elec_kfsi", "Potassium Bis(fluorosulfonyl)imide (KFSI)", "[K+].O=S(=O)(F)[N-]S(=O)(=O)F", "dusty_plum"),
    ]
    for sl, ti, sm, pal in electrolytes:
        reg.add_smiles(
            pillar, sl, ti, sm, category="labware-assays", palette=pal,
            tags=["battery_electrolyte", "electrochemistry"],
            ontology=["CHEBI:35224", "electrolyte"],
        )

    # --- 4C. Organoboron, Organosilicon, Organophosphorus & Organoselenium (~330) ---
    mg_groups = [
        ("methyl", "C"), ("ethyl", "CC"), ("propyl", "CCC"), ("isopropyl", "C(C)C"),
        ("butyl", "CCCC"), ("tert_butyl", "C(C)(C)C"), ("hexyl", "CCCCCC"),
        ("octyl", "CCCCCCCC"), ("cyclohexyl", "C1CCCCC1"), ("vinyl", "C=C"),
        ("allyl", "CC=C"), ("phenyl", "c1ccccc1"), ("4_tolyl", "c1ccc(C)cc1"),
        ("4_methoxyphenyl", "c1ccc(OC)cc1"), ("4_fluorophenyl", "c1ccc(F)cc1"),
        ("4_chlorophenyl", "c1ccc(Cl)cc1"), ("4_trifluoromethylphenyl", "c1ccc(C(F)(F)F)cc1"),
        ("4_cyanophenyl", "c1ccc(C#N)cc1"), ("4_nitrophenyl", "c1ccc([N+](=O)[O-])cc1"),
        ("benzyl", "Cc1ccccc1"), ("2_thienyl", "c1ccsc1"), ("2_furyl", "c1ccoc1"),
        ("3_pyridyl", "c1ccncc1"), ("naphthyl", "c1ccc2ccccc2c1"),
    ]
    for gn, gs in mg_groups:
        if remaining() <= 0:
            return
        # Organoboron: boronic acid, pinacol boronate, potassium trifluoroborate
        reg.add_smiles(
            pillar, f"boron_{gn}_boronic_acid",
            f"{gn.replace('_', ' ').title()}boronic Acid",
            f"{gs}B(O)O", palette="terracotta",
            tags=["organoboron", "boronic_acid", "suzuki", gn],
            ontology=["CHEBI:33572", "organoboron"],
        )
        reg.add_smiles(
            pillar, f"boron_{gn}_pinacol_boronate",
            f"{gn.replace('_', ' ').title()}boronic Acid Pinacol Ester (Bpin)",
            f"{gs}B1OC(C)(C)C(C)(C)O1", palette="terracotta",
            tags=["organoboron", "boronate_ester", "bpin", gn],
            ontology=["CHEBI:33572", "organoboron"],
        )
        reg.add_smiles(
            pillar, f"boron_{gn}_trifluoroborate_k",
            f"Potassium {gn.replace('_', ' ').title()}trifluoroborate (RBF3K)",
            f"[K+].{gs}[B-](F)(F)F", palette="sage_teal",
            tags=["organoboron", "trifluoroborate", gn],
            ontology=["CHEBI:33572", "organoboron"],
        )
        # Organosilicon: triethoxysilane, trimethoxysilane, trichlorosilane, trimethylsilane, silanol
        reg.add_smiles(
            pillar, f"silicon_{gn}_triethoxysilane",
            f"{gn.replace('_', ' ').title()}triethoxysilane Surface-Coupling Agent",
            f"{gs}[Si](OCC)(OCC)OCC", palette="lab_graphite",
            tags=["organosilicon", "alkoxysilane", "silane", gn],
            ontology=["CHEBI:33575", "organosilicon"],
        )
        reg.add_smiles(
            pillar, f"silicon_{gn}_trimethoxysilane",
            f"{gn.replace('_', ' ').title()}trimethoxysilane",
            f"{gs}[Si](OC)(OC)OC", palette="lab_graphite",
            tags=["organosilicon", "alkoxysilane", gn],
            ontology=["CHEBI:33575", "organosilicon"],
        )
        reg.add_smiles(
            pillar, f"silicon_{gn}_trichlorosilane",
            f"{gn.replace('_', ' ').title()}trichlorosilane",
            f"{gs}[Si](Cl)(Cl)Cl", palette="lab_graphite",
            tags=["organosilicon", "chlorosilane", gn],
            ontology=["CHEBI:33575", "organosilicon"],
        )
        reg.add_smiles(
            pillar, f"silicon_{gn}_dimethylsilanol",
            f"{gn.replace('_', ' ').title()}dimethylsilanol",
            f"{gs}[Si](C)(C)O", palette="lab_graphite",
            tags=["organosilicon", "silanol", gn],
            ontology=["CHEBI:33575", "organosilicon"],
        )
        # Organophosphorus: phosphonic acid, diethyl phosphonate, phosphine oxide, phosphine sulfide
        reg.add_smiles(
            pillar, f"phosphorus_{gn}_phosphonic_acid",
            f"{gn.replace('_', ' ').title()}phosphonic Acid",
            f"{gs}P(=O)(O)O", palette="dusty_plum",
            tags=["organophosphorus", "phosphonic_acid", gn],
            ontology=["CHEBI:37144", "organophosphorus"],
        )
        reg.add_smiles(
            pillar, f"phosphorus_diethyl_{gn}_phosphonate",
            f"Diethyl {gn.replace('_', ' ').title()}phosphonate",
            f"{gs}P(=O)(OCC)OCC", palette="dusty_plum",
            tags=["organophosphorus", "phosphonate", gn],
            ontology=["CHEBI:37144", "organophosphorus"],
        )
        reg.add_smiles(
            pillar, f"phosphorus_{gn}_diphenylphosphine_oxide",
            f"{gn.replace('_', ' ').title()}diphenylphosphine Oxide",
            f"{gs}P(=O)(c1ccccc1)c1ccccc1", palette="dusty_plum",
            tags=["organophosphorus", "phosphine_oxide", gn],
            ontology=["CHEBI:37144", "organophosphorus"],
        )
        reg.add_smiles(
            pillar, f"phosphorus_{gn}_diphenylphosphine_sulfide",
            f"{gn.replace('_', ' ').title()}diphenylphosphine Sulfide",
            f"{gs}P(=S)(c1ccccc1)c1ccccc1", palette="muted_ochre",
            tags=["organophosphorus", "phosphine_sulfide", gn],
            ontology=["CHEBI:37144", "organophosphorus"],
        )
        # Organoselenium: selenol, methyl selenide, symmetric diselenide, ebselen analog
        reg.add_smiles(
            pillar, f"selenium_{gn}_selenol",
            f"{gn.replace('_', ' ').title()}selenol",
            f"{gs}[SeH]", palette="muted_ochre",
            tags=["organoselenium", "selenol", "redox", gn],
            ontology=["CHEBI:33576", "organoselenium"],
        )
        reg.add_smiles(
            pillar, f"selenium_{gn}_diselenide",
            f"Di({gn.replace('_', ' ')}) Diselenide (GPx Mimic)",
            f"{gs}[Se][Se]{gs}", palette="muted_ochre",
            tags=["organoselenium", "diselenide", "antioxidant", gn],
            ontology=["CHEBI:33576", "organoselenium"],
        )
        reg.add_smiles(
            pillar, f"selenium_ebselen_n_{gn}",
            f"2-{gn.replace('_', ' ').title()}-1,2-benzisoselenazol-3(2H)-one (Ebselen Analog)",
            f"O=C1c2ccccc2[Se]N1{gs}", palette="muted_ochre",
            tags=["organoselenium", "ebselen", "gpx_mimic", gn],
            ontology=["CHEBI:33576", "organoselenium"],
        )

    # Classic main-group landmarks (silanes, siloxanes, bisphosphonates, cyclophosphazenes, boranes, organotin/arsenic)
    mg_landmarks = [
        ("si_teos", "Tetraethyl Orthosilicate (TEOS) Sol-Gel Precursor", "CCO[Si](OCC)(OCC)OCC", "lab_graphite"),
        ("si_tmos", "Tetramethyl Orthosilicate (TMOS) Sol-Gel Precursor", "CO[Si](OC)(OC)OC", "lab_graphite"),
        ("si_aptes", "3-Aminopropyltriethoxysilane (APTES) Surface Linker", "CCO[Si](OCC)(OCC)CCCN", "lab_graphite"),
        ("si_mptms", "3-Mercaptopropyltrimethoxysilane (MPTMS) Surface Linker", "CO[Si](OC)(OC)CCCS", "lab_graphite"),
        ("si_gptms", "3-Glycidoxypropyltrimethoxysilane (GPTMS) Surface Linker", "CO[Si](OC)(OC)CCCOCC1CO1", "lab_graphite"),
        ("si_hmds", "Hexamethyldisilazane (HMDS) Silylating Reagent", "C[Si](C)(C)N[Si](C)(C)C", "lab_graphite"),
        ("si_d3_cyclosiloxane", "Hexamethylcyclotrisiloxane (D3)", "C[Si]1(C)O[Si](C)(C)O[Si](C)(C)O1", "lab_graphite"),
        ("si_d4_cyclosiloxane", "Octamethylcyclotetrasiloxane (D4)", "C[Si]1(C)O[Si](C)(C)O[Si](C)(C)O[Si](C)(C)O1", "lab_graphite"),
        ("si_tbs_chloride", "tert-Butyldimethylsilyl Chloride (TBSCl)", "CC(C)(C)[Si](C)(C)Cl", "lab_graphite"),
        ("si_tips_chloride", "Triisopropylsilyl Chloride (TIPSCl)", "CC(C)[Si](Cl)(C(C)C)C(C)C", "lab_graphite"),
        ("b_bcf_tris_c6f5", "Tris(pentafluorophenyl)borane (B(C6F5)3 Lewis Acid)", "Fc1c(F)c(F)c(B(c2c(F)c(F)c(F)c(F)c2F)c2c(F)c(F)c(F)c(F)c2F)c(F)c1F", "sage_teal"),
        ("b_9bbn_borane", "9-Borabicyclo[3.3.1]nonane (9-BBN Hydroboration Reagent)", "B1C2CCCC1CCC2", "terracotta"),
        ("b_catecholborane", "Catecholborane (1,3,2-Benzodioxaborole)", "B1Oc2ccccc2O1", "terracotta"),
        ("b_benzoxaborole", "Benzoxaborole (Tavaborole Core)", "OB1OCc2ccccc21", "terracotta"),
        ("b_ammonia_borane", "Ammonia Borane (Hydrogen Storage Material)", "[BH3-][NH3+]", "terracotta"),
        ("p_hccp_cyclophosphazene", "Hexachlorocyclotriphosphazene (N3P3Cl6)", "ClP1(Cl)=NP(Cl)(Cl)=NP(Cl)(Cl)=N1", "dusty_plum"),
        ("p_alendronate", "Alendronic Acid (Nitrogen-Containing Bisphosphonate)", "NCCCC(O)(P(=O)(O)O)P(=O)(O)O", "dusty_plum"),
        ("p_zoledronate", "Zoledronic Acid (Imidazole Bisphosphonate)", "O=P(O)(O)C(O)(Cn1ccnc1)P(=O)(O)O", "dusty_plum"),
        ("p_etidronate", "Etidronic Acid (HEDP Bisphosphonate)", "CC(O)(P(=O)(O)O)P(=O)(O)O", "dusty_plum"),
        ("p_pyrophosphoric_acid", "Pyrophosphoric Acid (Diphosphoric Acid)", "O=P(O)(O)OP(=O)(O)O", "dusty_plum"),
        ("p_triphosphoric_acid", "Triphosphoric Acid (Inorganic Polyphosphate)", "O=P(O)(O)OP(=O)(O)OP(=O)(O)O", "dusty_plum"),
        ("sn_tributyltin_hydride", "Tributyltin Hydride (Bu3SnH Radical Reagent)", "CCCC[SnH](CCCC)CCCC", "lab_graphite"),
        ("sn_tetramethyltin", "Tetramethyltin (Stille Reagent Core)", "C[Sn](C)(C)C", "lab_graphite"),
        ("as_triphenylarsine", "Triphenylarsine (AsPh3 Main-Group Ligand)", "c1ccc([As](c2ccccc2)c2ccccc2)cc1", "dusty_plum"),
        ("se_selenocysteine", "L-Selenocysteine (21st Proteinogenic Amino Acid)", "NC(C[SeH])C(=O)O", "muted_ochre"),
        ("se_selenomethionine", "L-Selenomethionine (Bioinorganic Selenoamino Acid)", "C[Se]CCC(N)C(=O)O", "muted_ochre"),
    ]
    for sl, ti, sm, pal in mg_landmarks:
        reg.add_smiles(
            pillar, sl, ti, sm, palette=pal,
            tags=["main_group", "inorganic_reagent"],
            ontology=["CHEBI:33250", "main_group_compound"],
        )

    # --- 4D. Biodegradable LNP Ionizable Amino-Lipids (~300, fills exact remainder of Pillar 4) ---
    # Architecture: Head-Amine — Linker — Biodegradable Ester/Carbonate/Disulfide/Amide — Branched/Linear Lipid Tails
    lnp_heads = [
        ("dma_c2", "2-(Dimethylamino)ethyl", "CN(C)CC"),
        ("dma_c3", "3-(Dimethylamino)propyl", "CN(C)CCC"),
        ("dma_c4", "4-(Dimethylamino)butyl", "CN(C)CCCC"),
        ("dea_c2", "2-(Diethylamino)ethyl", "CCN(CC)CC"),
        ("dea_c3", "3-(Diethylamino)propyl", "CCN(CC)CCC"),
        ("pyrr_c2", "2-(Pyrrolidin-1-yl)ethyl", "C1CCN(CC1)CC"),
        ("pip_c2", "2-(Piperidin-1-yl)ethyl", "C1CCN(CC1)CCC"),
        ("morph_c2", "2-(Morpholin-4-yl)ethyl", "C1COCCN1CC"),
        ("mepipz_c2", "2-(4-Methylpiperazin-1-yl)ethyl", "CN1CCN(CC1)CC"),
        ("im_c2", "2-(Imidazol-1-yl)ethyl", "c1cn(cn1)CC"),
    ]
    lnp_tails = [
        ("c8_octyl", "Octyl", "CCCCCCCC"),
        ("c10_decyl", "Decyl", "CCCCCCCCCC"),
        ("c12_dodecyl", "Dodecyl", "CCCCCCCCCCCC"),
        ("c14_tetradecyl", "Tetradecyl", "CCCCCCCCCCCCCC"),
        ("br_2et_hex", "2-Ethylhexyl", "CC(CC)CCCC"),
        ("br_2bu_oct", "2-Butyloctyl", "CC(CCCC)CCCCCC"),
        ("br_2hex_dec", "2-Hexyldecyl", "CC(CCCCCC)CCCCCCCC"),
        ("unsat_oleyl", "cis-9-Octadecenyl", "CCCCCCCC/C=C\\CCCCCCCC"),
        ("unsat_linoleyl", "cis-9,12-Octadecadienyl", "CCCCC/C=C\\C/C=C\\CCCCCCCC"),
    ]
    # Type 1: Hydroxyalkylamino bis-ester ionizable lipids (SM-102 / ALC-0315 generic class)
    alc_heads = [
        ("2_hydroxyethyl", "OCC"), ("3_hydroxypropyl", "OCCC"),
        ("4_hydroxybutyl", "OCCCC"), ("5_hydroxypentyl", "OCCCCC"),
        ("2_dimethylaminoethyl", "CN(C)CC"), ("3_dimethylaminopropyl", "CN(C)CCC"),
        ("2_diethylaminoethyl", "CCN(CC)CC"), ("2_piperidinoethyl", "C1CCN(CC1)CC"),
        ("2_morpholinoethyl", "C1COCCN1CC"), ("2_pyrrolidinoethyl", "C1CCN(CC1)CC"),
    ]
    spacers = [("c5", "CCCCC"), ("c6", "CCCCCC"), ("c7", "CCCCCCC"), ("c4", "CCCC")]
    for hn, h_smi in alc_heads:
        for sp_n, sp_s in spacers:
            for tn, t_name, t_smi in lnp_tails:
                if remaining() <= 0:
                    return
                smi = f"{h_smi}N({sp_s}C(=O)O{t_smi}){sp_s}C(=O)O{t_smi}"
                reg.add_smiles(
                    pillar, f"lnp_ester_{hn}_{sp_n}_{tn}",
                    f"Biodegradable {hn.replace('_', '-')} Bis({t_name} Ester) Ionizable Lipid",
                    smi, palette="sage_teal",
                    tags=["lnp", "ionizable_lipid", "mrna_delivery", "biodegradable", tn],
                    ontology=["CHEBI:18059", "ionizable_lipid"],
                )

    # Type 2: Disulfide-cleavable & ketal/carbonate ionizable lipids
    for hn, h_name, h_smi in lnp_heads:
        for tn, t_name, t_smi in lnp_tails:
            if remaining() <= 0:
                return
            # Disulfide biodegradable LNP lipid
            smi_ss = f"{h_smi}N(CCSSC(=O)O{t_smi})CCSSC(=O)O{t_smi}"
            reg.add_smiles(
                pillar, f"lnp_disulfide_{hn}_{tn}",
                f"Redox-Responsive {h_name} Disulfide-{t_name} Ionizable Lipid",
                smi_ss, palette="muted_ochre",
                tags=["lnp", "ionizable_lipid", "disulfide", "mrna_delivery", tn],
                ontology=["CHEBI:18059", "ionizable_lipid"],
            )
            if remaining() <= 0:
                return
            # Carbonate-linked biodegradable LNP lipid
            smi_carb = f"{h_smi}OC(=O)OCC(COC(=O)O{t_smi})OC(=O)O{t_smi}"
            reg.add_smiles(
                pillar, f"lnp_carbonate_{hn}_{tn}",
                f"Acid-Labile {h_name} Bis({t_name} Carbonate) Ionizable Lipid",
                smi_carb, palette="terracotta",
                tags=["lnp", "ionizable_lipid", "carbonate", "mrna_delivery", tn],
                ontology=["CHEBI:18059", "ionizable_lipid"],
            )
            if remaining() <= 0:
                return
            # Amide-linked ionizable lipid
            smi_am = f"{h_smi}N(CCCC(=O)N{t_smi})CCCC(=O)N{t_smi}"
            reg.add_smiles(
                pillar, f"lnp_amide_{hn}_{tn}",
                f"{h_name} Bis({t_name} Amide) Ionizable Lipid",
                smi_am, palette="dusty_plum",
                tags=["lnp", "ionizable_lipid", "amide", "mrna_delivery", tn],
                ontology=["CHEBI:18059", "ionizable_lipid"],
            )


def main() -> None:
    reg = ShardRegistry()
    build_pillar_1_coordination(reg, target=1600)
    build_pillar_2_polymers(reg, target=1400)
    build_pillar_3_mof_ligands(reg, target=1000)
    build_pillar_4_maingroup_il_lnp(reg, target=5000 - len(reg.records))

    print(f"Generated total={len(reg.records)} pillar_counts={reg.pillar_counts} "
          f"skipped_dup_geom={reg.skipped_dup_geom} skipped_invalid={reg.skipped_invalid}")

    assert len(reg.records) == 5000, f"Expected 5000 records, got {len(reg.records)}"
    assert len(reg.seen_full) == 5000, f"Expected 5000 unique full hashes, got {len(reg.seen_full)}"
    assert len(reg.seen_geom) >= 5000, f"Expected >= 5000 unique geom hashes, got {len(reg.seen_geom)}"

    summary = kit.write_v2_shard(
        20,
        reg.records,
        PREFIX,
        5000,
        DOMAIN_TITLE,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
