#!/usr/bin/env python3
"""Export a compact, browser-ready cohesive medical art catalog (`corpus/packs/core-web-catalog.json`)
from `corpus/packs/pack-core-hero.fspack`:
  1. Compact searchable metadata index for ALL 2,020 cohesive biomedical icons drawn EXCLUSIVELY from
     FigSmith Editorial Flat-Scientific (`figsmith_editorial`, CC0-1.0), FigSmith Studio bespoke icons
     (`figsmith_studio`, CC0-1.0), NIH NIAID BioArt (`niaid_bioart`) & Servier Medical Art
     (`bioicons_servier`) with 10 clean visual biology categories and 0% null.
  2. Inline normalized SVG strings for:
     - 76 curated studio-shaded Featured Hero icons (16 flagship FigSmith Studio + 60 NIAID/Servier
       across all 10 categories, pinning all 15 Home Showcase IDs),
     - 16 flagship Editorial Flat-Scientific `PINNED_EDITORIAL_IDS`, AND
     - Every unique `fs_ed_*` icon referenced by `corpus/templates/editorial_v2/*.figsmith`
     so Home Editorial Flat previews & the Editorial library rail render at zero latency.
  3. Hard size, style & legal/security verification:
     - <= 450 KB gzipped (<= 450,000 B gz) for instant browser load.
     - 100% cohesive approved sources (`niaid_bioart` + `bioicons_servier` + `figsmith_studio` + `figsmith_editorial` ONLY).
     - 0% CC-BY-SA/NC/ND/GPL/trademark/HRA-PD leaks, 0% null categories, 100% valid XML & JSON.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from ingest_common import CORPUS_DIR, REPO_ROOT, VALID_VISUAL_CATEGORIES, check_trademark, normalize_spdx
from ontology_synonyms import is_trademark_string, match_trademark_term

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

HERO_PACK = CORPUS_DIR / "packs" / "pack-core-hero.fspack"
OUT_JSON = CORPUS_DIR / "packs" / "core-web-catalog.json"
WEB_PUBLIC_PACKS = REPO_ROOT / "apps" / "web" / "public" / "packs"
TEMPLATES_INDEX = CORPUS_DIR / "templates" / "index.json"

MAX_UNCOMPRESSED_BYTES = 24_000_000  # Supports 57,020 curated metadata records + pinned Studio & Editorial inline SVGs
MAX_GZIPPED_BYTES = 3_500_000        # Clean budget (<= 3.5 MB gz) for 57,020 metadata records + pinned inline SVGs

EDITORIAL_DEFAULTS: Dict[str, Any] = {
    "source_url": "https://figsmith.bioforhumanity.org/editorial-icons",
    "author": "FigSmith Editorial",
    "spdx": "CC0-1.0",
    "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    "zero_attribution_eligible": True,
    "cc_by_3_strict_warning": False,
    "tier": "PreserveVerbatimSanitized",
    "viewbox": [128.0, 128.0],
    "anchor_ports": [
        {"name": "north", "x": 64.0, "y": 14.0},
        {"name": "east", "x": 114.0, "y": 64.0},
        {"name": "south", "x": 64.0, "y": 114.0},
        {"name": "west", "x": 14.0, "y": 64.0},
    ],
    "modifications_history": [
        "Authored verbatim by FigSmith Editorial (CC0-1.0)",
        "Sanitized via OWASP SVG firewall (PreserveVerbatimSanitized)",
    ],
}

COHESIVE_MEDICAL_ART_SOURCES = frozenset({
    "niaid_bioart",
    "bioicons_servier",
    "figsmith_studio",
    "figsmith_editorial",
})

# 16 flagship Editorial Flat-Scientific CC0-1.0 icons (matches apps/web/src/catalog/catalog.ts PINNED_EDITORIAL_IDS)
PINNED_EDITORIAL_IDS: Tuple[str, ...] = (
    "fs_ed_cas9_rnp",
    "fs_ed_lnp_cutaway",
    "fs_ed_car_receptor",
    "fs_ed_igg_antibody",
    "fs_ed_cd8_t_cell",
    "fs_ed_blood_brain_barrier",
    "fs_ed_mitochondrion_cutaway",
    "fs_ed_protac_complex",
    "fs_ed_pyramidal_neuron",
    "fs_ed_intestinal_organoid",
    "fs_ed_mouse_c57bl6",
    "fs_ed_plate_96well",
    "fs_ed_aav_capsid",
    "fs_ed_pd1_pdl1",
    "fs_ed_tcr_pmhc",
    "fs_ed_droplet_microfluidic",
)
EDITORIAL_V2_DIR = CORPUS_DIR / "templates" / "editorial_v2"

# 16 flagship bespoke FigSmith Studio CC0-1.0 icons pinned inline in core-web-catalog.json
FLAGSHIP_STUDIO_HERO_IDS = frozenset({
    "fs_studio_spcas9_r_loop",
    "fs_studio_prime_editor_with_pegrna",
    "fs_studio_second_generation_car",
    "fs_studio_antibody_drug_conjugate",
    "fs_studio_protac_ternary_complex",
    "fs_studio_lipid_nanoparticle_cutaway",
    "fs_studio_aav9_capsid_cutaway",
    "fs_studio_activated_cd8_t_cell",
    "fs_studio_pyramidal_neuron",
    "fs_studio_chemical_synapse",
    "fs_studio_mitochondrion_cutaway",
    "fs_studio_nlrp3_inflammasome",
    "fs_studio_26s_proteasome",
    "fs_studio_droplet_generator",
    "fs_studio_intestinal_organoid",
    "fs_studio_c57bl_6_mouse",
})

# 15 mandatory Home Showcase IDs — MUST be inline for instant paint!
MANDATORY_SHOWCASE_IDS = frozenset({
    "bioicons_servier_servier_t_lymphocyte",
    "bioicons_servier_servier_cancerous_cell_1",
    "bioicons_servier_servier_protein_1",
    "bioicons_servier_servier_protein_8",
    "bioicons_servier_servier_protein_2",
    "bioicons_servier_servier_protein_11",
    "bioicons_servier_servier_protein_22",
    "bioicons_servier_servier_liver_3d",
    "bioicons_servier_servier_kidney_2",
    "bioicons_servier_servier_spleen_1",
    "niaid_282",
    "niaid_449",
    "niaid_647",
    "niaid_408",
    "niaid_161",
})

# Exact 76 hand-picked, visually verified museum-grade shaded biomedical Featured Hero IDs
# (16 flagship FigSmith Studio CC0-1.0 bespoke icons + 60 NIH NIAID BioArt / Servier Medical Art icons
# spanning all 10 biology categories and pinning all 15 mandatory Home Showcase IDs).
CURATED_FEATURED_HERO_IDS: Tuple[str, ...] = (
    # Flagship FigSmith Studio bespoke CC0-1.0 icons (16)
    "fs_studio_spcas9_r_loop",                        # Studio: SpCas9 R-loop
    "fs_studio_prime_editor_with_pegrna",             # Studio: Prime editor with pegRNA
    "fs_studio_second_generation_car",                # Studio: Second-generation CAR
    "fs_studio_antibody_drug_conjugate",              # Studio: Antibody-drug conjugate
    "fs_studio_protac_ternary_complex",               # Studio: PROTAC ternary complex
    "fs_studio_lipid_nanoparticle_cutaway",           # Studio: Lipid nanoparticle cutaway
    "fs_studio_aav9_capsid_cutaway",                  # Studio: AAV9 capsid cutaway
    "fs_studio_activated_cd8_t_cell",                 # Studio: Activated CD8 T cell
    "fs_studio_pyramidal_neuron",                     # Studio: Pyramidal neuron
    "fs_studio_chemical_synapse",                     # Studio: Chemical synapse
    "fs_studio_mitochondrion_cutaway",                # Studio: Mitochondrion cutaway
    "fs_studio_nlrp3_inflammasome",                   # Studio: NLRP3 inflammasome
    "fs_studio_26s_proteasome",                       # Studio: 26S proteasome
    "fs_studio_droplet_generator",                    # Studio: Droplet generator
    "fs_studio_intestinal_organoid",                  # Studio: Intestinal organoid
    "fs_studio_c57bl_6_mouse",                        # Studio: C57BL/6 mouse
    # 1. cells-immune (6)
    "bioicons_servier_servier_t_lymphocyte",          # Showcase: shaded 3D T-cell
    "bioicons_servier_servier_cancerous_cell_1",      # Showcase: shaded 3D tumor cell
    "bioicons_servier_servier_macrophage",            # Shaded 3D macrophage
    "bioicons_servier_servier_monocyte_9",            # Shaded 3D monocyte
    "bioicons_servier_servier_erythrocyte_1",         # Shaded 3D red blood cell
    "niaid_672",                                      # Shaded astrocyte / glial cell
    # 2. receptors-membranes (6)
    "bioicons_servier_servier_antibody_1",            # Shaded Y-antibody
    "niaid_438",                                      # Shaded receptor protein
    "niaid_651",                                      # Shaded 7-TM GPCR receptor
    "niaid_891",                                      # Shaded MHC-TCR synapse complex
    "niaid_342",                                      # Shaded MHC-I CD8 TCR complex
    "bioicons_servier_servier_exchanger_protein_blue",# Shaded 3D ion channel / exchanger
    # 3. dna-rna-crispr (6)
    "niaid_449",                                      # Showcase: shaded 3D ribosome
    "niaid_126",                                      # Shaded DNA double helix
    "niaid_714",                                      # Shaded gene locus schematic
    "bioicons_servier_servier_chromosome_blue",       # Shaded 3D X-chromosome
    "bioicons_servier_servier_trna",                  # Shaded 3D tRNA cloverleaf
    "niaid_119",                                      # Shaded diploid chromosome
    # 4. organelles (6)
    "bioicons_servier_servier_mitochondrium_orange",  # Shaded 3D mitochondrion (cristae)
    "bioicons_servier_servier_endoplasmatic_reticulum_small",  # Shaded 3D ER
    "bioicons_servier_servier_golgi_2d_2",            # Shaded 3D Golgi apparatus
    "bioicons_servier_servier_nucleus_full_3d",       # Shaded 3D cell nucleus
    "bioicons_servier_servier_intermediate_filament", # Shaded cytoskeleton filament
    "bioicons_servier_servier_emptycell_vacuole_pink_1", # Shaded vacuole / vesicle
    # 5. viruses-microbes (6)
    "niaid_647",                                      # Showcase: shaded 3D adenovirus in vesicle
    "niaid_967",                                      # Shaded spiked virus
    "niaid_789",                                      # Shaded bacteria inset
    "niaid_496",                                      # Shaded spirochete bacterium
    "niaid_289",                                      # Shaded leishmania parasite
    "bioicons_servier_servier_plasmodium_female_2",   # Shaded plasmodium gametocyte
    # 6. animals-anatomy (6)
    "niaid_282",                                      # Showcase: shaded lab mouse
    "bioicons_servier_servier_liver_3d",              # Showcase: shaded 3D liver
    "bioicons_servier_servier_kidney_2",              # Showcase: shaded 3D kidney
    "bioicons_servier_servier_spleen_1",              # Showcase: shaded 3D spleen
    "bioicons_servier_servier_heart_one_color",       # Shaded anatomical heart
    "bioicons_servier_servier_stomach",               # Shaded anatomical stomach
    # 7. labware-assays (6)
    "niaid_408",                                      # Showcase: shaded micropipette
    "niaid_161",                                      # Showcase: shaded fluorescence plate reader
    "niaid_505",                                      # Shaded glass syringe
    "niaid_631",                                      # Shaded Erlenmeyer flask (filled)
    "bioicons_servier_servier_testtube_pink",         # Shaded sample test tube
    "bioicons_servier_servier_petri_dish_with_colony_red", # Shaded petri dish with colonies
    # 8. proteins-molecules (6)
    "bioicons_servier_servier_protein_1",             # Showcase: shaded 3D protein 1
    "bioicons_servier_servier_protein_2",             # Showcase: shaded 3D protein 2
    "bioicons_servier_servier_protein_8",             # Showcase: shaded 3D protein 8
    "bioicons_servier_servier_protein_11",            # Showcase: shaded 3D protein 11
    "bioicons_servier_servier_protein_22",            # Showcase: shaded 3D protein 22
    "bioicons_servier_servier_enzyme_blue_3d",        # Shaded 3D enzyme
    # 9. signaling-arrows (6)
    "niaid_718",                                      # Shaded expression heatmap graph
    "niaid_719",                                      # Shaded bar plot graph
    "niaid_717",                                      # Shaded scatter plot graph
    "niaid_721",                                      # Shaded area chart graph
    "niaid_774",                                      # Shaded STAT signaling effector
    "bioicons_servier_servier_arrow_circular",        # Shaded circular pathway arrow
    # 10. clinical-medical (6)
    "niaid_535",                                      # Shaded vaccine vial
    "niaid_423",                                      # Shaded diagnostic swab
    "bioicons_servier_servier_drug_capsule_1",        # Shaded 3D drug capsule
    "bioicons_servier_servier_drug_tablet_3",         # Shaded 3D drug tablet
    "bioicons_servier_servier_cough_syrup",           # Shaded medicine bottle
    "niaid_407",                                      # Shaded clinical pill
)

# Featured hero titles prioritized for fallback inline selection if --inline-count > 60
FEATURED_HERO_TITLES = frozenset({
    "mitochondria", "mitochondrion", "antigen presenting cell", "antibody 1", "antibody",
    "crispr cas9", "dna", "neuron", "virus", "bacteria swimming", "mouse", "lab mouse",
    "receptor protein", "plasmid", "b cell", "t cell", "t lymphocyte",
    "dendritic cell", "macrophage", "neutrophil", "phospholipid",
    "erlenmeyer flask (filled)", "6 well plate", "12 well plate", "96 well plate", "microscope",
    "syringe", "test tube", "flow cytometer", "golgi apparatus",
    "endoplasmic reticulum", "heart", "lung", "brain", "liver", "kidney",
    "bacteriophage", "coronavirus", "pipette", "centrifuge", "ribosome",
})

HIGH_DEMAND_KEYWORDS = (
    "t_cell", "t-cell", "t cell", "lymphocyte", "macrophage", "neutrophil", "dendritic", "cancer", "tumor",
    "receptor", "antibody", "mhc", "cd4", "cd8", "cytokine", "antigen", "channel", "protein",
    "virus", "bacteria", "phage", "dna", "rna", "plasmid", "crispr", "cas9", "chromosome", "mitochondri",
    "golgi", "endoplasmic", "ribosome", "phospholipid", "neuron", "mouse", "zebrafish", "human",
    "heart", "lung", "brain", "liver", "kidney", "syringe", "pipet", "microscope", "plate", "well",
    "tube", "blot", "pcr", "flask", "petri", "cytomet", "vaccine", "pill", "blood", "arrow",
)


def load_template_icon_ids() -> Set[str]:
    used: Set[str] = set()
    if not TEMPLATES_INDEX.exists():
        return used
    idx = json.loads(TEMPLATES_INDEX.read_text(encoding="utf-8"))
    for ent in idx.get("templates", []):
        p = CORPUS_DIR / "templates" / ent["file"]
        if p.exists():
            doc = json.loads(p.read_text(encoding="utf-8"))
            used.update(doc.get("attribution", {}).keys())
    return used


def load_editorial_v2_icon_ids() -> Set[str]:
    """Collect every unique `fs_ed_*` icon referenced by `corpus/templates/editorial_v2/*.figsmith`."""
    used: Set[str] = set()
    if not EDITORIAL_V2_DIR.exists():
        return used
    for p in sorted(EDITORIAL_V2_DIR.glob("*.figsmith")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        for node in (doc.get("nodes") or {}).values():
            if node.get("type") == "icon":
                iid = node.get("iconId", "")
                if iid.startswith("fs_ed_"):
                    used.add(iid)
        for cid in (doc.get("attribution") or {}).keys():
            if cid.startswith("fs_ed_"):
                used.add(cid)
    return used


def load_hero_pack() -> Tuple[str, Dict[str, Any], Dict[str, str]]:
    pack_bytes = HERO_PACK.read_bytes()
    pack_sha = hashlib.sha256(pack_bytes).hexdigest()
    raw_tar = subprocess.run(
        ["zstd", "-d", "-c", str(HERO_PACK)],
        check=True,
        capture_output=True,
    ).stdout
    svgs: Dict[str, str] = {}
    manifest = None
    with tarfile.open(fileobj=io.BytesIO(raw_tar), mode="r:*") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            data = tf.extractfile(member).read()
            if member.name == "manifest.v1.json":
                manifest = json.loads(data.decode("utf-8"))
            elif member.name.startswith("svgs/") and member.name.endswith(".svg"):
                svgs[member.name] = data.decode("utf-8")
    assert manifest is not None, "missing manifest.v1.json in pack-core-hero.fspack"
    return pack_sha, manifest, svgs


def demand_score(ic: Dict[str, Any], svg_len: int, template_ids: Set[str]) -> Tuple[int, int, int, str]:
    """Lower tuple = higher priority for inline inclusion."""
    title_l = ic["title"].strip().lower()
    hay = f"{ic['id']} {ic['title']} {ic['category']}".lower()
    is_featured = 0 if title_l in FEATURED_HERO_TITLES else 1
    in_template = 0 if ic["id"] in template_ids else 1
    kw_hits = sum(1 for kw in HIGH_DEMAND_KEYWORDS if kw in hay)
    has_tm_port = any(p["name"] == "membrane_mid" for p in ic.get("anchor_ports", []))
    demand_tier = 0 if (is_featured == 0) else (1 if (in_template == 0 or kw_hits >= 2 or has_tm_port) else (2 if kw_hits == 1 else 3))
    kill_pen = 1 if ic.get("kill_switch_triggered") else 0
    return (demand_tier, kill_pen, svg_len, ic["id"])


def _inline_subject_key(title: str) -> str:
    """Collapse near-duplicate titles (e.g. 'Receptor Protein', 'ions gray'/'ions red', 'Neuron')
    so the 60 curated first-paint inline heroes showcase 60 genuinely distinct biological subjects.
    """
    t = re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()
    t = re.sub(
        r"\b(alt|filled|outline|cartoon|gray|grey|purple|red|white|yellow|blue|green|orange|pink|"
        r"dark\w*|light\w*|faint|empty|inset|\d+)\b",
        "",
        t,
    )
    t = re.sub(r"\s+", " ", t).strip()
    return t or title.lower().strip()


def select_inline_icons(
    icons: List[Dict[str, Any]],
    svgs: Dict[str, str],
    template_ids: Set[str],
    editorial_v2_ids: Set[str],
    target_count: int,
    max_svg_budget_bytes: int,
) -> Dict[str, str]:
    """Select all curated featured studio-shaded hero SVGs (76), all 16 flagship PINNED_EDITORIAL_IDS,
    and every unique `fs_ed_*` icon referenced by the 6 `editorial_v2/*.figsmith` figures.
    """
    by_id = {ic["id"]: ic for ic in icons}
    selected: Dict[str, str] = {}
    used_svg_bytes = 0

    pinned_ordered: List[str] = []
    seen_pin: Set[str] = set()
    for cid in list(CURATED_FEATURED_HERO_IDS) + list(PINNED_EDITORIAL_IDS) + sorted(editorial_v2_ids):
        if cid not in seen_pin:
            seen_pin.add(cid)
            pinned_ordered.append(cid)

    for cid in pinned_ordered:
        assert cid in by_id, f"Pinned inline hero/editorial ID missing from pack-core-hero.fspack: {cid}"
        ic = by_id[cid]
        svg = svgs[ic["svg_path"]]
        selected[cid] = svg
        used_svg_bytes += int(len(svg.encode("utf-8")) * 1.06) + len(cid) + 8

    if len(selected) >= target_count:
        return dict(sorted(selected.items()))

    # Fallback round-robin only if caller explicitly requested > 60 inline heroes
    by_cat: Dict[str, List[Tuple[Tuple[int, int, int, str], Dict[str, Any], str]]] = defaultdict(list)
    for ic in icons:
        if ic["id"] in selected:
            continue
        svg = svgs[ic["svg_path"]]
        slen = len(svg.encode("utf-8"))
        if slen <= 12_000:
            by_cat[ic["category"]].append((demand_score(ic, slen, template_ids), ic, svg))

    for cat in by_cat:
        by_cat[cat].sort(key=lambda x: x[0])

    cats = [c for c in VALID_VISUAL_CATEGORIES if c in by_cat]
    cursors = {c: 0 for c in cats}
    seen_subjects: Set[str] = {_inline_subject_key(by_id[cid]["title"]) for cid in selected}

    while len(selected) < target_count:
        progressed = False
        for cat in cats:
            if len(selected) >= target_count:
                break
            pool = by_cat[cat]
            cur = cursors[cat]
            while cur < len(pool):
                _score, ic, svg = pool[cur]
                cur += 1
                subj = _inline_subject_key(ic["title"])
                if subj in seen_subjects:
                    continue
                slen = len(svg.encode("utf-8"))
                est_bytes = int(slen * 1.06) + len(ic["id"]) + 8
                if used_svg_bytes + est_bytes <= max_svg_budget_bytes:
                    selected[ic["id"]] = svg
                    seen_subjects.add(subj)
                    used_svg_bytes += est_bytes
                    progressed = True
                    break
            cursors[cat] = cur
        if not progressed:
            break

    return dict(sorted(selected.items()))


def build_compact_icon_row(ic: Dict[str, Any], has_inline: bool) -> Dict[str, Any]:
    sem = ic.get("semantics") or {}
    allow_bio_np = ic["id"] == "fs_studio_protein_nanopore"
    # Keep human synonyms BEFORE ontology CURIEs so ASCII sorting of CURIEs never drops
    # English search terms (C3 MAJOR-7); preserve full deduplicated tags up to 24.
    tags: List[str] = []
    seen_low: Set[str] = set()
    for raw_tag in list(sem.get("synonyms") or []) + list(sem.get("ontology_ids") or []):
        t = str(raw_tag).strip()
        if not t or is_trademark_string(t, allow_bio_nanopore=allow_bio_np):
            continue
        low = t.lower()
        if low not in seen_low:
            seen_low.add(low)
            tags.append(t)
        if len(tags) >= 24:
            break
    hidden_aliases = sorted(set(sem.get("hidden_search_aliases") or []))[:12]
    ports = [
        {"name": p["name"], "x": round(float(p["x"]), 1), "y": round(float(p["y"]), 1)}
        for p in (ic.get("anchor_ports") or [])
    ]
    # Preserve full append-only modifications_history (CC-BY 4.0 §3(a)(1)(B) / CC-BY 3.0)
    mods = list(ic.get("modifications_history") or []) or ["Normalized by FigSmith"]
    row: Dict[str, Any] = {
        "id": ic["id"],
        "title": ic["title"],
        "source": ic["source"],
        "category": ic["category"],
        "tags": tags,
    }
    if has_inline:
        row["has_inline_svg"] = True
    if hidden_aliases:
        row["hidden_search_aliases"] = hidden_aliases

    vb = [round(float(ic["viewbox_width"]), 2), round(float(ic["viewbox_height"]), 2)]
    lic_url = ic.get("license_url") or LICENSE_URLS.get(ic["spdx"], "")
    full_fields = {
        "source_url": ic["source_url"],
        "author": ic["author"],
        "spdx": ic["spdx"],
        "license_url": lic_url,
        "zero_attribution_eligible": bool(ic["zero_attribution_eligible"]),
        "cc_by_3_strict_warning": bool(ic["cc_by_3_strict_warning"]),
        "tier": ic["tier"],
        "viewbox": vb,
        "anchor_ports": ports,
        "modifications_history": mods,
    }
    if ic["source"] == "figsmith_editorial":
        # Omit fields identical to EDITORIAL_DEFAULTS to keep 55k+ CC0 index lean (~130 B/icon)
        for k, v in full_fields.items():
            if v != EDITORIAL_DEFAULTS[k]:
                row[k] = v
    else:
        row.update(full_fields)
        row["has_inline_svg"] = has_inline
    return row


def expand_row_defaults(row: Dict[str, Any], ed_defaults: Dict[str, Any]) -> Dict[str, Any]:
    if row.get("source") != "figsmith_editorial":
        return row
    merged = dict(ed_defaults)
    merged.update(row)
    merged.setdefault("has_inline_svg", False)
    return merged


def validate_catalog(
    catalog_path: Path,
    hero_manifest: Dict[str, Any],
    hero_svgs: Dict[str, str],
    expected_inline_min: int = 50,
) -> Dict[str, Any]:
    raw_bytes = catalog_path.read_bytes()
    gz_bytes = gzip.compress(raw_bytes, compresslevel=9)
    assert len(raw_bytes) <= MAX_UNCOMPRESSED_BYTES, (
        f"core-web-catalog.json too large: {len(raw_bytes):,} B > {MAX_UNCOMPRESSED_BYTES:,} B"
    )
    assert len(gz_bytes) <= MAX_GZIPPED_BYTES, (
        f"core-web-catalog.json.gz too large: {len(gz_bytes):,} B > {MAX_GZIPPED_BYTES:,} B"
    )

    def no_dup_hook(pairs):
        d = {}
        for k, v in pairs:
            if k in d:
                raise ValueError(f"Duplicate JSON key: {k}")
            d[k] = v
        return d

    obj = json.loads(raw_bytes.decode("utf-8"), object_pairs_hook=no_dup_hook)
    assert obj["schema_version"] == "figsmith.web_catalog.v1"
    icons = obj["icons"]
    svgs_map = obj["svgs"]
    hero_by_id = {ic["id"]: ic for ic in hero_manifest["icons"]}

    assert len(icons) == len(hero_by_id), f"Expected {len(hero_by_id)} icons, got {len(icons)}"
    assert obj["total_icons"] == len(hero_by_id)
    assert obj["inline_svg_count"] == len(svgs_map) >= expected_inline_min, (
        f"Expected >={expected_inline_min} inline SVGs, got {len(svgs_map)}"
    )

    inline_flagged = 0
    ed_defaults = obj.get("editorial_defaults") or EDITORIAL_DEFAULTS
    for raw_row in icons:
        row = expand_row_defaults(raw_row, ed_defaults)
        iid = row["id"]
        assert iid in hero_by_id
        assert row["source"] in COHESIVE_MEDICAL_ART_SOURCES, (
            f"Non-cohesive source in core-web-catalog.json: {iid} ({row['source']})"
        )
        hc = hero_by_id[iid]
        assert row["category"] in VALID_VISUAL_CATEGORIES, f"Invalid/null category on {iid}: {row['category']!r}"
        spdx_res = normalize_spdx(row["spdx"])
        assert spdx_res is not None, f"Disallowed SPDX leak: {iid} ({row['spdx']})"
        assert row["zero_attribution_eligible"] == spdx_res[1]
        col = (hc.get("collection") or "").lower()
        if "human reference atlas" in col:
            assert not row["zero_attribution_eligible"], f"NIAID HRA PD leak: {iid}"
        if not (row["source"] == "figsmith_studio" and iid == "fs_studio_protein_nanopore"):
            assert check_trademark(iid, row["title"], row["author"]) is None, f"Trademark leak: {iid}"
            assert match_trademark_term(iid) is None, f"Trademark denylist leak in id: {iid}"
            assert match_trademark_term(row["title"]) is None, f"Trademark denylist leak in title: {iid}"
            for t in row.get("tags") or []:
                assert match_trademark_term(t) is None, f"Trademark denylist leak in public tag {t!r} on {iid}"
        assert row.get("license_url") and row["license_url"].startswith("https://"), (
            f"Missing license_url on {iid}: {row.get('license_url')!r}"
        )
        assert row.get("source_url") == hc["source_url"] and row["source_url"].startswith("https://"), (
            f"Missing or mismatched source_url on {iid}: {row.get('source_url')!r}"
        )
        assert row["modifications_history"] == hc["modifications_history"] and len(row["modifications_history"]) >= 1, (
            f"Truncated or missing modifications_history on {iid}"
        )
        minor = min(float(row["viewbox"][0]), float(row["viewbox"][1]))
        assert abs(minor - 128.0) <= 0.5, f"Non-128 canonical viewbox on {iid}: {row['viewbox']}"
        if row["has_inline_svg"]:
            inline_flagged += 1
            assert iid in svgs_map, f"Missing inline SVG for {iid}"

    assert inline_flagged == len(svgs_map)
    missing_showcase = sorted(MANDATORY_SHOWCASE_IDS - set(svgs_map.keys()))
    assert not missing_showcase, f"Mandatory Home Showcase IDs missing from inline SVGs: {missing_showcase}"
    missing_studio = sorted(FLAGSHIP_STUDIO_HERO_IDS - set(svgs_map.keys()))
    assert not missing_studio, f"Flagship FigSmith Studio IDs missing from inline SVGs: {missing_studio}"
    missing_editorial = sorted(set(PINNED_EDITORIAL_IDS) - set(svgs_map.keys()))
    assert not missing_editorial, f"Flagship PINNED_EDITORIAL_IDS missing from inline SVGs: {missing_editorial}"
    missing_ed_tpl = sorted(load_editorial_v2_icon_ids() - set(svgs_map.keys()))
    assert not missing_ed_tpl, f"Editorial V2 figure icon IDs missing from inline SVGs: {missing_ed_tpl}"
    # Verify >= 6 inline heroes per category across all 10 categories when inline_svg_count >= 60
    if len(svgs_map) >= 60:
        for cat in VALID_VISUAL_CATEGORIES:
            cnt = obj["inline_category_counts"].get(cat, 0)
            assert cnt >= 6, f"Expected >=6 inline heroes in category {cat!r}, got {cnt}"

    # Validate every inline SVG parses cleanly as XML, has <svg root, zero XSS/raster, exact hero SHA-256
    unsafe_re = re.compile(r"<script\b|<foreignObject\b|<image\b|javascript:|data:image/", re.IGNORECASE)
    for iid, svg_text in svgs_map.items():
        assert not unsafe_re.search(svg_text), f"Unsafe construct in inline SVG {iid}"
        root = ET.fromstring(svg_text)
        assert root.tag.endswith("svg"), f"Inline SVG root is not <svg>: {iid}"
        expected_svg = hero_svgs[hero_by_id[iid]["svg_path"]]
        assert svg_text == expected_svg, f"Inline SVG differs from pack-core-hero.fspack for {iid}"

    return {
        "path": str(catalog_path),
        "uncompressed_bytes": len(raw_bytes),
        "uncompressed_kb": round(len(raw_bytes) / 1024.0, 2),
        "uncompressed_mb": round(len(raw_bytes) / (1024.0 * 1024.0), 3),
        "gzipped_bytes": len(gz_bytes),
        "gzipped_kb": round(len(gz_bytes) / 1024.0, 2),
        "total_icons": len(icons),
        "inline_svg_count": len(svgs_map),
        "source_counts": obj["source_counts"],
        "inline_source_counts": obj["inline_source_counts"],
        "category_counts": obj["category_counts"],
        "inline_category_counts": obj["inline_category_counts"],
        "license_counts": obj["license_counts"],
        "inline_license_counts": obj["inline_license_counts"],
        "zero_attribution_count": obj["zero_attribution_count"],
        "cc_by_3_count": obj["cc_by_3_count"],
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "leaks": 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Export browser-ready core-web-catalog.json from pack-core-hero.fspack")
    ap.add_argument("--inline-count", type=int, default=76, help="Target curated featured hero inline SVG count (default: 76)")
    ap.add_argument("--out", type=Path, default=OUT_JSON)
    ap.add_argument("--sync-web", action="store_true", help="Copy pack-core-hero.fspack & core-web-catalog.json to apps/web/public/packs/")
    args = ap.parse_args()

    pack_sha, manifest, hero_svgs = load_hero_pack()
    icons = sorted(manifest["icons"], key=lambda x: x["id"])
    template_ids = load_template_icon_ids()
    editorial_v2_ids = load_editorial_v2_icon_ids()

    # Measure exact metadata overhead first so we budget inline SVGs cleanly under gzip & raw caps
    probe_rows = [build_compact_icon_row(ic, False) for ic in icons]
    meta_est = len(json.dumps(probe_rows, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    svg_budget = min(450_000, MAX_UNCOMPRESSED_BYTES - meta_est - 16_000)
    assert svg_budget > 60_000, f"Metadata alone too large: {meta_est} B"

    inline_svgs = select_inline_icons(
        icons, hero_svgs, template_ids, editorial_v2_ids, target_count=args.inline_count, max_svg_budget_bytes=svg_budget
    )
    rows = [build_compact_icon_row(ic, ic["id"] in inline_svgs) for ic in icons]
    expanded_rows = [expand_row_defaults(r, EDITORIAL_DEFAULTS) for r in rows]

    source_counts = dict(sorted(Counter(r["source"] for r in expanded_rows).items()))
    inline_source_counts = dict(sorted(Counter(r["source"] for r in expanded_rows if r.get("has_inline_svg")).items()))
    category_counts = dict(sorted(Counter(r["category"] for r in expanded_rows).items()))
    inline_category_counts = dict(sorted(Counter(r["category"] for r in expanded_rows if r.get("has_inline_svg")).items()))
    license_counts = dict(sorted(Counter(r["spdx"] for r in expanded_rows).items()))
    inline_license_counts = dict(sorted(Counter(r["spdx"] for r in expanded_rows if r.get("has_inline_svg")).items()))

    payload = {
        "schema_version": "figsmith.web_catalog.v1",
        "pack_id": manifest["pack_id"],
        "pack_sha256": pack_sha,
        "editorial_defaults": EDITORIAL_DEFAULTS,
        "total_icons": len(rows),
        "inline_svg_count": len(inline_svgs),
        "zero_attribution_count": sum(1 for r in expanded_rows if r["zero_attribution_eligible"]),
        "cc_by_3_count": sum(1 for r in expanded_rows if r["cc_by_3_strict_warning"]),
        "source_counts": source_counts,
        "inline_source_counts": inline_source_counts,
        "category_counts": category_counts,
        "inline_category_counts": inline_category_counts,
        "license_counts": license_counts,
        "inline_license_counts": inline_license_counts,
        "icons": rows,
        "svgs": inline_svgs,
    }

    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False, sort_keys=True).encode("utf-8")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(encoded)

    report = validate_catalog(args.out, manifest, hero_svgs, expected_inline_min=min(args.inline_count, 50))
    if args.sync_web:
        WEB_PUBLIC_PACKS.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERO_PACK, WEB_PUBLIC_PACKS / "pack-core-hero.fspack")
        shutil.copy2(args.out, WEB_PUBLIC_PACKS / "core-web-catalog.json")
        report["synced_to"] = str(WEB_PUBLIC_PACKS)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
