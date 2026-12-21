#!/usr/bin/env python3
"""Biomedical Ontology & Wet-Lab Synonym Enrichment Engine (CL, GO:CC/BP, MeSH, Uberon, NCBITaxon, EFO).
Covers wet-lab abbreviations (Treg, Cas9, LNP, AAV, 96-well, FACS, WB, scRNA-seq, etc.)
and hidden brand-to-generic search aliases (Ruling R-17: never display brand names in titles!).
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

# Each rule: (pattern_regex, ontology_ids, synonyms, hidden_brand_aliases)
ONTOLOGY_RULES: List[Tuple[str, List[str], List[str], List[str]]] = [
    # --- Cell Ontology (CL): Immunology & Hematology ---
    (
        r"\b(treg|regulatory[\s_-]*t|foxp3)\b",
        ["CL:0000815", "MESH:D050378"],
        ["Treg", "regulatory T cell", "CD4+CD25+FOXP3+", "suppressor T cell", "lymphocyte"],
        [],
    ),
    (
        r"\b(t[\s_-]*cell|t[\s_-]*lymphocyte|cytotoxic[\s_-]*t|cd8|cd4|th1|th2|th17|helper[\s_-]*t|car[\s_-]*t)\b",
        ["CL:0000084", "CL:0000910", "CL:0000815", "MESH:D013601"],
        ["T cell", "T lymphocyte", "Treg", "CD4 T cell", "CD8 CTL", "killer T cell", "TIL", "Th1", "Th17", "CAR-T"],
        [],
    ),
    (
        r"\b(b[\s_-]*cell|b[\s_-]*lymphocyte|plasma[\s_-]*cell)\b",
        ["CL:0000236", "CL:0000786", "MESH:D001402"],
        ["B cell", "B lymphocyte", "plasma cell", "plasmablast", "antibody-secreting cell"],
        [],
    ),
    (
        r"\b(nk[\s_-]*cell|natural[\s_-]*killer)\b",
        ["CL:0000623", "MESH:D007694"],
        ["NK cell", "natural killer cell", "innate lymphoid cell", "ILC"],
        [],
    ),
    (
        r"\b(macrophage|kupffer|phagocyt|monocyte)\b",
        ["CL:0000235", "CL:0000863", "CL:0000890", "MESH:D008264"],
        ["macrophage", "M1 macrophage", "M2 macrophage", "TAM", "monocyte", "phagocyte", "myeloid"],
        [],
    ),
    (
        r"\b(neutrophil|granulocyte|eosinophil|basophil|mast[\s_-]*cell)\b",
        ["CL:0000775", "CL:0000094", "MESH:D009504"],
        ["neutrophil", "PMN", "NETs", "NETosis", "granulocyte", "leukocyte", "innate immune"],
        [],
    ),
    (
        r"\b(dendritic|langerhans|apc)\b",
        ["CL:0000451", "MESH:D003713"],
        ["dendritic cell", "DC", "cDC1", "cDC2", "pDC", "antigen presenting cell", "APC"],
        [],
    ),
    (
        r"\b(erythrocyte|red[\s_-]*blood|rbc|platelet|thrombocyte|blood[\s_-]*cell)\b",
        ["CL:0000232", "CL:0000233", "MESH:D004912"],
        ["RBC", "erythrocyte", "red blood cell", "platelet", "hematology", "blood"],
        [],
    ),
    # --- Cell Ontology (CL): Neuroscience, Epithelial, Stem, Tumor ---
    (
        r"\b(neuron|pyramidal|purkinje|axon|dendrite|synap|interneuron)\b",
        ["CL:0000540", "GO:0045202", "MESH:D009474"],
        ["neuron", "nerve cell", "synapse", "axon", "dendrite", "neuroscience", "CNS"],
        [],
    ),
    (
        r"\b(astrocyte|microglia|oligodendrocyte|schwann|glia)\b",
        ["CL:0000127", "CL:0000129", "CL:0000128", "MESH:D009457"],
        ["glia", "astrocyte", "microglia", "oligodendrocyte", "neuroinflammation", "BBB"],
        [],
    ),
    (
        r"\b(stem[\s_-]*cell|ipsc|embryonic|hsc|progenitor|organoid)\b",
        ["CL:0000034", "MESH:D013234"],
        ["stem cell", "iPSC", "ESC", "HSC", "pluripotent", "organoid", "differentiation"],
        [],
    ),
    (
        r"\b(tumor|tumour|cancer|carcinoma|melanoma|sarcoma|metastas|oncolog)\b",
        ["CL:0001063", "MESH:D009369"],
        ["tumor", "cancer cell", "TME", "tumor microenvironment", "oncology", "metastasis", "PDX"],
        [],
    ),
    (
        r"\b(epitheli|endotheli|fibroblast|hepatocyte|cardiomyocyte|adipocyte|myocyte|keratinocyte)\b",
        ["CL:0000066", "CL:0000115", "CL:0000057", "MESH:D004847"],
        ["epithelial", "endothelial", "fibroblast", "CAF", "stroma", "parenchyma", "tissue"],
        [],
    ),
    # --- Gene Ontology (GO:CC / GO:BP): Organelles & Subcellular ---
    (
        r"\b(mitochondri|cristae|oxphos)\b",
        ["GO:0005739", "SL:0173", "MESH:D008928"],
        ["mitochondrion", "mitochondria", "OXPHOS", "ETC", "ATP", "mitophagy"],
        [],
    ),
    (
        r"\b(nucleu|nucleol|nuclear[\s_-]*pore|chromatin|chromosome)\b",
        ["GO:0005634", "SL:0191", "MESH:D002467"],
        ["nucleus", "chromatin", "chromosome", "nuclear envelope", "histone", "nucleosome"],
        [],
    ),
    (
        r"\b(endoplasmic|golgi|lysosom|endosom|peroxisom|ribosom|vesicle|exosom|vacuole)\b",
        ["GO:0005783", "GO:0005794", "GO:0005764", "GO:0005840", "MESH:D015388"],
        ["organelle", "ER", "Golgi", "lysosome", "endosome", "ribosome", "exosome", "EV", "autophagy"],
        [],
    ),
    (
        r"\b(membrane|bilayer|phospholipid|lipid[\s_-]*nanoparticle|lnp|liposom|micelle)\b",
        ["GO:0005886", "CHEBI:18059", "MESH:D002462"],
        ["plasma membrane", "lipid bilayer", "LNP", "lipid nanoparticle", "mRNA-LNP", "liposome", "phospholipid"],
        [],
    ),
    # --- Nucleic Acids, CRISPR, Gene Therapy, Proteins & Receptors ---
    (
        r"\b(crispr|cas9|cas12|cas13|sgrna|grna|gene[\s_-]*edit|base[\s_-]*edit|prime[\s_-]*edit)\b",
        ["SO:0001459", "GO:0006302", "MESH:D000072222"],
        ["CRISPR", "Cas9", "dCas9", "SpCas9", "sgRNA", "gRNA", "RNP", "NHEJ", "HDR", "base editing", "prime editing"],
        [],
    ),
    (
        r"\b(dna|double[\s_-]*helix|plasmid|vector|genome|nucleic|oligo|pcr|primer)\b",
        ["SO:0000352", "GO:0005694", "MESH:D004247"],
        ["DNA", "dsDNA", "B-DNA", "plasmid", "Cas9", "CRISPR", "HDR", "NHEJ", "qPCR", "RT-qPCR", "ATAC-seq", "ChIP-seq"],
        [],
    ),
    (
        r"\b(rna|mrna|sirna|shrna|trna|rrna|mirna|transcript|aso)\b",
        ["SO:0000356", "GO:0003723", "MESH:D012313"],
        ["RNA", "mRNA", "mRNA-LNP", "siRNA", "shRNA", "sgRNA", "ASO", "scRNA-seq", "snRNA-seq", "RNA-seq"],
        [],
    ),
    (
        r"\b(antibod|immunoglobulin|igg|igm|iga|ige|fab|scfv|mab|adc|bispecific)\b",
        ["GO:0019814", "MESH:D000906"],
        ["antibody", "IgG", "mAb", "ADC", "BiTE", "Fab", "scFv", "immunoassay", "ELISA", "Western blot", "IF", "IHC"],
        [],
    ),
    (
        r"\b(receptor|gpcr|rtk|tcr|bcr|mhc|hla|pd-1|pd1|pdl1|ctla|channel|transporter|pump|integrin|toll|tlr)\b",
        ["GO:0004888", "GO:0005215", "MESH:D011956"],
        ["receptor", "GPCR", "RTK", "TCR", "MHC-I", "MHC-II", "PD-1", "PD-L1", "ion channel", "transporter", "signaling"],
        [],
    ),
    (
        r"\b(protein|enzyme|kinase|protease|polymerase|helicase|ligase|cytokine|chemokine|interleukin|ligand|peptide)\b",
        ["GO:0003674", "MESH:D011506"],
        ["protein", "enzyme", "kinase", "Cas9", "cytokine", "signaling", "proteomics", "Cryo-EM"],
        [],
    ),
    # --- Virology, Gene Delivery & Microbiology ---
    (
        r"\b(aav|adeno[\s_-]*associated|adenovirus|lentivirus|retrovirus|viral[\s_-]*vector)\b",
        ["NCBITaxon:10804", "MESH:D000256"],
        ["AAV", "AAV2", "AAV8", "AAV9", "lentivirus", "LV", "viral vector", "gene therapy", "transduction", "capsid"],
        [],
    ),
    (
        r"\b(virus|virion|capsid|coronavirus|sars|covid|influenza|hiv|phage|bacteriophage|ebola|dengue|zika|mpox)\b",
        ["NCBITaxon:10239", "MESH:D014780"],
        ["virus", "virion", "AAV", "LNP", "capsid", "enveloped virus", "bacteriophage", "pathogen", "virology"],
        [],
    ),
    (
        r"\b(bacteri|bacill|coccus|staph|strep|coli|salmonella|mycobacter|microbe|microbiome|spirochete|vibrio)\b",
        ["NCBITaxon:2", "NCBITaxon:562", "MESH:D001419"],
        ["bacteria", "E. coli", "Gram-positive", "Gram-negative", "microbiome", "pathogen", "microbiology"],
        [],
    ),
    # --- Model Organisms & Anatomy (Uberon / MeSH / NCBITaxon) ---
    (
        r"\b(mouse|mice|murine|mus[\s_-]*musculus)\b",
        ["NCBITaxon:10090", "MESH:D051379"],
        ["mouse", "mice", "murine", "C57BL/6", "BALB/c", "PDX", "xenograft", "preclinical"],
        [],
    ),
    (
        r"\b(rat|rattus|rodent)\b",
        ["NCBITaxon:10116", "MESH:D051381"],
        ["rat", "rodent", "Sprague-Dawley", "Wistar", "neuroscience", "preclinical"],
        [],
    ),
    (
        r"\b(zebrafish|danio|fish)\b",
        ["NCBITaxon:7955", "MESH:D015027"],
        ["zebrafish", "Danio rerio", "larva", "developmental biology"],
        [],
    ),
    (
        r"\b(drosophila|fruit[\s_-]*fly|fly|mosquito|anopheles|aedes|tick|insect|arthropod)\b",
        ["NCBITaxon:7227", "MESH:D004330"],
        ["Drosophila", "fruit fly", "vector", "mosquito", "arthropod", "genetics"],
        [],
    ),
    (
        r"\b(human|patient|person|infant|adult|body|clinical|cohort)\b",
        ["NCBITaxon:9606", "MESH:D006801"],
        ["human", "patient", "clinical trial", "CONSORT", "translational"],
        [],
    ),
    (
        r"\b(heart|cardiac|brain|cortex|hippocampus|lung|pulmonary|liver|hepatic|kidney|renal|pancreas|gut|intestin|colon|stomach|spleen|skin|bone|vessel|artery|vein)\b",
        ["UBERON:0000062", "MESH:D000715"],
        ["organ", "anatomy", "physiology", "MASLD", "MASH", "histology", "H&E", "spatial transcriptomics"],
        [],
    ),
    # --- Wet-Lab Apparatus & Clinical Diagnostics (with R-17 Hidden Brand Search Aliases!) ---
    (
        r"\b(well[\s_-]*plate|microplate|microtiter|96[\s_-]*well|384[\s_-]*well|elisa|assay[\s_-]*plate)\b",
        ["EFO:0004141", "MESH:D004797"],
        ["96-well", "384-well", "microplate", "microtiter plate", "ELISA", "qPCR", "HTS", "assay"],
        ["tecan", "bio-rad"],
    ),
    (
        r"\b(microcentrifuge|microtube|tube|vial|cryovial|conical|centrifuge[\s_-]*tube|test[\s_-]*tube)\b",
        ["EFO:0000001", "MESH:D004864"],
        ["microcentrifuge tube", "conical tube", "sample tube", "wet-lab", "centrifuge", "sample prep"],
        ["eppendorf", "falcon tube"],
    ),
    (
        r"\b(pipet|pipette|micropipette|dropper|syringe|needle|injection)\b",
        ["EFO:0000001", "MESH:D013594"],
        ["pipette", "micropipette", "liquid handling", "syringe", "injection", "dosing", "tail-vein IV", "IP"],
        ["eppendorf", "gilson", "rainin"],
    ),
    (
        r"\b(microscop|confocal|fluorescen|objective|slide|histolog|biopsy)\b",
        ["EFO:0002770", "MESH:D008853"],
        ["microscope", "confocal", "fluorescence microscopy", "IF", "IHC", "H&E", "Cryo-EM", "imaging"],
        ["zeiss", "leica", "nikon", "olympus"],
    ),
    (
        r"\b(sequenc|cytomet|facs|pcr|thermocycler|spectrom|hplc|chromatog|centrifuge|incubator|blot|gel|electrophor)\b",
        ["EFO:0002773", "MESH:D017422"],
        ["FACS", "flow cytometry", "scRNA-seq", "qPCR", "RT-qPCR", "Western blot", "WB", "SDS-PAGE", "LC-MS/MS", "NGS"],
        ["illumina", "miseq", "novaseq", "10x chromium", "pacbio", "nanopore", "minion", "bd facsaria", "cytoflex", "quantstudio", "nanodrop", "agilent", "bio-rad"],
    ),
    (
        r"\b(petri|dish|flask|beaker|erlenmeyer|culture|bioreactor)\b",
        ["EFO:0000001", "MESH:D002478"],
        ["petri dish", "cell culture", "flask", "beaker", "organoid", "agar plate", "96-well"],
        [],
    ),
    (
        r"\b(vaccine|drug|pill|tablet|capsule|therapeutic|compound|molecule|small[\s_-]*molecule|medicine|medications)\b",
        ["CHEBI:23888", "MESH:D004364"],
        ["drug", "small molecule", "therapeutic", "compound", "LNP", "vaccine", "IC50", "pharmacology"],
        [],
    ),
]

_COMPILED_RULES = [
    (re.compile(pat, re.IGNORECASE), ont_ids, syns, hidden)
    for pat, ont_ids, syns, hidden in ONTOLOGY_RULES
]


def enrich_semantics(
    title: str,
    category: str,
    source: str,
    extra_tags: List[str] | None = None,
) -> Dict[str, List[str]]:
    """Return ontology_ids, synonyms, and hidden_search_aliases (R-17 brand-to-generic)."""
    haystack = " ".join(
        [title or "", category or "", source or "", " ".join(extra_tags or [])]
    )
    ont_ids: List[str] = []
    synonyms: List[str] = []
    hidden_aliases: List[str] = []

    for rx, oids, syns, hidden in _COMPILED_RULES:
        if rx.search(haystack):
            for x in oids:
                if x not in ont_ids:
                    ont_ids.append(x)
            for x in syns:
                if x not in synonyms:
                    synonyms.append(x)
            for x in hidden:
                if x not in hidden_aliases:
                    hidden_aliases.append(x)

    # Always include cleaned extra tags (excluding any trademark strings)
    if extra_tags:
        for t in extra_tags:
            t_clean = str(t).strip()
            if t_clean and len(t_clean) <= 48 and t_clean not in synonyms:
                synonyms.append(t_clean)

    return {
        "ontology_ids": ont_ids[:12],
        "synonyms": synonyms[:24],
        "hidden_search_aliases": hidden_aliases[:12],
    }


def export_synonym_dictionary(out_path: Path) -> Dict[str, object]:
    """Export standalone ontology & wet-lab synonym index JSON for pack bundling."""
    payload = {
        "schema_version": "figsmith.ontology_synonyms.v1",
        "ontologies": ["CL", "GO", "SL", "MeSH", "Uberon", "NCBITaxon", "SO", "CHEBI", "EFO"],
        "rules_count": len(ONTOLOGY_RULES),
        "rules": [
            {
                "pattern": pat,
                "ontology_ids": oids,
                "synonyms": syns,
                "hidden_search_aliases": hidden,
            }
            for pat, oids, syns, hidden in ONTOLOGY_RULES
        ],
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "corpus" / "ontology_synonyms.json"
    d = export_synonym_dictionary(out)
    print(f"Exported {d['rules_count']} ontology/wet-lab synonym rules -> {out}")
