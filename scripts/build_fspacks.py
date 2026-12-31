#!/usr/bin/env python3
"""Python builder, hygiene pipeline & verifier for FigSmith `.fspack` archives
(tar + zstd level 11, ruzstd 0.9.1 compatible).

Supports:
  --rebuild-all     Rebuild ALL 8 corpus/packs/*.fspack archives, packs-index.json,
                    and apps/web/public/packs/* (pack-core-hero.fspack, pack-editorial-v3.fspack,
                    packs-manifest.json, v4-search-index.json, core-web-catalog.json)
                    incorporating the RDKit-rebuilt chemistry shards, tightened ontology
                    synonyms, trademark/logo/reagent hygiene, explicit license_url metadata,
                    canonical cross-pack categories, and pack-core-hero hash deduplication.
  --audit           Independently audit all 8 corpus/packs/*.fspack archives + web packs.
  --build           Run figsmith-ingest build-corpus via locked cargo.
  --curated-hero    Rebuild pack-core-hero.fspack via locked cargo.
"""
from __future__ import annotations

import argparse
import fcntl
import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from ingest_common import (
    CORPUS_DIR,
    MAX_CORPUS_DISK_BYTES,
    RAW_DIR,
    REPO_ROOT,
    VALID_VISUAL_CATEGORIES,
    check_trademark,
    dir_size_bytes,
    load_template_icon_ids,
    normalize_spdx,
)
from ontology_synonyms import enrich_semantics, is_trademark_string, match_trademark_term

CARGO_LOCK_FILE = REPO_ROOT / ".cargo-build.lock"
PACKS_DIR = CORPUS_DIR / "packs"
WEB_PACKS_DIR = REPO_ROOT / "apps" / "web" / "public" / "packs"
EDITORIAL_DIR = CORPUS_DIR / "editorial_scientific"
BESPOKE_DIR = CORPUS_DIR / "bespoke_studio"

DETERMINISTIC_MTIME = 1_766_200_000
CORE_HERO_MAX_BYTES = 64 * 1024 * 1024
V4_INDEX_MAX_GZIPPED_BYTES = int(2.5 * 1024 * 1024)

LICENSE_URLS: Dict[str, str] = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
    "MIT": "https://opensource.org/licenses/MIT",
    "US-Gov-PD": "https://www.usa.gov/government-copyright",
    "PDM-1.0": "https://creativecommons.org/publicdomain/mark/1.0/",
    "BSD-2-Clause": "https://opensource.org/licenses/BSD-2-Clause",
    "BSD-3-Clause": "https://opensource.org/licenses/BSD-3-Clause",
}

# Third-party brand logos quarantined/removed across all packs (C3 FATAL-6)
REMOVED_BRAND_LOGO_IDS: Set[str] = {
    "scidraw_4ec2ccba_scidraw_logo",
    "scidraw_8b99389d_scidraw_icon",
    "healthicons_symbols_openmrs_logo",
    "healthicons_symbols_simple_logo",
}

# 12 unique "falcon" icons -> generic conical centrifuge tube IDs & titles (C3 FATAL-6)
# Mapping: old_id -> (new_id, new_title, extra_public_syns, hidden_aliases)
FALCON_RENAMES: Dict[str, Tuple[str, str, List[str], List[str]]] = {
    "bioicons_servier_servier_falcon_15ml_empty": (
        "bioicons_servier_servier_conical_tube_15ml_empty",
        "Conical Centrifuge Tube 15mL Empty",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "15mL tube"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_servier_servier_falcon_15ml_pink": (
        "bioicons_servier_servier_conical_tube_15ml_pink",
        "Conical Centrifuge Tube 15mL Pink",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "15mL tube"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_servier_servier_falcon_50ml_empty": (
        "bioicons_servier_servier_conical_tube_50ml_empty",
        "Conical Centrifuge Tube 50mL Empty",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "50mL tube"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_servier_servier_falcon_50ml_pink": (
        "bioicons_servier_servier_conical_tube_50ml_pink",
        "Conical Centrifuge Tube 50mL Pink",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "50mL tube"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_community_andi_wilson_falcon_conidia_germlings_mycelia": (
        "bioicons_community_andi_wilson_conical_tube_conidia_germlings_mycelia",
        "Conical Centrifuge Tube Conidia Germlings Mycelia",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "conidia", "mycelia"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_community_andi_wilson_falcon_label": (
        "bioicons_community_andi_wilson_conical_tube_label",
        "Conical Centrifuge Tube Label",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "tube label"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_community_helicase_11_50_falcon": (
        "bioicons_community_helicase_11_50ml_conical_tube",
        "Conical Centrifuge Tube 50mL",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "50mL tube"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_community_helicase_11_falcon_15_empty": (
        "bioicons_community_helicase_11_conical_tube_15ml_empty",
        "Conical Centrifuge Tube 15mL Empty",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "15mL tube"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_community_helicase_11_falcon_50_media": (
        "bioicons_community_helicase_11_conical_tube_50ml_media",
        "Conical Centrifuge Tube 50mL Media",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "50mL tube"],
        ["falcon", "falcon tube"],
    ),
    "bioicons_community_pooja_falcon_15": (
        "bioicons_community_pooja_conical_tube_15ml",
        "Conical Centrifuge Tube 15mL",
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "15mL tube"],
        ["falcon", "falcon tube"],
    ),
    "scidraw_6e209e5c_falcon_tube": (
        "scidraw_6e209e5c_conical_centrifuge_tube",
        "Conical Centrifuge Tube",
        ["conical centrifuge tube", "conical tube", "centrifuge tube"],
        ["falcon", "falcon tube"],
    ),
    "scidraw_bc519a4b_falcon_tube": (
        "scidraw_bc519a4b_conical_centrifuge_tube",
        "Conical Centrifuge Tube",
        ["conical centrifuge tube", "conical tube", "centrifuge tube"],
        ["falcon", "falcon tube"],
    ),
}

# 8 registered reagent trademarks -> generic unbranded scientific names (C3 FATAL-6)
# Mapping: old_id -> (new_id, new_title_or_None, extra_public_syns, hidden_aliases)
REAGENT_CLEANUPS: Dict[str, Tuple[str, Optional[str], List[str], List[str]]] = {
    "fs_ed_lab2_qpcr_sybr_green_serial": (
        "fs_ed_lab2_qpcr_cyanine_dye_serial",
        "Cyanine DNA Dye 10-Fold Serial-Dilution qPCR",
        ["cyanine dna dye", "intercalating dye", "qpcr", "serial dilution"],
        ["sybr", "sybr green"],
    ),
    "fs_ed_dev2_feeder_free_matrigel_hesc_monolayer": (
        "fs_ed_dev2_feeder_free_ecm_hesc_monolayer",
        "Feeder-Free Basement Membrane Matrix Human PSC Monolayer",
        ["basement membrane matrix", "extracellular matrix", "ecm"],
        ["matrigel"],
    ),
    "fs_ed_dev2_intestinal_budding_crypt_organoid": (
        "fs_ed_dev2_intestinal_budding_crypt_organoid",
        None,
        ["basement membrane matrix"],
        ["matrigel"],
    ),
    "fs_studio_basement_matrix_dome": (
        "fs_studio_basement_matrix_dome",
        None,
        ["basement membrane matrix"],
        ["matrigel"],
    ),
    "fs_ed_lab2_centrifuge_ficoll_pbmc": (
        "fs_ed_lab2_centrifuge_density_gradient_pbmc",
        "Density Gradient Medium PBMC Blood-Layer Rotor",
        ["density gradient medium", "pbmc isolation", "centrifuge gradient"],
        ["ficoll"],
    ),
    "niaid_845": (
        "niaid_845",
        "Density Gradient Medium",
        ["density gradient medium", "density gradient", "pbmc isolation"],
        ["ficoll"],
    ),
    "fs_ed_lab2_flash_column_size_sephadex": (
        "fs_ed_lab2_flash_column_size_dextran_gel",
        "Dextran Gel Filtration Beads Gravity Column",
        ["dextran gel filtration beads", "size exclusion resin", "gel filtration"],
        ["sephadex"],
    ),
    "fs_ed_mic2_candida_cornmeal_agar_morph": (
        "fs_ed_mic2_candida_cornmeal_agar_morph",
        "Candida Cornmeal Polysorbate 80 Agar Morphology",
        ["polysorbate 80", "nonionic surfactant"],
        ["tween-80"],
    ),
}

# Verified Zenodo DOI creator resolutions for the CC-BY-4.0 SciDraw icons where upstream
# primary_author.full_name was generic "Scidraw" (queried live from Zenodo API; zero fabricated names).
SCIDRAW_ZENODO_VERIFIED_AUTHORS: Dict[str, str] = {
    "10.5281/zenodo.3926029": "Federico Claudi",
}

# Exact synonym strings emitted by the legacy coarse ONTOLOGY_RULES before C3 FATAL-5 remediation.
# Stripped from upstream icons prior to re-enrichment so genuine upstream tags (R-HSA-*, doi:*,
# NIAID keywords, HealthIcons tags) are preserved without carrying over poisoned legacy terms.
LEGACY_POISONED_SYNONYMS: Set[str] = {s.lower() for s in (
    "Treg", "regulatory T cell", "CD4+CD25+FOXP3+", "suppressor T cell", "lymphocyte",
    "T cell", "T lymphocyte", "CD4 T cell", "CD8 CTL", "killer T cell", "TIL", "Th1", "Th17", "CAR-T",
    "B cell", "B lymphocyte", "plasma cell", "plasmablast", "antibody-secreting cell",
    "NK cell", "natural killer cell", "innate lymphoid cell", "ILC",
    "macrophage", "M1 macrophage", "M2 macrophage", "TAM", "monocyte", "phagocyte", "myeloid",
    "neutrophil", "PMN", "NETs", "NETosis", "granulocyte", "leukocyte", "innate immune",
    "dendritic cell", "DC", "cDC1", "cDC2", "pDC", "antigen presenting cell", "APC",
    "RBC", "erythrocyte", "red blood cell", "platelet", "hematology", "blood",
    "neuron", "nerve cell", "synapse", "axon", "dendrite", "neuroscience", "CNS",
    "glia", "astrocyte", "microglia", "oligodendrocyte", "neuroinflammation", "BBB",
    "stem cell", "iPSC", "ESC", "HSC", "pluripotent", "organoid", "differentiation",
    "tumor", "cancer cell", "TME", "tumor microenvironment", "oncology", "metastasis", "PDX",
    "epithelial", "endothelial", "fibroblast", "CAF", "stroma", "parenchyma", "tissue",
    "mitochondrion", "mitochondria", "OXPHOS", "ETC", "ATP", "mitophagy",
    "nucleus", "chromatin", "chromosome", "nuclear envelope", "histone", "nucleosome",
    "organelle", "ER", "Golgi", "lysosome", "endosome", "ribosome", "exosome", "EV", "autophagy",
    "plasma membrane", "lipid bilayer", "LNP", "lipid nanoparticle", "mRNA-LNP", "liposome", "phospholipid",
    "CRISPR", "Cas9", "dCas9", "SpCas9", "sgRNA", "gRNA", "RNP", "NHEJ", "HDR", "base editing", "prime editing",
    "DNA", "dsDNA", "B-DNA", "plasmid", "qPCR", "RT-qPCR", "ATAC-seq", "ChIP-seq",
    "RNA", "mRNA", "siRNA", "shRNA", "ASO", "scRNA-seq", "snRNA-seq", "RNA-seq",
    "antibody", "IgG", "mAb", "ADC", "BiTE", "Fab", "scFv", "immunoassay", "ELISA", "Western blot", "IF", "IHC",
    "receptor", "GPCR", "RTK", "TCR", "MHC-I", "MHC-II", "PD-1", "PD-L1", "ion channel", "transporter", "signaling",
    "protein", "enzyme", "kinase", "cytokine", "proteomics", "Cryo-EM",
    "AAV", "AAV2", "AAV8", "AAV9", "lentivirus", "LV", "viral vector", "gene therapy", "transduction", "capsid",
    "virus", "virion", "enveloped virus", "bacteriophage", "pathogen", "virology",
    "bacteria", "E. coli", "Gram-positive", "Gram-negative", "microbiome", "microbiology",
    "mouse", "mice", "murine", "C57BL/6", "BALB/c", "xenograft", "preclinical",
    "rat", "rodent", "Sprague-Dawley", "Wistar",
    "zebrafish", "Danio rerio", "larva", "developmental biology",
    "Drosophila", "fruit fly", "vector", "mosquito", "arthropod", "genetics",
    "human", "patient", "clinical trial", "CONSORT", "translational",
    "organ", "anatomy", "physiology", "MASLD", "MASH", "histology", "H&E", "spatial transcriptomics",
    "96-well", "384-well", "microplate", "microtiter plate", "HTS", "assay",
    "microcentrifuge tube", "conical tube", "sample tube", "wet-lab", "centrifuge", "sample prep",
    "pipette", "micropipette", "liquid handling", "syringe", "injection", "dosing", "tail-vein IV", "IP",
    "microscope", "confocal", "fluorescence microscopy", "imaging",
    "FACS", "flow cytometry", "WB", "SDS-PAGE", "LC-MS/MS", "NGS",
    "petri dish", "cell culture", "flask", "beaker", "agar plate",
    "drug", "small molecule", "therapeutic", "compound", "vaccine", "IC50", "pharmacology",
)}

DEFAULT_EDITORIAL_PORTS = [
    {"name": "north", "x": 64.0, "y": 14.0},
    {"name": "east", "x": 114.0, "y": 64.0},
    {"name": "south", "x": 64.0, "y": 114.0},
    {"name": "west", "x": 14.0, "y": 64.0},
]

PACK_SPECS: Dict[str, Dict[str, Any]] = {
    "pack-core-hero": {
        "title": "FigSmith Core Medical Art Pack (Studio Shaded + Editorial Flat-Scientific Library)",
        "description": (
            "Cohesive biomedical illustration library curated exclusively from FigSmith Editorial "
            "Flat-Scientific (CC0-1.0), FigSmith Studio bespoke icons (CC0-1.0), NIH NIAID BioArt "
            "(US-Gov-PD + HRA CC-BY-4.0), and Servier Medical Art (CC-BY-3.0), with zero monochrome "
            "silhouettes or lifestyle clipart."
        ),
        "zero_attribution_only": False,
        "max_bytes": CORE_HERO_MAX_BYTES,
    },
    "pack-niaid-bioart": {
        "title": "NIH NIAID BioArt Library",
        "description": "NIH NIAID Visual & Medical Arts (US-Gov-PD) and Human Reference Atlas (CC-BY-4.0) biomedical vectors.",
        "zero_attribution_only": False,
        "max_bytes": None,
    },
    "pack-reactome-molecular": {
        "title": "Reactome v99 Molecular Icon Library",
        "description": "Reactome v99 CC-BY-4.0 molecular, pathway, receptor, and organelle vectors.",
        "zero_attribution_only": False,
        "max_bytes": None,
    },
    "pack-health-clinical-cc0": {
        "title": "Health Icons Clinical Pack (CC0-1.0)",
        "description": "Public-domain CC0-1.0 clinical, diagnostic, and global health icons.",
        "zero_attribution_only": True,
        "max_bytes": None,
    },
    "pack-scidraw-models": {
        "title": "SciDraw Model Organisms & Neuroscience Pack",
        "description": "SciDraw native-SVG model organism, behavioral, and laboratory vectors (CC0-1.0 and CC-BY-4.0 with Zenodo DOI attribution).",
        "zero_attribution_only": False,
        "max_bytes": None,
    },
    "pack-bioicons-community": {
        "title": "Bioicons Community & Servier Medical Art Pack",
        "description": "Open-license Bioicons Community (CC0-1.0, MIT, CC-BY-4.0, CC-BY-3.0) and Servier Medical Art (CC-BY-3.0) biomedical vectors.",
        "zero_attribution_only": False,
        "max_bytes": None,
    },
    "pack-zero-attribution-cc0": {
        "title": "FigSmith Zero-Attribution Public Domain Pack (CC0-1.0 & US-Gov-PD)",
        "description": "Strict zero-attribution subset across NIAID US-Gov-PD, Health Icons CC0-1.0, SciDraw CC0-1.0, and Bioicons Community CC0-1.0.",
        "zero_attribution_only": True,
        "max_bytes": None,
    },
    "pack-editorial-v3": {
        "title": "FigSmith Editorial Scientific V3 Expansion Pack (CC0-1.0)",
        "description": (
            "20,000 net-new CC0-1.0 matte editorial scientific vectors spanning 20 frontier domains "
            "(single-cell & spatial multi-omics, foundation models, genome-editor delivery, structural RNA, "
            "neurocircuits, precision oncology, cardiology, neuroendocrinology, plant/climate bio, viral capsids, "
            "clinical trials, mechanobiology, 3D chromatin, structural MS, organ-on-chip, targeted degraders, "
            "electrochemistry, synthetic microbiology, scientific data viz, and model organisms)."
        ),
        "zero_attribution_only": True,
        "max_bytes": None,
    },
}

PACK_ORDER: List[str] = [
    "pack-core-hero",
    "pack-niaid-bioart",
    "pack-reactome-molecular",
    "pack-health-clinical-cc0",
    "pack-scidraw-models",
    "pack-bioicons-community",
    "pack-zero-attribution-cc0",
    "pack-editorial-v3",
]


def run_locked_cargo(args: List[str]) -> int:
    with CARGO_LOCK_FILE.open("w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        cmd = ["env", "CARGO_BUILD_JOBS=4", "cargo"] + args
        return subprocess.call(cmd, cwd=str(REPO_ROOT))


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load_existing_fspack(pack_path: Path) -> Tuple[Dict[str, Any], Dict[str, str]]:
    tar_bytes = subprocess.check_output(["zstd", "-d", "-c", str(pack_path)])
    manifest = None
    svgs: Dict[str, str] = {}
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            data = tf.extractfile(member).read()
            if member.name == "manifest.v1.json":
                manifest = json.loads(data.decode("utf-8"))
            elif member.name.endswith(".svg"):
                svgs[member.name] = data.decode("utf-8")
    assert manifest is not None, f"missing manifest.v1.json in {pack_path}"
    return manifest, svgs


def _append_unique_ci(lst: List[str], item: str) -> None:
    low = item.lower()
    if all(x.lower() != low for x in lst):
        lst.append(item)


def _scrub_svg_xml(svg_text: str, icon_id: str) -> Tuple[str, bool]:
    """Scrub brand-named internal SVG group IDs and Adobe filter IDs losslessly."""
    orig = svg_text
    if "Adobe_OpacityMaskFilter" in svg_text:
        svg_text = svg_text.replace("Adobe_OpacityMaskFilter", "fs_OpacityMaskFilter")
    if icon_id in (
        "bioicons_community_andi_wilson_falcon_conidia_germlings_mycelia",
        "bioicons_community_andi_wilson_conical_tube_conidia_germlings_mycelia",
        "bioicons_community_andi_wilson_falcon_label",
        "bioicons_community_andi_wilson_conical_tube_label",
    ):
        svg_text = re.sub(r"Falcon", "ConicalTube", svg_text, flags=re.IGNORECASE)
    if icon_id == "niaid_845":
        svg_text = re.sub(r"Ficoll", "DensityGradient", svg_text, flags=re.IGNORECASE)
    return svg_text, (svg_text != orig)


def _clean_editorial_semantics(
    tags: List[str],
    ontology_ids: List[str],
    formula: Optional[str],
    icon_id: str,
    extra_syns: List[str] | None = None,
    extra_hidden: List[str] | None = None,
) -> Dict[str, List[str]]:
    allow_bio_np = icon_id == "fs_studio_protein_nanopore"
    syns: List[str] = []
    hidden: List[str] = []
    oids: List[str] = []

    for o in ontology_ids or []:
        o_s = str(o).strip()
        if o_s and o_s not in oids:
            oids.append(o_s)

    for h in extra_hidden or []:
        h_s = str(h).strip().lower()
        if h_s:
            _append_unique_ci(hidden, h_s)

    raw_list = list(tags or []) + list(extra_syns or [])
    if formula and str(formula).strip():
        raw_list.append(str(formula).strip())

    for raw_t in raw_list:
        t = str(raw_t).strip()
        if not t or len(t) > 64:
            continue
        tm = match_trademark_term(t, allow_bio_nanopore=allow_bio_np)
        if tm is not None:
            if tm[0] == "hardware_trade_dress":
                _append_unique_ci(hidden, tm[1])
            continue
        _append_unique_ci(syns, t)

    return {
        "ontology_ids": oids[:12],
        "synonyms": syns[:24],
        "hidden_search_aliases": hidden[:12],
    }


def _apply_hygiene_to_record(
    rec: Dict[str, Any],
    svg_text: str,
    canonical_cat_map: Dict[str, str],
    *,
    is_upstream: bool,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Apply C3 FATAL-5, FATAL-6, MAJOR-1, MAJOR-7, MINOR-5 hygiene to one icon record + SVG."""
    old_id = rec["id"]
    if old_id in REMOVED_BRAND_LOGO_IDS:
        return None, None

    rec = json.loads(json.dumps(rec))  # deep copy
    mods = list(rec.get("modifications_history") or [])
    extra_syns: List[str] = []
    extra_hidden: List[str] = []

    # 1. Canonical cross-pack category (eliminates all 69 category drifts)
    if old_id in canonical_cat_map:
        rec["category"] = canonical_cat_map[old_id]

    # 2. Falcon renames (12 unique icons)
    if old_id in FALCON_RENAMES:
        new_id, new_title, add_syns, add_hidden = FALCON_RENAMES[old_id]
        rec["id"] = new_id
        rec["title"] = new_title
        rec["svg_path"] = f"svgs/{new_id}.svg"
        extra_syns.extend(add_syns)
        extra_hidden.extend(add_hidden)
        note = "Renamed trademarked tube label to generic Conical Centrifuge Tube (R-17)"
        if note not in mods:
            mods.append(note)

    # 3. Registered reagent trademark cleanups (8 unique icons)
    if old_id in REAGENT_CLEANUPS:
        new_id, new_title, add_syns, add_hidden = REAGENT_CLEANUPS[old_id]
        rec["id"] = new_id
        rec["svg_path"] = f"svgs/{new_id}.svg"
        if new_title is not None:
            rec["title"] = new_title
        extra_syns.extend(add_syns)
        extra_hidden.extend(add_hidden)
        note = "Neutralized registered reagent trademark to generic scientific name (R-17)"
        if note not in mods:
            mods.append(note)

    # 4. SciDraw CC-BY-4.0 generic "Scidraw" author resolution (24 -> 2 logos removed, 1 Zenodo author, 21 DOI-attributed)
    if rec["source"] == "scidraw" and rec["spdx"] == "CC-BY-4.0":
        doi = (rec.get("doi") or "").strip() or None
        if rec["author"].strip().lower() in ("scidraw", "scidraw contributor", "unknown", ""):
            if doi and doi in SCIDRAW_ZENODO_VERIFIED_AUTHORS:
                rec["author"] = SCIDRAW_ZENODO_VERIFIED_AUTHORS[doi]
                rec["source_url"] = f"https://doi.org/{doi}"
            elif doi:
                rec["author"] = f"SciDraw (DOI: {doi})"
                rec["source_url"] = f"https://doi.org/{doi}"

    # 5. Scrub SVG internal brand/Adobe IDs
    svg_text, svg_changed = _scrub_svg_xml(svg_text, old_id)
    if svg_changed:
        note = "Scrubbed brand/editor internal XML IDs (R-17)"
        if note not in mods:
            mods.append(note)

    # 6. Explicit license_url on EVERY record (C3 MAJOR-1)
    spdx = rec["spdx"]
    spdx_norm = normalize_spdx(spdx)
    assert spdx_norm is not None, f"Disallowed SPDX on {rec['id']}: {spdx}"
    canonical_spdx, zero_elig = spdx_norm
    rec["spdx"] = canonical_spdx
    rec["license_url"] = LICENSE_URLS[canonical_spdx]
    rec["zero_attribution_eligible"] = zero_elig
    rec["cc_by_3_strict_warning"] = canonical_spdx == "CC-BY-3.0"
    rec["modifications_history"] = mods

    # 7. Re-enrich semantics cleanly
    old_sem = rec.get("semantics") or {}
    if is_upstream:
        # Recover genuine upstream tags (e.g. R-HSA-*, doi:*, NIAID/HealthIcons descriptors)
        # while discarding legacy coarse ONTOLOGY_RULES poisoned synonyms.
        recovered_tags: List[str] = []
        for s in old_sem.get("synonyms") or []:
            s_clean = str(s).strip()
            if not s_clean:
                continue
            if s_clean.lower() in LEGACY_POISONED_SYNONYMS:
                continue
            # Also catch trademark terms in recovered tags so enrich_semantics routes them to hidden
            recovered_tags.append(s_clean)
        recovered_tags.extend(extra_syns)
        rec["semantics"] = enrich_semantics(
            rec["title"],
            rec["category"],
            rec["source"],
            recovered_tags,
            existing_hidden_aliases=extra_hidden,
            icon_id=rec["id"],
        )
    elif rec["source"] == "figsmith_studio":
        raw_tags = [
            s for s in (old_sem.get("synonyms") or [])
            if str(s).strip().lower() not in LEGACY_POISONED_SYNONYMS
        ] + extra_syns
        rec["semantics"] = enrich_semantics(
            rec["title"],
            rec["category"],
            "figsmith_studio",
            raw_tags,
            existing_ontology_ids=old_sem.get("ontology_ids") or [],
            existing_hidden_aliases=list(old_sem.get("hidden_search_aliases") or []) + extra_hidden,
            icon_id=rec["id"],
        )
    else:
        # figsmith_editorial: keep curated tags + ontology_ids filtered strictly through trademark denylist
        rec["semantics"] = _clean_editorial_semantics(
            old_sem.get("synonyms") or [],
            old_sem.get("ontology_ids") or [],
            None,
            rec["id"],
            extra_syns=extra_syns,
            extra_hidden=list(old_sem.get("hidden_search_aliases") or []) + extra_hidden,
        )

    return rec, svg_text


def _build_ontology_index(icons: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Mirror `crates/figsmith-ingest/src/pack.rs::build_ontology_index` exactly."""
    term_map: Dict[str, Set[str]] = defaultdict(set)
    ont_map: Dict[str, Set[str]] = defaultdict(set)
    hidden_map: Dict[str, Set[str]] = defaultdict(set)
    tok_split = re.compile(r"[^a-zA-Z0-9\-+]+")
    cat_split = re.compile(r"[^a-zA-Z0-9\-]+")

    for ic in icons:
        iid = ic["id"]
        for raw_tok in tok_split.split(ic["title"]):
            tok = raw_tok.strip().lower()
            if len(tok) >= 2:
                term_map[tok].add(iid)
        for raw_tok in cat_split.split(ic["category"]):
            tok = raw_tok.strip().lower()
            if len(tok) >= 2:
                term_map[tok].add(iid)
        sem = ic.get("semantics") or {}
        for syn in sem.get("synonyms") or []:
            s_low = syn.strip().lower()
            if s_low:
                term_map[s_low].add(iid)
                for part in tok_split.split(s_low):
                    if len(part) >= 2:
                        term_map[part].add(iid)
        for oid in sem.get("ontology_ids") or []:
            key = oid.strip()
            if key:
                ont_map[key].add(iid)
        for alias in sem.get("hidden_search_aliases") or []:
            a_low = alias.strip().lower()
            if a_low:
                hidden_map[a_low].add(iid)

    term_to_icons = {k: sorted(v) for k, v in sorted(term_map.items())}
    ontology_to_icons = {k: sorted(v) for k, v in sorted(ont_map.items())}
    hidden_alias_to_icons = {k: sorted(v) for k, v in sorted(hidden_map.items())}

    return {
        "schema_version": "figsmith.ontology_index.v1",
        "total_terms": len(term_to_icons),
        "total_ontology_ids": len(ontology_to_icons),
        "term_to_icons": term_to_icons,
        "ontology_to_icons": ontology_to_icons,
        "hidden_alias_to_icons": hidden_alias_to_icons,
    }


def _write_fspack(
    pack_id: str,
    icons: List[Dict[str, Any]],
    svg_by_id: Dict[str, str],
    out_path: Path,
) -> Dict[str, Any]:
    spec = PACK_SPECS[pack_id]
    sorted_icons = sorted(icons, key=lambda x: x["id"])

    source_counts: Counter[str] = Counter()
    license_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    zero_attr_count = 0
    cc_by_3_count = 0

    for ic in sorted_icons:
        if spec["zero_attribution_only"] and not ic["zero_attribution_eligible"]:
            raise ValueError(f"Non-zero-attribution icon {ic['id']} in {pack_id}")
        source_counts[ic["source"]] += 1
        license_counts[ic["spdx"]] += 1
        category_counts[ic["category"]] += 1
        if ic["zero_attribution_eligible"]:
            zero_attr_count += 1
        if ic["cc_by_3_strict_warning"]:
            cc_by_3_count += 1

    manifest = {
        "schema_version": "figsmith.fspack.v1",
        "pack_id": pack_id,
        "title": spec["title"],
        "description": spec["description"],
        "zstd_level": 11,
        "ruzstd_compatible": True,
        "icon_count": len(sorted_icons),
        "zero_attribution_only": spec["zero_attribution_only"],
        "zero_attribution_count": zero_attr_count,
        "cc_by_3_count": cc_by_3_count,
        "source_counts": dict(sorted(source_counts.items())),
        "license_counts": dict(sorted(license_counts.items())),
        "category_counts": dict(sorted(category_counts.items())),
        "icons": sorted_icons,
    }
    ont_index = _build_ontology_index(sorted_icons)

    manifest_bytes = json.dumps(manifest, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ont_bytes = json.dumps(ont_index, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

    tar_buf = io.BytesIO()
    with tarfile.open(fileobj=tar_buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
        def _add_bytes(rel_path: str, payload: bytes) -> None:
            ti = tarfile.TarInfo(name=rel_path)
            ti.size = len(payload)
            ti.mode = 0o644
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            ti.mtime = DETERMINISTIC_MTIME
            tf.addfile(ti, io.BytesIO(payload))

        _add_bytes("manifest.v1.json", manifest_bytes)
        _add_bytes("ontology_index.json", ont_bytes)
        for ic in sorted_icons:
            svg_bytes = svg_by_id[ic["id"]].encode("utf-8")
            assert _sha256_bytes(svg_bytes) == ic["sha256_norm"], (
                f"SHA mismatch while writing {ic['id']} into {pack_id}"
            )
            _add_bytes(ic["svg_path"], svg_bytes)

    tar_bytes = tar_buf.getvalue()
    proc = subprocess.run(
        ["zstd", "-11", "--no-progress", "-c"],
        input=tar_bytes,
        check=True,
        capture_output=True,
    )
    zst_bytes = proc.stdout
    max_b = spec["max_bytes"]
    if max_b is not None and len(zst_bytes) > max_b:
        raise ValueError(
            f"{pack_id} compressed size {len(zst_bytes):,} B > cap {max_b:,} B"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(zst_bytes)
    sha256 = _sha256_bytes(zst_bytes)

    return {
        "pack_id": pack_id,
        "filename": out_path.name,
        "path": f"corpus/packs/{out_path.name}",
        "icon_count": len(sorted_icons),
        "compressed_bytes": len(zst_bytes),
        "compressed_mb": round(len(zst_bytes) / (1024.0 * 1024.0), 3),
        "uncompressed_tar_bytes": len(tar_bytes),
        "sha256": sha256,
        "zero_attribution_only": spec["zero_attribution_only"],
        "zero_attribution_count": zero_attr_count,
        "cc_by_3_count": cc_by_3_count,
        "source_counts": dict(sorted(source_counts.items())),
        "license_counts": dict(sorted(license_counts.items())),
        "category_counts": dict(sorted(category_counts.items())),
        "ruzstd_verified": True,
    }


def _load_editorial_v1_v2_records() -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """Load all editorial_scientific batch_01..116 (5,128) + expansion_50k/shard_v2_01..20 (50,000)."""
    records: List[Dict[str, Any]] = []
    svgs: Dict[str, str] = {}
    seen: Set[str] = set()

    bible = json.loads((EDITORIAL_DIR / "EDITORIAL_SCIENTIFIC_BIBLE.json").read_text(encoding="utf-8"))
    default_mods = [
        "Authored verbatim by FigSmith Editorial (CC0-1.0)",
        "Sanitized via OWASP SVG firewall (PreserveVerbatimSanitized)",
    ]

    for idx, batch in enumerate(bible["batches"]):
        bdir = EDITORIAL_DIR / f"batch_{idx + 1:02d}"
        title_b = batch.get("title", "")
        col_label = (
            f"FigSmith Editorial Batch {idx + 1:02d}: {title_b}"
            if title_b
            else f"FigSmith Editorial Batch {idx + 1:02d} ({batch.get('batch_id', '')})"
        )
        for ic in batch["icons"]:
            iid = ic["id"]
            assert iid not in seen, f"Duplicate editorial ID: {iid}"
            seen.add(iid)
            raw_svg = (bdir / f"{iid}.svg").read_text(encoding="utf-8")
            rec = {
                "id": iid,
                "title": ic["title"],
                "source": "figsmith_editorial",
                "source_url": "https://figsmith.bioforhumanity.org/editorial-icons",
                "author": "FigSmith Editorial",
                "collection": col_label,
                "doi": None,
                "spdx": "CC0-1.0",
                "license_url": LICENSE_URLS["CC0-1.0"],
                "zero_attribution_eligible": True,
                "cc_by_3_strict_warning": False,
                "category": ic["category"],
                "tier": "PreserveVerbatimSanitized",
                "viewbox_width": 128.0,
                "viewbox_height": 128.0,
                "sha256_raw": _sha256_bytes(raw_svg.encode("utf-8")),
                "sha256_norm": "",
                "raw_bytes": len(raw_svg.encode("utf-8")),
                "norm_bytes": 0,
                "silhouette_iou": 1.0,
                "kill_switch_triggered": False,
                "modifications_history": list(default_mods),
                "anchor_ports": list(DEFAULT_EDITORIAL_PORTS),
                "semantics": {
                    "ontology_ids": list(ic.get("ontology") or []),
                    "synonyms": list(ic.get("tags") or []),
                    "hidden_search_aliases": [],
                },
                "svg_path": f"svgs/{iid}.svg",
            }
            records.append(rec)
            svgs[iid] = raw_svg

    for sf in sorted((EDITORIAL_DIR / "expansion_50k").glob("shard_v2_*.jsonl.zst")):
        raw_jsonl = subprocess.check_output(["zstd", "-d", "-c", str(sf)]).decode("utf-8")
        for line in raw_jsonl.splitlines():
            t = line.strip()
            if not t:
                continue
            row = json.loads(t)
            iid = row["id"]
            assert iid not in seen, f"Duplicate v2 expansion ID: {iid} in {sf.name}"
            seen.add(iid)
            raw_svg = row["svg"]
            syns = list(row.get("tags") or [])
            formula = row.get("formula")
            if formula and formula not in syns:
                syns.append(formula)
            col_label = row.get("collection") or "FigSmith Editorial Expansion"
            rec = {
                "id": iid,
                "title": row["title"],
                "source": "figsmith_editorial",
                "source_url": "https://figsmith.bioforhumanity.org/editorial-icons",
                "author": "FigSmith Editorial",
                "collection": col_label,
                "doi": None,
                "spdx": "CC0-1.0",
                "license_url": LICENSE_URLS["CC0-1.0"],
                "zero_attribution_eligible": True,
                "cc_by_3_strict_warning": False,
                "category": row["category"],
                "tier": "PreserveVerbatimSanitized",
                "viewbox_width": 128.0,
                "viewbox_height": 128.0,
                "sha256_raw": _sha256_bytes(raw_svg.encode("utf-8")),
                "sha256_norm": "",
                "raw_bytes": len(raw_svg.encode("utf-8")),
                "norm_bytes": 0,
                "silhouette_iou": 1.0,
                "kill_switch_triggered": False,
                "modifications_history": list(default_mods),
                "anchor_ports": list(DEFAULT_EDITORIAL_PORTS),
                "semantics": {
                    "ontology_ids": list(row.get("ontology") or []),
                    "synonyms": syns,
                    "hidden_search_aliases": [],
                },
                "svg_path": f"svgs/{iid}.svg",
            }
            records.append(rec)
            svgs[iid] = raw_svg

    return records, svgs


def _load_editorial_v3_records() -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """Load all 20 expansion_v3/shard_v3_01..20.jsonl.zst (20,000 icons incl. RDKit chemistry shard_v3_16)."""
    records: List[Dict[str, Any]] = []
    svgs: Dict[str, str] = {}
    seen: Set[str] = set()
    default_mods = [
        "Authored verbatim by FigSmith Editorial V3 (CC0-1.0)",
        "Sanitized via OWASP SVG firewall (PreserveVerbatimSanitized)",
    ]

    for sf in sorted((EDITORIAL_DIR / "expansion_v3").glob("shard_v3_*.jsonl.zst")):
        raw_jsonl = subprocess.check_output(["zstd", "-d", "-c", str(sf)]).decode("utf-8")
        for line in raw_jsonl.splitlines():
            t = line.strip()
            if not t:
                continue
            row = json.loads(t)
            iid = row["id"]
            assert row.get("license", "CC0-1.0").strip() == "CC0-1.0", f"Non-CC0 V3 icon: {iid}"
            assert iid not in seen, f"Duplicate V3 ID: {iid}"
            seen.add(iid)
            raw_svg = row["svg"]
            syns = list(row.get("tags") or [])
            formula = row.get("formula")
            if formula and formula not in syns:
                syns.append(formula)
            col_label = row.get("collection") or "FigSmith Editorial V3 Expansion"
            rec = {
                "id": iid,
                "title": row["title"],
                "source": "figsmith_editorial",
                "source_url": "https://figsmith.bioforhumanity.org/editorial-icons",
                "author": "FigSmith Editorial",
                "collection": col_label,
                "doi": None,
                "spdx": "CC0-1.0",
                "license_url": LICENSE_URLS["CC0-1.0"],
                "zero_attribution_eligible": True,
                "cc_by_3_strict_warning": False,
                "category": row["category"],
                "tier": "PreserveVerbatimSanitized",
                "viewbox_width": 128.0,
                "viewbox_height": 128.0,
                "sha256_raw": _sha256_bytes(raw_svg.encode("utf-8")),
                "sha256_norm": "",
                "raw_bytes": len(raw_svg.encode("utf-8")),
                "norm_bytes": 0,
                "silhouette_iou": 1.0,
                "kill_switch_triggered": False,
                "modifications_history": list(default_mods),
                "anchor_ports": list(DEFAULT_EDITORIAL_PORTS),
                "semantics": {
                    "ontology_ids": list(row.get("ontology") or []),
                    "synonyms": syns,
                    "hidden_search_aliases": [],
                },
                "svg_path": f"svgs/{iid}.svg",
            }
            records.append(rec)
            svgs[iid] = raw_svg

    return records, svgs


def _sanitize_svgs_with_rust(
    svg_map: Dict[str, str],
    rust_helper_bin: Path,
    work_dir: Path,
) -> Dict[str, Tuple[str, str, int]]:
    """Run updated Rust `figsmith-svg::firewall::sanitize_and_validate` over all SVGs."""
    in_path = work_dir / "sanitize_in.jsonl"
    out_path = work_dir / "sanitize_out.jsonl"
    with in_path.open("w", encoding="utf-8") as fh:
        for iid, svg_text in sorted(svg_map.items()):
            fh.write(json.dumps({"id": iid, "svg": svg_text}, ensure_ascii=False) + "\n")

    subprocess.run(
        [str(rust_helper_bin), "sanitize-jsonl", str(in_path), str(out_path)],
        check=True,
    )

    out_map: Dict[str, Tuple[str, str, int]] = {}
    failures: List[Tuple[str, str]] = []
    with out_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            row = json.loads(line)
            if row["ok"]:
                out_map[row["id"]] = (row["clean_xml"], row["sha256_norm"], int(row["norm_bytes"]))
            else:
                failures.append((row["id"], row.get("error") or "unknown"))
    if failures:
        raise RuntimeError(
            f"Rust figsmith-svg firewall rejected {len(failures)} SVGs; first 10: {failures[:10]}"
        )
    return out_map


def _deduplicate_hero_by_sha(
    hero_records: List[Dict[str, Any]],
    pinned_ids: Set[str],
) -> Tuple[List[Dict[str, Any]], int]:
    """Deduplicate identical `sha256_norm` entries in `pack-core-hero`, keeping template/pinned
    icons first and merging secondary titles/synonyms/ontology IDs into the surviving record.
    """
    groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in hero_records:
        groups[rec["sha256_norm"]].append(rec)

    kept: List[Dict[str, Any]] = []
    dropped = 0
    for sha, grp in groups.items():
        if len(grp) == 1:
            kept.append(grp[0])
            continue
        # Deterministic canonical survivor: template/pinned first, then non-editorial, then shortest ID
        grp.sort(key=lambda r: (0 if r["id"] in pinned_ids else 1, 0 if r["source"] != "figsmith_editorial" else 1, len(r["id"]), r["id"]))
        primary = grp[0]
        p_sem = primary["semantics"]
        for sec in grp[1:]:
            assert sec["id"] not in pinned_ids, (
                f"Cannot drop pinned/template icon {sec['id']} colliding with {primary['id']}"
            )
            dropped += 1
            allow_np = primary["id"] == "fs_studio_protein_nanopore"
            # Preserve secondary title & synonyms for search recall without leaking trademarks
            if sec["title"].strip() and len(sec["title"].strip()) <= 48:
                if not is_trademark_string(sec["title"], allow_bio_nanopore=allow_np):
                    _append_unique_ci(p_sem["synonyms"], sec["title"].strip())
            for s in sec["semantics"].get("synonyms") or []:
                if len(s) <= 48 and not is_trademark_string(s, allow_bio_nanopore=allow_np):
                    _append_unique_ci(p_sem["synonyms"], s)
            for o in sec["semantics"].get("ontology_ids") or []:
                if o not in p_sem["ontology_ids"]:
                    p_sem["ontology_ids"].append(o)
            for h in sec["semantics"].get("hidden_search_aliases") or []:
                _append_unique_ci(p_sem["hidden_search_aliases"], h)
        p_sem["synonyms"] = p_sem["synonyms"][:24]
        p_sem["ontology_ids"] = p_sem["ontology_ids"][:12]
        p_sem["hidden_search_aliases"] = p_sem["hidden_search_aliases"][:12]
        kept.append(primary)

    kept.sort(key=lambda r: r["id"])
    return kept, dropped


def _build_v4_search_index(
    core_icons: List[Dict[str, Any]],
    v3_icons: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build Stage-1 `v4-search-index.json` with clean public tags (NO hidden brand leaks)
    and full non-CC0 attribution sidecar (author, source_url, license_url, sha256_norm,
    modifications_history) for all 1,118 CC-BY web icons.
    """
    pack_entries = [
        ("pack-core-hero", core_icons),
        ("pack-editorial-v3", v3_icons),
    ]
    packs = [pid for pid, _ in pack_entries]
    categories = sorted({ic["category"] for _, lst in pack_entries for ic in lst})
    licenses = sorted({ic["spdx"] for _, lst in pack_entries for ic in lst})
    cat_idx_map = {c: i for i, c in enumerate(categories)}
    lic_idx_map = {l: i for i, l in enumerate(licenses)}

    alnum_split = re.compile(r"[^a-zA-Z0-9]+")
    items: List[List[Any]] = []
    non_cc0_attribution: Dict[str, Dict[str, Any]] = {}

    for pack_idx, (_, icons) in enumerate(pack_entries):
        for ic in icons:
            iid = ic["id"]
            title = ic["title"]
            cat_idx = cat_idx_map[ic["category"]]
            lic_idx = lic_idx_map[ic["spdx"]]
            allow_np = iid == "fs_studio_protein_nanopore"

            title_id_tokens = {
                tok.lower()
                for tok in alnum_split.split(title) + alnum_split.split(iid)
                if tok
            }

            # Public tags ONLY (synonyms + ontology_ids; NEVER leak hidden_search_aliases!)
            seen_tags: Set[str] = set()
            tags: List[str] = []
            sem = ic.get("semantics") or {}
            for raw_tag in list(sem.get("synonyms") or []) + list(sem.get("ontology_ids") or []):
                trimmed = str(raw_tag).strip()
                if not trimmed:
                    continue
                if is_trademark_string(trimmed, allow_bio_nanopore=allow_np):
                    continue
                low = trimmed.lower()
                is_ont = ":" in trimmed
                is_single_alnum = trimmed.isalnum()
                if not is_ont and is_single_alnum and low in title_id_tokens:
                    continue
                if low not in seen_tags:
                    seen_tags.add(low)
                    tags.append(trimmed if is_ont else low)
                if len(tags) >= 24:
                    break
            tags_str = " ".join(tags)
            items.append([iid, title, cat_idx, pack_idx, lic_idx, tags_str])

            # Preserve authoritative attribution for ALL non-CC0 (CC-BY-3.0 / CC-BY-4.0 / MIT) web icons
            if not ic["zero_attribution_eligible"]:
                author = (ic.get("author") or "").strip()
                source_url = (ic.get("source_url") or "").strip()
                assert author and author.lower() != "unknown", f"Invalid CC-BY author on {iid}: {author!r}"
                assert source_url.startswith("https://"), f"Invalid CC-BY source_url on {iid}: {source_url!r}"
                non_cc0_attribution[iid] = {
                    "author": author,
                    "source_url": source_url,
                    "spdx": ic["spdx"],
                    "license_url": ic["license_url"],
                    "sha256_norm": ic["sha256_norm"],
                    "modifications_history": list(ic.get("modifications_history") or []),
                }

    return {
        "version": 4,
        "totalIcons": len(items),
        "packs": packs,
        "categories": categories,
        "licenses": licenses,
        "licenseUrls": {lic: LICENSE_URLS[lic] for lic in licenses},
        "attribution": non_cc0_attribution,
        "items": items,
    }


def _build_web_packs_manifest(
    core_summary: Dict[str, Any],
    v3_summary: Dict[str, Any],
) -> Dict[str, Any]:
    def _entry(s: Dict[str, Any], priority: str, lazy: bool) -> Dict[str, Any]:
        return {
            "id": s["pack_id"],
            "pack_id": s["pack_id"],
            "file": s["filename"],
            "filename": s["filename"],
            "url": f"packs/{s['filename']}",
            "title": PACK_SPECS[s["pack_id"]]["title"],
            "iconCount": s["icon_count"],
            "icon_count": s["icon_count"],
            "bytes": s["compressed_bytes"],
            "compressed_bytes": s["compressed_bytes"],
            "compressed_mb": s["compressed_mb"],
            "uncompressed_tar_bytes": s["uncompressed_tar_bytes"],
            "sha256": s["sha256"],
            "priority": priority,
            "zeroAttributionOnly": s["zero_attribution_only"],
            "zero_attribution_only": s["zero_attribution_only"],
            "zero_attribution_count": s["zero_attribution_count"],
            "cc_by_3_count": s["cc_by_3_count"],
            "license_counts": s["license_counts"],
            "category_counts": s["category_counts"],
            "ruzstd_verified": True,
            "lazy": lazy,
        }

    total = core_summary["icon_count"] + v3_summary["icon_count"]
    return {
        "schema_version": "figsmith.web_packs_manifest.v1",
        "version": 4,
        "total_packs": 2,
        "total_icons": total,
        "totalIcons": total,
        "search_index": "packs/v4-search-index.json",
        "packs": [
            _entry(core_summary, "eager", False),
            _entry(v3_summary, "lazy", True),
        ],
    }


def rebuild_all_packs(rust_helper_bin: Path, work_dir: Path) -> Dict[str, Any]:
    """End-to-end rebuild of all 8 corpus/packs/*.fspack + Web packs + manifests."""
    work_dir.mkdir(parents=True, exist_ok=True)
    print("[rebuild-all] Loading existing upstream packs & canonical hero categories...")

    old_hero_m, old_hero_svgs = _load_existing_fspack(PACKS_DIR / "pack-core-hero.fspack")
    old_niaid_m, old_niaid_svgs = _load_existing_fspack(PACKS_DIR / "pack-niaid-bioart.fspack")
    old_react_m, old_react_svgs = _load_existing_fspack(PACKS_DIR / "pack-reactome-molecular.fspack")
    old_health_m, old_health_svgs = _load_existing_fspack(PACKS_DIR / "pack-health-clinical-cc0.fspack")
    old_scidraw_m, old_scidraw_svgs = _load_existing_fspack(PACKS_DIR / "pack-scidraw-models.fspack")
    old_bio_m, old_bio_svgs = _load_existing_fspack(PACKS_DIR / "pack-bioicons-community.fspack")

    # Canonical category map: pack-core-hero refined categories win across all packs (fixes 69 drifts)
    canonical_cat_map: Dict[str, str] = {ic["id"]: ic["category"] for ic in old_hero_m["icons"]}
    hero_upstream_old_ids: Set[str] = {
        ic["id"]
        for ic in old_hero_m["icons"]
        if ic["source"] in ("niaid_bioart", "bioicons_servier")
    }

    # Clean all 5 upstream source packs (already normalized; only run Rust firewall on
    # freshly modified/scrubbed upstream SVGs so we never double-process unchanged upstream SVGs)
    source_records: Dict[str, List[Dict[str, Any]]] = {}
    svgs_to_firewall: Dict[str, str] = {}   # new_id -> SVG needing Rust figsmith-svg firewall
    svgs_passthrough: Dict[str, str] = {}   # new_id -> already-normalized unchanged upstream SVG

    for pack_id, m, svgs in [
        ("pack-niaid-bioart", old_niaid_m, old_niaid_svgs),
        ("pack-reactome-molecular", old_react_m, old_react_svgs),
        ("pack-health-clinical-cc0", old_health_m, old_health_svgs),
        ("pack-scidraw-models", old_scidraw_m, old_scidraw_svgs),
        ("pack-bioicons-community", old_bio_m, old_bio_svgs),
    ]:
        cleaned_list: List[Dict[str, Any]] = []
        for ic in m["icons"]:
            orig_svg = svgs[ic["svg_path"]]
            new_rec, new_svg = _apply_hygiene_to_record(
                ic, orig_svg, canonical_cat_map, is_upstream=True
            )
            if new_rec is None or new_svg is None:
                continue
            cleaned_list.append(new_rec)
            if new_svg != orig_svg:
                svgs_to_firewall[new_rec["id"]] = new_svg
            else:
                svgs_passthrough[new_rec["id"]] = new_svg
        source_records[pack_id] = cleaned_list
        print(f"  [upstream] {pack_id}: {len(m['icons'])} -> {len(cleaned_list)} icons")

    # Clean figsmith_studio records from old hero pack (192 bespoke icons -> run through Rust firewall)
    studio_records: List[Dict[str, Any]] = []
    for ic in old_hero_m["icons"]:
        if ic["source"] != "figsmith_studio":
            continue
        new_rec, new_svg = _apply_hygiene_to_record(
            ic, old_hero_svgs[ic["svg_path"]], canonical_cat_map, is_upstream=False
        )
        if new_rec is not None and new_svg is not None:
            studio_records.append(new_rec)
            svgs_to_firewall[new_rec["id"]] = new_svg
    print(f"  [studio]   figsmith_studio: {len(studio_records)} icons")

    # Load fresh editorial v1/v2 (5,128 bible + 50,000 shard_v2_01..20 incl. RDKit chemistry shard_v2_13..20!)
    raw_ed_v12, raw_ed_v12_svgs = _load_editorial_v1_v2_records()
    ed_v12_records: List[Dict[str, Any]] = []
    for ic in raw_ed_v12:
        new_rec, new_svg = _apply_hygiene_to_record(
            ic, raw_ed_v12_svgs[ic["id"]], canonical_cat_map, is_upstream=False
        )
        if new_rec is not None and new_svg is not None:
            ed_v12_records.append(new_rec)
            svgs_to_firewall[new_rec["id"]] = new_svg
    print(f"  [ed v1/v2] figsmith_editorial (bible + shard_v2_01..20): {len(ed_v12_records)} icons")

    # Load fresh editorial v3 (20,000 shard_v3_01..20 incl. RDKit chemistry shard_v3_16!)
    raw_ed_v3, raw_ed_v3_svgs = _load_editorial_v3_records()
    ed_v3_records: List[Dict[str, Any]] = []
    for ic in raw_ed_v3:
        new_rec, new_svg = _apply_hygiene_to_record(
            ic, raw_ed_v3_svgs[ic["id"]], canonical_cat_map, is_upstream=False
        )
        if new_rec is not None and new_svg is not None:
            ed_v3_records.append(new_rec)
            svgs_to_firewall[new_rec["id"]] = new_svg
    print(f"  [ed v3]    figsmith_editorial (shard_v3_01..20): {len(ed_v3_records)} icons")

    # Run updated Rust figsmith-svg OWASP/roxmltree firewall over all editorial, studio & scrubbed SVGs!
    print(
        f"[rebuild-all] Running Rust figsmith-svg firewall over {len(svgs_to_firewall):,} SVGs "
        f"(preserving {len(svgs_passthrough):,} already-normalized upstream SVGs verbatim)..."
    )
    sanitized_map = _sanitize_svgs_with_rust(svgs_to_firewall, rust_helper_bin, work_dir)
    for iid, svg_text in svgs_passthrough.items():
        b = svg_text.encode("utf-8")
        sanitized_map[iid] = (svg_text, _sha256_bytes(b), len(b))
    clean_svg_by_id: Dict[str, str] = {}

    def _attach_sanitized(rec_list: List[Dict[str, Any]]) -> None:
        for rec in rec_list:
            clean_xml, sha_norm, nbytes = sanitized_map[rec["id"]]
            rec["sha256_norm"] = sha_norm
            rec["norm_bytes"] = nbytes
            clean_svg_by_id[rec["id"]] = clean_xml

    for lst in source_records.values():
        _attach_sanitized(lst)
    _attach_sanitized(studio_records)
    _attach_sanitized(ed_v12_records)
    _attach_sanitized(ed_v3_records)

    # Assemble pack-zero-attribution-cc0 from canonical cleaned source records
    zero_records: List[Dict[str, Any]] = []
    for src_pack in (
        "pack-niaid-bioart",
        "pack-health-clinical-cc0",
        "pack-scidraw-models",
        "pack-bioicons-community",
    ):
        for rec in source_records[src_pack]:
            if rec["zero_attribution_eligible"]:
                zero_records.append(rec)
    source_records["pack-zero-attribution-cc0"] = zero_records

    # Assemble pack-core-hero: curated NIAID + Servier + Studio + Editorial v1/v2, then deduplicate sha256_norm!
    # Map old hero upstream IDs through FALCON_RENAMES so renamed Servier tubes stay in pack-core-hero.
    hero_upstream_new_ids = {FALCON_RENAMES.get(i, (i,))[0] for i in hero_upstream_old_ids}
    hero_raw_records: List[Dict[str, Any]] = []
    for rec in source_records["pack-niaid-bioart"] + source_records["pack-bioicons-community"]:
        if rec["id"] in hero_upstream_new_ids:
            hero_raw_records.append(rec)
    hero_raw_records.extend(studio_records)
    hero_raw_records.extend(ed_v12_records)

    # Collect pinned IDs that MUST survive hash deduplication (templates + export_web_catalog pins)
    import export_web_catalog as ewc

    pinned_ids: Set[str] = (
        load_template_icon_ids()
        | ewc.load_editorial_v2_icon_ids()
        | set(ewc.CURATED_FEATURED_HERO_IDS)
        | set(ewc.PINNED_EDITORIAL_IDS)
        | set(ewc.MANDATORY_SHOWCASE_IDS)
        | set(ewc.FLAGSHIP_STUDIO_HERO_IDS)
    )
    hero_dedup_records, hero_dropped_dups = _deduplicate_hero_by_sha(hero_raw_records, pinned_ids)
    print(
        f"  [dedup]    pack-core-hero: {len(hero_raw_records)} -> {len(hero_dedup_records)} "
        f"(deduplicated {hero_dropped_dups} shared-hash entries)"
    )

    # Assert zero ID overlap between pack-core-hero and pack-editorial-v3
    hero_id_set = {r["id"] for r in hero_dedup_records}
    v3_id_set = {r["id"] for r in ed_v3_records}
    overlap = hero_id_set & v3_id_set
    assert not overlap, f"Hero / V3 ID collision: {sorted(overlap)[:10]}"

    all_pack_records: Dict[str, List[Dict[str, Any]]] = {
        "pack-core-hero": hero_dedup_records,
        "pack-niaid-bioart": source_records["pack-niaid-bioart"],
        "pack-reactome-molecular": source_records["pack-reactome-molecular"],
        "pack-health-clinical-cc0": source_records["pack-health-clinical-cc0"],
        "pack-scidraw-models": source_records["pack-scidraw-models"],
        "pack-bioicons-community": source_records["pack-bioicons-community"],
        "pack-zero-attribution-cc0": source_records["pack-zero-attribution-cc0"],
        "pack-editorial-v3": ed_v3_records,
    }

    # Write ALL 8 .fspack archives
    print("[rebuild-all] Writing all 8 deterministic .fspack archives (tar + zstd -11)...")
    summaries: List[Dict[str, Any]] = []
    summary_by_id: Dict[str, Dict[str, Any]] = {}
    for pid in PACK_ORDER:
        out_path = PACKS_DIR / f"{pid}.fspack"
        summ = _write_fspack(pid, all_pack_records[pid], clean_svg_by_id, out_path)
        summaries.append(summ)
        summary_by_id[pid] = summ
        print(
            f"  [PACK] {summ['filename']:34s} icons={summ['icon_count']:6d} "
            f"mb={summ['compressed_mb']:6.3f} sha256={summ['sha256'][:16]}"
        )

    # Update corpus/packs/packs-index.json
    packs_index = {
        "schema_version": "figsmith.packs_index.v1",
        "total_packs": len(summaries),
        "packs": summaries,
    }
    (PACKS_DIR / "packs-index.json").write_text(
        json.dumps(packs_index, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    # Mirror pack-core-hero.fspack & pack-editorial-v3.fspack to apps/web/public/packs/
    WEB_PACKS_DIR.mkdir(parents=True, exist_ok=True)
    for web_pid in ("pack-core-hero", "pack-editorial-v3"):
        src = PACKS_DIR / f"{web_pid}.fspack"
        dst = WEB_PACKS_DIR / f"{web_pid}.fspack"
        shutil.copy2(src, dst)
        assert _sha256_bytes(src.read_bytes()) == _sha256_bytes(dst.read_bytes())

    # Emit apps/web/public/packs/packs-manifest.json
    web_manifest = _build_web_packs_manifest(
        summary_by_id["pack-core-hero"],
        summary_by_id["pack-editorial-v3"],
    )
    (WEB_PACKS_DIR / "packs-manifest.json").write_text(
        json.dumps(web_manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Emit apps/web/public/packs/v4-search-index.json
    v4_index = _build_v4_search_index(hero_dedup_records, ed_v3_records)
    v4_raw = json.dumps(v4_index, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    v4_gz = gzip.compress(v4_raw, compresslevel=9)
    assert len(v4_gz) <= V4_INDEX_MAX_GZIPPED_BYTES, (
        f"v4-search-index.json.gz too large: {len(v4_gz):,} B > {V4_INDEX_MAX_GZIPPED_BYTES:,} B"
    )
    (WEB_PACKS_DIR / "v4-search-index.json").write_bytes(v4_raw)
    print(
        f"  [WEB]  v4-search-index.json: totalIcons={v4_index['totalIcons']} "
        f"non_cc0_credits={len(v4_index['attribution'])} "
        f"raw={len(v4_raw)/1e6:.2f} MB gz={len(v4_gz)/(1024*1024):.3f} MiB"
    )

    # Export core-web-catalog.json and sync to apps/web/public/packs/
    subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "export_web_catalog.py"), "--sync-web"],
        check=True,
    )

    # Pure-Rust verification via rust pack helper (ruzstd + trademark firewall + FsPack::load)
    print("[rebuild-all] Running pure-Rust ruzstd + FsPack::load verification on all 8 packs...")
    subprocess.run([str(rust_helper_bin), "verify-packs", str(PACKS_DIR)], check=True)
    subprocess.run([str(rust_helper_bin), "verify-packs", str(WEB_PACKS_DIR)], check=True)

    return {
        "packs": summaries,
        "hero_dedup_dropped": hero_dropped_dups,
        "v4_raw_bytes": len(v4_raw),
        "v4_gzipped_bytes": len(v4_gz),
        "v4_non_cc0_attribution_count": len(v4_index["attribution"]),
    }


def inspect_fspack_python(pack_path: Path, max_mb: float | None = None) -> Dict[str, Any]:
    """Independently decompress a .fspack via zstd CLI and audit every icon & synonym."""
    raw = pack_path.read_bytes()
    size_mb = len(raw) / (1024.0 * 1024.0)
    if max_mb is not None and size_mb > max_mb:
        raise AssertionError(f"{pack_path.name} is {size_mb:.3f} MB > {max_mb} MB limit")

    pack_sha = hashlib.sha256(raw).hexdigest()
    proc = subprocess.run(
        ["zstd", "-d", "-c", str(pack_path)],
        check=True,
        capture_output=True,
    )
    tar_bytes = proc.stdout
    manifest = None
    ont_index = None
    svg_hashes: Dict[str, str] = {}
    bad_xml = []

    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            data = tf.extractfile(member).read()
            if member.name == "manifest.v1.json":
                manifest = json.loads(data.decode("utf-8"))
            elif member.name == "ontology_index.json":
                ont_index = json.loads(data.decode("utf-8"))
            elif member.name.endswith(".svg"):
                svg_hashes[member.name] = hashlib.sha256(data).hexdigest()
                try:
                    root = ET.fromstring(data)
                    if not root.tag.endswith("svg"):
                        bad_xml.append(member.name)
                except ET.ParseError:
                    bad_xml.append(member.name)

    assert manifest is not None, "missing manifest.v1.json"
    assert ont_index is not None, "missing ontology_index.json"
    assert not bad_xml, f"Invalid XML SVGs: {bad_xml[:5]}"

    leaks_license = []
    leaks_tm = []
    leaks_hra = []
    bad_hashes = []
    bad_vb = []
    bad_cats = []
    bad_lic_url = []
    category_counts: Dict[str, int] = {}

    for ic in manifest["icons"]:
        spdx_res = normalize_spdx(ic["spdx"])
        if not spdx_res:
            leaks_license.append((ic["id"], ic["spdx"]))
        lic_url = ic.get("license_url") or ""
        if not lic_url.startswith("https://"):
            bad_lic_url.append((ic["id"], lic_url))
        allow_np = ic.get("source") == "figsmith_studio" and ic.get("id") == "fs_studio_protein_nanopore"
        if not allow_np:
            tm = check_trademark(ic["id"], ic["title"], ic["author"])
            if tm:
                leaks_tm.append((ic["id"], f"legacy:{tm}"))
            for field in (ic["id"], ic["title"]):
                tm2 = match_trademark_term(field, allow_bio_nanopore=False)
                if tm2:
                    leaks_tm.append((ic["id"], f"toml:{tm2[1]}"))
            for syn in (ic.get("semantics") or {}).get("synonyms") or []:
                tm3 = match_trademark_term(syn, allow_bio_nanopore=False)
                if tm3:
                    leaks_tm.append((ic["id"], f"syn:{syn}"))
        col = (ic.get("collection") or "").lower()
        if "human reference atlas" in col and ic.get("zero_attribution_eligible"):
            leaks_hra.append(ic["id"])
        if manifest.get("zero_attribution_only") and not ic.get("zero_attribution_eligible"):
            leaks_hra.append(ic["id"])
        if svg_hashes.get(ic["svg_path"]) != ic["sha256_norm"]:
            bad_hashes.append(ic["id"])
        minor = min(float(ic["viewbox_width"]), float(ic["viewbox_height"]))
        if abs(minor - 128.0) > 0.5:
            bad_vb.append((ic["id"], ic["viewbox_width"], ic["viewbox_height"]))
        cat = ic.get("category")
        if cat not in VALID_VISUAL_CATEGORIES:
            bad_cats.append((ic["id"], cat))
        else:
            category_counts[cat] = category_counts.get(cat, 0) + 1

    assert not leaks_license, f"Disallowed SPDX leaks: {leaks_license[:5]}"
    assert not leaks_tm, f"Trademark leaks: {leaks_tm[:5]}"
    assert not leaks_hra, f"HRA/Zero-Attr leaks: {leaks_hra[:5]}"
    assert not bad_hashes, f"SHA-256 mismatches: {bad_hashes[:5]}"
    assert not bad_vb, f"Non-128 canonical viewBoxes: {bad_vb[:5]}"
    assert not bad_cats, f"Invalid/null categories: {bad_cats[:5]}"
    assert not bad_lic_url, f"Missing license_url: {bad_lic_url[:5]}"
    if pack_path.name == "pack-core-hero.fspack":
        allowed_hero_sources = {
            "niaid_bioart",
            "bioicons_servier",
            "figsmith_studio",
            "figsmith_editorial",
        }
        bad_sources = sorted(set(manifest["source_counts"].keys()) - allowed_hero_sources)
        assert not bad_sources, f"Non-cohesive sources leaked into pack-core-hero.fspack: {bad_sources}"

    terms = ont_index.get("term_to_icons", {})
    key_wetlab = {k: len(terms.get(k, [])) for k in ("treg", "cas9", "lnp", "aav", "96-well")}

    return {
        "pack_id": manifest["pack_id"],
        "file": pack_path.name,
        "icon_count": manifest["icon_count"],
        "compressed_mb": round(size_mb, 3),
        "sha256": pack_sha,
        "source_counts": manifest["source_counts"],
        "license_counts": manifest["license_counts"],
        "category_counts": dict(sorted(category_counts.items())),
        "ontology_terms": ont_index["total_terms"],
        "ontology_ids": ont_index["total_ontology_ids"],
        "wetlab_synonym_hits": key_wetlab,
        "leaks": 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Build or audit FigSmith .fspack archives")
    default_work_dir = Path(os.environ.get("FIGSMITH_FSPACK_WORK_DIR", str(Path(tempfile.gettempdir()) / "figsmith_fspack_work")))
    ap.add_argument("--rebuild-all", action="store_true", help="Rebuild all 8 .fspack archives + web packs with full hygiene & RDKit chemistry shards")
    ap.add_argument("--rust-helper", type=Path, default=None, help="Path to compiled Rust figsmith-svg pack helper binary for firewall & ruzstd verification")
    ap.add_argument("--work-dir", type=Path, default=default_work_dir, help="Temporary working directory for batch sanitization")
    ap.add_argument("--build", action="store_true", help="Run figsmith-ingest build-corpus via locked cargo")
    ap.add_argument(
        "--curated-hero",
        action="store_true",
        help="Rebuild cohesive studio-shaded pack-core-hero.fspack from normalized corpus via locked cargo",
    )
    ap.add_argument(
        "--manifest",
        type=Path,
        default=RAW_DIR / "manifest_v1_raw.json",
        help="Path to raw manifest_v1_raw.json",
    )
    ap.add_argument("--hero-count", type=int, default=57020, help="Target curated hero icon count")
    ap.add_argument("--hero-max-mb", type=float, default=64.0, help="Max pack-core-hero.fspack MB (default: 64.0)")
    ap.add_argument("--sheets", action="store_true", help="Also generate QA contact sheets (default: off)")
    ap.add_argument("--audit", action="store_true", help="Audit all built .fspack files in corpus/packs/")
    args = ap.parse_args()

    if args.rebuild_all:
        assert args.rust_helper is not None and args.rust_helper.exists(), (
            "--rebuild-all requires --rust-helper pointing to compiled Rust figsmith-svg helper"
        )
        res = rebuild_all_packs(args.rust_helper, args.work_dir)
        print(json.dumps(res, indent=2))
        return 0

    if args.curated_hero:
        cargo_args = [
            "run", "--release", "-p", "figsmith-ingest", "--",
            "build-curated-hero",
            str(CORPUS_DIR),
            "--hero-count", str(args.hero_count),
        ]
        rc = run_locked_cargo(cargo_args)
        if rc != 0:
            return rc
    elif args.build:
        cargo_args = [
            "run", "--release", "-p", "figsmith-ingest", "--",
            "build-corpus",
            str(args.manifest),
            str(CORPUS_DIR),
            "--hero-count", str(args.hero_count),
        ]
        if not args.sheets:
            cargo_args.append("--no-sheets")
        rc = run_locked_cargo(cargo_args)
        if rc != 0:
            return rc

    if args.audit or (not args.build and not args.curated_hero):
        packs_dir = CORPUS_DIR / "packs"
        reports = []
        for p in sorted(packs_dir.glob("*.fspack")):
            cap = args.hero_max_mb if p.name == "pack-core-hero.fspack" else None
            rep = inspect_fspack_python(p, max_mb=cap)
            reports.append(rep)
            print(
                f"  [AUDIT OK] {rep['file']}: {rep['icon_count']} icons | "
                f"{rep['compressed_mb']} MB | terms={rep['ontology_terms']} | "
                f"wetlab={rep['wetlab_synonym_hits']} | leaks=0"
            )
            if p.name == "pack-core-hero.fspack":
                print(f"    sources:    {rep['source_counts']}")
                print(f"    categories: {rep['category_counts']}")
        disk_mb = dir_size_bytes(CORPUS_DIR) / (1024 * 1024)
        assert disk_mb * 1024 * 1024 < MAX_CORPUS_DISK_BYTES, f"Disk budget exceeded: {disk_mb:.1f} MB"
        print(f"Total corpus/ disk usage: {disk_mb:.2f} MB (budget < 1500 MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
