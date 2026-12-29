#!/usr/bin/env python3
"""FigSmith V2 Shard 14 Generator — Lipids, Fatty Acids, Eicosanoids, Phospholipids, Sphingolipids & Sterols.

Generates 5,000 chemically accurate, valence-validated, structurally distinct 2D Editorial
Flat-Scientific molecular icons (prefix: fs_ed_chm_lip_) into:
  corpus/editorial_scientific/expansion_50k/shard_v2_14.jsonl.zst

Pillar allocation (5,000 total):
  1. Fatty Acids & Acyl Derivatives (~1,400)
  2. Glycerophospholipids, Sphingolipids & Glycerolipids (~2,000)
  3. Eicosanoids, Specialized Pro-Resolving Mediators & Oxylipins (~700)
  4. Sterols, Steroid Hormones, Bile Acids & Fat-Soluble Vitamins (~900)
"""
from __future__ import annotations

import hashlib
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

GEN_DIR = Path(__file__).resolve().parent
if str(GEN_DIR) not in sys.path:
    sys.path.insert(0, str(GEN_DIR))

import chem_kit
import svg_kit as kit

PREFIX = "fs_ed_chm_lip_"
TARGET_COUNT = 5000
DOMAIN_TITLE = "Lipids, Fatty Acids, Phospholipids & Sterols"

VALID_PALETTES = (
    "slate_blue",
    "sage_teal",
    "terracotta",
    "muted_ochre",
    "dusty_plum",
    "lab_graphite",
)

# Common fatty acid root names by carbon length
FA_NAMES: Dict[int, str] = {
    4: "Butyric",
    5: "Valeric",
    6: "Caproic",
    7: "Enanthic",
    8: "Caprylic",
    9: "Pelargonic",
    10: "Capric",
    11: "Undecanoic",
    12: "Lauric",
    13: "Tridecanoic",
    14: "Myristic",
    15: "Pentadecanoic",
    16: "Palmitic",
    17: "Margaric",
    18: "Stearic",
    19: "Nonadecanoic",
    20: "Arachidic",
    21: "Heneicosanoic",
    22: "Behenic",
    23: "Tricosanoic",
    24: "Lignoceric",
    25: "Pentacosanoic",
    26: "Cerotic",
}

ACYL_STEMS: Dict[int, str] = {
    4: "butyryl",
    5: "valeryl",
    6: "hexanoyl",
    7: "heptanoyl",
    8: "octanoyl",
    9: "nonanoyl",
    10: "decanoyl",
    11: "undecanoyl",
    12: "lauroyl",
    13: "tridecanoyl",
    14: "myristoyl",
    15: "pentadecanoyl",
    16: "palmitoyl",
    17: "heptadecanoyl",
    18: "stearoyl",
    19: "nonadecanoyl",
    20: "arachidoyl",
    21: "heneicosanoyl",
    22: "behenoyl",
    23: "tricosanoyl",
    24: "lignoceroyl",
    25: "pentacosanoyl",
    26: "cerotoyl",
}

ALKYL_STEMS: Dict[int, str] = {
    4: "butyl",
    5: "pentyl",
    6: "hexyl",
    7: "heptyl",
    8: "octyl",
    9: "nonyl",
    10: "decyl",
    11: "undecyl",
    12: "dodecyl",
    13: "tridecyl",
    14: "tetradecyl",
    15: "pentadecyl",
    16: "hexadecyl",
    17: "heptadecyl",
    18: "octadecyl",
    19: "nonadecyl",
    20: "icosyl",
    21: "henicosyl",
    22: "docosyl",
    23: "tricosyl",
    24: "tetracosyl",
    25: "pentacosyl",
    26: "hexacosyl",
}


def slugify(text: str) -> str:
    s = text.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    s = re.sub(r"_+", "_", s)
    return s


def make_id(suffix: str) -> str:
    s = slugify(suffix)
    full = f"{PREFIX}{s}"
    if len(full) > 120:
        h = hashlib.sha1(full.encode("utf-8")).hexdigest()[:8]
        full = full[:111].rstrip("_") + "_" + h
    return full


# ---------------------------------------------------------------------------
# Chemical SMILES Builders (exact valence & stereochemistry)
# ---------------------------------------------------------------------------

def build_acyl_chain_smiles(
    n_carbons: int,
    double_bonds: Sequence[Tuple[int, str]] = (),
    triple_bonds: Sequence[int] = (),
    substituents: Optional[Dict[int, str]] = None,
    epoxides: Sequence[int] = (),
    cyclopropanes: Sequence[int] = (),
) -> str:
    """Build SMILES for an aliphatic acyl chain C2..Cn attached to C1 (=O) on the right or left.

    Positions are 1-indexed from C1 (carbonyl carbon). This returns the chain from C2 to Cn
    (so prepending 'OC(=O)' or 'O=C(X)' attaches directly to C2!).
    Wait: for clean SMILES readability we build from C2 -> Cn left-to-right so C1 is on the LEFT:
      e.g. OC(=O) + build_acyl_chain_smiles(n_carbons, ...)
    double_bonds: list of (pos, geom) where pos is the lower carbon number (2 <= pos <= n-1)
      and geom is 'Z' (cis), 'E' (trans), or '' (unspecified).
    epoxides: list of pos (2 <= pos <= n-1) creating an oxirane ring across C(pos)-C(pos+1).
    cyclopropanes: list of pos (2 <= pos <= n-1) creating a cyclopropane ring across C(pos)-C(pos+1).
    """
    db_map: Dict[int, str] = {p: g for p, g in double_bonds}
    tb_set = set(triple_bonds)
    ep_set = set(epoxides)
    cp_set = set(cyclopropanes)
    sub_map = dict(substituents or {})

    # Ring closure numbers starting at 1 (avoid collision with any ring in headgroup by using %11+)
    ring_num = 11
    parts: List[str] = []
    skip_next_bond = False

    c = 2
    while c <= n_carbons:
        sub = sub_map.get(c, "")
        if c in ep_set and c + 1 <= n_carbons:
            r = f"%{ring_num}"
            ring_num += 1
            sub2 = sub_map.get(c + 1, "")
            parts.append(f"C{r}{sub}O1" if False else f"C{r}{sub}C{sub2}(O{r})")
            # Wait: C%11 C (O%11) -> C(c) bonded to C(c+1), C(c+1) bonded to O, O bonded to C(c)!
            # That leaves the chain continuing from C(c+1) cleanly!
            c += 2
            continue
        if c in cp_set and c + 1 <= n_carbons:
            r = f"%{ring_num}"
            ring_num += 1
            sub2 = sub_map.get(c + 1, "")
            parts.append(f"C{r}{sub}C{sub2}(C{r})")
            c += 2
            continue

        if c in db_map and c + 1 <= n_carbons:
            geom = db_map[c]
            sub2 = sub_map.get(c + 1, "")
            if geom in ("Z", "E"):
                # Handle conjugated dienes/trienes without ever emitting '//' or '\/'!
                if parts and parts[-1] in ("/", "\\"):
                    in_dir = parts[-1]
                else:
                    in_dir = "/"
                    parts.append(in_dir)
                out_dir = ("\\" if in_dir == "/" else "/") if geom == "Z" else in_dir
                parts.append(f"C{sub}=C{sub2}")
                if c + 2 <= n_carbons:
                    parts.append(out_dir)
            else:
                parts.append(f"C{sub}=C{sub2}")
            c += 2
            continue

        if c in tb_set and c + 1 <= n_carbons:
            sub2 = sub_map.get(c + 1, "")
            parts.append(f"C{sub}#C{sub2}")
            c += 2
            continue

        parts.append(f"C{sub}")
        c += 1

    return "".join(parts)


def fa_smiles(
    n_carbons: int,
    double_bonds: Sequence[Tuple[int, str]] = (),
    triple_bonds: Sequence[int] = (),
    substituents: Optional[Dict[int, str]] = None,
    epoxides: Sequence[int] = (),
    cyclopropanes: Sequence[int] = (),
    head: str = "OC(=O)",
) -> str:
    chain = build_acyl_chain_smiles(
        n_carbons,
        double_bonds=double_bonds,
        triple_bonds=triple_bonds,
        substituents=substituents,
        epoxides=epoxides,
        cyclopropanes=cyclopropanes,
    )
    return head + chain


def build_sphingosine_tail_smiles(n_carbons: int, extra_cis: Sequence[int] = ()) -> str:
    """Build C4..Cn sphingoid base tail starting with canonical (4E) trans alkene."""
    n_c = max(6, n_carbons)
    dbs: List[Tuple[int, str]] = [(4, "E")]
    for p in sorted(set(extra_cis)):
        if 6 <= p <= n_c - 2:
            dbs.append((p, "Z"))
    # Build C4..Cn as an acyl-like chain offset by 2 (C4 maps to c=2)
    shifted_dbs = [(p - 2, g) for p, g in dbs]
    return build_acyl_chain_smiles(n_c - 2, double_bonds=shifted_dbs)


def hairpin_to_isomeric_smiles(
    sn1_carbons: int,
    sn1_cis: Sequence[int],
    sn2_carbons: int,
    sn2_cis: Sequence[int],
    headgroup: str,
) -> str:
    """Build exact canonical isomeric SMILES for glycerophospholipids, sphingolipids, TAGs & PUFAs.

    Guarantees exact acyl carbon chain counts (zero +1 off-by-one), true all-cis (Z) PUFAs,
    natural (2R) sn-2 glycerophospholipids, natural (2S)-L-serine PS, true myo-inositol
    PI/PIP/PIP2/PIP3, true (2S,3R,4E)-sphingosine SM/CER, and true 3-carbon glycerol PG.
    """
    ch1 = build_acyl_chain_smiles(sn1_carbons, double_bonds=[(p, "Z") for p in sn1_cis])
    if headgroup == "FA":
        return f"OC(=O){ch1}"
    ch2 = build_acyl_chain_smiles(sn2_carbons, double_bonds=[(p, "Z") for p in sn2_cis])

    if headgroup == "PC":
        return f"C[N+](C)(C)CCOP(=O)([O-])OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "PE":
        return f"[NH3+]CCOP(=O)([O-])OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "PS":
        return f"N[C@H](C(=O)O)COP(=O)(O)OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "PA":
        return f"OP(=O)(O)OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "PG":
        return f"OC[C@@H](O)COP(=O)(O)OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "PI":
        return f"O[C@H]1[C@H](O)[C@@H](O)[C@H](O)[C@@H](O)[C@H]1OP(=O)(O)OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "PIP":
        return f"O[C@H]1[C@H](OP(=O)(O)O)[C@@H](O)[C@H](O)[C@@H](O)[C@H]1OP(=O)(O)OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "PIP2":
        return f"O[C@H]1[C@H](OP(=O)(O)O)[C@@H](OP(=O)(O)O)[C@H](O)[C@@H](O)[C@H]1OP(=O)(O)OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "PIP3":
        return f"O[C@H]1[C@H](OP(=O)(O)O)[C@@H](OP(=O)(O)O)[C@H](OP(=O)(O)O)[C@@H](O)[C@H]1OP(=O)(O)OC[C@H](OC(=O){ch2})COC(=O){ch1}"
    if headgroup == "CER":
        sph = build_sphingosine_tail_smiles(sn1_carbons, sn1_cis)
        return f"OC[C@H](NC(=O){ch2})[C@H](O){sph}"
    if headgroup == "SM":
        sph = build_sphingosine_tail_smiles(sn1_carbons, sn1_cis)
        return f"C[N+](C)(C)CCOP(=O)([O-])OC[C@H](NC(=O){ch2})[C@H](O){sph}"
    if headgroup == "TAG":
        ch3 = build_acyl_chain_smiles(sn1_carbons)
        return f"O=C({ch1})OCC(COC(=O){ch3})OC(=O){ch2}"
    raise ValueError(f"Unsupported lipid headgroup: {headgroup}")


_STEROID_STEREO_MAP: List[Tuple[str, str]] = [
    # Bile acids (5beta-cholan-24-oic: 3alpha-OH, 5beta-H, 7alpha/beta-OH, 12alpha-OH, 20R)
    ("C(C)C1CCC2C1(C(O)CC3C2[C@@H](O)CC4C3(CCC(O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1([C@@H](O)C[C@H]3[C@H]2[C@@H](O)C[C@H]4[C@@]3(CC[C@@H](O)C4)C)C"),
    ("C(C)C1CCC2C1(CCC3C2[C@@H](O)CC4C3(CCC(O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2[C@@H](O)C[C@H]4[C@@]3(CC[C@@H](O)C4)C)C"),
    ("C(C)C1CCC2C1(CCC3C2[C@H](O)[C@H](O)C4C3(CCC(O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2[C@H](O)[C@H](O)[C@H]4[C@@]3(CC[C@@H](O)C4)C)C"),
    ("C(C)C1CCC2C1(CCC3C2[C@@H](O)[C@H](O)C4C3(CCC(O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2[C@@H](O)[C@H](O)[C@H]4[C@@]3(CC[C@@H](O)C4)C)C"),
    ("C(C)C1CCC2C1(C(O)CC3C2C(O)CC4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1([C@@H](O)C[C@H]3[C@H]2[C@H](O)C[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(CCC3C2C(O)CC4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2[C@H](O)C[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(C(O)CC3C2CCC4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1([C@@H](O)C[C@H]3[C@H]2CC[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(CCC3C2CCC4C3(CCC(O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@H]4[C@@]3(CC[C@@H](O)C4)C)C"),
    ("C(C)C1CCC2C1(CCC3C2CCC4C3(CCC(OS(=O)(=O)O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@H]4[C@@]3(CC[C@@H](OS(=O)(=O)O)C4)C)C"),
    ("C(C)C1CCC2C1(CCC3C2CC(O)C4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2C[C@H](O)[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(CCC3C2C(O)C(O)C4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2[C@H](O)[C@H](O)[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(CCC3C2C(O)C(CC)C4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2[C@H](O)[C@H](CC)[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(CCC3C2CCC4C3(CCC(=O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@H]4[C@@]3(CCC(=O)C4)C)C"),
    ("C(C)C1CCC2C1(CCC3C2C(=O)CC4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2C(=O)C[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(C(=O)CC3C2CCC4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(C(=O)C[C@H]3[C@H]2CC[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(C(O)CC3C2C(=O)CC4C3(CCC(",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1([C@@H](O)C[C@H]3[C@H]2C(=O)C[C@H]4[C@@]3(CC[C@@H]("),
    ("C(C)C1CCC2C1(C(=O)CC3C2C(=O)CC4C3(CCC(=O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(C(=O)C[C@H]3[C@H]2C(=O)C[C@H]4[C@@]3(CCC(=O)C4)C)C"),
    # Vitamin D & Secosteroids (5Z, 7E, 3beta-OH, 13beta-Me, 14alpha-H, 17beta-R, 20R)
    ("C(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CCC/C2=C\\C=C/3C[C@H](CCC3=C)"),
    ("C(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3=C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CCC/C2=C\\C=C/3C[C@H](O)C[C@@H](O)C3=C)C"),
    ("C(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CCC/C2=C\\C=C/3C[C@H](O)C[C@@H](O)C3)C"),
    ("C(C)C2CCC3C2(CCCC3=CC=C4CC(O)CC(O)C4=C)C",
     "[C@@H](C)[C@H]2CC[C@@H]3[C@@]2(CCC/C3=C\\C=C/4C[C@H](O)C[C@@H](O)C4=C)C"),
    ("C(C)(O)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C",
     "[C@](C)(O)[C@H]1CC[C@@H]2[C@@]1(CCC/C2=C\\C=C/3C[C@H](CCC3=C)O)C"),
    ("C(C)C1CCC2=C(C=CC3=C(C)CC(O)CC3)CCC12C",
     "[C@@H](C)[C@H]1CCC2=C(C=CC3=C(C)C[C@H](O)CC3)CC[C@@]12C"),
    # Sterols, Phytosterols, Oxysterols, Sterol Esters
    ("C(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC=C4[C@@]3(CC[C@@H](C4)"),
    ("C(C)C1CCC2C1(CCC3C2=CC=C4C3(CCC(C4)",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3C2=CC=C4[C@@]3(CC[C@@H](C4)"),
    ("C(C)C1CCC2C1(CCC3C2=CCC4C3(CCC(C4)O)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3C2=CC[C@@H]4[C@@]3(CC[C@@H](C4)O)C)C"),
    ("C(C)C1CCC2C1(CCC3=C2CCC4C3(CCC(C4)O)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CCC3=C2CC[C@@H]4[C@@]3(CC[C@@H](C4)O)C)C"),
    ("C(C)C1CCC2(C1(CCC3=C2CCC4C3(CCC(C4(C)C)O)C)C)C",
     "[C@@H](C)[C@H]1CC[C@@]2([C@@]1(CCC3=C2CC[C@@H]4[C@@]3(CC[C@@H](C4(C)C)O)C)C)C"),
    ("C(C)C1CCC2(C1(CCC34C2CCC5C3(C4)CCC(C5(C)C)O)C)C",
     "[C@@H](C)[C@H]1CC[C@@]2([C@@]1(CC[C@]34[C@H]2CC[C@@H]5[C@@]3(C4)CC[C@@H](C5(C)C)O)C)C"),
    ("C(C)C1CCC2C1(CCC3C2CCC4C3(CCC(C4)",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@@H]4[C@@]3(CC[C@@H](C4)"),
    ("C(C)C1CCC2C1(CCC3C2CCC4C3(CCC(=O)C4)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@@H]4[C@@]3(CCC(=O)C4)C)C"),
    ("C(C)C1CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C(C)C1CCC2C1(CCC3C2C(=O)C=C4C3(CCC(C4)",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2C(=O)C=C4[C@@]3(CC[C@@H](C4)"),
    ("C(C)C1CCC2C1(CCC3C2C(O)C=C4C3(CCC(C4)",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2[C@H](O)C=C4[C@@]3(CC[C@@H](C4)"),
    ("C(C)C1CCC2C1(CCC3C2C(O)CC4=CC(=O)CCC34C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2[C@H](O)CC4=CC(=O)CC[C@]34C)C"),
    ("C(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4O)O)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC=C4[C@@]3(CC[C@@H]([C@H]4O)O)C)C"),
    ("C(C)(O)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C",
     "[C@](C)(O)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC=C4[C@@]3(CC[C@@H](C4)O)C)C"),
    ("C(C)C2CCC3C2(CCC4C3CC=C5C4(CCC(C5)O)C)C",
     "[C@@H](C)[C@H]2CC[C@@H]3[C@@]2(CC[C@H]4[C@H]3CC=C5[C@@]4(CC[C@@H](C5)O)C)C"),
    ("C(C)C1CCC2C1(CCC3C2CC4OC45C3(CCC(C5)O)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2C[C@H]4O[C@]45[C@@]3(CC[C@@H](C5)O)C)C"),
    ("C(C)C1CCC2C1(CCC3C2CC(O)C4(O)C3(CCC(C4)O)C)C",
     "[C@@H](C)[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2C[C@@H](O)[C@]4(O)[C@@]3(CC[C@@H](C4)O)C)C"),
    # Pregnanes & Corticosteroids
    ("C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)",
     "[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC=C4[C@@]3(CC[C@@H](C4)"),
    ("C1(O)CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC=C4[C@@]3(CC[C@@H](C4)O)C)C"),
    ("C1CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C",
     "[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C1(O)CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C1C(O)CC2C1(CCC3C2CCC4=CC(=O)CCC34C)C",
     "[C@H]1[C@@H](O)C[C@@H]2[C@@]1(CC[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C1CCC2C1(CCC3C2CCC4CC(=O)CCC34C)C",
     "[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@@H]4CC(=O)CC[C@]34C)C"),
    ("C1CCC2C1(CCC3C2CCC4CC(O)CCC34C)C",
     "[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@@H]4C[C@H](O)CC[C@]34C)C"),
    ("C1CCC2C1(CCC3C2CCC4CC(",
     "[C@H]1CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@@H]4C[C@H]("),
    ("C1(O)CCC2C1(CCC3C2CCC4CC(O)CCC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CC[C@@H]4C[C@H](O)CC[C@]34C)C"),
    ("C1CCC2C1(CC(O)C3C2CCC4=CC(=O)CCC34C)C",
     "[C@H]1CC[C@@H]2[C@@]1(C[C@H](O)[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C1CCC2C1(CC(=O)C3C2CCC4=CC(=O)CCC34C)C",
     "[C@H]1CC[C@@H]2[C@@]1(CC(=O)[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C1CCC2C1(CO)CC(O)C3C2CCC4=CC(=O)CCC34C",
     "[C@H]1CC[C@@H]2[C@@]1(CO)C[C@H](O)[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C"),
    ("C1CCC2C1(C=O)CC(O)C3C2CCC4=CC(=O)CCC34C",
     "[C@H]1CC[C@@H]2[C@@]1(C=O)C[C@H](O)[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C"),
    ("C1(O)CCC2C1(CC(O)C3C2CCC4=CC(=O)CCC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(C[C@H](O)[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C1(O)CCC2C1(CC(=O)C3C2CCC4=CC(=O)CCC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(CC(=O)[C@H]3[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C1(O)CCC2C1(CC(O)C3C2CCC4CC(O)CCC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(C[C@H](O)[C@H]3[C@H]2CC[C@H]4C[C@H](O)CC[C@]34C)C"),
    ("C1(O)CCC2C1(CC(=O)C3C2CCC4CC(O)CCC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(CC(=O)[C@H]3[C@H]2CC[C@H]4C[C@H](O)CC[C@]34C)C"),
    ("C1(O)CCC2C1(CC(O)C3C2CC(O)C4=CC(=O)CCC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(C[C@H](O)[C@H]3[C@H]2C[C@@H](O)C4=CC(=O)CC[C@]34C)C"),
    ("C1(O)CCC2C1(CC(O)C3C2CCC4=CC(=O)C=CC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(C[C@H](O)[C@H]3[C@H]2CCC4=CC(=O)C=C[C@]34C)C"),
    ("C1(O)CCC2C1(CC(=O)C3C2CCC4=CC(=O)C=CC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(CC(=O)[C@H]3[C@H]2CCC4=CC(=O)C=C[C@]34C)C"),
    ("C1(O)CCC2C1(CC(O)C3C2CC(C)C4=CC(=O)C=CC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(C[C@H](O)[C@H]3[C@H]2C[C@H](C)C4=CC(=O)C=C[C@]34C)C"),
    ("C1(O)C(C)CC2C1(CC(O)C3(F)C2CCC4=CC(=O)C=CC34C)C",
     "[C@@]1(O)[C@@H](C)C[C@@H]2[C@@]1(C[C@H](O)[C@]3(F)[C@H]2CCC4=CC(=O)C=C[C@]34C)C"),
    ("C1(O)CCC2C1(CC(O)C3(F)C2CCC4=CC(=O)CCC34C)C",
     "[C@@]1(O)CC[C@@H]2[C@@]1(C[C@H](O)[C@]3(F)[C@H]2CCC4=CC(=O)CC[C@]34C)C"),
    ("C1(O)C(O)CC2C1(CC(O)C3(F)C2CCC4=CC(=O)C=CC34C)C",
     "[C@@]1(O)[C@@H](O)C[C@@H]2[C@@]1(C[C@H](O)[C@]3(F)[C@H]2CCC4=CC(=O)C=C[C@]34C)C"),
    # Androstanes, Estranes & Conjugates
    ("CC12CCC3C(C1CCC2=O)CC=C4C3(CCC(C4)",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CCC2=O)CC=C4[C@@]3(CC[C@@H](C4)"),
    ("CC12CCC3C(C1CCC2O)CC=C4C3(CCC(C4)O)C",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CC=C4[C@@]3(CC[C@@H](C4)O)C"),
    ("CC12CCC3C(C1CCC2=O)CCC4=CC(=O)CCC34C",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CCC2=O)CCC4=CC(=O)CC[C@]34C"),
    ("CC12CCC3C(C1CCC2O)CCC4=CC(=O)CCC34C",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CCC4=CC(=O)CC[C@]34C"),
    ("CC12CCC3C(C1CCC2O)CCC4CC(=O)CCC34C",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CC[C@@H]4CC(=O)CC[C@]34C"),
    ("CC12CCC3C(C1CCC2=O)CCC4CC(",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CCC2=O)CC[C@@H]4C[C@H]("),
    ("CC12CCC3C(C1CCC2O)CCC4CC(O)CCC34C",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CC[C@@H]4C[C@H](O)CC[C@]34C"),
    ("CC12CC(O)C3C(C1CCC2=O)CCC4=CC(=O)CCC34C",
     "C[C@]12C[C@H](O)[C@H]3[C@H]([C@@H]1CCC2=O)CCC4=CC(=O)CC[C@]34C"),
    ("CC12CC(=O)C3C(C1CCC2O)CCC4=CC(=O)CCC34C",
     "C[C@]12CC(=O)[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CCC4=CC(=O)CC[C@]34C"),
    ("CC12CC(O)C3C(C1CCC2O)CCC4=CC(=O)CCC34C",
     "C[C@]12C[C@H](O)[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CCC4=CC(=O)CC[C@]34C"),
    ("CC12CC(=O)C3C(C1CCC2=O)CCC4=CC(=O)CCC34C",
     "C[C@]12CC(=O)[C@H]3[C@H]([C@@H]1CCC2=O)CCC4=CC(=O)CC[C@]34C"),
    ("CC12CC(=O)C3C(C1CCC2O)CCC4CC(=O)CCC34C",
     "C[C@]12CC(=O)[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CC[C@@H]4CC(=O)CC[C@]34C"),
    ("CC12CCC3C(C1CCC2O)CCC4=CC(=O)CCC34",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CCC4=CC(=O)CC[C@H]34"),
    ("CC12CCC3C(C1CCC2OC(=O)",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2OC(=O)"),
    ("CC12CCC3C(C1CCC2OS(=O)(=O)O)CCC4=CC(=O)CCC34C",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2OS(=O)(=O)O)CCC4=CC(=O)CC[C@]34C"),
    ("CC12CCC3C(C1CCC2OS(=O)(=O)O)CCC4CC(=O)CCC34C",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2OS(=O)(=O)O)CC[C@@H]4CC(=O)CC[C@]34C"),
    ("CC12CCC3C(C1CCC2OC5",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2OC5"),
    ("CC12CC(O)C3C(C1CCC2(O)C(=O)",
     "C[C@]12C[C@H](O)[C@H]3[C@H]([C@@H]1CC[C@@]2(O)C(=O)"),
    ("CC12CC(O)C3C(C1CCC2C(=O)",
     "C[C@]12C[C@H](O)[C@H]3[C@H]([C@@H]1CC[C@@H]2C(=O)"),
    (")CCC4=CC(=O)CCC34C",
     ")CCC4=CC(=O)CC[C@]34C"),
    (")CCC4CC(=O)CCC34C",
     ")CC[C@@H]4CC(=O)CC[C@]34C"),
    (")CCC4=CC(=O)CCC34",
     ")CCC4=CC(=O)CC[C@H]34"),
    ("CC12CCC3C(C1CCC2=O)CCC4=C3",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CCC2=O)CCC4=C3"),
    ("CC12CCC3C(C1CCC2O)CCC4=C3",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC[C@@H]2O)CCC4=C3"),
    ("CC12CCC3C(C1CC(O)C2O)CCC4=C3",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1C[C@@H](O)[C@@H]2O)CCC4=C3"),
    ("CC12CCC3C(C1C(O)C(O)C2O)CCC4=C3",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1[C@@H](O)[C@@H](O)[C@@H]2O)CCC4=C3"),
    ("CC12CCC3C(C1CC(O)C2=O)CCC4=C3",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1C[C@@H](O)C2=O)CCC4=C3"),
    ("CC12CCC3C(C1CC(OC5",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1C[C@@H](OC5"),
    ("C#CC1(O)CCC2C1(CCC3C2CCC4=C3",
     "C#C[C@@]1(O)CC[C@@H]2[C@@]1(CC[C@H]3[C@H]2CCC4=C3"),
    ("COc1cc2CCC3C(CCC4(C)C3CCC4O)c2cc1O",
     "COc1cc2CC[C@@H]3[C@@H](CC[C@]4(C)[C@H]3CC[C@@H]4O)c2cc1O"),
    ("COc1c(O)ccc2C3CCC4(C)C(CCC4O)C3CCc12",
     "COc1c(O)ccc2[C@@H]3CC[C@]4(C)[C@@H](CC[C@@H]4O)[C@@H]3CCc12"),
    ("CC(=O)SC1CC2=CC(=O)CCC2(C)C3CCC4(C)C(C31)CCC45CCC(=O)O5",
     "CC(=O)S[C@@H]1CC2=CC(=O)CC[C@]2(C)[C@H]3CC[C@@]4(C)[C@@H]([C@@H]31)CC[C@]45CCC(=O)O5"),
    ("CC12CCC3C(C1CC=C2c4cccnc4)CC=C5C3(CCC(C5)O)C",
     "C[C@]12CC[C@H]3[C@H]([C@@H]1CC=C2c4cccnc4)CC=C5[C@@]3(CC[C@@H](C5)O)C"),
    ("CC1CCC2(OC1)OC3CC4C5CC=C6CC(O)CCC6(C)C5CCC4(C)C3C2C",
     "C[C@@H]1CC[C@@]2(OC1)O[C@H]3C[C@H]4[C@@H]5CC=C6C[C@@H](O)CC[C@]6(C)[C@H]5CC[C@]4(C)[C@H]3[C@@H]2C"),
    ("CC1CCC2(NC1)OC3CC4C5CC=C6CC(O)CCC6(C)C5CCC4(C)C3C2C",
     "C[C@@H]1CC[C@@]2(NC1)O[C@H]3C[C@H]4[C@@H]5CC=C6C[C@@H](O)CC[C@]6(C)[C@H]5CC[C@]4(C)[C@H]3[C@@H]2C"),
    ("CC12CCC(O)CC1CCC3C2CCC4(C)C(C5=CC(=O)OC5)CCC34O",
     "C[C@]12CC[C@@H](O)C[C@H]1CC[C@@H]3[C@@H]2CC[C@]4(C)[C@H](C5=CC(=O)OC5)CC[C@]34O"),
    ("CC12CCC(O)CC1CCC3C2CCC4(C)C(c5ccc(=O)oc5)CCC34O",
     "C[C@]12CC[C@@H](O)C[C@H]1CC[C@@H]3[C@@H]2CC[C@]4(C)[C@H](c5ccc(=O)oc5)CC[C@]34O"),
    ("C1CCC2(O)C3=CC(=O)C4CC(O)C(O)CC4(C)C3CCC12C",
     "[C@H]1CC[C@@]2(O)C3=CC(=O)[C@@H]4C[C@@H](O)[C@@H](O)C[C@]4(C)[C@H]3CC[C@@]12C"),
    ("C1CCC2C3COC(=O)C4CC(O)C(O)CC4(C)C3CCC12C",
     "[C@H]1CC[C@@H]2[C@@H]3COC(=O)[C@@H]4C[C@H](O)[C@H](O)C[C@]4(C)[C@H]3CC[C@@]12C"),
    ("C1CCC2C3CC(=O)C4CC(O)C(O)CC4(C)C3CCC12C",
     "[C@H]1CC[C@@H]2[C@@H]3CC(=O)[C@@H]4C[C@H](O)[C@H](O)C[C@]4(C)[C@H]3CC[C@@]12C"),
]


def _restore_steroid_stereo(smiles: str) -> str:
    s = smiles
    for old, new in _STEROID_STEREO_MAP:
        if old in s:
            s = s.replace(old, new)
    return s


# ---------------------------------------------------------------------------
# Collector with strict real-time deduplication & validation
# ---------------------------------------------------------------------------

class ShardCollector:
    def __init__(self, limit: int = TARGET_COUNT) -> None:
        self.limit = limit
        self.records: List[Dict[str, Any]] = []
        prior_paths = [kit.EXPANSION_50K_DIR / "shard_v2_13.jsonl.zst"]
        self.seen_ik, self.seen_geom, self.seen_ids = chem_kit.load_prior_shard_dedup(prior_paths)
        self.seen_smiles: set[str] = set()
        self.skipped_geom = 0
        self.skipped_err = 0

    def full(self) -> bool:
        return len(self.records) >= self.limit

    def add_smiles(
        self,
        id_suffix: str,
        title: str,
        smiles: str,
        category: str,
        collection: str,
        palette: str,
        tags: Sequence[str],
        ontology: Sequence[str],
        *,
        show_terminal_ch3: bool = False,
        badge_accent: Optional[str] = None,
    ) -> bool:
        if self.full():
            return False
        smiles = _restore_steroid_stereo(smiles)
        iid = make_id(id_suffix)
        if iid in self.seen_ids:
            return False
        if smiles in self.seen_smiles:
            return False
        try:
            ik = chem_kit.canonical_fixed_h_inchikey(smiles)
            if ik in self.seen_ik:
                self.skipped_geom += 1
                return False
            svg, formula, mw = chem_kit.smiles_to_svg(
                smiles,
                title,
                palette=palette,
                show_terminal_ch3=show_terminal_ch3,
                badge_accent=badge_accent,
                validate=True,
            )
        except Exception:
            self.skipped_err += 1
            return False

        geom_only = kit.COMMENT_RE.sub("", svg).strip()
        h_geom = hashlib.sha256(geom_only.encode("utf-8")).hexdigest()
        if h_geom in self.seen_geom:
            self.skipped_geom += 1
            return False

        self.seen_ids.add(iid)
        self.seen_geom.add(h_geom)
        self.seen_smiles.add(smiles)
        self.seen_ik.add(ik)
        self.records.append({
            "id": iid,
            "title": title,
            "category": category,
            "collection": collection,
            "palette": palette,
            "tags": list(dict.fromkeys(tags)),
            "ontology": list(dict.fromkeys(ontology)),
            "formula": formula,
            "smiles": smiles,
            "mw": mw,
            "svg": svg,
        })
        return True

    def add_hairpin(
        self,
        id_suffix: str,
        title: str,
        sn1_carbons: int,
        sn1_cis: Sequence[int],
        sn2_carbons: int,
        sn2_cis: Sequence[int],
        headgroup: str,
        category: str,
        collection: str,
        palette: str,
        tags: Sequence[str],
        ontology: Sequence[str],
        *,
        badge_accent: Optional[str] = None,
    ) -> bool:
        if self.full():
            return False
        if headgroup == "FA":
            # Canonical PUFAs are already added via exact RDKit SMILES right above!
            return False
        try:
            smiles = hairpin_to_isomeric_smiles(
                sn1_carbons=sn1_carbons,
                sn1_cis=sn1_cis,
                sn2_carbons=sn2_carbons,
                sn2_cis=sn2_cis,
                headgroup=headgroup,
            )
        except Exception:
            self.skipped_err += 1
            return False
        clean_tags = [t for t in tags if t != "hairpin-lipid"]
        return self.add_smiles(
            id_suffix,
            title,
            smiles,
            category,
            collection,
            palette,
            clean_tags,
            ontology,
            badge_accent=badge_accent,
        )


# ---------------------------------------------------------------------------
# PILLAR 1: Fatty Acids & Acyl Derivatives (~1,400 icons)
# ---------------------------------------------------------------------------

def generate_pillar_1_fatty_acids(col: ShardCollector, budget: int = 1400) -> int:
    start = len(col.records)
    cat = "proteins-molecules"

    def under() -> bool:
        return (len(col.records) - start) < budget and not col.full()

    # 1A. Straight-chain Saturated Fatty Acids C4:0 .. C26:0
    for n in range(4, 27):
        if not under():
            break
        name = FA_NAMES.get(n, f"C{n}:0 Fatty")
        parity = "odd-chain" if n % 2 == 1 else "even-chain"
        col.add_smiles(
            f"sfa_c{n}_0_{name.lower()}_acid",
            f"{name} Acid (C{n}:0)",
            fa_smiles(n),
            cat,
            "Saturated Fatty Acids",
            "muted_ochre" if n % 2 == 0 else "lab_graphite",
            ["fatty-acid", "saturated-fatty-acid", parity, f"c{n}:0", name.lower()],
            ["CHEBI:26607", "LIPIDMAPS:FA0101"],
        )

    # 1B. Branched-chain FAs: iso, anteiso, internal methyl-branched, isoprenoid FAs
    for n in range(8, 25):
        if not under():
            break
        # iso: methyl at n-2 (total carbons = n, backbone = n-1)
        col.add_smiles(
            f"bcfa_iso_c{n}_0",
            f"iso-C{n}:0 Fatty Acid ({n-2}-Methyl-{FA_NAMES.get(n-1, f'C{n-1}')} Acid)",
            fa_smiles(n - 1, substituents={n - 2: "(C)"}),
            cat,
            "Branched-Chain Fatty Acids",
            "muted_ochre",
            ["fatty-acid", "branched-chain-fatty-acid", "iso-fatty-acid", f"iso-c{n}:0"],
            ["CHEBI:35819", "LIPIDMAPS:FA0102"],
        )
        # anteiso: methyl at n-3 (total carbons = n, backbone = n-1)
        if n >= 9:
            col.add_smiles(
                f"bcfa_anteiso_c{n}_0",
                f"anteiso-C{n}:0 Fatty Acid ({n-3}-Methyl-{FA_NAMES.get(n-1, f'C{n-1}')} Acid)",
                fa_smiles(n - 1, substituents={n - 3: "(C)"}),
                cat,
                "Branched-Chain Fatty Acids",
                "sage_teal",
                ["fatty-acid", "branched-chain-fatty-acid", "anteiso-fatty-acid", f"anteiso-c{n}:0"],
                ["CHEBI:35819", "LIPIDMAPS:FA0102"],
            )

    # Internal methyl-branched FAs (2-, 3-, 4-, 6-, 8-, 10-methyl including tuberculostearic)
    for n in (8, 10, 12, 14, 16, 18, 20):
        for pos in (2, 3, 4, 6, 8, 10, 12):
            if not under():
                break
            if pos >= n - 2:
                continue
            extra_name = " (Tuberculostearic Acid)" if (n == 18 and pos == 10) else ""
            col.add_smiles(
                f"bcfa_{pos}me_c{n}_0",
                f"{pos}-Methyl-{FA_NAMES[n]} Acid{extra_name}",
                fa_smiles(n, substituents={pos: "(C)"}),
                cat,
                "Branched-Chain Fatty Acids",
                "muted_ochre",
                ["fatty-acid", "methyl-branched-fatty-acid", f"{pos}-methyl"],
                ["CHEBI:35819", "LIPIDMAPS:FA0102"],
            )

    # Isoprenoid / polymethyl FAs
    isoprenoid_fas = [
        ("phytanic_acid", "Phytanic Acid (3,7,11,15-Tetramethylhexadecanoic Acid)", "CC(C)CCCC(C)CCCC(C)CCCC(C)CC(=O)O"),
        ("pristanic_acid", "Pristanic Acid (2,6,10,14-Tetramethylpentadecanoic Acid)", "CC(C)CCCC(C)CCCC(C)CCCC(C)C(=O)O"),
        ("geranic_acid", "Geranic Acid (3,7-Dimethyl-2,6-octadienoic Acid)", "CC(=CCCC(=CC(=O)O)C)C"),
        ("citronellic_acid", "Citronellic Acid (3,7-Dimethyl-6-octenoic Acid)", "CC(=CCCC(C)CC(=O)O)C"),
        ("farnesoic_acid", "Farnesoic Acid (3,7,11-Trimethyldodeca-2,6,10-trienoic Acid)", "CC(=CCC/C(=C/CC/C(=C/C(=O)O)/C)/C)C"),
        ("geranylgeranoic_acid", "Geranylgeranoic Acid", "CC(=CCC/C(=C/CC/C(=C/CC/C(=C/C(=O)O)/C)/C)/C)C"),
        ("mycocerosic_c24", "2,4,6,8-Tetramethylicosanoic Acid", "CCCCCCCCCCCCC(C)CC(C)CC(C)CC(C)C(=O)O"),
        ("phthioceranic_c22", "2,4,6-Trimethylnonadecanoic Acid", "CCCCCCCCCCCCCC(C)CC(C)CC(C)C(=O)O"),
        ("valproic_acid", "Valproic Acid (2-Propylpentanoic Acid)", "CCCC(CCC)C(=O)O"),
        ("2_ethylhexanoic_acid", "2-Ethylhexanoic Acid", "CCCCC(CC)C(=O)O"),
    ]
    for suf, title, smi in isoprenoid_fas:
        if not under():
            break
        col.add_smiles(
            f"bcfa_{suf}", title, smi, cat, "Branched-Chain Fatty Acids", "sage_teal",
            ["fatty-acid", "isoprenoid-fatty-acid", "branched-chain"], ["CHEBI:35819", "LIPIDMAPS:FA0102"],
        )

    # 1C. Cyclopropane, Cyclopropene & Alicyclic Fatty Acids
    for n in (12, 14, 16, 17, 18, 20):
        for pos in (3, 5, 7, 9, 11, 13):
            if not under():
                break
            if pos >= n - 2:
                continue
            special = ""
            if n == 18 and pos == 9:
                special = " (Dihydrosterculic Acid)"
            elif n == 18 and pos == 11:
                special = " (Lactobacillic Acid)"
            col.add_smiles(
                f"cpfa_c{n}_{pos}_{pos+1}_methylene",
                f"{pos},{pos+1}-Methylene-{FA_NAMES.get(n, f'C{n}')} Acid{special}",
                fa_smiles(n, cyclopropanes=[pos]),
                cat,
                "Carbocyclic Fatty Acids",
                "dusty_plum",
                ["fatty-acid", "cyclopropane-fatty-acid", "bacterial-lipid"],
                ["CHEBI:59202", "LIPIDMAPS:FA0114"],
            )

    alicyclic_fas = [
        ("sterculic_acid", "Sterculic Acid (8-(2-Octylcycloprop-1-en-1-yl)octanoic Acid)", "CCCCCCCCC1=C(CCCCCCCC(=O)O)C1"),
        ("malvalic_acid", "Malvalic Acid (7-(2-Octylcycloprop-1-en-1-yl)heptanoic Acid)", "CCCCCCCCC1=C(CCCCCCC(=O)O)C1"),
        ("hydnocarpic_acid", "Hydnocarpic Acid (11-(Cyclopent-2-en-1-yl)undecanoic Acid)", "O=C(O)CCCCCCCCCCC1C=CCC1"),
        ("chaulmoogric_acid", "Chaulmoogric Acid (13-(Cyclopent-2-en-1-yl)tridecanoic Acid)", "O=C(O)CCCCCCCCCCCCC1C=CCC1"),
        ("gorlic_acid", "Gorlic Acid (13-(Cyclopent-2-en-1-yl)tridec-6-enoic Acid)", "O=C(O)CCCCC/C=C\\CCCCCC1C=CCC1"),
        ("omega_cyclohexyl_c11", "11-Cyclohexylundecanoic Acid", "O=C(O)CCCCCCCCCCC1CCCCC1"),
        ("omega_cyclohexyl_c13", "13-Cyclohexyltridecanoic Acid", "O=C(O)CCCCCCCCCCCCC1CCCCC1"),
        ("omega_cyclohexyl_c9", "9-Cyclohexylnonanoic Acid", "O=C(O)CCCCCCCCC1CCCCC1"),
        ("omega_cyclopentyl_c11", "11-Cyclopentylundecanoic Acid", "O=C(O)CCCCCCCCCCC1CCCC1"),
        ("omega_phenyl_c10", "10-Phenyldecanoic Acid", "O=C(O)CCCCCCCCCC1=CC=CC=C1"),
    ]
    for suf, title, smi in alicyclic_fas:
        if not under():
            break
        col.add_smiles(
            f"cycfa_{suf}", title, smi, cat, "Carbocyclic Fatty Acids", "dusty_plum",
            ["fatty-acid", "alicyclic-fatty-acid"], ["CHEBI:59202", "LIPIDMAPS:FA0114"],
        )

    # 1D. Hydroxy Fatty Acids (2-OH, 3-OH, omega-OH, mid-chain OH)
    for n in range(6, 25):
        if not under():
            break
        col.add_smiles(
            f"hfa_2oh_c{n}_0",
            f"2-Hydroxy-{FA_NAMES[n]} Acid (alpha-Hydroxy C{n}:0)",
            fa_smiles(n, substituents={2: "(O)"}),
            cat,
            "Hydroxy Fatty Acids",
            "terracotta",
            ["fatty-acid", "hydroxy-fatty-acid", "2-hydroxy-fatty-acid", f"c{n}:0-oh"],
            ["CHEBI:24654", "LIPIDMAPS:FA0105"],
        )
        col.add_smiles(
            f"hfa_3oh_c{n}_0",
            f"3-Hydroxy-{FA_NAMES[n]} Acid (beta-Hydroxy C{n}:0)",
            fa_smiles(n, substituents={3: "(O)"}),
            cat,
            "Hydroxy Fatty Acids",
            "terracotta",
            ["fatty-acid", "hydroxy-fatty-acid", "3-hydroxy-fatty-acid", "beta-oxidation"],
            ["CHEBI:24654", "LIPIDMAPS:FA0105"],
        )
        col.add_smiles(
            f"hfa_omega_oh_c{n}_0",
            f"{n}-Hydroxy-{FA_NAMES[n]} Acid (omega-Hydroxy C{n}:0)",
            fa_smiles(n, substituents={n: "O"}),
            cat,
            "Hydroxy Fatty Acids",
            "sage_teal",
            ["fatty-acid", "hydroxy-fatty-acid", "omega-hydroxy-fatty-acid"],
            ["CHEBI:24654", "LIPIDMAPS:FA0105"],
        )

    # Mid-chain hydroxy FAs (incl. ricinoleic, lesquerolic, densipolic)
    for n in (10, 12, 14, 16, 18, 20):
        for pos in (4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15, 16):
            if not under():
                break
            if pos >= n - 1:
                continue
            col.add_smiles(
                f"hfa_{pos}oh_c{n}_0",
                f"{pos}-Hydroxy-{FA_NAMES[n]} Acid",
                fa_smiles(n, substituents={pos: "(O)"}),
                cat,
                "Hydroxy Fatty Acids",
                "terracotta",
                ["fatty-acid", "hydroxy-fatty-acid", f"{pos}-hydroxy"],
                ["CHEBI:24654", "LIPIDMAPS:FA0105"],
            )

    special_hfas = [
        ("ricinoleic_acid", "Ricinoleic Acid (12-Hydroxy-9Z-octadecenoic Acid)", fa_smiles(18, double_bonds=[(9, "Z")], substituents={12: "(O)"})),
        ("ricinelaidic_acid", "Ricinelaidic Acid (12-Hydroxy-9E-octadecenoic Acid)", fa_smiles(18, double_bonds=[(9, "E")], substituents={12: "(O)"})),
        ("lesquerolic_acid", "Lesquerolic Acid (14-Hydroxy-11Z-eicosenoic Acid)", fa_smiles(20, double_bonds=[(11, "Z")], substituents={14: "(O)"})),
        ("densipolic_acid", "Densipolic Acid (12-Hydroxy-9Z,15Z-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(9, "Z"), (15, "Z")], substituents={12: "(O)"})),
        ("dimorphecolic_acid", "Dimorphecolic Acid (9-Hydroxy-10E,12E-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(10, "E"), (12, "E")], substituents={9: "(O)"})),
        ("coriolic_acid", "Coriolic Acid (13-Hydroxy-9Z,11E-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(9, "Z"), (11, "E")], substituents={13: "(O)"})),
        ("9_10_dihydroxystearic", "9,10-Dihydroxystearic Acid", fa_smiles(18, substituents={9: "(O)", 10: "(O)"})),
        ("9_10_16_trihydroxypalmitic", "Aleuritic Acid (9,10,16-Trihydroxypalmitic Acid)", fa_smiles(16, substituents={9: "(O)", 10: "(O)", 16: "O"})),
    ]
    for suf, title, smi in special_hfas:
        if not under():
            break
        col.add_smiles(
            f"hfa_{suf}", title, smi, cat, "Hydroxy Fatty Acids", "terracotta",
            ["fatty-acid", "hydroxy-fatty-acid"], ["CHEBI:24654", "LIPIDMAPS:FA0105"],
        )

    # 1E. Epoxy Fatty Acids & Keto/Oxo Fatty Acids
    for n in (12, 14, 16, 18, 20, 22):
        for pos in (3, 5, 7, 9, 11, 13, 15):
            if not under():
                break
            if pos >= n - 2:
                continue
            col.add_smiles(
                f"epfa_{pos}_{pos+1}_epoxy_c{n}_0",
                f"{pos},{pos+1}-Epoxy-{FA_NAMES[n]} Acid",
                fa_smiles(n, epoxides=[pos]),
                cat,
                "Epoxy Fatty Acids",
                "terracotta",
                ["fatty-acid", "epoxy-fatty-acid", "oxirane"],
                ["CHEBI:61498", "LIPIDMAPS:FA0107"],
            )

    special_epfas = [
        ("vernolic_acid", "Vernolic Acid (12,13-Epoxy-9Z-octadecenoic Acid)", fa_smiles(18, double_bonds=[(9, "Z")], epoxides=[12])),
        ("coronaric_acid", "Coronaric Acid (9,10-Epoxy-12Z-octadecenoic Acid)", fa_smiles(18, double_bonds=[(12, "Z")], epoxides=[9])),
        ("alchornoic_acid", "Alchornoic Acid (14,15-Epoxy-11Z-eicosenoic Acid)", fa_smiles(20, double_bonds=[(11, "Z")], epoxides=[14])),
    ]
    for suf, title, smi in special_epfas:
        if not under():
            break
        col.add_smiles(
            f"epfa_{suf}", title, smi, cat, "Epoxy Fatty Acids", "terracotta",
            ["fatty-acid", "epoxy-fatty-acid"], ["CHEBI:61498", "LIPIDMAPS:FA0107"],
        )

    # Keto / Oxo Fatty Acids
    for n in (6, 8, 10, 12, 14, 16, 18, 20):
        for pos in (2, 3, 4, 5, 6, 8, 9, 10, 12, 14):
            if not under():
                break
            if pos >= n - 1:
                continue
            col.add_smiles(
                f"kfa_{pos}oxo_c{n}_0",
                f"{pos}-Oxo-{FA_NAMES[n]} Acid ({pos}-Keto C{n}:0)",
                fa_smiles(n, substituents={pos: "(=O)"}),
                cat,
                "Oxo Fatty Acids",
                "muted_ochre",
                ["fatty-acid", "oxo-fatty-acid", "keto-fatty-acid"],
                ["CHEBI:59644", "LIPIDMAPS:FA0106"],
            )

    # 1F. Dicarboxylic Acids (C4..C24 saturated + unsaturated/hydroxy)
    diacid_names = {
        4: "Succinic", 5: "Glutaric", 6: "Adipic", 7: "Pimelic", 8: "Suberic",
        9: "Azelaic", 10: "Sebacic", 11: "Undecanedioic", 12: "Dodecanedioic",
        13: "Brassylic", 14: "Tetradecanedioic", 15: "Pentadecanedioic",
        16: "Thapsic", 17: "Heptadecanedioic", 18: "Octadecanedioic",
        20: "Eicosanedioic", 22: "Docosanedioic", 24: "Tetracosanedioic",
    }
    for n, dname in diacid_names.items():
        if not under():
            break
        col.add_smiles(
            f"dca_c{n}_{dname.lower()}_acid",
            f"{dname} Acid (C{n} Dicarboxylic Acid)",
            "OC(=O)" + "C" * (n - 2) + "C(=O)O",
            cat,
            "Dicarboxylic Acids",
            "slate_blue",
            ["fatty-acid", "dicarboxylic-acid", "omega-oxidation", dname.lower()],
            ["CHEBI:35692", "LIPIDMAPS:FA0117"],
        )
    for n in (6, 8, 10, 12, 14, 16, 18):
        if not under():
            break
        col.add_smiles(
            f"dca_3oh_c{n}",
            f"3-Hydroxy-C{n} Dicarboxylic Acid",
            fa_smiles(n - 1, substituents={3: "(O)"}) + "C(=O)O",
            cat,
            "Dicarboxylic Acids",
            "slate_blue",
            ["fatty-acid", "hydroxy-dicarboxylic-acid"],
            ["CHEBI:35692", "LIPIDMAPS:FA0117"],
        )
        col.add_smiles(
            f"dca_2e_c{n}",
            f"2E-C{n} Unsaturated Dicarboxylic Acid",
            fa_smiles(n - 1, double_bonds=[(2, "E")]) + "C(=O)O",
            cat,
            "Dicarboxylic Acids",
            "slate_blue",
            ["fatty-acid", "unsaturated-dicarboxylic-acid"],
            ["CHEBI:35692", "LIPIDMAPS:FA0117"],
        )

    # 1G. Monounsaturated Fatty Acids (MUFAs): cis (Z) & trans (E) positional isomers
    named_mufas = {
        (14, 9, "Z"): "Myristoleic Acid",
        (16, 6, "Z"): "Sapienic Acid",
        (16, 9, "Z"): "Palmitoleic Acid",
        (16, 9, "E"): "Palmitelaidic Acid",
        (18, 6, "Z"): "Petroselinic Acid",
        (18, 9, "Z"): "Oleic Acid",
        (18, 9, "E"): "Elaidic Acid",
        (18, 11, "Z"): "cis-Vaccenic Acid",
        (18, 11, "E"): "trans-Vaccenic Acid",
        (20, 9, "Z"): "Gadoleic Acid",
        (20, 11, "Z"): "Gondoic Acid",
        (22, 11, "Z"): "Cetoleic Acid",
        (22, 13, "Z"): "Erucic Acid",
        (22, 13, "E"): "Brassidic Acid",
        (24, 15, "Z"): "Nervonic Acid",
    }
    for n in (10, 12, 14, 15, 16, 17, 18, 19, 20, 22, 24):
        for pos in range(2, min(n - 1, 16)):
            for geom, gword in (("Z", "cis"), ("E", "trans")):
                if not under():
                    break
                cname = named_mufas.get((n, pos, geom))
                title = f"{cname} (C{n}:1 {pos}{geom})" if cname else f"{pos}{geom}-C{n}:1 {gword}-Monounsaturated Fatty Acid"
                col.add_smiles(
                    f"mufa_c{n}_1_d{pos}_{gword}",
                    title,
                    fa_smiles(n, double_bonds=[(pos, geom)]),
                    cat,
                    "Monounsaturated Fatty Acids",
                    "sage_teal" if geom == "Z" else "slate_blue",
                    ["fatty-acid", "mufa", f"{gword}-fatty-acid", f"c{n}:1"],
                    ["CHEBI:25413", "LIPIDMAPS:FA0103"],
                )

    # Acetylenic fatty acids
    for n, pos, cname in [
        (10, 2, "2-Decynoic Acid"), (12, 2, "2-Dodecynoic Acid"), (14, 5, "5-Tetradecynoic Acid"),
        (16, 7, "7-Hexadecynoic Acid"), (16, 9, "9-Hexadecynoic Acid"),
        (18, 6, "Tariric Acid (6-Octadecynoic Acid)"), (18, 9, "Stearolic Acid (9-Octadecynoic Acid)"),
        (18, 11, "11-Octadecynoic Acid"), (20, 5, "5-Eicosynoic Acid"),
        (20, 11, "11-Eicosynoic Acid"), (22, 13, "Behenolic Acid (13-Docosynoic Acid)"),
    ]:
        if not under():
            break
        col.add_smiles(
            f"yfa_c{n}_1y_d{pos}",
            cname,
            fa_smiles(n, triple_bonds=[pos]),
            cat,
            "Acetylenic Fatty Acids",
            "dusty_plum",
            ["fatty-acid", "acetylenic-fatty-acid", "alkyne"],
            ["CHEBI:25413", "LIPIDMAPS:FA0103"],
        )

    # 1H. Polyunsaturated Fatty Acids (PUFAs): canonical + systematic + CLAs + hairpin cis-kinked PUFAs
    canonical_pufas: List[Tuple[str, str, int, List[Tuple[int, str]]]] = [
        ("linoleic_acid_18_2_n6", "Linoleic Acid (LA, C18:2 n-6)", 18, [(9, "Z"), (12, "Z")]),
        ("linoelaidic_acid_18_2", "Linoelaidic Acid (C18:2 9E,12E)", 18, [(9, "E"), (12, "E")]),
        ("gamma_linolenic_acid_18_3_n6", "gamma-Linolenic Acid (GLA, C18:3 n-6)", 18, [(6, "Z"), (9, "Z"), (12, "Z")]),
        ("alpha_linolenic_acid_18_3_n3", "alpha-Linolenic Acid (ALA, C18:3 n-3)", 18, [(9, "Z"), (12, "Z"), (15, "Z")]),
        ("stearidonic_acid_18_4_n3", "Stearidonic Acid (SDA, C18:4 n-3)", 18, [(6, "Z"), (9, "Z"), (12, "Z"), (15, "Z")]),
        ("pinolenic_acid_18_3", "Pinolenic Acid (C18:3 5Z,9Z,12Z)", 18, [(5, "Z"), (9, "Z"), (12, "Z")]),
        ("alpha_calendic_18_3", "alpha-Calendic Acid (C18:3 8E,10E,12Z)", 18, [(8, "E"), (10, "E"), (12, "Z")]),
        ("punicic_acid_18_3", "Punicic Acid (C18:3 9Z,11E,13Z)", 18, [(9, "Z"), (11, "E"), (13, "Z")]),
        ("alpha_eleostearic_18_3", "alpha-Eleostearic Acid (C18:3 9Z,11E,13E)", 18, [(9, "Z"), (11, "E"), (13, "E")]),
        ("jacaric_acid_18_3", "Jacaric Acid (C18:3 8Z,10E,12Z)", 18, [(8, "Z"), (10, "E"), (12, "Z")]),
        ("eicosadienoic_20_2_n6", "Eicosadienoic Acid (EDA, C20:2 n-6)", 20, [(11, "Z"), (14, "Z")]),
        ("dihomo_gla_20_3_n6", "Dihomo-gamma-linolenic Acid (DGLA, C20:3 n-6)", 20, [(8, "Z"), (11, "Z"), (14, "Z")]),
        ("mead_acid_20_3_n9", "Mead Acid (C20:3 n-9)", 20, [(5, "Z"), (8, "Z"), (11, "Z")]),
        ("eicosatrienoic_20_3_n3", "Eicosatrienoic Acid (ETE, C20:3 n-3)", 20, [(11, "Z"), (14, "Z"), (17, "Z")]),
        ("sciadonic_acid_20_3", "Sciadonic Acid (C20:3 5Z,11Z,14Z)", 20, [(5, "Z"), (11, "Z"), (14, "Z")]),
        ("arachidonic_acid_20_4_n6", "Arachidonic Acid (ARA, C20:4 n-6)", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        ("eicosatetraenoic_20_4_n3", "Eicosatetraenoic Acid (ETA, C20:4 n-3)", 20, [(8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")]),
        ("eicosapentaenoic_20_5_n3", "Eicosapentaenoic Acid (EPA, C20:5 n-3)", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")]),
        ("docosadienoic_22_2_n6", "Docosadienoic Acid (C22:2 n-6)", 22, [(13, "Z"), (16, "Z")]),
        ("adrenic_acid_22_4_n6", "Adrenic Acid (C22:4 n-6)", 22, [(7, "Z"), (10, "Z"), (13, "Z"), (16, "Z")]),
        ("osbond_acid_22_5_n6", "Osbond Acid (DPA n-6, C22:5 n-6)", 22, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z")]),
        ("clupanodonic_22_5_n3", "Docosapentaenoic Acid (DPA n-3, C22:5 n-3)", 22, [(7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        ("docosahexaenoic_22_6_n3", "Docosahexaenoic Acid (DHA, C22:6 n-3)", 22, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        ("tetracosatetraenoic_24_4_n6", "Tetracosatetraenoic Acid (C24:4 n-6)", 24, [(9, "Z"), (12, "Z"), (15, "Z"), (18, "Z")]),
        ("tetracosapentaenoic_24_5_n3", "Tetracosapentaenoic Acid (C24:5 n-3)", 24, [(9, "Z"), (12, "Z"), (15, "Z"), (18, "Z"), (21, "Z")]),
        ("nisinic_acid_24_6_n3", "Nisinic Acid (C24:6 n-3)", 24, [(6, "Z"), (9, "Z"), (12, "Z"), (15, "Z"), (18, "Z"), (21, "Z")]),
        ("hexadecadienoic_16_2_n6", "Hexadecadienoic Acid (C16:2 n-6)", 16, [(7, "Z"), (10, "Z")]),
        ("roughanic_acid_16_3_n3", "Roughanic Acid (C16:3 n-3)", 16, [(7, "Z"), (10, "Z"), (13, "Z")]),
        ("hexadecatetraenoic_16_4_n3", "Hexadecatetraenoic Acid (C16:4 n-3)", 16, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z")]),
    ]
    for suf, title, nc, dbs in canonical_pufas:
        if not under():
            break
        col.add_smiles(
            f"pufa_{suf}",
            title,
            fa_smiles(nc, double_bonds=dbs),
            cat,
            "Polyunsaturated Fatty Acids",
            "sage_teal",
            ["fatty-acid", "pufa", f"c{nc}:{len(dbs)}"],
            ["CHEBI:26208", "LIPIDMAPS:FA0103"],
        )
        # Also render textbook cis-kinked hairpin PUFA projection if all-cis
        if all(g == "Z" for _, g in dbs) and under():
            cis_pos = tuple(p for p, _ in dbs)
            col.add_hairpin(
                f"pufa_hairpin_{suf}",
                f"{title} (Cis-Kinked Hairpin)",
                nc - 1,
                cis_pos,
                0,
                (),
                "FA",
                cat,
                "Polyunsaturated Fatty Acids",
                "sage_teal",
                ["fatty-acid", "pufa", "cis-kinked", f"c{nc}:{len(dbs)}"],
                ["CHEBI:26208", "LIPIDMAPS:FA0103"],
            )

    # Conjugated Linoleic Acids (CLAs) & conjugated dienes across C16, C18, C20
    for nc in (16, 18, 20):
        for p1 in (7, 8, 9, 10, 11, 12):
            if p1 + 3 >= nc:
                continue
            for g1, g2 in (("Z", "E"), ("E", "Z"), ("Z", "Z"), ("E", "E")):
                if not under():
                    break
                col.add_smiles(
                    f"cla_c{nc}_2_{p1}{g1.lower()}_{p1+2}{g2.lower()}",
                    f"Conjugated C{nc}:2 ({p1}{g1},{p1+2}{g2}) Fatty Acid",
                    fa_smiles(nc, double_bonds=[(p1, g1), (p1 + 2, g2)]),
                    cat,
                    "Conjugated Fatty Acids",
                    "terracotta",
                    ["fatty-acid", "pufa", "conjugated-linoleic-acid", f"c{nc}:2"],
                    ["CHEBI:26208", "LIPIDMAPS:FA0103"],
                )

    # Systematic methylene-interrupted PUFAs (C14..C22)
    for nc in (14, 15, 16, 17, 18, 19, 20, 22):
        for p1 in (3, 4, 5, 6, 7, 8, 9):
            if p1 + 4 < nc and under():
                col.add_smiles(
                    f"pufa_c{nc}_2_d{p1}_d{p1+3}_cis",
                    f"C{nc}:2 ({p1}Z,{p1+3}Z) Dienoic Fatty Acid",
                    fa_smiles(nc, double_bonds=[(p1, "Z"), (p1 + 3, "Z")]),
                    cat,
                    "Polyunsaturated Fatty Acids",
                    "sage_teal",
                    ["fatty-acid", "pufa", f"c{nc}:2"],
                    ["CHEBI:26208", "LIPIDMAPS:FA0103"],
                )
            if p1 + 7 < nc and under():
                col.add_smiles(
                    f"pufa_c{nc}_3_d{p1}_d{p1+3}_d{p1+6}_cis",
                    f"C{nc}:3 ({p1}Z,{p1+3}Z,{p1+6}Z) Trienoic Fatty Acid",
                    fa_smiles(nc, double_bonds=[(p1, "Z"), (p1 + 3, "Z"), (p1 + 6, "Z")]),
                    cat,
                    "Polyunsaturated Fatty Acids",
                    "sage_teal",
                    ["fatty-acid", "pufa", f"c{nc}:3"],
                    ["CHEBI:26208", "LIPIDMAPS:FA0103"],
                )

    # 1I. Fatty Alcohols, Fatty Aldehydes, FAMEs, FAEEs, Wax Esters
    for n in range(6, 25):
        if not under():
            break
        # Fatty alcohol
        col.add_smiles(
            f"falc_c{n}_0_{ALKYL_STEMS[n]}_alcohol",
            f"1-{ALKYL_STEMS[n].capitalize()} Alcohol (C{n}:0 Fatty Alcohol)",
            "O" + "C" * n,
            cat,
            "Fatty Alcohols",
            "sage_teal",
            ["fatty-alcohol", "lipid-alcohol", f"c{n}:0"],
            ["CHEBI:24026", "LIPIDMAPS:FA05"],
        )
        # Fatty aldehyde
        col.add_smiles(
            f"fald_c{n}_0",
            f"C{n}:0 Fatty Aldehyde ({FA_NAMES[n]} Aldehyde)",
            "O=C" + "C" * (n - 1),
            cat,
            "Fatty Aldehydes",
            "muted_ochre",
            ["fatty-aldehyde", "lipid-aldehyde", f"c{n}:0"],
            ["CHEBI:35746", "LIPIDMAPS:FA06"],
        )
        # FAME (methyl ester)
        col.add_smiles(
            f"fame_c{n}_0",
            f"Methyl {FA_NAMES[n]} Ester (C{n}:0 FAME)",
            fa_smiles(n, head="COC(=O)"),
            cat,
            "Fatty Acid Esters",
            "slate_blue",
            ["fame", "fatty-acid-methyl-ester", f"c{n}:0"],
            ["CHEBI:4986", "LIPIDMAPS:FA0701"],
        )
        # FAEE (ethyl ester)
        col.add_smiles(
            f"faee_c{n}_0",
            f"Ethyl {FA_NAMES[n]} Ester (C{n}:0 FAEE)",
            fa_smiles(n, head="CCOC(=O)"),
            cat,
            "Fatty Acid Esters",
            "slate_blue",
            ["faee", "fatty-acid-ethyl-ester", f"c{n}:0"],
            ["CHEBI:24029", "LIPIDMAPS:FA0701"],
        )

    # Unsaturated fatty alcohols, aldehydes, FAMEs, FAEEs + 4-HNE / 4-HHE / 4-ONE
    unsat_specs = [
        ("palmitoleyl", 16, [(9, "Z")]),
        ("oleyl", 18, [(9, "Z")]),
        ("elaidyl", 18, [(9, "E")]),
        ("vaccenyl", 18, [(11, "Z")]),
        ("linoleyl", 18, [(9, "Z"), (12, "Z")]),
        ("linolenyl", 18, [(9, "Z"), (12, "Z"), (15, "Z")]),
        ("gondoyl", 20, [(11, "Z")]),
        ("arachidonyl", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        ("eicosapentaenyl", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")]),
        ("erucyl", 22, [(13, "Z")]),
        ("docosahexaenyl", 22, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        ("nervonyl", 24, [(15, "Z")]),
    ]
    for uname, nc, dbs in unsat_specs:
        if not under():
            break
        col.add_smiles(
            f"falc_{uname}_alcohol", f"{uname.capitalize()} Alcohol",
            fa_smiles(nc, double_bonds=dbs, head="OC"), cat, "Fatty Alcohols", "sage_teal",
            ["fatty-alcohol", "unsaturated-fatty-alcohol"], ["CHEBI:24026", "LIPIDMAPS:FA05"],
        )
        col.add_smiles(
            f"fald_{uname}_aldehyde", f"{uname.capitalize()} Aldehyde",
            fa_smiles(nc, double_bonds=dbs, head="O=C"), cat, "Fatty Aldehydes", "muted_ochre",
            ["fatty-aldehyde", "unsaturated-fatty-aldehyde"], ["CHEBI:35746", "LIPIDMAPS:FA06"],
        )
        col.add_smiles(
            f"fame_{uname}", f"Methyl {uname.capitalize()}ate (FAME)",
            fa_smiles(nc, double_bonds=dbs, head="COC(=O)"), cat, "Fatty Acid Esters", "slate_blue",
            ["fame", "unsaturated-fame"], ["CHEBI:4986", "LIPIDMAPS:FA0701"],
        )
        col.add_smiles(
            f"faee_{uname}", f"Ethyl {uname.capitalize()}ate (FAEE)",
            fa_smiles(nc, double_bonds=dbs, head="CCOC(=O)"), cat, "Fatty Acid Esters", "slate_blue",
            ["faee", "unsaturated-faee"], ["CHEBI:24029", "LIPIDMAPS:FA0701"],
        )

    # Reactive lipid peroxidation aldehydes (4-HNE, 4-HHE, 4-ONE, 2-hexenal, etc.)
    perox_aldehydes = [
        ("4_hne", "4-Hydroxy-2E-nonenal (4-HNE)", "CCCCCC(O)/C=C/C=O"),
        ("4_hhe", "4-Hydroxy-2E-hexenal (4-HHE)", "CCC(O)/C=C/C=O"),
        ("4_one", "4-Oxo-2E-nonenal (4-ONE)", "CCCCCC(=O)/C=C/C=O"),
        ("4_ohe", "4-Oxo-2E-hexenal (4-OHE)", "CCC(=O)/C=C/C=O"),
        ("4_hdde", "4-Hydroxy-2E,6Z-dodecadienal (4-HDDE)", "CCCCC/C=C\\CC(O)/C=C/C=O"),
        ("2e_hexenal", "2E-Hexenal", "CCC/C=C/C=O"),
        ("2e_nonenal", "2E-Nonenal", "CCCCCC/C=C/C=O"),
        ("2e_4e_decadienal", "2E,4E-Decadienal", "CCCCC/C=C/C=C/C=O"),
        ("2e_4e_heptadienal", "2E,4E-Heptadienal", "CC/C=C/C=C/C=O"),
        ("hexadecenal_2e", "2E-Hexadecenal (S1P Lyase Product)", "CCCCCCCCCCCCC/C=C/C=O"),
    ]
    for suf, title, smi in perox_aldehydes:
        if not under():
            break
        col.add_smiles(
            f"fald_{suf}", title, smi, cat, "Lipid Peroxidation Aldehydes", "terracotta",
            ["fatty-aldehyde", "lipid-peroxidation", "oxidative-stress"], ["CHEBI:35746", "LIPIDMAPS:FA06"],
        )

    # Wax esters (C8..C18 acyl x C8..C16 alkyl)
    for na in (8, 10, 12, 14, 16, 18):
        for nb in (6, 8, 10, 12, 14, 16):
            if not under():
                break
            col.add_smiles(
                f"wax_{ALKYL_STEMS[nb]}_{ACYL_STEMS[na]}",
                f"{ALKYL_STEMS[nb].capitalize()} {FA_NAMES[na]}ate (Wax Ester C{na}:0/C{nb}:0)",
                "C" * nb + "OC(=O)" + "C" * (na - 1),
                cat,
                "Wax Esters",
                "muted_ochre",
                ["wax-ester", "fatty-ester", f"c{na}:0"],
                ["CHEBI:10036", "LIPIDMAPS:FA0701"],
            )

    # 1J. Fatty Amides, Endocannabinoids (NAEs, 2-AG), N-Acyl Amino Acids & Acylcarnitines
    # Primary fatty amides
    for n in range(6, 25):
        if not under():
            break
        col.add_smiles(
            f"famide_c{n}_0",
            f"{FA_NAMES[n]}amide (C{n}:0 Primary Fatty Amide)",
            fa_smiles(n, head="NC(=O)"),
            cat,
            "Fatty Amides",
            "slate_blue",
            ["fatty-amide", "primary-amide", f"c{n}:0"],
            ["CHEBI:29348", "LIPIDMAPS:FA0801"],
        )
    for uname, nc, dbs in unsat_specs:
        if not under():
            break
        col.add_smiles(
            f"famide_{uname}", f"{uname.capitalize()}amide",
            fa_smiles(nc, double_bonds=dbs, head="NC(=O)"), cat, "Fatty Amides", "slate_blue",
            ["fatty-amide", "unsaturated-amide"], ["CHEBI:29348", "LIPIDMAPS:FA0801"],
        )

    # N-Acylethanolamines (NAEs: PEA, OEA, SEA, AEA, DHEA, etc.)
    for n in range(6, 23):
        if not under():
            break
        special = {16: " (PEA)", 18: " (SEA)"}.get(n, "")
        col.add_smiles(
            f"nae_c{n}_0",
            f"N-{ACYL_STEMS[n].capitalize()}ethanolamine{special}",
            fa_smiles(n, head="OCCNC(=O)"),
            cat,
            "Endocannabinoids & N-Acylethanolamines",
            "dusty_plum",
            ["endocannabinoid", "n-acylethanolamine", "fatty-amide", f"c{n}:0"],
            ["CHEBI:64039", "LIPIDMAPS:FA0804"],
        )
    for uname, nc, dbs in unsat_specs:
        if not under():
            break
        special = {
            "oleyl": " (OEA)",
            "linoleyl": " (LEA)",
            "arachidonyl": " (Anandamide, AEA)",
            "docosahexaenyl": " (Synaptamide, DHEA)",
            "eicosapentaenyl": " (EPEA)",
        }.get(uname, "")
        col.add_smiles(
            f"nae_{uname}",
            f"N-{uname.capitalize()}ethanolamine{special}",
            fa_smiles(nc, double_bonds=dbs, head="OCCNC(=O)"),
            cat,
            "Endocannabinoids & N-Acylethanolamines",
            "dusty_plum",
            ["endocannabinoid", "n-acylethanolamine", "signaling-lipid"],
            ["CHEBI:64039", "LIPIDMAPS:FA0804"],
        )

    # N-Acyl amino acids & neurotransmitters (Glycine, Taurine, Alanine, Serine, GABA, Dopamine, Serotonin)
    conjugate_heads = [
        ("glycine", "Glycine", "OC(=O)CNC(=O)", "slate_blue"),
        ("taurine", "Taurine", "OS(=O)(=O)CCNC(=O)", "muted_ochre"),
        ("alanine", "Alanine", "OC(=O)C(C)NC(=O)", "sage_teal"),
        ("serine", "Serine", "OC(=O)C(CO)NC(=O)", "terracotta"),
        ("gaba", "GABA", "OC(=O)CCCNC(=O)", "dusty_plum"),
        ("dopamine", "Dopamine", "Oc1ccc(CCNC(=O)", "dusty_plum"),  # handled specially below
        ("serotonin", "Serotonin", "Oc1ccc2[nH]cc(CCNC(=O)", "dusty_plum"),  # handled specially below
    ]
    for head_key, head_label, head_smi, pal in conjugate_heads:
        for n in (8, 10, 12, 14, 16, 18, 20, 22):
            if not under():
                break
            chain = build_acyl_chain_smiles(n)
            if head_key == "dopamine":
                smi = f"Oc1ccc(CCNC(=O){chain})cc1O"
            elif head_key == "serotonin":
                smi = f"Oc1ccc2[nH]cc(CCNC(=O){chain})c2c1"
            else:
                smi = head_smi + chain
            col.add_smiles(
                f"nacyl_{head_key}_c{n}_0",
                f"N-{ACYL_STEMS[n].capitalize()}-{head_label}",
                smi,
                cat,
                "N-Acyl Amino Acids & Neurotransmitters",
                pal,
                ["n-acyl-amide", f"n-acyl-{head_key}", "signaling-lipid"],
                ["CHEBI:51569", "LIPIDMAPS:FA0802"],
            )
        for uname, nc, dbs in unsat_specs[:8]:
            if not under():
                break
            chain = build_acyl_chain_smiles(nc, double_bonds=dbs)
            if head_key == "dopamine":
                smi = f"Oc1ccc(CCNC(=O){chain})cc1O"
            elif head_key == "serotonin":
                smi = f"Oc1ccc2[nH]cc(CCNC(=O){chain})c2c1"
            else:
                smi = head_smi + chain
            col.add_smiles(
                f"nacyl_{head_key}_{uname}",
                f"N-{uname.capitalize()}-{head_label}",
                smi,
                cat,
                "N-Acyl Amino Acids & Neurotransmitters",
                pal,
                ["n-acyl-amide", f"n-acyl-{head_key}", "endocannabinoid-like"],
                ["CHEBI:51569", "LIPIDMAPS:FA0802"],
            )

    # Acylcarnitines (C2..C22 sat + unsat + 3-OH)
    for n in (2, 3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22):
        if not under():
            break
        stem = {2: "acetyl", 3: "propionyl"}.get(n, ACYL_STEMS.get(n, f"c{n}"))
        chain = "C" * (n - 1)
        smi = f"C[N+](C)(C)CC(CC(=O)[O-])OC(=O){chain}"
        col.add_smiles(
            f"acylcarnitine_c{n}_0_{stem}",
            f"{stem.capitalize()}carnitine (C{n}:0 Acylcarnitine)",
            smi,
            cat,
            "Acylcarnitines",
            "slate_blue",
            ["acylcarnitine", "beta-oxidation", "mitochondria", f"c{n}:0"],
            ["CHEBI:73024", "LIPIDMAPS:FA0707"],
        )
    for uname, nc, dbs in unsat_specs[:8]:
        if not under():
            break
        chain = build_acyl_chain_smiles(nc, double_bonds=dbs)
        col.add_smiles(
            f"acylcarnitine_{uname}",
            f"{uname.capitalize()}carnitine",
            f"C[N+](C)(C)CC(CC(=O)[O-])OC(=O){chain}",
            cat,
            "Acylcarnitines",
            "slate_blue",
            ["acylcarnitine", "beta-oxidation", "unsaturated-acylcarnitine"],
            ["CHEBI:73024", "LIPIDMAPS:FA0707"],
        )
    for n in (4, 6, 8, 10, 12, 14, 16, 18):
        if not under():
            break
        chain = build_acyl_chain_smiles(n, substituents={3: "(O)"})
        col.add_smiles(
            f"acylcarnitine_3oh_c{n}_0",
            f"3-Hydroxy-{ACYL_STEMS[n]}carnitine (C{n}:0-OH)",
            f"C[N+](C)(C)CC(CC(=O)[O-])OC(=O){chain}",
            cat,
            "Acylcarnitines",
            "terracotta",
            ["acylcarnitine", "hydroxy-acylcarnitine", "beta-oxidation"],
            ["CHEBI:73024", "LIPIDMAPS:FA0707"],
        )

    # Fatty acyl-SNAC thioesters (acyl-CoA surrogates)
    for n in range(4, 21, 2):
        if not under():
            break
        col.add_smiles(
            f"acyl_snac_c{n}_0",
            f"S-{ACYL_STEMS[n].capitalize()}-N-acetylcysteamine (Acyl-Thioester C{n}:0)",
            fa_smiles(n, head="CC(=O)NCCSC(=O)"),
            cat,
            "Acyl Thioesters",
            "muted_ochre",
            ["acyl-thioester", "fatty-acyl-coa-analog", f"c{n}:0"],
            ["CHEBI:37554", "LIPIDMAPS:FA0705"],
        )

    # Fatty acid propyl, isopropyl, and butyl esters (C6..C22 + key unsaturates)
    for esuf, ename, ehead in [
        ("fape", "Propyl", "CCCOC(=O)"),
        ("faie", "Isopropyl", "CC(C)OC(=O)"),
        ("fabe", "Butyl", "CCCCOC(=O)"),
    ]:
        for n in range(6, 23):
            if not under():
                break
            col.add_smiles(
                f"{esuf}_c{n}_0",
                f"{ename} {FA_NAMES[n]}ate (C{n}:0 Fatty Ester)",
                fa_smiles(n, head=ehead),
                cat,
                "Fatty Acid Esters",
                "slate_blue",
                ["fatty-acid-ester", f"{ename.lower()}-ester", f"c{n}:0"],
                ["CHEBI:35748", "LIPIDMAPS:FA0701"],
            )
        for uname, nc, dbs in unsat_specs[:8]:
            if not under():
                break
            col.add_smiles(
                f"{esuf}_{uname}",
                f"{ename} {uname.capitalize()}ate",
                fa_smiles(nc, double_bonds=dbs, head=ehead),
                cat,
                "Fatty Acid Esters",
                "slate_blue",
                ["fatty-acid-ester", f"{ename.lower()}-ester"],
                ["CHEBI:35748", "LIPIDMAPS:FA0701"],
            )

    # Additional N-Acyl amino acids (Valine, Leucine, Phenylalanine, Tyrosine, Glutamine, Histamine)
    extra_aa_heads = [
        ("valine", "Valine", "OC(=O)C(C(C)C)NC(=O)", "sage_teal"),
        ("leucine", "Leucine", "OC(=O)C(CC(C)C)NC(=O)", "sage_teal"),
        ("phenylalanine", "Phenylalanine", "OC(=O)C(Cc1ccccc1)NC(=O)", "slate_blue"),
        ("tyrosine", "Tyrosine", "OC(=O)C(Cc1ccc(O)cc1)NC(=O)", "terracotta"),
        ("glutamine", "Glutamine", "NC(=O)CCC(C(=O)O)NC(=O)", "dusty_plum"),
        ("proline", "Proline", "OC(=O)C1CCCN1C(=O)", "muted_ochre"),
    ]
    for head_key, head_label, head_smi, pal in extra_aa_heads:
        for n in (6, 8, 10, 12, 14, 16, 18, 20):
            if not under():
                break
            col.add_smiles(
                f"nacyl_{head_key}_c{n}_0",
                f"N-{ACYL_STEMS[n].capitalize()}-{head_label}",
                head_smi + build_acyl_chain_smiles(n),
                cat,
                "N-Acyl Amino Acids & Neurotransmitters",
                pal,
                ["n-acyl-amide", f"n-acyl-{head_key}", "signaling-lipid"],
                ["CHEBI:51569", "LIPIDMAPS:FA0802"],
            )

    return len(col.records) - start


# ---------------------------------------------------------------------------
# PILLAR 2: Glycerophospholipids, Sphingolipids & Glycerolipids (~2,000 icons)
# ---------------------------------------------------------------------------

def generate_pillar_2_phospholipids_sphingolipids(col: ShardCollector, budget: int = 2000) -> int:
    start = len(col.records)
    cat_mem = "receptors-membranes"
    cat_mol = "proteins-molecules"

    def under() -> bool:
        return (len(col.records) - start) < budget and not col.full()

    # 2A. Textbook Hairpin Glycerophospholipids, Sphingolipids, Ceramides & TAGs via chem_kit.lipid_bilayer_molecule
    # Remember: sn1_carbons & sn2_carbons MUST be <= 16 (and <= 14 for TAG) so visual geometry is strictly unique!
    headgroup_meta: List[Tuple[str, str, str, str, str]] = [
        ("PC", "Phosphatidylcholine", "Glycerophosphocholines", "slate_blue", "LIPIDMAPS:GP0101"),
        ("PE", "Phosphatidylethanolamine", "Glycerophosphoethanolamines", "sage_teal", "LIPIDMAPS:GP0201"),
        ("PS", "Phosphatidylserine", "Glycerophosphoserines", "terracotta", "LIPIDMAPS:GP0301"),
        ("PI", "Phosphatidylinositol", "Glycerophosphoinositols", "dusty_plum", "LIPIDMAPS:GP0601"),
        ("PIP", "Phosphatidylinositol Monophosphate (PIP)", "Phosphoinositides", "dusty_plum", "LIPIDMAPS:GP0701"),
        ("PIP2", "Phosphatidylinositol 4,5-Bisphosphate (PIP2)", "Phosphoinositides", "dusty_plum", "LIPIDMAPS:GP0801"),
        ("PIP3", "Phosphatidylinositol 3,4,5-Trisphosphate (PIP3)", "Phosphoinositides", "terracotta", "LIPIDMAPS:GP0901"),
        ("PA", "Phosphatidic Acid", "Glycerophosphates", "muted_ochre", "LIPIDMAPS:GP1001"),
        ("PG", "Phosphatidylglycerol", "Glycerophosphoglycerols", "sage_teal", "LIPIDMAPS:GP0401"),
        ("SM", "Sphingomyelin", "Sphingomyelins", "slate_blue", "LIPIDMAPS:SP0301"),
        ("CER", "Ceramide", "Ceramides", "terracotta", "LIPIDMAPS:SP0201"),
    ]

    # Chain descriptors (carbons <= 16, cis_positions)
    sn1_pool: List[Tuple[int, Tuple[int, ...], str]] = [
        (8, (), "8_0"),
        (10, (), "10_0"),
        (12, (), "12_0"),
        (14, (), "14_0"),
        (15, (), "15_0"),
        (16, (), "16_0"),
        (14, (9,), "14_1_9z"),
        (16, (7,), "16_1_7z"),
        (16, (9,), "16_1_9z"),
        (16, (6,), "16_1_6z"),
    ]
    sn2_pool: List[Tuple[int, Tuple[int, ...], str]] = [
        (8, (), "8_0"),
        (10, (), "10_0"),
        (12, (), "12_0"),
        (14, (), "14_0"),
        (16, (), "16_0"),
        (12, (6,), "12_1_6z"),
        (14, (9,), "14_1_9z"),
        (16, (9,), "16_1_9z"),
        (16, (7,), "16_1_7z"),
        (16, (9, 12), "16_2_9z_12z"),
        (16, (7, 10, 13), "16_3_7z_10z_13z"),
        (16, (4, 7, 10, 13), "16_4_4z_7z_10z_13z"),
    ]

    for hg, hg_full, coll, pal, lm_id in headgroup_meta:
        for c1, cis1, lbl1 in sn1_pool:
            for c2, cis2, lbl2 in sn2_pool:
                if not under():
                    break
                fmt1 = f"{c1}:{len(cis1)}" + (f"({','.join(f'{p}Z' for p in cis1)})" if cis1 else "")
                fmt2 = f"{c2}:{len(cis2)}" + (f"({','.join(f'{p}Z' for p in cis2)})" if cis2 else "")
                if hg in ("SM", "CER"):
                    title = f"{hg_full} {hg}(d{fmt1}/{fmt2})"
                else:
                    title = f"{hg_full} {hg}({fmt1}/{fmt2})"
                col.add_hairpin(
                    f"hp_{hg.lower()}_{lbl1}_{lbl2}",
                    title,
                    c1,
                    cis1,
                    c2,
                    cis2,
                    hg,
                    cat_mem,
                    coll,
                    pal,
                    ["membrane-lipid", hg.lower(), coll.lower().replace(" ", "-"), "hairpin-lipid"],
                    ["CHEBI:37739" if hg not in ("SM", "CER") else "CHEBI:26739", lm_id],
                )

    # Hairpin Triacylglycerols (TAGs) via lipid_bilayer_molecule (sn1 <= 14 so sn3 matches uniquely!)
    tag_sn1_pool = [(6, (), "6_0"), (8, (), "8_0"), (10, (), "10_0"), (12, (), "12_0"), (14, (), "14_0"), (12, (6,), "12_1_6z"), (14, (9,), "14_1_9z")]
    tag_sn2_pool = [
        (6, (), "6_0"), (8, (), "8_0"), (10, (), "10_0"), (12, (), "12_0"), (14, (), "14_0"), (16, (), "16_0"),
        (12, (6,), "12_1_6z"), (14, (9,), "14_1_9z"), (16, (9,), "16_1_9z"), (16, (9, 12), "16_2_9z_12z"),
        (16, (7, 10, 13), "16_3_7z_10z_13z"), (16, (4, 7, 10, 13), "16_4_4z_7z_10z_13z"),
    ]
    for c1, cis1, lbl1 in tag_sn1_pool:
        for c2, cis2, lbl2 in tag_sn2_pool:
            if not under():
                break
            fmt1 = f"{c1}:{len(cis1)}"
            fmt2 = f"{c2}:{len(cis2)}"
            col.add_hairpin(
                f"hp_tag_{lbl1}_{lbl2}_{c1}_0",
                f"Triacylglycerol TAG({fmt1}/{fmt2}/{c1}:0)",
                c1,
                cis1,
                c2,
                cis2,
                "TAG",
                cat_mol,
                "Triacylglycerols",
                "muted_ochre",
                ["triacylglycerol", "triglyceride", "neutral-lipid", "storage-lipid"],
                ["CHEBI:17855", "LIPIDMAPS:GL0301"],
            )

    # 2B. Lyso-Phospholipids via SMILES (LPC, LPE, LPA, LPS, LPI, LPG — C8:0..C24:1 + PUFAs)
    lyso_heads = [
        ("lpc", "Lyso-Phosphatidylcholine (LPC)", "C[N+](C)(C)CCOP(=O)([O-])OCC(O)COC(=O)", "slate_blue", "LIPIDMAPS:GP0105"),
        ("lpe", "Lyso-Phosphatidylethanolamine (LPE)", "[NH3+]CCOP(=O)([O-])OCC(O)COC(=O)", "sage_teal", "LIPIDMAPS:GP0205"),
        ("lpa", "Lyso-Phosphatidic Acid (LPA)", "OP(=O)(O)OCC(O)COC(=O)", "muted_ochre", "LIPIDMAPS:GP1005"),
        ("lps", "Lyso-Phosphatidylserine (LPS)", "NC(C(=O)O)COP(=O)(O)OCC(O)COC(=O)", "terracotta", "LIPIDMAPS:GP0305"),
        ("lpi", "Lyso-Phosphatidylinositol (LPI)", "OC1C(O)C(O)C(O)C(O)C1OP(=O)(O)OCC(O)COC(=O)", "dusty_plum", "LIPIDMAPS:GP0605"),
        ("lpg", "Lyso-Phosphatidylglycerol (LPG)", "OCC(O)COP(=O)(O)OCC(O)COC(=O)", "sage_teal", "LIPIDMAPS:GP0405"),
    ]
    lyso_chains: List[Tuple[str, str, str]] = []
    for n in (8, 10, 12, 14, 15, 16, 17, 18, 20, 22, 24):
        lyso_chains.append((f"{n}_0", f"{n}:0", build_acyl_chain_smiles(n)))
    for cname, nc, dbs in [
        ("14_1", 14, [(9, "Z")]), ("16_1", 16, [(9, "Z")]), ("18_1", 18, [(9, "Z")]),
        ("18_1_11z", 18, [(11, "Z")]), ("18_2", 18, [(9, "Z"), (12, "Z")]),
        ("18_3_n3", 18, [(9, "Z"), (12, "Z"), (15, "Z")]), ("20_1", 20, [(11, "Z")]),
        ("20_3", 20, [(8, "Z"), (11, "Z"), (14, "Z")]),
        ("20_4", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        ("20_5", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")]),
        ("22_4", 22, [(7, "Z"), (10, "Z"), (13, "Z"), (16, "Z")]),
        ("22_5", 22, [(7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        ("22_6", 22, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        ("24_1", 24, [(15, "Z")]),
    ]:
        lyso_chains.append((cname, cname.replace("_", ":"), build_acyl_chain_smiles(nc, double_bonds=dbs)))

    for lkey, ltitle, lhead, pal, lm_id in lyso_heads:
        for csuf, clbl, csmi in lyso_chains:
            if not under():
                break
            col.add_smiles(
                f"{lkey}_{csuf}",
                f"{ltitle} {lkey.upper()}({clbl})",
                lhead + csmi,
                cat_mem,
                "Lyso-Phospholipids",
                pal,
                ["lyso-phospholipid", lkey, "membrane-lipid", "signaling-lipid"],
                ["CHEBI:25094", lm_id],
            )

    # 2C. Plasmalogens (1-(1Z-alkenyl)-2-acyl) & Ether Lipids / PAF (1-O-alkyl-2-acyl)
    ether_heads = [
        ("pc_o", "Alkyl-Ether PC", "C[N+](C)(C)CCOP(=O)([O-])OC", "slate_blue", "LIPIDMAPS:GP0102"),
        ("pe_o", "Alkyl-Ether PE", "[NH3+]CCOP(=O)([O-])OC", "sage_teal", "LIPIDMAPS:GP0202"),
        ("pa_o", "Alkyl-Ether PA", "OP(=O)(O)OC", "muted_ochre", "LIPIDMAPS:GP1002"),
    ]
    # PAF (Platelet-Activating Factor) & Lyso-PAF + short-sn2 ether lipids + plasmalogens
    for n1 in (12, 14, 16, 18, 20):
        for n2_lbl, n2_smi in [("2_0", "C"), ("4_0", "CCC"), ("6_0", "CCCCC"), ("8_0", "CCCCCCC"), ("12_0", "CCCCCCCCCCC"), ("16_0", "CCCCCCCCCCCCCCC")]:
            for ekey, etitle, ehead, pal, lm_id in ether_heads:
                if not under():
                    break
                paf_note = " (PAF)" if (ekey == "pc_o" and n1 in (16, 18) and n2_lbl == "2_0") else ""
                # Alkyl ether: head + C(OC(=O)sn2)CO + C*n1
                smi_ether = f"{ehead}C(OC(=O){n2_smi})CO{'C'*n1}"
                col.add_smiles(
                    f"ether_{ekey}_{n1}_0_{n2_lbl}",
                    f"{etitle} O-{n1}:0/{n2_lbl.replace('_', ':')}{paf_note}",
                    smi_ether,
                    cat_mem,
                    "Ether Lipids & PAF",
                    pal,
                    ["ether-lipid", "platelet-activating-factor" if paf_note else "alkyl-phospholipid", "membrane-lipid"],
                    ["CHEBI:36702", lm_id],
                )
                # Plasmalogen (vinyl ether 1Z-alkenyl): head + C(OC(=O)sn2)CO/C=C\ + C*(n1-2)
                if ekey in ("pc_o", "pe_o") and n2_lbl in ("2_0", "8_0", "12_0", "16_0") and under():
                    pkey = ekey.replace("_o", "_p")
                    smi_plasm = f"{ehead}C(OC(=O){n2_smi})CO/C=C\\{'C'*(n1-2)}"
                    col.add_smiles(
                        f"plasmalogen_{pkey}_{n1}_0_{n2_lbl}",
                        f"Plasmalogen {pkey.upper().replace('_', '-')}({n1}:0/{n2_lbl.replace('_', ':')})",
                        smi_plasm,
                        cat_mem,
                        "Plasmalogens",
                        "dusty_plum" if pkey == "pc_p" else "sage_teal",
                        ["plasmalogen", "vinyl-ether-lipid", "membrane-lipid", "myelin"],
                        ["CHEBI:17336", "LIPIDMAPS:GP0103" if pkey == "pc_p" else "LIPIDMAPS:GP0203"],
                    )

    # 2D. Sphingoid Bases, S1P, Dihydrosphingosine, Phytosphingosine, Ceramides, Dihydroceramides & C1P via SMILES
    for nb in (14, 15, 16, 17, 18, 19, 20, 22):
        if not under():
            break
        tail = "C" * (nb - 5)
        # Sphingosine (dNb:1, 4E)
        col.add_smiles(
            f"sphingosine_d{nb}_1",
            f"Sphingosine (d{nb}:1, 4E)",
            f"OCC(N)C(O)/C=C/{tail}",
            cat_mem,
            "Sphingoid Bases",
            "dusty_plum",
            ["sphingolipid", "sphingosine", "sphingoid-base", f"d{nb}:1"],
            ["CHEBI:16393", "LIPIDMAPS:SP0101"],
        )
        # Sphinganine / Dihydrosphingosine (dNb:0)
        col.add_smiles(
            f"sphinganine_d{nb}_0",
            f"Sphinganine (Dihydrosphingosine, d{nb}:0)",
            f"OCC(N)C(O)CC{tail}",
            cat_mem,
            "Sphingoid Bases",
            "dusty_plum",
            ["sphingolipid", "sphinganine", "sphingoid-base", f"d{nb}:0"],
            ["CHEBI:16566", "LIPIDMAPS:SP0102"],
        )
        # Phytosphingosine (tNb:0, 4-OH)
        col.add_smiles(
            f"phytosphingosine_t{nb}_0",
            f"Phytosphingosine (t{nb}:0)",
            f"OCC(N)C(O)C(O)C{tail}",
            cat_mem,
            "Sphingoid Bases",
            "sage_teal",
            ["sphingolipid", "phytosphingosine", "sphingoid-base", f"t{nb}:0"],
            ["CHEBI:46961", "LIPIDMAPS:SP0103"],
        )
        # Sphingosine-1-Phosphate (S1P)
        col.add_smiles(
            f"s1p_d{nb}_1",
            f"Sphingosine-1-Phosphate (S1P d{nb}:1)",
            f"OP(=O)(O)OCC(N)C(O)/C=C/{tail}",
            cat_mem,
            "Sphingoid Base Phosphates",
            "terracotta",
            ["sphingolipid", "s1p", "sphingosine-1-phosphate", "signaling-lipid"],
            ["CHEBI:16651", "LIPIDMAPS:SP0105"],
        )
        # Dihydrosphingosine-1-Phosphate (dhS1P)
        col.add_smiles(
            f"dhs1p_d{nb}_0",
            f"Sphinganine-1-Phosphate (dhS1P d{nb}:0)",
            f"OP(=O)(O)OCC(N)C(O)CC{tail}",
            cat_mem,
            "Sphingoid Base Phosphates",
            "terracotta",
            ["sphingolipid", "dhs1p", "sphingoid-base-phosphate"],
            ["CHEBI:16651", "LIPIDMAPS:SP0105"],
        )
        # 1-Deoxysphingosine
        col.add_smiles(
            f"deoxysphingosine_m{nb}_1",
            f"1-Deoxysphingosine (m{nb}:1)",
            f"CC(N)C(O)/C=C/{tail}",
            cat_mem,
            "Sphingoid Bases",
            "lab_graphite",
            ["sphingolipid", "deoxysphingolipid", f"m{nb}:1"],
            ["CHEBI:84502", "LIPIDMAPS:SP0104"],
        )

    # Long-chain Ceramides (Cer d18:1 / C8:0..C26:1), Dihydroceramides, Phytoceramides & Ceramide-1-Phosphate (C1P)
    cer_acyls = [
        ("8_0", 8, ()), ("10_0", 10, ()), ("12_0", 12, ()), ("14_0", 14, ()),
        ("16_0", 16, ()), ("17_0", 17, ()), ("18_0", 18, ()), ("18_1", 18, [(9, "Z")]),
        ("20_0", 20, ()), ("20_4", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        ("22_0", 22, ()), ("22_1", 22, [(13, "Z")]),
        ("24_0", 24, ()), ("24_1", 24, [(15, "Z")]), ("26_0", 26, ()), ("26_1", 26, [(17, "Z")]),
    ]
    for albl, anc, adbs in cer_acyls:
        if not under():
            break
        achain = build_acyl_chain_smiles(anc, double_bonds=adbs)
        # Ceramide d18:1
        col.add_smiles(
            f"cer_smi_d18_1_{albl}",
            f"Ceramide Cer(d18:1/{albl.replace('_', ':')})",
            f"CCCCCCCCCCCCC/C=C/C(O)C(CO)NC(=O){achain}",
            cat_mem,
            "Ceramides",
            "terracotta",
            ["ceramide", "sphingolipid", "membrane-lipid", f"c{albl.replace('_', ':')}"],
            ["CHEBI:17761", "LIPIDMAPS:SP0201"],
        )
        # Dihydroceramide d18:0
        col.add_smiles(
            f"dhcer_smi_d18_0_{albl}",
            f"Dihydroceramide dhCer(d18:0/{albl.replace('_', ':')})",
            f"CCCCCCCCCCCCCCC(O)C(CO)NC(=O){achain}",
            cat_mem,
            "Dihydroceramides",
            "muted_ochre",
            ["dihydroceramide", "sphingolipid", "membrane-lipid"],
            ["CHEBI:52639", "LIPIDMAPS:SP0202"],
        )
        # Phytoceramide t18:0
        col.add_smiles(
            f"phytocer_smi_t18_0_{albl}",
            f"Phytoceramide PhytoCer(t18:0/{albl.replace('_', ':')})",
            f"CCCCCCCCCCCCCC(O)C(O)C(CO)NC(=O){achain}",
            cat_mem,
            "Phytoceramides",
            "sage_teal",
            ["phytoceramide", "sphingolipid", "skin-barrier"],
            ["CHEBI:67040", "LIPIDMAPS:SP0203"],
        )
        # Ceramide-1-Phosphate (C1P)
        col.add_smiles(
            f"c1p_d18_1_{albl}",
            f"Ceramide-1-Phosphate C1P(d18:1/{albl.replace('_', ':')})",
            f"CCCCCCCCCCCCC/C=C/C(O)C(COP(=O)(O)O)NC(=O){achain}",
            cat_mem,
            "Ceramide-1-Phosphates",
            "dusty_plum",
            ["ceramide-1-phosphate", "c1p", "sphingolipid", "signaling-lipid"],
            ["CHEBI:17761", "LIPIDMAPS:SP0205"],
        )
        # Glucosylceramide (GlcCer) for key acyl chains
        if albl in ("12_0", "14_0", "16_0", "18_0", "18_1", "20_0", "22_0", "24_0", "24_1"):
            col.add_smiles(
                f"glccer_d18_1_{albl}",
                f"Glucosylceramide GlcCer(d18:1/{albl.replace('_', ':')})",
                f"CCCCCCCCCCCCC/C=C/C(O)C(COC1OC(CO)C(O)C(O)C1O)NC(=O){achain}",
                cat_mem,
                "Glycosphingolipids",
                "slate_blue",
                ["glucosylceramide", "glycosphingolipid", "cerebroside"],
                ["CHEBI:36500", "LIPIDMAPS:SP0501"],
            )

    # 2E. Monoacylglycerols (1-MAG & 2-MAG) & Diacylglycerols (1,2-DAG & 1,3-DAG) via SMILES
    for csuf, clbl, csmi in lyso_chains:
        if not under():
            break
        # 1-MAG
        col.add_smiles(
            f"mag_1_{csuf}",
            f"1-Monoacylglycerol 1-MAG({clbl})",
            f"OCC(O)COC(=O){csmi}",
            cat_mol,
            "Monoacylglycerols",
            "muted_ochre",
            ["monoacylglycerol", "glycerolipid", "1-mag"],
            ["CHEBI:17408", "LIPIDMAPS:GL0101"],
        )
        # 2-MAG (includes 2-AG!)
        ag_note = " (2-Arachidonoylglycerol, 2-AG)" if csuf == "20_4" else ""
        col.add_smiles(
            f"mag_2_{csuf}",
            f"2-Monoacylglycerol 2-MAG({clbl}){ag_note}",
            f"OCC(CO)OC(=O){csmi}",
            cat_mol,
            "Monoacylglycerols",
            "dusty_plum" if csuf == "20_4" else "muted_ochre",
            ["monoacylglycerol", "2-mag", "endocannabinoid" if csuf == "20_4" else "glycerolipid"],
            ["CHEBI:17408", "LIPIDMAPS:GL0101"],
        )

    # 1,2-DAG & 1,3-DAG across physiological chain pairs
    dag_chains = [
        ("6_0", 6, ()), ("8_0", 8, ()), ("10_0", 10, ()), ("12_0", 12, ()),
        ("14_0", 14, ()), ("16_0", 16, ()), ("18_0", 18, ()),
        ("16_1", 16, [(9, "Z")]), ("18_1", 18, [(9, "Z")]),
        ("18_2", 18, [(9, "Z"), (12, "Z")]),
        ("20_4", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
    ]
    for i, (l1, n1, d1) in enumerate(dag_chains):
        c1s = build_acyl_chain_smiles(n1, double_bonds=d1)
        for j, (l2, n2, d2) in enumerate(dag_chains):
            if not under():
                break
            c2s = build_acyl_chain_smiles(n2, double_bonds=d2)
            # 1,2-DAG
            col.add_smiles(
                f"dag_1_2_{l1}_{l2}",
                f"1,2-Diacylglycerol DAG({l1.replace('_', ':')}/{l2.replace('_', ':')}/0:0)",
                f"OCC(OC(=O){c2s})COC(=O){c1s}",
                cat_mem,
                "Diacylglycerols",
                "muted_ochre",
                ["diacylglycerol", "dag", "second-messenger", "pkc-activator"],
                ["CHEBI:18035", "LIPIDMAPS:GL0201"],
            )
            # 1,3-DAG (symmetric or j >= i)
            if j >= i and under():
                col.add_smiles(
                    f"dag_1_3_{l1}_{l2}",
                    f"1,3-Diacylglycerol DAG({l1.replace('_', ':')}/0:0/{l2.replace('_', ':')})",
                    f"OC(COC(=O){c1s})COC(=O){c2s}",
                    cat_mol,
                    "Diacylglycerols",
                    "lab_graphite",
                    ["diacylglycerol", "1,3-dag", "glycerolipid"],
                    ["CHEBI:18035", "LIPIDMAPS:GL0201"],
                )

    return len(col.records) - start


# ---------------------------------------------------------------------------
# PILLAR 3: Eicosanoids, SPMs & Oxylipins (~700 icons)
# ---------------------------------------------------------------------------

def generate_pillar_3_eicosanoids_oxylipins(col: ShardCollector, budget: int = 700) -> int:
    start = len(col.records)
    cat = "proteins-molecules"

    def under() -> bool:
        return (len(col.records) - start) < budget and not col.full()

    # 3A. Prostaglandins (Series 1, 2, 3) & Derivatives (esters, ethanolamides, 15-keto, 13,14-dihydro, 20-OH)
    # Alpha chain (C1..C7) by series:
    # Series 1 (DGLA): CCCCCCC(=O)O (saturated C5-C6)
    # Series 2 (ARA):  C/C=C\CCCC(=O)O (5Z double bond)
    # Series 3 (EPA):  C/C=C\CCCC(=O)O (5Z double bond) + omega chain has 17Z double bond!
    alpha_chains = {
        1: "CCCCCCC(=O)O",
        2: "C/C=C\\CCCC(=O)O",
        3: "C/C=C\\CCCC(=O)O",
    }
    omega_chains = {
        1: "CCCCC(O)/C=C/",
        2: "CCCCC(O)/C=C/",
        3: "CC/C=C\\CC(O)/C=C/",
    }
    # Ring scaffolds attached as: omega + ring + alpha
    # C12 is left attachment, C8 is right attachment
    pg_rings = [
        ("pge", "PGE", "C1C(O)CC(=O)C1", "terracotta"),
        ("pgd", "PGD", "C1C(=O)CC(O)C1", "terracotta"),
        ("pgf", "PGF", "C1C(O)CC(O)C1", "slate_blue"),
        ("pga", "PGA", "C1C=CC(=O)C1", "muted_ochre"),
        ("pgb", "PGB", "C1=C(C(=O)CC1)", "muted_ochre"),
        ("pgc", "PGC", "C1C(=O)CC=C1", "muted_ochre"),
        ("pgj", "PGJ", "C1C(=O)C=CC1", "dusty_plum"),
        ("pgg", "PGG", "C12OOC(CC1)C2", "terracotta"),  # endoperoxide bridge
    ]

    for series in (1, 2, 3):
        a_ch = alpha_chains[series]
        o_ch = omega_chains[series]
        for rkey, rname, rcore, pal in pg_rings:
            if not under():
                break
            sfx = "alpha" if rkey == "pgf" else ""
            # Base prostaglandin
            smi = f"{o_ch}{rcore}{a_ch}"
            col.add_smiles(
                f"{rkey}{series}{sfx}",
                f"Prostaglandin {rname}{series}{sfx}",
                smi,
                cat,
                "Prostaglandins",
                pal,
                ["eicosanoid", "prostaglandin", "cox-pathway", f"{rkey}{series}"],
                ["CHEBI:26333", "LIPIDMAPS:FA0301"],
            )
            # 15-keto metabolite
            o_keto = o_ch.replace("(O)", "(=O)")
            col.add_smiles(
                f"15keto_{rkey}{series}{sfx}",
                f"15-Keto-{rname}{series}{sfx}",
                f"{o_keto}{rcore}{a_ch}",
                cat,
                "Prostaglandin Metabolites",
                pal,
                ["eicosanoid", "prostaglandin-metabolite", "15-keto"],
                ["CHEBI:26333", "LIPIDMAPS:FA0301"],
            )
            # 13,14-dihydro-15-keto metabolite
            o_dhk = o_keto.replace("/C=C/", "CC")
            col.add_smiles(
                f"13_14_dh_15keto_{rkey}{series}{sfx}",
                f"13,14-Dihydro-15-keto-{rname}{series}{sfx}",
                f"{o_dhk}{rcore}{a_ch}",
                cat,
                "Prostaglandin Metabolites",
                pal,
                ["eicosanoid", "prostaglandin-metabolite", "13,14-dihydro-15-keto"],
                ["CHEBI:26333", "LIPIDMAPS:FA0301"],
            )
            # 20-hydroxy metabolite
            o_20oh = "O" + o_ch
            col.add_smiles(
                f"20oh_{rkey}{series}{sfx}",
                f"20-Hydroxy-{rname}{series}{sfx}",
                f"{o_20oh}{rcore}{a_ch}",
                cat,
                "Prostaglandin Metabolites",
                pal,
                ["eicosanoid", "prostaglandin-metabolite", "20-hydroxy"],
                ["CHEBI:26333", "LIPIDMAPS:FA0301"],
            )
            # Methyl ester, ethyl ester, isopropyl ester, ethanolamide (prostamide)
            for dsuf, dlabel, repl in [
                ("me", "Methyl Ester", "(=O)OC"),
                ("et", "Ethyl Ester", "(=O)OCC"),
                ("ipr", "Isopropyl Ester", "(=O)OC(C)C"),
                ("ea", "Ethanolamide (Prostamide)", "(=O)NCCO"),
                ("gly", "Glycerol Ester", "(=O)OCC(O)CO"),
            ]:
                if not under():
                    break
                a_mod = a_ch.replace("(=O)O", repl)
                col.add_smiles(
                    f"{rkey}{series}{sfx}_{dsuf}",
                    f"{rname}{series}{sfx} {dlabel}",
                    f"{o_ch}{rcore}{a_mod}",
                    cat,
                    "Prostaglandin Derivatives",
                    pal,
                    ["eicosanoid", "prostaglandin", "prostamide" if dsuf == "ea" else "prostaglandin-ester"],
                    ["CHEBI:26333", "LIPIDMAPS:FA0301"],
                )

    # Special Prostaglandins, Prostacyclins (PGI2/PGI3), Thromboxanes (TXA2/TXB2), 15d-PGJ2
    special_eicos = [
        ("pgi2_prostacyclin", "Prostacyclin (PGI2)", "CCCCC(O)/C=C/C1C(O)CC2OC(=CCCCC(=O)O)CC12", "Prostacyclins", "sage_teal"),
        ("pgi3", "Prostaglandin I3 (PGI3)", "CC/C=C\\CC(O)/C=C/C1C(O)CC2OC(=CCCCC(=O)O)CC12", "Prostacyclins", "sage_teal"),
        ("6keto_pgf1a", "6-Keto-PGF1alpha (PGI2 Metabolite)", "CCCCC(O)/C=C/C1C(O)CC(O)C1CC(=O)CCCCC(=O)O", "Prostacyclins", "sage_teal"),
        ("15d_pgj2", "15-Deoxy-Delta12,14-PGJ2 (PPARgamma Agonist)", "CCCCC/C=C/C=C1/C(=O)C=CC1C/C=C\\CCCC(=O)O", "Prostaglandins", "dusty_plum"),
        ("delta12_pgj2", "Delta12-PGJ2", "CCCCC(O)C/C=C1\\C(=O)C=CC1C/C=C\\CCCC(=O)O", "Prostaglandins", "dusty_plum"),
        ("pgh2", "Prostaglandin H2 (PGH2)", "CCCCC(O)/C=C/C1C2CCC(C1C/C=C\\CCCC(=O)O)OO2", "Prostaglandins", "terracotta"),
        ("pgh1", "Prostaglandin H1 (PGH1)", "CCCCC(O)/C=C/C1C2CCC(C1CCCCCCC(=O)O)OO2", "Prostaglandins", "terracotta"),
        ("pgh3", "Prostaglandin H3 (PGH3)", "CC/C=C\\CC(O)/C=C/C1C2CCC(C1C/C=C\\CCCC(=O)O)OO2", "Prostaglandins", "terracotta"),
        ("txa2", "Thromboxane A2 (TXA2)", "CCCCC(O)/C=C/C1C2OC(CC1O2)C/C=C\\CCCC(=O)O", "Thromboxanes", "terracotta"),
        ("txa1", "Thromboxane A1 (TXA1)", "CCCCC(O)/C=C/C1C2OC(CC1O2)CCCCCCC(=O)O", "Thromboxanes", "terracotta"),
        ("txa3", "Thromboxane A3 (TXA3)", "CC/C=C\\CC(O)/C=C/C1C2OC(CC1O2)C/C=C\\CCCC(=O)O", "Thromboxanes", "terracotta"),
        ("txb2", "Thromboxane B2 (TXB2)", "CCCCC(O)/C=C/C1C(O)CC(O)OC1C/C=C\\CCCC(=O)O", "Thromboxanes", "terracotta"),
        ("txb1", "Thromboxane B1 (TXB1)", "CCCCC(O)/C=C/C1C(O)CC(O)OC1CCCCCCC(=O)O", "Thromboxanes", "terracotta"),
        ("txb3", "Thromboxane B3 (TXB3)", "CC/C=C\\CC(O)/C=C/C1C(O)CC(O)OC1C/C=C\\CCCC(=O)O", "Thromboxanes", "terracotta"),
        ("11dh_txb2", "11-Dehydro-Thromboxane B2", "CCCCC(O)/C=C/C1C(O)CC(=O)OC1C/C=C\\CCCC(=O)O", "Thromboxanes", "terracotta"),
        ("2_3_dinor_txb2", "2,3-Dinor-Thromboxane B2", "CCCCC(O)/C=C/C1C(O)CC(O)OC1C/C=C\\CC(=O)O", "Thromboxanes", "terracotta"),
        ("carbocyclic_txa2", "Carbocyclic Thromboxane A2", "CCCCC(O)/C=C/C1C2CC(CC1C2)C/C=C\\CCCC(=O)O", "Thromboxanes", "muted_ochre"),
        ("u46619_analog", "9,11-Methanoepoxy-PGH2 (TP Receptor Agonist)", "CCCCC(O)/C=C/C1C2CCC(C1C/C=C\\CCCC(=O)O)CO2", "Thromboxanes", "muted_ochre"),
    ]
    for suf, title, smi, coll, pal in special_eicos:
        if not under():
            break
        col.add_smiles(
            suf, title, smi, cat, coll, pal,
            ["eicosanoid", coll.lower().replace(" ", "-"), "cox-pathway"],
            ["CHEBI:23899", "LIPIDMAPS:FA0303" if "Thromboxane" in coll else "LIPIDMAPS:FA0301"],
        )

    # 3B. Leukotrienes, Eoxins, Hepoxilins & Trioxilins
    leukotrienes = [
        ("lta4", "Leukotriene A4 (LTA4)", "CCCCC/C=C\\C/C=C\\C=C\\C=C\\C1OC1CCCC(=O)O"),
        ("lta3", "Leukotriene A3 (LTA3)", "CCCCCCCC/C=C\\C=C\\C=C\\C1OC1CCCC(=O)O"),
        ("lta5", "Leukotriene A5 (LTA5)", "CC/C=C\\C/C=C\\C/C=C\\C=C\\C=C\\C1OC1CCCC(=O)O"),
        ("ltb4", "Leukotriene B4 (LTB4)", "CCCCC/C=C\\CC(O)/C=C/C=C/C=C\\C(O)CCCC(=O)O"),
        ("ltb3", "Leukotriene B3 (LTB3)", "CCCCCCCC(O)/C=C/C=C/C=C\\C(O)CCCC(=O)O"),
        ("ltb5", "Leukotriene B5 (LTB5)", "CC/C=C\\C/C=C\\CC(O)/C=C/C=C/C=C\\C(O)CCCC(=O)O"),
        ("20oh_ltb4", "20-Hydroxy-Leukotriene B4", "OCCCCCC/C=C\\CC(O)/C=C/C=C/C=C\\C(O)CCCC(=O)O"),
        ("20cooh_ltb4", "20-Carboxy-Leukotriene B4", "OC(=O)CCCCC/C=C\\CC(O)/C=C/C=C/C=C\\C(O)CCCC(=O)O"),
        ("12oxo_ltb4", "12-Oxo-Leukotriene B4", "CCCCC/C=C\\CC(=O)/C=C/C=C/C=C\\C(O)CCCC(=O)O"),
        ("6trans_ltb4", "6-trans-Leukotriene B4", "CCCCC/C=C\\CC(O)/C=C/C=C/C=C/C(O)CCCC(=O)O"),
        ("ltc4", "Leukotriene C4 (LTC4)", "CCCCC/C=C\\C/C=C\\C=C\\C=C\\C(SCC(NC(=O)CCC(N)C(=O)O)C(=O)NCC(=O)O)C(O)CCCC(=O)O"),
        ("ltd4", "Leukotriene D4 (LTD4)", "CCCCC/C=C\\C/C=C\\C=C\\C=C\\C(SCC(N)C(=O)NCC(=O)O)C(O)CCCC(=O)O"),
        ("lte4", "Leukotriene E4 (LTE4)", "CCCCC/C=C\\C/C=C\\C=C\\C=C\\C(SCC(N)C(=O)O)C(O)CCCC(=O)O"),
        ("ltf4", "Leukotriene F4 (LTF4)", "CCCCC/C=C\\C/C=C\\C=C\\C=C\\C(SCC(NC(=O)CCC(N)C(=O)O)C(=O)O)C(O)CCCC(=O)O"),
        ("n_acetyl_lte4", "N-Acetyl-Leukotriene E4", "CCCCC/C=C\\C/C=C\\C=C\\C=C\\C(SCC(NC(=O)C)C(=O)O)C(O)CCCC(=O)O"),
        ("exa4", "Eoxin A4 (14,15-LTA4)", "CCCCCC1OC1/C=C/C=C/C=C\\C/C=C\\CCCC(=O)O"),
        ("hxa3", "Hepoxilin A3 (8-OH-11,12-EpETE)", "CCCCC/C=C\\CC1OC1/C=C/C(O)C/C=C\\CCCC(=O)O"),
        ("hxb3", "Hepoxilin B3 (10-OH-11,12-EpETE)", "CCCCC/C=C\\CC1OC1C(O)/C=C/C=C\\CCCC(=O)O"),
        ("trxa3", "Trioxilin A3 (8,11,12-TriHETE)", "CCCCC/C=C\\CC(O)C(O)/C=C/C(O)C/C=C\\CCCC(=O)O"),
        ("trxb3", "Trioxilin B3 (10,11,12-TriHETE)", "CCCCC/C=C\\CC(O)C(O)C(O)/C=C/C=C\\CCCC(=O)O"),
    ]
    for suf, title, smi in leukotrienes:
        if not under():
            break
        col.add_smiles(
            f"lt_{suf}", title, smi, cat, "Leukotrienes & Hepoxilins", "dusty_plum",
            ["eicosanoid", "leukotriene", "lox-pathway", "inflammation"],
            ["CHEBI:25029", "LIPIDMAPS:FA0302"],
        )

    # 3C. HETEs, HpETEs, Oxo-ETEs (from ARA), HEPEs (from EPA), HDoHEs (from DHA), HODEs (from LA)
    # ARA (C20:4 5Z,8Z,11Z,14Z) hydroxylated/hydroperoxylated/oxo at lipoxygenase/CYP positions
    ara_pos = [
        (5, [(6, "E"), (8, "Z"), (11, "Z"), (14, "Z")]),
        (8, [(5, "Z"), (9, "E"), (11, "Z"), (14, "Z")]),
        (9, [(5, "Z"), (7, "E"), (11, "Z"), (14, "Z")]),
        (11, [(5, "Z"), (8, "Z"), (12, "E"), (14, "Z")]),
        (12, [(5, "Z"), (8, "Z"), (10, "E"), (14, "Z")]),
        (15, [(5, "Z"), (8, "Z"), (11, "Z"), (13, "E")]),
        (16, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        (17, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        (18, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        (19, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        (20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
    ]
    for pos, dbs in ara_pos:
        if not under():
            break
        sub_oh = "O" if pos == 20 else "(O)"
        sub_ooh = "OO" if pos == 20 else "(OO)"
        # HETE
        col.add_smiles(
            f"hete_{pos}", f"{pos}-HETE ({pos}-Hydroxyeicosatetraenoic Acid)",
            fa_smiles(20, double_bonds=dbs, substituents={pos: sub_oh}),
            cat, "HETEs & Oxylipins", "terracotta",
            ["eicosanoid", "hete", "oxylipin", "arachidonic-acid-metabolite"], ["CHEBI:63984", "LIPIDMAPS:FA0306"],
        )
        # HpETE
        col.add_smiles(
            f"hpete_{pos}", f"{pos}-HpETE ({pos}-Hydroperoxyeicosatetraenoic Acid)",
            fa_smiles(20, double_bonds=dbs, substituents={pos: sub_ooh}),
            cat, "HETEs & Oxylipins", "terracotta",
            ["eicosanoid", "hpete", "oxylipin", "lipoxygenase"], ["CHEBI:63984", "LIPIDMAPS:FA0306"],
        )
        # Oxo-ETE (for internal positions)
        if pos < 20:
            col.add_smiles(
                f"oxo_ete_{pos}", f"{pos}-Oxo-ETE ({pos}-Keto-eicosatetraenoic Acid)",
                fa_smiles(20, double_bonds=dbs, substituents={pos: "(=O)"}),
                cat, "HETEs & Oxylipins", "muted_ochre",
                ["eicosanoid", "oxo-ete", "oxylipin"], ["CHEBI:63984", "LIPIDMAPS:FA0306"],
            )
        # HETE methyl ester & ethanolamide
        col.add_smiles(
            f"hete_{pos}_me", f"{pos}-HETE Methyl Ester",
            fa_smiles(20, double_bonds=dbs, substituents={pos: sub_oh}, head="COC(=O)"),
            cat, "HETEs & Oxylipins", "terracotta",
            ["eicosanoid", "hete", "oxylipin"], ["CHEBI:63984", "LIPIDMAPS:FA0306"],
        )
        col.add_smiles(
            f"hete_{pos}_ea", f"{pos}-HETE Ethanolamide",
            fa_smiles(20, double_bonds=dbs, substituents={pos: sub_oh}, head="OCCNC(=O)"),
            cat, "HETEs & Oxylipins", "dusty_plum",
            ["eicosanoid", "hete", "endocannabinoid-metabolite"], ["CHEBI:63984", "LIPIDMAPS:FA0306"],
        )

    # HEPEs (from EPA C20:5) & HDoHEs (from DHA C22:6)
    epa_pos = [
        (5, [(6, "E"), (8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")]),
        (8, [(5, "Z"), (9, "E"), (11, "Z"), (14, "Z"), (17, "Z")]),
        (9, [(5, "Z"), (7, "E"), (11, "Z"), (14, "Z"), (17, "Z")]),
        (11, [(5, "Z"), (8, "Z"), (12, "E"), (14, "Z"), (17, "Z")]),
        (12, [(5, "Z"), (8, "Z"), (10, "E"), (14, "Z"), (17, "Z")]),
        (15, [(5, "Z"), (8, "Z"), (11, "Z"), (13, "E"), (17, "Z")]),
        (18, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z"), (16, "E")]),
        (19, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")]),
        (20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")]),
    ]
    for pos, dbs in epa_pos:
        if not under():
            break
        sub_oh = "O" if pos == 20 else "(O)"
        col.add_smiles(
            f"hepe_{pos}", f"{pos}-HEPE ({pos}-Hydroxyeicosapentaenoic Acid)",
            fa_smiles(20, double_bonds=dbs, substituents={pos: sub_oh}),
            cat, "Omega-3 Oxylipins (HEPEs & HDoHEs)", "sage_teal",
            ["oxylipin", "hepe", "omega-3", "epa-metabolite"], ["CHEBI:131863", "LIPIDMAPS:FA0306"],
        )
        if pos < 20:
            col.add_smiles(
                f"oxo_epe_{pos}", f"{pos}-Oxo-EPE",
                fa_smiles(20, double_bonds=dbs, substituents={pos: "(=O)"}),
                cat, "Omega-3 Oxylipins (HEPEs & HDoHEs)", "sage_teal",
                ["oxylipin", "oxo-epe", "omega-3"], ["CHEBI:131863", "LIPIDMAPS:FA0306"],
            )

    dha_pos = [
        (4, [(5, "E"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        (7, [(4, "Z"), (8, "E"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        (8, [(4, "Z"), (6, "E"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        (10, [(4, "Z"), (7, "Z"), (11, "E"), (13, "Z"), (16, "Z"), (19, "Z")]),
        (11, [(4, "Z"), (7, "Z"), (9, "E"), (13, "Z"), (16, "Z"), (19, "Z")]),
        (13, [(4, "Z"), (7, "Z"), (10, "Z"), (14, "E"), (16, "Z"), (19, "Z")]),
        (14, [(4, "Z"), (7, "Z"), (10, "Z"), (12, "E"), (16, "Z"), (19, "Z")]),
        (16, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (17, "E"), (19, "Z")]),
        (17, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (15, "E"), (19, "Z")]),
        (20, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (18, "E")]),
        (21, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
        (22, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
    ]
    for pos, dbs in dha_pos:
        if not under():
            break
        sub_oh = "O" if pos == 22 else "(O)"
        col.add_smiles(
            f"hdohe_{pos}", f"{pos}-HDoHE ({pos}-Hydroxydocosahexaenoic Acid)",
            fa_smiles(22, double_bonds=dbs, substituents={pos: sub_oh}),
            cat, "Omega-3 Oxylipins (HEPEs & HDoHEs)", "sage_teal",
            ["oxylipin", "hdohe", "omega-3", "dha-metabolite"], ["CHEBI:131864", "LIPIDMAPS:FA0306"],
        )
        if pos < 22:
            col.add_smiles(
                f"oxo_dohe_{pos}", f"{pos}-Oxo-DoHE",
                fa_smiles(22, double_bonds=dbs, substituents={pos: "(=O)"}),
                cat, "Omega-3 Oxylipins (HEPEs & HDoHEs)", "sage_teal",
                ["oxylipin", "oxo-dohe", "omega-3"], ["CHEBI:131864", "LIPIDMAPS:FA0306"],
            )

    # 3D. EETs, DHETs, EpOMEs, DiHOMEs, EpETEs, DiHETEs, EpDPAs, DiHDPAs (CYP450 Epoxygenase Pathway)
    epox_series = [
        # (prefix_ep, prefix_di, n_c, all_dbs, label_ep, label_di)
        ("eet", "dhet", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")], "EET", "DHET"),
        ("epete", "dihete", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")], "EpETE", "DiHETE"),
        ("epdpa", "dihdpa", 22, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")], "EpDPA", "DiHDPA"),
        ("epome", "dihome", 18, [(9, "Z"), (12, "Z")], "EpOME", "DiHOME"),
        ("epode", "dihode", 18, [(9, "Z"), (12, "Z"), (15, "Z")], "EpODE", "DiHODE"),
        ("epetre_n6", "dihetre_n6", 22, [(7, "Z"), (10, "Z"), (13, "Z"), (16, "Z")], "EpDTrE", "DiHDTrE"),
    ]
    for p_ep, p_di, nc, all_dbs, l_ep, l_di in epox_series:
        for idx_db, (pos, _) in enumerate(all_dbs):
            if not under():
                break
            rem_dbs = [db for k, db in enumerate(all_dbs) if k != idx_db]
            # Epoxide
            col.add_smiles(
                f"{p_ep}_{pos}_{pos+1}",
                f"{pos},{pos+1}-{l_ep}",
                fa_smiles(nc, double_bonds=rem_dbs, epoxides=[pos]),
                cat,
                "CYP450 Epoxy & Dihydroxy Oxylipins",
                "slate_blue",
                ["oxylipin", "cyp450-pathway", l_ep.lower(), "epoxyeicosanoid"],
                ["CHEBI:61498", "LIPIDMAPS:FA0308"],
            )
            # Vicinal diol (sEH product)
            col.add_smiles(
                f"{p_di}_{pos}_{pos+1}",
                f"{pos},{pos+1}-{l_di}",
                fa_smiles(nc, double_bonds=rem_dbs, substituents={pos: "(O)", pos + 1: "(O)"}),
                cat,
                "CYP450 Epoxy & Dihydroxy Oxylipins",
                "slate_blue",
                ["oxylipin", "seh-product", l_di.lower(), "dihydroxy-fatty-acid"],
                ["CHEBI:61498", "LIPIDMAPS:FA0308"],
            )
            # Methyl ester & ethanolamide of epoxide
            col.add_smiles(
                f"{p_ep}_{pos}_{pos+1}_me",
                f"{pos},{pos+1}-{l_ep} Methyl Ester",
                fa_smiles(nc, double_bonds=rem_dbs, epoxides=[pos], head="COC(=O)"),
                cat,
                "CYP450 Epoxy & Dihydroxy Oxylipins",
                "slate_blue",
                ["oxylipin", l_ep.lower()],
                ["CHEBI:61498", "LIPIDMAPS:FA0308"],
            )
            col.add_smiles(
                f"{p_ep}_{pos}_{pos+1}_ea",
                f"{pos},{pos+1}-{l_ep} Ethanolamide",
                fa_smiles(nc, double_bonds=rem_dbs, epoxides=[pos], head="OCCNC(=O)"),
                cat,
                "CYP450 Epoxy & Dihydroxy Oxylipins",
                "dusty_plum",
                ["oxylipin", l_ep.lower(), "endocannabinoid"],
                ["CHEBI:61498", "LIPIDMAPS:FA0308"],
            )

    # 3E. Specialized Pro-Resolving Mediators (SPMs): Lipoxins, Resolvins, Protectins, Maresins
    spms = [
        # Lipoxins
        ("lxa4", "Lipoxin A4 (LXA4)", "CCCCC(O)/C=C/C=C/C=C\\C=C\\C(O)C(O)CCCC(=O)O"),
        ("lxb4", "Lipoxin B4 (LXB4)", "CCCCC(O)C(O)/C=C/C=C/C=C\\C=C\\C(O)CCCC(=O)O"),
        ("lxa5", "Lipoxin A5 (LXA5)", "CC/C=C\\CC(O)/C=C/C=C/C=C\\C=C\\C(O)CCCC(=O)O"),
        ("lxb5", "Lipoxin B5 (LXB5)", "CC/C=C\\CC(O)C(O)/C=C/C=C/C=C\\C=C\\C(O)CCCC(=O)O"),
        ("15oxo_lxa4", "15-Oxo-Lipoxin A4", "CCCCC(=O)/C=C/C=C/C=C\\C=C\\C(O)C(O)CCCC(=O)O"),
        ("13_14_dh_lxa4", "13,14-Dihydro-Lipoxin A4", "CCCCC(O)CC/C=C/C=C\\C=C\\C(O)C(O)CCCC(=O)O"),
        # D-series Resolvins (from DHA)
        ("rvd1", "Resolvin D1 (RvD1)", "CC/C=C\\CC(O)/C=C/C=C/C=C\\C=C\\C(O)C(O)C/C=C\\CCC(=O)O"),
        ("rvd2", "Resolvin D2 (RvD2)", "CC/C=C\\CC(O)C(O)/C=C/C=C/C=C\\C=C\\C(O)C/C=C\\CCC(=O)O"),
        ("rvd3", "Resolvin D3 (RvD3)", "CC/C=C\\CC(O)/C=C/C=C\\C=C\\C(O)C/C=C\\C(O)CCC(=O)O"),
        ("rvd4", "Resolvin D4 (RvD4)", "CC/C=C\\CC(O)/C=C/C=C\\C=C\\C=C\\C(O)C(O)CCC(=O)O"),
        ("rvd5", "Resolvin D5 (RvD5)", "CC/C=C\\CC(O)/C=C/C=C\\C/C=C\\C=C\\C(O)C/C=C\\CCC(=O)O"),
        ("rvd6", "Resolvin D6 (RvD6)", "CC/C=C\\CC(O)/C=C/C=C\\C/C=C\\C/C=C\\C=C\\C(O)CCC(=O)O"),
        # E-series Resolvins (from EPA)
        ("rve1", "Resolvin E1 (RvE1)", "CCC(O)/C=C/C=C/C=C\\C=C\\C(O)C/C=C\\C(O)CCCC(=O)O"),
        ("rve2", "Resolvin E2 (RvE2)", "CCC(O)/C=C/C=C\\C/C=C\\C/C=C\\C=C\\C(O)CCCC(=O)O"),
        ("rve3", "Resolvin E3 (RvE3)", "CCC(O)C(O)/C=C/C=C/C=C\\C/C=C\\C/C=C\\CCCC(=O)O"),
        ("rve4", "Resolvin E4 (RvE4)", "CC/C=C\\CC(O)/C=C/C=C\\C/C=C\\C=C\\C(O)CCCC(=O)O"),
        # Protectins & Maresins
        ("pd1_npd1", "Protectin D1 / Neuroprotectin D1 (PD1)", "CC/C=C\\CC(O)/C=C/C=C/C=C\\C(O)C/C=C\\C/C=C\\CCC(=O)O"),
        ("pdx", "Protectin DX (10S,17S-DiHDoHE)", "CC/C=C\\CC(O)/C=C/C=C\\C=C/C(O)C/C=C\\C/C=C\\CCC(=O)O"),
        ("22oh_pd1", "22-Hydroxy-Protectin D1", "OCC/C=C\\CC(O)/C=C/C=C/C=C\\C(O)C/C=C\\C/C=C\\CCC(=O)O"),
        ("mar1", "Maresin 1 (MaR1, 7R,14S-DiHDoHE)", "CC/C=C\\C/C=C\\CC(O)/C=C/C=C/C=C\\C(O)C/C=C\\CCC(=O)O"),
        ("mar2", "Maresin 2 (MaR2, 13R,14S-DiHDoHE)", "CC/C=C\\C/C=C\\CC(O)C(O)/C=C/C=C\\C/C=C\\C/C=C\\CCC(=O)O"),
        ("13_14_epoxy_mar", "13,14-Epoxy-Maresin (eMaR)", "CC/C=C\\C/C=C\\CC1OC1/C=C/C=C/C=C\\C/C=C\\CCC(=O)O"),
        ("rvt1", "Resolvin T1 (RvT1, from n-3 DPA)", "CC/C=C\\C/C=C\\CC(O)C(O)/C=C/C=C\\C=C\\C(O)CCCCCC(=O)O"),
        ("rvt2", "Resolvin T2 (RvT2)", "CC/C=C\\C/C=C\\CC(O)/C=C/C=C\\C(O)C/C=C\\C(O)CCCCCC(=O)O"),
    ]
    for suf, title, smi in spms:
        if not under():
            break
        col.add_smiles(
            f"spm_{suf}", title, smi, cat, "Specialized Pro-Resolving Mediators", "sage_teal",
            ["spm", "resolvin", "pro-resolving-lipid", "oxylipin"],
            ["CHEBI:132503", "LIPIDMAPS:FA04"],
        )
        # Methyl ester variant of each SPM
        if under():
            col.add_smiles(
                f"spm_{suf}_me", f"{title} Methyl Ester", smi.replace("(=O)O", "(=O)OC"),
                cat, "Specialized Pro-Resolving Mediators", "sage_teal",
                ["spm", "pro-resolving-lipid", "methyl-ester"], ["CHEBI:132503", "LIPIDMAPS:FA04"],
            )

    # 3F. Isoprostanes, Neuroprostanes & Plant Oxylipins / Jasmonates
    isoprostanes = [
        ("8_iso_pgf2a", "8-iso-PGF2alpha (15-F2t-Isoprostane)", "CCCCC(O)/C=C/C1C(O)CC(O)C1C/C=C\\CCCC(=O)O"),  # distinct via stereo below
        ("5_ipf2a", "5-iPF2alpha-VI (5-Series Isoprostane)", "CCCCC/C=C\\CC1C(O)CC(O)C1C=CC(O)CCCC(=O)O"),
        ("12_ipf2a", "12-iPF2alpha (12-Series Isoprostane)", "CCCCCCC(O)C1C(O)CC(O)C1/C=C/C=C\\CCCC(=O)O"),
        ("8_iso_pge2_me", "8-iso-PGE2 (15-E2t-Isoprostane)", "CCCCC(O)/C=C/C1[C@@H](O)CC(=O)[C@@H]1C/C=C\\CCCC(=O)O"),
        ("15_f2t_isop_stereo", "15-F2t-Isoprostane (8-iso-PGF2alpha)", "CCCCC(O)/C=C/[C@@H]1[C@@H](O)C[C@@H](O)[C@@H]1C/C=C\\CCCC(=O)O"),
        ("15_a2t_isop", "15-A2t-Isoprostane", "CCCCC(O)/C=C/[C@@H]1C=CC(=O)[C@@H]1C/C=C\\CCCC(=O)O"),
        ("15_j2t_isop", "15-J2t-Isoprostane", "CCCCC(O)/C=C/[C@@H]1C(=O)C=C[C@@H]1C/C=C\\CCCC(=O)O"),
        ("f3_isop", "15-F3t-Isoprostane (EPA-derived)", "CC/C=C\\CC(O)/C=C/[C@@H]1[C@@H](O)C[C@@H](O)[C@@H]1C/C=C\\CCCC(=O)O"),
        ("f4_neuroprostane", "4(RS)-F4t-Neuroprostane (DHA-derived)", "CC/C=C\\C/C=C\\CC1C(O)CC(O)C1/C=C/C(O)C/C=C\\CCC(=O)O"),
        ("10_f4t_neuroprostane", "10-F4t-Neuroprostane", "CC/C=C\\CC(O)/C=C/C1C(O)CC(O)C1/C=C/C/C=C\\CCC(=O)O"),
        ("14_a4t_neuroprostane", "14-A4t-Neuroprostane", "CC/C=C\\CC(O)/C=C/C1C=CC(=O)C1/C=C/C/C=C\\CCC(=O)O"),
        ("phytoprostane_b1", "Phytoprostane B1 (PPB1)", "CCC(O)/C=C/C1=C(C(=O)CC1)CCCCCCCC(=O)O"),
        ("phytoprostane_f1", "Phytoprostane F1 (PPF1)", "CCC(O)/C=C/C1C(O)CC(O)C1CCCCCCCC(=O)O"),
        ("phytoprostane_e1", "Phytoprostane E1 (PPE1)", "CCC(O)/C=C/C1C(O)CC(=O)C1CCCCCCCC(=O)O"),
    ]
    for suf, title, smi in isoprostanes:
        if not under():
            break
        col.add_smiles(
            f"isop_{suf}", title, smi, cat, "Isoprostanes & Neuroprostanes", "terracotta",
            ["isoprostane", "oxidative-stress", "lipid-peroxidation", "oxylipin"],
            ["CHEBI:24899", "LIPIDMAPS:FA0311"],
        )

    # Plant Oxylipins, Jasmonates, HODEs, HOTrEs
    plant_oxylipins = [
        ("jasmonic_acid", "Jasmonic Acid (JA)", "CC/C=C\\CC1C(CC(=O)O)CCC1=O"),
        ("methyl_jasmonate", "Methyl Jasmonate (MeJA)", "CC/C=C\\CC1C(CC(=O)OC)CCC1=O"),
        ("dihydrojasmonic_acid", "Dihydrojasmonic Acid", "CCCCCC1C(CC(=O)O)CCC1=O"),
        ("12_oh_jasmonic_acid", "12-Hydroxyjasmonic Acid (Tuberonic Acid)", "OCC/C=C\\CC1C(CC(=O)O)CCC1=O"),
        ("12_opda", "12-Oxo-phytodienoic Acid (12-OPDA)", "CC/C=C\\CC1C(=O)C=CC1CCCCCCCC(=O)O"),
        ("dinor_opda", "Dinor-12-oxo-phytodienoic Acid (dn-OPDA)", "CC/C=C\\CC1C(=O)C=CC1CCCCCC(=O)O"),
        ("opc_8", "OPC-8:0 (3-Oxo-2-(2-pentenyl)cyclopentaneoctanoic Acid)", "CC/C=C\\CC1C(=O)CCC1CCCCCCCC(=O)O"),
        ("opc_6", "OPC-6:0", "CC/C=C\\CC1C(=O)CCC1CCCCCC(=O)O"),
        ("opc_4", "OPC-4:0", "CC/C=C\\CC1C(=O)CCC1CCCC(=O)O"),
        ("cucurbic_acid", "Cucurbic Acid", "CC/C=C\\CC1C(CC(=O)O)CCC1O"),
        ("ja_ile", "Jasmonoyl-Isoleucine (JA-Ile)", "CC/C=C\\CC1C(CC(=O)NC(C(=O)O)C(C)CC)CCC1=O"),
        ("ja_val", "Jasmonoyl-Valine (JA-Val)", "CC/C=C\\CC1C(CC(=O)NC(C(=O)O)C(C)C)CCC1=O"),
        ("ja_leu", "Jasmonoyl-Leucine (JA-Leu)", "CC/C=C\\CC1C(CC(=O)NC(C(=O)O)CC(C)C)CCC1=O"),
        ("ja_ala", "Jasmonoyl-Alanine (JA-Ala)", "CC/C=C\\CC1C(CC(=O)NC(C)C(=O)O)CCC1=O"),
        ("ja_phe", "Jasmonoyl-Phenylalanine (JA-Phe)", "CC/C=C\\CC1C(CC(=O)NC(Cc2ccccc2)C(=O)O)CCC1=O"),
        ("ja_trp", "Jasmonoyl-Tryptophan (JA-Trp)", "CC/C=C\\CC1C(CC(=O)NC(Cc2c[nH]c3ccccc23)C(=O)O)CCC1=O"),
        ("traumatic_acid", "Traumatic Acid (2E-Dodecenedioic Acid)", "OC(=O)CCCCCCCC/C=C/C(=O)O"),
        ("traumatin", "Traumatin (12-Oxo-10E-dodecenoic Acid)", "O=C/C=C/CCCCCCCCC(=O)O"),
        ("9_hode", "9-HODE (9-Hydroxy-10E,12Z-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(10, "E"), (12, "Z")], substituents={9: "(O)"})),
        ("13_hode", "13-HODE (13-Hydroxy-9Z,11E-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(9, "Z"), (11, "E")], substituents={13: "(O)"})),
        ("9_hpode", "9-HpODE (9-Hydroperoxy-10E,12Z-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(10, "E"), (12, "Z")], substituents={9: "(OO)"})),
        ("13_hpode", "13-HpODE (13-Hydroperoxy-9Z,11E-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(9, "Z"), (11, "E")], substituents={13: "(OO)"})),
        ("9_oxoode", "9-Oxo-ODE (9-Keto-10E,12Z-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(10, "E"), (12, "Z")], substituents={9: "(=O)"})),
        ("13_oxoode", "13-Oxo-ODE (13-Keto-9Z,11E-octadecadienoic Acid)", fa_smiles(18, double_bonds=[(9, "Z"), (11, "E")], substituents={13: "(=O)"})),
        ("9_hotre", "9-HOTrE (9-Hydroxy-10E,12Z,15Z-octadecatrienoic Acid)", fa_smiles(18, double_bonds=[(10, "E"), (12, "Z"), (15, "Z")], substituents={9: "(O)"})),
        ("13_hotre", "13-HOTrE (13-Hydroxy-9Z,11E,15Z-octadecatrienoic Acid)", fa_smiles(18, double_bonds=[(9, "Z"), (11, "E"), (15, "Z")], substituents={13: "(O)"})),
        ("9_hpotre", "9-HpOTrE", fa_smiles(18, double_bonds=[(10, "E"), (12, "Z"), (15, "Z")], substituents={9: "(OO)"})),
        ("13_hpotre", "13-HpOTrE", fa_smiles(18, double_bonds=[(9, "Z"), (11, "E"), (15, "Z")], substituents={13: "(OO)"})),
        ("9_12_13_trihome", "9,12,13-TriHOME (Pinellic Acid)", fa_smiles(18, double_bonds=[(10, "E")], substituents={9: "(O)", 12: "(O)", 13: "(O)"})),
        ("9_10_13_trihome", "9,10,13-TriHOME", fa_smiles(18, double_bonds=[(11, "E")], substituents={9: "(O)", 10: "(O)", 13: "(O)"})),
        ("colneleic_acid", "Colneleic Acid (Divinyl Ether Oxylipin)", "CCCCC/C=C\\C=C\\O/C=C/CCCCCCCC(=O)O"),
        ("colnelenic_acid", "Colnelenic Acid (Divinyl Ether Oxylipin)", "CC/C=C\\C/C=C\\C=C\\O/C=C/CCCCCCCC(=O)O"),
    ]
    for suf, title, smi in plant_oxylipins:
        if not under():
            break
        col.add_smiles(
            f"oxyl_{suf}", title, smi, cat, "Jasmonates & Plant Oxylipins", "sage_teal",
            ["oxylipin", "jasmonate" if "ja" in suf or "opda" in suf else "plant-oxylipin"],
            ["CHEBI:61697", "LIPIDMAPS:FA02"],
        )

    # Extra HODE / HETrE / DiHETE / HEPE-ester / HDoHE-ester / Jasmonate derivatives to hit 700 Pillar 3 budget
    for p1, p2 in [(5, 12), (5, 15), (8, 15), (5, 6), (11, 12), (14, 15), (5, 20), (12, 20), (15, 20)]:
        if not under():
            break
        s2 = "O" if p2 == 20 else "(O)"
        col.add_smiles(
            f"dihete_{p1}_{p2}",
            f"{p1},{p2}-DiHETE (Dihydroxyeicosatetraenoic Acid)",
            fa_smiles(20, double_bonds=[(6, "E"), (8, "Z"), (11, "Z"), (14, "Z")] if p1 == 5 else [(5, "Z"), (9, "E"), (11, "Z"), (14, "Z")], substituents={p1: "(O)", p2: s2}),
            cat,
            "HETEs & Oxylipins",
            "terracotta",
            ["eicosanoid", "dihete", "oxylipin"],
            ["CHEBI:63984", "LIPIDMAPS:FA0306"],
        )

    # HEPE & HDoHE methyl esters, ethyl esters & ethanolamides
    for pos, dbs in epa_pos:
        sub_oh = "O" if pos == 20 else "(O)"
        for dsuf, dlabel, dhead, pal in [
            ("me", "Methyl Ester", "COC(=O)", "sage_teal"),
            ("et", "Ethyl Ester", "CCOC(=O)", "sage_teal"),
            ("ea", "Ethanolamide", "OCCNC(=O)", "dusty_plum"),
            ("hp", "HpEPE (Hydroperoxy)", "OC(=O)", "terracotta"),
        ]:
            if not under():
                break
            sub_use = ("OO" if pos == 20 else "(OO)") if dsuf == "hp" else sub_oh
            title = f"{pos}-HpEPE" if dsuf == "hp" else f"{pos}-HEPE {dlabel}"
            col.add_smiles(
                f"hepe_{pos}_{dsuf}", title,
                fa_smiles(20, double_bonds=dbs, substituents={pos: sub_use}, head=dhead),
                cat, "Omega-3 Oxylipins (HEPEs & HDoHEs)", pal,
                ["oxylipin", "omega-3", "epa-metabolite"], ["CHEBI:131863", "LIPIDMAPS:FA0306"],
            )

    for pos, dbs in dha_pos:
        sub_oh = "O" if pos == 22 else "(O)"
        for dsuf, dlabel, dhead, pal in [
            ("me", "Methyl Ester", "COC(=O)", "sage_teal"),
            ("et", "Ethyl Ester", "CCOC(=O)", "sage_teal"),
            ("ea", "Ethanolamide", "OCCNC(=O)", "dusty_plum"),
            ("hp", "HpDoHE (Hydroperoxy)", "OC(=O)", "terracotta"),
        ]:
            if not under():
                break
            sub_use = ("OO" if pos == 22 else "(OO)") if dsuf == "hp" else sub_oh
            title = f"{pos}-HpDoHE" if dsuf == "hp" else f"{pos}-HDoHE {dlabel}"
            col.add_smiles(
                f"hdohe_{pos}_{dsuf}", title,
                fa_smiles(22, double_bonds=dbs, substituents={pos: sub_use}, head=dhead),
                cat, "Omega-3 Oxylipins (HEPEs & HDoHEs)", pal,
                ["oxylipin", "omega-3", "dha-metabolite"], ["CHEBI:131864", "LIPIDMAPS:FA0306"],
            )

    # HETrEs (from DGLA C20:3 n-6: 5-, 8-, 11-, 12-, 15-, 19-, 20-HETrE + oxo + esters)
    dgla_pos = [
        (5, [(8, "Z"), (11, "Z"), (14, "Z")]),
        (8, [(9, "E"), (11, "Z"), (14, "Z")]),
        (11, [(8, "Z"), (12, "E"), (14, "Z")]),
        (12, [(8, "Z"), (10, "E"), (14, "Z")]),
        (15, [(8, "Z"), (11, "Z"), (13, "E")]),
        (19, [(8, "Z"), (11, "Z"), (14, "Z")]),
        (20, [(8, "Z"), (11, "Z"), (14, "Z")]),
    ]
    for pos, dbs in dgla_pos:
        sub_oh = "O" if pos == 20 else "(O)"
        for dsuf, dlabel, dhead in [("", "", "OC(=O)"), ("_me", " Methyl Ester", "COC(=O)"), ("_ea", " Ethanolamide", "OCCNC(=O)")]:
            if not under():
                break
            col.add_smiles(
                f"hetre_{pos}{dsuf}", f"{pos}-HETrE{dlabel} (DGLA Oxylipin)",
                fa_smiles(20, double_bonds=dbs, substituents={pos: sub_oh}, head=dhead),
                cat, "HETEs & Oxylipins", "terracotta",
                ["eicosanoid", "hetre", "dgla-metabolite", "oxylipin"], ["CHEBI:63984", "LIPIDMAPS:FA0306"],
            )

    # HODE / HOTrE / LTB4 / TXB2 / Jasmonate esters & ethanolamides
    for suf, base_title, base_smi, coll, pal in [
        ("txb2", "Thromboxane B2", "CCCCC(O)/C=C/C1C(O)CC(O)OC1C/C=C\\CCCC(=O)O", "Thromboxanes", "terracotta"),
        ("txb1", "Thromboxane B1", "CCCCC(O)/C=C/C1C(O)CC(O)OC1CCCCCCC(=O)O", "Thromboxanes", "terracotta"),
        ("txb3", "Thromboxane B3", "CC/C=C\\CC(O)/C=C/C1C(O)CC(O)OC1C/C=C\\CCCC(=O)O", "Thromboxanes", "terracotta"),
        ("6keto_pgf1a", "6-Keto-PGF1alpha", "CCCCC(O)/C=C/C1C(O)CC(O)C1CC(=O)CCCCC(=O)O", "Prostacyclins", "sage_teal"),
        ("ltb4", "Leukotriene B4", "CCCCC/C=C\\CC(O)/C=C/C=C/C=C\\C(O)CCCC(=O)O", "Leukotrienes & Hepoxilins", "dusty_plum"),
        ("ltb5", "Leukotriene B5", "CC/C=C\\C/C=C\\CC(O)/C=C/C=C/C=C\\C(O)CCCC(=O)O", "Leukotrienes & Hepoxilins", "dusty_plum"),
        ("ja", "Jasmonic Acid", "CC/C=C\\CC1C(CC(=O)O)CCC1=O", "Jasmonates & Plant Oxylipins", "sage_teal"),
        ("12_opda", "12-OPDA", "CC/C=C\\CC1C(=O)C=CC1CCCCCCCC(=O)O", "Jasmonates & Plant Oxylipins", "sage_teal"),
        ("9_hode", "9-HODE", fa_smiles(18, double_bonds=[(10, "E"), (12, "Z")], substituents={9: "(O)"})[::-1][::-1], "Jasmonates & Plant Oxylipins", "sage_teal"),
        ("13_hode", "13-HODE", fa_smiles(18, double_bonds=[(9, "Z"), (11, "E")], substituents={13: "(O)"}), "Jasmonates & Plant Oxylipins", "sage_teal"),
    ]:
        for dsuf, dlabel, repl in [
            ("me", "Methyl Ester", "(=O)OC"),
            ("et", "Ethyl Ester", "(=O)OCC"),
            ("pr", "Propyl Ester", "(=O)OCCC"),
            ("bu", "Butyl Ester", "(=O)OCCCC"),
            ("ea", "Ethanolamide", "(=O)NCCO"),
            ("gly", "Glycine Conjugate", "(=O)NCC(=O)O"),
        ]:
            if not under():
                break
            if "(=O)O" in base_smi:
                mod = base_smi.replace("(=O)O", repl, 1)
            elif "OC(=O)" in base_smi:
                mod = base_smi.replace("OC(=O)", {"me": "COC(=O)", "et": "CCOC(=O)", "pr": "CCCOC(=O)", "bu": "CCCCOC(=O)", "ea": "OCCNC(=O)", "gly": "OC(=O)CNC(=O)"}[dsuf], 1)
            else:
                continue
            col.add_smiles(
                f"oxyl_{suf}_{dsuf}", f"{base_title} {dlabel}", mod, cat, coll, pal,
                ["oxylipin", "eicosanoid", dsuf], ["CHEBI:61697", "LIPIDMAPS:FA03"],
            )

    return len(col.records) - start


# ---------------------------------------------------------------------------
# PILLAR 4: Sterols, Steroid Hormones, Bile Acids & Fat-Soluble Vitamins (~900 icons)
# ---------------------------------------------------------------------------

def generate_pillar_4_sterols_vitamins(col: ShardCollector, budget: int = 900) -> int:
    start = len(col.records)
    cat_mol = "proteins-molecules"
    cat_mem = "receptors-membranes"

    def under() -> bool:
        return (len(col.records) - start) < budget and not col.full()

    # 4A. Sterols, Phytosterols, Oxysterols & Cholesteryl Esters
    sterols = [
        ("cholesterol", "Cholesterol", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mem),
        ("desmosterol", "Desmosterol (24-Dehydrocholesterol)", "CC(=CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C)C", cat_mem),
        ("7_dehydrocholesterol", "7-Dehydrocholesterol (Provitamin D3)", "CC(C)CCCC(C)C1CCC2C1(CCC3C2=CC=C4C3(CCC(C4)O)C)C", cat_mem),
        ("lathosterol", "Lathosterol (5alpha-Cholest-7-en-3beta-ol)", "CC(C)CCCC(C)C1CCC2C1(CCC3C2=CCC4C3(CCC(C4)O)C)C", cat_mem),
        ("zymosterol", "Zymosterol", "CC(=CCCC(C)C1CCC2C1(CCC3=C2CCC4C3(CCC(C4)O)C)C)C", cat_mem),
        ("lanosterol", "Lanosterol", "CC(=CCCC(C)C1CCC2(C1(CCC3=C2CCC4C3(CCC(C4(C)C)O)C)C)C)C", cat_mem),
        ("dihydrolanosterol", "24,25-Dihydrolanosterol", "CC(C)CCCC(C)C1CCC2(C1(CCC3=C2CCC4C3(CCC(C4(C)C)O)C)C)C", cat_mem),
        ("cycloartenol", "Cycloartenol", "CC(=CCCC(C)C1CCC2(C1(CCC34C2CCC5C3(C4)CCC(C5(C)C)O)C)C)C", cat_mem),
        ("ergosterol", "Ergosterol (Provitamin D2)", "CC(C)C(C)/C=C/C(C)C1CCC2C1(CCC3C2=CC=C4C3(CCC(C4)O)C)C", cat_mem),
        ("beta_sitosterol", "beta-Sitosterol", "CCC(CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C)C(C)C", cat_mem),
        ("stigmasterol", "Stigmasterol", "CCC(/C=C/C(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C)C(C)C", cat_mem),
        ("campesterol", "Campesterol", "CC(C)C(C)CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mem),
        ("brassicasterol", "Brassicasterol", "CC(C)C(C)/C=C/C(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mem),
        ("fucosterol", "Fucosterol", "CC=C(CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C)C(C)C", cat_mem),
        ("cholestanol", "5alpha-Cholestanol", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CCC4C3(CCC(C4)O)C)C", cat_mem),
        ("cholestanone", "5alpha-Cholestan-3-one", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CCC4C3(CCC(=O)C4)C)C", cat_mol),
        ("cholestenone", "4-Cholesten-3-one", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C", cat_mol),
        ("cholesteryl_sulfate", "Cholesterol 3-Sulfate", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OS(=O)(=O)O)C)C", cat_mem),
        ("cholesteryl_glucuronide", "Cholesterol 3-Glucuronide", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC5OC(C(=O)O)C(O)C(O)C5O)C)C", cat_mol),
        ("cholesteryl_hemisuccinate", "Cholesteryl Hemisuccinate (CHS)", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)CCC(=O)O)C)C", cat_mem),
        # Oxysterols
        ("7_ketocholesterol", "7-Ketocholesterol", "CC(C)CCCC(C)C1CCC2C1(CCC3C2C(=O)C=C4C3(CCC(C4)O)C)C", cat_mol),
        ("7a_hydroxycholesterol", "7alpha-Hydroxycholesterol", "CC(C)CCCC(C)C1CCC2C1(CCC3C2C(O)C=C4C3(CCC(C4)O)C)C", cat_mol),
        ("4b_hydroxycholesterol", "4beta-Hydroxycholesterol", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4O)O)C)C", cat_mol),
        ("20a_hydroxycholesterol", "20alpha-Hydroxycholesterol", "CC(C)CCCC(C)(O)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mol),
        ("22r_hydroxycholesterol", "22(R)-Hydroxycholesterol", "CC(C)CCC(O)C(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mol),
        ("24s_hydroxycholesterol", "24(S)-Hydroxycholesterol (Cerebrosterol)", "CC(C)C(O)CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mol),
        ("25_hydroxycholesterol", "25-Hydroxycholesterol", "CC(C)(O)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mol),
        ("27_hydroxycholesterol", "27-Hydroxycholesterol", "OCC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mol),
        ("24_25_epoxycholesterol", "24(S),25-Epoxycholesterol", "CC1(C)OC1CCC(C)C2CCC3C2(CCC4C3CC=C5C4(CCC(C5)O)C)C", cat_mol),
        ("5_6_epoxycholesterol", "5,6-Epoxycholesterol", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CC4OC45C3(CCC(C5)O)C)C", cat_mol),
        ("cholestane_triol", "Cholestane-3beta,5alpha,6beta-triol", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CC(O)C4(O)C3(CCC(C4)O)C)C", cat_mol),
        ("7a_25_di_oh_chol", "7alpha,25-Dihydroxycholesterol (EBI2 Ligand)", "CC(C)(O)CCCC(C)C1CCC2C1(CCC3C2C(O)C=C4C3(CCC(C4)O)C)C", cat_mol),
        ("7a_27_di_oh_chol", "7alpha,27-Dihydroxycholesterol", "OCC(C)CCCC(C)C1CCC2C1(CCC3C2C(O)C=C4C3(CCC(C4)O)C)C", cat_mol),
        ("20_22_di_oh_chol", "20alpha,22R-Dihydroxycholesterol", "CC(C)CCC(O)C(C)(O)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mol),
        ("7a_oh_4_cholesten_3one", "7alpha-Hydroxy-4-cholesten-3-one (C4 Biomarker)", "CC(C)CCCC(C)C1CCC2C1(CCC3C2C(O)CC4=CC(=O)CCC34C)C", cat_mol),
        ("24_oxocholesterol", "24-Oxocholesterol", "CC(C)C(=O)CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mol),
        ("27_carboxycholesterol", "3beta-Hydroxy-5-cholestenoic Acid", "OC(=O)C(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", cat_mol),
    ]
    for suf, title, smi, ccat in sterols:
        if not under():
            break
        col.add_smiles(
            f"sterol_{suf}", title, smi, ccat, "Sterols & Oxysterols", "muted_ochre",
            ["sterol", "cholesterol" if "chol" in suf else "phytosterol", "steroid"],
            ["CHEBI:15889", "LIPIDMAPS:ST0101"],
        )

    # Cholesteryl esters (C2..C22 sat + unsat)
    for n in (2, 3, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22):
        if not under():
            break
        stem = {2: "Acetate", 3: "Propionate"}.get(n) or (FA_NAMES[n] + "ate")
        chain = "C" * (n - 1)
        col.add_smiles(
            f"ce_c{n}_0",
            f"Cholesteryl {stem} (CE {n}:0)",
            f"CC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O){chain})C)C",
            cat_mol,
            "Cholesteryl Esters",
            "muted_ochre",
            ["cholesteryl-ester", "sterol-ester", "lipoprotein", f"ce-{n}:0"],
            ["CHEBI:17002", "LIPIDMAPS:ST0102"],
        )
    for uname, nc, dbs in [
        ("palmitoleate", 16, [(9, "Z")]), ("oleate", 18, [(9, "Z")]),
        ("linoleate", 18, [(9, "Z"), (12, "Z")]), ("linolenate", 18, [(9, "Z"), (12, "Z"), (15, "Z")]),
        ("arachidonate", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z")]),
        ("eicosapentaenoate", 20, [(5, "Z"), (8, "Z"), (11, "Z"), (14, "Z"), (17, "Z")]),
        ("docosahexaenoate", 22, [(4, "Z"), (7, "Z"), (10, "Z"), (13, "Z"), (16, "Z"), (19, "Z")]),
    ]:
        if not under():
            break
        chain = build_acyl_chain_smiles(nc, double_bonds=dbs)
        col.add_smiles(
            f"ce_{uname}",
            f"Cholesteryl {uname.capitalize()}",
            f"CC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O){chain})C)C",
            cat_mol,
            "Cholesteryl Esters",
            "muted_ochre",
            ["cholesteryl-ester", "sterol-ester", "lipoprotein"],
            ["CHEBI:17002", "LIPIDMAPS:ST0102"],
        )

    # 4B. Steroid Hormones (Pregnanes, Corticosteroids, Androstanes, Estranes + Conjugates/Esters)
    steroid_hormones = [
        # Pregnanes & Corticosteroids
        ("pregnenolone", "Pregnenolone", "CC(=O)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("17oh_pregnenolone", "17alpha-Hydroxypregnenolone", "CC(=O)C1(O)CCC2C1(CCC3C2CC=C4C3(CCC(C4)O)C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("pregnenolone_sulfate", "Pregnenolone Sulfate", "CC(=O)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OS(=O)(=O)O)C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("progesterone", "Progesterone", "CC(=O)C1CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("17oh_progesterone", "17alpha-Hydroxyprogesterone", "CC(=O)C1(O)CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("16a_oh_progesterone", "16alpha-Hydroxyprogesterone", "CC(=O)C1C(O)CC2C1(CCC3C2CCC4=CC(=O)CCC34C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("20a_dhp", "20alpha-Dihydroprogesterone", "CC(O)C1CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("5a_dhp", "5alpha-Dihydroprogesterone", "CC(=O)C1CCC2C1(CCC3C2CCC4CC(=O)CCC34C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("allopregnanolone", "Allopregnanolone (Neurosteroid)", "CC(=O)C1CCC2C1(CCC3C2CCC4CC(O)CCC34C)C", "Neurosteroids", "dusty_plum"),
        ("pregnanediol", "Pregnanediol", "CC(O)C1CCC2C1(CCC3C2CCC4CC(O)CCC34C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("pregnanetriol", "Pregnanetriol", "CC(O)C1(O)CCC2C1(CCC3C2CCC4CC(O)CCC34C)C", "Pregnanes & Progestogens", "slate_blue"),
        ("doc", "11-Deoxycorticosterone (DOC)", "OCC(=O)C1CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("corticosterone", "Corticosterone", "OCC(=O)C1CCC2C1(CC(O)C3C2CCC4=CC(=O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("11_dh_corticosterone", "11-Dehydrocorticosterone", "OCC(=O)C1CCC2C1(CC(=O)C3C2CCC4=CC(=O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("18_oh_corticosterone", "18-Hydroxycorticosterone", "OCC(=O)C1CCC2C1(CO)CC(O)C3C2CCC4=CC(=O)CCC34C", "Corticosteroids", "terracotta"),
        ("aldosterone", "Aldosterone", "OCC(=O)C1CCC2C1(C=O)CC(O)C3C2CCC4=CC(=O)CCC34C", "Corticosteroids", "terracotta"),
        ("11_deoxycortisol", "11-Deoxycortisol", "OCC(=O)C1(O)CCC2C1(CCC3C2CCC4=CC(=O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("cortisol", "Cortisol (Hydrocortisone)", "OCC(=O)C1(O)CCC2C1(CC(O)C3C2CCC4=CC(=O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("cortisone", "Cortisone", "OCC(=O)C1(O)CCC2C1(CC(=O)C3C2CCC4=CC(=O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("tetrahydrocortisol", "Tetrahydrocortisol", "OCC(=O)C1(O)CCC2C1(CC(O)C3C2CCC4CC(O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("tetrahydrocortisone", "Tetrahydrocortisone", "OCC(=O)C1(O)CCC2C1(CC(=O)C3C2CCC4CC(O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("6b_oh_cortisol", "6beta-Hydroxycortisol", "OCC(=O)C1(O)CCC2C1(CC(O)C3C2CC(O)C4=CC(=O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("prednisolone", "Prednisolone", "OCC(=O)C1(O)CCC2C1(CC(O)C3C2CCC4=CC(=O)C=CC34C)C", "Corticosteroids", "terracotta"),
        ("prednisone", "Prednisone", "OCC(=O)C1(O)CCC2C1(CC(=O)C3C2CCC4=CC(=O)C=CC34C)C", "Corticosteroids", "terracotta"),
        ("methylprednisolone", "Methylprednisolone", "OCC(=O)C1(O)CCC2C1(CC(O)C3C2CC(C)C4=CC(=O)C=CC34C)C", "Corticosteroids", "terracotta"),
        ("dexamethasone", "Dexamethasone", "OCC(=O)C1(O)C(C)CC2C1(CC(O)C3(F)C2CCC4=CC(=O)C=CC34C)C", "Corticosteroids", "terracotta"),
        ("fludrocortisone", "Fludrocortisone", "OCC(=O)C1(O)CCC2C1(CC(O)C3(F)C2CCC4=CC(=O)CCC34C)C", "Corticosteroids", "terracotta"),
        ("triamcinolone", "Triamcinolone", "OCC(=O)C1(O)C(O)CC2C1(CC(O)C3(F)C2CCC4=CC(=O)C=CC34C)C", "Corticosteroids", "terracotta"),
        # Androstanes
        ("dhea", "Dehydroepiandrosterone (DHEA)", "CC12CCC3C(C1CCC2=O)CC=C4C3(CCC(C4)O)C", "Androgens", "slate_blue"),
        ("dhea_sulfate", "DHEA Sulfate (DHEA-S)", "CC12CCC3C(C1CCC2=O)CC=C4C3(CCC(C4)OS(=O)(=O)O)C", "Androgens", "slate_blue"),
        ("androstenediol", "5-Androstenediol", "CC12CCC3C(C1CCC2O)CC=C4C3(CCC(C4)O)C", "Androgens", "slate_blue"),
        ("androstenedione", "Androstenedione", "CC12CCC3C(C1CCC2=O)CCC4=CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("testosterone", "Testosterone", "CC12CCC3C(C1CCC2O)CCC4=CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("dihydrotestosterone", "5alpha-Dihydrotestosterone (DHT)", "CC12CCC3C(C1CCC2O)CCC4CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("androsterone", "Androsterone", "CC12CCC3C(C1CCC2=O)CCC4CC(O)CCC34C", "Androgens", "slate_blue"),
        ("androstanediol", "5alpha-Androstane-3alpha,17beta-diol", "CC12CCC3C(C1CCC2O)CCC4CC(O)CCC34C", "Androgens", "slate_blue"),
        ("11b_oh_androstenedione", "11beta-Hydroxyandrostenedione", "CC12CC(O)C3C(C1CCC2=O)CCC4=CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("11_keto_testosterone", "11-Ketotestosterone", "CC12CC(=O)C3C(C1CCC2O)CCC4=CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("11b_oh_testosterone", "11beta-Hydroxytestosterone", "CC12CC(O)C3C(C1CCC2O)CCC4=CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("adrenosterone", "Adrenosterone (11-Ketoandrostenedione)", "CC12CC(=O)C3C(C1CCC2=O)CCC4=CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("11_keto_dht", "11-Ketodihydrotestosterone", "CC12CC(=O)C3C(C1CCC2O)CCC4CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("nandrolone", "Nandrolone (19-Nortestosterone)", "CC12CCC3C(C1CCC2O)CCC4=CC(=O)CCC34", "Androgens", "slate_blue"),
        ("spironolactone", "Spironolactone", "CC(=O)SC1CC2=CC(=O)CCC2(C)C3CCC4(C)C(C31)CCC45CCC(=O)O5", "Steroid Receptor Antagonists", "dusty_plum"),
        ("abiraterone", "Abiraterone (CYP17A1 Inhibitor)", "CC12CCC3C(C1CC=C2c4cccnc4)CC=C5C3(CCC(C5)O)C", "Steroid Receptor Antagonists", "dusty_plum"),
        # Estranes
        ("estrone", "Estrone (E1)", "CC12CCC3C(C1CCC2=O)CCC4=C3C=CC(=C4)O", "Estrogens", "dusty_plum"),
        ("estradiol", "17beta-Estradiol (E2)", "CC12CCC3C(C1CCC2O)CCC4=C3C=CC(=C4)O", "Estrogens", "dusty_plum"),
        ("estriol", "Estriol (E3)", "CC12CCC3C(C1CC(O)C2O)CCC4=C3C=CC(=C4)O", "Estrogens", "dusty_plum"),
        ("estetrol", "Estetrol (E4)", "CC12CCC3C(C1C(O)C(O)C2O)CCC4=C3C=CC(=C4)O", "Estrogens", "dusty_plum"),
        ("2_oh_estrone", "2-Hydroxyestrone", "CC12CCC3C(C1CCC2=O)CCC4=C3C=C(O)C(=C4)O", "Estrogens", "dusty_plum"),
        ("4_oh_estrone", "4-Hydroxyestrone", "CC12CCC3C(C1CCC2=O)CCC4=C3C=CC(O)=C4O", "Estrogens", "dusty_plum"),
        ("16a_oh_estrone", "16alpha-Hydroxyestrone", "CC12CCC3C(C1CC(O)C2=O)CCC4=C3C=CC(=C4)O", "Estrogens", "dusty_plum"),
        ("2_oh_estradiol", "2-Hydroxyestradiol", "CC12CCC3C(C1CCC2O)CCC4=C3C=C(O)C(=C4)O", "Estrogens", "dusty_plum"),
        ("4_oh_estradiol", "4-Hydroxyestradiol", "CC12CCC3C(C1CCC2O)CCC4=C3C=CC(O)=C4O", "Estrogens", "dusty_plum"),
        ("2_meo_estradiol", "2-Methoxyestradiol (2-ME2)", "COc1cc2CCC3C(CCC4(C)C3CCC4O)c2cc1O", "Estrogens", "dusty_plum"),
        ("4_meo_estradiol", "4-Methoxyestradiol", "COc1c(O)ccc2C3CCC4(C)C(CCC4O)C3CCc12", "Estrogens", "dusty_plum"),
        ("ethinylestradiol", "17alpha-Ethinylestradiol", "C#CC1(O)CCC2C1(CCC3C2CCC4=C3C=CC(=C4)O)C", "Estrogens", "dusty_plum"),
        ("mestranol", "Mestranol", "C#CC1(O)CCC2C1(CCC3C2CCC4=C3C=CC(=C4)OC)C", "Estrogens", "dusty_plum"),
        ("estrone_3_sulfate", "Estrone 3-Sulfate", "CC12CCC3C(C1CCC2=O)CCC4=C3C=CC(=C4)OS(=O)(=O)O", "Estrogens", "dusty_plum"),
        ("estradiol_3_sulfate", "Estradiol 3-Sulfate", "CC12CCC3C(C1CCC2O)CCC4=C3C=CC(=C4)OS(=O)(=O)O", "Estrogens", "dusty_plum"),
        ("estradiol_3_glucuronide", "Estradiol 3-Glucuronide", "CC12CCC3C(C1CCC2O)CCC4=C3C=CC(=C4)OC5OC(C(=O)O)C(O)C(O)C5O", "Estrogens", "dusty_plum"),
        ("estradiol_17_glucuronide", "Estradiol 17beta-Glucuronide", "CC12CCC3C(C1CCC2OC5OC(C(=O)O)C(O)C(O)C5O)CCC4=C3C=CC(=C4)O", "Estrogens", "dusty_plum"),
    ]
    for suf, title, smi, coll, pal in steroid_hormones:
        if not under():
            break
        col.add_smiles(
            f"hormone_{suf}", title, smi, cat_mol, coll, pal,
            ["steroid-hormone", coll.lower().replace(" ", "-"), "endocrine"],
            ["CHEBI:26764", "LIPIDMAPS:ST02"],
        )

    # Testosterone, Estradiol, Cortisol & Nandrolone acyl esters (acetate..undecanoate)
    ester_acyls = [
        ("acetate", "C"), ("propionate", "CC"), ("butyrate", "CCC"), ("valerate", "CCCC"),
        ("hexanoate", "CCCCC"), ("enanthate", "CCCCCC"), ("octanoate", "CCCCCCC"),
        ("decanoate", "CCCCCCCCC"), ("undecanoate", "CCCCCCCCCC"),
        ("cypionate", "CCC1CCCC1"), ("benzoate", "c1ccccc1"), ("phenylpropionate", "CCc1ccccc1"),
    ]
    for esuf, echain in ester_acyls:
        if not under():
            break
        col.add_smiles(
            f"testosterone_{esuf}", f"Testosterone {esuf.capitalize()}",
            f"CC12CCC3C(C1CCC2OC(=O){echain})CCC4=CC(=O)CCC34C",
            cat_mol, "Androgens", "slate_blue", ["steroid-ester", "androgen", "testosterone"], ["CHEBI:17347", "LIPIDMAPS:ST0202"],
        )
        col.add_smiles(
            f"estradiol_17_{esuf}", f"Estradiol 17beta-{esuf.capitalize()}",
            f"CC12CCC3C(C1CCC2OC(=O){echain})CCC4=C3C=CC(=C4)O",
            cat_mol, "Estrogens", "dusty_plum", ["steroid-ester", "estrogen", "estradiol"], ["CHEBI:16469", "LIPIDMAPS:ST0201"],
        )
        col.add_smiles(
            f"cortisol_21_{esuf}", f"Cortisol 21-{esuf.capitalize()}",
            f"CC12CC(O)C3C(C1CCC2(O)C(=O)COC(=O){echain})CCC4=CC(=O)CCC34C",
            cat_mol, "Corticosteroids", "terracotta", ["steroid-ester", "corticosteroid", "cortisol"], ["CHEBI:17650", "LIPIDMAPS:ST0203"],
        )
        col.add_smiles(
            f"nandrolone_{esuf}", f"Nandrolone {esuf.capitalize()}",
            f"CC12CCC3C(C1CCC2OC(=O){echain})CCC4=CC(=O)CCC34",
            cat_mol, "Androgens", "slate_blue", ["steroid-ester", "androgen"], ["CHEBI:26764", "LIPIDMAPS:ST0202"],
        )

    # 4C. Bile Acids & Conjugates (Glycine, Taurine, Sulfate, Glucuronide, Methyl/Ethyl Esters, Amides)
    # Core cholan-24-oic template: {acid_head}CCC(C)C1CCC2C1({c12}CC3C2{c7}C({c6}C4C3(CCC({c3}C4)C)C)...)
    # Let's define each bile acid with its C24 terminal `(=O)O` cleanly at the start so conjugates substitute cleanly!
    bile_acids: List[Tuple[str, str, str]] = [
        ("cholic_acid", "Cholic Acid (CA)", "OC(=O)CCC(C)C1CCC2C1(C(O)CC3C2C(O)CC4C3(CCC(O)C4)C)C"),
        ("cdca", "Chenodeoxycholic Acid (CDCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2C(O)CC4C3(CCC(O)C4)C)C"),
        ("dca", "Deoxycholic Acid (DCA)", "OC(=O)CCC(C)C1CCC2C1(C(O)CC3C2CCC4C3(CCC(O)C4)C)C"),
        ("lca", "Lithocholic Acid (LCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2CCC4C3(CCC(O)C4)C)C"),
        ("udca", "Ursodeoxycholic Acid (UDCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2[C@@H](O)CC4C3(CCC(O)C4)C)C"),
        ("hdca", "Hyodeoxycholic Acid (HDCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2CC(O)C4C3(CCC(O)C4)C)C"),
        ("hca", "Hyocholic Acid (HCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2C(O)C(O)C4C3(CCC(O)C4)C)C"),
        ("alpha_mca", "alpha-Muricholic Acid (alpha-MCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2[C@H](O)[C@H](O)C4C3(CCC(O)C4)C)C"),
        ("beta_mca", "beta-Muricholic Acid (beta-MCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2[C@@H](O)[C@H](O)C4C3(CCC(O)C4)C)C"),
        ("obeticholic_acid", "Obeticholic Acid (6alpha-Ethyl-CDCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2C(O)C(CC)C4C3(CCC(O)C4)C)C"),
        ("nor_udca", "Nor-Ursodeoxycholic Acid (norUDCA)", "OC(=O)CC(C)C1CCC2C1(CCC3C2[C@@H](O)CC4C3(CCC(O)C4)C)C"),
        ("nor_cholic_acid", "Nor-Cholic Acid (norCA)", "OC(=O)CC(C)C1CCC2C1(C(O)CC3C2C(O)CC4C3(CCC(O)C4)C)C"),
        ("3_oxo_lca", "3-Oxo-Lithocholic Acid (3-oxoLCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2CCC4C3(CCC(=O)C4)C)C"),
        ("7_oxo_lca", "7-Oxo-Lithocholic Acid (7-ketoLCA)", "OC(=O)CCC(C)C1CCC2C1(CCC3C2C(=O)CC4C3(CCC(O)C4)C)C"),
        ("12_oxo_lca", "12-Oxo-Lithocholic Acid (12-ketoLCA)", "OC(=O)CCC(C)C1CCC2C1(C(=O)CC3C2CCC4C3(CCC(O)C4)C)C"),
        ("7_oxo_dca", "7-Oxo-Deoxycholic Acid (7-ketoDCA)", "OC(=O)CCC(C)C1CCC2C1(C(O)CC3C2C(=O)CC4C3(CCC(O)C4)C)C"),
        ("dehydrocholic_acid", "Dehydrocholic Acid (3,7,12-Trioxo-cholanic Acid)", "OC(=O)CCC(C)C1CCC2C1(C(=O)CC3C2C(=O)CC4C3(CCC(=O)C4)C)C"),
        ("thca", "3alpha,7alpha,12alpha-Trihydroxy-5beta-cholestanoic Acid (THCA)", "OC(=O)C(C)CCCC(C)C1CCC2C1(C(O)CC3C2C(O)CC4C3(CCC(O)C4)C)C"),
        ("dhca", "3alpha,7alpha-Dihydroxy-5beta-cholestanoic Acid (DHCA)", "OC(=O)C(C)CCCC(C)C1CCC2C1(CCC3C2C(O)CC4C3(CCC(O)C4)C)C"),
        ("ursocholic_acid", "Ursocholic Acid (UCA)", "OC(=O)CCC(C)C1CCC2C1(C(O)CC3C2[C@@H](O)CC4C3(CCC(O)C4)C)C"),
    ]
    ba_conjugates = [
        ("", "", "OC(=O)", "sage_teal"),
        ("glyco", "Glyco-", "OC(=O)CNC(=O)", "slate_blue"),
        ("tauro", "Tauro-", "OS(=O)(=O)CCNC(=O)", "dusty_plum"),
        ("me", "Methyl ", "COC(=O)", "muted_ochre"),
        ("et", "Ethyl ", "CCOC(=O)", "muted_ochre"),
        ("amide", "Amide of ", "NC(=O)", "lab_graphite"),
        ("ala", "Alanyl-", "OC(=O)C(C)NC(=O)", "sage_teal"),
        ("phe", "Phenylalanyl-", "OC(=O)C(Cc5ccccc5)NC(=O)", "terracotta"),
        ("leu", "Leucyl-", "OC(=O)C(CC(C)C)NC(=O)", "sage_teal"),
    ]
    for bsuf, btitle, bsmi in bile_acids:
        for csuf, cpref, chead, pal in ba_conjugates:
            if not under():
                break
            mod_smi = chead + bsmi[len("OC(=O)"):]
            id_s = f"ba_{csuf}_{bsuf}" if csuf else f"ba_{bsuf}"
            t_s = f"{cpref}{btitle}" if cpref else btitle
            col.add_smiles(
                id_s, t_s, mod_smi, cat_mol, "Bile Acids & Conjugates", pal,
                ["bile-acid", "steroid", "fxr-ligand", "microbiome-metabolite" if csuf in ("ala", "phe", "leu") else "hepatic"],
                ["CHEBI:3098", "LIPIDMAPS:ST0401"],
            )
        # Also 3-O-sulfate conjugate of primary/secondary bile acids
        if "CCC(O)C4" in bsmi and under():
            col.add_smiles(
                f"ba_{bsuf}_3sulfate",
                f"{btitle} 3-Sulfate",
                bsmi.replace("CCC(O)C4", "CCC(OS(=O)(=O)O)C4"),
                cat_mol,
                "Bile Acids & Conjugates",
                "terracotta",
                ["bile-acid", "bile-acid-sulfate", "detoxification"],
                ["CHEBI:3098", "LIPIDMAPS:ST0401"],
            )

    # 4D. Fat-Soluble Vitamins: Vitamin D (Secosteroids), Vitamin A (Retinoids & Carotenoids),
    #     Vitamin E (Tocopherols & Tocotrienols), Vitamin K (Naphthoquinones), Ubiquinones & Polyprenols
    vit_d_list = [
        ("vit_d3_cholecalciferol", "Vitamin D3 (Cholecalciferol)", "CC(C)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C"),
        ("vit_d2_ergocalciferol", "Vitamin D2 (Ergocalciferol)", "CC(C)C(C)/C=C/C(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C"),
        ("25_oh_d3_calcidiol", "25-Hydroxyvitamin D3 (Calcidiol)", "CC(C)(O)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C"),
        ("25_oh_d2", "25-Hydroxyvitamin D2", "CC(C)(O)C(C)/C=C/C(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C"),
        ("calcitriol_1_25_d3", "Calcitriol (1alpha,25-Dihydroxyvitamin D3)", "CC(C)(O)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3=C)C"),
        ("1_25_oh2_d2", "1alpha,25-Dihydroxyvitamin D2", "CC(C)(O)C(C)/C=C/C(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3=C)C"),
        ("24_25_oh2_d3", "24,25-Dihydroxyvitamin D3", "CC(C)(O)C(O)CCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C"),
        ("1_24_25_oh3_d3", "1alpha,24,25-Trihydroxyvitamin D3", "CC(C)(O)C(O)CCC(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3=C)C"),
        ("alfacalcidol", "Alfacalcidol (1alpha-Hydroxyvitamin D3)", "CC(C)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3=C)C"),
        ("doxercalciferol", "Doxercalciferol (1alpha-Hydroxyvitamin D2)", "CC(C)C(C)/C=C/C(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3=C)C"),
        ("paricalcitol", "Paricalcitol (19-Nor-1,25-dihydroxyvitamin D2)", "CC(C)(O)C(C)/C=C/C(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3)C"),
        ("calcipotriol", "Calcipotriol", "OC(C1CC1)/C=C/C(C)C2CCC3C2(CCCC3=CC=C4CC(O)CC(O)C4=C)C"),
        ("maxacalcitol", "Maxacalcitol (22-Oxacalcitriol)", "CC(C)(O)CCCOC(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3=C)C"),
        ("20_oh_d3", "20(S)-Hydroxyvitamin D3", "CC(C)CCCC(C)(O)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C"),
        ("20_23_oh2_d3", "20,23-Dihydroxyvitamin D3", "CC(C)CC(O)CC(C)(O)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C"),
        ("vit_d4", "Vitamin D4 (22,23-Dihydroergocalciferol)", "CC(C)C(C)CCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C"),
        ("vit_d5", "Vitamin D5 (Sitocalciferol)", "CCC(CCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)O)C)C(C)C"),
        ("calcitroic_acid", "Calcitroic Acid", "OC(=O)C(C)C1CCC2C1(CCCC2=CC=C3CC(O)CC(O)C3=C)C"),
        ("25_oh_d3_sulfate", "25-Hydroxyvitamin D3 3-Sulfate", "CC(C)(O)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)OS(=O)(=O)O)C"),
        ("vit_d3_acetate", "Cholecalciferol Acetate", "CC(C)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)OC(=O)C)C"),
        ("vit_d3_palmitate", "Cholecalciferol Palmitate", "CC(C)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)OC(=O)CCCCCCCCCCCCCCC)C"),
        ("previtamin_d3", "Previtamin D3", "CC(C)CCCC(C)C1CCC2=C(C=CC3=C(C)CC(O)CC3)CCC12C"),
    ]
    for suf, title, smi in vit_d_list:
        if not under():
            break
        col.add_smiles(
            f"vitd_{suf}", title, smi, cat_mol, "Vitamin D & Secosteroids", "sage_teal",
            ["vitamin-d", "secosteroid", "fat-soluble-vitamin", "vdr-ligand"],
            ["CHEBI:27300", "LIPIDMAPS:ST0302"],
        )

    # Vitamin A / Retinoids & Carotenoids
    retinoids = [
        ("all_trans_retinol", "All-trans-Retinol (Vitamin A1)", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C/CO)/C)/C"),
        ("11_cis_retinol", "11-cis-Retinol", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C\\C(=C/CO)/C)/C"),
        ("9_cis_retinol", "9-cis-Retinol", "CC1=C(C(CCC1)(C)C)/C=C/C(=C\\C=C/C(=C/CO)/C)/C"),
        ("13_cis_retinol", "13-cis-Retinol", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C\\CO)/C)/C"),
        ("all_trans_retinal", "All-trans-Retinal (Retinaldehyde)", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C/C=O)/C)/C"),
        ("11_cis_retinal", "11-cis-Retinal (Rhodopsin Chromophore)", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C\\C(=C/C=O)/C)/C"),
        ("9_cis_retinal", "9-cis-Retinal", "CC1=C(C(CCC1)(C)C)/C=C/C(=C\\C=C/C(=C/C=O)/C)/C"),
        ("13_cis_retinal", "13-cis-Retinal", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C\\C=O)/C)/C"),
        ("all_trans_retinoic_acid", "All-trans-Retinoic Acid (ATRA / Tretinoin)", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C/C(=O)O)/C)/C"),
        ("9_cis_retinoic_acid", "9-cis-Retinoic Acid (Alitretinoin)", "CC1=C(C(CCC1)(C)C)/C=C/C(=C\\C=C/C(=C/C(=O)O)/C)/C"),
        ("13_cis_retinoic_acid", "13-cis-Retinoic Acid (Isotretinoin)", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C\\C(=O)O)/C)/C"),
        ("4_oxo_retinoic_acid", "4-Oxo-Retinoic Acid", "CC1=C(C(CCC1=O)(C)C)/C=C/C(=C/C=C/C(=C/C(=O)O)/C)/C"),
        ("4_oh_retinoic_acid", "4-Hydroxy-Retinoic Acid", "CC1=C(C(CCC1O)(C)C)/C=C/C(=C/C=C/C(=C/C(=O)O)/C)/C"),
        ("3_4_didehydroretinol", "3,4-Didehydroretinol (Vitamin A2)", "CC1=C(C(CC=C1)(C)C)/C=C/C(=C/C=C/C(=C/CO)/C)/C"),
        ("acitretin", "Acitretin", "COc1c(C)cc(C)c(C)c1/C=C/C(=C/C=C/C(=C/C(=O)O)/C)/C"),
        ("etretinate", "Etretinate", "CCOC(=O)/C=C(\\C)/C=C/C=C(\\C)/C=C/c1c(C)cc(C)c(OC)c1C"),
        ("fenretinide", "Fenretinide (4-HPR)", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C/C(=O)Nc2ccc(O)cc2)/C)/C"),
        ("bexarotene", "Bexarotene (RXR Agonist)", "Cc1cc2c(cc1C(=C)c3ccc(C(=O)O)cc3)C(C)(C)CCC2(C)C"),
        ("beta_ionone", "beta-Ionone", "CC1=C(C(CCC1)(C)C)/C=C/C(=O)C"),
        ("alpha_ionone", "alpha-Ionone", "CC1=CCCC(C1/C=C/C(=O)C)(C)C"),
        ("abscisic_acid", "Abscisic Acid (ABA)", "CC1=CC(=O)CC(C)(C)C1(O)/C=C/C(=C\\C(=O)O)/C"),
        ("beta_apo_8_carotenal", "beta-Apo-8'-carotenal", "CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C/C=C/C=C(/C=C/C=C(/C=O)\\C)\\C)/C)/C"),
        ("crocetin", "Crocetin", "CC(=CC=CC=C(C)C=CC=C(C)C(=O)O)C=CC=C(C)C(=O)O"),
        ("norbixin", "Norbixin", "CC(=CC=CC=C(C)C=CC=C(C)C=CC(=O)O)C=CC=C(C)C=CC(=O)O"),
        ("bixin", "Bixin", "COC(=O)C=CC(=CC=CC(=CC=CC=C(C)C=CC=C(C)C=CC(=O)O)C)C"),
        ("beta_carotene", "beta-Carotene", "CC1=C(C(CCC1)(C)C)C=CC(=CC=CC(=CC=CC=C(C)C=CC=C(C)C=CC2=C(CCCC2(C)C)C)C)C"),
        ("lycopene", "Lycopene", "CC(=CCCC(=CC=CC(=CC=CC(=CC=CC=C(C)C=CC=C(C)C=CC=C(C)CCC=C(C)C)C)C)C)C"),
        ("zeaxanthin", "Zeaxanthin", "CC1=C(C(CC(O)C1)(C)C)C=CC(=CC=CC(=CC=CC=C(C)C=CC=C(C)C=CC2=C(CC(O)CC2(C)C)C)C)C"),
        ("astaxanthin", "Astaxanthin", "CC1=C(C(CC(O)C1=O)(C)C)C=CC(=CC=CC(=CC=CC=C(C)C=CC=C(C)C=CC2=C(C(=O)C(O)CC2(C)C)C)C)C"),
        ("canthaxanthin", "Canthaxanthin", "CC1=C(C(CCC1=O)(C)C)C=CC(=CC=CC(=CC=CC=C(C)C=CC=C(C)C=CC2=C(C(=O)CCC2(C)C)C)C)C"),
    ]
    for suf, title, smi in retinoids:
        if not under():
            break
        col.add_smiles(
            f"vita_{suf}", title, smi, cat_mol, "Vitamin A, Retinoids & Carotenoids", "terracotta",
            ["vitamin-a", "retinoid", "carotenoid" if "carot" in suf or "xanth" in suf or "lycop" in suf else "fat-soluble-vitamin"],
            ["CHEBI:26537", "LIPIDMAPS:PR0109"],
        )

    # Retinyl esters (C2..C20)
    for n in (2, 3, 4, 6, 8, 10, 12, 14, 16, 18, 20):
        if not under():
            break
        stem = {2: "Acetate", 3: "Propionate"}.get(n) or (FA_NAMES[n] + "ate")
        chain = "C" * (n - 1)
        col.add_smiles(
            f"vita_retinyl_c{n}_0",
            f"Retinyl {stem} (Vitamin A Ester)",
            f"CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C/COC(=O){chain})/C)/C",
            cat_mol,
            "Vitamin A, Retinoids & Carotenoids",
            "terracotta",
            ["vitamin-a", "retinyl-ester", "retinoid"],
            ["CHEBI:26537", "LIPIDMAPS:PR0109"],
        )

    # Vitamin E: alpha-, beta-, gamma-, delta-Tocopherols, Tocotrienols, Trolox, CEHCs & Esters
    chromanol_rings = [
        ("alpha", "alpha-", "Cc1c(C)c2OC(C)(", ")CCc2c(C)c1O"),
        ("beta", "beta-", "Cc1cc(C)c2c(c1O)CCC(C)(", ")O2"),
        ("gamma", "gamma-", "Cc1c(C)c2OC(C)(", ")CCc2cc1O"),
        ("delta", "delta-", "Cc1cc2OC(C)(", ")CCc2cc1O"),
    ]
    # Phytyl tail (saturated tocopherol), trienyl tail (tocotrienol), truncated homologs, CEHC, Trolox
    vite_tails = [
        ("tocopherol", "Tocopherol", "CCCC(C)CCCC(C)CCCC(C)C", "Vitamin E (Tocopherols & Tocotrienols)"),
        ("tocotrienol", "Tocotrienol", "CC/C=C(\\C)CC/C=C(\\C)CC/C=C(C)C", "Vitamin E (Tocopherols & Tocotrienols)"),
        ("tocomonoenol", "Tocomonoenol", "CCCC(C)CCCC(C)CCC=C(C)C", "Vitamin E (Tocopherols & Tocotrienols)"),
        ("cehc", "CEHC (Carboxyethyl Hydroxychroman)", "CCC(=O)O", "Vitamin E Metabolites"),
        ("cmbhc", "CMBHC (Carboxymethylbutyl Hydroxychroman)", "CCCC(C)CC(=O)O", "Vitamin E Metabolites"),
        ("trolox_analog", "Chroman-2-carboxylic Acid", "C(=O)O", "Vitamin E Analogs"),
        ("c6_chromanol", "Hexyl-Chromanol", "CCCCCC", "Vitamin E Analogs"),
        ("c10_chromanol", "Decyl-Chromanol", "CCCCCCCCCC", "Vitamin E Analogs"),
    ]
    for isuf, ipref, rleft, rright in chromanol_rings:
        for tsuf, tname, tchain, coll in vite_tails:
            if not under():
                break
            if isuf == "beta":
                smi = f"Cc1cc(C)c2c(c1O)CCC(C)({tchain})O2"
            else:
                smi = f"{rleft}{tchain}{rright}"
            col.add_smiles(
                f"vite_{isuf}_{tsuf}",
                f"{ipref}{tname}",
                smi,
                cat_mem if tsuf in ("tocopherol", "tocotrienol") else cat_mol,
                coll,
                "muted_ochre",
                ["vitamin-e", tsuf, "antioxidant", "fat-soluble-vitamin"],
                ["CHEBI:33234", "LIPIDMAPS:PR0202"],
            )

    # alpha-Tocopheryl esters (acetate, succinate, nicotinate, phosphate, propionate, butyrate, hexanoate, octanoate)
    toco_esters = [
        ("acetate", "Acetate", "OC(=O)C"),
        ("propionate", "Propionate", "OC(=O)CC"),
        ("butyrate", "Butyrate", "OC(=O)CCC"),
        ("succinate", "Succinate", "OC(=O)CCC(=O)O"),
        ("nicotinate", "Nicotinate", "OC(=O)c3cccnc3"),
        ("phosphate", "Phosphate", "OP(=O)(O)O"),
        ("hexanoate", "Hexanoate", "OC(=O)CCCCC"),
        ("octanoate", "Octanoate", "OC(=O)CCCCCCC"),
    ]
    for esuf, ename, egrp in toco_esters:
        if not under():
            break
        col.add_smiles(
            f"vite_alpha_tocopheryl_{esuf}",
            f"alpha-Tocopheryl {ename}",
            f"Cc1c(C)c2OC(C)(CCCC(C)CCCC(C)CCCC(C)C)CCc2c(C)c1{egrp}",
            cat_mol,
            "Vitamin E (Tocopherols & Tocotrienols)",
            "muted_ochre",
            ["vitamin-e", "tocopheryl-ester", "antioxidant"],
            ["CHEBI:33234", "LIPIDMAPS:PR0202"],
        )

    # Vitamin K (Phylloquinone K1, Menaquinones MK-1..MK-10, Menadione K3, Menadiol K4, Epoxides)
    vit_k_fixed = [
        ("k1_phylloquinone", "Vitamin K1 (Phylloquinone)", "CC1=C(C(=O)c2ccccc2C1=O)C/C=C(\\C)CCCC(C)CCCC(C)CCCC(C)C"),
        ("k1_epoxide", "Vitamin K1 2,3-Epoxide", "CC12OC2(C(=O)c3ccccc3C1=O)C/C=C(\\C)CCCC(C)CCCC(C)CCCC(C)C"),
        ("k3_menadione", "Vitamin K3 (Menadione)", "CC1=CC(=O)c2ccccc2C1=O"),
        ("k4_menadiol", "Vitamin K4 (Menadiol)", "Cc1cc(O)c2ccccc2c1O"),
        ("k4_diacetate", "Menadiol Diacetate", "Cc1cc(OC(=O)C)c2ccccc2c1OC(=O)C"),
        ("k4_diphosphate", "Menadiol Diphosphate", "Cc1cc(OP(=O)(O)O)c2ccccc2c1OP(=O)(O)O"),
        ("k4_disulfate", "Menadiol Disulfate", "Cc1cc(OS(=O)(=O)O)c2ccccc2c1OS(=O)(=O)O"),
        ("lawsone", "Lawsone (2-Hydroxy-1,4-naphthoquinone)", "OC1=CC(=O)c2ccccc2C1=O"),
        ("juglone", "Juglone (5-Hydroxy-1,4-naphthoquinone)", "O=C1C=CC(=O)c2c(O)cccc12"),
        ("plumbagin", "Plumbagin (5-Hydroxy-2-methyl-1,4-naphthoquinone)", "CC1=CC(=O)c2c(O)cccc2C1=O"),
        ("lapachol", "Lapachol", "CC(=CCC1=C(O)C(=O)c2ccccc2C1=O)C"),
    ]
    for suf, title, smi in vit_k_fixed:
        if not under():
            break
        col.add_smiles(
            f"vitk_{suf}", title, smi, cat_mol, "Vitamin K & Naphthoquinones", "sage_teal",
            ["vitamin-k", "naphthoquinone", "fat-soluble-vitamin", "coagulation"],
            ["CHEBI:28384", "LIPIDMAPS:PR0203"],
        )
    # Menaquinones MK-1 .. MK-10 & their epoxides (MK-1..MK-6)
    for k in range(1, 11):
        if not under():
            break
        prenyl = "CC=C(C)C" if k == 1 else ("CC=C(C)C" * (k - 1) + "CC=C(C)C")
        # Build exact isoprenyl tail: (CC=C(C)C) repeated k times
        tail = "CC=C(C)" * (k - 1) + "CC=C(C)C"
        col.add_smiles(
            f"vitk_mk_{k}",
            f"Menaquinone-{k} (Vitamin K2, MK-{k})",
            f"CC1=C(C(=O)c2ccccc2C1=O){tail}",
            cat_mem if k >= 4 else cat_mol,
            "Vitamin K & Naphthoquinones",
            "sage_teal",
            ["vitamin-k", "menaquinone", f"mk-{k}", "fat-soluble-vitamin"],
            ["CHEBI:28384", "LIPIDMAPS:PR0203"],
        )
        if k <= 6 and under():
            col.add_smiles(
                f"vitk_mk_{k}_epoxide",
                f"Menaquinone-{k} 2,3-Epoxide",
                f"CC12OC2(C(=O)c3ccccc3C1=O){tail}",
                cat_mol,
                "Vitamin K & Naphthoquinones",
                "sage_teal",
                ["vitamin-k", "menaquinone-epoxide", f"mk-{k}"],
                ["CHEBI:28384", "LIPIDMAPS:PR0203"],
            )

    # 4E. Ubiquinones (CoQ1..CoQ10), Ubiquinols, Plastoquinones, Rhodoquinones & Polyprenols / Prenyl Pyrophosphates
    for k in range(1, 11):
        if not under():
            break
        tail = "CC=C(C)" * (k - 1) + "CC=C(C)C"
        # Ubiquinone (CoQ_k)
        col.add_smiles(
            f"coq_{k}_ubiquinone",
            f"Coenzyme Q{k} (Ubiquinone-{k})",
            f"COC1=C(OC)C(=O)C(C)=C({tail})C1=O",
            cat_mem,
            "Ubiquinones & Electron Carriers",
            "muted_ochre",
            ["ubiquinone", "coenzyme-q", f"coq{k}", "electron-transport-chain"],
            ["CHEBI:16389", "LIPIDMAPS:PR0201"],
        )
        # Ubiquinol (reduced CoQ_k H2)
        col.add_smiles(
            f"coq_{k}_ubiquinol",
            f"Ubiquinol-{k} (Reduced CoQ{k}H2)",
            f"COc1c(OC)c(O)c(C)c({tail})c1O",
            cat_mem,
            "Ubiquinones & Electron Carriers",
            "sage_teal",
            ["ubiquinol", "coenzyme-q", f"coq{k}h2", "antioxidant"],
            ["CHEBI:17976", "LIPIDMAPS:PR0201"],
        )
        # Plastoquinone (PQ-k)
        if k <= 9 and under():
            col.add_smiles(
                f"pq_{k}_plastoquinone",
                f"Plastoquinone-{k} (PQ-{k})",
                f"CC1=C(C)C(=O)C=C({tail})C1=O",
                cat_mem,
                "Ubiquinones & Electron Carriers",
                "sage_teal",
                ["plastoquinone", "photosynthesis", "prenylquinone"],
                ["CHEBI:26151", "LIPIDMAPS:PR0201"],
            )
        # Rhodoquinone (RQ-k)
        if k <= 8 and under():
            col.add_smiles(
                f"rq_{k}_rhodoquinone",
                f"Rhodoquinone-{k} (RQ-{k})",
                f"COC1=C(N)C(=O)C(C)=C({tail})C1=O",
                cat_mem,
                "Ubiquinones & Electron Carriers",
                "dusty_plum",
                ["rhodoquinone", "anaerobic-respiration", "prenylquinone"],
                ["CHEBI:26561", "LIPIDMAPS:PR0201"],
            )

    # Idebenone, Decylubiquinone & Polyprenols / Prenyl Pyrophosphates / Squalene
    prenols = [
        ("idebenone", "Idebenone (CoQ10 Analog)", "COC1=C(OC)C(=O)C(C)=C(CCCCCCCCCCO)C1=O"),
        ("decylubiquinone", "Decylubiquinone", "COC1=C(OC)C(=O)C(C)=C(CCCCCCCCCC)C1=O"),
        ("ipp", "Isopentenyl Pyrophosphate (IPP)", "C=C(C)CCOP(=O)(O)OP(=O)(O)O"),
        ("dmapp", "Dimethylallyl Pyrophosphate (DMAPP)", "CC(=CCOP(=O)(O)OP(=O)(O)O)C"),
        ("gpp", "Geranyl Pyrophosphate (GPP)", "CC(=CCC/C(=C/COP(=O)(O)OP(=O)(O)O)/C)C"),
        ("fpp", "Farnesyl Pyrophosphate (FPP)", "CC(=CCC/C(=C/CC/C(=C/COP(=O)(O)OP(=O)(O)O)/C)/C)C"),
        ("ggpp", "Geranylgeranyl Pyrophosphate (GGPP)", "CC(=CCC/C(=C/CC/C(=C/CC/C(=C/COP(=O)(O)OP(=O)(O)O)/C)/C)/C)C"),
        ("geraniol", "Geraniol", "CC(=CCC/C(=C/CO)/C)C"),
        ("nerol", "Nerol", "CC(=CCC/C(=C\\CO)/C)C"),
        ("linalool", "Linalool", "CC(=CCCC(C)(O)C=C)C"),
        ("citronellol", "Citronellol", "CC(=CCCC(C)CCO)C"),
        ("farnesol", "Farnesol", "CC(=CCC/C(=C/CC/C(=C/CO)/C)/C)C"),
        ("geranylgeraniol", "Geranylgeraniol", "CC(=CCC/C(=C/CC/C(=C/CC/C(=C/CO)/C)/C)/C)C"),
        ("geranylfarnesol", "Geranylfarnesol", "CC(=CCC=C(C)CCC=C(C)CCC=C(C)CCC=C(C)CO)C"),
        ("phytol", "Phytol", "CC(C)CCCC(C)CCCC(C)CCC/C(=C/CO)/C"),
        ("squalene", "Squalene", "CC(=CCC/C(=C/CC/C(=C/CCC=C(C)CCC=C(C)CCC=C(C)C)/C)/C)C"),
        ("2_3_oxidosqualene", "2,3-Oxidosqualene", "CC1(C)OC1CCC(=CCCC(=CCCC=C(C)CCC=C(C)CCC=C(C)C)C)C"),
        ("solanesol", "Solanesol (C45 Polyprenol)", "CC(=CCCC(=CCCC(=CCCC(=CCCC(=CCCC(=CCCC(=CCCC(=CCCC(=CCO)C)C)C)C)C)C)C)C)C"),
        ("mevalonic_acid", "Mevalonic Acid", "CC(O)(CCO)CC(=O)O"),
        ("mevalonolactone", "Mevalonolactone", "CC1(O)CCOC(=O)C1"),
        ("hmg_coa_core", "3-Hydroxy-3-methylglutaric Acid (HMG)", "CC(O)(CC(=O)O)CC(=O)O"),
    ]
    for suf, title, smi in prenols:
        if not under():
            break
        col.add_smiles(
            f"prenol_{suf}", title, smi, cat_mol, "Isoprenoids & Polyprenols", "sage_teal",
            ["isoprenoid", "prenol", "mevalonate-pathway"],
            ["CHEBI:24913", "LIPIDMAPS:PR01"],
        )

    # Extra steroid sulfates / glucuronides / oxo-steroids / phytostanols to reach ~900 Pillar 4 budget
    extra_steroids = [
        ("stigmastanol", "Stigmastanol (Sitostanol)", "CCC(CCC(C)C1CCC2C1(CCC3C2CCC4C3(CCC(C4)O)C)C)C(C)C"),
        ("campestanol", "Campestanol", "CC(C)C(C)CCC(C)C1CCC2C1(CCC3C2CCC4C3(CCC(C4)O)C)C"),
        ("ergostanol", "Ergostanol", "CC(C)C(C)CCC(C)C1CCC2C1(CCC3C2CCC4C3(CCC(C4)O)C)C"),
        ("beta_sitosterol_acetate", "beta-Sitosteryl Acetate", "CCC(CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)C)C)C)C(C)C"),
        ("beta_sitosterol_palmitate", "beta-Sitosteryl Palmitate", "CCC(CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)CCCCCCCCCCCCCCC)C)C)C(C)C"),
        ("beta_sitosterol_oleate", "beta-Sitosteryl Oleate", "CCC(CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)CCCCCCC/C=C\\CCCCCCCC)C)C)C(C)C"),
        ("stigmasteryl_acetate", "Stigmasteryl Acetate", "CCC(/C=C/C(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)C)C)C)C(C)C"),
        ("campesteryl_acetate", "Campesteryl Acetate", "CC(C)C(C)CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)C)C)C"),
        ("ergosteryl_acetate", "Ergosteryl Acetate", "CC(C)C(C)/C=C/C(C)C1CCC2C1(CCC3C2=CC=C4C3(CCC(C4)OC(=O)C)C)C"),
        ("diosgenin", "Diosgenin (Steroid Sapogenin)", "CC1CCC2(OC1)OC3CC4C5CC=C6CC(O)CCC6(C)C5CCC4(C)C3C2C"),
        ("solasodine", "Solasodine (Steroidal Alkaloid)", "CC1CCC2(NC1)OC3CC4C5CC=C6CC(O)CCC6(C)C5CCC4(C)C3C2C"),
        ("digitoxigenin", "Digitoxigenin (Cardenolide Aglycone)", "CC12CCC(O)CC1CCC3C2CCC4(C)C(C5=CC(=O)OC5)CCC34O"),
        ("bufalin", "Bufalin (Bufadienolide)", "CC12CCC(O)CC1CCC3C2CCC4(C)C(c5ccc(=O)oc5)CCC34O"),
        ("ecdysone", "Ecdysone (Insect Molting Steroid)", "CC(C)(O)CCC(O)C(C)C1CCC2(O)C3=CC(=O)C4CC(O)C(O)CC4(C)C3CCC12C"),
        ("20_hydroxyecdysone", "20-Hydroxyecdysone", "CC(C)(O)CCC(O)C(C)(O)C1CCC2(O)C3=CC(=O)C4CC(O)C(O)CC4(C)C3CCC12C"),
        ("brassinolide", "Brassinolide (Plant Brassinosteroid)", "CC(C)C(C)C(O)C(O)C(C)C1CCC2C3COC(=O)C4CC(O)C(O)CC4(C)C3CCC12C"),
        ("castasterone", "Castasterone (Plant Brassinosteroid)", "CC(C)C(C)C(O)C(O)C(C)C1CCC2C3CC(=O)C4CC(O)C(O)CC4(C)C3CCC12C"),
    ]
    for suf, title, smi in extra_steroids:
        if not under():
            break
        col.add_smiles(
            f"sterol_{suf}", title, smi, cat_mol, "Phytosterols & Bioactive Steroids", "muted_ochre",
            ["sterol", "steroid", "bioactive-lipid"], ["CHEBI:15889", "LIPIDMAPS:ST01"],
        )

    # Systematic Alkyl-Esters of Cholesterol, Ergosterol, Sitosterol, Campesterol, Stigmasterol (odd & branched)
    sterol_cores = [
        ("sitosteryl", "beta-Sitosteryl", "CCC(CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)", ")C)C)C(C)C"),
        ("campesteryl", "Campesteryl", "CC(C)C(C)CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)", ")C)C"),
        ("stigmasteryl", "Stigmasteryl", "CCC(/C=C/C(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)", ")C)C)C(C)C"),
        ("ergosteryl", "Ergosteryl", "CC(C)C(C)/C=C/C(C)C1CCC2C1(CCC3C2=CC=C4C3(CCC(C4)OC(=O)", ")C)C"),
        ("cholestanyl", "5alpha-Cholestanyl", "CC(C)CCCC(C)C1CCC2C1(CCC3C2CCC4C3(CCC(C4)OC(=O)", ")C)C"),
        ("desmosteryl", "Desmosteryl", "CC(=CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)", ")C)C)C"),
    ]
    for s_key, s_name, s_left, s_right in sterol_cores:
        for n in (3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 16, 18):
            if not under():
                break
            chain = "C" * (n - 1)
            stem = {3: "Propionate"}.get(n) or (FA_NAMES[n] + "ate")
            col.add_smiles(
                f"se_{s_key}_c{n}_0",
                f"{s_name} {stem} (Sterol Ester)",
                f"{s_left}{chain}{s_right}",
                cat_mol,
                "Sterol Esters",
                "muted_ochre",
                ["sterol-ester", "phytosterol-ester", f"c{n}:0"],
                ["CHEBI:17002", "LIPIDMAPS:ST0102"],
            )

    # Systematic Prenyl/Alkyl Ubiquinone & Menaquinone side-chain & ring-modified analogs
    for n in range(4, 21):
        if not under():
            break
        col.add_smiles(
            f"coq_alkyl_c{n}",
            f"2-Alkyl-Ubiquinone (C{n} Side Chain)",
            f"COC1=C(OC)C(=O)C(C)=C({'C'*n})C1=O",
            cat_mem,
            "Ubiquinones & Electron Carriers",
            "muted_ochre",
            ["ubiquinone-analog", "quinone", "mitochondria"],
            ["CHEBI:16389", "LIPIDMAPS:PR0201"],
        )
        col.add_smiles(
            f"vitk_alkyl_c{n}",
            f"2-Methyl-3-alkyl-1,4-naphthoquinone (C{n} Vitamin K Analog)",
            f"CC1=C(C(=O)c2ccccc2C1=O){'C'*n}",
            cat_mol,
            "Vitamin K & Naphthoquinones",
            "sage_teal",
            ["vitamin-k-analog", "naphthoquinone"],
            ["CHEBI:28384", "LIPIDMAPS:PR0203"],
        )

    # Retinoic acid esters & amides
    for n in range(1, 13):
        if not under():
            break
        col.add_smiles(
            f"vita_ra_ester_c{n}",
            f"All-trans-Retinoic Acid C{n} Alkyl Ester",
            f"CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C/C(=O)O{'C'*n})/C)/C",
            cat_mol,
            "Vitamin A, Retinoids & Carotenoids",
            "terracotta",
            ["retinoid", "retinoic-acid-ester"],
            ["CHEBI:26537", "LIPIDMAPS:PR0109"],
        )
        col.add_smiles(
            f"vita_ra_amide_c{n}",
            f"N-Alkyl-All-trans-Retinamide (C{n})",
            f"CC1=C(C(CCC1)(C)C)/C=C/C(=C/C=C/C(=C/C(=O)N{'C'*n})/C)/C",
            cat_mol,
            "Vitamin A, Retinoids & Carotenoids",
            "terracotta",
            ["retinoid", "retinamide"],
            ["CHEBI:26537", "LIPIDMAPS:PR0109"],
        )

    # Oxysterol 3-O-acyl esters (7-ketocholesterol, 25-OH-cholesterol, 27-OH-cholesterol, 24S-OH-cholesterol)
    oxysterol_cores = [
        ("7_keto_chol", "7-Ketocholesteryl", "CC(C)CCCC(C)C1CCC2C1(CCC3C2C(=O)C=C4C3(CCC(C4)OC(=O)", ")C)C"),
        ("25_oh_chol", "25-Hydroxycholesteryl", "CC(C)(O)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)", ")C)C"),
        ("27_oh_chol", "27-Hydroxycholesteryl", "OCC(C)CCCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)", ")C)C"),
        ("24s_oh_chol", "24(S)-Hydroxycholesteryl", "CC(C)C(O)CCC(C)C1CCC2C1(CCC3C2CC=C4C3(CCC(C4)OC(=O)", ")C)C"),
        ("7a_oh_chol", "7alpha-Hydroxycholesteryl", "CC(C)CCCC(C)C1CCC2C1(CCC3C2C(O)C=C4C3(CCC(C4)OC(=O)", ")C)C"),
    ]
    for ox_key, ox_name, ox_left, ox_right in oxysterol_cores:
        for n in (2, 3, 4, 6, 8, 10, 12, 14, 16, 18):
            if not under():
                break
            chain = "C" * (n - 1)
            stem = {2: "Acetate", 3: "Propionate"}.get(n) or (FA_NAMES[n] + "ate")
            col.add_smiles(
                f"oxse_{ox_key}_c{n}_0",
                f"{ox_name} {stem}",
                f"{ox_left}{chain}{ox_right}",
                cat_mol,
                "Oxysterol Esters",
                "muted_ochre",
                ["oxysterol", "sterol-ester", f"c{n}:0"],
                ["CHEBI:17002", "LIPIDMAPS:ST0102"],
            )

    # Gut-microbiome amino-acid conjugated bile acids (MCBAs: Val, Ile, Tyr, Trp, Ser, Glu, Pro, Gly-ester)
    mcba_heads = [
        ("val", "Valyl-", "OC(=O)C(C(C)C)NC(=O)", "sage_teal"),
        ("ile", "Isoleucyl-", "OC(=O)C(C(C)CC)NC(=O)", "sage_teal"),
        ("tyr", "Tyrosyl-", "OC(=O)C(Cc5ccc(O)cc5)NC(=O)", "terracotta"),
        ("trp", "Tryptophanyl-", "OC(=O)C(Cc5c[nH]c6ccccc56)NC(=O)", "dusty_plum"),
        ("ser", "Serinyl-", "OC(=O)C(CO)NC(=O)", "slate_blue"),
        ("glu", "Glutamyl-", "OC(=O)CCC(C(=O)O)NC(=O)", "dusty_plum"),
        ("pro", "Prolyl-", "OC(=O)C5CCCN5C(=O)", "muted_ochre"),
    ]
    for bsuf, btitle, bsmi in bile_acids[:10]:
        for csuf, cpref, chead, pal in mcba_heads:
            if not under():
                break
            mod_smi = chead + bsmi[len("OC(=O)"):]
            col.add_smiles(
                f"mcba_{csuf}_{bsuf}",
                f"{cpref}{btitle} (Microbial Bile Acid Conjugate)",
                mod_smi,
                cat_mol,
                "Bile Acids & Conjugates",
                pal,
                ["bile-acid", "microbial-bile-acid", "microbiome-metabolite"],
                ["CHEBI:3098", "LIPIDMAPS:ST0401"],
            )

    # Vitamin D3, D2 & 25-OH-D3 C3-acyl esters + beta/gamma/delta-Tocopheryl esters
    for dkey, dname, dbase in [
        ("d3", "Cholecalciferol", "CC(C)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)OC(=O){ch})C"),
        ("d2", "Ergocalciferol", "CC(C)C(C)/C=C/C(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)OC(=O){ch})C"),
        ("25oh_d3", "Calcidiol", "CC(C)(O)CCCC(C)C1CCC2C1(CCCC2=CC=C3CC(CCC3=C)OC(=O){ch})C"),
    ]:
        for n in (3, 4, 6, 8, 10, 12, 14, 18):
            if not under():
                break
            stem = {3: "Propionate"}.get(n) or (FA_NAMES[n] + "ate")
            col.add_smiles(
                f"vitd_{dkey}_ester_c{n}_0",
                f"{dname} {stem}",
                dbase.format(ch="C" * (n - 1)),
                cat_mol,
                "Vitamin D & Secosteroids",
                "sage_teal",
                ["vitamin-d", "secosteroid", "vitamin-d-ester"],
                ["CHEBI:27300", "LIPIDMAPS:ST0302"],
            )

    for isuf, ipref, tbase in [
        ("beta", "beta-", "Cc1cc(C)c2c(c1{grp})CCC(C)(CCCC(C)CCCC(C)CCCC(C)C)O2"),
        ("gamma", "gamma-", "Cc1c(C)c2OC(C)(CCCC(C)CCCC(C)CCCC(C)C)CCc2cc1{grp}"),
        ("delta", "delta-", "Cc1cc2OC(C)(CCCC(C)CCCC(C)CCCC(C)C)CCc2cc1{grp}"),
    ]:
        for esuf, ename, egrp in toco_esters:
            if not under():
                break
            col.add_smiles(
                f"vite_{isuf}_tocopheryl_{esuf}",
                f"{ipref}Tocopheryl {ename}",
                tbase.format(grp=egrp),
                cat_mol,
                "Vitamin E (Tocopherols & Tocotrienols)",
                "muted_ochre",
                ["vitamin-e", "tocopheryl-ester", "antioxidant"],
                ["CHEBI:33234", "LIPIDMAPS:PR0202"],
            )

    # Steroid hormone sulfates & glucuronides (DHEA, Testosterone, DHT, Androsterone, Cortisol, Corticosterone, Estriol)
    hormone_conj = [
        ("testosterone_sulfate", "Testosterone 17beta-Sulfate", "CC12CCC3C(C1CCC2OS(=O)(=O)O)CCC4=CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("testosterone_glucuronide", "Testosterone 17beta-Glucuronide", "CC12CCC3C(C1CCC2OC5OC(C(=O)O)C(O)C(O)C5O)CCC4=CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("dht_sulfate", "5alpha-DHT 17beta-Sulfate", "CC12CCC3C(C1CCC2OS(=O)(=O)O)CCC4CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("dht_glucuronide", "5alpha-DHT 17beta-Glucuronide", "CC12CCC3C(C1CCC2OC5OC(C(=O)O)C(O)C(O)C5O)CCC4CC(=O)CCC34C", "Androgens", "slate_blue"),
        ("androsterone_sulfate", "Androsterone 3-Sulfate", "CC12CCC3C(C1CCC2=O)CCC4CC(OS(=O)(=O)O)CCC34C", "Androgens", "slate_blue"),
        ("androsterone_glucuronide", "Androsterone 3-Glucuronide", "CC12CCC3C(C1CCC2=O)CCC4CC(OC5OC(C(=O)O)C(O)C(O)C5O)CCC34C", "Androgens", "slate_blue"),
        ("cortisol_21_sulfate", "Cortisol 21-Sulfate", "CC12CC(O)C3C(C1CCC2(O)C(=O)COS(=O)(=O)O)CCC4=CC(=O)CCC34C", "Corticosteroids", "terracotta"),
        ("cortisol_21_glucuronide", "Cortisol 21-Glucuronide", "CC12CC(O)C3C(C1CCC2(O)C(=O)COC5OC(C(=O)O)C(O)C(O)C5O)CCC4=CC(=O)CCC34C", "Corticosteroids", "terracotta"),
        ("corticosterone_21_sulfate", "Corticosterone 21-Sulfate", "CC12CC(O)C3C(C1CCC2C(=O)COS(=O)(=O)O)CCC4=CC(=O)CCC34C", "Corticosteroids", "terracotta"),
        ("estriol_3_sulfate", "Estriol 3-Sulfate", "CC12CCC3C(C1CC(O)C2O)CCC4=C3C=CC(=C4)OS(=O)(=O)O", "Estrogens", "dusty_plum"),
        ("estriol_16_glucuronide", "Estriol 16alpha-Glucuronide", "CC12CCC3C(C1CC(OC5OC(C(=O)O)C(O)C(O)C5O)C2O)CCC4=C3C=CC(=C4)O", "Estrogens", "dusty_plum"),
        ("allopregnanolone_sulfate", "Allopregnanolone Sulfate", "CC(=O)C1CCC2C1(CCC3C2CCC4CC(OS(=O)(=O)O)CCC34C)C", "Neurosteroids", "dusty_plum"),
        ("pregnanediol_glucuronide", "Pregnanediol 3-Glucuronide", "CC(O)C1CCC2C1(CCC3C2CCC4CC(OC5OC(C(=O)O)C(O)C(O)C5O)CCC34C)C", "Pregnanes & Progestogens", "slate_blue"),
    ]
    for suf, title, smi, coll, pal in hormone_conj:
        if not under():
            break
        col.add_smiles(
            f"hormone_{suf}", title, smi, cat_mol, coll, pal,
            ["steroid-hormone", "steroid-conjugate", "endocrine"],
            ["CHEBI:26764", "LIPIDMAPS:ST02"],
        )

    return len(col.records) - start


# ---------------------------------------------------------------------------
# Overflow / Top-up helper (strictly chemically distinct lipids if any pillar < budget)
# ---------------------------------------------------------------------------

def generate_topup_distinct_lipids(col: ShardCollector) -> int:
    """Fill any remaining slots up to TARGET_COUNT with genuine, structurally distinct lipids
    (additional hairpin phospholipid/sphingolipid chain pairings & unsaturated oxylipins)."""
    added = 0
    # 1. Additional hairpin phospholipids with odd-chain / cis-desaturated pairings (all <= 16 carbons!)
    extra_hgs = [
        ("PC", "Phosphatidylcholine", "Glycerophosphocholines", "slate_blue", "LIPIDMAPS:GP0101"),
        ("PE", "Phosphatidylethanolamine", "Glycerophosphoethanolamines", "sage_teal", "LIPIDMAPS:GP0201"),
        ("PS", "Phosphatidylserine", "Glycerophosphoserines", "terracotta", "LIPIDMAPS:GP0301"),
        ("PI", "Phosphatidylinositol", "Glycerophosphoinositols", "dusty_plum", "LIPIDMAPS:GP0601"),
        ("PIP", "Phosphatidylinositol Monophosphate (PIP)", "Phosphoinositides", "dusty_plum", "LIPIDMAPS:GP0701"),
        ("PIP2", "Phosphatidylinositol 4,5-Bisphosphate (PIP2)", "Phosphoinositides", "dusty_plum", "LIPIDMAPS:GP0801"),
        ("PIP3", "Phosphatidylinositol 3,4,5-Trisphosphate (PIP3)", "Phosphoinositides", "terracotta", "LIPIDMAPS:GP0901"),
        ("PA", "Phosphatidic Acid", "Glycerophosphates", "muted_ochre", "LIPIDMAPS:GP1001"),
        ("PG", "Phosphatidylglycerol", "Glycerophosphoglycerols", "sage_teal", "LIPIDMAPS:GP0401"),
        ("SM", "Sphingomyelin", "Sphingomyelins", "slate_blue", "LIPIDMAPS:SP0301"),
        ("CER", "Ceramide", "Ceramides", "terracotta", "LIPIDMAPS:SP0201"),
    ]
    extra_sn1 = [
        (9, (), "9_0"), (11, (), "11_0"), (13, (), "13_0"),
        (14, (5,), "14_1_5z"), (14, (7,), "14_1_7z"),
        (15, (9,), "15_1_9z"), (16, (5,), "16_1_5z"), (16, (11,), "16_1_11z"),
    ]
    extra_sn2 = [
        (9, (), "9_0"), (11, (), "11_0"), (13, (), "13_0"), (15, (), "15_0"),
        (14, (5,), "14_1_5z"), (14, (7,), "14_1_7z"), (14, (5, 8), "14_2_5z_8z"),
        (15, (9,), "15_1_9z"), (16, (5,), "16_1_5z"), (16, (6,), "16_1_6z"),
        (16, (11,), "16_1_11z"), (16, (6, 9), "16_2_6z_9z"), (16, (7, 10), "16_2_7z_10z"),
        (16, (6, 9, 12), "16_3_6z_9z_12z"),
    ]
    for hg, hg_full, coll, pal, lm_id in extra_hgs:
        for c1, cis1, lbl1 in extra_sn1:
            for c2, cis2, lbl2 in extra_sn2:
                if col.full():
                    return added
                fmt1 = f"{c1}:{len(cis1)}" + (f"({','.join(f'{p}Z' for p in cis1)})" if cis1 else "")
                fmt2 = f"{c2}:{len(cis2)}" + (f"({','.join(f'{p}Z' for p in cis2)})" if cis2 else "")
                title = f"{hg_full} {hg}({'d' if hg in ('SM', 'CER') else ''}{fmt1}/{fmt2})"
                if col.add_hairpin(
                    f"hp_ext_{hg.lower()}_{lbl1}_{lbl2}",
                    title,
                    c1,
                    cis1,
                    c2,
                    cis2,
                    hg,
                    "receptors-membranes",
                    coll,
                    pal,
                    ["membrane-lipid", hg.lower(), "hairpin-lipid"],
                    ["CHEBI:37739" if hg not in ("SM", "CER") else "CHEBI:26739", lm_id],
                ):
                    added += 1
    return added


def main() -> None:
    col = ShardCollector(limit=TARGET_COUNT)

    n1 = generate_pillar_1_fatty_acids(col, budget=1400)
    n2 = generate_pillar_2_phospholipids_sphingolipids(col, budget=2000)
    n3 = generate_pillar_3_eicosanoids_oxylipins(col, budget=700)
    n4 = generate_pillar_4_sterols_vitamins(col, budget=900)
    n_topup = 0
    if not col.full():
        n_topup = generate_topup_distinct_lipids(col)

    print(
        f"Generated counts: P1(FattyAcids)={n1}, P2(Phospho/Sphingo)={n2}, "
        f"P3(Eicosanoids/Oxylipins)={n3}, P4(Sterols/Vitamins)={n4}, TopUp={n_topup} "
        f"-> Total={len(col.records)} (skipped_geom={col.skipped_geom}, skipped_err={col.skipped_err})"
    )

    assert len(col.records) == TARGET_COUNT, f"Expected {TARGET_COUNT}, got {len(col.records)}"

    summary = kit.write_v2_shard(
        14,
        col.records,
        PREFIX,
        TARGET_COUNT,
        DOMAIN_TITLE,
    )
    print("VALIDATION SUMMARY:", summary)


if __name__ == "__main__":
    main()
