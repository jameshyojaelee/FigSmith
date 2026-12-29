#!/usr/bin/env python3
"""FigSmith V3 Icon Expansion — Shard 16:
Next-Gen Medicinal Chemistry — Macrocycles, Targeted Degraders, ADC Linkers/Payloads,
Bioorthogonal Click & Radioligand Chelators (1,000 net-new valence-verified CC0-1.0 icons).

Generates 1,000 chemically authentic, valence-verified, structurally distinct 2D Editorial
Flat-Scientific molecular icons (prefix `fs_ed_ch3_`) via `chem_kit.smiles_to_svg(..., validate=True)`
and writes:
  corpus/editorial_scientific/expansion_v3/shard_v3_16.jsonl.zst (zstd -11)

Strict quality gates enforced before writing:
  - Exact 1,000 icons across 8 next-gen medicinal chemistry pillars
  - Prefix `fs_ed_ch3_`, valid visual categories, zero brand/trademark names
  - 100% valence-verified with exact Hill `formula`, `smiles`, and `mw`
  - 0 `svg_kit.lint_svg_str` errors
  - 1,000/1,000 unique full SVG hashes, comment-stripped geometry hashes & colorless geometry hashes
  - 0 SMILES or geometry hash collisions against all 40,000 V2 chemistry icons (shard_v2_13..20)
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

THIS_DIR = Path(__file__).resolve().parent
REPO_ROOT = THIS_DIR.parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(THIS_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import chem_kit as ck
import svg_kit as kit
from ingest_common import VALID_VISUAL_CATEGORIES, check_trademark

PREFIX = "fs_ed_ch3_"
TARGET_COUNT = 1000
DOMAIN_TITLE = (
    "Next-Gen Medicinal Chemistry: Macrocycles, Targeted Degraders, "
    "ADC Linkers/Payloads, Bioorthogonal Click & Radioligand Chelators"
)
V2_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_50k"
OUT_DIR = REPO_ROOT / "corpus" / "editorial_scientific" / "expansion_v3"
OUT_PATH = OUT_DIR / "shard_v3_16.jsonl.zst"

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_COLOR_ATTR_RE = re.compile(r'\s(?:fill|stroke)="[^"]*"')
_HEX_RE = re.compile(r"#[0-9a-fA-F]{3,8}")

# Extra pharmaceutical / biotech brand-name guard (zero commercial trademarks in titles/IDs)
PHARMA_TRADEMARK_DENYLIST: Tuple[str, ...] = (
    "protac",
    "revlimid",
    "pomalyst",
    "thalomid",
    "enhertu",
    "trodelvy",
    "adcetris",
    "kadcyla",
    "padcev",
    "polivy",
    "elahere",
    "tagrisso",
    "imbruvica",
    "lumakras",
    "krazati",
    "paxlovid",
    "pluvicto",
    "lutathera",
    "gadavist",
    "dotarem",
    "omniscan",
    "magnevist",
    "onpattro",
    "spikevax",
    "comirnaty",
    "velcade",
    "kyprolis",
    "ninlaro",
    "calquence",
    "brukinsa",
    "lorbrena",
    "vonjo",
    "olysio",
    "zepatier",
    "celmod",
)


def clean_slug(text: str) -> str:
    s = _NON_ALNUM_RE.sub("_", text.lower()).strip("_")
    s = re.sub(r"_+", "_", s)
    return s


def check_extra_trademark(iid: str, title: str, tags: Sequence[str] = ()) -> Optional[str]:
    tag_str = " ".join(str(t) for t in tags)
    tm = check_trademark(iid, f"{title} {tag_str}".strip(), "FigSmith Editorial")
    if tm:
        return tm
    combined = f"{iid.lower()} {title.lower()} {tag_str.lower()}"
    for term in PHARMA_TRADEMARK_DENYLIST:
        if re.search(rf"\b{re.escape(term)}\b", combined) or term in iid.lower():
            return f"pharma_trademark:{term}"
    return None


def load_v2_chemistry_baseline() -> Tuple[Set[str], Set[str], Set[str]]:
    """Load existing SMILES, Fixed-H InChIKeys, and SVG geometry hashes from V2 shards 13..20."""
    v2_smiles: Set[str] = set()
    v2_geom: Set[str] = set()
    v2_ik: Set[str] = set()
    for idx in range(13, 21):
        shard_path = V2_DIR / f"shard_v2_{idx:02d}.jsonl.zst"
        assert shard_path.exists(), f"Missing V2 chemistry shard for dedup: {shard_path}"
        raw = subprocess.run(
            ["zstd", "-d", "-c", str(shard_path)],
            check=True,
            capture_output=True,
        ).stdout
        for line in raw.splitlines():
            if not line:
                continue
            rec = json.loads(line)
            smi = rec.get("smiles")
            if smi:
                v2_smiles.add(smi)
                try:
                    v2_ik.add(ck.canonical_fixed_h_inchikey(smi))
                except Exception:
                    pass
            svg = rec.get("svg", "")
            geom = kit.COMMENT_RE.sub("", svg).strip()
            v2_geom.add(hashlib.sha256(geom.encode("utf-8")).hexdigest())
    return v2_smiles, v2_geom, v2_ik


class V3ChemRegistry:
    """Validates, deduplicates (including V2 exclusion), and registers V3 molecular icons."""

    def __init__(self, v2_smiles: Set[str], v2_geom: Set[str], v2_ik: Optional[Set[str]] = None) -> None:
        self.v2_smiles = v2_smiles
        self.v2_geom = v2_geom
        self.v2_ik = set(v2_ik or ())
        self.records: List[Dict[str, Any]] = []
        self.seen_ids: Set[str] = set()
        self.seen_smiles: Set[str] = set()
        self.seen_ik: Set[str] = set()
        self.seen_full: Set[str] = set()
        self.seen_geom: Set[str] = set()
        self.seen_colorless: Set[str] = set()
        self.pillar_counts: Counter = Counter()
        self.skipped_v2_smiles = 0
        self.skipped_v2_geom = 0
        self.skipped_dup_local = 0
        self.skipped_invalid = 0
        self.invalid_samples: List[str] = []

    def count_pillar(self, pillar: str) -> int:
        return self.pillar_counts[pillar]

    def add(
        self,
        pillar: str,
        slug: str,
        title: str,
        smiles: str,
        *,
        category: str = "proteins-molecules",
        collection: str = DOMAIN_TITLE,
        palette: str = "slate_blue",
        tags: Sequence[str] = (),
        ontology: Sequence[str] = (),
        show_terminal_ch3: bool = False,
    ) -> bool:
        iid = PREFIX + clean_slug(slug)
        if len(iid) > 120:
            iid = iid[:120].rstrip("_")
        if iid in self.seen_ids or not kit.VALID_ID_RE.match(iid):
            self.skipped_dup_local += 1
            return False
        if category not in VALID_VISUAL_CATEGORIES:
            self.skipped_invalid += 1
            return False
        if check_extra_trademark(iid, title, tags):
            self.skipped_invalid += 1
            if len(self.invalid_samples) < 20:
                self.invalid_samples.append(f"TM:{iid} ({title})")
            return False
        if smiles in self.v2_smiles:
            self.skipped_v2_smiles += 1
            return False
        if smiles in self.seen_smiles:
            self.skipped_dup_local += 1
            return False
        try:
            ik = ck.canonical_fixed_h_inchikey(smiles)
            if ik in self.v2_ik:
                self.skipped_v2_smiles += 1
                return False
            if ik in self.seen_ik:
                self.skipped_dup_local += 1
                return False
            svg, formula, mw = ck.smiles_to_svg(
                smiles,
                title,
                palette=palette,
                show_terminal_ch3=show_terminal_ch3,
                validate=True,
            )
        except Exception as exc:
            self.skipped_invalid += 1
            if len(self.invalid_samples) < 20:
                self.invalid_samples.append(f"SMILES:{iid}: {exc}")
            return False

        errs = kit.lint_svg_str(svg)
        if errs:
            self.skipped_invalid += 1
            if len(self.invalid_samples) < 20:
                self.invalid_samples.append(f"LINT:{iid}: {errs}")
            return False

        h_full = hashlib.sha256(svg.encode("utf-8")).hexdigest()
        no_comment = kit.COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(no_comment.encode("utf-8")).hexdigest()
        colorless = _HEX_RE.sub("", _COLOR_ATTR_RE.sub("", no_comment)).strip()
        h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()

        if h_geom in self.v2_geom:
            self.skipped_v2_geom += 1
            return False
        if (
            h_full in self.seen_full
            or h_geom in self.seen_geom
            or h_colorless in self.seen_colorless
        ):
            self.skipped_dup_local += 1
            return False

        self.seen_ids.add(iid)
        self.seen_smiles.add(smiles)
        self.seen_ik.add(ik)
        self.seen_full.add(h_full)
        self.seen_geom.add(h_geom)
        self.seen_colorless.add(h_colorless)
        self.pillar_counts[pillar] += 1

        self.records.append(
            {
                "id": iid,
                "title": title,
                "category": category,
                "collection": collection,
                "license": "CC0-1.0",
                "palette": palette,
                "tags": list(tags),
                "ontology": list(ontology),
                "formula": formula,
                "smiles": smiles,
                "mw": mw,
                "svg": svg,
            }
        )
        return True


# =============================================================================
# PILLAR 1: Macrocycles & Cyclic Peptides (target = 140)
# All macrocycle rings kept <= 24 atoms so chem_kit SSSR renders exact polygons!
# =============================================================================

def build_pillar_1_macrocycles(reg: V3ChemRegistry, target: int = 140) -> None:
    pillar = "p1_macrocycles"
    col = "Macrocycles & Cyclic Peptides"

    def need() -> bool:
        return reg.count_pillar(pillar) < target

    # 1A. Landmark cyclic peptides, RGD/NGR motifs, disulfide loops & stapled scaffolds
    landmarks: List[Tuple[str, str, str, str, List[str]]] = [
        (
            "cyc_rgdfv_pentapeptide",
            "Cyclo(Arg-Gly-Asp-D-Phe-Val) Integrin-Binding Cyclic Pentapeptide",
            "CC(C)[C@@H]1NC(=O)[C@H](Cc2ccccc2)NC(=O)[C@@H](CC(=O)O)NC(=O)CNC(=O)[C@@H](CCCNC(=N)N)NC1=O",
            "slate_blue",
            ["macrocycle", "cyclic_peptide", "rgd", "integrin"],
        ),
        (
            "cyc_rgdfk_pentapeptide",
            "Cyclo(Arg-Gly-Asp-D-Phe-Lys) Conjugatable Cyclic Pentapeptide",
            "NCCCC[C@@H]1NC(=O)[C@H](Cc2ccccc2)NC(=O)[C@@H](CC(=O)O)NC(=O)CNC(=O)[C@@H](CCCNC(=N)N)NC1=O",
            "slate_blue",
            ["macrocycle", "cyclic_peptide", "rgd", "bioconjugation"],
        ),
        (
            "cyc_rgdyk_pentapeptide",
            "Cyclo(Arg-Gly-Asp-D-Tyr-Lys) Cyclic Pentapeptide",
            "NCCCC[C@@H]1NC(=O)[C@H](Cc2ccc(O)cc2)NC(=O)[C@@H](CC(=O)O)NC(=O)CNC(=O)[C@@H](CCCNC(=N)N)NC1=O",
            "slate_blue",
            ["macrocycle", "cyclic_peptide", "rgd", "tyrosine"],
        ),
        (
            "cyc_rgd_nmeval_pentapeptide",
            "Cyclo(Arg-Gly-Asp-D-Phe-N-Me-Val) N-Methylated Integrin Ligand",
            "CC(C)[C@@H]1N(C)C(=O)[C@H](Cc2ccccc2)NC(=O)[C@@H](CC(=O)O)NC(=O)CNC(=O)[C@@H](CCCNC(=N)N)NC1=O",
            "slate_blue",
            ["macrocycle", "cyclic_peptide", "n_methylated", "rgd"],
        ),
        (
            "cyc_cngrc_disulfide",
            "Cyclo(Cys-Asn-Gly-Arg-Cys) Disulfide-Bridged NGR Peptidomimetic",
            "NC(=O)C[C@@H]1NC(=O)[C@@H](N)CSSC[C@H](C(=O)O)NC(=O)[C@@H](CCCNC(=N)N)NC(=O)CNC1=O",
            "muted_ochre",
            ["macrocycle", "disulfide", "cyclic_peptide", "ngr"],
        ),
        (
            "cyc_crgdc_disulfide",
            "Cyclo(Cys-Arg-Gly-Asp-Cys) Disulfide-Bridged RGD Peptidomimetic",
            "O=C(O)C[C@@H]1NC(=O)CNC(=O)[C@@H](CCCNC(=N)N)NC(=O)[C@@H](N)CSSC[C@H](C(=O)O)NC1=O",
            "muted_ochre",
            ["macrocycle", "disulfide", "cyclic_peptide", "rgd"],
        ),
        (
            "cyc_c_phe_trp_lys_c_disulfide",
            "Somatostatin-Inspired Disulfide Cyclic Tetrapeptide (Cys-Phe-Trp-Cys)",
            "N[C@@H]1CSSC[C@H](C(=O)O)NC(=O)[C@@H](Cc2c[nH]c3ccccc23)NC(=O)[C@@H](Cc2ccccc2)NC1=O",
            "muted_ochre",
            ["macrocycle", "disulfide", "peptidomimetic", "somatostatin_motif"],
        ),
        (
            "cyc_c_ala_pro_c_disulfide",
            "Disulfide-Bridged Cys-Ala-Pro-Cys Beta-Turn Macrocycle",
            "C[C@@H]1NC(=O)[C@@H](N)CSSC[C@H](C(=O)O)NC(=O)[C@@H]2CCCN2C1=O",
            "muted_ochre",
            ["macrocycle", "disulfide", "beta_turn"],
        ),
        (
            "cyc_c_val_gly_c_disulfide",
            "Disulfide-Bridged Cys-Val-Gly-Cys Peptidomimetic Loop",
            "CC(C)[C@@H]1NC(=O)[C@@H](N)CSSC[C@H](C(=O)O)NC(=O)CNC1=O",
            "muted_ochre",
            ["macrocycle", "disulfide", "cyclic_peptide"],
        ),
        (
            "cyc_c_leu_ser_c_disulfide",
            "Disulfide-Bridged Cys-Leu-Ser-Cys Peptidomimetic Loop",
            "CC(C)C[C@@H]1NC(=O)[C@@H](N)CSSC[C@H](C(=O)O)NC(=O)[C@@H](CO)NC1=O",
            "muted_ochre",
            ["macrocycle", "disulfide", "cyclic_peptide"],
        ),
        # Macrocyclic kinase inhibitor scaffolds (12..19-membered rings)
        (
            "macrolactam_aminopyridine_pyrazole_alk",
            "12-Membered Aminopyridine-Pyrazole Macrolactam Kinase Scaffold",
            "C[C@H]1Oc2cc(F)ccc2-c2c(C)nn(C)c2CN(C)C(=O)c2cc1c(N)nc2",
            "sage_teal",
            ["macrocycle", "macrolactam", "kinase_scaffold", "alk_like"],
        ),
        (
            "macrolactam_aminopyridine_chloro_kinase",
            "12-Membered Chloroaryl-Aminopyridine Macrolactam Kinase Core",
            "C[C@H]1Oc2cc(Cl)ccc2-c2c(C)nn(C)c2CN(C)C(=O)c2cc1c(N)nc2",
            "sage_teal",
            ["macrocycle", "macrolactam", "kinase_scaffold"],
        ),
        (
            "macrolactam_aminopyridine_cn_kinase",
            "12-Membered Cyano-Pyrazole-Aminopyridine Macrolactam Kinase Core",
            "C[C@H]1Oc2cc(F)ccc2-c2c(C#N)nn(C)c2CN(C)C(=O)c2cc1c(N)nc2",
            "sage_teal",
            ["macrocycle", "macrolactam", "kinase_scaffold"],
        ),
        (
            "macrolactam_aminopyrimidine_ether_jak",
            "19-Membered Aminopyrimidine-Ether Macrocyclic Kinase Scaffold",
            "O1CC/C=C/COc2cccc(-c3ccnc(Nc4ccc(O1)cc4)n3)c2",
            "sage_teal",
            ["macrocycle", "pyrimidine", "kinase_scaffold", "rcm_macrocycle"],
        ),
        (
            "macrolactam_indazole_urea_kinase",
            "15-Membered Indazole-Amide Macrocyclic Kinase Scaffold",
            "O=C1NCCCCOc2cccc(-c3c4ccccc4n(CC1)n3)c2",
            "sage_teal",
            ["macrocycle", "macrolactam", "indazole", "kinase_scaffold"],
        ),
        (
            "macrolactam_pyrrolopyrimidine_ether",
            "13-Membered Pyrrolopyrimidine-Ether Macrocyclic Kinase Core",
            "O1CCCCOc2cccc(-c3ncnc4[nH]cc(C1)c34)c2",
            "sage_teal",
            ["macrocycle", "pyrrolopyrimidine", "kinase_scaffold"],
        ),
        (
            "macrolactam_quinazoline_peg_kinase",
            "16-Membered Quinazoline-Oligoether Macrocyclic Kinase Core",
            "O1CCOCCOc2ccc3ncnc(Nc4cccc1c4)c3c2",
            "sage_teal",
            ["macrocycle", "quinazoline", "kinase_scaffold"],
        ),
        (
            "macrolactam_imidazopyridazine_kinase",
            "14-Membered Imidazopyridazine Macrolactam Kinase Scaffold",
            "O=C1NCCCCc2ccnn3c2ncc3-c2cccc(O1)c2",
            "sage_teal",
            ["macrocycle", "macrolactam", "kinase_scaffold"],
        ),
        # Stapled alpha-helix hydrocarbon & triazole-stapled peptidomimetic linkers
        (
            "stapled_helix_i4_c8_alkene",
            "i,i+4 All-Hydrocarbon C8-Alkene Stapled Dipeptide Macrocycle",
            "CC1(C(=O)NC(C)C(=O)NC(C)(C(=O)N)CCC/C=C/CCC1)NC(=O)C",
            "terracotta",
            ["macrocycle", "stapled_peptide", "rcm_macrocycle", "alpha_helix"],
        ),
        (
            "stapled_helix_i4_c8_saturated",
            "i,i+4 Saturated C8-Hydrocarbon Stapled Dipeptide Macrocycle",
            "CC1(C(=O)NC(C)C(=O)NC(C)(C(=O)N)CCCCCCCC1)NC(=O)C",
            "terracotta",
            ["macrocycle", "stapled_peptide", "hydrocarbon_staple"],
        ),
        (
            "stapled_helix_i4_c10_alkene",
            "i,i+4 C10-Alkene Hydrocarbon Stapled Peptidomimetic Macrocycle",
            "CC1(C(=O)NC(CC(C)C)C(=O)NC(C)(C(=O)N)CCCC/C=C/CCCC1)NC(=O)C",
            "terracotta",
            ["macrocycle", "stapled_peptide", "rcm_macrocycle"],
        ),
        (
            "stapled_helix_triazole_bridge",
            "1,2,3-Triazole-Stapled Alpha-Helix Peptidomimetic Macrocycle",
            "CC(=O)NC1(C)C(=O)NC(C)C(=O)NC(C)(CCCn2cc(CC1)nn2)C(=O)N",
            "terracotta",
            ["macrocycle", "stapled_peptide", "triazole_staple"],
        ),
        (
            "stapled_helix_meta_xylyl_bisthioether",
            "m-Xylyl Bis-Thioether Stapled Cysteine Peptidomimetic Macrocycle",
            "CC(=O)N[C@@H]1CSCc2cccc(CSCC[C@H](C(=O)N)NC(=O)[C@@H](C)NC1=O)c2",
            "terracotta",
            ["macrocycle", "stapled_peptide", "bis_thioether"],
        ),
        (
            "stapled_helix_perfluoroaryl_bisthioether",
            "Tetrafluorophenylene Bis-Thioether Stapled Peptide Macrocycle",
            "CC(=O)N[C@@H]1CSc2c(F)c(F)c(SC[C@H](C(=O)N)NC(=O)[C@@H](C)NC1=O)c(F)c2F",
            "terracotta",
            ["macrocycle", "stapled_peptide", "perfluoroaryl"],
        ),
        # Protease inhibitor P1-P3 RCM macrocycles (15-membered acylsulfonamide/proline cores)
        (
            "rcm_protease_p1p3_c15_proline",
            "15-Membered Proline-Cyclopropyl RCM Protease Macrocycle",
            "O=C1N2CCC[C@H]2C(=O)N[C@@]2(C[C@H]2/C=C\\CCCCCC1)C(=O)NS(=O)(=O)C1CC1",
            "dusty_plum",
            ["macrocycle", "rcm_macrocycle", "protease_scaffold"],
        ),
        (
            "rcm_protease_p1p3_hyp_ether",
            "15-Membered Hydroxyproline-Ether RCM Protease Macrocycle",
            "O=C1N2C[C@H](Oc3ccccc3)C[C@H]2C(=O)N[C@H](C(=O)O)CC/C=C\\CCCC1",
            "dusty_plum",
            ["macrocycle", "rcm_macrocycle", "protease_scaffold"],
        ),
    ]
    for sl, ti, sm, pal, tgs in landmarks:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="proteins-molecules", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:51026", "macrocycle"],
        )

    # 1B. N-Methylated Cyclic Tetrapeptides (12-membered rings, diverse side chains)
    # Backbone: -N(R_m1)-CH(sc1)-C(=O)-N(R_m2)-CH(sc2)-C(=O)-N(R_m3)-CH(sc3)-C(=O)-N(R_m4)-CH(sc4)-C(=O)-
    aa_sc: List[Tuple[str, str, str]] = [
        ("ala", "Ala", "C"),
        ("val", "Val", "C(C)C"),
        ("leu", "Leu", "CC(C)C"),
        ("phe", "Phe", "Cc2ccccc2"),
        ("tyr", "Tyr", "Cc2ccc(O)cc2"),
        ("ser", "Ser", "CO"),
        ("thr", "Thr", "C(O)C"),
        ("asp", "Asp", "CC(=O)O"),
        ("lys", "Lys", "CCCCN"),
        ("nle", "Nle", "CCCC"),
        ("cha", "Cha", "CC2CCCCC2"),
        ("trp", "Trp", "Cc2c[nH]c3ccccc23"),
        ("abu", "Abu", "CC"),
        ("f_phe", "4F-Phe", "Cc2ccc(F)cc2"),
    ]
    nme_patterns: List[Tuple[str, str, Tuple[str, str, str, str]]] = [
        ("nme13", "N,N'-Dimethyl", ("(C)", "", "(C)", "")),
        ("nme123", "N,N',N''-Trimethyl", ("(C)", "(C)", "(C)", "")),
        ("nme1234", "Per-N-Methylated", ("(C)", "(C)", "(C)", "(C)")),
        ("nme1", "Mono-N-Methylated", ("(C)", "", "", "")),
    ]
    tet_combos = [
        (0, 1, 3, 2), (0, 2, 3, 1), (0, 3, 4, 2), (1, 2, 3, 5), (1, 3, 6, 2),
        (2, 3, 7, 1), (2, 3, 8, 0), (0, 9, 3, 1), (1, 10, 3, 0), (0, 2, 11, 1),
        (12, 2, 3, 5), (0, 13, 2, 1), (1, 13, 4, 2), (9, 10, 3, 5), (0, 1, 11, 6),
        (2, 13, 7, 8), (5, 3, 9, 2), (6, 4, 10, 1), (12, 13, 2, 9), (0, 4, 7, 10),
    ]
    tet_count = 0
    for pat_s, pat_lbl, (m1, m2, m3, m4) in nme_patterns:
        for i1, i2, i3, i4 in tet_combos:
            if not need() or tet_count >= 45:
                break
            s1, n1, c1 = aa_sc[i1]
            s2, n2, c2 = aa_sc[i2]
            s3, n3, c3 = aa_sc[i3]
            s4, n4, c4 = aa_sc[i4]
            # Avoid ring index collisions by remapping ring digits cleanly
            c1r = c1.replace("3", "9").replace("2", "2")
            c2r = c2.replace("3", "8").replace("2", "3")
            c3r = c3.replace("3", "7").replace("2", "4")
            c4r = c4.replace("3", "6").replace("2", "5")
            smi = (
                f"N1{m1}C({c1r})C(=O)N{m2}C({c2r})C(=O)"
                f"N{m3}C({c3r})C(=O)N{m4}C({c4r})C1=O"
            )
            if reg.add(
                pillar,
                f"cyc_tetra_{pat_s}_{s1}_{s2}_{s3}_{s4}",
                f"{pat_lbl} Cyclo({n1}-{n2}-{n3}-{n4}) Cyclic Tetrapeptide",
                smi,
                category="proteins-molecules",
                collection=col,
                palette="slate_blue",
                tags=["macrocycle", "cyclic_tetrapeptide", "n_methylated", s1, s3],
                ontology=["CHEBI:23449", "cyclic_peptide"],
            ):
                tet_count += 1

    # 1C. Cyclic Pentapeptides (15-membered rings, alternating N-Me & Proline turns)
    pent_combos = [
        (0, 1, 2, 3, 5), (0, 2, 3, 4, 1), (1, 2, 3, 7, 8), (0, 3, 5, 1, 2),
        (1, 3, 6, 2, 9), (2, 4, 0, 1, 10), (0, 9, 3, 6, 2), (12, 1, 13, 5, 2),
        (0, 13, 2, 7, 1), (1, 10, 4, 0, 6), (2, 11, 0, 1, 5), (9, 3, 6, 12, 2),
        (0, 1, 4, 8, 2), (5, 2, 13, 1, 9), (6, 3, 0, 10, 2), (12, 4, 1, 7, 2),
        (0, 2, 10, 5, 13), (1, 9, 11, 0, 2), (2, 3, 8, 6, 0), (13, 1, 2, 4, 5),
    ]
    pent_count = 0
    for mode_s, mode_lbl, m_flags in (
        ("nme2", "Di-N-Methylated", ("(C)", "", "(C)", "", "")),
        ("nme3", "Tri-N-Methylated", ("(C)", "", "(C)", "", "(C)")),
    ):
        for i1, i2, i3, i4, i5 in pent_combos:
            if not need() or pent_count >= 25:
                break
            s1, n1, c1 = aa_sc[i1]
            s2, n2, c2 = aa_sc[i2]
            s3, n3, c3 = aa_sc[i3]
            s4, n4, c4 = aa_sc[i4]
            s5, n5, c5 = aa_sc[i5]
            # Only pick side chains with at most 1 ring so ring indices 2..6 never collide
            if "3" in (c1 + c2 + c3 + c4 + c5):
                continue
            c1r = c1.replace("2", "2")
            c2r = c2.replace("2", "3")
            c3r = c3.replace("2", "4")
            c4r = c4.replace("2", "5")
            c5r = c5.replace("2", "6")
            smi = (
                f"N1{m_flags[0]}C({c1r})C(=O)N{m_flags[1]}C({c2r})C(=O)"
                f"N{m_flags[2]}C({c3r})C(=O)N{m_flags[3]}C({c4r})C(=O)"
                f"N{m_flags[4]}C({c5r})C1=O"
            )
            if reg.add(
                pillar,
                f"cyc_penta_{mode_s}_{s1}_{s2}_{s3}_{s4}_{s5}",
                f"{mode_lbl} Cyclo({n1}-{n2}-{n3}-{n4}-{n5}) Cyclic Pentapeptide",
                smi,
                category="proteins-molecules",
                collection=col,
                palette="dusty_plum",
                tags=["macrocycle", "cyclic_pentapeptide", "n_methylated"],
                ontology=["CHEBI:23449", "cyclic_peptide"],
            ):
                pent_count += 1

    # 1D. Macrolactones, Macrolactams & RCM Olefinic Macrocycles (12..20-membered rings)
    ring_sizes = [
        (12, "12-Membered", "CCCCCC"),
        (13, "13-Membered", "CCCCCCC"),
        (14, "14-Membered", "CCCCCCCC"),
        (15, "15-Membered", "CCCCCCCCC"),
        (16, "16-Membered", "CCCCCCCCCC"),
        (17, "17-Membered", "CCCCCCCCCCC"),
        (18, "18-Membered", "CCCCCCCCCCCC"),
    ]
    subs = [
        ("unsub", "", ""),
        ("me", "Methyl-", "C"),
        ("oh", "Hydroxy-", "O"),
        ("meo", "Methoxy-", "OC"),
        ("f", "Fluoro-", "F"),
        ("cf3", "Trifluoromethyl-", "C(F)(F)F"),
    ]
    # Macrolactones (aryl-fused and aliphatic)
    for rsz, rlbl, chain in ring_sizes:
        if not need():
            return
        # Benzannulated macrolactone (resorcylic acid lactone-class)
        for s_slug, s_lbl, s_smi in subs[:4]:
            if not need():
                return
            sub_str = f"({s_smi})" if s_smi else ""
            smi_lactone = f"O=C1c2cc{sub_str}ccc2O{chain}O1"
            reg.add(
                pillar,
                f"benzomacrolactone_{rsz}_{s_slug}",
                f"{rsz}-Membered {s_lbl}Benzomacrolactone Scaffold",
                smi_lactone,
                category="proteins-molecules",
                collection=col,
                palette="sage_teal",
                tags=["macrocycle", "macrolactone", "benzolactone"],
                ontology=["CHEBI:25106", "macrolactone"],
            )
            if not need():
                return
            # Benzannulated macrolactam
            smi_lactam = f"O=C1c2cc{sub_str}ccc2N{chain}N1"
            reg.add(
                pillar,
                f"benzomacrolactam_{rsz}_{s_slug}",
                f"{rsz}-Membered {s_lbl}Benzomacrolactam Scaffold",
                smi_lactam,
                category="proteins-molecules",
                collection=col,
                palette="sage_teal",
                tags=["macrocycle", "macrolactam", "kinase_scaffold"],
                ontology=["CHEBI:51026", "macrolactam"],
            )

    # RCM alkene-containing macrocycles (aryl-ether, pyridine-lactam, pyrazole-amide RCM)
    rcm_linkers = [
        ("c3_e_c3", "(E)-Oct-4-ene", "CCC/C=C/CCC"),
        ("c3_z_c3", "(Z)-Oct-4-ene", "CCC/C=C\\CCC"),
        ("c2_e_c4", "(E)-Oct-3-ene", "CC/C=C/CCCC"),
        ("c4_e_c4", "(E)-Dec-5-ene", "CCCC/C=C/CCCC"),
        ("c2_e_c2", "(E)-Hex-3-ene", "CC/C=C/CC"),
        ("c3_e_c2", "(E)-Hept-3-ene", "CCC/C=C/CC"),
    ]
    rcm_cores = [
        ("phenyl_diester", "Phthalate-Core", "O=C1c2ccccc2C(=O)O{L}O1", "terracotta"),
        ("pyridine_diamide", "Pyridine-2,6-dicarboxamide", "O=C1c2cccc(n2)C(=O)N{L}N1", "slate_blue"),
        ("pyrimidine_diether", "Pyrimidine-Diether", "O1c2ccnc(n2)O{L}1", "sage_teal"),
        ("indole_lactam", "Indole-Macrolactam", "O=C1c2c[nH]c3ccccc23N{L}1", "dusty_plum"),
        ("triazole_lactam", "Triazole-Macrolactam", "O=C1c2cn({L}N1)nn2", "muted_ochre"),
        ("sulfonamide_rcm", "Aryl-Macrosulfonamide", "O=S1(=O)c2ccccc2O{L}N1", "terracotta"),
    ]
    for c_slug, c_lbl, c_tmpl, pal in rcm_cores:
        for l_slug, l_lbl, l_smi in rcm_linkers:
            if not need():
                return
            if c_slug == "indole_lactam":
                smi = f"O=C1c2ccc3[nH]cc(c3c2)O{l_smi}N1"
            elif c_slug == "triazole_lactam":
                smi = f"O=C1Nc2ccccc2-c2cn({l_smi}O1)nn2"
            else:
                smi = c_tmpl.format(L=l_smi)
            reg.add(
                pillar,
                f"rcm_{c_slug}_{l_slug}",
                f"{c_lbl} {l_lbl} RCM Macrocycle",
                smi,
                category="proteins-molecules",
                collection=col,
                palette=pal,
                tags=["macrocycle", "rcm_macrocycle", "ring_closing_metathesis", c_slug],
                ontology=["CHEBI:51026", "macrocycle"],
            )


# =============================================================================
# PILLAR 2: Targeted Protein Degraders & Molecular Glues (target = 160)
# Zero commercial trademarks (no "PROTAC" string anywhere).
# =============================================================================

def build_pillar_2_degraders(reg: V3ChemRegistry, target: int = 160) -> None:
    pillar = "p2_degraders"
    col = "Targeted Protein Degraders & Molecular Glues"

    def need() -> bool:
        return reg.count_pillar(pillar) < target

    # 2A. Landmark CRBN ligands, dihydrouracil binders, phenylglutarimide glues & VHL ligands
    landmarks: List[Tuple[str, str, str, str, List[str]]] = [
        (
            "crbn_thalidomide_glutarimide",
            "Thalidomide (Phthalimidoglutarimide CRBN Ligand)",
            "O=C1CCC(N2C(=O)c3ccccc3C2=O)C(=O)N1",
            "slate_blue",
            ["degrader", "crbn_ligand", "cereblon", "glutarimide", "molecular_glue"],
        ),
        (
            "crbn_lenalidomide_isoindolinone",
            "Lenalidomide (4-Amino-isoindolinone-glutarimide CRBN Ligand)",
            "Nc1cccc2c1CN(C1CCC(=O)NC1=O)C2=O",
            "slate_blue",
            ["degrader", "crbn_ligand", "cereblon", "molecular_glue"],
        ),
        (
            "crbn_pomalidomide_phthalimide",
            "Pomalidomide (4-Amino-phthalimidoglutarimide CRBN Ligand)",
            "Nc1cccc2c1C(=O)N(C1CCC(=O)NC1=O)C2=O",
            "slate_blue",
            ["degrader", "crbn_ligand", "cereblon", "molecular_glue"],
        ),
        (
            "crbn_5_amino_lenalidomide",
            "5-Amino-Isoindolinone-Glutarimide CRBN Exit-Vector Ligand",
            "Nc1ccc2c(c1)CN(C1CCC(=O)NC1=O)C2=O",
            "slate_blue",
            ["degrader", "crbn_ligand", "cereblon"],
        ),
        (
            "crbn_5_fluoro_lenalidomide",
            "5-Fluoro-Isoindolinone-Glutarimide CRBN Ligand",
            "Fc1ccc2c(c1)CN(C1CCC(=O)NC1=O)C2=O",
            "slate_blue",
            ["degrader", "crbn_ligand", "cereblon"],
        ),
        (
            "crbn_4_hydroxy_thalidomide",
            "4-Hydroxythalidomide CRBN Degrader Building Block",
            "Oc1cccc2c1C(=O)N(C1CCC(=O)NC1=O)C2=O",
            "slate_blue",
            ["degrader", "crbn_ligand", "cereblon"],
        ),
        (
            "crbn_5_hydroxy_lenalidomide",
            "5-Hydroxy-Isoindolinone-Glutarimide CRBN Building Block",
            "Oc1ccc2c(c1)CN(C1CCC(=O)NC1=O)C2=O",
            "slate_blue",
            ["degrader", "crbn_ligand", "cereblon"],
        ),
        (
            "crbn_iberdomide_like_morpholino",
            "Morpholinomethyl-Benzyloxy-Isoindolinone-Glutarimide CRBN Glue",
            "O=C1CCC(N2Cc3c(OCc4ccc(CN5CCOCC5)cc4)cccc3C2=O)C(=O)N1",
            "slate_blue",
            ["degrader", "molecular_glue", "crbn_ligand", "cereblon"],
        ),
        (
            "crbn_avadomide_like_quinazolinone",
            "Quinazolinone-Glutarimide CRBN Molecular Glue Scaffold",
            "Cc1nc2c(N)cccc2c(=O)n1C1CCC(=O)NC1=O",
            "slate_blue",
            ["degrader", "molecular_glue", "quinazolinone", "crbn_ligand"],
        ),
        (
            "crbn_cc885_like_chloro_urea_glue",
            "Chlorophenyl-Urea Isoindolinone-Glutarimide GSPT1 Molecular Glue",
            "O=C(Nc1ccc(Cl)cc1)NCc1cccc2c1CN(C1CCC(=O)NC1=O)C2=O",
            "slate_blue",
            ["degrader", "molecular_glue", "gspt1", "crbn_ligand"],
        ),
        (
            "crbn_phenylglutarimide_core",
            "3-(4-Aminophenyl)piperidine-2,6-dione (Phenylglutarimide CRBN Core)",
            "Nc1ccc(C2CCC(=O)NC2=O)cc1",
            "dusty_plum",
            ["degrader", "phenylglutarimide", "crbn_ligand", "molecular_glue"],
        ),
        (
            "crbn_dihydrouracil_phenyl",
            "1-(4-Aminophenyl)dihydropyrimidine-2,4-dione (Dihydrouracil CRBN Binder)",
            "Nc1ccc(N2CCC(=O)NC2=O)cc1",
            "dusty_plum",
            ["degrader", "dihydrouracil", "crbn_ligand"],
        ),
        (
            "crbn_dihydrouracil_indazole",
            "1-(1H-Indazol-5-yl)dihydropyrimidine-2,4-dione CRBN Binder",
            "O=C1CCN(c2ccc3[nH]ncc3c2)C(=O)N1",
            "dusty_plum",
            ["degrader", "dihydrouracil", "indazole", "crbn_ligand"],
        ),
        (
            "crbn_dihydrouracil_benzimidazole",
            "1-(1H-Benzimidazol-5-yl)dihydropyrimidine-2,4-dione CRBN Binder",
            "O=C1CCN(c2ccc3[nH]cnc3c2)C(=O)N1",
            "dusty_plum",
            ["degrader", "dihydrouracil", "benzimidazole", "crbn_ligand"],
        ),
        (
            "crbn_dihydrouracil_isoindolinone",
            "1-(1-Oxoisoindolin-5-yl)dihydropyrimidine-2,4-dione CRBN Ligand",
            "O=C1CCN(c2ccc3c(c2)CNC3=O)C(=O)N1",
            "dusty_plum",
            ["degrader", "dihydrouracil", "isoindolinone", "crbn_ligand"],
        ),
        (
            "crbn_indazole_glutarimide",
            "3-(1-Methyl-1H-indazol-3-yl)piperidine-2,6-dione CRBN Binder",
            "Cn1nc(C2CCC(=O)NC2=O)c2ccccc21",
            "dusty_plum",
            ["degrader", "glutarimide", "indazole", "crbn_ligand"],
        ),
        (
            "crbn_benzotriazole_glutarimide",
            "3-(1H-Benzotriazol-1-yl)piperidine-2,6-dione CRBN Binder",
            "O=C1CCC(n2nnc3ccccc32)C(=O)N1",
            "dusty_plum",
            ["degrader", "glutarimide", "benzotriazole", "crbn_ligand"],
        ),
        # VHL (von Hippel-Lindau) E3 ligase ligands
        (
            "vhl_vh032_acetyl",
            "Hydroxyproline-Methylthiazole VHL E3 Ligase Ligand (Ac-tLeu-Hyp-BnThz)",
            "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(C)=O)C(C)(C)C)cc1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline", "e3_ligase"],
        ),
        (
            "vhl_vh032_free_amine",
            "Free-Amine Hydroxyproline VHL E3 Ligase Degrader Building Block",
            "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](N)C(C)(C)C)cc1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline", "e3_ligase"],
        ),
        (
            "vhl_vh298_cyanocyclopropyl",
            "1-Cyanocyclopropyl-Capped Hydroxyproline VHL E3 Ligase Ligand",
            "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(=O)C2(C#N)CC2)C(C)(C)C)cc1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline", "e3_ligase"],
        ),
        (
            "vhl_me_benzylic_vh032",
            "(S)-Benzylic-Methylated Hydroxyproline VHL E3 Ligase Ligand",
            "Cc1ncsc1-c1ccc([C@@H](C)NC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(C)=O)C(C)(C)C)cc1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline", "e3_ligase"],
        ),
        (
            "vhl_fluorocyclopropyl_cap",
            "1-Fluorocyclopropyl-Capped Hydroxyproline VHL E3 Ligase Ligand",
            "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(=O)C2(F)CC2)C(C)(C)C)cc1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline", "fluorinated"],
        ),
        (
            "vhl_phenolic_exit_vector",
            "2-Hydroxyphenyl-Thiazole Hydroxyproline VHL Phenolic Exit-Vector Ligand",
            "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(C)=O)C(C)(C)C)c(O)c1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline", "exit_vector"],
        ),
        (
            "vhl_oxazole_isostere",
            "Methyloxazole-Bioisostere Hydroxyproline VHL E3 Ligase Ligand",
            "Cc1ncoc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(C)=O)C(C)(C)C)cc1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline", "oxazole"],
        ),
        (
            "vhl_cyclohexylglycine_analog",
            "Cyclohexylglycine-Hydroxyproline VHL E3 Ligase Ligand",
            "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(C)=O)C2CCCCC2)cc1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline"],
        ),
        (
            "vhl_isoxazole_cap",
            "3-Methylisoxazol-5-yl-Capped Hydroxyproline VHL E3 Ligase Ligand",
            "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](NC(=O)c2cc(C)no2)C(C)(C)C)cc1",
            "sage_teal",
            ["degrader", "vhl_ligand", "hydroxyproline"],
        ),
        # Non-CRBN/VHL E3 recruiter motifs (IAP, KEAP1, DCAF16, MDM2)
        (
            "e3_iap_ala_pro_thiazole_recruiter",
            "N-Methyl-Ala-Pro-Thiazole IAP E3 Ligase Recruiting Motif",
            "CN[C@@H](C)C(=O)N[C@@H](C1CCCCC1)C(=O)N1CCC[C@H]1c1nc(C(=O)c2ccccc2)cs1",
            "terracotta",
            ["degrader", "iap_ligand", "e3_ligase"],
        ),
        (
            "e3_keap1_naphthalenesulfonamide",
            "Naphthalene-1,4-bis(sulfonamide) KEAP1 E3 Ligase Recruiter",
            "COc1ccc(S(=O)(=O)Nc2ccc(NS(=O)(=O)c3ccc(OC)cc3)c3ccccc23)cc1",
            "terracotta",
            ["degrader", "keap1_ligand", "e3_ligase"],
        ),
        (
            "e3_dcaf16_covalent_recruiter",
            "Chloroacetamide-Piperidine DCAF16 Covalent E3 Recruiter Core",
            "O=C(CCl)N1CCC(C(=O)Nc2ccc(Br)cc2)CC1",
            "terracotta",
            ["degrader", "dcaf16_ligand", "covalent_e3", "e3_ligase"],
        ),
        (
            "e3_crbn_glue_benzyl_piperazine",
            "Benzyl-Piperazine Isoindolinone-Glutarimide Molecular Glue",
            "O=C1CCC(N2Cc3c(OCc4ccc(CN5CCN(C)CC5)cc4)cccc3C2=O)C(=O)N1",
            "slate_blue",
            ["degrader", "molecular_glue", "crbn_ligand"],
        ),
    ]
    for sl, ti, sm, pal, tgs in landmarks:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="clinical-medical", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:35222", "targeted_protein_degrader"],
        )

    # 2B. Substituted Phenylglutarimide & Dihydrouracil Molecular Glues (~35)
    glue_substituents = [
        ("4_f_urea", "4-Fluorophenyl-Urea", "NC(=O)Nc2ccc(F)cc2"),
        ("4_cl_urea", "4-Chlorophenyl-Urea", "NC(=O)Nc2ccc(Cl)cc2"),
        ("4_cf3_urea", "4-(Trifluoromethyl)phenyl-Urea", "NC(=O)Nc2ccc(C(F)(F)F)cc2"),
        ("3_cl_4_me_urea", "3-Chloro-4-methylphenyl-Urea", "NC(=O)Nc2ccc(C)c(Cl)c2"),
        ("4_meo_amide", "4-Methoxybenzamide", "NC(=O)c2ccc(OC)cc2"),
        ("4_cn_amide", "4-Cyanobenzamide", "NC(=O)c2ccc(C#N)cc2"),
        ("pyridine_amide", "Nicotinamide", "NC(=O)c2cccnc2"),
        ("pyrazole_amide", "Methylpyrazole-Carboxamide", "NC(=O)c2cc(C)[nH]n2"),
        ("morpholine_me", "Morpholinomethyl", "CN2CCOCC2"),
        ("piperazine_me", "4-Methylpiperazinylmethyl", "CN2CCN(C)CC2"),
        ("cyclopropyl_amide", "Cyclopropanecarboxamide", "NC(=O)C2CC2"),
        ("sulfonamide_ph", "Benzenesulfonamide", "NS(=O)(=O)c2ccccc2"),
        ("isoxazole_amide", "Isoxazole-Carboxamide", "NC(=O)c2ccon2"),
        ("benzyloxy_cn", "4-Cyanobenzyloxy", "OCc2ccc(C#N)cc2"),
        ("benzyloxy_f", "4-Fluorobenzyloxy", "OCc2ccc(F)cc2"),
    ]
    glue_cores = [
        ("isoind_4", "Isoindolinone-4-yl Glutarimide", "O=C1CCC(N2Cc3c({R})cccc3C2=O)C(=O)N1", "slate_blue"),
        ("isoind_5", "Isoindolinone-5-yl Glutarimide", "O=C1CCC(N2Cc3cc({R})ccc3C2=O)C(=O)N1", "slate_blue"),
        ("phthal_4", "Phthalimide-4-yl Glutarimide", "O=C1CCC(N2C(=O)c3cccc({R})c3C2=O)C(=O)N1", "dusty_plum"),
        ("dhu_ph", "Phenyl-Dihydrouracil", "O=C1CCN(c3ccc({R})cc3)C(=O)N1", "dusty_plum"),
        ("ph_glut", "Phenyl-Glutarimide", "O=C1CCC(c3ccc({R})cc3)C(=O)N1", "dusty_plum"),
    ]
    glue_added = 0
    for c_slug, c_lbl, c_tmpl, pal in glue_cores:
        for r_slug, r_lbl, r_smi in glue_substituents:
            if not need() or glue_added >= 45:
                break
            # Ensure ring indices in r_smi don't clash with c_tmpl (which uses 1, 2, 3)
            r_safe = r_smi.replace("2", "4")
            smi = c_tmpl.format(R=r_safe)
            if reg.add(
                pillar,
                f"glue_{c_slug}_{r_slug}",
                f"{r_lbl} {c_lbl} Molecular Glue",
                smi,
                category="clinical-medical", collection=col, palette=pal,
                tags=["degrader", "molecular_glue", "crbn_ligand", c_slug],
                ontology=["CHEBI:35222", "molecular_glue"],
            ):
                glue_added += 1

    # 2C. Rigid Piperazine, Spiro, Alkyne & PEG Degrader Linker-CRBN Conjugates (~50)
    rigid_linkers: List[Tuple[str, str, str]] = [
        ("pip_pip_c2", "Piperazine-Piperidine Rigid Linker", "N4CCN(CC5CCN(C)CC5)CC4"),
        ("pip_spiro33", "2,6-Diazaspiro[3.3]heptane Rigid Linker", "N4CC5(C4)CN(CC(=O)O)C5"),
        ("spiro35_diaz", "2,7-Diazaspiro[3.5]nonane Rigid Linker", "N4CCC5(CC4)CN(CC(=O)O)C5"),
        ("spiro35_oxa", "2-Oxa-7-azaspiro[3.5]nonane Linker", "N4CCC5(CC4)COC5"),
        ("azet_pip_rigid", "Azetidine-Piperidine Rigid Linker", "N4CCC(N5CC(C(=O)O)C5)CC4"),
        ("alkyne_c4_acid", "Hex-5-ynoic Acid Alkyne Linker", "C#CCCCC(=O)O"),
        ("alkyne_pip_rigid", "Alkynyl-Piperazine Rigid Linker", "C#CC4CCN(CC(=O)O)CC4"),
        ("alkyne_aryl_acid", "Ethynylbenzoic Acid Rigid Linker", "C#Cc4ccc(C(=O)O)cc4"),
        ("peg2_amino_acid", "PEG2-Amino Acid Degrader Linker", "NCCOCCOCC(=O)O"),
        ("peg3_amino_acid", "PEG3-Amino Acid Degrader Linker", "NCCOCCOCCOCC(=O)O"),
        ("peg4_amino_acid", "PEG4-Amino Acid Degrader Linker", "NCCOCCOCCOCCOCC(=O)O"),
        ("peg2_ether_alkyne", "PEG2-Propargyl Ether Degrader Linker", "OCCOCCOCC#C"),
        ("peg3_ether_azide", "PEG3-Azido Ether Degrader Linker", "OCCOCCOCCN=[N+]=[N-]"),
        ("c6_alkyl_acid", "Hexylamino-Carboxylic Acid Linker", "NCCCCCC(=O)O"),
        ("c8_alkyl_acid", "Octylamino-Carboxylic Acid Linker", "NCCCCCCCC(=O)O"),
        ("triazole_peg2", "Triazole-PEG2 Click Degrader Linker", "OCCn4cc(COCCOCC(=O)O)nn4"),
        ("pip_c3_amide_alkyne", "Piperazinyl-Propargylamide Linker", "N4CCN(CCC(=O)NCC#C)CC4"),
        ("bcp_rigid_amide", "Bicyclo[1.1.1]pentane Rigid Linker", "NC45CC(C4)(C5)C(=O)O"),
    ]
    crbn_vectors = [
        ("pomal_4", "4-Substituted Phthalimide-Glutarimide", "O=C1CCC(N2C(=O)c3cccc({L})c3C2=O)C(=O)N1", "slate_blue"),
        ("pomal_5", "5-Substituted Phthalimide-Glutarimide", "O=C1CCC(N2C(=O)c3ccc({L})cc3C2=O)C(=O)N1", "slate_blue"),
        ("lenal_5", "5-Substituted Isoindolinone-Glutarimide", "O=C1CCC(N2Cc3cc({L})ccc3C2=O)C(=O)N1", "terracotta"),
    ]
    link_added = 0
    for v_slug, v_lbl, v_tmpl, pal in crbn_vectors:
        for l_slug, l_lbl, l_smi in rigid_linkers:
            if not need() or link_added >= 45:
                break
            smi = v_tmpl.format(L=l_smi)
            if reg.add(
                pillar,
                f"crbn_linker_{v_slug}_{l_slug}",
                f"{v_lbl} {l_lbl} Degrader Intermediate",
                smi,
                category="clinical-medical", collection=col, palette=pal,
                tags=["degrader", "crbn_ligand", "degrader_linker", l_slug],
                ontology=["CHEBI:35222", "targeted_protein_degrader"],
            ):
                link_added += 1

    # 2D. VHL-Linker Conjugates & Full Compact Warhead-Linker-E3 Degraders (~45)
    vhl_linkers = [
        ("peg1_acid", "PEG1-Acid", "C(=O)COCC(=O)O"),
        ("peg2_acid", "PEG2-Acid", "C(=O)COCCOCC(=O)O"),
        ("peg3_acid", "PEG3-Acid", "C(=O)COCCOCCOCC(=O)O"),
        ("peg4_acid", "PEG4-Acid", "C(=O)COCCOCCOCCOCC(=O)O"),
        ("c4_acid", "C4-Diacid", "C(=O)CCCC(=O)O"),
        ("c5_acid", "C5-Diacid", "C(=O)CCCCC(=O)O"),
        ("c6_acid", "C6-Diacid", "C(=O)CCCCCC(=O)O"),
        ("c7_acid", "C7-Diacid", "C(=O)CCCCCCC(=O)O"),
        ("c8_acid", "C8-Diacid", "C(=O)CCCCCCCC(=O)O"),
        ("c10_acid", "C10-Diacid", "C(=O)CCCCCCCCCC(=O)O"),
        ("pip_acetyl", "Piperazinyl-Acetyl", "C(=O)CN3CCN(CC(=O)O)CC3"),
        ("azet_acetyl", "Azetidinyl-Acetyl", "C(=O)CN3CC(C(=O)O)C3"),
        ("alkyne_c4", "Pent-4-ynoyl", "C(=O)CCC#C"),
        ("azido_peg2", "Azido-PEG2-Acyl", "C(=O)COCCOCCN=[N+]=[N-]"),
        ("bcp_acyl", "BCP-Dicarboxyl", "C(=O)C34CC(C3)(C4)C(=O)O"),
        ("spiro_acyl", "Spiro[3.3]heptane-Acyl", "C(=O)C3CC4(C3)CC(C(=O)O)C4"),
    ]
    vhl_base_clean = "Cc1ncsc1-c1ccc(CNC(=O)[C@@H]2C[C@@H](O)CN2C(=O)[C@@H](N{X})C(C)(C)C)cc1"
    for l_slug, l_lbl, l_smi in vhl_linkers:
        if not need():
            return
        smi = vhl_base_clean.format(X=l_smi)
        reg.add(
            pillar,
            f"vhl_linker_{l_slug}",
            f"Hydroxyproline-Thiazole VHL {l_lbl} Degrader Intermediate",
            smi,
            category="clinical-medical", collection=col, palette="sage_teal",
            tags=["degrader", "vhl_ligand", "degrader_linker", l_slug],
            ontology=["CHEBI:35222", "targeted_protein_degrader"],
        )

    # Full heterobifunctional warhead-linker-CRBN / VHL degraders (kinase, BET, AR, ER motifs)
    warheads: List[Tuple[str, str, str]] = [
        ("aminopyrimidine_kinase", "Aminopyrimidine Kinase-Hinge", "Nc4ncnc5[nH]ccc45"),
        ("quinazoline_egfr", "Anilinoquinazoline Kinase", "Nc4ccc5ncnc(Nc6cccc(Cl)c6)c5c4"),
        ("isoxazole_bet", "Dimethylisoxazole Bromodomain", "Nc4ccc(-c5c(C)noc5C)cc4"),
        ("indazole_kinase", "Indazole-Amide Kinase", "NC(=O)c4ccc5[nH]ncc5c4"),
        ("cyanobenzonitrile_ar", "Cyano-Trifluoromethyl-Anilide AR", "Nc4ccc(C#N)c(C(F)(F)F)c4"),
        ("benzimidazole_kinase", "Benzimidazole Kinase-Hinge", "Nc4ccc5[nH]cnc5c4"),
        ("aminopyridine_btk", "Pyrazolopyrimidine BTK-Hinge", "Nc4ncnc5c4c(-c6ccccc6)n[nH]5"),
        ("purine_cdk", "Aminopurine CDK-Hinge", "Nc4ncnc5c4nc[nH]5"),
    ]
    spacers = [
        ("c4_amide", "C4-Amide", "CCCC(=O)"),
        ("c5_amide", "C5-Amide", "CCCCC(=O)"),
        ("c6_amide", "C6-Amide", "CCCCCC(=O)"),
        ("c8_amide", "C8-Amide", "CCCCCCCC(=O)"),
        ("peg2_amide", "PEG2-Amide", "CCOCCOCC(=O)"),
        ("pip_c2", "Piperazine-Ethyl", "CCN7CCN(CC(=O))CC7"),
    ]
    for w_slug, w_lbl, w_smi in warheads:
        for sp_slug, sp_lbl, sp_smi in spacers:
            if not need():
                return
            # Attach warhead to 5-amino-phthalimide-glutarimide CRBN ligand via amide spacer
            if sp_slug == "pip_c2":
                smi = f"O=C1CCC(N2C(=O)c3ccc(N7CCN(CCC(=O){w_smi})CC7)cc3C2=O)C(=O)N1"
            else:
                # All warheads start with an amide/aniline N so N{sp_smi}{w_smi} forms a clean amide bond
                smi = f"O=C1CCC(N2C(=O)c3ccc(N{sp_smi}{w_smi})cc3C2=O)C(=O)N1"
            reg.add(
                pillar,
                f"het_degrader_crbn_{w_slug}_{sp_slug}",
                f"{w_lbl}-{sp_lbl}-CRBN Heterobifunctional Degrader",
                smi,
                category="clinical-medical", collection=col, palette="muted_ochre",
                tags=["degrader", "heterobifunctional", "crbn_ligand", w_slug],
                ontology=["CHEBI:35222", "targeted_protein_degrader"],
            )


# =============================================================================
# PILLAR 3: ADC Payloads & Cleavable Linkers (target = 140)
# =============================================================================

def build_pillar_3_adc(reg: V3ChemRegistry, target: int = 140) -> None:
    pillar = "p3_adc"
    col = "ADC Payloads & Cleavable Linkers"

    def need() -> bool:
        return reg.count_pillar(pillar) < target

    # 3A. Topoisomerase-I Camptothecin / Hexacyclic-Camptothecin / SN-38 Payloads (~24)
    topo1_landmarks: List[Tuple[str, str, str, List[str]]] = [
        ("adc_camptothecin_core", "Camptothecin Topoisomerase-I Inhibitor Core", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1ccccc1c2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_sn38_payload", "SN-38 (7-Ethyl-10-hydroxycamptothecin) ADC Payload", "CCc1c2c(nc3ccc(O)cc13)-c1cc3c(c(=O)n1C2)COC(=O)[C@]3(O)CC", ["adc_payload", "topoisomerase_1", "sn38"]),
        ("adc_hexacyclic_aminocpt_payload", "Hexacyclic Fluoromethyl-Aminocamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc(F)c(C)c3c1c2[C@H](N)CC3", ["adc_payload", "topoisomerase_1", "camptothecin", "hexacyclic"]),
        ("adc_dxd_glycolamide_cpt", "N-Hydroxyacetyl Hexacyclic Fluorocamptothecin (DXd) ADC Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc(F)c(C)c3c1c2[C@H](NC(=O)CO)CC3", ["adc_payload", "topoisomerase_1", "camptothecin", "dxd"]),
        ("adc_hexacyclic_cpt_lactamide", "L-Lactamide Hexacyclic Fluorocamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc(F)c(C)c3c1c2[C@H](NC(=O)[C@H](C)O)CC3", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_hexacyclic_cpt_cycloprop_oh", "Hydroxycyclopropanecarboxamide Hexacyclic Camptothecin Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc(F)c(C)c3c1c2[C@H](NC(=O)C4(O)CC4)CC3", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_hexacyclic_cpt_mesylamide", "Methanesulfonamide Hexacyclic Fluorocamptothecin Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc(F)c(C)c3c1c2[C@H](NS(=O)(=O)C)CC3", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_hexacyclic_cpt_glycinamide", "Glycinamide Hexacyclic Fluorocamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc(F)c(C)c3c1c2[C@H](NC(=O)CN)CC3", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_hexacyclic_cpt_methoxyacet", "Methoxyacetamide Hexacyclic Fluorocamptothecin Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc(F)c(C)c3c1c2[C@H](NC(=O)COC)CC3", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_10_hydroxy_camptothecin", "10-Hydroxycamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1ccc(O)cc1c2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_10_amino_camptothecin", "10-Aminocamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1ccc(N)cc1c2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_9_amino_camptothecin", "9-Aminocamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cccc(N)c1c2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_10_fluoro_camptothecin", "10-Fluorocamptothecin Topoisomerase-I Analog", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1ccc(F)cc1c2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_7_aminomethyl_sn38", "7-Aminomethyl-10-hydroxycamptothecin ADC Payload", "NCc1c2c(nc3ccc(O)cc13)-c1cc3c(c(=O)n1C2)COC(=O)[C@]3(O)CC", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_7_hydroxyethyl_cpt", "7-(2-Hydroxyethyl)-10-fluorocamptothecin Payload", "OCCc1c2c(nc3ccc(F)cc13)-c1cc3c(c(=O)n1C2)COC(=O)[C@]3(O)CC", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_7_propyl_10_oh_cpt", "7-Propyl-10-hydroxycamptothecin Payload", "CCCc1c2c(nc3ccc(O)cc13)-c1cc3c(c(=O)n1C2)COC(=O)[C@]3(O)CC", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_7_cyclopropyl_10_oh_cpt", "7-Cyclopropyl-10-hydroxycamptothecin Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c(C3CC3)c3cc(O)ccc3nc2-1", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_9_dmam_10_oh_cpt", "9-(Dimethylaminomethyl)-10-hydroxycamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1ccc(O)c(CN(C)C)c1c2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_7_ipraminoethyl_cpt", "7-(2-Isopropylaminoethyl)camptothecin Topoisomerase-I Payload", "CC(C)NCCc1c2c(nc3ccccc13)-c1cc3c(c(=O)n1C2)COC(=O)[C@]3(O)CC", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_methylenedioxy_cpt", "10,11-Methylenedioxycamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc3OCOc3cc1c2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_ethylenedioxy_cpt", "10,11-Ethylenedioxycamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)C(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc3OCCOc3cc1c2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_7_methyl_10_methoxy_cpt", "7-Methyl-10-methoxycamptothecin Payload", "COc1ccc2nc3c(c(C)c2c1)Cn1c(=O)c2c(cc31)[C@](O)(CC)C(=O)OC2", ["adc_payload", "topoisomerase_1", "camptothecin"]),
        ("adc_homocamptothecin_7ring", "Homocamptothecin (7-Membered Beta-Hydroxylactone) Core", "CC[C@@]1(O)CC(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1ccccc1c2", ["adc_payload", "topoisomerase_1", "homocamptothecin"]),
        ("adc_difluoro_homocpt", "10,11-Difluorohomocamptothecin Topoisomerase-I Payload", "CC[C@@]1(O)CC(=O)OCc2c1cc1n(c2=O)Cc2c-1nc1cc(F)c(F)cc1c2", ["adc_payload", "topoisomerase_1", "homocamptothecin"]),
    ]
    for sl, ti, sm, tgs in topo1_landmarks:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="clinical-medical", collection=col, palette="terracotta",
            tags=tgs, ontology=["CHEBI:35610", "adc_payload"],
        )

    # 3B. Auristatin/Dolastatin Peptide Payloads, Maytansinoid, CBI/Duocarmycin & PBD/IGN DNA Crosslinkers (~46)
    other_payloads: List[Tuple[str, str, str, str, List[str]]] = [
        # Auristatin / Dolastatin-like tubulin inhibitor motifs
        (
            "adc_dolaproine_core",
            "Dolaproine (N-Boc-Free Methoxy-Pyrrolidine) Auristatin Subunit",
            "CO[C@@H]([C@H](C)C(=O)O)[C@@H]1CCCN1",
            "dusty_plum",
            ["adc_payload", "auristatin", "dolastatin", "tubulin_inhibitor"],
        ),
        (
            "adc_dolaisoleuine_core",
            "Dolaisoleuine (Dil) N-Methylated Beta-Methoxy-Gamma-Amino Acid",
            "CC[C@H](C)[C@@H](NC)[C@@H](OC)CC(=O)O",
            "dusty_plum",
            ["adc_payload", "auristatin", "dolastatin", "tubulin_inhibitor"],
        ),
        (
            "adc_mmae_norephedrine_core",
            "Monomethyl-Auristatin-Type Val-Dil-Dap-Norephedrine Core",
            "CN[C@@H](C(C)C)C(=O)N[C@@H](C(C)C)C(=O)N(C)[C@@H](C(C)CC)[C@@H](OC)CC(=O)N1CCC[C@H]1[C@@H](OC)[C@H](C)C(=O)N[C@H](C)[C@H](O)c1ccccc1",
            "dusty_plum",
            ["adc_payload", "auristatin", "tubulin_inhibitor"],
        ),
        (
            "adc_mmaf_phenylalanine_core",
            "Monomethyl-Auristatin-Type Phenylalanine-C-Terminus Core",
            "CN[C@@H](C(C)C)C(=O)N[C@@H](C(C)C)C(=O)N(C)[C@@H](C(C)CC)[C@@H](OC)CC(=O)N1CCC[C@H]1[C@@H](OC)[C@H](C)C(=O)N[C@@H](Cc1ccccc1)C(=O)O",
            "dusty_plum",
            ["adc_payload", "auristatin", "tubulin_inhibitor"],
        ),
        (
            "adc_auristatin_dimethyl_val",
            "Dimethyl-Val-Val-Dap-Norephedrine Auristatin Analog",
            "CN(C)[C@@H](C(C)C)C(=O)N[C@@H](C(C)C)C(=O)N1CCC[C@H]1[C@@H](OC)[C@H](C)C(=O)N[C@H](C)[C@H](O)c1ccccc1",
            "dusty_plum",
            ["adc_payload", "auristatin", "tubulin_inhibitor"],
        ),
        (
            "adc_auristatin_fluorophe",
            "4-Fluorophenylalanine Auristatin-Class Tubulin Inhibitor Core",
            "CN[C@@H](C(C)C)C(=O)N[C@@H](C(C)C)C(=O)N1CCC[C@H]1[C@@H](OC)[C@H](C)C(=O)N[C@@H](Cc1ccc(F)cc1)C(=O)O",
            "dusty_plum",
            ["adc_payload", "auristatin", "tubulin_inhibitor"],
        ),
        (
            "adc_auristatin_thiazole_dol10",
            "Dolastatin-10 Thiazolyl-Phenethylamine Core Motif",
            "CN(C)[C@@H](C(C)C)C(=O)N[C@@H](C(C)C)C(=O)N1CCC[C@H]1[C@@H](OC)[C@H](C)C(=O)N[C@@H](Cc1ccccc1)c1nccs1",
            "dusty_plum",
            ["adc_payload", "dolastatin", "tubulin_inhibitor"],
        ),
        (
            "adc_tubulysin_mep_ile_tuv",
            "Tubulysin-Class N-Methylpipecolate-Isoleucine-Tubuphenylalanine Core",
            "CN1CCCC[C@H]1C(=O)N[C@@H](C(C)CC)C(=O)N(CCC)C(C(C)C)CC(=O)c1nc(C(=O)N[C@@H](Cc2ccccc2)CC(C)C(=O)O)cs1",
            "dusty_plum",
            ["adc_payload", "tubulysin", "tubulin_inhibitor"],
        ),
        (
            "adc_tubulysin_tyrosine_analog",
            "Tubulysin-Class Tubutyrosine Hydroxyphenyl Analog",
            "CN1CCCC[C@H]1C(=O)N[C@@H](C(C)CC)C(=O)Nc1nc(C(=O)N[C@@H](Cc2ccc(O)cc2)CC(C)C(=O)O)cs1",
            "dusty_plum",
            ["adc_payload", "tubulysin", "tubulin_inhibitor"],
        ),
        (
            "adc_hemiasterlin_tripeptide",
            "Hemiasterlin-Class Trimethyl-Indole-tLeu-Val Tubulin Inhibitor",
            "CN[C@@H](C(C)(C)c1c(C)n(C)c2ccccc12)C(=O)N[C@@H](C(C)(C)C)C(=O)N(C)[C@@H](C(C)C)/C=C(/C)C(=O)O",
            "dusty_plum",
            ["adc_payload", "hemiasterlin", "tubulin_inhibitor"],
        ),
        # Maytansinoid / Ansamycin & Macrolide motifs
        (
            "adc_maytansinoid_core_macrocycle",
            "Maytansinoid-Class Chloro-Methoxy-Ansamycin Macrocyclic Core",
            "COc1cc2CC(OC(=O)C(C)N(C)C(=O)C)C3(C)OC3C=CC=C(C)CC(O)NC(=O)Cc1c(Cl)c2NC(=O)O",
            "sage_teal",
            ["adc_payload", "maytansinoid", "ansamycin", "tubulin_inhibitor"],
        ),
        (
            "adc_maytansinoid_dm1_thiol_sidechain",
            "DM1-Type N-Methyl-Alanine Mercaptopropanoyl Maytansinoid Sidechain",
            "C[C@H](N(C)C(=O)CCS)C(=O)Oc1cc(OC)c(Cl)c(NC(=O)C)c1",
            "sage_teal",
            ["adc_payload", "maytansinoid", "thiol_payload"],
        ),
        (
            "adc_maytansinoid_dm4_hindered_thiol",
            "DM4-Type Gem-Dimethyl-Mercaptobutanoyl Maytansinoid Sidechain",
            "C[C@H](N(C)C(=O)CCC(C)(C)S)C(=O)Oc1cc(OC)c(Cl)c(NC(=O)C)c1",
            "sage_teal",
            ["adc_payload", "maytansinoid", "hindered_thiol"],
        ),
        (
            "adc_ansamycin_benzoquinone_core",
            "Geldanamycin-Class Ansamycin Benzoquinone Macrocycle Core",
            "COC1=CC(=O)C2=C(C1=O)NC(=O)/C(C)=C/CC(O)C(OC)CC2",
            "sage_teal",
            ["adc_payload", "ansamycin", "macrocycle"],
        ),
        # CBI / Duocarmycin DNA minor-groove alkylators
        (
            "adc_cbi_alkylator_core",
            "Cyclopropa[c]benz[e]indol-4-one (CBI) DNA Alkylator Core",
            "O=C1C=C2[C@@]3(C[C@@H]3CN2)c2ccccc21",
            "terracotta",
            ["adc_payload", "duocarmycin", "cbi", "dna_alkylator"],
        ),
        (
            "adc_seco_cbi_chloromethyl",
            "seco-CBI Chloromethyl-Benzindole Prodrug Alkylator Core",
            "Oc1cc2c(c3ccccc13)C(CCl)CN2",
            "terracotta",
            ["adc_payload", "duocarmycin", "seco_cbi", "dna_alkylator"],
        ),
        (
            "adc_cbi_indole_carboxamide",
            "CBI-Indole-2-carboxamide Duocarmycin-Class ADC Payload",
            "COc1ccc2[nH]c(C(=O)N3C[C@H]4C[C@]45C3=CC(=O)c3ccccc35)cc2c1",
            "terracotta",
            ["adc_payload", "duocarmycin", "cbi", "dna_alkylator"],
        ),
        (
            "adc_seco_cbi_trimethoxyindole",
            "seco-CBI Trimethoxyindole-Carboxamide DNA Alkylator Payload",
            "COc1cc(OC)c(OC)c2[nH]c(C(=O)N3CC(CCl)c4c3cc(O)c3ccccc43)cc12",
            "terracotta",
            ["adc_payload", "duocarmycin", "seco_cbi", "dna_alkylator"],
        ),
        (
            "adc_enediyne_bicyclic_core",
            "Calicheamicin-Inspired Bicyclic Enediyne Trisulfide Trigger Core",
            "CSSSC/C=C1/C#C/C=C\\C#CC(O)(C1=O)C",
            "terracotta",
            ["adc_payload", "enediyne", "dna_cleaver"],
        ),
        # Pyrrolobenzodiazepine (PBD) & Indolinobenzodiazepine (IGN) cores
        (
            "adc_pbd_monomer_imine",
            "Pyrrolo[2,1-c][1,4]benzodiazepin-5-one (PBD) Imine Core",
            "O=C1c2ccccc2N=C[C@@H]2CCCN12",
            "slate_blue",
            ["adc_payload", "pbd", "dna_alkylator"],
        ),
        (
            "adc_pbd_c8_hydroxy_c7_methoxy",
            "7-Methoxy-8-hydroxy-PBD Imine Monomer",
            "COc1cc2c(cc1O)N=C[C@@H]1CCCN1C2=O",
            "slate_blue",
            ["adc_payload", "pbd", "dna_alkylator"],
        ),
        (
            "adc_pbd_c2_exo_methylene",
            "C2-Exomethylene 7-Methoxy-8-hydroxy-PBD Monomer",
            "C=C1C[C@H]2C=Nc3cc(O)c(OC)cc3C(=O)N2C1",
            "slate_blue",
            ["adc_payload", "pbd", "dna_alkylator"],
        ),
        (
            "adc_pbd_c2_aryl_enamine",
            "C2-Phenyl-Pyrroline 7-Methoxy-8-hydroxy-PBD Monomer",
            "COc1cc2c(cc1O)N=C[C@@H]1CC(=CN1C2=O)c1ccccc1",
            "slate_blue",
            ["adc_payload", "pbd", "dna_alkylator"],
        ),
        (
            "adc_pbd_c2_aminophenyl",
            "C2-(4-Aminophenyl) 7-Methoxy-PBD Conjugatable Monomer",
            "COc1cc2c(cc1OC)N=C[C@@H]1CC(=CN1C2=O)c1ccc(N)cc1",
            "slate_blue",
            ["adc_payload", "pbd", "dna_alkylator"],
        ),
        (
            "adc_pbd_c2_fluorophenyl",
            "C2-(4-Fluorophenyl) 7-Methoxy-8-hydroxy-PBD Monomer",
            "COc1cc2c(cc1O)N=C[C@@H]1CC(=CN1C2=O)c1ccc(F)cc1",
            "slate_blue",
            ["adc_payload", "pbd", "dna_alkylator"],
        ),
        (
            "adc_pbd_carbinolamine",
            "7-Methoxy-8-hydroxy-PBD Carbinolamine Adduct Form",
            "COc1cc2c(cc1O)NC(O)[C@@H]1CCCN1C2=O",
            "slate_blue",
            ["adc_payload", "pbd", "carbinolamine"],
        ),
        (
            "adc_pbd_dimer_c3_tether",
            "C8-Propane-1,3-diyl Linked PBD DNA Crosslinking Dimer",
            "COc1cc2c(cc1OCCCOc1cc3c(cc1OC)C(=O)N1CCC[C@H]1C=N3)N=C[C@@H]1CCCN1C2=O",
            "slate_blue",
            ["adc_payload", "pbd_dimer", "dna_crosslinker"],
        ),
        (
            "adc_pbd_dimer_c5_tether",
            "C8-Pentane-1,5-diyl Linked PBD DNA Crosslinking Dimer",
            "COc1cc2c(cc1OCCCCCOc1cc3c(cc1OC)C(=O)N1CCC[C@H]1C=N3)N=C[C@@H]1CCCN1C2=O",
            "slate_blue",
            ["adc_payload", "pbd_dimer", "dna_crosslinker"],
        ),
        (
            "adc_ign_indolinobenzodiazepine_monomer",
            "Indolinobenzodiazepine (IGN) Tricyclic Imine DNA-Alkylator Core",
            "COc1cc2c(cc1O)N=C[C@@H]1Cc3ccccc3N1C2=O",
            "slate_blue",
            ["adc_payload", "ign", "dna_alkylator"],
        ),
        (
            "adc_ign_reduced_amine",
            "Reduced Indolinobenzodiazepine (IGN) Secondary-Amine Analog",
            "COc1cc2c(cc1O)NC[C@@H]1Cc3ccccc3N1C2=O",
            "slate_blue",
            ["adc_payload", "ign", "dna_alkylator"],
        ),
        (
            "adc_pbd_oxazolidinone_prodrug",
            "Seco-PBD Nitrobenzyl Bioreductive Prodrug Motif",
            "COc1cc(C(=O)N2CCC[C@H]2CO)c(NC(=O)OCc2ccc([N+](=O)[O-])cc2)cc1O",
            "slate_blue",
            ["adc_payload", "pbd", "prodrug"],
        ),
    ]
    for sl, ti, sm, pal, tgs in other_payloads:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="clinical-medical", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:35610", "adc_payload"],
        )

    # 3C. Protease-Cleavable Peptide Linkers (Val-Cit, Val-Ala, GGFG, Phe-Lys, Ala-Ala-Asn) & Self-Immolative Spacers (~48)
    peptide_linkers: List[Tuple[str, str, str, str, List[str]]] = [
        ("adc_val_cit_dipeptide", "Val-Cit Cathepsin-B Cleavable Dipeptide Linker", "CC(C)[C@H](N)C(=O)N[C@@H](CCCNC(=O)N)C(=O)O", "muted_ochre", ["adc_linker", "val_cit", "cathepsin_b"]),
        ("adc_val_cit_pab", "Val-Cit-PAB Self-Immolative Cathepsin-B ADC Linker", "CC(C)[C@H](N)C(=O)N[C@@H](CCCNC(=O)N)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "val_cit", "pab_spacer"]),
        ("adc_val_cit_pab_pnp", "Val-Cit-PAB-PNP Activated Carbonate ADC Linker", "CC(C)[C@H](N)C(=O)N[C@@H](CCCNC(=O)N)C(=O)Nc1ccc(COC(=O)Oc2ccc([N+](=O)[O-])cc2)cc1", "muted_ochre", ["adc_linker", "val_cit", "pab_pnp"]),
        ("adc_mc_val_cit_pab", "Maleimidocaproyl-Val-Cit-PAB (MC-VC-PAB) ADC Linker", "O=C1C=CC(=O)N1CCCCCC(=O)N[C@@H](C(C)C)C(=O)N[C@@H](CCCNC(=O)N)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "maleimide", "val_cit", "pab_spacer"]),
        ("adc_val_ala_dipeptide", "Val-Ala Cathepsin-B Cleavable Dipeptide Linker", "CC(C)[C@H](N)C(=O)N[C@@H](C)C(=O)O", "muted_ochre", ["adc_linker", "val_ala", "cathepsin_b"]),
        ("adc_val_ala_pab", "Val-Ala-PAB Self-Immolative Cathepsin-B ADC Linker", "CC(C)[C@H](N)C(=O)N[C@@H](C)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "val_ala", "pab_spacer"]),
        ("adc_val_ala_pab_pnp", "Val-Ala-PAB-PNP Activated Carbonate ADC Linker", "CC(C)[C@H](N)C(=O)N[C@@H](C)C(=O)Nc1ccc(COC(=O)Oc2ccc([N+](=O)[O-])cc2)cc1", "muted_ochre", ["adc_linker", "val_ala", "pab_pnp"]),
        ("adc_mc_val_ala_pab", "Maleimidocaproyl-Val-Ala-PAB (MC-VA-PAB) ADC Linker", "O=C1C=CC(=O)N1CCCCCC(=O)N[C@@H](C(C)C)C(=O)N[C@@H](C)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "maleimide", "val_ala"]),
        ("adc_phe_lys_pab", "Phe-Lys-PAB Cathepsin-B Cleavable ADC Linker", "N[C@@H](Cc1ccccc1)C(=O)N[C@@H](CCCCN)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "phe_lys", "pab_spacer"]),
        ("adc_val_lys_pab", "Val-Lys-PAB Cathepsin-B Cleavable ADC Linker", "CC(C)[C@H](N)C(=O)N[C@@H](CCCCN)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "val_lys", "pab_spacer"]),
        ("adc_ala_ala_asn_legumain", "Ala-Ala-Asn Legumain-Cleavable Tripeptide Linker", "C[C@H](N)C(=O)N[C@@H](C)C(=O)N[C@@H](CC(=O)N)C(=O)O", "muted_ochre", ["adc_linker", "legumain", "tripeptide"]),
        ("adc_ala_ala_asn_pab", "Ala-Ala-Asn-PAB Legumain-Cleavable ADC Linker", "C[C@H](N)C(=O)N[C@@H](C)C(=O)N[C@@H](CC(=O)N)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "legumain", "pab_spacer"]),
        ("adc_ggfg_tetrapeptide", "Gly-Gly-Phe-Gly (GGFG) Cathepsin-Cleavable Tetrapeptide", "NCC(=O)NCC(=O)N[C@@H](Cc1ccccc1)C(=O)NCC(=O)O", "muted_ochre", ["adc_linker", "ggfg", "tetrapeptide"]),
        ("adc_ggfg_am_spacer", "GGFG-Aminomethyl (GGFG-AM) Self-Immolative ADC Linker", "NCC(=O)NCC(=O)N[C@@H](Cc1ccccc1)C(=O)NCC(=O)NCO", "muted_ochre", ["adc_linker", "ggfg", "self_immolative"]),
        ("adc_mc_ggfg_acid", "Maleimidocaproyl-GGFG Tetrapeptide ADC Linker", "O=C1C=CC(=O)N1CCCCCC(=O)NCC(=O)NCC(=O)N[C@@H](Cc1ccccc1)C(=O)NCC(=O)O", "muted_ochre", ["adc_linker", "maleimide", "ggfg"]),
        ("adc_mc_ggfg_am", "Maleimidocaproyl-GGFG-Aminomethyl (MC-GGFG-AM) Linker", "O=C1C=CC(=O)N1CCCCCC(=O)NCC(=O)NCC(=O)N[C@@H](Cc1ccccc1)C(=O)NCC(=O)NCOC", "muted_ochre", ["adc_linker", "maleimide", "ggfg"]),
        ("adc_glu_val_cit_pab", "Glu-Val-Cit-PAB Plasma-Stable Tripeptide ADC Linker", "N[C@@H](CCC(=O)O)C(=O)N[C@@H](C(C)C)C(=O)N[C@@H](CCCNC(=O)N)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "evc", "val_cit"]),
        ("adc_exo_val_cit_dmeda", "Val-Cit-PAB-DMEDA Cyclization Self-Immolative Linker", "CC(C)[C@H](N)C(=O)N[C@@H](CCCNC(=O)N)C(=O)Nc1ccc(COC(=O)N(C)CCN(C)C)cc1", "muted_ochre", ["adc_linker", "val_cit", "dmeda"]),
        ("adc_mal_peg2_val_cit_pab", "Mal-PEG2-Val-Cit-PAB Hydrophilic ADC Linker", "O=C1C=CC(=O)N1CCOCCOCC(=O)N[C@@H](C(C)C)C(=O)N[C@@H](CCCNC(=O)N)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "peg_linker", "val_cit"]),
        ("adc_peg2_val_ala_pab", "Mal-PEG2-Val-Ala-PAB Hydrophilic ADC Linker", "O=C1C=CC(=O)N1CCOCCOCC(=O)N[C@@H](C(C)C)C(=O)N[C@@H](C)C(=O)Nc1ccc(CO)cc1", "muted_ochre", ["adc_linker", "peg_linker", "val_ala"]),
        ("adc_ortho_hydroxy_pab", "2-Hydroxy-4-aminobenzyl (o-OH-PAB) Self-Immolative Spacer", "Nc1ccc(CO)c(O)c1", "muted_ochre", ["adc_linker", "pab_spacer", "self_immolative"]),
        ("adc_pab_carbamate_dmeda", "PAB-N,N'-Dimethylethylenediamine (PAB-DMEDA) Release Unit", "Nc1ccc(COC(=O)N(C)CCNC)cc1", "muted_ochre", ["adc_linker", "pab_spacer", "dmeda"]),
        # Maleimide, succinimide, re-bridging, hydrazone, disulfide & beta-glucuronide linkers
        ("adc_mc_maleimidocaproic", "6-Maleimidocaproic Acid (MC) Thiol-Conjugation Linker", "O=C1C=CC(=O)N1CCCCCC(=O)O", "sage_teal", ["adc_linker", "maleimide", "bioconjugation"]),
        ("adc_mc_nhs_ester", "Maleimidocaproic Acid NHS Ester (MC-OSu)", "O=C1C=CC(=O)N1CCCCCC(=O)ON1C(=O)CCC1=O", "sage_teal", ["adc_linker", "maleimide", "nhs_ester"]),
        ("adc_smcc_linker", "Succinimidyl 4-(N-Maleimidomethyl)cyclohexanecarboxylate (SMCC)", "O=C1C=CC(=O)N1CC1CCC(C(=O)ON2C(=O)CCC2=O)CC1", "sage_teal", ["adc_linker", "smcc", "non_cleavable"]),
        ("adc_mcc_acid_metabolite", "4-(N-Maleimidomethyl)cyclohexanecarboxylic Acid (MCC)", "O=C1C=CC(=O)N1CC1CCC(C(=O)O)CC1", "sage_teal", ["adc_linker", "smcc", "non_cleavable"]),
        ("adc_dibromomaleimide_c4", "3,4-Dibromomaleimide Disulfide Re-Bridging Linker", "O=C1C(Br)=C(Br)C(=O)N1CCCC(=O)O", "sage_teal", ["adc_linker", "dibromomaleimide", "rebridging"]),
        ("adc_dibromopyridazinedione", "Dibromopyridazinedione Cysteine Re-Bridging ADC Linker", "CN1C(=O)C(Br)=C(Br)C(=O)N1CCCC(=O)O", "sage_teal", ["adc_linker", "pyridazinedione", "rebridging"]),
        ("adc_self_hydrolyzing_dpr_mal", "Diaminopropionyl-Maleimide Self-Hydrolyzing ADC Linker", "NC(CN1C(=O)C=CC1=O)C(=O)O", "sage_teal", ["adc_linker", "maleimide", "self_hydrolyzing"]),
        ("adc_succinimide_thioether", "Succinimide-Cysteine Thioether ADC Conjugation Adduct", "NC(CSC1CC(=O)N(CCCCCC(=O)O)C1=O)C(=O)O", "sage_teal", ["adc_linker", "succinimide", "thioether"]),
        ("adc_ring_opened_succinamic", "Ring-Opened Succinamic Acid Stabilized ADC Adduct", "NC(CSCC(=O)O)C(=O)NCCCCCC(=O)O", "sage_teal", ["adc_linker", "succinamic_acid", "plasma_stable"]),
        ("adc_acylhydrazone_acid_labile", "Acid-Labile Acylhydrazone Maleimide ADC Linker", "O=C1C=CC(=O)N1CCCCCC(=O)N/N=C(/C)CCC(=O)O", "terracotta", ["adc_linker", "hydrazone", "acid_labile"]),
        ("adc_aryl_hydrazone_linker", "4-Acetylbenzoyl Acylhydrazone Acid-Cleavable Linker", "C/C(=N\\NC(=O)CCCCC(=O)O)c1ccc(C(=O)O)cc1", "terracotta", ["adc_linker", "hydrazone", "acid_labile"]),
        ("adc_spdb_hindered_disulfide", "SPDB Hindered Pyridyl-Disulfide Cleavable Linker", "O=C(ON1C(=O)CCC1=O)CCC(C)SSc1ccccn1", "terracotta", ["adc_linker", "disulfide", "spdb", "gsh_cleavable"]),
        ("adc_spdp_disulfide_nhs", "SPDP Pyridyl-Disulfide Heterobifunctional ADC Linker", "O=C(ON1C(=O)CCC1=O)CCSSc1ccccn1", "terracotta", ["adc_linker", "disulfide", "spdp"]),
        ("adc_dmds_hindered_disulfide", "Gem-Dimethyl Hindered Disulfide Self-Immolative Linker", "O=C(O)CCC(C)(C)SSCC(C)(C)O", "terracotta", ["adc_linker", "disulfide", "gsh_cleavable"]),
        ("adc_disulfide_carbamate_release", "Disulfide-Triggered Carbamate Cyclization Release Linker", "O=C(O)CCCSSCCNC(=O)Oc1ccccc1", "terracotta", ["adc_linker", "disulfide", "self_immolative"]),
        ("adc_beta_glucuronide_pab", "beta-Glucuronide-PAB Enzymatic Cleavable ADC Linker", "O=C(O)[C@H]1O[C@@H](Oc2ccc(CO)cc2N)C(O)C(O)C1O", "slate_blue", ["adc_linker", "beta_glucuronide", "enzymatic"]),
        ("adc_beta_glucuronide_mal", "Maleimide-beta-Glucuronide-PAB Hydrophilic ADC Linker", "O=C(O)[C@H]1O[C@@H](Oc2ccc(CO)cc2NC(=O)CCN2C(=O)C=CC2=O)C(O)C(O)C1O", "slate_blue", ["adc_linker", "beta_glucuronide", "maleimide"]),
        ("adc_beta_galactoside_pab", "beta-Galactoside-PAB Lysosomal Cleavable ADC Linker", "OC[C@H]1O[C@@H](Oc2ccc(CO)cc2N)[C@H](O)[C@@H](O)[C@H]1O", "slate_blue", ["adc_linker", "beta_galactoside", "enzymatic"]),
        ("adc_aryl_sulfate_sulfatase", "Aryl-Sulfate Sulfatase-Cleavable Self-Immolative ADC Linker", "O=S(=O)(O)Oc1ccc(CO)cc1NC(=O)CCC(=O)O", "slate_blue", ["adc_linker", "sulfatase", "enzymatic"]),
        ("adc_pyrophosphate_diester", "Pyrophosphate-Diester Lysosomal Cleavable ADC Linker", "O=C1C=CC(=O)N1CCCCCOP(=O)(O)OP(=O)(O)OCC", "slate_blue", ["adc_linker", "pyrophosphate", "enzymatic"]),
        ("adc_silyl_ether_acid_labile", "Diisopropyl Silyl-Ether Acid-Cleavable ADC Linker", "CC(C)[Si](C(C)C)(OCC(=O)O)OCc1ccccc1", "terracotta", ["adc_linker", "silyl_ether", "acid_labile"]),
        ("adc_ortho_nitrobenzyl_photocleavable", "o-Nitrobenzyl Photocleavable ADC Release Linker", "COc1cc(CO)c(OC)cc1[N+](=O)[O-]", "terracotta", ["adc_linker", "photocleavable", "nitrobenzyl"]),
        ("adc_cl2a_carbonate_peg_core", "Acid-Labile Benzyl-Carbonate-Lys-PEG2 ADC Linker Core", "O=C1C=CC(=O)N1CCOCCOCC(=O)N[C@@H](CCCCN)C(=O)Nc1ccc(COC(=O)OC)cc1", "terracotta", ["adc_linker", "carbonate", "acid_labile"]),
    ]
    for sl, ti, sm, pal, tgs in peptide_linkers:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="clinical-medical", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:35610", "adc_linker"],
        )

    # 3D. Systematic Maleimide-PEGn / Haloacetamide-Spacer / Dipeptide-PAB Variants to fill Pillar 3 cleanly
    dipep_aa1 = [
        ("val", "Val", "C(C)C"),
        ("leu", "Leu", "CC(C)C"),
        ("ile", "Ile", "C(C)CC"),
        ("phe", "Phe", "Cc3ccccc3"),
        ("ala", "Ala", "C"),
        ("cyc_gly", "CyclohexylGly", "C3CCCCC3"),
    ]
    dipep_aa2 = [
        ("cit", "Cit", "CCCNC(=O)N"),
        ("ala", "Ala", "C"),
        ("lys", "Lys", "CCCCN"),
        ("gly", "Gly", ""),
        ("ser", "Ser", "CO"),
    ]
    caps = [
        ("ac", "N-Acetyl", "CC(=O)"),
        ("mc", "Maleimidocaproyl", "O=C1C=CC(=O)N1CCCCCC(=O)"),
        ("mal_c2", "Maleimidopropionyl", "O=C1C=CC(=O)N1CCC(=O)"),
        ("bromoac", "Bromoacetyl", "BrCC(=O)"),
        ("azido_c4", "Azidopentanoyl", "[N-]=[N+]=NCCCCC(=O)"),
    ]
    for c_slug, c_lbl, c_smi in caps:
        for a1_s, a1_l, a1_sc in dipep_aa1:
            for a2_s, a2_l, a2_sc in dipep_aa2:
                if not need():
                    return
                res1 = f"N[C@@H]({a1_sc})C(=O)" if a1_sc else "NCC(=O)"
                res2 = f"N[C@@H]({a2_sc})C(=O)" if a2_sc else "NCC(=O)"
                smi = f"{c_smi}{res1}{res2}Nc2ccc(CO)cc2"
                reg.add(
                    pillar,
                    f"adc_pep_{c_slug}_{a1_s}_{a2_s}_pab",
                    f"{c_lbl}-{a1_l}-{a2_l}-PAB Cleavable ADC Linker",
                    smi,
                    category="clinical-medical", collection=col, palette="muted_ochre",
                    tags=["adc_linker", "cleavable_linker", a1_s, a2_s, c_slug],
                    ontology=["CHEBI:35610", "adc_linker"],
                )


# =============================================================================
# PILLAR 4: Targeted Covalent Warheads (target = 140)
# =============================================================================

def build_pillar_4_covalent(reg: V3ChemRegistry, target: int = 140) -> None:
    pillar = "p4_covalent"
    col = "Targeted Covalent Warheads"

    def need() -> bool:
        return reg.count_pillar(pillar) < target

    # 4A. Landmark covalent warhead motifs & drug-like electrophile scaffolds
    landmarks: List[Tuple[str, str, str, str, List[str]]] = [
        ("cov_egfr_dimethylaminocrotonamide", "4-(Dimethylamino)but-2-enamide EGFR-Class Covalent Warhead", "CN(C)C/C=C/C(=O)Nc1ccc(F)c(Cl)c1", "terracotta", ["covalent_warhead", "michael_acceptor", "crotonamide"]),
        ("cov_btk_piperidinyl_acrylamide", "1-Acryloylpiperidin-3-yl-Pyrazolopyrimidine BTK-Class Warhead", "C=CC(=O)N1CCC[C@H](n2nc(-c3ccccc3)c3c(N)ncnc32)C1", "terracotta", ["covalent_warhead", "acrylamide", "btk_class"]),
        ("cov_btk_butynamide", "1-(But-2-ynoyl)pyrrolidin-2-yl Imidazopyrazine BTK-Class Warhead", "CC#CC(=O)N1CCC[C@H]1c1nc(-c2ccccc2)c2c(N)nccn12", "terracotta", ["covalent_warhead", "butynamide", "alkynamide"]),
        ("cov_kras_g12c_piperazine_acrylamide", "Acryloyl-Piperazine Quinazolinone KRAS-G12C-Class Warhead", "C=CC(=O)N1CCN(c2nc3ccc(F)c(C)c3c(=O)[nH]2)CC1", "terracotta", ["covalent_warhead", "acrylamide", "kras_class"]),
        ("cov_kras_g12c_fluoroacrylamide", "2-Fluoroacryloyl-Piperazine Tetrahydropyridopyrimidine Warhead", "C=C(F)C(=O)N1CCN(c2ncnc3c2CC(C)N3)CC1", "terracotta", ["covalent_warhead", "fluoroacrylamide", "kras_class"]),
        ("cov_reversible_cyanoacrylamide_tbu", "tert-Butyl Alpha-Cyanoacrylamide Reversible Covalent Warhead", "CC(C)(C)/C=C(/C#N)C(=O)N1CCCC1", "dusty_plum", ["covalent_warhead", "cyanoacrylamide", "reversible_covalent"]),
        ("cov_reversible_cyanoacrylamide_ipr", "Isopropyl Alpha-Cyanoacrylamide Reversible Covalent Warhead", "CC(C)/C=C(/C#N)C(=O)N1CCN(C)CC1", "dusty_plum", ["covalent_warhead", "cyanoacrylamide", "reversible_covalent"]),
        ("cov_reversible_cyanoacrylamide_cyc", "Cyclopropyl Alpha-Cyanoacrylamide Reversible Covalent Warhead", "N#C/C(=C\\C1CC1)C(=O)N1CCC(O)CC1", "dusty_plum", ["covalent_warhead", "cyanoacrylamide", "reversible_covalent"]),
        ("cov_mpro_nitrile_pyrrolidine", "Peptidyl-Pyrrolidone-Nitrile 3CLpro-Class Reversible Covalent Warhead", "CC(C)(C)[C@H](NC(=O)C(F)(F)F)C(=O)N1C[C@H]2[C@@H]([C@H]1C(=O)N[C@@H](C#N)C[C@@H]1CCNC1=O)C2(C)C", "slate_blue", ["covalent_warhead", "nitrile", "reversible_covalent"]),
        ("cov_dpp4_cyanopyrrolidine", "2-Cyanopyrrolidine DPP4-Class Reversible Covalent Warhead", "N#C[C@@H]1CCCN1C(=O)CN", "slate_blue", ["covalent_warhead", "nitrile", "cyanopyrrolidine"]),
        ("cov_cathepsin_cyanamide", "Piperidine-1-carbonitrile (Cyanamide) Cysteine Protease Warhead", "N#CN1CCC(c2ccccc2)CC1", "slate_blue", ["covalent_warhead", "cyanamide", "reversible_covalent"]),
        ("cov_bortezomib_boronic_acid", "Pyrazinoyl-Phe-Leu-Boronic Acid Proteasome Covalent Warhead", "CC(C)C[C@H](NC(=O)[C@H](Cc1ccccc1)NC(=O)c1cnccn1)B(O)O", "sage_teal", ["covalent_warhead", "boronic_acid", "proteasome"]),
        ("cov_benzoxaborole_warhead", "5-Fluorobenzoxaborole Covalent Trapping Warhead", "OB1OCc2cc(F)ccc21", "sage_teal", ["covalent_warhead", "benzoxaborole", "boron"]),
        ("cov_cyclic_boronate_blm", "Cyclic Benzoxaborinine Beta-Lactamase Covalent Warhead", "O=C(O)C1CC2=C(C=CC=C2O)OB1O", "sage_teal", ["covalent_warhead", "cyclic_boronate", "beta_lactamase"]),
        ("cov_epoxyketone_proteasome", "Leucyl-Epoxyketone (Carfilzomib-Class) Proteasome Warhead", "CC(C)C[C@H](NC(=O)C)C(=O)[C@]1(C)CO1", "muted_ochre", ["covalent_warhead", "epoxyketone", "epoxide"]),
        ("cov_e64_epoxysuccinyl", "trans-Epoxysuccinyl-Leucine Cysteine Protease Warhead", "CC(C)C[C@H](NC(=O)[C@H]1O[C@@H]1C(=O)O)C(=O)N", "muted_ochre", ["covalent_warhead", "epoxide", "protease"]),
        ("cov_aziridine_dicarboxylate", "Aziridine-2,3-dicarboxylate Cysteine Protease Warhead", "O=C(O)C1NC1C(=O)OCC", "muted_ochre", ["covalent_warhead", "aziridine", "sn2_electrophile"]),
        ("cov_alpha_ketoamide_protease", "Peptidyl Alpha-Ketoamide Serine/Cysteine Protease Warhead", "CC(C)C[C@H](NC(=O)C)C(=O)C(=O)NC1CC1", "slate_blue", ["covalent_warhead", "alpha_ketoamide", "reversible_covalent"]),
        ("cov_fluoromethyl_ketone", "Peptidyl Fluoromethyl Ketone (FMK) Caspase Warhead", "CC(=O)N[C@@H](CC(=O)O)C(=O)CF", "terracotta", ["covalent_warhead", "fmk", "haloketone"]),
        ("cov_acyloxymethyl_ketone", "2,6-Dimethylbenzoyloxymethyl Ketone (AOMK) Protease Warhead", "Cc1cccc(C)c1C(=O)OCC(=O)[C@H](Cc1ccccc1)NC(=O)C", "terracotta", ["covalent_warhead", "aomk", "protease"]),
        ("cov_beta_lactam_monobactam", "Azetidin-2-one-1-sulfonic Acid Monobactam Covalent Warhead", "CC(=O)N[C@@H]1C(=O)N(S(=O)(=O)O)[C@H]1C", "sage_teal", ["covalent_warhead", "beta_lactam", "monobactam"]),
        ("cov_beta_lactam_carbapenem", "Carbapenem Bicyclic Beta-Lactam Covalent Warhead", "C[C@@H](O)[C@H]1C(=O)N2C(C(=O)O)=CC[C@@H]12", "sage_teal", ["covalent_warhead", "beta_lactam", "carbapenem"]),
        ("cov_beta_lactone_hydrolase", "trans-3,4-Dialkyl-Beta-Lactone Serine Hydrolase Warhead", "CCCC[C@H]1OC(=O)[C@@H]1CC", "sage_teal", ["covalent_warhead", "beta_lactone"]),
        ("cov_sufex_esf_warhead", "Ethenesulfonyl Fluoride (ESF) SuFEx Warhead", "C=CS(=O)(=O)F", "muted_ochre", ["covalent_warhead", "sufex", "sulfonyl_fluoride"]),
        ("cov_sufex_pmsf", "Phenylmethanesulfonyl Fluoride (PMSF) Serine Protease Warhead", "FS(=O)(=O)Cc1ccccc1", "muted_ochre", ["covalent_warhead", "sufex", "sulfonyl_fluoride"]),
        ("cov_sufex_aebsf", "4-(2-Aminoethyl)benzenesulfonyl Fluoride (AEBSF) Warhead", "NCCc1ccc(S(=O)(=O)F)cc1", "muted_ochre", ["covalent_warhead", "sufex", "sulfonyl_fluoride"]),
        ("cov_salicylaldehyde_lys", "5-Chlorosalicylaldehyde Reversible Lysine-Imine Warhead", "O=Cc1cc(Cl)ccc1O", "dusty_plum", ["covalent_warhead", "salicylaldehyde", "lysine_targeting"]),
        ("cov_allenamide_cys", "N-Phenylbuta-2,3-dienamide (Allenamide) Cysteine Warhead", "C=C=CC(=O)Nc1ccccc1", "terracotta", ["covalent_warhead", "allenamide", "michael_acceptor"]),
        ("cov_chlorofluoroacetamide", "Alpha-Chlorofluoroacetamide Tuned SN2 Cysteine Warhead", "O=C(C(F)Cl)Nc1ccc(OC)cc1", "terracotta", ["covalent_warhead", "chlorofluoroacetamide", "sn2_electrophile"]),
        ("cov_urea_faah_warhead", "Pyridine-3-yl Piperidine-Carboxamide (PF-Class) FAAH Covalent Warhead", "O=C(Nc1cccnc1)N1CCC(Cc2ccccc2)CC1", "slate_blue", ["covalent_warhead", "urea_warhead", "serine_hydrolase"]),
    ]
    for sl, ti, sm, pal, tgs in landmarks:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="proteins-molecules", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:35222", "covalent_warhead"],
        )

    # 4B. Systematic Covalent Warhead Matrix across Medchem Scaffolds (~110)
    # 11 warhead families x 10 scaffolds -> 110 clean, distinct covalent warhead probes
    warhead_families: List[Tuple[str, str, str, str, str]] = [
        # (slug, name, smi_template_with_{S}, palette, tag)
        ("acrylamide", "Acrylamide", "C=CC(=O){S}", "terracotta", "acrylamide"),
        ("alpha_cyanoacrylam", "Alpha-Cyanoacrylamide", "CC(C)/C=C(/C#N)C(=O){S}", "dusty_plum", "cyanoacrylamide"),
        ("propiolamide", "Propiolamide", "C#CC(=O){S}", "terracotta", "propiolamide"),
        ("butynamide", "But-2-ynamide", "CC#CC(=O){S}", "terracotta", "butynamide"),
        ("chloroacetamide", "Chloroacetamide", "ClCC(=O){S}", "muted_ochre", "chloroacetamide"),
        ("vinyl_sulfonamide", "Ethenesulfonamide", "C=CS(=O)(=O){S}", "terracotta", "vinyl_sulfone"),
        ("sulfonyl_fluoride", "Sulfonyl Fluoride (SuFEx)", "FS(=O)(=O)c2ccc(C(=O){S})cc2", "muted_ochre", "sufex"),
        ("fluorosulfate", "Aryl Fluorosulfate (SuFEx)", "FS(=O)(=O)Oc2ccc(C(=O){S})cc2", "muted_ochre", "fluorosulfate"),
        ("boronic_acid", "Boronic Acid", "OB(O)c2ccc(C(=O){S})cc2", "sage_teal", "boronic_acid"),
        ("pinacol_boronate", "Pinacol Boronate Ester", "CC2(C)OB(c3ccc(C(=O){S})cc3)OC2(C)C", "sage_teal", "boronate_ester"),
        ("alpha_ketoamide", "Alpha-Ketoamide", "CC(=O)C(=O){S}", "slate_blue", "alpha_ketoamide"),
        ("epoxyketone", "Alpha-Epoxycarboxamide", "C2OC2C(=O){S}", "muted_ochre", "epoxide"),
        ("beta_lactam", "Azetidin-2-one-Carboxamide", "O=C2NC(C(=O){S})C2", "sage_teal", "beta_lactam"),
        ("vinyl_sulfone_ar", "Vinyl Sulfone", "C=CS(=O)(=O)c2ccc(C(=O){S})cc2", "terracotta", "vinyl_sulfone"),
    ]
    amine_scaffolds: List[Tuple[str, str, str]] = [
        ("anilide_4f", "4-Fluoroaniline", "Nc4ccc(F)cc4"),
        ("anilide_3cf3", "3-(Trifluoromethyl)aniline", "Nc4cccc(C(F)(F)F)c4"),
        ("piperidyl_ph", "4-Phenylpiperidine", "N4CCC(c5ccccc5)CC4"),
        ("piperazinyl_py", "4-(Pyridin-2-yl)piperazine", "N4CCN(c5ccccn5)CC4"),
        ("pyrrolidinyl_cn", "3-Cyanopyrrolidine", "N4CCC(C#N)C4"),
        ("azetidinyl_ph", "3-Phenylazetidine", "N4CC(c5ccccc5)C4"),
        ("indazolyl_5", "5-Aminoindazole", "Nc4ccc5[nH]ncc5c4"),
        ("aminopyridine_3", "3-Aminopyridine", "Nc4cccnc4"),
        ("tetrahydroisoquin", "Tetrahydroisoquinoline", "N4CCc5ccccc5C4"),
        ("morpholinoethyl", "2-Morpholinoethylamine", "NCCN4CCOCC4"),
        ("bcp_amine", "Bicyclo[1.1.1]pentan-1-amine", "NC45CC(C4)C5"),
    ]
    for w_slug, w_lbl, w_tmpl, pal, w_tag in warhead_families:
        for s_slug, s_lbl, s_smi in amine_scaffolds:
            if not need():
                return
            smi = w_tmpl.format(S=s_smi)
            reg.add(
                pillar,
                f"cov_{w_slug}_{s_slug}",
                f"{s_lbl} {w_lbl} Covalent Warhead",
                smi,
                category="proteins-molecules", collection=col, palette=pal,
                tags=["covalent_warhead", w_tag, s_slug],
                ontology=["CHEBI:35222", "covalent_warhead"],
            )


# =============================================================================
# PILLAR 5: Bioorthogonal Click & Bioconjugation Handles (target = 120)
# =============================================================================

def build_pillar_5_click(reg: V3ChemRegistry, target: int = 120) -> None:
    pillar = "p5_click"
    col = "Bioorthogonal Click & Bioconjugation Handles"

    def need() -> bool:
        return reg.count_pillar(pillar) < target

    # 5A. Strained Cyclooctynes (BCN, DBCO, DIBO, DIFO, BARAC, TMTH) & TCO / Tetrazines (~55)
    click_landmarks: List[Tuple[str, str, str, str, List[str]]] = [
        # BCN (bicyclo[6.1.0]non-4-yn-9-ylmethanol) series
        ("clk_bcn_oh", "endo-BCN-OH (Bicyclo[6.1.0]non-4-yn-9-ylmethanol)", "OCC1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn", "cyclooctyne"]),
        ("clk_bcn_nhs_carbonate", "BCN-NHS Carbonate (Succinimidyl BCN Carbonate)", "O=C(OCC1[C@H]2CCC#CCC[C@@H]12)ON1C(=O)CCC1=O", "sage_teal", ["bioorthogonal", "spaac", "bcn", "nhs_ester"]),
        ("clk_bcn_pnp_carbonate", "BCN-PNP Carbonate (4-Nitrophenyl BCN Carbonate)", "O=C(OCC1[C@H]2CCC#CCC[C@@H]12)Oc1ccc([N+](=O)[O-])cc1", "sage_teal", ["bioorthogonal", "spaac", "bcn"]),
        ("clk_bcn_amine", "BCN-Ethylenediamine Carbamate (BCN-Amine)", "NCCNC(=O)OCC1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn"]),
        ("clk_bcn_peg2_amine", "BCN-PEG2-Amine Bioorthogonal Handle", "NCCOCCOCCNC(=O)OCC1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn", "peg"]),
        ("clk_bcn_peg2_acid", "BCN-PEG2-Carboxylic Acid Bioorthogonal Handle", "O=C(O)CCOCCOCCNC(=O)OCC1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn", "peg"]),
        ("clk_bcn_maleimide", "BCN-Maleimide Heterobifunctional Click Linker", "O=C1C=CC(=O)N1CCNC(=O)OCC1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn", "maleimide"]),
        # DBCO / DIBAC / DIBO / DIFO / BARAC / TMTH series
        ("clk_dbco_acid", "DBCO-Acid (Dibenzocyclooctyne-Butanoic Acid)", "O=C(O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dbco", "cyclooctyne"]),
        ("clk_dbco_amine", "DBCO-Amine (Dibenzocyclooctyne-Propanamine)", "NCCC(=O)N1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dbco", "cyclooctyne"]),
        ("clk_dbco_nhs", "DBCO-NHS Ester (Dibenzocyclooctyne-Succinimidyl Ester)", "O=C(CCC(=O)N1Cc2ccccc2C#Cc2ccccc21)ON1C(=O)CCC1=O", "slate_blue", ["bioorthogonal", "spaac", "dbco", "nhs_ester"]),
        ("clk_dbco_maleimide", "DBCO-Maleimide Heterobifunctional SPAAC Linker", "O=C1C=CC(=O)N1CCNC(=O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dbco", "maleimide"]),
        ("clk_dbco_peg2_acid", "DBCO-PEG2-Carboxylic Acid SPAAC Handle", "O=C(O)CCOCCOCCNC(=O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dbco", "peg"]),
        ("clk_dbco_peg2_amine", "DBCO-PEG2-Amine SPAAC Handle", "NCCOCCOCCNC(=O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dbco", "peg"]),
        ("clk_dbco_pfp_ester", "DBCO-PFP (Pentafluorophenyl) Active Ester", "Fc1c(F)c(F)c(OC(=O)CCC(=O)N2Cc3ccccc3C#Cc3ccccc32)c(F)c1F", "slate_blue", ["bioorthogonal", "spaac", "dbco", "pfp_ester"]),
        ("clk_dibo_oh", "DIBO-OH (Dibenzocyclooctynol) SPAAC Cyclooctyne", "OC1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dibo", "cyclooctyne"]),
        ("clk_dibo_nhs", "DIBO-NHS Carbonate SPAAC Bioconjugation Handle", "O=C(OC1Cc2ccccc2C#Cc2ccccc21)ON1C(=O)CCC1=O", "slate_blue", ["bioorthogonal", "spaac", "dibo", "nhs_ester"]),
        ("clk_difo_acid", "DIFO (Difluorocyclooctyne-Carboxylic Acid) SPAAC Handle", "O=C(O)CCC1(F)F", "sage_teal", ["bioorthogonal", "spaac", "difo"]),  # placeholder skipped/replaced below
        ("clk_difo2_real", "DIFO-2 (2,2-Difluorocyclooct-3-ynyl-Valeric Acid) SPAAC Handle", "O=C(O)CCCC1CCC#CC(F)(F)CC1", "sage_teal", ["bioorthogonal", "spaac", "difo", "cyclooctyne"]),
        ("clk_difo3_real", "DIFO-3 (Difluorocyclooctyne-Acetic Acid) SPAAC Handle", "O=C(O)CC1CCC#CC(F)(F)CC1", "sage_teal", ["bioorthogonal", "spaac", "difo", "cyclooctyne"]),
        ("clk_oct_acid", "OCT (Cyclooct-4-yn-1-yloxyacetic Acid) First-Gen SPAAC Handle", "O=C(O)COC1CCC#CCCC1", "sage_teal", ["bioorthogonal", "spaac", "cyclooctyne"]),
        ("clk_mofo_acid", "MOFO (Monofluorocyclooctyne-Benzoic Acid) SPAAC Handle", "O=C(O)c1ccc(COC2CCC#CCC2F)cc1", "sage_teal", ["bioorthogonal", "spaac", "mofo", "cyclooctyne"]),
        ("clk_barac_core", "BARAC (Biarylazacyclooctynone) Ultra-Fast SPAAC Core", "O=C1c2ccccc2C#Cc2ccccc2N1CC(=O)O", "slate_blue", ["bioorthogonal", "spaac", "barac", "cyclooctyne"]),
        ("clk_tmth_thiacycloheptyne", "TMTH (3,3,6,6-Tetramethylthiacycloheptyne) Strained Alkyne", "CC1(C)CC#CC(C)(C)S1", "sage_teal", ["bioorthogonal", "spaac", "tmth", "strained_alkyne"]),
        # Trans-cyclooctenes (TCO, d-TCO, s-TCO) & cyclopropenes (IEDDA dienophiles)
        ("clk_tco_oh", "trans-Cyclooct-4-en-1-ol (TCO-OH) IEDDA Dienophile", "O[C@H]1CCC/C=C/CC1", "terracotta", ["bioorthogonal", "iedda", "tco"]),
        ("clk_tco_nhs", "TCO-NHS Carbonate (trans-Cyclooctene Active Carbonate)", "O=C(O[C@H]1CCC/C=C/CC1)ON1C(=O)CCC1=O", "terracotta", ["bioorthogonal", "iedda", "tco", "nhs_ester"]),
        ("clk_tco_amine", "TCO-Ethylenediamine Carbamate (TCO-Amine)", "NCCNC(=O)O[C@H]1CCC/C=C/CC1", "terracotta", ["bioorthogonal", "iedda", "tco"]),
        ("clk_tco_peg2_acid", "TCO-PEG2-Carboxylic Acid IEDDA Handle", "O=C(O)CCOCCOCCNC(=O)O[C@H]1CCC/C=C/CC1", "terracotta", ["bioorthogonal", "iedda", "tco", "peg"]),
        ("clk_tco_peg2_nhs", "TCO-PEG2-NHS Ester IEDDA Bioconjugation Reagent", "O=C(CCOCCOCCNC(=O)O[C@H]1CCC/C=C/CC1)ON1C(=O)CCC1=O", "terracotta", ["bioorthogonal", "iedda", "tco", "nhs_ester"]),
        ("clk_tco_maleimide", "TCO-Maleimide Thiol-Reactive IEDDA Handle", "O=C1C=CC(=O)N1CCNC(=O)O[C@H]1CCC/C=C/CC1", "terracotta", ["bioorthogonal", "iedda", "tco", "maleimide"]),
        ("clk_stco_oh", "s-TCO (Cyclopropane-Fused trans-Cyclooctenol) Ultra-Fast Dienophile", "OCC1[C@H]2CC/C=C/CC[C@@H]12", "terracotta", ["bioorthogonal", "iedda", "s_tco"]),
        ("clk_stco_nhs", "s-TCO-NHS Carbonate Ultra-Fast IEDDA Handle", "O=C(OCC1[C@H]2CC/C=C/CC[C@@H]12)ON1C(=O)CCC1=O", "terracotta", ["bioorthogonal", "iedda", "s_tco", "nhs_ester"]),
        ("clk_dtco_oh", "d-TCO (Dioxolane-Fused Hydrophilic trans-Cyclooctene)", "OC1COC2C(O1)C/C=C/CCC2", "terracotta", ["bioorthogonal", "iedda", "d_tco"]),
        ("clk_cyclopropene_carbamate", "1-Methylcyclopropene-Carbamate Mini-Tag IEDDA Dienophile", "CC1=C(COC(=O)NCC(=O)O)C1", "terracotta", ["bioorthogonal", "iedda", "cyclopropene"]),
        ("clk_norbornene_acid", "5-Norbornene-2-carboxylic Acid IEDDA Dienophile", "O=C(O)C1CC2C=CC1C2", "terracotta", ["bioorthogonal", "iedda", "norbornene"]),
        # 1,2,4,5-Tetrazines (IEDDA dienes)
        ("clk_tz_me_benzylamine", "Methyltetrazine-Benzylamine IEDDA Diene", "Cc1nnc(-c2ccc(CN)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine"]),
        ("clk_tz_me_benzoic_acid", "Methyltetrazine-Benzoic Acid IEDDA Diene", "Cc1nnc(-c2ccc(C(=O)O)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine"]),
        ("clk_tz_me_nhs", "Methyltetrazine-NHS Ester IEDDA Bioconjugation Handle", "Cc1nnc(-c2ccc(C(=O)ON3C(=O)CCC3=O)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "nhs_ester"]),
        ("clk_tz_me_maleimide", "Methyltetrazine-Maleimide Thiol-Reactive IEDDA Handle", "Cc1nnc(-c2ccc(CNC(=O)CCN3C(=O)C=CC3=O)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "maleimide"]),
        ("clk_tz_me_peg2_acid", "Methyltetrazine-PEG2-Acid Hydrophilic IEDDA Diene", "Cc1nnc(-c2ccc(OCCOCCOCC(=O)O)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "peg"]),
        ("clk_tz_h_benzoic_acid", "H-Tetrazine-Benzoic Acid High-Reactivity IEDDA Diene", "O=C(O)c1ccc(-c2nncnn2)cc1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine"]),
        ("clk_tz_h_benzylamine", "H-Tetrazine-Benzylamine High-Reactivity IEDDA Diene", "NCc1ccc(-c2nncnn2)cc1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine"]),
        ("clk_tz_pyridyl_acid", "2-Pyridyl-Tetrazine-Benzoic Acid Fast IEDDA Diene", "O=C(O)c1ccc(-c2nnc(-c3ccccn3)nn2)cc1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine"]),
        ("clk_tz_pyrimidyl_acid", "Pyrimidin-2-yl-Tetrazine-Benzoic Acid Fast IEDDA Diene", "O=C(O)c1ccc(-c2nnc(-c3ncccn3)nn2)cc1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine"]),
        ("clk_tz_me_pfp", "Methyltetrazine-PFP Active Ester", "Cc1nnc(-c2ccc(C(=O)Oc3c(F)c(F)c(F)c(F)c3F)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "pfp_ester"]),
        ("clk_tz_me_azide", "Methyltetrazine-PEG2-Azide Dual-Orthogonal Click Linker", "Cc1nnc(-c2ccc(OCCOCCN=[N+]=[N-])cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "azide"]),
        # Staudinger phosphines
        ("clk_staudinger_phosphine_ester", "Methyl 2-(Diphenylphosphino)benzoate Staudinger Ligation Reagent", "COC(=O)c1ccccc1P(c1ccccc1)c1ccccc1", "muted_ochre", ["bioorthogonal", "staudinger", "phosphine"]),
        ("clk_staudinger_traceless_thioester", "2-(Diphenylphosphino)ethanethiol Ester Traceless Staudinger Handle", "CC(=O)SCCP(c1ccccc1)c1ccccc1", "muted_ochre", ["bioorthogonal", "staudinger", "phosphine"]),
        ("clk_staudinger_carboxy_phosphine", "4-(Diphenylphosphino)benzoic Acid Staudinger Handle", "O=C(O)c1ccc(P(c2ccccc2)c2ccccc2)cc1", "muted_ochre", ["bioorthogonal", "staudinger", "phosphine"]),
        ("clk_staudinger_nhs_phosphine", "Succinimidyl 2-(Diphenylphosphino)terephthalate Staudinger Reagent", "COC(=O)c1ccc(C(=O)ON2C(=O)CCC2=O)cc1P(c1ccccc1)c1ccccc1", "muted_ochre", ["bioorthogonal", "staudinger", "phosphine", "nhs_ester"]),
    ]
    for sl, ti, sm, pal, tgs in click_landmarks:
        if sl == "clk_difo_acid":
            continue  # superseded by clk_difo2_real / clk_difo3_real
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="labware-assays", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:35222", "bioorthogonal_reagent"],
        )

    # 5B. Organic Azides, Terminal Alkynes, Active Esters (NHS/PFP/TFP), Biotin/Desthiobiotin & Photoaffinity Probes (~65)
    bioconj_landmarks: List[Tuple[str, str, str, str, List[str]]] = [
        # CuAAC Azides & Alkynes
        ("clk_azido_peg2_acid", "Azido-PEG2-Carboxylic Acid CuAAC Handle", "[N-]=[N+]=NCCOCCOCC(=O)O", "slate_blue", ["bioorthogonal", "cuaac", "azide", "peg"]),
        ("clk_azido_peg3_acid", "Azido-PEG3-Carboxylic Acid CuAAC Handle", "[N-]=[N+]=NCCOCCOCCOCC(=O)O", "slate_blue", ["bioorthogonal", "cuaac", "azide", "peg"]),
        ("clk_azido_peg4_acid", "Azido-PEG4-Carboxylic Acid CuAAC Handle", "[N-]=[N+]=NCCOCCOCCOCCOCC(=O)O", "slate_blue", ["bioorthogonal", "cuaac", "azide", "peg"]),
        ("clk_azido_peg2_amine", "Azido-PEG2-Amine CuAAC Handle", "[N-]=[N+]=NCCOCCOCCN", "slate_blue", ["bioorthogonal", "cuaac", "azide", "peg"]),
        ("clk_azido_peg3_amine", "Azido-PEG3-Amine CuAAC Handle", "[N-]=[N+]=NCCOCCOCCOCCN", "slate_blue", ["bioorthogonal", "cuaac", "azide", "peg"]),
        ("clk_azido_peg2_nhs", "Azido-PEG2-NHS Active Ester CuAAC Reagent", "[N-]=[N+]=NCCOCCOCC(=O)ON1C(=O)CCC1=O", "slate_blue", ["bioorthogonal", "cuaac", "azide", "nhs_ester"]),
        ("clk_azido_peg3_nhs", "Azido-PEG3-NHS Active Ester CuAAC Reagent", "[N-]=[N+]=NCCOCCOCCOCC(=O)ON1C(=O)CCC1=O", "slate_blue", ["bioorthogonal", "cuaac", "azide", "nhs_ester"]),
        ("clk_azido_peg2_maleimide", "Azido-PEG2-Maleimide Heterobifunctional Click Linker", "[N-]=[N+]=NCCOCCOCCN1C(=O)C=CC1=O", "slate_blue", ["bioorthogonal", "cuaac", "azide", "maleimide"]),
        ("clk_picolyl_azide_chelating", "2-Picolyl Azide-Acid Cu(I)-Chelating Fast CuAAC Handle", "O=C(O)c1ccc(CN=[N+]=[N-])nc1", "slate_blue", ["bioorthogonal", "cuaac", "picolyl_azide"]),
        ("clk_picolyl_azide_nhs", "Picolyl-Azide-NHS Ester Cu(I)-Chelating Click Handle", "O=C(ON1C(=O)CCC1=O)c1ccc(CN=[N+]=[N-])nc1", "slate_blue", ["bioorthogonal", "cuaac", "picolyl_azide", "nhs_ester"]),
        ("clk_propargyl_peg2_acid", "Propargyl-PEG2-Carboxylic Acid CuAAC Alkyne Handle", "C#CCOCCOCC(=O)O", "sage_teal", ["bioorthogonal", "cuaac", "alkyne", "peg"]),
        ("clk_propargyl_peg3_acid", "Propargyl-PEG3-Carboxylic Acid CuAAC Alkyne Handle", "C#CCOCCOCCOCC(=O)O", "sage_teal", ["bioorthogonal", "cuaac", "alkyne", "peg"]),
        ("clk_propargyl_peg2_amine", "Propargyl-PEG2-Amine CuAAC Alkyne Handle", "C#CCOCCOCCN", "sage_teal", ["bioorthogonal", "cuaac", "alkyne", "peg"]),
        ("clk_propargyl_peg3_amine", "Propargyl-PEG3-Amine CuAAC Alkyne Handle", "C#CCOCCOCCOCCN", "sage_teal", ["bioorthogonal", "cuaac", "alkyne", "peg"]),
        ("clk_propargyl_peg2_nhs", "Propargyl-PEG2-NHS Active Ester CuAAC Handle", "C#CCOCCOCC(=O)ON1C(=O)CCC1=O", "sage_teal", ["bioorthogonal", "cuaac", "alkyne", "nhs_ester"]),
        ("clk_propargyl_peg2_maleimide", "Propargyl-PEG2-Maleimide Click Crosslinker", "C#CCOCCOCCN1C(=O)C=CC1=O", "sage_teal", ["bioorthogonal", "cuaac", "alkyne", "maleimide"]),
        ("clk_4_ethynylbenzoic_acid", "4-Ethynylbenzoic Acid Aryl-Alkyne Handle", "C#Cc1ccc(C(=O)O)cc1", "sage_teal", ["bioorthogonal", "cuaac", "alkyne"]),
        ("clk_4_ethynylbenzoyl_nhs", "4-Ethynylbenzoic Acid NHS Ester", "C#Cc1ccc(C(=O)ON2C(=O)CCC2=O)cc1", "sage_teal", ["bioorthogonal", "cuaac", "alkyne", "nhs_ester"]),
        # Active esters (NHS, sulfo-NHS, PFP, TFP, HOAt) & crosslinkers
        ("clk_sulfo_nhs_ester_c4", "Sulfo-NHS Valerate Water-Soluble Active Ester", "CCCCC(=O)ON1C(=O)CC(S(=O)(=O)O)C1=O", "muted_ochre", ["bioconjugation", "sulfo_nhs", "active_ester"]),
        ("clk_pfp_ester_azido_c4", "Pentafluorophenyl 5-Azidopentanoate (PFP Active Ester)", "[N-]=[N+]=NCCCCC(=O)Oc1c(F)c(F)c(F)c(F)c1F", "muted_ochre", ["bioconjugation", "pfp_ester", "active_ester"]),
        ("clk_tfp_ester_azido_c4", "2,3,5,6-Tetrafluorophenyl 5-Azidopentanoate (TFP Active Ester)", "[N-]=[N+]=NCCCCC(=O)Oc1c(F)c(F)cc(F)c1F", "muted_ochre", ["bioconjugation", "tfp_ester", "active_ester"]),
        ("clk_pfp_ester_alkyne_c4", "Pentafluorophenyl Pent-4-ynoate (Alkyne-PFP Ester)", "C#CCCC(=O)Oc1c(F)c(F)c(F)c(F)c1F", "muted_ochre", ["bioconjugation", "pfp_ester", "alkyne"]),
        ("clk_tfp_ester_alkyne_c4", "Tetrafluorophenyl Pent-4-ynoate (Alkyne-TFP Ester)", "C#CCCC(=O)Oc1c(F)c(F)cc(F)c1F", "muted_ochre", ["bioconjugation", "tfp_ester", "alkyne"]),
        ("clk_dss_bis_nhs_crosslinker", "Disuccinimidyl Suberate (DSS) Homobifunctional Crosslinker", "O=C(CCCCCCC(=O)ON1C(=O)CCC1=O)ON1C(=O)CCC1=O", "muted_ochre", ["bioconjugation", "crosslinker", "nhs_ester"]),
        ("clk_dsso_ms_cleavable", "Disuccinimidyl Sulfoxide (DSSO) MS-Cleavable Crosslinker", "O=C(CCS(=O)CCC(=O)ON1C(=O)CCC1=O)ON1C(=O)CCC1=O", "muted_ochre", ["bioconjugation", "crosslinker", "ms_cleavable"]),
        ("clk_bs3_sulfo_crosslinker", "Bis(sulfosuccinimidyl) Suberate (BS3) Crosslinker", "O=C(CCCCCCC(=O)ON1C(=O)CC(S(=O)(=O)O)C1=O)ON1C(=O)CC(S(=O)(=O)O)C1=O", "muted_ochre", ["bioconjugation", "crosslinker", "sulfo_nhs"]),
        ("clk_isothiocyanate_alkyne", "4-Ethynylphenyl Isothiocyanate Amine-Reactive Handle", "C#Cc1ccc(N=C=S)cc1", "muted_ochre", ["bioconjugation", "isothiocyanate", "alkyne"]),
        ("clk_isothiocyanate_azide", "4-Azidophenyl Isothiocyanate Dual-Reactive Handle", "[N-]=[N+]=Nc1ccc(N=C=S)cc1", "muted_ochre", ["bioconjugation", "isothiocyanate", "azide"]),
        ("clk_squarate_diethyl_azide", "Azido-Ethyl Squarate Amine-Selective Conjugation Handle", "CCOC1=C(NCCCN=[N+]=[N-])C(=O)C1=O", "muted_ochre", ["bioconjugation", "squarate", "azide"]),
        # Biotin & Desthiobiotin affinity handles
        ("clk_biotin_nhs_ester", "Biotin-NHS Ester Affinity Labeling Reagent", "O=C(CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12)ON1C(=O)CCC1=O", "dusty_plum", ["bioconjugation", "biotin", "nhs_ester", "affinity_tag"]),
        ("clk_biotin_pfp_ester", "Biotin-PFP Active Ester Affinity Tag", "O=C(CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12)Oc1c(F)c(F)c(F)c(F)c1F", "dusty_plum", ["bioconjugation", "biotin", "pfp_ester"]),
        ("clk_biotin_hydrazide", "Biotin-Hydrazide Carbonyl/Glycan Labeling Handle", "NNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "dusty_plum", ["bioconjugation", "biotin", "hydrazide"]),
        ("clk_biotin_propargylamide", "Biotin-Propargylamide (Biotin-Alkyne) Click Tag", "C#CCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "dusty_plum", ["bioconjugation", "biotin", "alkyne"]),
        ("clk_biotin_peg2_azide", "Biotin-PEG2-Azide Click Affinity Tag", "[N-]=[N+]=NCCOCCOCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "dusty_plum", ["bioconjugation", "biotin", "azide"]),
        ("clk_biotin_peg2_amine", "Biotin-PEG2-Amine Affinity Handle", "NCCOCCOCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "dusty_plum", ["bioconjugation", "biotin", "amine"]),
        ("clk_biotin_maleimide", "Biotin-Ethyl-Maleimide Thiol-Reactive Affinity Tag", "O=C1C=CC(=O)N1CCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "dusty_plum", ["bioconjugation", "biotin", "maleimide"]),
        ("clk_biotin_tetrazine", "Biotin-Methyltetrazine IEDDA Affinity Tag", "Cc1nnc(-c2ccc(CNC(=O)CCCC[C@@H]3SC[C@@H]4NC(=O)N[C@H]34)cc2)nn1", "dusty_plum", ["bioconjugation", "biotin", "tetrazine"]),
        ("clk_desthiobiotin_nhs", "Desthiobiotin-NHS Reversible Affinity Tag", "C[C@@H]1NC(=O)N[C@@H]1CCCCCC(=O)ON1C(=O)CCC1=O", "dusty_plum", ["bioconjugation", "desthiobiotin", "nhs_ester"]),
        ("clk_desthiobiotin_alkyne", "Desthiobiotin-Propargylamide Reversible Click Tag", "C#CCNC(=O)CCCCC[C@@H]1NC(=O)N[C@H]1C", "dusty_plum", ["bioconjugation", "desthiobiotin", "alkyne"]),
        ("clk_desthiobiotin_azide", "Desthiobiotin-PEG2-Azide Reversible Click Tag", "[N-]=[N+]=NCCOCCOCCNC(=O)CCCCC[C@@H]1NC(=O)N[C@H]1C", "dusty_plum", ["bioconjugation", "desthiobiotin", "azide"]),
        ("clk_desthiobiotin_amine", "Desthiobiotin-Ethylenediamine Reversible Affinity Handle", "NCCNC(=O)CCCCC[C@@H]1NC(=O)N[C@H]1C", "dusty_plum", ["bioconjugation", "desthiobiotin", "amine"]),
        ("clk_iminobiotin_acid", "2-Iminobiotin pH-Reversible Avidin Affinity Tag", "N=C1N[C@@H]2CS[C@@H](CCCCC(=O)O)[C@@H]2N1", "dusty_plum", ["bioconjugation", "iminobiotin", "affinity_tag"]),
        # Photoaffinity Probes (Diazirines, Benzophenones, Aryl Azides, Photoclick Tetrazoles)
        ("clk_pal_minimalist_alkyne_acid", "Minimalist Alkyne-Aliphatic Diazirine Carboxylic Acid PAL Tag", "C#CCCC1(CCC(=O)O)N=N1", "terracotta", ["photoaffinity", "diazirine", "alkyne", "pal"]),
        ("clk_pal_minimalist_alkyne_amine", "Minimalist Alkyne-Aliphatic Diazirine Amine PAL Tag", "C#CCCC1(CCN)N=N1", "terracotta", ["photoaffinity", "diazirine", "alkyne", "pal"]),
        ("clk_pal_minimalist_alkyne_oh", "Minimalist Alkyne-Aliphatic Diazirine Alcohol PAL Tag", "C#CCCC1(CCO)N=N1", "terracotta", ["photoaffinity", "diazirine", "alkyne", "pal"]),
        ("clk_pal_minimalist_alkyne_nhs", "Minimalist Alkyne-Diazirine NHS Ester PAL Reagent", "C#CCCC1(CCC(=O)ON2C(=O)CCC2=O)N=N1", "terracotta", ["photoaffinity", "diazirine", "nhs_ester", "pal"]),
        ("clk_pal_photo_leucine", "L-Photo-Leucine (Diazirine-Leucine Amino Acid Probe)", "CC1(C[C@H](N)C(=O)O)N=N1", "terracotta", ["photoaffinity", "diazirine", "photo_amino_acid"]),
        ("clk_pal_photo_methionine", "L-Photo-Methionine (Diazirine-Methionine Probe)", "CC1(CC[C@H](N)C(=O)O)N=N1", "terracotta", ["photoaffinity", "diazirine", "photo_amino_acid"]),
        ("clk_pal_photo_lysine", "Photo-Lysine (Diazirine-Carbamate Lysine Probe)", "CC1(CCOC(=O)NCCCC[C@H](N)C(=O)O)N=N1", "terracotta", ["photoaffinity", "diazirine", "photo_amino_acid"]),
        ("clk_pal_tfmd_benzoic_acid", "4-(3-(Trifluoromethyl)-3H-diazirin-3-yl)benzoic Acid (TFMD)", "O=C(O)c1ccc(C2(C(F)(F)F)N=N2)cc1", "terracotta", ["photoaffinity", "diazirine", "tfmd"]),
        ("clk_pal_tfmd_benzylamine", "4-(3-(Trifluoromethyl)diazirin-3-yl)benzylamine (TFMD-Amine)", "NCc1ccc(C2(C(F)(F)F)N=N2)cc1", "terracotta", ["photoaffinity", "diazirine", "tfmd"]),
        ("clk_pal_tfmd_nhs", "TFMD-Benzoic Acid NHS Ester Photoaffinity Tag", "O=C(ON1C(=O)CCC1=O)c1ccc(C2(C(F)(F)F)N=N2)cc1", "terracotta", ["photoaffinity", "diazirine", "tfmd", "nhs_ester"]),
        ("clk_pal_tfmd_alkyne", "4-(3-(Trifluoromethyl)diazirin-3-yl)-N-propargylbenzamide", "C#CCNC(=O)c1ccc(C2(C(F)(F)F)N=N2)cc1", "terracotta", ["photoaffinity", "diazirine", "tfmd", "alkyne"]),
        ("clk_pal_benzophenone_4_acid", "4-Benzoylbenzoic Acid Benzophenone Photoaffinity Tag", "O=C(O)c1ccc(C(=O)c2ccccc2)cc1", "terracotta", ["photoaffinity", "benzophenone", "pal"]),
        ("clk_pal_benzophenone_4_nhs", "4-Benzoylbenzoic Acid NHS Ester Photoaffinity Tag", "O=C(c1ccccc1)c1ccc(C(=O)ON2C(=O)CCC2=O)cc1", "terracotta", ["photoaffinity", "benzophenone", "nhs_ester"]),
        ("clk_pal_benzophenone_alkyne", "4-Benzoyl-N-propargylbenzamide Photoaffinity Probe", "C#CCNC(=O)c1ccc(C(=O)c2ccccc2)cc1", "terracotta", ["photoaffinity", "benzophenone", "alkyne"]),
        ("clk_pal_bpa_amino_acid", "4-Benzoyl-L-phenylalanine (Bpa) Photo-Crosslinking Amino Acid", "N[C@@H](Cc1ccc(C(=O)c2ccccc2)cc1)C(=O)O", "terracotta", ["photoaffinity", "benzophenone", "photo_amino_acid"]),
        ("clk_pal_pfpa_acid", "4-Azido-2,3,5,6-tetrafluorobenzoic Acid (PFPA) Photoaffinity Tag", "O=C(O)c1c(F)c(F)c(N=[N+]=[N-])c(F)c1F", "terracotta", ["photoaffinity", "aryl_azide", "pfpa"]),
        ("clk_pal_pfpa_nhs", "4-Azido-2,3,5,6-tetrafluorobenzoic Acid NHS Ester (PFPA-NHS)", "O=C(ON1C(=O)CCC1=O)c1c(F)c(F)c(N=[N+]=[N-])c(F)c1F", "terracotta", ["photoaffinity", "aryl_azide", "pfpa", "nhs_ester"]),
        ("clk_pal_pfpa_alkyne", "PFPA-Propargylamide Perfluorophenyl Azide Photoprobe", "C#CCNC(=O)c1c(F)c(F)c(N=[N+]=[N-])c(F)c1F", "terracotta", ["photoaffinity", "aryl_azide", "pfpa", "alkyne"]),
        ("clk_pal_4_azido_phe", "4-Azido-L-phenylalanine (pAzF) Genetic Code Expansion Probe", "N[C@@H](Cc1ccc(N=[N+]=[N-])cc1)C(=O)O", "terracotta", ["photoaffinity", "aryl_azide", "photo_amino_acid"]),
        ("clk_pal_photoclick_tetrazole", "2-(4-Methoxyphenyl)-5-(4-carboxyphenyl)tetrazole Photoclick Handle", "COc1ccc(-n2nc(-c3ccc(C(=O)O)cc3)nn2)cc1", "dusty_plum", ["bioorthogonal", "photoclick", "tetrazole"]),
        # Extra bioorthogonal oxime / hydrazone / aminooxy handles
        ("clk_aminooxy_peg2_azide", "Aminooxy-PEG2-Azide Oxime-Ligation Handle", "NOCCOCCOCCN=[N+]=[N-]", "slate_blue", ["bioorthogonal", "oxime_ligation", "aminooxy", "azide"]),
        ("clk_aminooxy_peg2_alkyne", "Aminooxy-PEG2-Alkyne Oxime-Ligation Handle", "C#CCOCCOCCON", "slate_blue", ["bioorthogonal", "oxime_ligation", "aminooxy", "alkyne"]),
        ("clk_aminooxy_biotin", "Aminooxy-Ethyl-Biotin Oxime-Ligation Affinity Tag", "NOCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "dusty_plum", ["bioorthogonal", "oxime_ligation", "biotin"]),
        ("clk_bcn_biotin", "BCN-Biotin SPAAC Affinity Conjugate", "O=C(OCC1[C@H]2CCC#CCC[C@@H]12)NCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn", "biotin"]),
        ("clk_dbco_biotin", "DBCO-Biotin SPAAC Affinity Conjugate", "O=C(CCC(=O)N1Cc2ccccc2C#Cc2ccccc21)NCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "slate_blue", ["bioorthogonal", "spaac", "dbco", "biotin"]),
        ("clk_tco_biotin", "TCO-Biotin IEDDA Affinity Conjugate", "O=C(O[C@H]1CCC/C=C/CC1)NCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "terracotta", ["bioorthogonal", "iedda", "tco", "biotin"]),
        ("clk_azido_c6_nhs", "6-Azidohexanoic Acid NHS Active Ester CuAAC Handle", "[N-]=[N+]=NCCCCCC(=O)ON1C(=O)CCC1=O", "slate_blue", ["bioorthogonal", "cuaac", "azide", "nhs_ester"]),
        ("clk_alkyne_c5_nhs", "Hex-5-ynoic Acid NHS Ester CuAAC Handle", "C#CCCCC(=O)ON1C(=O)CCC1=O", "sage_teal", ["bioorthogonal", "cuaac", "alkyne", "nhs_ester"]),
        ("clk_tz_me_peg3_amine", "Methyltetrazine-PEG3-Amine IEDDA Handle", "Cc1nnc(-c2ccc(OCCOCCOCCN)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "peg"]),
        ("clk_tz_h_nhs", "H-Tetrazine-Benzoic Acid NHS Ester IEDDA Handle", "O=C(ON1C(=O)CCC1=O)c1ccc(-c2nncnn2)cc1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "nhs_ester"]),
        ("clk_bcn_tetrazine_ort", "BCN-Acid (Carboxy-Bicyclo[6.1.0]non-4-yne) SPAAC Handle", "O=C(O)C1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn"]),
        ("clk_dbco_azide_c3_am", "DBCO-Propargylamide Dual-Clickable Reagent", "C#CCNC(=O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dbco", "alkyne"]),
        ("clk_pal_diazi_biotin", "Diazirine-Biotin Photoaffinity Crosslinking Tag", "CC1(CCC(=O)NCCNC(=O)CCCC[C@@H]2SC[C@@H]3NC(=O)N[C@H]23)N=N1", "terracotta", ["photoaffinity", "diazirine", "biotin"]),
        ("clk_pal_benzoph_biotin", "Benzophenone-Biotin Photoaffinity Affinity Tag", "O=C(c1ccccc1)c1ccc(C(=O)NCCNC(=O)CCCC[C@@H]2SC[C@@H]3NC(=O)N[C@H]23)cc1", "terracotta", ["photoaffinity", "benzophenone", "biotin"]),
        ("clk_pal_pfpa_biotin", "Perfluorophenyl-Azide-Biotin Photoaffinity Tag", "Fc1c(F)c(N=[N+]=[N-])c(F)c(F)c1C(=O)NCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12", "terracotta", ["photoaffinity", "pfpa", "biotin"]),
        ("clk_smcc_alkyne", "SMCC-Propargylamide Cyclohexyl-Maleimide Click Linker", "O=C1C=CC(=O)N1CC1CCC(C(=O)NCC#C)CC1", "muted_ochre", ["bioconjugation", "maleimide", "alkyne"]),
        ("clk_spdp_azide", "Pyridyl-Disulfide-Azide Cleavable Click Linker", "[N-]=[N+]=NCCNC(=O)CCSSc1ccccn1", "muted_ochre", ["bioconjugation", "disulfide", "azide"]),
        ("clk_bcn_peg3_acid", "BCN-PEG3-Carboxylic Acid Hydrophilic SPAAC Handle", "O=C(O)CCOCCOCCOCCNC(=O)OCC1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn", "peg"]),
        ("clk_dbco_peg3_nhs", "DBCO-PEG3-NHS Ester Hydrophilic SPAAC Handle", "O=C(CCOCCOCCOCCNC(=O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21)ON1C(=O)CCC1=O", "slate_blue", ["bioorthogonal", "spaac", "dbco", "nhs_ester"]),
        ("clk_tco_peg3_amine", "TCO-PEG3-Amine Hydrophilic IEDDA Handle", "NCCOCCOCCOCCNC(=O)O[C@H]1CCC/C=C/CC1", "terracotta", ["bioorthogonal", "iedda", "tco", "peg"]),
        ("clk_tz_me_peg3_nhs", "Methyltetrazine-PEG3-NHS Active Ester IEDDA Handle", "Cc1nnc(-c2ccc(OCCOCCOCC(=O)ON3C(=O)CCC3=O)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "nhs_ester"]),
        ("clk_tz_pyridyl_nhs", "2-Pyridyl-Tetrazine-NHS Ultra-Fast IEDDA Reagent", "O=C(ON1C(=O)CCC1=O)c1ccc(-c2nnc(-c3ccccn3)nn2)cc1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "nhs_ester"]),
        ("clk_sydnone_acid", "4-(3-Phenylsydnon-4-yl)benzoic Acid SPSAC Mesoionic Click Handle", "O=C(O)c1ccc(-c2c([O-])on([n+]2-c2ccccc2))cc1", "sage_teal", ["bioorthogonal", "spsac", "sydnone"]),
        ("clk_sydnone_methyl_acid", "3-(4-Carboxyphenyl)sydnone Mesoionic Cycloaddition Handle", "O=C(O)c1ccc(-[n+]2cc([O-])on2)cc1", "sage_teal", ["bioorthogonal", "spsac", "sydnone"]),
        ("clk_biotin_peg3_nhs", "Biotin-PEG3-NHS Ester Water-Soluble Affinity Tag", "O=C(CCOCCOCCOCCNC(=O)CCCC[C@@H]1SC[C@@H]2NC(=O)N[C@H]12)ON1C(=O)CCC1=O", "dusty_plum", ["bioconjugation", "biotin", "nhs_ester", "peg"]),
        ("clk_desthiobiotin_peg3_nhs", "Desthiobiotin-PEG3-NHS Ester Reversible Affinity Tag", "C[C@@H]1NC(=O)N[C@@H]1CCCCCC(=O)NCCOCCOCCOCC(=O)ON1C(=O)CCC1=O", "dusty_plum", ["bioconjugation", "desthiobiotin", "nhs_ester", "peg"]),
        ("clk_mal_peg3_nhs", "Maleimide-PEG3-NHS Heterobifunctional Crosslinker", "O=C1C=CC(=O)N1CCOCCOCCOCC(=O)ON1C(=O)CCC1=O", "muted_ochre", ["bioconjugation", "maleimide", "nhs_ester", "peg"]),
        ("clk_pal_diazi_peg2_azide", "Aliphatic Diazirine-PEG2-Azide Dual Photoaffinity-Click Tag", "CC1(CCC(=O)NCCOCCOCCN=[N+]=[N-])N=N1", "terracotta", ["photoaffinity", "diazirine", "azide", "peg"]),
        ("clk_pal_tfmd_peg2_alkyne", "TFMD-PEG2-Alkyne Trifluoromethyldiazirine Click Photoprobe", "C#CCOCCOCCNC(=O)c1ccc(C2(C(F)(F)F)N=N2)cc1", "terracotta", ["photoaffinity", "diazirine", "tfmd", "alkyne"]),
        ("clk_staudinger_peg2_biotin", "Diphenylphosphino-Benzoate-PEG2-Amine Staudinger Handle", "COC(=O)c1ccc(C(=O)NCCOCCOCCN)cc1P(c1ccccc1)c1ccccc1", "muted_ochre", ["bioorthogonal", "staudinger", "phosphine", "peg"]),
        # Additional PEG4/PEG5 bioorthogonal click handles for full V2-deduped 120 coverage
        ("clk_bcn_peg4_acid", "BCN-PEG4-Carboxylic Acid Extended SPAAC Handle", "O=C(O)CCOCCOCCOCCOCCNC(=O)OCC1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn", "peg"]),
        ("clk_bcn_peg4_amine", "BCN-PEG4-Amine Extended SPAAC Handle", "NCCOCCOCCOCCOCCNC(=O)OCC1[C@H]2CCC#CCC[C@@H]12", "sage_teal", ["bioorthogonal", "spaac", "bcn", "peg"]),
        ("clk_bcn_peg4_nhs", "BCN-PEG4-NHS Ester Extended SPAAC Handle", "O=C(CCOCCOCCOCCOCCNC(=O)OCC1[C@H]2CCC#CCC[C@@H]12)ON1C(=O)CCC1=O", "sage_teal", ["bioorthogonal", "spaac", "bcn", "nhs_ester"]),
        ("clk_dbco_peg4_acid", "DBCO-PEG4-Carboxylic Acid Extended SPAAC Handle", "O=C(O)CCOCCOCCOCCOCCNC(=O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dbco", "peg"]),
        ("clk_dbco_peg4_amine", "DBCO-PEG4-Amine Extended SPAAC Handle", "NCCOCCOCCOCCOCCNC(=O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21", "slate_blue", ["bioorthogonal", "spaac", "dbco", "peg"]),
        ("clk_dbco_peg4_nhs", "DBCO-PEG4-NHS Ester Extended SPAAC Handle", "O=C(CCOCCOCCOCCOCCNC(=O)CCC(=O)N1Cc2ccccc2C#Cc2ccccc21)ON1C(=O)CCC1=O", "slate_blue", ["bioorthogonal", "spaac", "dbco", "nhs_ester"]),
        ("clk_tco_peg4_acid", "TCO-PEG4-Carboxylic Acid Extended IEDDA Handle", "O=C(O)CCOCCOCCOCCOCCNC(=O)O[C@H]1CCC/C=C/CC1", "terracotta", ["bioorthogonal", "iedda", "tco", "peg"]),
        ("clk_tco_peg4_amine", "TCO-PEG4-Amine Extended IEDDA Handle", "NCCOCCOCCOCCOCCNC(=O)O[C@H]1CCC/C=C/CC1", "terracotta", ["bioorthogonal", "iedda", "tco", "peg"]),
        ("clk_tco_peg4_nhs", "TCO-PEG4-NHS Ester Extended IEDDA Handle", "O=C(CCOCCOCCOCCOCCNC(=O)O[C@H]1CCC/C=C/CC1)ON1C(=O)CCC1=O", "terracotta", ["bioorthogonal", "iedda", "tco", "nhs_ester"]),
        ("clk_tz_me_peg4_acid", "Methyltetrazine-PEG4-Carboxylic Acid Extended IEDDA Handle", "Cc1nnc(-c2ccc(OCCOCCOCCOCC(=O)O)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "peg"]),
        ("clk_tz_me_peg4_amine", "Methyltetrazine-PEG4-Amine Extended IEDDA Handle", "Cc1nnc(-c2ccc(OCCOCCOCCOCCN)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "peg"]),
        ("clk_tz_me_peg4_nhs", "Methyltetrazine-PEG4-NHS Ester Extended IEDDA Handle", "Cc1nnc(-c2ccc(OCCOCCOCCOCC(=O)ON3C(=O)CCC3=O)cc2)nn1", "dusty_plum", ["bioorthogonal", "iedda", "tetrazine", "nhs_ester"]),
        ("clk_sydnone_peg2_amine", "3-(4-Carboxyphenyl)sydnone-PEG2-Amine SPSAC Click Handle", "NCCOCCOCCNC(=O)c1ccc(-[n+]2cc([O-])on2)cc1", "sage_teal", ["bioorthogonal", "spsac", "sydnone", "peg"]),
        ("clk_sydnone_peg2_azide", "3-(4-Carboxyphenyl)sydnone-PEG2-Azide Dual Click Handle", "[N-]=[N+]=NCCOCCOCCNC(=O)c1ccc(-[n+]2cc([O-])on2)cc1", "sage_teal", ["bioorthogonal", "spsac", "sydnone", "azide"]),
        ("clk_sydnone_peg2_nhs", "3-(4-Carboxyphenyl)sydnone-PEG2-NHS Ester SPSAC Handle", "O=C(ON1C(=O)CCC1=O)CCOCCOCCNC(=O)c1ccc(-[n+]2cc([O-])on2)cc1", "sage_teal", ["bioorthogonal", "spsac", "sydnone", "nhs_ester"]),
    ]
    for sl, ti, sm, pal, tgs in bioconj_landmarks:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="labware-assays", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:35222", "bioorthogonal_reagent"],
        )


# =============================================================================
# PILLAR 6: Radiopharmaceutical Chelators & Contrast Ligands (target = 100)
# =============================================================================

def build_pillar_6_radioligands(reg: V3ChemRegistry, target: int = 100) -> None:
    pillar = "p6_radioligands"
    col = "Radiopharmaceutical Chelators & Contrast Ligands"

    def need() -> bool:
        return reg.count_pillar(pillar) < target

    chelators: List[Tuple[str, str, str, str, List[str]]] = [
        # Macrocyclic DOTA / NOTA / DOTAGA / PCTA / TETA / MRI Contrast Ligands
        ("rad_dota_chelator", "DOTA (1,4,7,10-Tetraazacyclododecane-1,4,7,10-tetraacetic Acid)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dota", "macrocycle"]),
        ("rad_do3a_chelator", "DO3A (1,4,7,10-Tetraazacyclododecane-1,4,7-triacetic Acid)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCNCC1", "slate_blue", ["radioligand", "chelator", "do3a", "macrocycle"]),
        ("rad_do2a_chelator", "trans-DO2A (Cyclen-1,7-diacetic Acid)", "O=C(O)CN1CCNCCN(CC(=O)O)CCNCC1", "slate_blue", ["radioligand", "chelator", "do2a", "macrocycle"]),
        ("rad_cyclen_core", "Cyclen (1,4,7,10-Tetraazacyclododecane) Macrocyclic Core", "C1CNCCNCCNCCN1", "slate_blue", ["radioligand", "chelator", "cyclen", "macrocycle"]),
        ("rad_dota_nhs_ester", "DOTA-NHS Ester Bifunctional Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)ON2C(=O)CCC2=O)CC1", "slate_blue", ["radioligand", "chelator", "dota", "nhs_ester"]),
        ("rad_dota_maleimide", "DOTA-Maleimide Thiol-Conjugatable Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)NCCN2C(=O)C=CC2=O)CC1", "slate_blue", ["radioligand", "chelator", "dota", "maleimide"]),
        ("rad_dota_azide", "DOTA-PEG2-Azide Click-Ready Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)NCCOCCN=[N+]=[N-])CC1", "slate_blue", ["radioligand", "chelator", "dota", "azide"]),
        ("rad_dota_alkyne", "DOTA-Propargylamide Click-Ready Radiometal Chelator", "C#CCNC(=O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dota", "alkyne"]),
        ("rad_dota_amine", "DOTA-Ethylenediamine Bifunctional Chelator", "NCCNC(=O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dota", "amine"]),
        ("rad_dota_p_scn_bn", "p-SCN-Bn-DOTA Isothiocyanate Bifunctional Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CC(Cc2ccc(N=C=S)cc2)N(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dota", "isothiocyanate"]),
        ("rad_dota_p_nh2_bn", "p-NH2-Bn-DOTA Benzylamine-Backbone Bifunctional Chelator", "Nc1ccc(CC2CN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CCN2CC(=O)O)cc1", "slate_blue", ["radioligand", "chelator", "dota"]),
        ("rad_dota_tetrazine", "DOTA-Methyltetrazine Pretargeted Radiotherapy Chelator", "Cc1nnc(-c2ccc(CNC(=O)CN3CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC3)cc2)nn1", "slate_blue", ["radioligand", "chelator", "dota", "tetrazine"]),
        ("rad_dota_tco", "DOTA-TCO Pretargeted Radioimmunotherapy Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)NCCNC(=O)O[C@H]2CCC/C=C/CC2)CC1", "slate_blue", ["radioligand", "chelator", "dota", "tco"]),
        ("rad_dota_bcn", "DOTA-BCN SPAAC-Ready Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)NCCNC(=O)OCC2[C@H]3CCC#CCC[C@@H]23)CC1", "slate_blue", ["radioligand", "chelator", "dota", "bcn"]),
        ("rad_dotaga_chelator", "DOTAGA (2-(4,7,10-Tris(carboxymethyl)cyclen-1-yl)pentanedioic Acid)", "O=C(O)CCC(C(=O)O)N1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dotaga", "macrocycle"]),
        ("rad_dotaga_anhydride", "DOTAGA-Glutaric Monoamide Conjugatable Chelator", "NC(=O)CCC(C(=O)O)N1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dotaga"]),
        ("rad_dotam_tetraamide", "DOTAM / TCMC (Cyclen-Tetraacetamide Pb-212 Alpha-Therapy Chelator)", "NC(=O)CN1CCN(CC(=O)N)CCN(CC(=O)N)CCN(CC(=O)N)CC1", "slate_blue", ["radioligand", "chelator", "dotam", "tcmc", "pb212"]),
        ("rad_dotp_tetraphosphonate", "DOTP (Cyclen-Tetramethylenephosphonic Acid Bone-Seeking Chelator)", "O=P(O)(O)CN1CCN(CP(=O)(O)O)CCN(CP(=O)(O)O)CCN(CP(=O)(O)O)CC1", "slate_blue", ["radioligand", "chelator", "dotp", "phosphonate"]),
        ("rad_hp_do3a_mri", "HP-DO3A (Hydroxypropyl-DO3A Macrocyclic MRI Contrast Ligand)", "CC(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "sage_teal", ["mri_contrast", "chelator", "hp_do3a", "macrocycle"]),
        ("rad_bt_do3a_mri", "BT-DO3A (Dihydroxy-Hydroxymethylpropyl-DO3A MRI Contrast Ligand)", "OCC(O)C(CO)N1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "sage_teal", ["mri_contrast", "chelator", "bt_do3a", "macrocycle"]),
        # NOTA / NODAGA / TRAP / PCTA / TETA / CB-TE2A / AAZTA / DATA / Macropa
        ("rad_nota_chelator", "NOTA (1,4,7-Triazacyclononane-1,4,7-triacetic Acid)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CC1", "sage_teal", ["radioligand", "chelator", "nota", "ga68", "alf18"]),
        ("rad_noda_chelator", "NODA (1,4,7-Triazacyclononane-1,4-diacetic Acid Al18F Chelator)", "O=C(O)CN1CCN(CC(=O)O)CCNCC1", "sage_teal", ["radioligand", "chelator", "noda", "alf18"]),
        ("rad_noda_mpaa", "NODA-MPAA (Methylphenylacetic Acid Al18F Chelator)", "O=C(O)Cc1ccc(CN2CCN(CC(=O)O)CCN(CC(=O)O)CC2)cc1", "sage_teal", ["radioligand", "chelator", "noda", "alf18"]),
        ("rad_nodaga_chelator", "NODAGA (Ga-68 / Cu-64 Bifunctional Triaza Chelator)", "O=C(O)CCC(C(=O)O)N1CCN(CC(=O)O)CCN(CC(=O)O)CC1", "sage_teal", ["radioligand", "chelator", "nodaga", "ga68"]),
        ("rad_nota_nhs_ester", "NOTA-NHS Ester Bifunctional Ga-68/Cu-64 Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)ON2C(=O)CCC2=O)CC1", "sage_teal", ["radioligand", "chelator", "nota", "nhs_ester"]),
        ("rad_nota_maleimide", "NOTA-Maleimide Thiol-Reactive Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)NCCN2C(=O)C=CC2=O)CC1", "sage_teal", ["radioligand", "chelator", "nota", "maleimide"]),
        ("rad_nota_p_scn_bn", "p-SCN-Bn-NOTA Isothiocyanate Bifunctional Chelator", "O=C(O)CN1CCN(CC(=O)O)CC(Cc2ccc(N=C=S)cc2)N(CC(=O)O)CC1", "sage_teal", ["radioligand", "chelator", "nota", "isothiocyanate"]),
        ("rad_nota_azide", "NOTA-PEG2-Azide Click-Ready Ga-68 Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)NCCOCCN=[N+]=[N-])CC1", "sage_teal", ["radioligand", "chelator", "nota", "azide"]),
        ("rad_notp_phosphonate", "NOTP (Triazacyclononane-Tris(methylenephosphonic Acid))", "O=P(O)(O)CN1CCN(CP(=O)(O)O)CCN(CP(=O)(O)O)CC1", "sage_teal", ["radioligand", "chelator", "notp"]),
        ("rad_trap_phosphinate", "TRAP (Triazacyclononane-Tris(2-carboxyethylphosphinic Acid))", "O=C(O)CCP(=O)(O)CN1CCN(CP(=O)(O)CCC(=O)O)CCN(CP(=O)(O)CCC(=O)O)CC1", "sage_teal", ["radioligand", "chelator", "trap", "ga68"]),
        ("rad_pcta_chelator", "PCTA (3,6,9,15-Tetraazabicyclo[9.3.1]pentadeca-triene Triacetic Acid)", "O=C(O)CN1CCN(CC(=O)O)Cc2cccc(n2)CN(CC(=O)O)CC1", "dusty_plum", ["radioligand", "chelator", "pcta", "macrocycle"]),
        ("rad_pcta_p_scn_bn", "p-SCN-Bn-PCTA Bifunctional Pyridine-Macrocycle Chelator", "O=C(O)CN1CCN(CC(=O)O)Cc2cc(Cc3ccc(N=C=S)cc3)cc(n2)CN(CC(=O)O)CC1", "dusty_plum", ["radioligand", "chelator", "pcta"]),
        ("rad_teta_chelator", "TETA (Cyclam-1,4,8,11-tetraacetic Acid Cu-64 Chelator)", "O=C(O)CN1CCCN(CC(=O)O)CCN(CC(=O)O)CCCN(CC(=O)O)CC1", "dusty_plum", ["radioligand", "chelator", "teta", "cu64"]),
        ("rad_te2a_chelator", "TE2A (Cyclam-1,8-diacetic Acid Cu-64 Chelator)", "O=C(O)CN1CCCNCCN(CC(=O)O)CCCNCC1", "dusty_plum", ["radioligand", "chelator", "te2a", "cu64"]),
        ("rad_cb_te2a_crossbridged", "CB-TE2A (Cross-Bridged Cyclam Diacetic Acid Cu-64 Chelator)", "O=C(O)CN1CCN2CCCN(CC(=O)O)CCN(CCC1)CC2", "dusty_plum", ["radioligand", "chelator", "cb_te2a", "cu64"]),
        ("rad_cyclam_core", "Cyclam (1,4,8,11-Tetraazacyclotetradecane) Macrocyclic Core", "C1CNCCCNCCNCCC1", "dusty_plum", ["radioligand", "chelator", "cyclam"]),
        ("rad_aazta_chelator", "AAZTA (6-Amino-6-methylperhydro-1,4-diazepine-Tetraacetic Acid)", "CC1(N(CC(=O)O)CC(=O)O)CN(CC(=O)O)CCN(CC(=O)O)C1", "dusty_plum", ["radioligand", "chelator", "aazta", "ga68"]),
        ("rad_data_chelator", "DATA (6-Amino-1,4-diazepine-Triacetic Acid Room-Temp Ga-68 Chelator)", "CC1(NC(C)C(=O)O)CN(CC(=O)O)CCN(CC(=O)O)C1", "dusty_plum", ["radioligand", "chelator", "data", "ga68"]),
        ("rad_macropa_ac225", "Macropa (Diaza-18-Crown-6 Dipicolinate Ac-225 Alpha-Therapy Chelator)", "O=C(O)c1cccc(CN2CCOCCOCCN(Cc3cccc(C(=O)O)n3)CCOCCOCC2)n1", "terracotta", ["radioligand", "chelator", "macropa", "ac225", "alpha_therapy"]),
        ("rad_macropa_ncs", "Macropa-NCS Bifunctional Actinium-225 Chelator", "O=C(O)c1cc(N=C=S)cc(CN2CCOCCOCCN(Cc3cccc(C(=O)O)n3)CCOCCOCC2)n1", "terracotta", ["radioligand", "chelator", "macropa", "ac225"]),
        ("rad_pypa_chelator", "H4pypa (Pyridyl-Dipicolinate Acyclic Radiometal Chelator)", "O=C(O)c1cccc(CN(CC(=O)O)Cc2cccc(CN(CC(=O)O)Cc3cccc(C(=O)O)n3)n2)n1", "terracotta", ["radioligand", "chelator", "pypa", "lu177"]),
        # Acyclic polyaminocarboxylates & Siderophore / Hydroxamate / HOPO chelators
        ("rad_dtpa_chelator", "DTPA (Diethylenetriaminepentaacetic Acid)", "O=C(O)CN(CCN(CC(=O)O)CC(=O)O)CCN(CC(=O)O)CC(=O)O", "muted_ochre", ["radioligand", "chelator", "dtpa", "mri_contrast"]),
        ("rad_chx_a_dtpa", "CHX-A''-DTPA (Cyclohexyl-DTPA Immunoconjugate Chelator)", "O=C(O)CN(CC(=O)O)C1CCCCC1N(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "muted_ochre", ["radioligand", "chelator", "chx_dtpa", "y90"]),
        ("rad_edta_chelator", "EDTA (Ethylenediaminetetraacetic Acid)", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "muted_ochre", ["radioligand", "chelator", "edta"]),
        ("rad_egta_chelator", "EGTA (Ethylene Glycol Bis(2-aminoethyl Ether)-Tetraacetic Acid)", "O=C(O)CN(CC(=O)O)CCOCCOCCN(CC(=O)O)CC(=O)O", "muted_ochre", ["radioligand", "chelator", "egta"]),
        ("rad_hbed_chelator", "HBED (N,N'-Bis(2-hydroxybenzyl)ethylenediamine-N,N'-diacetic Acid)", "O=C(O)CN(Cc1ccccc1O)CCN(Cc1ccccc1O)CC(=O)O", "muted_ochre", ["radioligand", "chelator", "hbed", "ga68"]),
        ("rad_hbed_cc_psma11", "HBED-CC (Bis(carboxyethyl-hydroxybenzyl)ethylenediamine-Diacetic Acid)", "O=C(O)CCc1ccc(O)c(CN(CC(=O)O)CCN(CC(=O)O)Cc2cc(CCC(=O)O)ccc2O)c1", "muted_ochre", ["radioligand", "chelator", "hbed_cc", "ga68", "psma"]),
        ("rad_h2dedpa_chelator", "H2dedpa (Ethylenediamine-Dipicolinic Acid Ga-68 Chelator)", "O=C(O)c1cccc(CNCCNCc2cccc(C(=O)O)n2)n1", "muted_ochre", ["radioligand", "chelator", "dedpa", "ga68"]),
        ("rad_h4octapa_chelator", "H4octapa (Octadentate Dipicolinate-Diacetic Acid In-111/Lu-177 Chelator)", "O=C(O)CN(Cc1cccc(C(=O)O)n1)CCN(CC(=O)O)Cc1cccc(C(=O)O)n1", "muted_ochre", ["radioligand", "chelator", "octapa"]),
        ("rad_dfo_siderophore", "Deferoxamine (DFO) Tris-Hydroxamate Zr-89 Immuno-PET Chelator", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCN", "terracotta", ["radioligand", "chelator", "dfo", "zr89", "siderophore"]),
        ("rad_dfo_succinyl_acid", "N-Succinyl-DFO Carboxylic Acid Zr-89 Chelator", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)O", "terracotta", ["radioligand", "chelator", "dfo", "zr89"]),
        ("rad_dfo_maleimide", "DFO-Maleimide Thiol-Conjugatable Zr-89 Chelator", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCN1C(=O)C=CC1=O", "terracotta", ["radioligand", "chelator", "dfo", "zr89", "maleimide"]),
        ("rad_dfo_p_scn_bn", "p-SCN-Bn-DFO Thiourea-Linked Zr-89 Immuno-PET Chelator", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=S)Nc1ccc(N=C=S)cc1", "terracotta", ["radioligand", "chelator", "dfo", "zr89"]),
        ("rad_dfo_squaramide", "DFO-Squaramide-Ethyl Bioconjugation Zr-89 Chelator", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC1=C(OCC)C(=O)C1=O", "terracotta", ["radioligand", "chelator", "dfo", "zr89", "squaramide"]),
        ("rad_dfo_azide", "DFO-Azide Click-Ready Zr-89 Chelator", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCCNC(=O)CCCN=[N+]=[N-]", "terracotta", ["radioligand", "chelator", "dfo", "zr89", "azide"]),
        ("rad_bis_hydroxamate_motif", "Bis-Hydroxamate Minimal Siderophore Chelator Motif", "CC(=O)N(O)CCCCCNC(=O)CCC(=O)N(O)CCCCC(=O)O", "terracotta", ["radioligand", "chelator", "hydroxamate", "siderophore"]),
        ("rad_3_4_hopo_unit", "1,2-Hydroxypyridinone (1,2-HOPO) Zr-89/Th-227 Donor Unit", "O=C(O)c1cccc(=O)n1O", "terracotta", ["radioligand", "chelator", "hopo", "zr89", "th227"]),
        ("rad_bis_hopo_ethyl", "Bis(1,2-HOPO)-Ethylenediamine Tetradentate Chelator", "O=c1cccc(C(=O)NCCNC(=O)c2cccc(=O)n2O)n1O", "terracotta", ["radioligand", "chelator", "hopo", "zr89"]),
        ("rad_3_2_hopo_me", "1-Methyl-3-hydroxypyridin-2-one (3,2-HOPO) Donor Chelator", "Cn1ccc(C(=O)O)c(O)c1=O", "terracotta", ["radioligand", "chelator", "hopo"]),
        # Tc-99m / Re-188 HYNIC, MAG3, N2S2, Tricine
        ("rad_hynic_acid", "HYNIC (6-Hydrazinonicotinic Acid) Tc-99m Chelator", "NNc1ccc(C(=O)O)cn1", "slate_blue", ["radioligand", "chelator", "hynic", "tc99m"]),
        ("rad_hynic_nhs", "HYNIC-NHS Ester (Succinimidyl 6-Hydrazinonicotinate)", "NNc1ccc(C(=O)ON2C(=O)CCC2=O)cn1", "slate_blue", ["radioligand", "chelator", "hynic", "tc99m", "nhs_ester"]),
        ("rad_hynic_hydrazone_protected", "6-(2-(4-Sulfobenzylidene)hydrazinyl)nicotinic Acid (HYNIC-Hydrazone)", "O=C(O)c1ccc(N/N=C/c2ccc(S(=O)(=O)O)cc2)nc1", "slate_blue", ["radioligand", "chelator", "hynic", "tc99m"]),
        ("rad_hynic_maleimide", "HYNIC-Maleimide Thiol-Conjugatable Tc-99m Chelator", "NNc1ccc(C(=O)NCCN2C(=O)C=CC2=O)cn1", "slate_blue", ["radioligand", "chelator", "hynic", "tc99m"]),
        ("rad_tricine_coligand", "Tricine (N-Tris(hydroxymethyl)methylglycine) HYNIC Coligand", "O=C(O)CNC(CO)(CO)CO", "slate_blue", ["radioligand", "coligand", "tricine", "tc99m"]),
        ("rad_edda_coligand", "EDDA (Ethylenediamine-N,N'-diacetic Acid) HYNIC Coligand", "O=C(O)CNCCNCC(=O)O", "slate_blue", ["radioligand", "coligand", "edda", "tc99m"]),
        ("rad_mag3_tc99m", "MAG3 (Mercaptoacetyltriglycine) Tc-99m Renal Chelator", "O=C(O)CNC(=O)CNC(=O)CNC(=O)CS", "muted_ochre", ["radioligand", "chelator", "mag3", "tc99m"]),
        ("rad_n2s2_mama_chelator", "MAMA (Monoamine-Monoamide Dithiol) N2S2 Tc-99m Chelator", "O=C(CS)NCCNCCS", "muted_ochre", ["radioligand", "chelator", "n2s2", "tc99m"]),
        ("rad_n2s2_bat_chelator", "BAT (Bis(aminoethanethiol)) N2S2 Tc-99m/Re-188 Chelator", "CC(C)(S)CNCCNCC(C)(C)S", "muted_ochre", ["radioligand", "chelator", "n2s2", "tc99m"]),
        ("rad_his_tricarbonyl_tag", "N-Alpha-Histidinyl-Acetate [99mTc(CO)3]+ Tridentate Chelator", "O=C(O)CN[C@@H](Cc1c[nH]cn1)C(=O)O", "muted_ochre", ["radioligand", "chelator", "tc99m"]),
        ("rad_dpa_tricarbonyl", "Dipicolylamine-Butyric Acid [99mTc(CO)3]+ Tridentate Chelator", "O=C(O)CCCN(Cc1ccccn1)Cc1ccccn1", "muted_ochre", ["radioligand", "chelator", "dpa", "tc99m"]),
        # PSMA & FAP Targeted Radioligand Pharmacophores
        ("rad_psma_kue_core", "Glu-Urea-Lys (KuE) PSMA-Targeting Radioligand Pharmacophore", "O=C(O)[C@@H](CCCCN)NC(=O)N[C@@H](CCC(=O)O)C(=O)O", "sage_teal", ["radioligand", "psma", "urea_glu_lys"]),
        ("rad_psma_eue_core", "Glu-Urea-Glu (EuE) PSMA-Targeting Pharmacophore", "O=C(O)CC[C@H](NC(=O)N[C@@H](CCC(=O)O)C(=O)O)C(=O)O", "sage_teal", ["radioligand", "psma", "urea_glu_glu"]),
        ("rad_psma_kue_naphthylalanine", "KuE-2-Naphthylalanine PSMA-617-Class Targeting Motif", "O=C(O)[C@@H](CCCCNC(=O)[C@H](N)Cc1ccc2ccccc2c1)NC(=O)N[C@@H](CCC(=O)O)C(=O)O", "sage_teal", ["radioligand", "psma", "urea_glu_lys", "naphthylalanine"]),
        ("rad_psma_kue_tranexamic", "KuE-Tranexamic Acid-2-Nal PSMA Targeting Linker", "O=C(O)[C@@H](CCCCNC(=O)[C@H](Cc1ccc2ccccc2c1)NC(=O)C1CCC(CN)CC1)NC(=O)N[C@@H](CCC(=O)O)C(=O)O", "sage_teal", ["radioligand", "psma", "urea_glu_lys"]),
        ("rad_psma_dcpyl_18f", "2-(3-(1-Carboxy-5-((6-fluoropyridin-3-yl)carbonylamino)pentyl)ureido)pentanedioic Acid (DCFPyL)", "O=C(O)CC[C@H](NC(=O)N[C@@H](CCCCNC(=O)c1ccc(F)nc1)C(=O)O)C(=O)O", "sage_teal", ["radioligand", "psma", "f18_pet", "urea_glu_lys"]),
        ("rad_psma_1007_fluoropyridine", "Fluoronicotinoyl-Glu-Urea-Lys-Phe PSMA-1007-Class Motif", "O=C(O)CC[C@H](NC(=O)N[C@@H](CCCCNC(=O)[C@H](Cc1ccccc1)NC(=O)c1ccc(F)nc1)C(=O)O)C(=O)O", "sage_teal", ["radioligand", "psma", "f18_pet"]),
        ("rad_psma_iodobenzoyl_kue", "4-Iodobenzoyl-Glu-Urea-Lys SPECT/I-131 PSMA Motif", "O=C(O)CC[C@H](NC(=O)N[C@@H](CCCCNC(=O)c1ccc(I)cc1)C(=O)O)C(=O)O", "sage_teal", ["radioligand", "psma", "i131", "urea_glu_lys"]),
        ("rad_fapi_quinoline_core", "Quinoline-4-carbonyl-Gly-(2S)-Cyanopyrrolidine FAP-Targeting Core", "N#C[C@@H]1CCCN1C(=O)CNC(=O)c1ccnc2ccccc12", "dusty_plum", ["radioligand", "fap", "fapi", "cyanopyrrolidine"]),
        ("rad_fapi_difluoro_core", "Quinoline-4-carbonyl-Gly-4,4-Difluoro-2-cyanopyrrolidine (FAPI-04 Core)", "N#C[C@@H]1CC(F)(F)CN1C(=O)CNC(=O)c1ccnc2ccc(OCCC)cc12", "dusty_plum", ["radioligand", "fap", "fapi", "fluorinated"]),
        ("rad_fapi_piperazine_linker", "Piperazinyl-Propoxy-Quinoline-FAPI Conjugatable Core", "N#C[C@@H]1CC(F)(F)CN1C(=O)CNC(=O)c1ccnc2ccc(OCCCN3CCNCC3)cc12", "dusty_plum", ["radioligand", "fap", "fapi"]),
        # F-18 PET Prosthetic Groups & Silicon-Fluoride Acceptors (SiFA)
        ("rad_f18_sfb", "N-Succinimidyl 4-Fluorobenzoate ([18F]SFB) PET Prosthetic Group", "O=C(ON1C(=O)CCC1=O)c1ccc(F)cc1", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "sfb"]),
        ("rad_f18_fba", "4-Fluorobenzaldehyde ([18F]FBA) Oxime-Ligation PET Prosthetic Group", "O=Cc1ccc(F)cc1", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "fba"]),
        ("rad_f18_fpy_tfp", "2,3,5,6-Tetrafluorophenyl 6-Fluoronicotinate ([18F]FPy-TFP) Prosthetic Group", "O=C(Oc1c(F)c(F)cc(F)c1F)c1ccc(F)nc1", "terracotta", ["radioligand", "f18_pet", "prosthetic_group"]),
        ("rad_f18_fpy_nhs", "N-Succinimidyl 6-Fluoronicotinate ([18F]FPy-NHS) PET Prosthetic Group", "O=C(ON1C(=O)CCC1=O)c1ccc(F)nc1", "terracotta", ["radioligand", "f18_pet", "prosthetic_group"]),
        ("rad_f18_fluoroethyl_azide", "2-Fluoroethyl Azide ([18F]FEA) Click PET Prosthetic Group", "FCCN=[N+]=[N-]", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "azide"]),
        ("rad_f18_fluoroethyl_triazole_acid", "1-(2-Fluoroethyl)-1H-1,2,3-triazole-4-carboxylic Acid PET Prosthetic Motif", "O=C(O)c1cn(CCF)nn1", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "triazole"]),
        ("rad_f18_fluoroethyl_triazole_bn", "1-(2-Fluoroethyl)-4-(aminomethyl)-1,2,3-triazole PET Prosthetic Motif", "NCc1cn(CCF)nn1", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "triazole"]),
        ("rad_f18_fluoropropyl_triazole", "1-(3-Fluoropropyl)-1,2,3-triazole-4-propanoic Acid PET Motif", "O=C(O)CCc1cn(CCCF)nn1", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "triazole"]),
        ("rad_f18_fluoro_peg2_azide", "1-Azido-2-(2-(2-fluoroethoxy)ethoxy)ethane ([18F]F-PEG2-Azide)", "FCCOCCOCCN=[N+]=[N-]", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "peg"]),
        ("rad_f18_fluoro_peg2_alkyne", "3-(2-(2-Fluoroethoxy)ethoxy)prop-1-yne ([18F]F-PEG2-Alkyne)", "C#CCOCCOCCF", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "alkyne"]),
        ("rad_f18_fbem_maleimide", "N-(2-(4-Fluorobenzamido)ethyl)maleimide ([18F]FBEM) Thiol PET Prosthetic", "O=C1C=CC(=O)N1CCNC(=O)c1ccc(F)cc1", "terracotta", ["radioligand", "f18_pet", "prosthetic_group", "maleimide"]),
        ("rad_f18_sifa_aldehyde", "4-(Di-tert-butylfluorosilyl)benzaldehyde (SiFA-Aldehyde) PET Prosthetic", "CC(C)(C)[Si](F)(c1ccc(C=O)cc1)C(C)(C)C", "terracotta", ["radioligand", "f18_pet", "sifa", "prosthetic_group"]),
        ("rad_f18_sifa_isothiocyanate", "4-(Di-tert-butylfluorosilyl)phenyl Isothiocyanate (SiFA-NCS)", "CC(C)(C)[Si](F)(c1ccc(N=C=S)cc1)C(C)(C)C", "terracotta", ["radioligand", "f18_pet", "sifa", "prosthetic_group"]),
        ("rad_f18_sifa_acid", "4-(Di-tert-butylfluorosilyl)benzoic Acid (SiFA-Acid)", "CC(C)(C)[Si](F)(c1ccc(C(=O)O)cc1)C(C)(C)C", "terracotta", ["radioligand", "f18_pet", "sifa", "prosthetic_group"]),
        ("rad_f18_sifa_maleimide", "SiFA-Maleimide Thiol-Reactive Isotopic-Exchange PET Prosthetic", "CC(C)(C)[Si](F)(c1ccc(C(=O)NCCN2C(=O)C=CC2=O)cc1)C(C)(C)C", "terracotta", ["radioligand", "f18_pet", "sifa", "maleimide"]),
        ("rad_f18_ambf3_alkyne", "Ammoniomethyl-Trifluoroborate Alkyne (AMBF3) F-18 Click Prosthetic", "C#CC[N+](C)(C)C[B-](F)(F)F", "terracotta", ["radioligand", "f18_pet", "bf3", "prosthetic_group"]),
        ("rad_f18_fet_tyrosine", "O-(2-Fluoroethyl)-L-tyrosine ([18F]FET) Amino-Acid PET Tracer", "N[C@@H](Cc1ccc(OCCF)cc1)C(=O)O", "sage_teal", ["radioligand", "f18_pet", "pet_tracer"]),
        ("rad_f18_fmiso_hypoxia", "1-(2-Nitroimidazol-1-yl)-3-fluoropropan-2-ol ([18F]FMISO) Hypoxia PET Tracer", "O=[N+]([O-])c1nccn1CC(O)CF", "sage_teal", ["radioligand", "f18_pet", "hypoxia_tracer"]),
        ("rad_f18_fdopa_tracer", "6-Fluoro-L-DOPA ([18F]FDOPA) Neuro-PET Tracer", "N[C@@H](Cc1cc(O)c(O)cc1F)C(=O)O", "sage_teal", ["radioligand", "f18_pet", "pet_tracer"]),
        ("rad_f18_fallypride_core", "5-(3-Fluoropropyl)-2,3-dimethoxybenzamide PET Radioligand Core", "COc1cc(CCCF)cc(C(=O)NC)c1OC", "sage_teal", ["radioligand", "f18_pet", "pet_tracer"]),
        ("rad_f18_fluoro_tco", "5-(2-Fluoroethoxy)-trans-cyclooctene ([18F]F-TCO) Pretargeted PET Probe", "FCCO[C@H]1CCC/C=C/CC1", "terracotta", ["radioligand", "f18_pet", "tco", "pretargeting"]),
        ("rad_f18_fluoro_tetrazine", "3-(4-(2-Fluoroethoxy)phenyl)-6-methyl-1,2,4,5-tetrazine ([18F]F-Tz)", "Cc1nnc(-c2ccc(OCCF)cc2)nn1", "dusty_plum", ["radioligand", "f18_pet", "tetrazine", "pretargeting"]),
        # Extra chelators for safety margin if any V2 collision occurs (e.g. EDTA/DTPA)
        ("rad_do3a_butyne", "DO3A-Butynyl-Amide Click Radiometal Chelator", "C#CCCNC(=O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dota"]),
        ("rad_dota_dbco", "DOTA-DBCO SPAAC Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)NCCC(=O)N2Cc3ccccc3C#Cc3ccccc32)CC1", "slate_blue", ["radioligand", "chelator", "dota", "dbco"]),
        ("rad_nota_tco", "NOTA-TCO Pretargeted Ga-68/Al18F Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)NCCNC(=O)O[C@H]2CCC/C=C/CC2)CC1", "sage_teal", ["radioligand", "chelator", "nota", "tco"]),
        ("rad_nota_tetrazine", "NOTA-Methyltetrazine Pretargeted PET Chelator", "Cc1nnc(-c2ccc(CNC(=O)CN3CCN(CC(=O)O)CCN(CC(=O)O)CC3)cc2)nn1", "sage_teal", ["radioligand", "chelator", "nota", "tetrazine"]),
        ("rad_teta_nhs", "TETA-NHS Ester Bifunctional Cu-64 Chelator", "O=C(O)CN1CCCN(CC(=O)O)CCN(CC(=O)O)CCCN(CC(=O)ON2C(=O)CCC2=O)CC1", "dusty_plum", ["radioligand", "chelator", "teta", "cu64"]),
        ("rad_dtpa_p_scn_bn", "p-SCN-Bn-DTPA Isothiocyanate Acyclic Radiometal Chelator", "O=C(O)CN(CC(=O)O)CC(Cc1ccc(N=C=S)cc1)N(CC(=O)O)CCN(CC(=O)O)CC(=O)O", "muted_ochre", ["radioligand", "chelator", "dtpa"]),
        ("rad_edta_monoamide_bn", "Benzyl-EDTA-Monoamide Bifunctional Acyclic Chelator", "O=C(O)CN(CC(=O)O)CCN(CC(=O)O)CC(=O)NCc1ccccc1", "muted_ochre", ["radioligand", "chelator", "edta"]),
        ("rad_pcta_nhs", "PCTA-NHS Ester Pyridine-Macrocyclic Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)Cc2cccc(n2)CN(CC(=O)ON2C(=O)CCC2=O)CC1", "dusty_plum", ["radioligand", "chelator", "pcta"]),
        ("rad_dotaga_maleimide", "DOTAGA-Maleimide Thiol-Conjugatable Lu-177/Ac-225 Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(C(CCC(=O)NCCN2C(=O)C=CC2=O)C(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dotaga", "maleimide"]),
        ("rad_dotaga_azide", "DOTAGA-PEG2-Azide Click-Ready Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(C(CCC(=O)NCCOCCN=[N+]=[N-])C(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dotaga", "azide"]),
        ("rad_nota_bcn", "NOTA-BCN SPAAC-Ready Ga-68/Cu-64 Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)NCCNC(=O)OCC2[C@H]3CCC#CCC[C@@H]23)CC1", "sage_teal", ["radioligand", "chelator", "nota", "bcn"]),
        ("rad_nota_dbco", "NOTA-DBCO SPAAC-Ready Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)NCCC(=O)N2Cc3ccccc3C#Cc3ccccc32)CC1", "sage_teal", ["radioligand", "chelator", "nota", "dbco"]),
        ("rad_cb_do2a_crossbridged", "CB-DO2A (Cross-Bridged Cyclen Diacetic Acid Cu-64 Chelator)", "O=C(O)CN1CCN2CCN(CC(=O)O)CCN(CC1)CC2", "dusty_plum", ["radioligand", "chelator", "cb_do2a", "cu64"]),
        ("rad_psc_pb212_chelator", "PSC (Lead-Specific Cyclen-Triamide-Monoacid Pb-212 Chelator)", "NC(=O)CN1CCN(CC(=O)N)CCN(CC(=O)N)CCN(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "pb212", "alpha_therapy"]),
        ("rad_neta_hybrid_chelator", "NETA (Macrocyclic-Acyclic Hybrid Bi-213/Lu-177 Chelator)", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(CN(CC(=O)O)CC(=O)O)C(=O)O)CC1", "sage_teal", ["radioligand", "chelator", "neta", "bi213"]),
        ("rad_nodaga_nhs", "NODAGA-NHS Ester Bifunctional Ga-68 Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(C(CCC(=O)ON2C(=O)CCC2=O)C(=O)O)CC1", "sage_teal", ["radioligand", "chelator", "nodaga", "nhs_ester"]),
        ("rad_f18_fluoroethoxy_tz_acid", "4-(6-(4-(2-Fluoroethoxy)phenyl)-1,2,4,5-tetrazin-3-yl)benzoic Acid Pretargeted PET Probe", "O=C(O)c1ccc(-c2nnc(-c3ccc(OCCF)cc3)nn2)cc1", "terracotta", ["radioligand", "f18_pet", "tetrazine", "pretargeting"]),
        ("rad_psma_dota_linker_core", "Albumin-Binding 4-Iodophenylbutyryl-Lys-PSMA Radioligand Motif", "O=C(O)[C@@H](CCCCNC(=O)CCCc1ccc(I)cc1)NC(=O)N[C@@H](CCC(=O)O)C(=O)O", "sage_teal", ["radioligand", "psma", "albumin_binder", "urea_glu_lys"]),
        ("rad_dota_peg4_azide", "DOTA-PEG4-Azide Hydrophilic Click Radiometal Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)NCCOCCOCCOCCN=[N+]=[N-])CC1", "slate_blue", ["radioligand", "chelator", "dota", "azide", "peg"]),
        ("rad_dota_peg4_amine", "DOTA-PEG4-Amine Hydrophilic Bifunctional Radiometal Chelator", "NCCOCCOCCOCCNC(=O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(CC(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dota", "amine", "peg"]),
        ("rad_nota_peg4_azide", "NOTA-PEG4-Azide Hydrophilic Click Ga-68/Cu-64 Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)NCCOCCOCCOCCN=[N+]=[N-])CC1", "sage_teal", ["radioligand", "chelator", "nota", "azide", "peg"]),
        ("rad_dotaga_peg4_azide", "DOTAGA-PEG4-Azide Hydrophilic Lu-177/Ac-225 Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(CC(=O)O)CCN(C(CCC(=O)NCCOCCOCCOCCN=[N+]=[N-])C(=O)O)CC1", "slate_blue", ["radioligand", "chelator", "dotaga", "azide", "peg"]),
        ("rad_nodaga_peg4_azide", "NODAGA-PEG4-Azide Hydrophilic Ga-68/Cu-64 Chelator", "O=C(O)CN1CCN(CC(=O)O)CCN(C(CCC(=O)NCCOCCOCCOCCN=[N+]=[N-])C(=O)O)CC1", "sage_teal", ["radioligand", "chelator", "nodaga", "azide", "peg"]),
    ]
    for sl, ti, sm, pal, tgs in chelators:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="clinical-medical", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:38161", "radiopharmaceutical_chelator"],
        )


# =============================================================================
# PILLAR 7: 3D Saturated Bioisosteres & Fluorinated Building Blocks (target = 100)
# =============================================================================

def build_pillar_7_bioisosteres(reg: V3ChemRegistry, target: int = 100) -> None:
    pillar = "p7_bioisosteres"
    col = "3D Saturated Bioisosteres & Fluorinated Building Blocks"

    def need() -> bool:
        return reg.count_pillar(pillar) < target

    # 7A. Bridged Bicyclic Bioisosteres: BCP, BCH, BCO, BCHep, Cubane (~36)
    bicyclic_scaffolds: List[Tuple[str, str, str, str]] = [
        ("bcp", "Bicyclo[1.1.1]pentane (BCP)", "{A}C12CC(C1)(C2){B}", "slate_blue"),
        ("oxa_bcp", "2-Oxabicyclo[2.1.1]hexane (Oxa-BCH)", "{A}C12COC(C1)(C2){B}", "sage_teal"),
        ("bch_14", "Bicyclo[2.1.1]hexane (BCH)", "{A}C12CCC(C1)(C2){B}", "slate_blue"),
        ("bco_14", "Bicyclo[2.2.2]octane (BCO)", "{A}C12CCC(CC1)(CC2){B}", "slate_blue"),
        ("bchep_15", "Bicyclo[3.1.1]heptane (BCHep)", "{A}C12CCCC(C1)(C2){B}", "slate_blue"),
        ("cubane_14", "Cubane-1,4-diyl", "{A}C12C3C4C1C5C2C3C45{B}", "dusty_plum"),
    ]
    bioiso_pairs: List[Tuple[str, str, str, str]] = [
        ("diacid", "Dicarboxylic Acid", "O=C(O)", "C(=O)O"),
        ("amino_acid", "Amino-Carboxylic Acid", "N", "C(=O)O"),
        ("cyano_acid", "Cyano-Carboxylic Acid", "N#", "C(=O)O"),
        ("bpin_ester", "Pinacol Boronate Methyl Ester", "CC3(C)OB(OC3(C)C)", "C(=O)OC"),
        ("fluoro_acid", "Fluoro-Carboxylic Acid", "F", "C(=O)O"),
        ("phenyl_acid", "Phenyl-Carboxylic Acid", "c3ccccc3", "C(=O)O"),
        ("sulfonamide", "Sulfonamide-Carboxylic Acid", "NS(=O)(=O)", "C(=O)O"),
        ("triazole_acid", "Triazolyl-Carboxylic Acid", "c3cnnn3", "C(=O)O"),
    ]
    for s_slug, s_lbl, s_tmpl, pal in bicyclic_scaffolds:
        for p_slug, p_lbl, a_smi, b_smi in bioiso_pairs[:6]:
            if not need():
                return
            if p_slug == "cyano_acid":
                smi = s_tmpl.format(A="N#C", B=b_smi)
            elif p_slug == "bpin_ester":
                smi = s_tmpl.format(A="", B="C(=O)OC")
                # Put Bpin cleanly as suffix
                base = s_tmpl.format(A="COC(=O)", B="B6OC(C)(C)C(C)(C)O6")
                smi = base
            elif p_slug == "phenyl_acid":
                smi = s_tmpl.format(A="O=C(O)", B="c6ccccc6")
            else:
                smi = s_tmpl.format(A=a_smi, B=b_smi)
            reg.add(
                pillar,
                f"bio3d_{s_slug}_{p_slug}",
                f"{s_lbl} {p_lbl} 3D Phenyl Bioisostere",
                smi,
                category="proteins-molecules", collection=col, palette=pal,
                tags=["bioisostere", "3d_scaffold", "fsp3", s_slug],
                ontology=["CHEBI:33659", "bioisostere"],
            )

    # 7B. Oxetanes, Azetidines, Thietane-S,S-dioxides & Spiro[3.3] / Spiro[3.5] Scaffolds (~32)
    strained_spiro: List[Tuple[str, str, str, str, List[str]]] = [
        ("bio3d_oxetane_3_amino_acid", "3-Aminooxetane-3-carboxylic Acid (Gem-Dimethyl/Carbonyl Bioisostere)", "NC1(C(=O)O)COC1", "sage_teal", ["bioisostere", "oxetane", "3d_scaffold"]),
        ("bio3d_oxetane_3_phenyl_amine", "3-Phenyloxetan-3-amine Carbonyl Bioisostere", "NC1(c2ccccc2)COC1", "sage_teal", ["bioisostere", "oxetane", "3d_scaffold"]),
        ("bio3d_oxetane_3_cyano_aryl", "3-(4-Fluorophenyl)oxetane-3-carbonitrile", "N#CC1(c2ccc(F)cc2)COC1", "sage_teal", ["bioisostere", "oxetane", "fluorinated"]),
        ("bio3d_oxetane_3_sulfonyl_me", "3-(Methylsulfonyl)oxetane Polar Bioisostere", "CS(=O)(=O)C1COC1", "sage_teal", ["bioisostere", "oxetane", "sulfone"]),
        ("bio3d_oxetane_3_piperazine", "1-(Oxetan-3-yl)piperazine Basicity-Modulated Scaffold", "C1CN(C2COC2)CCN1", "sage_teal", ["bioisostere", "oxetane", "piperazine"]),
        ("bio3d_oxetane_3_pyridinyl", "4-(Oxetan-3-yl)pyridine 3D Heteroaryl Building Block", "c1cc(C2COC2)ccn1", "sage_teal", ["bioisostere", "oxetane", "pyridine"]),
        ("bio3d_oxetane_3_boronate", "2-(Oxetan-3-yl)-4,4,5,5-tetramethyl-1,3,2-dioxaborolane", "CC1(C)OB(C2COC2)OC1(C)C", "sage_teal", ["bioisostere", "oxetane", "boronate"]),
        ("bio3d_azetidine_3_fluoro_acid", "3-Fluoroazetidine-3-carboxylic Acid", "O=C(O)C1(F)CNC1", "slate_blue", ["bioisostere", "azetidine", "fluorinated"]),
        ("bio3d_azetidine_3_3_difluoro", "3,3-Difluoroazetidine-1-carboxamide", "NC(=O)N1CC(F)(F)C1", "slate_blue", ["bioisostere", "azetidine", "fluorinated"]),
        ("bio3d_azetidine_3_cf3_amine", "3-(Trifluoromethyl)azetidin-3-amine", "NC1(C(F)(F)F)CNC1", "slate_blue", ["bioisostere", "azetidine", "cf3"]),
        ("bio3d_azetidine_3_cyano", "Azetidine-3-carbonitrile Medchem Building Block", "N#CC1CNC1", "slate_blue", ["bioisostere", "azetidine"]),
        ("bio3d_azetidine_3_oxetanyl", "3-(Oxetan-3-yl)azetidine Bis-Four-Membered Bioisostere", "C1NC(C2COC2)C1", "slate_blue", ["bioisostere", "azetidine", "oxetane"]),
        ("bio3d_thietane_dioxide_3_amine", "3-Aminothietane 1,1-Dioxide Sulfone Bioisostere", "NC1CS(=O)(=O)C1", "muted_ochre", ["bioisostere", "thietane_dioxide", "sulfone"]),
        ("bio3d_thietane_dioxide_3_acid", "Thietane-3-carboxylic Acid 1,1-Dioxide", "O=C(O)C1CS(=O)(=O)C1", "muted_ochre", ["bioisostere", "thietane_dioxide", "sulfone"]),
        ("bio3d_spiro33_heptane_2_6_diacid", "Spiro[3.3]heptane-2,6-dicarboxylic Acid Linear 3D Spacer", "O=C(O)C1CC2(C1)CC(C(=O)O)C2", "dusty_plum", ["bioisostere", "spiro33", "spirocycle"]),
        ("bio3d_spiro33_2_aza_6_acid", "2-Azaspiro[3.3]heptane-6-carboxylic Acid", "O=C(O)C1CC2(C1)CNC2", "dusty_plum", ["bioisostere", "spiro33", "azaspiro"]),
        ("bio3d_spiro33_2_aza_6_amine", "2-Azaspiro[3.3]heptan-6-amine Diamine Linker", "NC1CC2(C1)CNC2", "dusty_plum", ["bioisostere", "spiro33", "azaspiro"]),
        ("bio3d_spiro33_2_oxa_6_aza", "2-Oxa-6-azaspiro[3.3]heptane (Morpholine 3D Bioisostere)", "C1NC2(C1)COC2", "dusty_plum", ["bioisostere", "spiro33", "morpholine_bioisostere"]),
        ("bio3d_spiro33_2_6_diaza", "2,6-Diazaspiro[3.3]heptane (Piperazine 3D Bioisostere)", "C1NC2(C1)CNC2", "dusty_plum", ["bioisostere", "spiro33", "piperazine_bioisostere"]),
        ("bio3d_spiro33_2_thia_6_aza_dioxide", "2-Thia-6-azaspiro[3.3]heptane 2,2-Dioxide (Thiomorpholine Bioisostere)", "O=S1(=O)CC2(C1)CNC2", "dusty_plum", ["bioisostere", "spiro33", "sulfone"]),
        ("bio3d_spiro33_1_oxa_6_aza", "1-Oxa-6-azaspiro[3.3]heptane Polar Spirocycle", "C1COC12CNC2", "dusty_plum", ["bioisostere", "spiro33", "oxaspiro"]),
        ("bio3d_spiro33_2_oxa_6_acid", "2-Oxaspiro[3.3]heptane-6-carboxylic Acid", "O=C(O)C1CC2(C1)COC2", "dusty_plum", ["bioisostere", "spiro33", "oxaspiro"]),
        ("bio3d_spiro35_2_aza_nonane", "2-Azaspiro[3.5]nonane-7-carboxylic Acid", "O=C(O)C1CCC2(CC1)CNC2", "dusty_plum", ["bioisostere", "spiro35", "azaspiro"]),
        ("bio3d_spiro35_2_oxa_7_aza", "2-Oxa-7-azaspiro[3.5]nonane Morpholine-Piperidine Hybrid", "C1COCC12CCNCC2", "dusty_plum", ["bioisostere", "spiro35", "oxaspiro"]),
        ("bio3d_spiro35_2_7_diaza", "2,7-Diazaspiro[3.5]nonane Rigid Degrader Core", "C1NCC12CCNCC2", "dusty_plum", ["bioisostere", "spiro35", "diazaspiro"]),
        ("bio3d_spiro34_2_oxa_6_aza", "2-Oxa-6-azaspiro[3.4]octane Polar Spirocycle", "C1CC2(CN1)COC2", "dusty_plum", ["bioisostere", "spiro34", "oxaspiro"]),
        ("bio3d_spiro34_2_6_diaza", "2,6-Diazaspiro[3.4]octane Diamine Spirocycle", "C1CC2(CN1)CNC2", "dusty_plum", ["bioisostere", "spiro34", "diazaspiro"]),
        ("bio3d_2_oxa_5_azabcp", "2-Oxa-5-azabicyclo[2.2.1]heptane Bridged Morpholine Bioisostere", "C1C2CNC1CO2", "sage_teal", ["bioisostere", "bridged_morpholine", "3d_scaffold"]),
        ("bio3d_3_8_diazabco", "3,8-Diazabicyclo[3.2.1]octane Bridged Piperazine Bioisostere", "C1CC2CNCC1N2", "sage_teal", ["bioisostere", "bridged_piperazine", "3d_scaffold"]),
        ("bio3d_2_5_diazabch", "2,5-Diazabicyclo[2.2.1]heptane Bridged Piperazine Core", "C1C2CNC1CN2", "sage_teal", ["bioisostere", "bridged_piperazine", "3d_scaffold"]),
        ("bio3d_difluorospiro33", "6,6-Difluoro-2-azaspiro[3.3]heptane Fluorinated Spirocycle", "FC1(F)CC2(C1)CNC2", "terracotta", ["bioisostere", "spiro33", "fluorinated"]),
        ("bio3d_spiro33_2_oxa_6_f", "6-Fluoro-2-oxaspiro[3.3]heptane", "FC1CC2(C1)COC2", "terracotta", ["bioisostere", "spiro33", "fluorinated"]),
    ]
    for sl, ti, sm, pal, tgs in strained_spiro:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="proteins-molecules", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:33659", "bioisostere"],
        )

    # 7C. CF3, CHF2, OCF3, SCF3 & SF5-Substituted Heterocycles (~40)
    fluor_groups: List[Tuple[str, str, str]] = [
        ("sf5", "Pentafluorosulfanyl (SF5)", "S(F)(F)(F)(F)F"),
        ("ocf3", "Trifluoromethoxy (OCF3)", "OC(F)(F)F"),
        ("ochf2", "Difluoromethoxy (OCHF2)", "OC(F)F"),
        ("scf3", "Trifluoromethylthio (SCF3)", "SC(F)(F)F"),
        ("cf3", "Trifluoromethyl (CF3)", "C(F)(F)F"),
        ("chf2", "Difluoromethyl (CHF2)", "C(F)F"),
        ("cf3_cyc", "1-(Trifluoromethyl)cyclopropyl", "C3(C(F)(F)F)CC3"),
    ]
    heterocycles: List[Tuple[str, str, str]] = [
        ("pyridine_acid", "Nicotinic Acid", "O=C(O)c1cnc({F})cc1"),
        ("pyrimidine_amine", "2-Aminopyrimidine", "Nc1nc({F})ccn1"),
        ("pyrazole_acid", "Pyrazole-4-carboxylic Acid", "O=C(O)c1cn[nH]c1{F}"),
        ("indazole_amine", "5-Aminoindazole", "Nc1ccc2[nH]nc({F})c2c1"),
        ("thiazole_acid", "Thiazole-4-carboxylic Acid", "O=C(O)c1csc({F})n1"),
        ("benzimidazole", "Benzimidazole-5-carboxylic Acid", "O=C(O)c1ccc2nc({F})[nH]c2c1"),
        ("phenyl_boronic", "Phenylboronic Acid", "OB(O)c1ccc({F})cc1"),
        ("aniline_4", "Aniline Building Block", "Nc1ccc({F})cc1"),
    ]
    for fg_slug, fg_lbl, fg_smi in fluor_groups:
        for hc_slug, hc_lbl, hc_tmpl in heterocycles:
            if not need():
                return
            smi = hc_tmpl.format(F=fg_smi)
            reg.add(
                pillar,
                f"fl_{fg_slug}_{hc_slug}",
                f"{fg_lbl}-{hc_lbl} Fluorinated Building Block",
                smi,
                category="proteins-molecules", collection=col, palette="sage_teal",
                tags=["fluorinated_building_block", fg_slug, hc_slug, "medchem"],
                ontology=["CHEBI:24060", "organofluorine"],
            )


# =============================================================================
# PILLAR 8: Ionizable LNP Lipids & Nucleic Acid Delivery Helpers (target = 100)
# Deliberately distinct from V2 shard 20 (which used symmetrical C4-C7 bis-esters,
# simple CCSSC(=O)O disulfides, and simple glycerol bis-carbonates).
# =============================================================================

def build_pillar_8_lnp(reg: V3ChemRegistry, target: int = 100) -> None:
    pillar = "p8_lnp"
    col = "Ionizable LNP Lipids & Nucleic Acid Delivery Helpers"

    def need() -> bool:
        return reg.count_pillar(pillar) < target

    # 8A. Landmark Next-Gen LNP Ionizable, Ketal, Lipidoid, SORT & PEG-Lipid Motifs (~28)
    landmarks: List[Tuple[str, str, str, str, List[str]]] = [
        (
            "lnp_dlin_mc3_dma_like",
            "Dilinoleyl-Butyrate Dimethylamino Ionizable Lipid (MC3-Class)",
            "CN(C)CCCC(=O)OC(CCCCCCC/C=C\\C/C=C\\CCCCC)CCCCCCC/C=C\\C/C=C\\CCCCC",
            "sage_teal",
            ["lnp", "ionizable_lipid", "mrna_delivery", "mc3_class"],
        ),
        (
            "lnp_dlin_kc2_dma_ketal",
            "Dilinoleyl-Ketal Dimethylamino Ionizable Lipid (KC2-Class)",
            "CN(C)CCC1OCC(C(CCCCCCC/C=C\\C/C=C\\CCCCC)CCCCCCC/C=C\\C/C=C\\CCCCC)O1",
            "sage_teal",
            ["lnp", "ionizable_lipid", "ketal_lipid", "mrna_delivery"],
        ),
        (
            "lnp_sm102_asymmetric_branched",
            "Asymmetric 2-Hydroxyethylamino Octanoate/Heptadecan-9-yl Ionizable Lipid",
            "OCCN(CCCCCCCC(=O)OC(CCCCCCCC)CCCCCCCC)CCCCCC(=O)OCCCCCCCCCCC",
            "sage_teal",
            ["lnp", "ionizable_lipid", "biodegradable_ester", "mrna_delivery"],
        ),
        (
            "lnp_alc0315_asymmetric_branched",
            "4-Hydroxybutylamino Bis(2-hexyldecyl Hexanoate) Ionizable Lipid",
            "OCCCCN(CCCCCC(=O)OCC(CCCCCC)CCCCCCCC)CCCCCC(=O)OCC(CCCCCC)CCCCCCCC",
            "sage_teal",
            ["lnp", "ionizable_lipid", "biodegradable_ester", "mrna_delivery"],
        ),
        (
            "lnp_lp01_biodegradable_ester",
            "Bis(cis-Octenyl-Ester) Dimethylaminopropyl Biodegradable Ionizable Lipid",
            "CN(C)CCCOC(=O)CCCCCCCC(CCCCCCCC(=O)OC(CCCCC)CCCCC)OC(=O)CCC",
            "sage_teal",
            ["lnp", "ionizable_lipid", "biodegradable_ester", "mrna_delivery"],
        ),
        (
            "lnp_ckk_e12_diketopiperazine",
            "Diketopiperazine-Core Beta-Hydroxyamino Branched Lipidoid (cKK-Class)",
            "CCCCCCCCCC(O)CNCCCC[C@H]1NC(=O)[C@@H](CCCCNCC(O)CCCCCCCCCC)NC1=O",
            "dusty_plum",
            ["lnp", "lipidoid", "diketopiperazine", "mrna_delivery"],
        ),
        (
            "lnp_c12_200_piperazine_lipidoid",
            "Piperazine-Triamine Beta-Hydroxy-Dodecyl Lipidoid Core",
            "CCCCCCCCCC(O)CN1CCN(CCN(CC(O)CCCCCCCCCC)CC(O)CCCCCCCCCC)CC1",
            "dusty_plum",
            ["lnp", "lipidoid", "piperazine", "mrna_delivery"],
        ),
        (
            "lnp_of02_diketopiperazine_alkenyl",
            "Alkenyl-Diketopiperazine Beta-Hydroxyamino Lipidoid",
            "CCCCC/C=C\\CCCC(O)CNCCCC[C@H]1NC(=O)[C@@H](CCCCNCC(O)CCC/C=C\\CCCCC)NC1=O",
            "dusty_plum",
            ["lnp", "lipidoid", "diketopiperazine", "mrna_delivery"],
        ),
        (
            "lnp_ss_palm_disulfide_vitamin_e",
            "Piperidine-Disulfide Biodegradable Bis-Myristoyl Ionizable Lipid (ssPalm-Class)",
            "CCCCCCCCCCCCCC(=O)OCC1CCN(CCSSCCN2CCC(COC(=O)CCCCCCCCCCCCC)CC2)CC1",
            "muted_ochre",
            ["lnp", "ionizable_lipid", "disulfide", "sspalm_class"],
        ),
        (
            "lnp_ss_cystamine_branched_ester",
            "Cystamine-Bridged Bis(2-Hexyldecyl) Redox-Responsive Ionizable Lipid",
            "CCCCCCCC(CCCCCC)COC(=O)CCN(C)CCSSCCN(C)CCC(=O)OCC(CCCCCC)CCCCCCCC",
            "muted_ochre",
            ["lnp", "ionizable_lipid", "disulfide", "redox_responsive"],
        ),
        (
            "lnp_thioketal_ros_responsive",
            "Dimethyl-Thioketal ROS-Responsive Ionizable Lipid",
            "CN(C)CCC(=O)OCCSC(C)(C)SCCOC(=O)CCCCCCCCCCC",
            "muted_ochre",
            ["lnp", "ionizable_lipid", "thioketal", "ros_responsive"],
        ),
        (
            "lnp_orthoester_ph_responsive",
            "Cyclic Orthoester Acid-Labile Ionizable Lipid",
            "CN(C)CCCOC1(OCCCCCCCCCC)OCC(COCCCCCCCCCC)O1",
            "terracotta",
            ["lnp", "ionizable_lipid", "orthoester", "ph_responsive"],
        ),
        (
            "lnp_acetal_acid_labile",
            "Bis-Decyloxy-Acetal Endosomal-Cleavable Ionizable Lipid",
            "CN(C)CCCOC(OCCCCCCCCCC)OCCCCCCCCCC",
            "terracotta",
            ["lnp", "ionizable_lipid", "acetal", "ph_responsive"],
        ),
        (
            "lnp_dmg_peg3_stealth",
            "Dimyristoylglycerol-Oligo(ethylene glycol) (DMG-PEG3 Model) Stealth Lipid",
            "CCCCCCCCCCCCCC(=O)OCC(COC(=O)CCCCCCCCCCCCC)OCCOCCOCCOC",
            "slate_blue",
            ["lnp", "peg_lipid", "stealth_lipid", "mrna_delivery"],
        ),
        (
            "lnp_dmg_peg4_stealth",
            "Dimyristoylglycerol-Tetra(ethylene glycol) (DMG-PEG4 Model) Stealth Lipid",
            "CCCCCCCCCCCCCC(=O)OCC(COC(=O)CCCCCCCCCCCCC)OCCOCCOCCOCCOC",
            "slate_blue",
            ["lnp", "peg_lipid", "stealth_lipid", "mrna_delivery"],
        ),
        (
            "lnp_ditetradecylacetamide_peg3",
            "N,N-Ditetradecylacetamide-Oligo-EG (ALC-0159-Class) PEG-Lipid Model",
            "CCCCCCCCCCCCCCN(CCCCCCCCCCCCCC)C(=O)COCCOCCOCCOC",
            "slate_blue",
            ["lnp", "peg_lipid", "stealth_lipid", "mrna_delivery"],
        ),
        (
            "lnp_dlpe_peg3_head_motif",
            "Dilauroyl-Phosphoethanolamine-Oligo-EG Carbamate (DLPE-PEG3 Model)",
            "CCCCCCCCCCCC(=O)OCC(COP(=O)(O)OCCNC(=O)OCCOCCOCCOC)OC(=O)CCCCCCCCCCC",
            "slate_blue",
            ["lnp", "peg_lipid", "dlpe_peg", "stealth_lipid"],
        ),
        (
            "lnp_dotap_sort_lung",
            "1,2-Dioleoyl-3-trimethylammonium-propane (DOTAP) Lung-SORT Cationic Lipid",
            "CCCCCCCC/C=C\\CCCCCCCC(=O)OCC(C[N+](C)(C)C)OC(=O)CCCCCCC/C=C\\CCCCCCCC",
            "terracotta",
            ["lnp", "sort_lipid", "cationic_lipid", "lung_tropism"],
        ),
        (
            "lnp_dodap_ionizable_helper",
            "1,2-Dioleoyl-3-dimethylammonium-propane (DODAP) Ionizable Helper Lipid",
            "CCCCCCCC/C=C\\CCCCCCCC(=O)OCC(CN(C)C)OC(=O)CCCCCCC/C=C\\CCCCCCCC",
            "terracotta",
            ["lnp", "sort_lipid", "ionizable_lipid", "helper_lipid"],
        ),
        (
            "lnp_14pa_anionic_sort_spleen",
            "1,2-Dimyristoyl-sn-glycero-3-phosphate (14PA) Spleen-SORT Anionic Lipid",
            "CCCCCCCCCCCCCC(=O)OCC(COP(=O)(O)O)OC(=O)CCCCCCCCCCCCC",
            "terracotta",
            ["lnp", "sort_lipid", "anionic_lipid", "spleen_tropism"],
        ),
        (
            "lnp_dc_chol_cationic_sterol",
            "3-beta-(N-(Dimethylaminoethyl)carbamoyl)cholesterol (DC-Chol) Sterol Helper",
            "CC(C)CCC[C@@H](C)[C@H]1CC[C@@H]2[C@@H]3CC=C4C[C@@H](OC(=O)NCCN(C)C)CC[C@]4(C)[C@H]3CC[C@]12C",
            "muted_ochre",
            ["lnp", "sterol_helper", "cationic_sterol", "mrna_delivery"],
        ),
        (
            "lnp_chems_ph_sterol",
            "Cholesteryl Hemisuccinate (CHEMS) pH-Sensitive Sterol Helper",
            "CC(C)CCC[C@@H](C)[C@H]1CC[C@@H]2[C@@H]3CC=C4C[C@@H](OC(=O)CCC(=O)O)CC[C@]4(C)[C@H]3CC[C@]12C",
            "muted_ochre",
            ["lnp", "sterol_helper", "ph_sensitive", "mrna_delivery"],
        ),
        (
            "lnp_beta_sitosterol_helper",
            "beta-Sitosterol Polyhedral-LNP Membrane-Rigidifying Sterol Helper",
            "CC[C@H](CC[C@@H](C)[C@H]1CC[C@@H]2[C@@H]3CC=C4C[C@@H](O)CC[C@]4(C)[C@H]3CC[C@]12C)C(C)C",
            "muted_ochre",
            ["lnp", "sterol_helper", "sitosterol", "mrna_delivery"],
        ),
        (
            "lnp_dope_fusogenic_helper",
            "1,2-Dioleoyl-sn-glycero-3-phosphoethanolamine (DOPE) Fusogenic Helper",
            "CCCCCCCC/C=C\\CCCCCCCC(=O)OCC(COP(=O)(O)OCCN)OC(=O)CCCCCCC/C=C\\CCCCCCCC",
            "slate_blue",
            ["lnp", "helper_lipid", "fusogenic", "dope"],
        ),
    ]
    for sl, ti, sm, pal, tgs in landmarks:
        if not need():
            return
        reg.add(
            pillar, sl, ti, sm,
            category="receptors-membranes", collection=col, palette=pal,
            tags=tgs, ontology=["CHEBI:18059", "ionizable_lipid"],
        )

    # 8B. Acid-Labile Ketal Ionizable Lipids (2,2-Dialkoxy-1,3-dioxolane & acyclic ketals, ~24)
    ketal_heads = [
        ("dma_c2", "2-(Dimethylamino)ethyl", "CN(C)CC"),
        ("dma_c3", "3-(Dimethylamino)propyl", "CN(C)CCC"),
        ("dea_c2", "2-(Diethylamino)ethyl", "CCN(CC)CC"),
        ("mepip_4", "1-Methylpiperidin-4-yl", "CN1CCC(C1)"),
        ("pyrr_c3", "3-(Pyrrolidin-1-yl)propyl", "C1CCN(CCC)C1"),
        ("im_c3", "3-(Imidazol-1-yl)propyl", "c1cn(cn1)CCC"),
    ]
    ketal_tails = [
        ("c8_br", "2-Ethylhexyl", "CC(CC)CCCC"),
        ("c10", "Decyl", "CCCCCCCCCC"),
        ("c12", "Dodecyl", "CCCCCCCCCCCC"),
        ("c14_br", "2-Butyloctyl", "CC(CCCC)CCCCCC"),
    ]
    ket_added = 0
    for hn, h_lbl, h_smi in ketal_heads:
        for tn, t_lbl, t_smi in ketal_tails:
            if not need() or ket_added >= 22:
                break
            if hn == "mepip_4":
                smi = f"CN1CCC(OC2(O{t_smi})CC(O{t_smi})CC2)CC1"
            elif hn == "pyrr_c3":
                smi = f"C1CCN(CCCOC2(O{t_smi})CC(O{t_smi})CC2)C1"
            else:
                smi = f"{h_smi}OC2(O{t_smi})CCC(O{t_smi})CC2"
            if reg.add(
                pillar,
                f"lnp_ketal_{hn}_{tn}",
                f"Acid-Labile {h_lbl} Bis({t_lbl}) Cyclohexyl-Ketal Ionizable Lipid",
                smi,
                category="receptors-membranes", collection=col, palette="terracotta",
                tags=["lnp", "ionizable_lipid", "ketal_lipid", "ph_responsive", tn],
                ontology=["CHEBI:18059", "ionizable_lipid"],
            ):
                ket_added += 1

    # 8C. Asymmetric Branched-Ester Ethanolamine & Piperazine Ionizable Lipids (~28)
    asym_heads = [
        ("etoh", "2-Hydroxyethylamino", "OCC"),
        ("proh", "3-Hydroxypropylamino", "OCCC"),
        ("buoh", "4-Hydroxybutylamino", "OCCCC"),
        ("mepipz", "2-(4-Methylpiperazin-1-yl)ethyl", "CN1CCN(CC1)CC"),
        ("azet_c2", "2-(Azetidin-1-yl)ethyl", "C1CN(C1)CC"),
        ("guan_c3", "3-Guanidinopropyl", "NC(=N)NCCC"),
        ("morph_c3", "3-Morpholinopropyl", "C1COCCN1CCC"),
    ]
    asym_tail_pairs = [
        ("c9_br_c11", "Heptadecan-9-yl / Undecyl", "CCCCCC(=O)OC(CCCCCCCC)CCCCCCCC", "CCCCCCC(=O)OCCCCCCCCCCC"),
        ("c7_br_c10", "Pentadecan-8-yl / Decyl", "CCCCC(=O)OC(CCCCCCC)CCCCCCC", "CCCCCC(=O)OCCCCCCCCCC"),
        ("c6_2buoct_c12", "2-Butyloctyl / Dodecyl", "CCCCC(=O)OCC(CCCC)CCCCCC", "CCCCCCC(=O)OCCCCCCCCCCCC"),
        ("c5_2hexd_c9", "2-Hexyldecyl / Nonyl", "CCCC(=O)OCC(CCCCCC)CCCCCCCC", "CCCCCC(=O)OCCCCCCCCC"),
    ]
    asym_added = 0
    for hn, h_lbl, h_smi in asym_heads:
        for pn, p_lbl, t1, t2 in asym_tail_pairs:
            if not need() or asym_added >= 28:
                break
            smi = f"{h_smi}N({t1}){t2}"
            if reg.add(
                pillar,
                f"lnp_asym_{hn}_{pn}",
                f"Asymmetric {h_lbl} ({p_lbl}) Biodegradable Ionizable Lipid",
                smi,
                category="receptors-membranes", collection=col, palette="sage_teal",
                tags=["lnp", "ionizable_lipid", "asymmetric_ester", "mrna_delivery"],
                ontology=["CHEBI:18059", "ionizable_lipid"],
            ):
                asym_added += 1

    # 8D. Epoxide-Derived Beta-Hydroxyamino Multi-Tail Lipidoids & Disulfide-Piperidine Lipids (fill exact remainder)
    lipidoid_cores = [
        ("pipz_bis", "Piperazine-Bis", "N1CCN(CC(O){T})CC1", "dusty_plum"),
        ("tren_tris", "Tris(2-aminoethyl)amine", "N(CCN(CC(O){T})CC(O){T})CCNCC(O){T}", "dusty_plum"),
        ("ethdiam_tris", "Ethylenediamine-Tris", "N(CC(O){T})(CC(O){T})CCN(C)CC(O){T}", "dusty_plum"),
        ("propdiam_tris", "Propylenediamine-Tris", "N(CC(O){T})(CC(O){T})CCCN(C)CC(O){T}", "dusty_plum"),
        ("aminoprop_pipz", "1-(3-Aminopropyl)piperazine", "N1CCN(CCCN(CC(O){T})CC(O){T})CC1", "dusty_plum"),
        ("cystamine_ss", "Cystamine-Disulfide-Bis", "CN(CC(O){T})CCSSCCN(C)CC(O){T}", "muted_ochre"),
        ("spermidine_core", "Spermidine-Branched", "CN(CC(O){T})CCCN(CC(O){T})CCCCN(C)C", "dusty_plum"),
        ("peg2_diam_lipidoid", "PEG2-Diamine-Branched", "CN(CC(O){T})CCOCCOCCN(C)CC(O){T}", "slate_blue"),
    ]
    epoxide_tails = [
        ("c8_oct", "Octyl", "CCCCCCCC"),
        ("c10_dec", "Decyl", "CCCCCCCCCC"),
        ("c12_dodec", "Dodecyl", "CCCCCCCCCCCC"),
        ("c14_tetrad", "Tetradecyl", "CCCCCCCCCCCCCC"),
        ("ester_c6", "Hexyloxy-Carbonyl-Ethyl", "CCC(=O)OCCCCCC"),
        ("ester_c8", "Octyloxy-Carbonyl-Ethyl", "CCC(=O)OCCCCCCCC"),
        ("ester_br", "2-Ethylhexyloxy-Carbonyl-Ethyl", "CCC(=O)OCC(CC)CCCC"),
        ("alkenyl_c11", "cis-Undecenyl", "CCC/C=C\\CCCCCC"),
    ]
    for cn, c_lbl, c_tmpl, pal in lipidoid_cores:
        for tn, t_lbl, t_smi in epoxide_tails:
            if not need():
                return
            if cn == "pipz_bis":
                smi = f"CC(O)({t_smi})CN1CCN(CC(O){t_smi})CC1"
            else:
                smi = c_tmpl.format(T=t_smi)
            reg.add(
                pillar,
                f"lnp_lipidoid_{cn}_{tn}",
                f"{c_lbl} Beta-Hydroxy-{t_lbl} Nucleic-Acid Delivery Lipidoid",
                smi,
                category="receptors-membranes", collection=col, palette=pal,
                tags=["lnp", "lipidoid", "beta_hydroxyamino", "mrna_delivery", tn],
                ontology=["CHEBI:18059", "ionizable_lipid"],
            )


# =============================================================================
# STRICT QUALITY GATE & ZSTD-11 WRITER
# =============================================================================

def validate_and_write(
    records: List[Dict[str, Any]],
    v2_smiles: Set[str],
    v2_geom: Set[str],
    out_path: Path,
) -> Dict[str, Any]:
    """Enforce 100% pass across all quality gates before writing zstd-11 JSONL."""
    assert len(records) == TARGET_COUNT, f"Expected exact {TARGET_COUNT} records, got {len(records)}"

    seen_ids: Set[str] = set()
    seen_smiles: Set[str] = set()
    seen_full: Set[str] = set()
    seen_geom: Set[str] = set()
    seen_colorless: Set[str] = set()
    lint_errors: List[str] = []
    tm_errors: List[str] = []
    cat_errors: List[str] = []
    v2_collisions: List[str] = []
    meta_errors: List[str] = []
    lines: List[str] = []

    for rec in records:
        iid = rec["id"]
        assert iid.startswith(PREFIX) and kit.VALID_ID_RE.match(iid), f"Bad ID: {iid}"
        assert iid not in seen_ids, f"Duplicate ID: {iid}"
        seen_ids.add(iid)

        if rec["category"] not in VALID_VISUAL_CATEGORIES:
            cat_errors.append(f"{iid}: {rec['category']}")

        if rec.get("license") != "CC0-1.0":
            meta_errors.append(f"{iid}: invalid license {rec.get('license')}")

        tm = check_extra_trademark(iid, rec["title"], rec.get("tags", ()))
        if tm:
            tm_errors.append(f"{iid} ({rec['title']}): {tm}")

        if not rec.get("formula") or not rec.get("smiles") or rec.get("mw") is None or rec["mw"] <= 0:
            meta_errors.append(f"{iid}: missing formula/smiles/mw")

        svg = rec["svg"]
        errs = kit.lint_svg_str(svg)
        if errs:
            lint_errors.append(f"{iid}: {errs}")

        h_full = hashlib.sha256(svg.encode("utf-8")).hexdigest()
        no_comment = kit.COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(no_comment.encode("utf-8")).hexdigest()
        colorless = _HEX_RE.sub("", _COLOR_ATTR_RE.sub("", no_comment)).strip()
        h_colorless = hashlib.sha256(colorless.encode("utf-8")).hexdigest()

        if rec["smiles"] in v2_smiles:
            v2_collisions.append(f"V2_SMILES:{iid}")
        if h_geom in v2_geom:
            v2_collisions.append(f"V2_GEOM:{iid}")

        seen_smiles.add(rec["smiles"])
        seen_full.add(h_full)
        seen_geom.add(h_geom)
        seen_colorless.add(h_colorless)

        clean_rec = {
            "id": iid,
            "title": rec["title"],
            "category": rec["category"],
            "collection": rec["collection"],
            "license": "CC0-1.0",
            "palette": rec["palette"],
            "tags": list(rec["tags"]),
            "ontology": list(rec["ontology"]),
            "svg": svg,
            "formula": rec["formula"],
            "smiles": rec["smiles"],
            "mw": rec["mw"],
        }
        lines.append(json.dumps(clean_rec, ensure_ascii=False, separators=(",", ":")))

    assert not cat_errors, f"Category errors: {cat_errors[:5]}"
    assert not tm_errors, f"Trademark leaks: {tm_errors[:5]}"
    assert not meta_errors, f"Metadata errors: {meta_errors[:5]}"
    assert not lint_errors, f"Lint errors: {lint_errors[:5]}"
    assert not v2_collisions, f"V2 collisions: {v2_collisions[:5]}"
    assert len(seen_ids) == TARGET_COUNT
    assert len(seen_smiles) == TARGET_COUNT, f"Unique SMILES {len(seen_smiles)} != {TARGET_COUNT}"
    assert len(seen_full) == TARGET_COUNT, f"Unique full hashes {len(seen_full)} != {TARGET_COUNT}"
    assert len(seen_geom) == TARGET_COUNT, f"Unique geom hashes {len(seen_geom)} != {TARGET_COUNT}"
    assert len(seen_colorless) == TARGET_COUNT, f"Unique colorless hashes {len(seen_colorless)} != {TARGET_COUNT}"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw_jsonl = ("\n".join(lines) + "\n").encode("utf-8")
    subprocess.run(
        ["zstd", "-11", "-f", "-q", "-o", str(out_path)],
        input=raw_jsonl,
        check=True,
    )

    # Round-trip zstd -dc verification
    decoded = subprocess.run(
        ["zstd", "-d", "-c", str(out_path)],
        check=True,
        capture_output=True,
    ).stdout
    decoded_lines = [ln for ln in decoded.decode("utf-8").splitlines() if ln.strip()]
    assert len(decoded_lines) == TARGET_COUNT, f"zstd round-trip count {len(decoded_lines)} != {TARGET_COUNT}"
    for ln in decoded_lines:
        obj = json.loads(ln)
        assert obj["id"].startswith(PREFIX)
        assert obj.get("license") == "CC0-1.0"
        assert obj.get("formula") and obj.get("smiles") and obj.get("mw")

    return {
        "shard": str(out_path),
        "prefix": PREFIX,
        "icons": len(records),
        "unique_smiles": len(seen_smiles),
        "unique_full_hashes": len(seen_full),
        "unique_geom_hashes": len(seen_geom),
        "unique_colorless_hashes": len(seen_colorless),
        "v2_collisions": 0,
        "lint_failures": 0,
        "trademark_leaks": 0,
        "raw_mb": round(len(raw_jsonl) / (1024 * 1024), 3),
        "zst_kb": round(out_path.stat().st_size / 1024.0, 1),
    }


def main() -> int:
    t0 = time.time()
    v2_smiles, v2_geom, v2_ik = load_v2_chemistry_baseline()
    print(
        f"[v2-baseline] loaded {len(v2_smiles)} unique SMILES, {len(v2_ik)} Fixed-H InChIKeys, and "
        f"{len(v2_geom)} unique geometry hashes from V2 shards 13..20"
    )

    reg = V3ChemRegistry(v2_smiles, v2_geom, v2_ik)
    pillar_plan = [
        ("p1_macrocycles", 140, build_pillar_1_macrocycles),
        ("p2_degraders", 160, build_pillar_2_degraders),
        ("p3_adc", 140, build_pillar_3_adc),
        ("p4_covalent", 140, build_pillar_4_covalent),
        ("p5_click", 120, build_pillar_5_click),
        ("p6_radioligands", 100, build_pillar_6_radioligands),
        ("p7_bioisosteres", 100, build_pillar_7_bioisosteres),
        ("p8_lnp", 100, build_pillar_8_lnp),
    ]

    for p_name, p_target, fn in pillar_plan:
        fn(reg, target=p_target)
        got = reg.count_pillar(p_name)
        print(f"  [{p_name}] {got}/{p_target}")
        if got != p_target:
            print(f"ERROR: Pillar {p_name} reached {got} < {p_target}")
            if reg.invalid_samples:
                print("Invalid samples:", reg.invalid_samples[:15])
            raise AssertionError(f"Pillar {p_name} under-filled: {got} != {p_target}")

    print(
        f"[registry] total={len(reg.records)} "
        f"skipped_v2_smiles={reg.skipped_v2_smiles} "
        f"skipped_v2_geom={reg.skipped_v2_geom} "
        f"skipped_dup_local={reg.skipped_dup_local} "
        f"skipped_invalid={reg.skipped_invalid}"
    )
    if reg.invalid_samples:
        print("[registry] sample skipped invalid:", reg.invalid_samples[:10])

    summary = validate_and_write(reg.records, v2_smiles, v2_geom, OUT_PATH)
    summary["pillar_counts"] = dict(reg.pillar_counts)
    summary["category_counts"] = dict(Counter(r["category"] for r in reg.records))
    summary["skipped_v2_smiles"] = reg.skipped_v2_smiles
    summary["skipped_v2_geom"] = reg.skipped_v2_geom
    summary["elapsed_s"] = round(time.time() - t0, 2)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
