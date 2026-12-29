#!/usr/bin/env python3
"""Biomedical Ontology & Wet-Lab Synonym Enrichment Engine (CL, GO:CC/BP, MeSH, Uberon, NCBITaxon, EFO).
Covers wet-lab abbreviations (Treg, Cas9, LNP, AAV, 96-well, FACS, WB, scRNA-seq, etc.)
and hidden brand-to-generic search aliases (Ruling R-17: never display brand names in titles
or public synonyms!).

Strict precision design (C3 FATAL-5 & FATAL-6 remediation):
- Every entity equivalence rule is narrowly scoped to genuine matches (no broad domain regexes
  stamping "Cas9" onto generic DNA/proteins, "96-well"/"petri dish"/"organoid" onto flasks,
  "AAV" onto generic viruses/phages, or "Golgi"/"lysosome" onto ER/vacuoles).
- Enforces the authoritative `crates/figsmith-svg/data/trademark_denylist.toml` filter on all
  public synonyms and extra tags, routing recognized hardware/reagent trademarks strictly to
  `hidden_search_aliases`.
"""
from __future__ import annotations

import json
import re
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
TRADEMARK_DENYLIST_TOML = (
    REPO_ROOT / "crates" / "figsmith-svg" / "data" / "trademark_denylist.toml"
)

_BRAND_SEP_RE = re.compile(r"[-_\s/\t.]+")


def _normalize_brand_text(text: str) -> str:
    """Normalize brand text identically to `crates/figsmith-svg/src/license.rs::normalize_brand_text`."""
    out: List[str] = []
    prev_space = True
    for ch in (text or "").strip():
        low = ch.lower()
        if ("a" <= low <= "z") or ("0" <= low <= "9"):
            out.append(low)
            prev_space = False
        elif low in ("-", "_", " ", "\t", "/", ".") and not prev_space:
            out.append(" ")
            prev_space = True
    res = "".join(out).rstrip(" ")
    return res


def _contains_token_phrase(haystack: List[str], needle: List[str]) -> bool:
    if not needle or len(needle) > len(haystack):
        return False
    n = len(needle)
    for i in range(len(haystack) - n + 1):
        if haystack[i : i + n] == needle:
            return True
    return False


@lru_cache(maxsize=1)
def load_trademark_denylist() -> Dict[str, Any]:
    """Load and pre-tokenize `crates/figsmith-svg/data/trademark_denylist.toml`."""
    raw = tomllib.loads(TRADEMARK_DENYLIST_TOML.read_text(encoding="utf-8"))
    dl = raw.get("denylist") or {}
    exact_brands = [_normalize_brand_text(x) for x in dl.get("exact_brands", []) if x.strip()]
    software_logos = [
        (_normalize_brand_text(x), _normalize_brand_text(x).split())
        for x in dl.get("software_logos", [])
        if x.strip()
    ]
    hardware_trade_dress = [
        (_normalize_brand_text(x), _normalize_brand_text(x).split())
        for x in dl.get("hardware_trade_dress", [])
        if x.strip()
    ]
    search_synonyms: Dict[str, List[str]] = {}
    for k, vals in (raw.get("search_synonyms") or {}).items():
        search_synonyms[_normalize_brand_text(k)] = [str(v) for v in vals]
    return {
        "exact_brands": set(exact_brands),
        "software_logos": software_logos,
        "hardware_trade_dress": hardware_trade_dress,
        "search_synonyms": search_synonyms,
    }


def match_trademark_term(text: str, *, allow_bio_nanopore: bool = True) -> Optional[Tuple[str, str]]:
    """Check whether `text` contains any trademark term from `trademark_denylist.toml`.
    Returns `(category, matched_term)` where category is one of
    `'exact_brand'`, `'software_logo'`, `'hardware_trade_dress'`, or `None` if clean.
    Whole-token phrase matching ensures `'structured illumination'` never trips `'illumina'`.
    """
    norm = _normalize_brand_text(text)
    if not norm:
        return None
    if allow_bio_nanopore and norm in (
        "protein nanopore",
        "biological nanopore",
        "transmembrane nanopore",
        "fs studio protein nanopore",
    ):
        return None
    dl = load_trademark_denylist()
    if norm in dl["exact_brands"]:
        return ("exact_brand", norm)
    tokens = norm.split()
    for term_norm, term_tokens in dl["software_logos"]:
        if _contains_token_phrase(tokens, term_tokens):
            return ("software_logo", term_norm)
    for term_norm, term_tokens in dl["hardware_trade_dress"]:
        if _contains_token_phrase(tokens, term_tokens):
            return ("hardware_trade_dress", term_norm)
    return None


def is_trademark_string(text: str, *, allow_bio_nanopore: bool = True) -> bool:
    return match_trademark_term(text, allow_bio_nanopore=allow_bio_nanopore) is not None


# Each rule: (pattern_regex, ontology_ids, synonyms, hidden_brand_aliases)
# Rules are intentionally fine-grained 1:1 entity equivalences to prevent synonym poisoning.
ONTOLOGY_RULES: List[Tuple[str, List[str], List[str], List[str]]] = [
    # --- Cell Ontology (CL): Immunology & Hematology ---
    (
        r"\b(treg|tregs|regulatory[\s_-]*t[\s_-]*cell\w*|foxp3\+?)\b",
        ["CL:0000815", "MESH:D050378"],
        ["Treg", "regulatory T cell", "CD4+CD25+FOXP3+", "suppressor T cell"],
        [],
    ),
    (
        r"\b(car[\s_-]*t(?:[\s_-]*cell)?\w*)\b",
        ["CL:0000084", "MESH:D013601"],
        ["CAR-T", "CAR T cell", "chimeric antigen receptor T cell", "T cell"],
        [],
    ),
    (
        r"\b(cd8\+?|cytotoxic[\s_-]*t[\s_-]*cell\w*|ctl)\b",
        ["CL:0000910", "MESH:D013601"],
        ["CD8 T cell", "cytotoxic T cell", "CTL", "killer T cell", "T cell"],
        [],
    ),
    (
        r"\b(cd4\+?|helper[\s_-]*t[\s_-]*cell\w*|th1|th2|th17|tfh)\b",
        ["CL:0000492", "MESH:D013601"],
        ["CD4 T cell", "helper T cell", "T cell"],
        [],
    ),
    (
        r"\b(t[\s_-]*cell\w*|t[\s_-]*lymphocyte\w*)\b",
        ["CL:0000084", "MESH:D013601"],
        ["T cell", "T lymphocyte", "lymphocyte"],
        [],
    ),
    (
        r"\b(plasma[\s_-]*cell\w*|plasmablast\w*)\b",
        ["CL:0000786", "MESH:D010950"],
        ["plasma cell", "plasmablast", "antibody-secreting cell", "B cell"],
        [],
    ),
    (
        r"\b(b[\s_-]*cell\w*|b[\s_-]*lymphocyte\w*)\b",
        ["CL:0000236", "MESH:D001402"],
        ["B cell", "B lymphocyte", "lymphocyte"],
        [],
    ),
    (
        r"\b(nk[\s_-]*cell\w*|natural[\s_-]*killer)\b",
        ["CL:0000623", "MESH:D007694"],
        ["NK cell", "natural killer cell", "innate lymphoid cell", "ILC"],
        [],
    ),
    (
        r"\b(macrophage\w*|kupffer)\b",
        ["CL:0000235", "CL:0000863", "MESH:D008264"],
        ["macrophage", "phagocyte", "myeloid"],
        [],
    ),
    (
        r"\b(monocyte\w*)\b",
        ["CL:0000576", "MESH:D009000"],
        ["monocyte", "myeloid", "phagocyte"],
        [],
    ),
    (
        r"\b(neutrophil\w*)\b",
        ["CL:0000775", "MESH:D009504"],
        ["neutrophil", "PMN", "granulocyte", "leukocyte"],
        [],
    ),
    (
        r"\b(eosinophil\w*)\b",
        ["CL:0000771", "MESH:D004802"],
        ["eosinophil", "granulocyte", "leukocyte"],
        [],
    ),
    (
        r"\b(basophil\w*)\b",
        ["CL:0000767", "MESH:D001490"],
        ["basophil", "granulocyte", "leukocyte"],
        [],
    ),
    (
        r"\b(mast[\s_-]*cell\w*)\b",
        ["CL:0000097", "MESH:D008407"],
        ["mast cell", "granulocyte", "innate immune"],
        [],
    ),
    (
        r"\b(dendritic[\s_-]*cell\w*|langerhans|antigen[\s_-]*presenting[\s_-]*cell\w*)\b",
        ["CL:0000451", "MESH:D003713"],
        ["dendritic cell", "DC", "antigen presenting cell", "APC"],
        [],
    ),
    (
        r"\b(erythrocyte\w*|red[\s_-]*blood[\s_-]*cell\w*|rbc)\b",
        ["CL:0000232", "MESH:D004912"],
        ["RBC", "erythrocyte", "red blood cell"],
        [],
    ),
    (
        r"\b(platelet\w*|thrombocyte\w*|megakaryocyte\w*)\b",
        ["CL:0000233", "MESH:D001792"],
        ["platelet", "thrombocyte"],
        [],
    ),
    # --- Cell Ontology (CL): Neuroscience, Epithelial, Stem, Tumor ---
    (
        r"\b(neuron\w*|pyramidal[\s_-]*cell\w*|purkinje|interneuron\w*)\b",
        ["CL:0000540", "MESH:D009474"],
        ["neuron", "nerve cell", "neuroscience"],
        [],
    ),
    (
        r"\b(synaps\w*)\b",
        ["GO:0045202", "MESH:D013569"],
        ["synapse", "neuroscience"],
        [],
    ),
    (
        r"\b(astrocyte\w*)\b",
        ["CL:0000127", "MESH:D001253"],
        ["astrocyte", "glia"],
        [],
    ),
    (
        r"\b(microglia\w*)\b",
        ["CL:0000129", "MESH:D017628"],
        ["microglia", "glia", "neuroinflammation"],
        [],
    ),
    (
        r"\b(oligodendrocyte\w*|schwann[\s_-]*cell\w*)\b",
        ["CL:0000128", "MESH:D009836"],
        ["oligodendrocyte", "myelin", "glia"],
        [],
    ),
    (
        r"\b(organoid\w*|spheroid\w*|assembloid\w*|tumoroid\w*)\b",
        ["CL:0000034", "MESH:D000077274"],
        ["organoid", "3D culture", "spheroid"],
        [],
    ),
    (
        r"\b(stem[\s_-]*cell\w*|ipsc\w*|embryonic[\s_-]*stem|hematopoietic[\s_-]*stem|hsc)\b",
        ["CL:0000034", "MESH:D013234"],
        ["stem cell", "iPSC", "pluripotent"],
        [],
    ),
    (
        r"\b(tumor|tumour|cancer[\s_-]*cell\w*|carcinoma|melanoma|sarcoma|glioblastoma)\b",
        ["CL:0001063", "MESH:D009369"],
        ["tumor", "cancer cell", "oncology"],
        [],
    ),
    (
        r"\b(fibroblast\w*|myofibroblast\w*)\b",
        ["CL:0000057", "MESH:D005347"],
        ["fibroblast", "stroma"],
        [],
    ),
    (
        r"\b(hepatocyte\w*)\b",
        ["CL:0000182", "MESH:D022781"],
        ["hepatocyte", "liver cell"],
        [],
    ),
    (
        r"\b(cardiomyocyte\w*)\b",
        ["CL:0000746", "MESH:D032383"],
        ["cardiomyocyte", "cardiac muscle cell"],
        [],
    ),
    (
        r"\b(adipocyte\w*)\b",
        ["CL:0000136", "MESH:D017667"],
        ["adipocyte", "fat cell"],
        [],
    ),
    (
        r"\b(endotheli\w*)\b",
        ["CL:0000115", "MESH:D042783"],
        ["endothelial", "endothelium"],
        [],
    ),
    (
        r"\b(epitheli\w*)\b",
        ["CL:0000066", "MESH:D004847"],
        ["epithelial", "epithelium"],
        [],
    ),
    # --- Gene Ontology (GO:CC / GO:BP): Organelles & Subcellular (1:1 split!) ---
    (
        r"\b(mitochondri\w*|cristae)\b",
        ["GO:0005739", "SL:0173", "MESH:D008928"],
        ["mitochondrion", "mitochondria", "OXPHOS", "organelle"],
        [],
    ),
    (
        r"\b(nucleus|nuclei|nucleol\w*|nuclear[\s_-]*pore|nuclear[\s_-]*envelope)\b",
        ["GO:0005634", "SL:0191", "MESH:D002467"],
        ["nucleus", "nuclear envelope", "organelle"],
        [],
    ),
    (
        r"\b(chromatin|chromosome\w*|histone\w*|nucleosome\w*)\b",
        ["GO:0005694", "MESH:D002843"],
        ["chromatin", "chromosome", "histone", "nucleosome"],
        [],
    ),
    (
        r"\b(endoplasmic[\s_-]*reticulum|endoplasmatic[\s_-]*reticulum|rough[\s_-]*er|smooth[\s_-]*er)\b",
        ["GO:0005783", "MESH:D004721"],
        ["endoplasmic reticulum", "ER", "organelle"],
        [],
    ),
    (
        r"\b(golgi)\b",
        ["GO:0005794", "MESH:D006056"],
        ["Golgi", "Golgi apparatus", "organelle"],
        [],
    ),
    (
        r"\b(lysosom\w*)\b",
        ["GO:0005764", "MESH:D008247"],
        ["lysosome", "organelle", "autophagy"],
        [],
    ),
    (
        r"\b(endosom\w*)\b",
        ["GO:0005768", "MESH:D011992"],
        ["endosome", "organelle"],
        [],
    ),
    (
        r"\b(peroxisom\w*)\b",
        ["GO:0005777", "MESH:D020675"],
        ["peroxisome", "organelle"],
        [],
    ),
    (
        r"\b(ribosom\w*|polysom\w*)\b",
        ["GO:0005840", "MESH:D012270"],
        ["ribosome", "translation", "organelle"],
        [],
    ),
    (
        r"\b(exosom\w*|extracellular[\s_-]*vesicl\w*)\b",
        ["GO:0070062", "MESH:D055354"],
        ["exosome", "EV", "extracellular vesicle"],
        [],
    ),
    (
        r"\b(vacuol\w*)\b",
        ["GO:0005773", "MESH:D014617"],
        ["vacuole", "organelle"],
        [],
    ),
    (
        r"\b(lipid[\s_-]*nanoparticle\w*|lnp|mrna[\s_-]*lnp)\b",
        ["CHEBI:18059", "MESH:D053758"],
        ["LNP", "lipid nanoparticle", "mRNA-LNP", "nanoparticle"],
        [],
    ),
    (
        r"\b(liposom\w*|micell\w*)\b",
        ["CHEBI:18059", "MESH:D008081"],
        ["liposome", "lipid vesicle"],
        [],
    ),
    (
        r"\b(plasma[\s_-]*membrane|cell[\s_-]*membrane|lipid[\s_-]*bilayer|phospholipid\w*|bilayer)\b",
        ["GO:0005886", "CHEBI:18059", "MESH:D002462"],
        ["plasma membrane", "lipid bilayer", "phospholipid"],
        [],
    ),
    # --- Nucleic Acids, CRISPR, Gene Therapy, Proteins & Receptors (strictly separated!) ---
    (
        r"\b(cas9|spcas9|dcas9|crispr[\s_-]*cas9)\b",
        ["SO:0001459", "GO:0006302", "MESH:D000072222"],
        ["Cas9", "SpCas9", "CRISPR", "CRISPR-Cas9", "RNP", "gene editing"],
        [],
    ),
    (
        r"\b(crispr|cas12\w*|cas13\w*|sgrna|grna|prime[\s_-]*edit\w*|base[\s_-]*edit\w*)\b",
        ["SO:0001459", "GO:0006302", "MESH:D000072222"],
        ["CRISPR", "sgRNA", "gRNA", "gene editing"],
        [],
    ),
    (
        r"\b(plasmid\w*)\b",
        ["SO:0000155", "MESH:D010957"],
        ["plasmid", "circular DNA", "DNA"],
        [],
    ),
    (
        r"\b(dna|dsdna|ssdna|double[\s_-]*helix)\b",
        ["SO:0000352", "MESH:D004247"],
        ["DNA", "dsDNA", "double helix", "nucleic acid"],
        [],
    ),
    (
        r"\b(mrna)\b",
        ["SO:0000234", "MESH:D012333"],
        ["mRNA", "RNA", "transcript"],
        [],
    ),
    (
        r"\b(sirna|shrna|mirna|trna|rrna|rna)\b",
        ["SO:0000356", "GO:0003723", "MESH:D012313"],
        ["RNA", "nucleic acid"],
        [],
    ),
    (
        r"\b(antibod\w*|immunoglobulin\w*|igg\d*|igm|iga|ige|fab|scfv|mab|nanobod\w*)\b",
        ["GO:0019814", "MESH:D000906"],
        ["antibody", "IgG", "immunoglobulin", "mAb"],
        [],
    ),
    (
        r"\b(gpcr|g[\s_-]*protein[\s_-]*coupled)\b",
        ["GO:0004930", "MESH:D043562"],
        ["GPCR", "receptor", "transmembrane receptor"],
        [],
    ),
    (
        r"\b(tcr|t[\s_-]*cell[\s_-]*receptor)\b",
        ["GO:0042101", "MESH:D011948"],
        ["TCR", "T cell receptor", "receptor"],
        [],
    ),
    (
        r"\b(mhc\w*|hla\w*)\b",
        ["GO:0042611", "MESH:D008285"],
        ["MHC", "HLA", "antigen presentation"],
        [],
    ),
    (
        r"\b(pd[\s_-]*1|pd[\s_-]*l1|ctla[\s_-]*4|checkpoint)\b",
        ["GO:0004888", "MESH:D000082082"],
        ["immune checkpoint", "PD-1", "PD-L1"],
        [],
    ),
    (
        r"\b(ion[\s_-]*channel\w*|channel[\s_-]*protein\w*|potassium[\s_-]*channel|sodium[\s_-]*channel|calcium[\s_-]*channel)\b",
        ["GO:0005216", "MESH:D007473"],
        ["ion channel", "membrane channel", "transporter"],
        [],
    ),
    (
        r"\b(transporter\w*|exchanger\w*|symporter\w*|antiporter\w*|aquaporin\w*|atpase)\b",
        ["GO:0005215", "MESH:D026901"],
        ["transporter", "membrane protein"],
        [],
    ),
    (
        r"\b(receptor\w*)\b",
        ["GO:0004888", "MESH:D011956"],
        ["receptor", "signaling"],
        [],
    ),
    (
        r"\b(kinase\w*)\b",
        ["GO:0016301", "MESH:D010770"],
        ["kinase", "enzyme", "phosphorylation"],
        [],
    ),
    (
        r"\b(cytokine\w*|chemokine\w*|interleukin\w*|interferon\w*)\b",
        ["GO:0005125", "MESH:D016207"],
        ["cytokine", "signaling"],
        [],
    ),
    # --- Virology, Gene Delivery & Microbiology ---
    (
        r"\b(aav\d*|adeno[\s_-]*associated)\b",
        ["NCBITaxon:10804", "MESH:D000256"],
        ["AAV", "adeno-associated virus", "viral vector", "gene therapy"],
        [],
    ),
    (
        r"\b(lentivir\w*)\b",
        ["NCBITaxon:11646", "MESH:D016180"],
        ["lentivirus", "viral vector", "retrovirus"],
        [],
    ),
    (
        r"\b(adenovir\w*)\b",
        ["NCBITaxon:10508", "MESH:D000256"],
        ["adenovirus", "viral vector", "virus"],
        [],
    ),
    (
        r"\b(bacteriophage\w*|phage\w*)\b",
        ["NCBITaxon:10239", "MESH:D001435"],
        ["bacteriophage", "phage", "virus"],
        [],
    ),
    (
        r"\b(virus\w*|virion\w*|coronavirus\w*|sars[\s_-]*cov|influenza|hiv|ebola|dengue|zika|mpox)\b",
        ["NCBITaxon:10239", "MESH:D014780"],
        ["virus", "virion", "pathogen", "virology"],
        [],
    ),
    (
        r"\b(bacteri\w*|bacill\w*|coccus|cocci|e[\s_-]*coli|escherichia|salmonella|mycobacter\w*|spirochete\w*|vibrio|staph\w*|strep\w*)\b",
        ["NCBITaxon:2", "MESH:D001419"],
        ["bacteria", "bacterium", "microbe", "microbiology"],
        [],
    ),
    (
        r"\b(yeast\w*|saccharomyces|candida)\b",
        ["NCBITaxon:4932", "MESH:D015003"],
        ["yeast", "fungus", "microbiology"],
        [],
    ),
    # --- Model Organisms & Anatomy (Uberon / MeSH / NCBITaxon) ---
    (
        r"\b(mouse|mice|murine|mus[\s_-]*musculus|c57bl)\b",
        ["NCBITaxon:10090", "MESH:D051379"],
        ["mouse", "mice", "murine", "rodent"],
        [],
    ),
    (
        r"\b(rat|rats|rattus)\b",
        ["NCBITaxon:10116", "MESH:D051381"],
        ["rat", "rodent"],
        [],
    ),
    (
        r"\b(zebrafish|danio[\s_-]*rerio)\b",
        ["NCBITaxon:7955", "MESH:D015027"],
        ["zebrafish", "Danio rerio"],
        [],
    ),
    (
        r"\b(drosophila|fruit[\s_-]*fly)\b",
        ["NCBITaxon:7227", "MESH:D004330"],
        ["Drosophila", "fruit fly"],
        [],
    ),
    (
        r"\b(mosquito\w*|anopheles|aedes|culex)\b",
        ["NCBITaxon:7157", "MESH:D003468"],
        ["mosquito", "arthropod", "vector"],
        [],
    ),
    (
        r"\b(human|patient\w*|clinician\w*|doctor\w*|nurse\w*)\b",
        ["NCBITaxon:9606", "MESH:D006801"],
        ["human", "patient"],
        [],
    ),
    (
        r"\b(heart|cardiac)\b",
        ["UBERON:0000948", "MESH:D006321"],
        ["heart", "cardiac", "organ"],
        [],
    ),
    (
        r"\b(brain|cortex|hippocampus|cerebellum)\b",
        ["UBERON:0000955", "MESH:D001921"],
        ["brain", "CNS", "organ"],
        [],
    ),
    (
        r"\b(lung\w*|pulmonary|alveol\w*)\b",
        ["UBERON:0002048", "MESH:D008168"],
        ["lung", "pulmonary", "organ"],
        [],
    ),
    (
        r"\b(liver|hepatic)\b",
        ["UBERON:0002107", "MESH:D008099"],
        ["liver", "hepatic", "organ"],
        [],
    ),
    (
        r"\b(kidney\w*|renal|nephron\w*)\b",
        ["UBERON:0002113", "MESH:D007668"],
        ["kidney", "renal", "organ"],
        [],
    ),
    (
        r"\b(pancreas|pancreatic)\b",
        ["UBERON:0001264", "MESH:D010179"],
        ["pancreas", "organ"],
        [],
    ),
    (
        r"\b(intestin\w*|colon|gut|stomach|spleen)\b",
        ["UBERON:0000062", "MESH:D000715"],
        ["organ", "anatomy"],
        [],
    ),
    # --- Wet-Lab Apparatus & Clinical Diagnostics (with R-17 Hidden Brand Search Aliases!) ---
    (
        r"\b(96[\s_-]*well|96well)\b",
        ["EFO:0004141", "MESH:D004797"],
        ["96-well", "microplate", "microtiter plate", "well plate"],
        ["tecan"],
    ),
    (
        r"\b(384[\s_-]*well|384well)\b",
        ["EFO:0004141", "MESH:D004797"],
        ["384-well", "microplate", "microtiter plate", "well plate"],
        ["tecan"],
    ),
    (
        r"\b(well[\s_-]*plate|microplate|microtiter|elisa[\s_-]*plate|assay[\s_-]*plate)\b",
        ["EFO:0004141", "MESH:D004797"],
        ["microplate", "well plate", "assay plate"],
        ["tecan"],
    ),
    (
        r"\b(conical[\s_-]*centrifuge[\s_-]*tube|conical[\s_-]*tube)\b",
        ["EFO:0000001", "MESH:D004864"],
        ["conical centrifuge tube", "conical tube", "centrifuge tube", "sample tube"],
        ["falcon", "falcon tube"],
    ),
    (
        r"\b(microcentrifuge[\s_-]*tube|microtube|cryovial)\b",
        ["EFO:0000001", "MESH:D004864"],
        ["microcentrifuge tube", "microtube", "sample tube"],
        ["eppendorf"],
    ),
    (
        r"\b(test[\s_-]*tube|centrifuge[\s_-]*tube)\b",
        ["EFO:0000001", "MESH:D004864"],
        ["sample tube", "test tube"],
        ["eppendorf", "falcon"],
    ),
    (
        r"\b(pipet\w*|micropipet\w*)\b",
        ["EFO:0000001", "MESH:D013594"],
        ["pipette", "micropipette", "liquid handling"],
        ["eppendorf", "gilson", "rainin"],
    ),
    (
        r"\b(syringe\w*|needle\w*)\b",
        ["EFO:0000001", "MESH:D013594"],
        ["syringe", "injection"],
        [],
    ),
    (
        r"\b(microscop\w*|confocal)\b",
        ["EFO:0002770", "MESH:D008853"],
        ["microscope", "microscopy", "imaging"],
        ["zeiss", "leica", "nikon", "olympus"],
    ),
    (
        r"\b(sequencer\w*|dna[\s_-]*sequenc\w*|rna[\s_-]*seq|scrna[\s_-]*seq|ngs)\b",
        ["EFO:0002773", "MESH:D017422"],
        ["sequencing", "NGS", "sequencer"],
        ["illumina", "miseq", "novaseq", "pacbio"],
    ),
    (
        r"\b(flow[\s_-]*cytomet\w*|cell[\s_-]*sorter|facs)\b",
        ["EFO:0002773", "MESH:D005434"],
        ["FACS", "flow cytometry", "flow cytometer"],
        ["bd facsaria", "cytoflex"],
    ),
    (
        r"\b(thermocycler\w*|thermal[\s_-]*cycler\w*|qpcr|rt[\s_-]*pcr)\b",
        ["EFO:0002773", "MESH:D016133"],
        ["PCR", "qPCR", "thermocycler"],
        ["quantstudio", "bio-rad"],
    ),
    (
        r"\b(western[\s_-]*blot|sds[\s_-]*page|gel[\s_-]*electrophor\w*)\b",
        ["EFO:0002773", "MESH:D015153"],
        ["Western blot", "WB", "SDS-PAGE", "gel electrophoresis"],
        ["bio-rad"],
    ),
    (
        r"\b(centrifuge\w*)\b",
        ["EFO:0000001", "MESH:D002498"],
        ["centrifuge", "centrifugation"],
        ["eppendorf"],
    ),
    (
        r"\b(hplc|mass[\s_-]*spectrom\w*|lc[\s_-]*ms)\b",
        ["EFO:0002773", "MESH:D013058"],
        ["HPLC", "LC-MS/MS", "mass spectrometry"],
        ["agilent", "waters"],
    ),
    (
        r"\b(petri[\s_-]*dish\w*|petri|agar[\s_-]*plate\w*|culture[\s_-]*dish\w*)\b",
        ["EFO:0000001", "MESH:D002478"],
        ["petri dish", "agar plate", "cell culture"],
        [],
    ),
    (
        r"\b(erlenmeyer|culture[\s_-]*flask\w*|flask\w*)\b",
        ["EFO:0000001", "MESH:D002478"],
        ["flask", "glassware", "labware"],
        [],
    ),
    (
        r"\b(beaker\w*)\b",
        ["EFO:0000001", "MESH:D002478"],
        ["beaker", "glassware", "labware"],
        [],
    ),
    (
        r"\b(bioreactor\w*)\b",
        ["EFO:0000001", "MESH:D019149"],
        ["bioreactor", "fermenter"],
        [],
    ),
    (
        r"\b(vaccine\w*|pill\w*|tablet\w*|capsule\w*)\b",
        ["CHEBI:23888", "MESH:D004364"],
        ["therapeutic", "pharmacology"],
        [],
    ),
]

_COMPILED_RULES = [
    (re.compile(pat, re.IGNORECASE), ont_ids, syns, hidden)
    for pat, ont_ids, syns, hidden in ONTOLOGY_RULES
]


def _append_unique_ci(target: List[str], item: str) -> None:
    low = item.lower()
    if all(existing.lower() != low for existing in target):
        target.append(item)


def enrich_semantics(
    title: str,
    category: str,
    source: str,
    extra_tags: List[str] | None = None,
    *,
    existing_ontology_ids: List[str] | None = None,
    existing_hidden_aliases: List[str] | None = None,
    icon_id: str = "",
) -> Dict[str, List[str]]:
    """Return ontology_ids, trademark-clean synonyms, and hidden_search_aliases (R-17)."""
    # Match entity rules strictly against title + cleaned non-noisy extra tags (never `source` or
    # coarse upstream folders like `microbiology` or `human_physiology` that poison unrelated icons).
    allow_bio_nanopore = icon_id == "fs_studio_protein_nanopore" or "protein nanopore" in (title or "").lower()
    clean_extra: List[str] = []
    hidden_aliases: List[str] = []

    for h in existing_hidden_aliases or []:
        h_clean = str(h).strip().lower()
        if h_clean:
            _append_unique_ci(hidden_aliases, h_clean)

    for raw_tag in extra_tags or []:
        t_clean = str(raw_tag).strip()
        if not t_clean or len(t_clean) > 64:
            continue
        tm = match_trademark_term(t_clean, allow_bio_nanopore=allow_bio_nanopore)
        if tm is not None:
            tm_cat, tm_term = tm
            # Route hardware/reagent trademark tags to hidden_search_aliases; never expose publicly
            if tm_cat == "hardware_trade_dress":
                _append_unique_ci(hidden_aliases, tm_term)
            continue
        clean_extra.append(t_clean)

    # Run ontology rules against title (primary semantic identity) only, plus explicit curated
    # tags for short/code titles (e.g. NIAID/Editorial) when they are concise entity labels.
    # Running against `title` alone prevents upstream folder tags from cross-contaminating.
    haystack = (title or "").strip()

    ont_ids: List[str] = []
    for oid in existing_ontology_ids or []:
        o_clean = str(oid).strip()
        if o_clean and o_clean not in ont_ids:
            ont_ids.append(o_clean)

    synonyms: List[str] = []

    for rx, oids, syns, hidden in _COMPILED_RULES:
        if rx.search(haystack):
            for x in oids:
                if x not in ont_ids:
                    ont_ids.append(x)
            for x in syns:
                if match_trademark_term(x, allow_bio_nanopore=allow_bio_nanopore) is None:
                    _append_unique_ci(synonyms, x)
            for x in hidden:
                _append_unique_ci(hidden_aliases, x.lower())

    # Always include cleaned, trademark-verified extra tags
    for t_clean in clean_extra:
        if len(t_clean) <= 48:
            _append_unique_ci(synonyms, t_clean)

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
